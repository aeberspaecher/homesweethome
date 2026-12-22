"""Several heat pumps in the same house: electricity, cycling, bivalence, uncovered demand.

`heat_pump_units` does this for the Hauslabor page. `compare_heat_pumps` runs each unit (`homesweethome.hvac.HeatPump`, by formula or
from a file of `homesweethome.hvac.devices`) hour by hour through the same year,
with the same heat demand from `homesweethome.simulation` and the same heating
curve. What differs between the rows is therefore only the unit.

Limits, to be kept in mind when reading the results:

* The values of the makers come from test benches (DIN EN 14511) and are better than
  everyday operation; defrosting is contained only as far as it is in them.
* Cycling is the hours below the smallest capacity and their losses after
  DIN EN 14825. The number of starts depends on water volume, buffer and control.
* In hours in which the unit cannot reach the supply temperature, the back-up heater
  does all the work. A real system would let the unit preheat the water.
* Hot water is taken as a constant load at `DHW_TEMPERATURE`; it does not reduce the
  capacity left for the rooms.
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
from .constants import DHW_DEMAND
from .heatload import heat_load
from .heating_comparison import PRICES
from .hvac.devices import find_heat_pump, heat_pump_names
from .hvac.heat_pump import seasonal_performance
from .hvac.heating_curve import HeatingCurve
from .planning import _r, _year
from .renovation import default_radiators, supply_needed
from .simulation import simulate


def compare_heat_pumps(building, units, theta_v=None, spread=7.0, climate="mittel", backup_max=9000.0,
                       price=PRICES["strom"], hot_water=True, simulation=None):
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

    Returns
    -------
    dict
        phi_HL (W), theta_v (degC), Q_h, Q_w (kWh/a) and units, for each a dict with
        name, assumptions, W_heat (unit), W_backup, W_dhw, W (sum, kWh/a), cost (EUR/a),
        spf (heating with back-up heater), spf_total (with hot water), bivalence
        (degC; None if the unit covers the load everywhere down to 10 K below the design
        temperature, nan if nowhere), backup_hours, backup_need (W, the largest gap, that is the size of back-up
        heater that would close it), unmet (kWh/a), unmet_hours, too_hot_hours (supply
        temperature out of reach), cycling_hours, cycling_loss (kWh/a of electricity) and
        hours, the result of `HeatPump.operate` for plots.
    """
    te_d = building.location.theta_e
    if theta_v is None:
        theta_v = supply_needed(building, default_radiators(building))[0]
    sim = simulation or simulate(building, _year(climate))
    curve = HeatingCurve(theta_v, theta_v - spread, te_d, 20.0)
    phi = heat_load(building).phi_HL
    Q_w = DHW_DEMAND*building.heated_area if hot_water else 0.0
    out = []
    for unit in units:
        if backup_max is not None:
            unit = dataclasses.replace(unit, backup_max=float(backup_max))
        o = seasonal_performance(sim, unit, curve)
        te = np.asarray(sim.theta_e)
        W_w = unit.hot_water_electricity(Q_w, te)
        gap = o["backup_heat"] + o["unmet"]
        biv = unit.bivalence_point(phi, te_d, curve=curve)
        W = float(o["W"]) + W_w
        out.append({"name": unit.name, "assumptions": list(unit.assumptions),
                    "W_heat": float(o["hp_electricity"].sum())/1000, "W_backup": float(o["backup_heat"].sum())/1000,
                    "W_dhw": W_w, "W": W, "cost": W*price, "spf": float(o["spf"]),
                    "spf_total": float(o["Q"] - o["unmet_heat"] + Q_w)/W,
                    "bivalence": None if biv <= te_d - 10 + 1e-9 else float(biv),
                    "backup_hours": int((gap > 0).sum()), "backup_need": float(gap.max()),
                    "unmet": float(o["unmet_heat"]), "unmet_hours": int((o["unmet"] > 0).sum()),
                    "too_hot_hours": int(o["too_hot"].sum()), "cycling_hours": o["cycling_hours"],
                    "cycling_loss": o["cycling_loss"], "hours": o})
    return {"phi_HL": phi, "theta_v": float(theta_v), "Q_h": sim.Q_h, "Q_w": Q_w, "units": out}


#: Capacity over heat load at the design point between which `heat_pump_units` calls a unit fitting.
FITTING = (0.5, 1.5)


def heat_pump_units(building, units=None, own=(), radiators=None, theta_v=None, climate="mittel", backup=9.0,
                    price=PRICES["strom"], hot_water=True, fitting=True):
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
        Leave out shipped units whose capacity at the design point is outside `FITTING` times the
        heat load. If none is left, the closest one stays. Own units always stay.

    Returns
    -------
    dict
        phi_HL (W), theta_v (degC), room (that sets it, "" if theta_v was given), Q_h, Q_w (kWh/a), theta_e (design),
        left_out (names), line (outside temperature, demand in kW, supply temperature) and units, by electricity: name,
        key (of a shipped unit) or own (index), reference, assumptions, the numbers of `compare_heat_pumps` in kWh/a, EUR/a and kW,
        years ({standard year: kWh/a}), supply_max (at the design point) and capacity and minimum over the outside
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
    phi = heat_load(building).phi_HL
    left_out = []
    if fitting and pick:
        ratio = [float(u.capacity(te_d, theta_v))/phi for _, u in pick]
        ok = [FITTING[0] <= r <= FITTING[1] for r in ratio]
        if not any(ok) and not mine:
            ok[int(np.argmin(np.abs(np.log(np.maximum(ratio, 1e-6)))))] = True
        left_out = [u.name for (_, u), o in zip(pick, ok, strict=True) if not o]
        pick = [p for p, o in zip(pick, ok, strict=True) if o]
    chosen = pick + mine
    run = {k: compare_heat_pumps(building, [u for _, u in chosen], theta_v, climate=k, backup_max=1000*float(backup),
                                 price=float(price), hot_water=hot_water) for k in STANDARD_YEARS}
    now = run[climate]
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
                     "years": {k: _r(v["units"][i]["W"], 0) for k, v in run.items()},
                     "supply_max": _r(float(unit.map.supply_max(unit.source_temperature(te_d)))),
                     "capacity": over(unit.capacity(x, tv)),
                     "minimum": over(unit.map.min_capacity(unit.source_temperature(x), tv))})
    rows.sort(key=lambda r: r["W"] + r["unmet"])
    return {"phi_HL": _r(phi, 0), "theta_v": _r(theta_v), "room": room, "theta_e": _r(te_d), "backup": float(backup),
            "Q_h": _r(now["Q_h"], 0), "Q_w": _r(now["Q_w"], 0), "left_out": left_out,
            "line": {"theta_e": _r(x), "theta_v": _r(tv), "demand": _r(np.maximum(phi*(15 - x)/(15 - te_d), 0)/1000, 2)},
            "units": rows}
