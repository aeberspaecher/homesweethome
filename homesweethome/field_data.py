"""What a user's own measurements say about a wall and about the whole house.

The functions take the text of logger files (`homesweethome.logger`), the
assignment of their columns and the building, and return plain dicts for the
Hauslabor page:

* `wall_from_data`: U-value of a wall with a heat flux plate (average method of
  ISO 9869-1) or from three thermometers (`homesweethome.measurement`), against
  the U-value in the building file, and the heat load that follows.
* `house_from_data`: heat loss coefficient, heat storage and time constant of the
  house from room temperature, outside temperature and heating power by an RC
  model (`homesweethome.identification`), against the detailed model of the
  building file.
* `example_files`: simulated measurements in the present house, to try both.

Uncertainty of the U-value. For the heat flux plate the norm adds the errors of
plate, contact, isotherms, temperature and heat flow changes to about 14 % (root
of the sum of squares); the sensor error given by the user comes on top. The
thermometer method depends on the inner surface resistance, taken as
0.13 m^2K/W; +-20 % for the real one is an assumption, as is 10 % for the
changing weather.

Uncertainty of the heat loss coefficient. The residuals of an output-error fit
are not independent, so the covariance of the fit would promise too much. The
fit is repeated on three overlapping parts of the record instead, two thirds
long each; their spread shows how much the result depends on the weather and on
the residents of these weeks. It does not contain errors of the meters.

References
----------
ISO 9869-1:2014, sections 7.2 (average method) and 9 (accuracy).
P. Bacher, H. Madsen: Identifying suitable models for the heat dynamics of
buildings, Energy and Buildings 43 (2011) 1511-1522.
G. Bauwens, S. Roels: Co-heating test: A state-of-the-art, Energy and Buildings
82 (2014) 163-172.
"""

import dataclasses
import io
from functools import lru_cache

import numpy as np

from .constants import DAY, ISO9869_UNCERTAINTY, R_SE, R_SI
from .identification import fit_rc2
from .logger import SUN_UNITS, interval_means, meter_means, per_row_as_meter, read_series
from .measurement import average_method, surface_temperature_method, synthetic_measurement, write_logger
from .planning import FUEL_UNITS, _envelope, _label, _r

HOUR = 3600.0
#: Assumed relative errors of the thermometer method: real against conventional inner
#: surface resistance, and heat storage under changing weather.
SURFACE_RESISTANCE_ERROR = 0.20
WEATHER_ERROR = 0.10
#: Efficiency of a boiler on the net calorific value, to get heat from a gas meter.
BOILER_EFFICIENCY = 0.90
#: Expected gains from persons and appliances and their uncertainty, W/m^2 of heated area (the
#: simulation counts 3 W/m^2, DIN V 18599-10 about 2 to 4 W/m^2 for dwellings).
GAINS, GAINS_ERROR = 3.0, 1.5
#: Least length of a record for the whole house in days, and the recommended one.
HOUSE_MIN_DAYS, HOUSE_GOOD_DAYS = 4, 14
EPOCH = np.datetime64("1970-01-01T00:00:00")


@lru_cache(maxsize=12)
def _read(text, name):
    return tuple(read_series(text, name))


def describe_files(files):
    """Columns of the files with a guess of what they are.

    Parameters
    ----------
    files : list of dict
        "name" and "text" of each file.

    Returns
    -------
    dict
        columns (file, index, name, role, unit, n, step in s, min, max, mean, start, end as
        ISO text) and start, end: the time that the assigned columns have in common, else that
        of all columns.
    """
    columns, spans = [], []
    for k, f in enumerate(files):
        for i, s in enumerate(_read(f["text"], f["name"])):
            columns.append({"file": k, "index": i, "file_name": f["name"], "name": s.name, "role": s.role,
                            "unit": s.unit, "n": len(s.t), "step": float(np.median(np.diff(s.t))),
                            "min": _r(s.v.min(), 2), "max": _r(s.v.max(), 2), "mean": _r(s.v.mean(), 2),
                            "start": _iso(s.t[0]), "end": _iso(s.t[-1])})
            spans.append((s.role, s.t[0], s.t[-1]))
    used = [x for x in spans if x[0]] or spans
    a, b = max(x[1] for x in used), min(x[2] for x in used)
    if a >= b:
        a, b = min(x[1] for x in used), max(x[2] for x in used)
    return {"columns": columns, "start": _iso(a), "end": _iso(b)}


def _iso(t):
    return str(EPOCH + np.timedelta64(int(round(t)), "s"))[:16]


