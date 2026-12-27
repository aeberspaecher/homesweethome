"""How a house answers to heat and cold: heat wave, cooling down, heating up, one roof on a hot day.

Three questions in which the heat stored in the building decides, answered with the
hourly simulation (`homesweethome.simulation`) and the matrix method
(`homesweethome.transient`). Like `homesweethome.planning` the functions return
plain dicts for the Hauslabor page.

* `heat_week`: temperatures of the rooms in a run of hot days
  (`climate.heat_wave`) for the house as it is and with solar protection, open windows
  at night, heavy linings and wood fibre in the roof, and the **heat balance** of one
  room: what the sun through the glass, the roof, the walls and the air bring in or carry
  away.
* `cooling_down`: the rooms after the heating fails on a cold day; night setback on
  such a day with the power the morning needs, and what the setback saves in a year
  with a boiler and with a heat pump.
* `component_day`: time shift and damping of one assembly (DIN EN ISO 13786), its
  inner surface on a hot day, and the same assembly with other insulation.

The models leave out what `homesweethome.simulation` leaves out: one air node per room, no air
between rooms, ideal heating. Elements with framed layers (timber roofs) store heat
here (``framed_storage``), elements known only by their U-value do not.

References
----------
DIN 4108-2:2013-02, 8.4 (solar protection, night ventilation).
DIN EN ISO 13786:2018, Dynamic thermal characteristics.
DIN EN 12831-1:2017, 6.4.4 (additional heating-up power).

Examples
--------
>>> from homesweethome.building import example
>>> r = heat_week(example("einfamilienhaus_1995"), days=3)
>>> [c["key"] for c in r["cases"]]
['base', 'shading', 'night', 'heavy', 'fibre', 'all']
"""

from dataclasses import replace

import numpy as np

from .building import Construction
from .climate import ClimateData, heat_wave
from .constants import RHO_CP_AIR
from .hauslabor import _group
from .heatload import heat_load
from .materials import default_db
from .planning import _r, _year, heat_pump_size
from .renovation import default_radiators, supply_needed
from .simulation import HOUR, BuildingModel, simulate, time_constant
from .transient import dynamic_characteristics, temperature_amplitude_ratio

#: Internal mass of the simulation, J/(m^2 K) per floor area (default of `BuildingModel`).
INTERNAL_CAPACITY = 60e3
#: Clay lining for the case "heavy": thickness in m and lined area per floor area.
CLAY = (0.03, 2.5)
#: The dense wood fibre board that replaces the roof insulation, at the same conductivity.
FIBRE = "holzfaser_040"
#: Insulants `component_day` compares, at the thickness of the assembly's own.
INSULANTS = ("mineralwolle_035", "zellulose_040", "holzfaser_038", "holzfaser_040")

#: Heating power in the morning after a setback, relative to the mean of the day without setback.
BOOST = 1.5


# --- heat wave ------------------------------------------------------------------------------------
def _refill(assembly, change):
    """The assembly with `change` applied to the material of every insulation (None if there is none)."""
    found = False
    layers = []
    for l in assembly.layers:
        parts = tuple((change(m) if m.category == "Dämmstoffe" else m, f) for m, f in l.parts)
        found = found or any(m.category == "Dämmstoffe" for m, _ in l.parts)
        layers.append(replace(l, material=parts[0][0] if len(parts) == 1 else None, parts=parts, name=None)
                      if not l.is_air else l)
    return replace(assembly, layers=layers) if found else None


def fibre_roof(building):
    """The building with dense wood fibre as roof insulation, or None without insulation in the roof.

    Thickness and conductivity stay, only density and specific heat change, so that
    the comparison shows the storage alone.
    """
    f = default_db()[FIBRE]
    new = {}
    for name, c in building.constructions.items():
        if _group(c) == "dach" and c.assembly is not None:
            a = _refill(c.assembly, lambda m: replace(m, rho=f.rho, c=f.c))
            if a is not None:
                new[name] = Construction(name, a.U, assembly=a, base=c.base)
    return building.with_constructions(new) if new else None


