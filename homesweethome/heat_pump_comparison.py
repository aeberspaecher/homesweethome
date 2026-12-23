"""Several heat pumps in the same house: electricity, cycling, bivalence, uncovered demand.

`heat_pump_units` does this for the Hauslabor page. `compare_heat_pumps` runs each unit (`homesweethome.hvac.HeatPump`, by formula or
from a file of `homesweethome.hvac.devices`) hour by hour through the same year,
with the same heat demand from `homesweethome.simulation` and the same heating
curve. What differs between the rows is therefore only the unit.

Limits, to be kept in mind when reading the results:

* The values of the makers come from test benches (DIN EN 14511) and are better than
  everyday operation; defrosting is contained only as far as it is in them.
* Cycling is the hours below the smallest capacity and their losses after
  DIN EN 14825. The number of starts follows from the circulating heating water and the buffer
  (`homesweethome.hvac.storage`); radiators, rooms and the controller make it smaller.
* In hours in which the unit cannot reach the supply temperature, the back-up heater
  does all the work. A real system would let the unit preheat the water.
* Hot water is taken as a constant load at `DHW_TEMPERATURE`; it does not reduce the
  capacity left for the rooms. The losses of its tank (drinking water) count only with ``storage.tank``.
* The makers fill gaps in their data differently. Units that lie close
  together must not be ranked.

References
----------
DIN EN 14511:2022, DIN EN 14825:2022. DIN V 4701-10:2003-08 (hot water demand).

Examples
--------
>>> from homesweethome.building import example
>>> from homesweethome.hvac import HeatPump
>>> r = compare_heat_pumps(example("einfamilienhaus_1965"), [HeatPump(12000.0, name="Formel")], theta_v=55)
>>> r["units"][0]["name"], 2.0 < r["units"][0]["spf"] < 4.0
('Formel', True)
"""

import dataclasses

import numpy as np

from .climate import STANDARD_YEARS
from .constants import DHW_DEMAND, HP_HYSTERESIS, HP_RUN_GOOD, HP_RUN_SHORT, HP_SUPPLY_ADVISED
from .heatload import heat_load
from .heating_comparison import PRICES
from .hvac.devices import find_heat_pump, heat_pump_names
from .hvac.heating_curve import HeatingCurve
from .hvac.storage import Storage, heating_starts, heating_water, hot_water_tank, radiator_water, water_for_run
from .planning import _r, _year
from .renovation import _emitters, default_radiators, supply_needed
from .simulation import simulate