def _seconds(text):
    return float((np.datetime64(text) - EPOCH)/np.timedelta64(1, "s"))


def hourly(files, columns, start=None, end=None, at_end=()):
    """The assigned columns as hourly means of the time they have in common.

    Several room temperatures are averaged, several heat meters added.

    Parameters
    ----------
    files : list of dict
    columns : list of dict
        "file", "index", "role" and for power and sun "unit"; without a role a column is ignored.
    start, end : str, optional
        First and last day ("2026-01-05"), both included.
    at_end : iterable of str
        Roles whose value at the end of the hour is needed, not the mean: the mean of half an
        hour before and after it, under the role with "_end" appended.

    Returns
    -------
    dict
        role -> hourly means; "t" (start of the hours, s since 1970) and "gaps" (hours
        left out). The hours are the longest stretch without a gap in any column.
    """
    chosen = [(c, _read(files[c["file"]]["text"], files[c["file"]]["name"])[c["index"]])
              for c in columns if c.get("role")]
    if not chosen:
        raise ValueError("Bitte zuerst angeben, was die Spalten messen.")
    t0, t1 = max(s.t[0] for _, s in chosen), min(s.t[-1] for _, s in chosen)
    if t0 >= t1:
        raise ValueError("Die Messreihen haben keinen gemeinsamen Zeitraum.")
    if start:
        t0 = max(t0, _seconds(start))
    if end:
        t1 = min(t1, _seconds(end) + DAY)
    # a logger that starts a minute after the hour still counts for this hour
    edges = np.arange(np.round(t0/HOUR), np.round(t1/HOUR) + 1)*HOUR
    if len(edges) < 3:
        raise ValueError("In diesem Zeitraum liegen keine gemeinsamen Messwerte.")
    by_role = {}
    for c, s in chosen:
        by_role.setdefault(c["role"], []).append(_means(c["role"], c.get("unit"), s, edges))
        if c["role"] in at_end:
            by_role.setdefault(c["role"] + "_end", []).append(interval_means(s, edges + 0.5*HOUR))
    data = {r: (np.sum if r == "power" else np.mean)(v, axis=0) for r, v in by_role.items()}
    ok = np.all([np.isfinite(v) for v in data.values()], axis=0)
    if not ok.any():
        raise ValueError("Die Messreihen haben keine Stunde, in der alle Werte vorliegen.")
    step = np.flatnonzero(np.diff(np.r_[False, ok, False].astype(int)))
    a, b = max(zip(step[::2], step[1::2], strict=True), key=lambda p: p[1] - p[0])
    return {**{r: v[a:b] for r, v in data.items()}, "t": edges[a:b], "gaps": int(len(ok) - (b - a))}


def _means(role, unit, s, edges):
    if role == "power":
        if unit == "kW":
            return 1000.0*interval_means(s, edges, hold=True)
        if unit in ("kWh_meter", "kWh_row"):
            return 3.6e6*meter_means(per_row_as_meter(s) if unit == "kWh_row" else s, edges)
        if unit == "gas_meter":
            return 3.6e6*FUEL_UNITS["gas_m3"]*BOILER_EFFICIENCY*meter_means(s, edges)
        return interval_means(s, edges, hold=True)
    return SUN_UNITS.get(unit, 1.0)*interval_means(s, edges)


# --- a wall --------------------------------------------------------------------------------------