def _night_conductance(model, n):
    """Additional conductance in W/K per room of the open windows (as in `simulate`)."""
    volume = np.array([r.volume for r in model.rooms])
    return RHO_CP_AIR*np.maximum((n or 0.0) - model.air_change, 0.0)*volume/HOUR


#: Order and labels of the heat balance.
BALANCE = {"sonne": "Sonne durch die Fenster", "innen": "Personen und Geräte", "dach": "Dach und oberste Decke",
           "wand": "Außenwände und Türen", "glas": "Fenster, Wärmeleitung", "boden": "Boden und Kellerdecke",
           "nachbar": "Innenwände und Geschossdecken", "luft": "Lüftung"}


def room_balance(result, room, climate, night_ventilation=0.0):
    """Hourly heat flows into a room (air and internal mass) by their origin.

    Parameters
    ----------
    result : SimulationResult
        With `store_states`, without heating, cooling and shutters.
    room : int
    climate : ClimateData
        The one of the simulation.
    night_ventilation : float
        As in the simulation, 1/h.

    Returns
    -------
    dict
        Keys of `BALANCE` -> W per hour, positive into the room. Their sum is what
        air and internal mass of the room take up.
    """
    m = result.model
    U, _ = m.boundary_temperatures(climate)
    T = result.theta_air[:, room]
    out = {k: np.zeros(len(T)) for k in BALANCE}
    out["sonne"] += result.phi_solar[:, room]
    out["innen"] += result.phi_internal[:, room]
    for i, e, other, G in m.links:
        if i != room:
            continue
        T_o = U[m.boundaries.index(other)] if other in m.boundaries else result.states[:, m.net.index(other)]
        if e.to not in ("outside", "unheated", "ground"):
            key = "nachbar"
        else:
            key = _group(e.construction) or ("dach" if e.tilt < 60 and e.to != "ground" else "wand")
            key = {"fenster": "glas", "tuer": "wand"}.get(key, key)
        out[key] += G*(T_o - T)
    H = m.H_vent[room] + result.night_ventilation[:, room]*_night_conductance(m, night_ventilation)[room]
    out["luft"] += H*(result.theta_e - T)
    return out


