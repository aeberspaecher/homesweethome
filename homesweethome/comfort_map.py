"""Thermal comfort of every room in every hour of a year: where and when is it how comfortable?

`comfort_year` runs the hourly simulation (`homesweethome.simulation`) and judges
each hour in each room with the predicted mean vote of DIN EN ISO 7730
(`comfort.pmv_ppd`), for the maps of the Hauslabor page. The vote needs more than the
simulation returns:

* The **mean radiant temperature** is the area-weighted mean of the inner surfaces
  (`radiant_temperature`). The surface of an element follows from the heat it takes from
  the room, theta_s = theta_i - q R_si, so that a cold wall or an old window counts.
  Surfaces the building file does not describe (inner walls, intermediate floors,
  furniture) have the temperature of the internal mass.
* The **humidity** is a water balance of the room air with the same outside air flow as
  the heat balance (`room_humidity`): moisture of the residents in, room air out. No
  buffering in plaster and furniture, so peaks are too sharp.
* The **clothing** may change between `CLO_RANGE`, T-shirt and jumper (0.5 to 1.0 clo, the
  summer and winter values of the norm): at home people dress for the room. The vote is
  the one nearest to 0 within that range. A negative vote means too cold even in the
  jumper, a positive one too warm even in the T-shirt.

**Ventilation.** Every room exchanges `air_change` with the outside air, day and night, all
year; it stands for the joints and ordinary window opening together (default of
`simulation.BuildingModel`: max(0.5, n50/20) 1/h). There is no air between rooms, no short
airing and no extract fan. Windows open at night only with `night_ventilation`, from 23 to 6 h
in rooms above 23 degC (and 1 K above the set point) while it is cooler outside.

The person sits still (1.2 met) in still air (0.1 m/s) in the middle of the room, away
from the draught and the cold radiation right at a window. For somebody asleep under a duvet the vote
does not hold.

References
----------
DIN EN ISO 7730:2006, Ergonomie der thermischen Umgebung (PMV, PPD, clothing).
DIN EN ISO 7726:2002 (mean radiant temperature).
DIN EN 16798-1:2022, Eingangsparameter für das Innenraumklima (clothing 0.5 and 1.0 clo).

Examples
--------
>>> from homesweethome.building import example
>>> r = comfort_year(example("einfamilienhaus_1995"))
>>> r["hours"], r["series"]
(8760, ['pmv', 'air', 'radiant', 'rh'])
"""

import base64

import numpy as np

from .comfort import pmv_ppd
from .constants import COMFORT_CATEGORIES, R_SI, R_VAPOUR
from .moisture import absolute_humidity, saturation_pressure
from .planning import _r, _year
from .simulation import BuildingModel, simulate

#: Clothing between which the residents choose, clo (summer and winter value of DIN EN ISO 7730).
CLO_RANGE = (0.5, 1.0)
#: Activity (met) and air speed (m/s): sitting in still air.
ACTIVITY, AIR_SPEED = 1.2, 0.1
#: Bounds of the size of the PMV: up to 0.5 comfortable and up to 0.7 just comfortable (categories B and C of
#: DIN EN ISO 7730, at most 10 and 15 % dissatisfied), then "slightly cool/warm" (vote 1),
#: "cool/warm" (2) and "cold/hot" (3), with the bounds halfway between the votes.
VOTE_LIMITS = (COMFORT_CATEGORIES["B"]["pmv"], COMFORT_CATEGORIES["C"]["pmv"], 1.5, 2.5)
#: A window opens at night when the room is warmer than this (degC) and 1 K above its set point:
#: a bathroom heated to 24 degC keeps its window closed in winter.
NIGHT_THRESHOLD = 23.0
#: Moisture released per person and day, kg (as in `planning.ventilation_check`).
MOISTURE_PER_PERSON = 2.0
#: Scale of the packed integers: stored value = value * scale.
SCALE = {"pmv": 100, "air": 100, "radiant": 100, "rh": 1000}