def wall_from_data(building, files, columns, wall=None, start=None, end=None, sensor_error=0.3):
    """U-value of a wall from the user's measurement.

    Parameters
    ----------
    building : Building
    files, columns, start, end
        As in `hourly`. Roles: "q" with "theta_si" and "theta_se", or "q" with "theta_i" and
        "theta_e" (heat flux plate), or "theta_i", "theta_si" and "theta_e" (thermometers).
    wall : str, optional
        Construction of the envelope to compare with.
    sensor_error : float
        Error of one thermometer in K.

    Returns
    -------
    dict
        method ("plate", "plate_air" or "thermometer"), U, U_low, U_high, days, checks (ISO 9869-1),
        dT (K), jump (theta_i - theta_si in K, thermometers only), turned (the plate was mounted the
        other way round), series (hourly, with "t" in days), running (U after each hour from the
        second day), first, gaps, and with `wall` also name, label, area, U_file, phi_file,
        phi_measured (design heat load in W with either U-value).
    """
    d = hourly(files, columns, start, end)
    has = lambda *r: all(k in d for k in r)
    if has("q", "theta_si", "theta_se"):
        method = "plate"
    elif has("q", "theta_i", "theta_e"):
        method = "plate_air"
    elif has("theta_i", "theta_si", "theta_e"):
        method = "thermometer"
    else:
        raise ValueError("Für den U-Wert braucht es entweder den Wärmestrom und die Temperatur auf beiden Seiten "
                         "(beide Oberflächen oder beide Male die Luft) oder drei Temperaturen: Raumluft, "
                         "Wandoberfläche innen und Außenluft.")
    # over whole days the heat stored in the wall cancels; the first hours are the least settled
    n = len(d["t"])
    if n < 24:
        raise ValueError(f"Nur {n} Stunden am Stück ohne Lücke. Für den U-Wert braucht es mindestens einen "
                         "ganzen Tag, besser eine Woche.")
    cut = slice(n % 24, n)
    d = {k: v[cut] if isinstance(v, np.ndarray) else v for k, v in d.items()}
    t = d["t"] - d["t"][0]
    inner, outer = ("theta_si", "theta_se") if method == "plate" else ("theta_i", "theta_e")
    dT = float(np.mean(d[inner] - d[outer]))
    if dT < 1.0:
        raise ValueError(f"Innen ist es im Mittel nur {dT:.1f} K wärmer als außen. So lässt sich kein U-Wert "
                         "bestimmen. Sind innen und außen vertauscht?".replace(".", ",", 1))
    out, rs = {}, R_SI["horizontal"]
    if method == "thermometer":
        jump = float(np.mean(d["theta_i"] - d["theta_si"]))
        if jump <= 0:
            raise ValueError("Die Wand ist innen nicht kühler als die Raumluft. Vermutlich weichen die Fühler "
                             "voneinander ab, oder ein Heizkörper wärmt die Wand.")
        r = surface_temperature_method(t, d["theta_i"], d["theta_si"], d["theta_e"])
        rel = np.sqrt(WEATHER_ERROR**2 + SURFACE_RESISTANCE_ERROR**2 + 2*(sensor_error/jump)**2)
        low, high = r.U*max(1 - rel, 0.0), r.U*(1 + rel)
        out["jump"] = _r(jump, 2)
    else:
        q = d["q"]
        out["turned"] = bool(q.mean() < 0)
        if out["turned"]:
            q = d["q"] = -q
        if abs(q.mean()) < 1e-6:
            raise ValueError("Der gemessene Wärmestrom ist im Mittel null.")
        r = average_method(t, q, d[inner], d[outer], surface=method == "plate")
        rel = np.sqrt(ISO9869_UNCERTAINTY**2 + 2*(sensor_error/dT)**2)
        # the error is that of the measured resistance; the surface resistances are conventional
        fixed = rs + R_SE if method == "plate" else 0.0
        R = 1/r.U - fixed
        low, high = 1/(fixed + R*(1 + rel)), 1/(fixed + R*max(1 - rel, 0.05))
    # hourly means: the record is one step longer than the distance of its stamps
    checks = dict(r.checks, duration=len(t) >= 72)
    names = [k for k in ("theta_i", "theta_si", "theta_se", "theta_e", "q") if k in d]
    out.update(method=method, U=_r(r.U, 3), U_low=_r(low, 3), U_high=_r(high, 3), days=len(t)//24, checks=checks,
               dT=_r(dT), gaps=d["gaps"], first=_iso(d["t"][0]), last=_iso(d["t"][-1] + HOUR - 60),
               series={"t": _r((t + HOUR/2)/DAY, 3), **{k: _r(d[k], 2) for k in names}},
               running={"t": _r((t[23:] + HOUR)/DAY, 3), "U": _r(r.U_running[23:], 3)})
    if wall:
        from .heatload import heat_load
        env = _envelope(building)
        if wall not in env:
            raise ValueError(f"Das Bauteil {wall} gehört nicht zur Hülle dieses Hauses.")
        c, area, _ = env[wall]
        other = building.with_constructions({wall: dataclasses.replace(c, U=float(r.U))})
        out.update(name=wall, label=_label(wall), area=_r(area), U_file=_r(c.U, 3),
                   phi_file=_r(heat_load(building).phi_HL, 0), phi_measured=_r(heat_load(other).phi_HL, 0))
    return out


# --- the whole house --------------------------------------------------------------------------------

def _fit(d, gains, sel=slice(None)):
    # the model gives the state at the end of a step from the mean inputs during it
    sun = d["sun"][sel] if "sun" in d else None
    return fit_rc2(d["theta_i_end"][sel], d["theta_e"][sel], d["power"][sel], sun, gains=gains)