def heat_week(building, room=None, peak=34.0, night=20.0, days=5, shading="aussen_jalousie",
              night_ventilation=2.0, internal_gains=3.0):
    """The rooms in a heat wave, and what helps.

    Free-floating simulation (no heating, no cooling) over three ordinary weeks and the
    hot days of `climate.heat_wave`. Cases: "base" as it is; "shading" with a movable solar
    protection (`windows.SHADING`, closed above 200 W/m^2 on the window); "night" with
    windows open from 23 to 6 h while it is cooler outside; "heavy" with 3 cm of clay on
    2.5 m^2 of wall and ceiling per m^2 of floor; "fibre" with dense wood fibre as roof
    insulation (`fibre_roof`, only where a roof has insulation in layers); "all"
    with everything.

    Parameters
    ----------
    building : Building
    room : str, optional
        Room for the curves and the balance; default the warmest heated room.
    peak, night : float
        Highest and lowest outside temperature of a hot day, degC.
    days : int
        Hot days, 1 to 14.
    shading : str
        Key of `windows.SHADING`.
    night_ventilation : float
        Air change in 1/h with open windows.
    internal_gains : float
        W/m^2.

    Returns
    -------
    dict
        rooms, room, theta_e (hourly, from the last ordinary day before to the last after), hot
        (first and last hour of the hot days in it), cases: key, label, max (highest
        operative temperature per room, degC), bed (at 23 h, highest per room) and theta (hourly, `room`);
        balance: for "base" and "all" the heat in kWh per hot day by origin (`BALANCE`),
        roof: kWh per m^2 and hot day through the roof and sun through the glass of the
        room, or None.
    """
    from .windows import SHADING
    days = int(days)
    if not 1 <= days <= 14:
        raise ValueError("Bitte 1 bis 14 heiße Tage wählen.")
    if not night_ventilation >= 0:
        raise ValueError("Der Luftwechsel darf nicht negativ sein.")
    loc = building.location
    c = heat_wave(float(peak), float(night), days, latitude=loc.latitude, longitude=loc.longitude)
    clay = default_db()["lehmputz"]
    heavy = INTERNAL_CAPACITY + CLAY[0]*CLAY[1]*clay.rho*clay.c
    F = SHADING[shading]
    fibre = fibre_roof(building)
    model = lambda b, C: BuildingModel(b, internal_capacity=C, framed_storage=True)
    base = model(building, INTERNAL_CAPACITY)
    shade, wind = {"shading": F}, {"night_ventilation": float(night_ventilation)}
    runs = [("base", "wie es ist", base, {}), ("shading", "Sonnenschutz", base, shade),
            ("night", "Nachtlüftung", base, wind),
            ("heavy", "3 cm Lehm innen", model(building, heavy), {})]
    if fibre is not None:
        runs.append(("fibre", "Holzfaser im Dach", model(fibre, INTERNAL_CAPACITY), {}))
    runs.append(("all", "alles zusammen", model(fibre or building, heavy), {**shade, **wind}))
    res = {k: simulate(m, c, heating=False, internal_gains=internal_gains, warmup_days=0, store_states=True, **kw)
           for k, _, m, kw in runs}
    heated = [i for i, r in enumerate(building.rooms) if r.heated]
    names = [building.rooms[i].name for i in heated]
    hot = c.meta["hot"]
    top = lambda r: r.theta_op[hot].max(axis=0)
    bed = lambda r: r.theta_op[hot][23::24].max(axis=0)
    if room is None or room not in names:
        room = names[int(np.argmax(top(res["base"])[heated]))]
    i = next(k for k, r in enumerate(building.rooms) if r.name == room)
    show = slice(hot.start - 24, len(c.hour))
    balance = {}
    for k in ("base", "all"):
        q = room_balance(res[k], i, c, night_ventilation if k == "all" else 0.0)
        balance[k] = {key: _r(v[hot].sum()/1000.0/days, 2) for key, v in q.items()}
    r = building.rooms[i]
    A_roof = sum(e.area for e in r.elements if e.to in ("outside", "unheated") and _group(e.construction) == "dach")
    A_win = sum(w.area for w in base.windows if w.room == i)
    return {"rooms": names, "room": room, "peak": float(peak), "night": float(night), "days": days, "F_c": F,
            "theta_e": _r(c.theta_e[show]), "hot": [24, 24*(days + 1)],
            "cases": [{"key": k, "label": lab, "max": _r(top(res[k])[heated]), "bed": _r(bed(res[k])[heated]),
                       "theta": _r(res[k].theta_op[show, i])} for k, lab, _, _ in runs],
            "balance": [{"key": k, "label": lab, "base": balance["base"][k], "all": balance["all"][k]}
                        for k, lab in BALANCE.items()],
            "roof": {"area": _r(A_roof), "per_m2": _r(balance["base"]["dach"]/A_roof, 3)} if A_roof else None,
            "window": {"area": _r(A_win), "per_m2": _r(balance["base"]["sonne"]/A_win, 3)} if A_win else None}


# --- cold -------------------------------------------------------------------------------------------
def _constant(theta_e, days):
    """Overcast days at one temperature."""
    n = 24*days
    z = np.zeros(n)
    return ClimateData(hour=np.arange(n, dtype=float), theta_e=np.full(n, float(theta_e)), phi_e=np.full(n, 0.8),
                       beam=z, diffuse=z.copy(), name=f"konstant {theta_e:g} °C")


def _first_below(theta, limit):
    """Hour (interpolated) at which a falling series first gets below the limit, or None."""
    k = int(np.argmax(theta < limit))
    if not theta[k] < limit:
        return None
    return 0.0 if k == 0 else float(k - 1 + (theta[k - 1] - limit)/(theta[k - 1] - theta[k]))