def compare_heat_pumps(building, units, theta_v=None, spread=7.0, climate="mittel", backup_max=9000.0,
                       price=PRICES["strom"], hot_water=True, simulation=None, storage=None):
    """The year of each heat pump in a building.

    Parameters
    ----------
    building : Building
    units : sequence of HeatPump
    theta_v : float, optional
        Supply temperature at the design outside temperature, degC. Default what the
        radiators of the building need (`renovation.supply_needed`); a lower one stands
        for larger radiators.
    spread : float
        Supply minus return temperature at the design point, K.
    climate : str
        Key of `climate.STANDARD_YEARS`: "kalt", "mittel" or "warm".
    backup_max : float or None
        Power of the back-up heater, W (often 9 kW); 0 for none, None to keep that of each unit.
    price : float
        Electricity price, EUR/kWh.
    hot_water : bool
        Add the hot water demand of DIN V 4701-10.
    simulation : SimulationResult, optional
        Of the same building and climate, to save time in repeated calls.
    storage : hvac.storage.Storage, optional
        Buffer for the heating water, hot water tank and circulating water; default no tanks. The losses of the buffer
        are added to the heat demand in hours with heating, those of the hot water tank to the hot water.

    Returns
    -------
    dict
        phi_HL (W), theta_v (degC), Q_h, Q_w (kWh/a), water (circulating heating water without buffer, l), buffer_loss
        (kWh/a) and units, for each a dict with
        name, assumptions, W_heat (unit), W_backup, W_dhw, W (sum, kWh/a), cost (EUR/a),
        spf (heating with back-up heater), spf_total (with hot water), bivalence
        (degC; None if the unit covers the load everywhere down to 10 K below the design
        temperature, nan if nowhere), backup_hours, backup_need (W, the largest gap, that is the size of back-up
        heater that would close it), unmet (kWh/a), unmet_hours, too_hot_hours (supply
        temperature out of reach), cycling_hours, cycling_loss (kWh/a of electricity), heating (`heating_starts`),
        water_good (`water_for_run`, l), tank (`hot_water_tank`), minimum_assumed (the smallest capacity is not from
        the maker) and
        hours, the result of `HeatPump.operate` for plots.
    """
    te_d = building.location.theta_e
    if theta_v is None:
        theta_v = supply_needed(building, default_radiators(building))[0]
    sim = simulation or simulate(building, _year(climate))
    curve = HeatingCurve(theta_v, theta_v - spread, te_d, 20.0)
    phi = heat_load(building).phi_HL
    Q_w = DHW_DEMAND*building.heated_area if hot_water else 0.0
    st = storage or Storage()
    water = heating_water(phi, theta_v, theta_v - spread) if st.water is None else float(st.water)
    te = np.asarray(sim.theta_e)
    house = sim.phi_heat.sum(axis=1)
    tv = np.where(house > 0, np.asarray(curve.supply(te)) + st.lift, curve.theta_i)
    loss = np.where(house > 0, st.buffer_loss(tv), 0.0)
    out = []
    for unit in units:
        if backup_max is not None:
            unit = dataclasses.replace(unit, backup_max=float(backup_max))
        o = unit.operate(house + loss, te, tv)
        o["theta_supply"] = tv
        tank = hot_water_tank(unit, Q_w, te, st) if Q_w else hot_water_tank(unit, 0.0, te, Storage())
        W_w = unit.hot_water_electricity(Q_w + tank["loss"], te)
        useful = float(house.sum()/1000 - o["unmet_heat"])
        gap = o["backup_heat"] + o["unmet"]
        biv = unit.bivalence_point(phi, te_d, curve=curve)
        W = float(o["W"]) + W_w
        out.append({"name": unit.name, "assumptions": list(unit.assumptions),
                    "W_heat": float(o["hp_electricity"].sum())/1000, "W_backup": float(o["backup_heat"].sum())/1000,
                    "W_dhw": W_w, "W": W, "cost": W*price, "spf": useful/float(o["W"]),
                    "spf_total": (useful + Q_w)/W,
                    "bivalence": None if biv <= te_d - 10 + 1e-9 else float(biv),
                    "backup_hours": int((gap > 0).sum()), "backup_need": float(gap.max()),
                    "unmet": float(o["unmet_heat"]), "unmet_hours": int((o["unmet"] > 0).sum()),
                    "too_hot_hours": int(o["too_hot"].sum()), "cycling_hours": o["cycling_hours"],
                    "cycling_loss": o["cycling_loss"], "hours": o,
                    "heating": heating_starts(o, water + st.buffer, st.hysteresis),
                    "water_good": water_for_run(o, hysteresis=st.hysteresis), "tank": tank,
                    "minimum_assumed": unit.performance is None or not getattr(unit.map, "min_rows", True)})
    return {"phi_HL": phi, "theta_v": float(theta_v), "Q_h": sim.Q_h, "Q_w": Q_w, "water": water,
            "buffer_loss": float(loss.sum())/1000, "units": out}


#: Buffers for heating water compared by `heat_pump_units`, l.
BUFFERS = (0.0, 50.0, 100.0, 200.0, 300.0, 500.0, 1000.0)
#: Capacity over heat load at the design point between which `heat_pump_units` calls a unit fitting.
FITTING = (0.5, 1.5)