def surface_area(room):
    """Area of all surfaces around a room (m^2): floor, ceiling and the walls along its perimeter.

    The perimeter comes from the outline, else from a square of the same floor area.
    """
    if room.outline:
        p = np.asarray(room.outline, dtype=float)
        perimeter = float(np.hypot(*(np.roll(p, -1, axis=0) - p).T).sum())
    else:
        perimeter = 4.0*np.sqrt(room.area)
    return 2.0*room.area + perimeter*room.volume/room.area


def radiant_temperature(result, climate):
    """Hourly mean radiant temperature of every room, array (n_hours, n_rooms), degC.

    Parameters
    ----------
    result : SimulationResult
        With `store_states`, without shutters.
    climate : ClimateData
        The one of the simulation.
    """
    m = result.model
    U, _ = m.boundary_temperatures(climate)
    # an element may have several conductances (thermal bridges): add up their heat first
    heat, elements = {}, {}
    for i, e, other, G in m.links:
        T_o = U[m.boundaries.index(other)] if other in m.boundaries else result.states[:, m.net.index(other)]
        key = (i, id(e))
        elements[key] = e
        heat[key] = heat.get(key, 0.0) + G*(result.theta_air[:, i] - T_o)
    area = np.zeros(len(m.rooms))
    total = np.zeros_like(result.theta_air)
    for (i, _), e in elements.items():
        a = e.construction.assembly
        R_si = a.R_si if a is not None else R_SI["horizontal"]
        total[:, i] += e.area*result.theta_air[:, i] - R_si*heat[i, id(e)]
        area[i] += e.area
    rest = np.maximum([surface_area(r) for r in m.rooms] - area, 0.0)
    inside = np.where(m.has_mass, result.theta_mass, result.theta_air)
    return (total + rest*inside)/(area + rest)


def room_humidity(theta_air, air_change, v_e, source):
    """Hourly relative humidity of the room air from its water balance.

    dv/dt = n (v_e - v) + g, implicit Euler with steps of one hour, started in the steady
    state of the first hour; what exceeds saturation condenses.

    Parameters
    ----------
    theta_air, air_change : ndarray (n_hours, n_rooms)
        Air temperature (degC) and exchange with the outside air (1/h).
    v_e : ndarray (n_hours,)
        Vapour concentration of the outside air, kg/m^3.
    source : ndarray (n_rooms,)
        Moisture released per room volume, kg/(m^3 h).

    Returns
    -------
    ndarray (n_hours, n_rooms)
        Fraction, at most 1.
    """
    T = np.asarray(theta_air, dtype=float)
    sat = saturation_pressure(T)/(R_VAPOUR*(T + 273.15))
    out = np.empty_like(T)
    v = v_e[0] + source/air_change[0]
    for k in range(len(T)):
        v = np.minimum((v + air_change[k]*v_e[k] + source)/(1.0 + air_change[k]), sat[k])
        out[k] = v
    return out/sat


def dressed_vote(theta_air, theta_r, rh, clo=CLO_RANGE, met=ACTIVITY, v=AIR_SPEED):
    """PMV of a person who dresses for the room within the range `clo`: the vote nearest to 0.

    Examples
    --------
    >>> [round(float(dressed_vote(t, t, 0.5)), 1) for t in (17.0, 23.0, 29.0)]
    [-1.0, 0.0, 1.3]
    """
    light = pmv_ppd(theta_air, theta_r, v, rh, met, clo[0])[0]
    warm = pmv_ppd(theta_air, theta_r, v, rh, met, clo[1])[0]
    lo, hi = np.minimum(light, warm), np.maximum(light, warm)
    return np.clip(0.0, lo, hi)