def _reheat_factor(model, climate, setback, hours, theta_set, power, within, area, gains):
    """Smallest heating power, relative to the steady one, that is back at the set point in time.

    Back means that the area mean of the air is at most 0.5 K below its set point `within` hours after
    the end of the setback. None if eight times the power is not enough.
    """
    k = 24*(len(climate.hour)//24 - 1) + int(hours[1] + within) - 1        # hour that ends at that time

    def ok(f):
        r = simulate(model, climate, setback=(setback, hours), internal_gains=gains, warmup_days=0, theta0=20.0,
                     max_power={n: f*p for n, p in power.items()})
        return float(((theta_set - r.theta_air[k])*area).sum()/area.sum()) <= 0.5

    lo, hi = 1.0, 8.0
    if ok(lo):
        return 1.0
    if not ok(hi):
        return None
    while hi - lo > 0.02:
        mid = 0.5*(lo + hi)
        lo, hi = (lo, mid) if ok(mid) else (mid, hi)
    return hi


def cooling_down(building, radiators=None, climate="mittel", theta_e=-5.0, setback=4.0, start=22, end=6,
                 internal_gains=3.0, days=4):
    """The house without heating on a cold day, and what a night setback brings and costs.

    Outage: after three weeks at the set points and the constant outside temperature the
    heating stops. Overcast, internal gains go on.

    Setback, on such a day: temperature and power over the day for heating that may give
    any power, and the least power that brings the rooms back within 1, 2 and 4 hours.

    Setback, over the standard year: heat, and electricity of a heat pump. In the
    morning every room gets at most `BOOST` times the mean power it needs that day without setback.
    The supply temperature follows from the total power of the hour (`hvac.heating_curve`), and
    from it the COP: the boost in the morning costs efficiency. Without setback the same
    rule holds. The heat pump may heat the water to 60 degC, or to what the coldest day needs.

    Parameters
    ----------
    building : Building
    radiators : dict, optional
        As in `renovation.supply_needed`; default those of the building.
    climate : str
        Key of `climate.STANDARD_YEARS`.
    theta_e : float
        Outside temperature of the cold days, degC.
    setback : float
        K.
    start, end : int
        Hours of the day between which the set point is lowered (over midnight).
    internal_gains : float
        W/m^2.
    days : int
        Days shown after the outage.

    Returns
    -------
    dict
        rooms; outage: mean, coldest, warmest (hourly operative temperature, area mean and two rooms), room_cold,
        room_warm, after (temperature per room after 24 and 72 h), hours16, hours12 (until the mean is below, None
        if later), theta_end (equilibrium of the mean without heating), tau (time constant in h of the
        decay after the first hours) and tau_total (`simulation.time_constant`); night: hours of one day
        from noon with theta, theta0, power and power0 in kW (0: without setback), saving (share of
        the day's heat), lowest; reheat: hours, factor and extra power in kW; year: Q0, Q (kWh of heat),
        W0, W (kWh of electricity), spf0, spf, theta_v (design supply temperature), hp (kW) and boost.
    """
    from .hvac.heat_pump import HeatPump
    from .hvac.heating_curve import HeatingCurve
    start, end, days = int(start), int(end), int(days)
    if not (12 <= start <= 23 and 1 <= end <= 11):
        raise ValueError("Die Absenkung muss abends beginnen und morgens enden.")
    if not 0 < setback <= 10:
        raise ValueError("Bitte um 0,5 bis 10 K absenken.")
    heated = np.array([r.heated for r in building.rooms])
    theta_set = np.array([r.theta for r in building.rooms])
    if not theta_e < theta_set[heated].min() - 5:
        raise ValueError("Für diese Frage muss es draußen kälter sein.")
    names = [r.name for r in building.rooms]
    area = np.array([r.area for r in building.rooms])*heated
    mean = lambda T: (T @ area)/area.sum()
    model = BuildingModel(building, framed_storage=True)
    kw = {"internal_gains": internal_gains, "warmup_days": 0, "theta0": 20.0}

    # outage: the set point drops out of reach after the lead time
    lead, long = 21, max(days, 10)
    c = _constant(theta_e, lead + long)
    off = np.where(np.arange(len(c.hour)) >= 24*lead, -200.0, 0.0)
    r = simulate(model, c, schedule=off, **kw)
    k0 = 24*lead - 1                                    # the last hour with heating
    T = r.theta_op[k0:]                                 # felt; the air alone drops faster at first
    steady = r.phi_heat[k0]
    free = simulate(model, _constant(theta_e, 120), heating=False, **kw)
    theta_end = float(mean(free.theta_op[-1]))
    Tm = mean(T)
    x = np.arange(12, 97)
    slope = np.polyfit(x, np.log(np.maximum(Tm[x] - theta_end, 1e-6)), 1)[0]
    idx = np.flatnonzero(heated)
    T72 = np.round(T[72, idx], 6)                       # mirrored rooms are equal but for rounding: take the first
    cold, warm = idx[np.argmin(T72)], idx[np.argmax(T72)]
    n = 24*days + 1
    rd = lambda v: None if v is None else _r(v)
    outage = {"mean": _r(Tm[:n], 2), "coldest": _r(T[:n, cold], 2), "warmest": _r(T[:n, warm], 2),
              "room_cold": names[cold], "room_warm": names[warm],
              "after": [{"name": names[i], "h0": _r(T[0, i]), "h24": _r(T[24, i]), "h72": _r(T[72, i])} for i in idx],
              "hours16": rd(_first_below(Tm, 16.0)), "hours12": rd(_first_below(Tm, 12.0)),
              "theta_end": _r(theta_end), "tau": _r(-1.0/slope, 0), "tau_total": _r(time_constant(model), 0)}

    # one cold day with setback, heating without limit
    span = (start, end)
    c = _constant(theta_e, 14)
    s = simulate(model, c, setback=(float(setback), span), **kw)
    a, b = 24*12 + 12, 24*13 + 12                        # noon to noon
    P0, P = float(steady.sum())/1000, s.phi_heat.sum(axis=1)/1000
    night = {"hour": list(range(12, 36)), "theta": _r(mean(s.theta_air)[a:b], 2), "theta0": _r(mean(s.theta_air[a]), 2),
             "power": _r(P[a:b], 2), "power0": _r(P0, 2),
             "saving": _r(1.0 - P[a:b].sum()/(24*P0), 3) if P0 > 0 else 0.0,
             "lowest": _r(mean(s.theta_air)[a:b].min())}
    power = {nm: max(float(p), 1.0) for nm, p in zip(names, steady, strict=True)}
    reheat = []
    for h in (1, 2, 4):
        f = _reheat_factor(model, _constant(theta_e, 7), float(setback), span, theta_set, power, h, area, internal_gains)
        reheat.append({"hours": h, "factor": None if f is None else _r(f, 2),
                       "extra": None if f is None else _r((f - 1)*P0, 1)})

    # the year
    y = _year(climate)
    phi = heat_load(building).phi_HL
    te_d = building.location.theta_e
    tv, _ = supply_needed(building, radiators or default_radiators(building))
    curve = HeatingCurve(tv, tv - 7.0, te_d, 20.0, heating_limit=np.inf)
    plain = simulate(model, y, internal_gains=internal_gains)
    P_day = plain.phi_heat.reshape(-1, 24, len(names)).mean(axis=1)
    cap = np.maximum(BOOST*np.repeat(P_day, 24, axis=0), 5.0*np.maximum(area, 1.0))
    sims = [plain, simulate(model, y, max_power=cap, internal_gains=internal_gains, setback=(float(setback), span))]
    size = heat_pump_size(plain, phi, te_d)
    hp = HeatPump(phi_nominal=1000.0*size, min_modulation=0.3, theta_supply_max=max(60.0, 1.1*tv))
    rows = []
    for q in sims:
        P = q.phi_heat.sum(axis=1)
        supply = curve.supply(20.0 - np.maximum(P, 1e-3)/phi*(20.0 - te_d))
        rows.append(hp.operate(P, q.theta_e, supply))
    (o0, o1) = rows
    year = {"Q0": _r(o0["Q"], 0), "Q": _r(o1["Q"], 0), "W0": _r(o0["W"], 0), "W": _r(o1["W"], 0),
            "spf0": _r(o0["spf"], 2), "spf": _r(o1["spf"], 2), "theta_v": _r(tv), "hp": size,
            "boost": BOOST}
    return {"rooms": [names[i] for i in idx], "theta_e": float(theta_e), "setback": float(setback), "start": start,
            "end": end, "outage": outage, "night": night, "reheat": reheat, "year": year}


# --- one component --------------------------------------------------------------------------------------
def _dynamic(assembly):
    d = dynamic_characteristics(assembly)
    tav, lag = temperature_amplitude_ratio(assembly)
    return {"U": _r(assembly.U, 3), "shift": _r(d.time_shift/3600), "decrement": _r(d.decrement, 3),
            "tav": _r(tav, 4), "lag": _r(lag/3600), "kappa_i": _r(d.kappa_i/1000), "mass": _r(assembly.mass)}


def component_day(assembly, theta_i=26.0, outside=(15.0, 65.0), hour_max=14.0):
    """Time shift and damping of an assembly, and its inner surface on a hot day.

    The outer surface swings between the temperatures `outside` as a cosine with its maximum at
    `hour_max`; the room stays at `theta_i`. Heat flows downwards through a roof then, but the
    surface resistances stay those of the U-value, as DIN EN ISO 13786 wants.

    Parameters
    ----------
    assembly : Assembly
        May be inhomogeneous (`transient.mean_matrix`).
    theta_i : float
        Room temperature, degC.
    outside : (float, float)
        Lowest and highest temperature of the outer surface, degC.
    hour_max : float

    Returns
    -------
    dict
        shift and decrement f (DIN EN ISO 13786, heat flow into the room behind the outside
        temperature; h, -), tav and lag (inner behind outer surface; fraction, h), kappa_i
        (kJ/(m^2 K)), U, mass (kg/m^2); day: hour (0 to 24), outside and inside (surface
        temperatures), q (W/m^2 into the room), peak (highest q), peak_hour and heat (Wh/m^2 in the day);
        window: Wh the sun sends through 1 m^2 of unshaded west window (g_w = 0.5) on a clear day in July;
        compare: the same with other insulants (`INSULANTS`) at the same thickness: key, name and
        the numbers above, with peak; empty without insulation.
    """
    lo, hi = outside
    h = np.arange(0.0, 24.01, 0.5)

    def day(a, p):
        # mean and amplitude pass separately; surface to surface, like the TAV
        U = 1.0/(1.0/a.U - a.R_se)
        q_mean, ts = U*((lo + hi)/2 - theta_i), p["tav"]*(hi - lo)/2
        swing = ts*np.cos(2*np.pi*(h - hour_max - p["lag"])/24.0)
        return theta_i + q_mean*a.R_si + swing, q_mean + swing/a.R_si, q_mean

    p = _dynamic(assembly)
    inside, q, q_mean = day(assembly, p)
    at = (hour_max + p["lag"]) % 24
    out = {**p, "day": {"hour": _r(h), "outside": _r((lo + hi)/2 + (hi - lo)/2*np.cos(2*np.pi*(h - hour_max)/24.0)),
                        "inside": _r(inside, 2), "q": _r(q, 2), "theta_i": theta_i,
                        "peak": _r(q_mean + p["tav"]*(hi - lo)/2/assembly.R_si), "peak_hour": _r(at),
                        "heat": _r(24*q_mean, 0)}, "compare": []}
    c = heat_wave(days=1, before=0, after=0)
    out["window"] = _r(0.5*c.on_surface(90.0, 270.0).sum(), 0)
    db = default_db()
    for key in INSULANTS:
        a = _refill(assembly, lambda m, key=key: db[key])
        if a is None:
            break
        v = _dynamic(a)
        _, _, qm = day(a, v)
        out["compare"].append({"key": key, "name": db[key].name, **v,
                               "peak": _r(qm + v["tav"]*(hi - lo)/2/a.R_si)})
    return out
