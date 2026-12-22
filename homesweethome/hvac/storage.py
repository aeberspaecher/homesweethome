"""Storage tanks with a heat pump: buffer for the heating water, tank for the drinking water.

The two are different things and never mixed here:

* The **buffer** (Pufferspeicher) holds heating water, the water of the radiators. It makes
  the runs of a cycling heat pump longer.
* The **hot water tank** (Warmwasserspeicher) holds drinking water for taps and showers. It has no effect on
  the cycling in heating operation; each charge is a run of its own.

**Cycling.** If the house needs less than the smallest capacity P of the unit, the unit switches on
and off. While it runs, the surplus P - Q warms the circulating heating water of the volume V by the
hysteresis dT; while it stands still, the house draws the same heat E = rho c V dT again:

    t_on = E/(P - Q),   t_off = E/Q,   starts per hour n = 1/(t_on + t_off) = Q (P - Q)/(E P).

n is largest at Q = P/2 with P/(4 E). Twice the water halves the starts. The run time is the formula of
the DECC report below (p. 17).

Limits: the heat stored in radiators, screed and rooms is left out, so real runs are longer. Many controllers
also hold back the next start for some minutes or wait for a sum of degree minutes; the water
temperature then swings more than dT. The loss of COP in very short runs is not in the
electricity (DIN EN 14825 counts only the time at standstill).

References
----------
EA Technology for DECC: The Effects of Cycling on Heat Pump Performance, 2012.
Delegierte Verordnung (EU) Nr. 812/2013 (standing loss of tanks).

Examples
--------
A house that draws 2 kW from a unit of at least 4 kW with 100 l and 5 K: 1.7 starts per hour, 17 minutes each.

>>> n, run = cycle(2000.0, 4000.0, 100.0, 5.0)
>>> round(float(n), 2), round(float(run), 1)
(1.72, 17.4)
"""

from dataclasses import dataclass

import numpy as np

from ..constants import (DHW_TANK_DRAWN, DHW_TEMPERATURE, HEATING_WATER, HEATING_WATER_OPEN, HP_HYSTERESIS,
                         HP_RUN_GOOD, HP_RUN_SHORT, WATER_HEAT_CAPACITY)
from ..dhw import class_loss, draw_energy, storage_loss


@dataclass(frozen=True)
class Storage:
    """Tanks and heating water of a system with a heat pump.

    Attributes
    ----------
    buffer : float
        Buffer for heating water, l; 0 for none.
    water : float or None
        Heating water that always circulates, without the buffer, l; None: `heating_water`.
    hysteresis : float
        Rise of the water temperature between start and stop, K.
    lift : float
        Kelvins by which the unit must run hotter than the radiators need, because a buffer in parallel mixes
        supply and return; 0 for a buffer in series.
    tank : float
        Hot water tank (drinking water), l; 0 leaves its losses and charges out.
    energy_class : str
        Label of both tanks (`dhw.class_loss`).
    theta_room : float
        Air around the tanks, degC.
    """

    buffer: float = 0.0
    water: float | None = None
    hysteresis: float = HP_HYSTERESIS
    lift: float = 0.0
    tank: float = 0.0
    energy_class: str = "C"
    theta_room: float = 20.0

    def buffer_loss(self, theta):
        """Heat loss of the buffer in W at the water temperature theta (degC)."""
        return np.maximum(storage_loss(class_loss(self.buffer, self.energy_class), theta, self.theta_room), 0.0)


def radiator_water(rated, kind="platte", share=HEATING_WATER_OPEN):
    """Estimate of the circulating water in l of radiators with the rated output `rated` (W, 75/65/20)."""
    return float(share*HEATING_WATER[kind]*rated/1000.0)


def heating_water(phi_HL, theta_v, theta_r, theta_i=20.0, kind="platte", n=1.3, share=HEATING_WATER_OPEN):
    """Estimate of the heating water that always circulates, l.

    The radiators are sized for the heat load phi_HL (W) at theta_v/theta_r, so cooler water means larger
    radiators with more water: rated output (50 K) times `constants.HEATING_WATER`.

    >>> round(heating_water(10000.0, 75.0, 65.0, share=1.0))
    87
    """
    rated = phi_HL*(50.0/((theta_v + theta_r)/2 - theta_i))**n
    return radiator_water(rated, kind, share)