def house_from_data(building, files, columns, start=None, end=None, hot_water=0.0, theta_out=-5.0):
    """Heat loss, storage and time constant of the house from the user's measurement.

    Parameters
    ----------
    building : Building
    files, columns, start, end
        As in `hourly`. Roles: "theta_i", "theta_e", "power", if available "sun".
    hot_water : float
        Heat for hot water contained in the heating power, kWh per day; subtracted evenly.
    theta_out : float
        Outside temperature of the predicted cooling down, degC.

    Returns
    -------
    dict
        H (W/K), H_low, H_high (fits of three parts of the record), tau (h), C (kWh/K), A_sol (m^2, or
        None), phi_0 (W), rmse and rmse_test (K; the last third predicted from the first two), days,
        gaps, first, last, dT (K), swing (mean daily range of the room temperature, K), variation
        (standard deviation of the daily dT, K), series (hourly, "t" in days: theta_i, model,
        theta_e, power in kW, sun), daily (dT, kW), cooling (hours, theta: heating off at theta_out),
        theta_design, phi_measured (H at the design temperatures, W), phi_file (heat load of the
        file) and H_file (detailed model of the file).
    """
    d = hourly(files, columns, start, end, at_end=("theta_i",))
    missing = [name for role, name in (("theta_i", "die Raumtemperatur"), ("theta_e", "die Außentemperatur"),
                                       ("power", "die Heizleistung")) if role not in d]
    if missing:
        raise ValueError("Für das ganze Haus fehlt noch: " + ", ".join(missing) + ".")
    n = len(d["t"])
    if n < 24*HOUSE_MIN_DAYS:
        raise ValueError(f"Nur {n//24} Tage am Stück ohne Lücke. Für das ganze Haus braucht es mindestens "
                         f"{HOUSE_MIN_DAYS}, besser {HOUSE_GOOD_DAYS} Tage.")
    d["power"] = d["power"] - 1000.0*hot_water/24
    if d["power"].mean() <= 0:
        raise ValueError("Nach Abzug des Warmwassers bleibt keine Heizleistung übrig. Stimmen Einheit und Abzug?")
    dT = d["theta_i"] - d["theta_e"]
    if dT.mean() < 3.0:
        raise ValueError("Innen ist es im Mittel kaum wärmer als außen. Bitte einen Zeitraum in der Heizzeit wählen.")

    area = building.heated_area
    gains = (GAINS*area, GAINS_ERROR*area)
    room = d["theta_i_end"]
    model, rmse = _fit(d, gains)
    sun = d.get("sun")
    run = lambda m, k0=0: m.simulate(d["theta_e"][k0 + 1:], d["power"][k0 + 1:], None if sun is None else sun[k0 + 1:],
                                     theta0=room[k0], theta_m0=m.theta_m_start)[0]
    third = n//3
    parts = [_fit(d, gains, slice(k*third//2, k*third//2 + 2*third))[0] for k in range(3)]
    test = run(parts[0])[2*third - 1:] - room[2*third:]
    H = [m.H for m in (model, *parts)]

    m = n//24
    whole = lambda v: v[:24*m].reshape(m, 24)
    day_dT, days = whole(dT).mean(axis=1), whole(d["theta_i"])
    hours = np.arange(0, 97)
    cool, _ = model.simulate(np.full(96, float(theta_out)), np.zeros(96), theta0=20.0)
    t = (d["t"] - d["t"][0] + HOUR/2)/DAY
    series = {"t": _r(t, 3), "theta_i": _r(room, 2), "theta_e": _r(d["theta_e"], 2),
              "model": _r(np.r_[room[0], run(model)], 2), "power": _r(d["power"]/1000, 2)}
    if sun is not None:
        series["sun"] = _r(sun, 0)
    return {"H": _r(model.H), "H_low": _r(min(H)), "H_high": _r(max(H)), "tau": _r(model.time_constants[0]),
            "C": _r((model.C_i + model.C_m)/3.6e6), "A_sol": None if sun is None else _r(model.A_sol),
            "phi_0": _r(model.phi_0, 0), "rmse": _r(rmse, 2), "rmse_test": _r(np.sqrt(np.mean(test**2)), 2),
            "days": m, "gaps": d["gaps"], "first": _iso(d["t"][0]), "last": _iso(d["t"][-1] + HOUR - 60),
            "dT": _r(dT.mean()), "variation": _r(day_dT.std(), 2),
            "swing": _r(np.mean(days.max(axis=1) - days.min(axis=1)), 2),
            "series": series, "daily": {"dT": _r(day_dT, 2), "kW": _r(whole(d["power"]).mean(axis=1)/1000, 2)},
            "cooling": {"hours": hours.tolist(), "theta": _r(np.r_[20.0, cool], 1), "theta_out": theta_out},
            **_of_the_file(building, model.H)}


def _of_the_file(building, H):
    """The same quantities from the building file, and the design heat load for a measured H."""
    from .heatload import heat_load
    from .simulation import BuildingModel
    model = BuildingModel(building)
    hl = heat_load(building)
    theta = sum(r.area*r.theta for r in hl.rooms)/sum(r.area for r in hl.rooms)
    H_file = float((model.steady_heat_loss(0.0) - model.steady_heat_loss(10.0)).sum())/10
    return {"theta_design": _r(theta), "theta_e_design": _r(hl.theta_e), "phi_measured": _r(H*(theta - hl.theta_e), 0),
            "phi_file": _r(hl.phi_HL, 0), "H_file": _r(H_file)}


# --- examples ---------------------------------------------------------------------------------------

def _some_assembly(c):
    """The layers of a construction; if only U is known, brick and insulation with that U."""
    if c.assembly is not None:
        return c.assembly
    from .assembly import Assembly, Layer
    from .materials import default_db
    db = default_db()
    brick, wool = db["vollziegel"], db["mineralwolle_035"]
    R = max(1/c.U - R_SI["horizontal"] - R_SE, 0.02)
    d = min(0.30, 0.9*R*brick.lambda_)
    return Assembly([Layer(brick, d), Layer(wool, (R - d/brick.lambda_)*wool.lambda_)], name=c.name)


def example_files(building, kind="wall", wall=None, plate=True):
    """Files as a logger would have written them, simulated in this house.

    Parameters
    ----------
    building : Building
    kind : {"wall", "house"}
        Two weeks at a north wall every 10 minutes, or three weeks of the whole house every hour
        with a night setback of 4 K.
    wall : str, optional
        Construction of the envelope for "wall"; default the first wall.
    plate : bool
        With a heat flux plate, else three thermometers.

    Returns
    -------
    dict
        files (name and text of each).
    """
    from .climate import standard_year
    year = standard_year("mittel")
    h0 = 24*10
    if kind == "house":
        from .simulation import simulate
        res = simulate(building, year, setback=(4.0, (22, 6)))
        rng = np.random.default_rng(3)
        sel = slice(h0, h0 + 24*21)
        n = 24*21
        w = res.area/res.area.sum()
        # the simulation gives the state at the end of each hour, the logger writes then
        time = np.datetime64("2026-01-11T01:00") + np.arange(n)*np.timedelta64(1, "h")
        data = {"time": time, "Raum Mittel °C": (res.theta_air[sel]*w).sum(axis=1) + 0.1*rng.standard_normal(n),
                "Außen °C": res.theta_e[sel],
                "Heizleistung kW": res.phi_heat[sel].sum(axis=1)/1000*(1 + 0.02*rng.standard_normal(n)),
                "Globalstrahlung W/m²": year.global_horizontal[sel]}
        return {"files": [_as_file("beispiel_haus.csv", data)]}
    env = _envelope(building)
    wall = wall or next((k for k, v in env.items() if v[2] == "wand"), None)
    if wall not in env:
        raise ValueError("Dieses Haus hat keine Außenwand, an der sich messen ließe.")
    t = np.arange(0, 14*DAY, 600.0)
    hour = h0 + t/HOUR
    k = np.arange(len(year.theta_e))
    night = (hour % 24 >= 22) | (hour % 24 < 6)
    m = synthetic_measurement(_some_assembly(env[wall][0]), t, np.where(night, 17.0, 20.0),
                              np.interp(hour, k, year.theta_e), solar=np.interp(hour, k, year.on_surface(90, 0)),
                              noise=0.1, noise_q=0.05)
    names = {"Raumluft °C": "theta_i", "Wandoberfläche innen °C": "theta_si"}
    names |= {"Wandoberfläche außen °C": "theta_se", "Wärmestrom W/m²": "q"} if plate else {"Außenluft °C": "theta_e"}
    data = {"time": np.datetime64("2026-01-11T00:00") + t.astype("int64").astype("timedelta64[s]"),
            **{h: m[c] for h, c in names.items()}}
    return {"files": [_as_file("beispiel_wand.csv", data)]}


def _as_file(name, data):
    f = io.StringIO()
    write_logger(f, data, [k for k in data if k != "time"])
    return {"name": name, "text": f.getvalue()}
