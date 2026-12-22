"""Several heat pumps in the same house: electricity, cycling, bivalence, uncovered demand.

`compare_heat_pumps` runs each unit (`homesweethome.hvac.HeatPump`, by formula or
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

from .constants import DHW_DEMAND, DHW_TEMPERATURE
from .heatload import heat_load
from .heating_comparison import PRICES
from .hvac.heat_pump import seasonal_performance
from .hvac.heating_curve import HeatingCurve
from .planning import _year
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
        Standard year "kühl", "mittel" or "mild" (`climate.standard_year`).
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
        limit = unit.map.supply_max(unit.source_temperature(te))
        if Q_w and np.any(limit < DHW_TEMPERATURE):
            # what the unit cannot reach is heated electrically
            cop = np.where(limit < DHW_TEMPERATURE, 1.0, unit.cop(DHW_TEMPERATURE, te))
        else:
            cop = unit.cop(DHW_TEMPERATURE, te)
        W_w = float(np.mean(Q_w/cop))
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