def cycle(demand, minimum, volume, hysteresis=HP_HYSTERESIS):
    """Starts per hour and minutes per run of a unit that cycles.

    Parameters
    ----------
    demand, minimum : array_like
        Heat drawn and smallest capacity, W, with 0 < demand < minimum.
    volume : float
        Circulating heating water with the buffer, l.
    hysteresis : float
        K.
    """
    q, p = np.asarray(demand, float), np.asarray(minimum, float)
    E = WATER_HEAT_CAPACITY*volume*hysteresis          # Wh
    return q*(p - q)/(E*p), 60.0*E/(p - q)


def heating_starts(operation, volume, hysteresis=HP_HYSTERESIS):
    """Starts of the unit for heating in a year.

    Parameters
    ----------
    operation : dict
        Result of `HeatPump.operate` for the hours of a year.
    volume, hysteresis
        As in `cycle`.

    Returns
    -------
    dict
        starts (per year), per_day (mean over the days with heating), most_per_hour, run (mean minutes per start
        in cycling hours, None without cycling), run_shortest (minutes) and short_share (share of the
        cycling starts with runs below `constants.HP_RUN_SHORT`).
    """
    if not volume > 0 or not hysteresis > 0:
        raise ValueError("Wassermenge und Schaltdifferenz müssen größer als 0 sein.")
    hp = np.asarray(operation["hp_heat"], float)
    on, cyc = hp > 0, np.asarray(operation["cycling"], bool)
    n, run = cycle(hp[cyc], np.asarray(operation["minimum"])[cyc], volume, hysteresis)
    # a run without cycling begins once, after a pause
    begins = int((on & ~cyc & ~np.roll(on, 1)).sum())
    starts = float(n.sum()) + begins
    days = max(int(on[:len(on)//24*24].reshape(-1, 24).any(axis=1).sum()), 1)
    out = {"starts": starts, "per_day": starts/days, "most_per_hour": 0.0, "run": None, "run_shortest": None,
           "short_share": 0.0}
    if cyc.any():
        total = max(float(n.sum()), 1e-12)
        out.update(most_per_hour=float(n.max()), run=float((n*run).sum())/total, run_shortest=float(run.min()),
                   short_share=float(n[run < HP_RUN_SHORT].sum())/total)
    return out


def water_for_run(operation, minutes=HP_RUN_GOOD, hysteresis=HP_HYSTERESIS):
    """Circulating heating water in l with which every run lasts at least `minutes`."""
    cyc = np.asarray(operation["cycling"], bool)
    if not cyc.any():
        return 0.0
    surplus = (np.asarray(operation["minimum"]) - np.asarray(operation["hp_heat"]))[cyc].max()
    return float(surplus*minutes/60.0/(WATER_HEAT_CAPACITY*hysteresis))


def hot_water_tank(unit, Q_w, theta_e, storage, theta_hot=DHW_TEMPERATURE):
    """Charges and losses of the hot water tank (drinking water).

    Parameters
    ----------
    unit : HeatPump
    Q_w : float
        Useful heat of the hot water, kWh per year.
    theta_e : array_like
        Outside temperature of the hours of the year, degC.
    storage : Storage
    theta_hot : float
        Water in the tank, degC.

    Returns
    -------
    dict
        loss (kWh/a), charge (kWh per charge), per_day (charges), minutes (mean length of a charge at the
        largest capacity; the rooms get no heat meanwhile).
    """
    if not storage.tank > 0:
        return {"loss": 0.0, "charge": 0.0, "per_day": 0.0, "minutes": 0.0}
    te = np.asarray(theta_e, float)
    loss = float(storage_loss(class_loss(storage.tank, storage.energy_class), theta_hot, storage.theta_room))*8.76
    charge = float(DHW_TANK_DRAWN*draw_energy(storage.tank, theta_hot))
    source = unit.source_temperature(te)
    power = unit.map.capacity(source, np.minimum(theta_hot, unit.map.supply_max(source)))
    return {"loss": loss, "charge": charge, "per_day": (Q_w + loss)/365.0/charge,
            "minutes": float(np.mean(60.0*1000.0*charge/power))}
