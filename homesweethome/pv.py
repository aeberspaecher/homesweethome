"""Photovoltaics in the house: hourly yield, household load, self-consumption.

**Yield.** A PV array of peak power P_p (kWp, at 1000 W/m^2 and 25 degC
cell temperature) on a plane with the irradiance G delivers

    P = P_p G/1000 PR (1 + gamma (theta_c - 25 degC)),

with the performance ratio PR for all losses except temperature (inverter,
wiring, soiling, mismatch; 0.85 to 0.90 for new systems) and the power
temperature coefficient gamma of crystalline modules (about -0.4 %/K). The
cell temperature follows the NOCT model,
theta_c = theta_e + G (NOCT - 20 degC)/800 W/m^2.

**Household load.** `household_load` spreads a yearly electricity use over
the hours with a synthetic profile: a base load, a morning and a larger
evening peak, more in winter than in summer. It is not the BDEW standard load
profile H0, but it has its features that matter here: little use at midday,
when PV yields most, and most in the evening and in winter.

**Self-consumption.** `self_consumption` balances generation and demand
hour by hour, optionally with a battery that is charged from surplus and
discharged into deficit, with a round-trip efficiency split evenly between
charging and discharging. It returns the self-consumption share (part of
the generation used in the house) and the autarky (part of the demand
covered by PV).

References
----------
DIN EN IEC 61724-1:2022, Photovoltaic system performance -- Part 1:
Monitoring (performance ratio).
DIN EN 50380:2018, Marking and documentation requirements for photovoltaic
modules (NOCT, temperature coefficients).
J. Weniger, T. Tjaden, V. Quaschning: Sizing of residential PV battery
systems. Energy Procedia 46 (2014), 78-87.

Examples
--------
>>> import numpy as np
>>> r = self_consumption(np.array([2.0, 0.0]), np.array([1.0, 1.0]))
>>> r["self_consumed"], r["grid_import"], r["grid_export"]
(1.0, 1.0, 1.0)
"""

import numpy as np

from .constants import PV_GAMMA, PV_NOCT, PV_PERFORMANCE_RATIO


def pv_power(climate, kWp, tilt=30.0, azimuth=180.0, performance_ratio=PV_PERFORMANCE_RATIO,
             gamma=PV_GAMMA, noct=PV_NOCT):
    """Hourly AC power of a PV array in kW.

    Parameters
    ----------
    climate : homesweethome.climate.Climate
    kWp : float
        Peak power at standard test conditions.
    tilt : float
        Tilt of the modules in degrees (0 horizontal, 90 vertical).
    azimuth : float
        Azimuth in degrees from north (south = 180).
    performance_ratio : float
        Losses except the temperature loss.
    gamma : float
        Power temperature coefficient in 1/K (negative).
    noct : float
        Nominal operating cell temperature in degC.
    """
    G = np.asarray(climate.on_surface(tilt, azimuth), float)
    theta_c = np.asarray(climate.theta_e, float) + G*(noct - 20.0)/800.0
    return np.maximum(kWp*G/1000.0*performance_ratio*(1.0 + gamma*(theta_c - 25.0)), 0.0)


def household_load(annual_kWh, hours=8760, winter_share=0.15):
    """Hourly household electricity demand in kW (synthetic profile).

    Parameters
    ----------
    annual_kWh : float
        Yearly use; the profile is scaled to it exactly.
    hours : int
        Length of the series, from 1 January 0:00.
    winter_share : float
        Relative amplitude of the seasonal swing (more in winter).
    """
    t = np.arange(hours)
    h = t % 24
    day = t/24.0
    daily = (0.45 + 0.35*np.exp(-0.5*((h - 7.5)/1.2)**2) + 0.25*np.exp(-0.5*((h - 12.5)/1.5)**2)
             + 0.85*np.exp(-0.5*((h - 19.5)/2.0)**2))
    season = 1.0 + winter_share*np.cos(2*np.pi*(day - 15)/365.0)
    p = daily*season
    return p*annual_kWh/p.sum()


def self_consumption(generation, demand, battery_kWh=0.0, battery_kW=None, efficiency=0.9,
                     soc0=0.0):
    """Hourly balance of PV generation and demand, with an optional battery.

    Parameters
    ----------
    generation, demand : array_like
        Hourly energies in kWh (or mean powers in kW).
    battery_kWh : float
        Usable capacity.
    battery_kW : float, optional
        Largest charging and discharging power; default half the capacity per hour.
    efficiency : float
        Round-trip efficiency of the battery.
    soc0 : float
        State of charge at the start in kWh.

    Returns
    -------
    dict
        Yearly sums in kWh (generation, demand, self_consumed, grid_import,
        grid_export, battery_out), the shares self_consumption_rate and
        autarky, and the hourly arrays import_h, export_h and soc_h.
    """
    g = np.asarray(generation, float)
    d = np.asarray(demand, float)
    direct = np.minimum(g, d)
    surplus = g - direct
    deficit = d - direct
    imp = np.array(deficit)
    exp = np.array(surplus)
    soc_h = np.zeros(len(g))
    out = np.zeros(len(g))
    if battery_kWh > 0:
        pmax = 0.5*battery_kWh if battery_kW is None else battery_kW
        eta = np.sqrt(efficiency)
        soc = soc0
        for k in range(len(g)):
            if surplus[k] > 0:
                charge = min(surplus[k], pmax, (battery_kWh - soc)/eta)
                soc += charge*eta
                exp[k] -= charge
            elif deficit[k] > 0:
                dis = min(deficit[k], pmax, soc*eta)
                soc -= dis/eta
                imp[k] -= dis
                out[k] = dis
            soc_h[k] = soc
    used = float(direct.sum() + out.sum())
    G, D = float(g.sum()), float(d.sum())
    return dict(generation=G, demand=D, self_consumed=used, grid_import=float(imp.sum()),
                grid_export=float(exp.sum()), battery_out=float(out.sum()),
                self_consumption_rate=used/G if G > 0 else 0.0,
                autarky=used/D if D > 0 else 0.0, import_h=imp, export_h=exp, soc_h=soc_h)


def electricity_cost(balance, price, feed_in, base_fee=0.0):
    """Yearly cost in EUR of a `self_consumption` balance.

    price and feed_in in EUR/kWh; price may be an hourly array (dynamic tariff).
    """
    price = np.asarray(price, float)
    cost_import = float((balance["import_h"]*price).sum()) if price.ndim else balance["grid_import"]*float(price)
    return cost_import - balance["grid_export"]*feed_in + base_fee
