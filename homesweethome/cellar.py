"""Does airing dry an unheated cellar, or wet it?

In winter the outside air is cold and holds little water: warmed in the cellar it takes
moisture up, airing dries. In summer the outside air holds more water than the cellar
air, although its relative humidity is lower: cooled in the cellar it nears saturation,
and on walls colder than its dew point water condenses. The dew points decide, not the
relative humidities and not the time of day.

* `airing_now`: four readings (temperature and relative humidity inside and outside)
  give yes, no, or no matter.
* `outside_air_in_cellar`: the relative humidity the outside air takes on in the cellar.
* `cellar_temperature`: the year of an unheated cellar as a sine that lags the outside air.
* `cellar_balance`: water balance of a cellar whose surfaces store moisture.
* `cellar_year`: habits of airing compared over a year, for the Hauslabor page.

The balance has one state, the moisture w of the surface layer of walls, floor and
ceiling, in equilibrium with the relative humidity phi of the cellar air,

    M d(phi)/dt = G + q_eff (c_e - c(phi)),   1/q_eff = 1/q + 1/(beta A),

with the outside air flow q, the source G and the exchange beta A between surfaces and air.
The ground is wet and the wall lets water through the slower the damper the cellar already is, so
G = G_70 (1 - phi)/0.3, where G_70 is the water that comes at 70 % relative humidity. It is the effective penetration depth idea with a single layer: the
layer that takes part grows with the length of the cycle, so `STORAGE` is a compromise for
spells of some weeks. The air itself holds a hundredth of that and is left out.
What exceeds saturation at the coldest wall is counted as condensed water; it evaporates
again before the wall dries further.

Left out: airing changes the temperature of the cellar (in winter it cools it, in summer it
warms it), water that rises through the wall when it dries, salts, and heat from pipes or a boiler.
Every wall is at the temperature of the cellar air but for the coldest one.

References
----------
C. Rode et al.: Moisture Buffering of Building Materials. Nordtest project,
Report BYG-DTU R-126, Technical University of Denmark, 2005 (daily buffering).
DIN EN ISO 13788:2013 (surface humidity, 80 % for mould).
DIN EN ISO 13370:2018 (ground temperature lags the outside air by about a month).

Examples
--------
>>> airing_now(16.0, 0.70, 28.0, 0.50)["answer"]        # a summer noon
'no'
>>> airing_now(12.0, 0.70, 2.0, 0.90)["answer"]         # damp, cold winter air
'yes'
"""

import numpy as np

from .constants import MOULD_PHI_CRIT, R_VAPOUR, T_ZERO_CELSIUS
from .moisture import absolute_humidity, dew_point, saturation_pressure, vapour_pressure
from .planning import _envelope, _r, _year

#: Difference of the dew points in K below which the answer is "no matter": about what
#: cheap sensors (0.5 K, 3 % relative humidity) can tell apart.
DEW_POINT_MARGIN = 1.0
#: The coldest wall is this much colder than the cellar air (assumption), K.
WALL_OFFSET = 2.0
#: Moisture stored in the surfaces, kg per m^2 and unit of relative humidity (assumption):
#: about 0.5 g/(m^2 %) in a daily cycle for mineral surfaces (Nordtest), times five for cycles
#: of some 25 days, since the depth grows with the square root of the period.
STORAGE = 0.25
#: Mass transfer coefficient at the surfaces, m/h (Lewis relation with h_c = 2.5 W/(m^2 K)).
BETA = 7.5
#: Air change of a cellar with closed windows, 1/h (assumption).
N_CLOSED = 0.1
#: Clear height of a cellar, m (assumption).
HEIGHT = 2.1
#: Day of the year on which the outside air (climate years of the library) and the cellar are coldest.
COLDEST_DAY = 50
#: The dew point control airs only above this relative humidity in the cellar and above this
#: outside temperature in degC (frost).
CONTROL_PHI, CONTROL_THETA = 0.60, 0.0
#: Relative humidity in the cellar for which the water from walls and floor is stated.
SOURCE_PHI = 0.70


def outside_air_in_cellar(theta_i, theta_e, phi_e):
    """Relative humidity outside air takes on at the cellar temperature (above 1: water condenses)."""
    return vapour_pressure(theta_e, phi_e)/saturation_pressure(theta_i)