def comfort_year(building, climate="mittel", air_change=None, night_ventilation=0.0, shading=None,
                 persons=3, internal_gains=3.0):
    """Comfort of all heated rooms in every hour of a standard year.

    Parameters
    ----------
    building : Building
    climate : {"kalt", "mittel", "warm"}
        Standard year (`climate.standard_year`).
    air_change : float, optional
        Exchange with the outside air in 1/h, all rooms, all year; default max(0.5, n50/20).
    night_ventilation : float
        Air change in 1/h with windows open at night (23 to 6 h, rooms above 23 degC); 0: closed.
    shading : str, optional
        Solar protection, a key of `windows.SHADING`; default none.
    persons : float
        They release 2 kg of moisture a day each, spread over the heated floor area.
    internal_gains : float
        W/m^2 of floor area.

    Returns
    -------
    dict
        hours, series and data: the packed numbers, base64 of little-endian int16 in the order
        series, room, hour, with `scale` (pmv; air and radiant temperature in degC; rh as a
        fraction); theta_e and rh_e (outside, per hour, packed the same way in `outside`);
        limits (`VOTE_LIMITS`); rooms: name, theta_set (degC) and share: fraction of the hours that
        are too cold, comfortable, just comfortable ("fair") and too warm; house: the same
        shares, weighted by floor area; and the assumptions air_change (1/h), n50,
        night_ventilation, shading, persons, moisture (kg/d).
    """
    from .windows import SHADING
    night_ventilation, persons = float(night_ventilation or 0.0), float(persons)
    if air_change is not None and not 0.05 <= float(air_change) <= 20:
        raise ValueError("Der Luftwechsel muss zwischen 0,05 und 20 je Stunde liegen.")
    if night_ventilation < 0 or persons < 0:
        raise ValueError("Luftwechsel und Personenzahl dürfen nicht negativ sein.")
    c = _year(climate)
    model = BuildingModel(building, air_change=None if air_change is None else float(air_change),
                          framed_storage=True)
    res = simulate(model, c, shading=SHADING[shading] if shading else None,
                   night_ventilation=night_ventilation or None,
                   night_threshold=np.maximum(NIGHT_THRESHOLD, [r.theta + 1.0 for r in model.rooms]), internal_gains=internal_gains, store_states=True)
    t_r = radiant_temperature(res, c)
    n = np.where(res.night_ventilation, np.maximum(night_ventilation, model.air_change), model.air_change)
    moisture = MOISTURE_PER_PERSON*persons
    height = np.array([r.volume/r.area for r in model.rooms])
    source = np.array([r.heated for r in model.rooms])*moisture/24.0/building.heated_area/height
    v_e = absolute_humidity(np.asarray(c.theta_e), np.asarray(c.phi_e))
    rh = room_humidity(res.theta_air, n, v_e, source)
    heated = [i for i, r in enumerate(model.rooms) if r.heated]
    series = {"pmv": dressed_vote(res.theta_air, t_r, rh)[:, heated], "air": res.theta_air[:, heated],
              "radiant": t_r[:, heated], "rh": rh[:, heated]}
    pmv = series["pmv"]
    good, fair = VOTE_LIMITS[:2]
    size = np.abs(pmv)
    share = np.array([v.mean(axis=0) for v in (pmv < -fair, size <= good, (size > good) & (size <= fair), pmv > fair)])
    area = np.array([model.rooms[i].area for i in heated])
    keys = ("cold", "good", "fair", "warm")
    return {"hours": len(pmv), "series": list(series), "scale": SCALE,
            "data": _pack([v.T*SCALE[k] for k, v in series.items()]),
            "outside": _pack([np.asarray(c.theta_e)*SCALE["air"], np.asarray(c.phi_e)*SCALE["rh"]]),
            "limits": list(VOTE_LIMITS),
            "rooms": [{"name": model.rooms[i].name, "theta_set": model.rooms[i].theta,
                       "share": dict(zip(keys, _r(share[:, k], 4), strict=True))} for k, i in enumerate(heated)],
            "house": dict(zip(keys, _r(share @ area/area.sum(), 4), strict=True)),
            "air_change": _r(np.average(model.air_change[heated], weights=[model.rooms[i].volume for i in heated]), 2),
            "n50": building.n50, "night_ventilation": night_ventilation, "shading": shading,
            "persons": persons, "moisture": moisture}


def _pack(arrays):
    """Base64 of the arrays as little-endian int16, one after the other."""
    x = np.clip(np.rint(np.asarray(arrays, dtype=float)), -32768, 32767).astype("<i2")
    return base64.b64encode(x.tobytes()).decode("ascii")


def unpack(text, shape):
    """The integers of a packed series (`comfort_year`) as an array of the given shape."""
    return np.frombuffer(base64.b64decode(text), dtype="<i2").reshape(shape)