def heat_pump_units(building, units=None, own=(), radiators=None, theta_v=None, climate="mittel", backup=9.0,
                    price=PRICES["strom"], hot_water=True, fitting=True, buffer=0.0, parallel=False, lift=3.0, water=None, hysteresis=HP_HYSTERESIS,
                    tank=0.0):
    """`compare_heat_pumps` as a dict for the Hauslabor page, with the electricity in all standard years.

    Parameters
    ----------
    building, theta_v, climate, price, hot_water
        As in `compare_heat_pumps`.
    units : list of str, optional
        Names of shipped units (`hvac.devices.heat_pump_names`); default all.
    own : list of str
        Own units, each the text of a YAML file (`hvac.devices`).
    radiators : dict, optional
        As in `renovation.supply_needed`; default those of the building.
    backup : float
        Back-up heater, kW.
    fitting : bool
        Leave out shipped units that cannot reach the supply temperature at the design point, and those
        whose capacity there is outside `FITTING` times the heat load. The size is judged at no more than
        `constants.HP_SUPPLY_ADVISED`, like the proposal of `planning.heat_pump_size`, so that hot water does not
        make a unit look too small. If none is left, the one that comes closest stays. Own units always stay.
    buffer, tank : float
        Buffer for heating water and tank for hot drinking water, l; 0 for none.
    parallel : bool
        The buffer separates unit and radiators: the unit runs `lift` kelvins hotter (assumption, mixing).
    water, hysteresis
        As in `hvac.storage.Storage`.

    Returns
    -------
    dict
        phi_HL (W), theta_v (degC), room (that sets it, "" if theta_v was given), Q_h, Q_w (kWh/a), theta_e (design),
        left_out (names of units of the wrong size), too_cool (name and supply_max of units of the right size that
        do not reach the supply temperature), line (outside temperature, demand in kW, supply temperature), storage (buffer, tank, water in l, buffer_loss in kWh/a,
        hysteresis, lift, sizes in l) and units, by electricity: name,
        key (of a shipped unit) or own (index), reference, assumptions, the numbers of `compare_heat_pumps` in kWh/a, EUR/a and kW,
        years ({standard year: kWh/a}), minimum_assumed, heating (`hvac.storage.heating_starts` with buffer_good, the buffer in l for
        runs of `constants.HP_RUN_GOOD` minutes, and sizes: starts, W and shortest run for the buffers of storage.sizes),
        tank (`hvac.storage.hot_water_tank`), supply_max (at the design point) and capacity and minimum over the outside
        temperature of line in kW (None where the supply temperature is out of reach).
    """
    pick = [({"key": n}, find_heat_pump({"name": n})) for n in (heat_pump_names() if units is None else units)]
    mine = [({"own": i}, find_heat_pump({"yaml": text})) for i, text in enumerate(own)]
    if not pick and not mine:
        raise ValueError("Bitte mindestens ein Gerät auswählen.")
    room = ""
    if theta_v in (None, ""):
        theta_v, room = supply_needed(building, radiators or default_radiators(building))
    theta_v, te_d = float(theta_v), building.location.theta_e
    if not 25 <= theta_v <= 90 or not float(backup) >= 0 or not float(price) > 0:
        raise ValueError("Der Vorlauf muss zwischen 25 und 90 °C liegen, Heizstab und Preis dürfen nicht negativ sein.")
    try:
        st = Storage(float(buffer), None if water in (None, "") else float(water), float(hysteresis),
                     float(lift) if parallel and float(buffer) > 0 else 0.0, float(tank))
    except (TypeError, ValueError):
        raise ValueError("Bitte bei den Speichern Zahlen eintragen.") from None
    if not (0 <= st.buffer <= 5000 and 0 <= st.tank <= 5000 and 1 <= st.hysteresis <= 20 and 0 <= st.lift <= 20
            and (st.water is None or 1 <= st.water <= 5000)):
        raise ValueError("Speicher bis 5000 l, Heizwasser 1 bis 5000 l, Schaltdifferenz 1 bis 20 K, Zuschlag 0 bis 20 K.")
    phi = heat_load(building).phi_HL
    if st.water is None:
        # the radiators in place stay after a renovation; cooler water needs at least those for it
        rated = sum(e if isinstance(e, (int, float)) else sum(x.phi_n for x in _emitters(e))
                    for e in (radiators or default_radiators(building)).values())
        st = dataclasses.replace(st, water=max(radiator_water(rated), heating_water(phi, theta_v, theta_v - 7.0)))
    left_out, too_cool = [], []
    if fitting and pick:
        top = [float(u.map.supply_max(u.source_temperature(te_d))) for _, u in pick]
        ratio = [float(u.capacity(te_d, min(theta_v, HP_SUPPLY_ADVISED)))/phi for _, u in pick]
        size = [FITTING[0] <= r <= FITTING[1] for r in ratio]
        ok = [s and t >= theta_v - 0.5 for s, t in zip(size, top, strict=True)]
        if not any(ok) and not mine:
            ok[min(range(len(pick)), key=lambda i: (not size[i], max(theta_v - top[i], 0.0), abs(np.log(max(ratio[i], 1e-6)))))] = True
        for (_, u), t, s, o in zip(pick, top, size, ok, strict=True):
            if s and not o:
                too_cool.append({"name": u.name, "supply_max": _r(t)})
            elif not o:
                left_out.append(u.name)
        pick = [p for p, o in zip(pick, ok, strict=True) if o]
    chosen = pick + mine
    sims = {k: simulate(building, _year(k)) for k in STANDARD_YEARS}

    def year(k, storage):
        return compare_heat_pumps(building, [u for _, u in chosen], theta_v, climate=k, backup_max=1000*float(backup),
                                  price=float(price), hot_water=hot_water, simulation=sims[k], storage=storage)

    run = {k: year(k, st) for k in STANDARD_YEARS}
    now = run[climate]
    sizes = sorted({*BUFFERS, st.buffer})
    # without a buffer nothing mixes
    sweep = [year(climate, dataclasses.replace(st, buffer=v, lift=st.lift if v else 0.0))["units"] for v in sizes]
    curve = HeatingCurve(theta_v, theta_v - 7.0, te_d, 20.0)
    x = np.arange(te_d - 3, 16.0, 1.0)
    tv = np.asarray(curve.supply(x))
    heating_hours = None
    rows = []
    for i, ((ident, unit), r) in enumerate(zip(chosen, now["units"], strict=True)):
        o = r["hours"]
        heating_hours = heating_hours or max(int((o["hp_heat"] + o["backup_heat"] + o["unmet"] > 0).sum()), 1)
        reach = unit.map.supply_max(unit.source_temperature(x)) >= tv
        over = lambda v, reach=reach: [_r(float(a)/1000, 2) if ok else None for a, ok in zip(v, reach, strict=True)]
        ref = {k: str(unit.reference[k]) for k in ("title", "url") if unit.reference.get(k)}
        if not ref.get("url", "").startswith(("https://", "http://")):
            ref.pop("url", None)
        biv = r["bivalence"]
        rows.append({**ident, "name": r["name"], "reference": ref, "assumptions": r["assumptions"],
                     **{k: _r(r[k], 0) for k in ("W", "W_heat", "W_backup", "W_dhw", "cost", "unmet", "cycling_loss")},
                     "spf": _r(r["spf"], 2), "spf_total": _r(r["spf_total"], 2),
                     # None: covers everything; "nie": nowhere
                     "bivalence": biv if biv is None else "nie" if np.isnan(biv) else _r(biv),
                     "backup_need": _r(r["backup_need"]/1000), "backup_hours": r["backup_hours"],
                     "too_hot_hours": r["too_hot_hours"], "cycling_share": _r(r["cycling_hours"]/heating_hours, 2),
                     "minimum_assumed": r["minimum_assumed"],
                     "heating": {**{k: _r(v, 2) if v is not None else None for k, v in r["heating"].items()},
                                 "buffer_good": _r(max(r["water_good"] - now["water"], 0.0), 0),
                                 "sizes": [{"starts": _r(s[i]["heating"]["starts"], 0), "W": _r(s[i]["W"], 0),
                                            "run_shortest": _r(s[i]["heating"]["run_shortest"] or 0.0)} for s in sweep]},
                     "tank": {k: _r(v, 2) for k, v in r["tank"].items()},
                     "years": {k: _r(v["units"][i]["W"], 0) for k, v in run.items()},
                     "supply_max": _r(float(unit.map.supply_max(unit.source_temperature(te_d)))),
                     "capacity": over(unit.capacity(x, tv)),
                     "minimum": over(unit.map.min_capacity(unit.source_temperature(x), tv))})
    rows.sort(key=lambda r: r["W"] + r["unmet"])
    return {"phi_HL": _r(phi, 0), "theta_v": _r(theta_v), "room": room, "theta_e": _r(te_d), "backup": float(backup),
            "storage": {"buffer": st.buffer, "tank": st.tank if hot_water else 0.0, "water": _r(now["water"], 0),
                        "buffer_loss": _r(now["buffer_loss"], 0), "hysteresis": st.hysteresis, "lift": st.lift,
                        "sizes": sizes, "run_short": HP_RUN_SHORT, "run_good": HP_RUN_GOOD},
            "Q_h": _r(now["Q_h"], 0), "Q_w": _r(now["Q_w"], 0), "left_out": left_out, "too_cool": too_cool,
            "line": {"theta_e": _r(x), "theta_v": _r(tv), "demand": _r(np.maximum(phi*(15 - x)/(15 - te_d), 0)/1000, 2)},
            "units": rows}