def airing_now(theta_i, phi_i, theta_e, phi_e, theta_wall=None):
    """Would airing dry the cellar right now?

    Parameters
    ----------
    theta_i, phi_i : float
        Temperature (degC) and relative humidity (fraction) of the cellar air.
    theta_e, phi_e : float
        The same outside, in the shade.
    theta_wall : float, optional
        Coldest wall of the cellar in degC; default `WALL_OFFSET` below the air.

    Returns
    -------
    dict
        answer ("yes": airing dries, "no": it wets, "even": the dew points differ by less than
        `DEW_POINT_MARGIN`), dew_i, dew_e (dew points in degC), phi_mixed (relative humidity
        of the outside air once it is as cold as the cellar), water (g that 1 m^3 of exchanged
        air carries out, negative: in), theta_wall, phi_wall (humidity at the coldest wall now), mould
        (phi_wall of 80 % or more) and condenses (outside air is damp enough to wet the wall).
    """
    values = [float(v) for v in (theta_i, phi_i, theta_e, phi_e)]
    theta_i, phi_i, theta_e, phi_e = values
    if not (0 < phi_i <= 1 and 0 < phi_e <= 1):
        raise ValueError("Die Luftfeuchte muss zwischen 0 und 100 % liegen.")
    wall = theta_i - WALL_OFFSET if theta_wall is None else float(theta_wall)
    p_i, p_e = float(vapour_pressure(theta_i, phi_i)), float(vapour_pressure(theta_e, phi_e))
    dew_i, dew_e = float(dew_point(p_i)), float(dew_point(p_e))
    d = dew_i - dew_e
    phi_wall = p_i/float(saturation_pressure(wall))
    return {"answer": "yes" if d >= DEW_POINT_MARGIN else "no" if d <= -DEW_POINT_MARGIN else "even",
            "dew_i": dew_i, "dew_e": dew_e, "phi_mixed": float(outside_air_in_cellar(theta_i, theta_e, phi_e)),
            "water": 1000.0*(p_i - p_e)/(R_VAPOUR*(theta_i + T_ZERO_CELSIUS)),
            "theta_wall": wall, "phi_wall": phi_wall, "mould": phi_wall >= MOULD_PHI_CRIT, "condenses": dew_e > wall}


def cellar_temperature(hour, winter=9.0, summer=17.0, coldest_day=COLDEST_DAY):
    """Temperature in degC of an unheated cellar: a sine between its winter and summer extremes."""
    day = np.asarray(hour, dtype=float)/24.0
    return 0.5*(summer + winter) - 0.5*(summer - winter)*np.cos(2*np.pi*(day - coldest_day)/365.0)


def cellar_balance(theta, p_e, flow, source, area, open_when=None, phi0=0.7, wall_offset=WALL_OFFSET):
    """Relative humidity of a cellar whose surfaces store moisture, hour by hour.

    Parameters
    ----------
    theta : array_like
        Temperature of the cellar air, degC.
    p_e : array_like
        Vapour pressure of the outside air, Pa.
    flow : array_like
        Outside air flow for each hour, m^3/h; with `open_when` a pair (closed, open).
    source : float
        Water from walls and floor at a relative humidity of `SOURCE_PHI`, g/h; it falls
        linearly to zero at 100 %.
    area : float
        Surface that stores moisture (walls, floor, ceiling), m^2.
    open_when : callable, optional
        Control: open_when(k, phi) is True if the window is open in hour k at the relative humidity phi.
    phi0 : float
        Relative humidity at the start.
    wall_offset : float
        The coldest wall is this much colder than the air, K.

    Returns
    -------
    phi : ndarray
        Relative humidity of the cellar air at the end of each hour.
    film : ndarray
        Condensed water at the end of each hour, kg.
    removed : ndarray
        Water carried out by the air in each hour, kg (negative: carried in).
    open : ndarray of bool
        Whether the window was open (only with `open_when`).
    """
    theta, p_e = np.asarray(theta, float), np.asarray(p_e, float)
    n, M = len(theta), STORAGE*area
    sat = 1000.0*absolute_humidity(theta, 1.0)                          # g/m^3 at 100 %
    c_e = 1000.0*p_e/(R_VAPOUR*(theta + T_ZERO_CELSIUS))
    top = saturation_pressure(theta - wall_offset)/saturation_pressure(theta)     # the coldest wall is wet
    eff = lambda q: q*BETA*area/(q + BETA*area)
    q = [eff(float(f)) for f in flow] if open_when is not None else eff(np.broadcast_to(np.asarray(flow, float), (n,)))
    phi, film, removed, is_open = np.empty(n), np.empty(n), np.empty(n), np.zeros(n, dtype=bool)
    w = M*min(phi0, float(top[0]))                                   # stored water including the film, kg
    for k in range(n):
        x = min(w/M, top[k])
        if open_when is not None:
            is_open[k] = open_when(k, x)
            qk = q[int(is_open[k])]
        else:
            qk = q[k]
        s = source/(1.0 - SOURCE_PHI)
        gain = (s*(1.0 - x) + qk*(c_e[k] - x*sat[k]))/1000.0        # kg/h at the present humidity
        rate = (s + qk*sat[k])/(1000.0*M)
        if w <= M*top[k] and rate > 0:                              # exact for constant inputs
            gain *= -np.expm1(-rate)/rate
        mean = x + 0.5*gain/M if w <= M*top[k] else x               # for the water balance of the hour
        w = max(w + gain, 0.0)
        phi[k] = min(w/M, top[k])
        film[k] = max(w - M*top[k], 0.0)
        removed[k] = s*(1.0 - mean)/1000.0 - gain
    return phi, film, removed, is_open


def _clock(h, start, end):
    return (h >= start) & (h < end) if start < end else (h >= start) | (h < end)


def cellar_year(building=None, climate="mittel", winter=9.0, summer=17.0, area=None, water=1.0, n_open=2.0,
                theta_wall_offset=WALL_OFFSET):
    """The year of a cellar under different habits of airing.

    Parameters
    ----------
    building : Building, optional
        Gives the floor area of the cellar (the area of its ceiling), if it has one.
    climate : str
        Key of `climate.STANDARD_YEARS`.
    winter, summer : float
        Lowest and highest temperature of the cellar in the year, degC.
    area : float, optional
        Floor area of the cellar in m^2; default from the building, else 60.
    water : float
        Water from walls and floor, kg (litres) per day at 70 % relative humidity.
    n_open : float
        Air change with open windows, 1/h.
    theta_wall_offset : float
        The coldest wall is this much colder than the air, K.

    Returns
    -------
    dict
        area, volume, months (lists of 12: theta of the cellar, dew_e as mean outside dew point,
        dries as the share of hours in which outside air would stay below 70 % in the cellar), field
        (12 rows of 8 three-hour means: relative humidity of outside air in the cellar) and habits: for each
        of "zu", "tag" (open 10 to 18 h), "nacht" (22 to 7 h), "immer" and "taupunkt" (open only when it dries)
        the monthly mean humidity in the room (phi) and at the coldest wall (phi_wall), days with a daily mean of 80 %
        or more at that wall (mould_days), days with condensed water (wet_days), open_hours, and the
        litres carried out in the year (out) and from June to August (out_summer).
    """
    winter, summer, water, n_open = float(winter), float(summer), float(water), float(n_open)
    offset = float(theta_wall_offset)
    if area in (None, ""):
        env = _envelope(building) if building is not None else {}
        found = sum(v[1] for k, v in env.items() if "keller" in k)
        area, given = (found, "house") if found > 0 else (60.0, "assumed")
    else:
        area, given = float(area), "input"
    if summer < winter:
        raise ValueError("Der Keller ist im Sommer mindestens so warm wie im Winter.")
    if not area > 0 or water < 0 or n_open < N_CLOSED or offset < 0:
        raise ValueError(f"Fläche, Wasser und Luftwechsel müssen positiv sein, der Luftwechsel mindestens {N_CLOSED:g}.")
    c = _year(climate)
    month, h = c.month(), np.asarray(c.hour) % 24
    theta = cellar_temperature(c.hour, winter, summer)
    p_e = vapour_pressure(c.theta_e, c.phi_e)
    sat = saturation_pressure(theta)
    V = HEIGHT*area
    surface = 2*area + 4*np.sqrt(area)*HEIGHT
    closed, opened = N_CLOSED*V, n_open*V
    dew_e = dew_point(p_e)
    mixed = p_e/sat

    def control(k, phi):
        k %= len(sat)
        return bool(phi > CONTROL_PHI and c.theta_e[k] > CONTROL_THETA
                    and dew_point(phi*sat[k]) - dew_e[k] >= DEW_POINT_MARGIN)

    habits = {"zu": ("immer zu", np.zeros(len(h), bool)), "tag": ("tagsüber offen, 10 bis 18 Uhr", _clock(h, 10, 18)),
              "nacht": ("nachts offen, 22 bis 7 Uhr", _clock(h, 22, 7)), "immer": ("immer offen", np.ones(len(h), bool)),
              "taupunkt": ("nur offen, wenn es trocknet", None)}
    wall = sat/saturation_pressure(theta - offset)
    summer_hours = (month >= 6) & (month <= 8)
    out = []
    for key, (label, is_open) in habits.items():
        # two years in a row: the first one only settles the walls
        t2, p2 = np.tile(theta, 2), np.tile(p_e, 2)
        if is_open is None:
            flow, rule = (closed, opened), control
        else:
            flow, rule = np.tile(np.where(is_open, opened, closed), 2), None
        phi, film, removed, on = (v[len(h):] for v in cellar_balance(
            t2, p2, flow, 1000.0*water/24.0, surface, rule, wall_offset=offset))
        on = on if is_open is None else is_open
        at_wall = phi*wall
        out.append({"key": key, "label": label, "phi": _r(c.monthly_mean(phi), 3), "phi_wall": _r(c.monthly_mean(at_wall), 3),
                    "mould_days": int((at_wall.reshape(-1, 24).mean(axis=1) >= MOULD_PHI_CRIT).sum()),
                    "wet_days": int((film.reshape(-1, 24).max(axis=1) > 0).sum()),
                    "open_hours": int(on.sum()), "out": _r(removed.sum(), 0), "out_summer": _r(removed[summer_hours].sum(), 0)})
    field = [[float(mixed[(month == m) & (h//3 == s)].mean()) for s in range(8)] for m in range(1, 13)]
    return {"area": _r(area, 0), "area_from": given, "volume": _r(V, 0), "winter": winter, "summer": summer, "water": water,
            "n_open": n_open, "n_closed": N_CLOSED, "wall_offset": offset, "climate": climate,
            "months": {"theta": _r(c.monthly_mean(theta)), "dew_e": _r(c.monthly_mean(dew_e)),
                       "dries": _r(c.monthly_mean(mixed < 0.70), 2)},
            "field": [_r(row, 2) for row in field], "habits": out}
