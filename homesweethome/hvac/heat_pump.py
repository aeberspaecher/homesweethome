"""Electric heat pumps: COP, capacity, bivalent operation and seasonal performance.

The coefficient of performance is modelled as a fixed fraction (second-law
efficiency, Gütegrad) eta of the Carnot COP between the condensing and the
evaporating temperature,

    COP = eta T_c/(T_c - T_e),  T_c = theta_V + Delta T_approach,
                               T_e = theta_source - Delta T_approach,

in kelvin. Simple as it is, the model shows the two rules that decide
whether a heat pump works well in an existing house: every kelvin less
supply temperature raises the COP by roughly 1.5 to 2.5 per cent, and a cold
source (outside air in winter) lowers it.

The heating capacity of an air/water heat pump falls with the outside
temperature; below the **bivalence point** a back-up heater (heating rod)
covers the difference. The seasonal performance factor (Jahresarbeitszahl)
follows from an hourly heat demand, for example from the building
simulation of `homesweethome.simulation`, and a heating curve
(`homesweethome.hvac.heating_curve`).

The model is a teaching and planning tool; the norm method for the seasonal
performance factor is VDI 4650-1, the product data come from tests per
DIN EN 14511 and DIN EN 14825.

References
----------
VDI 4650-1:2019, Berechnung der Jahresarbeitszahl von Wärmepumpenanlagen.
DIN EN 14825:2022, seasonal performance (SCOP).
"""

from dataclasses import dataclass

import numpy as np

from ..constants import HP_APPROACH, HP_EXERGETIC_EFFICIENCY

T0 = 273.15


def cop_carnot(theta_sink, theta_source):
    """Carnot COP for heating between two temperatures in degC."""
    Tc = np.asarray(theta_sink, float) + T0
    Te = np.asarray(theta_source, float) + T0
    return Tc/np.maximum(Tc - Te, 1e-6)


@dataclass
class HeatPump:
    """An air/water (or brine/water) heat pump.

    Attributes
    ----------
    phi_nominal : float
        Heating capacity in W at the rating point A2/W35 (air 2 degC, water 35 degC).
    eta : float
        Second-law efficiency COP/COP_Carnot.
    approach : float
        Temperature difference in each heat exchanger, K.
    capacity_slope : float
        Relative change of the capacity per K of source temperature (air/water
        about 0.025 to 0.035 per K; 0 for a ground source).
    theta_supply_max : float
        Highest supply temperature, degC.
    theta_source_min : float
        Lowest source temperature at which it runs, degC.
    source : str
        "air" (source = outside air) or "ground" (fixed `theta_ground`).
    theta_ground : float
        Brine temperature for a ground source, degC.
    """

    phi_nominal: float = 8000.0
    eta: float = HP_EXERGETIC_EFFICIENCY
    approach: float = HP_APPROACH
    capacity_slope: float = 0.03
    theta_supply_max: float = 60.0
    theta_source_min: float = -20.0
    source: str = "air"
    theta_ground: float = 3.0

    def source_temperature(self, theta_e):
        theta_e = np.asarray(theta_e, float)
        return theta_e if self.source == "air" else np.full_like(theta_e, self.theta_ground)

    def cop(self, theta_supply, theta_e):
        """COP at a supply temperature and outside temperature (degC)."""
        ts = self.source_temperature(theta_e)
        return self.eta*cop_carnot(np.asarray(theta_supply) + self.approach, ts - self.approach)

    def capacity(self, theta_e):
        """Largest heating power in W at the outside temperature."""
        ts = self.source_temperature(theta_e)
        ref = 2.0 if self.source == "air" else self.theta_ground
        cap = self.phi_nominal*(1 + self.capacity_slope*(ts - ref))
        return np.where(ts >= self.theta_source_min, np.maximum(cap, 0.0), 0.0)

    def bivalence_point(self, heat_load, theta_e_design=-12.0, theta_i=20.0, heating_limit=15.0):
        """Outside temperature in degC where the capacity equals the building's heat demand.

        The demand is taken linear between heat_load at theta_e_design and 0 at the
        heating limit.
        """
        te = np.linspace(theta_e_design - 10, heating_limit, 2501)
        demand = heat_load*(heating_limit - te)/(heating_limit - theta_e_design)
        ok = self.capacity(te) >= demand
        return float(te[np.argmax(ok)]) if ok.any() else np.nan

    def operate(self, demand, theta_e, theta_supply):
        """Hourly operation: heat from the heat pump and from the back-up heater, electricity.

        Parameters
        ----------
        demand : array_like
            Heat demand in W per hour.
        theta_e, theta_supply : array_like
            Outside temperature and required supply temperature in degC.

        Returns
        -------
        dict
            hp_heat, backup_heat, hp_electricity, electricity (W per hour),
            cop (per hour), and the totals Q (kWh), W (kWh), spf (seasonal
            performance factor including the back-up heater), backup_share.
        """
        demand = np.asarray(demand, float)
        theta_e = np.asarray(theta_e, float)
        ts = np.asarray(theta_supply, float)
        too_hot = ts > self.theta_supply_max
        cap = np.where(too_hot, 0.0, self.capacity(theta_e))
        hp = np.minimum(demand, cap)
        backup = demand - hp
        cop = self.cop(np.minimum(ts, self.theta_supply_max), theta_e)
        w_hp = np.where(hp > 0, hp/cop, 0.0)
        w = w_hp + backup
        Q = demand.sum()/1000.0
        W = w.sum()/1000.0
        return dict(hp_heat=hp, backup_heat=backup, hp_electricity=w_hp, electricity=w, cop=cop,
                    Q=Q, W=W, spf=Q/W if W > 0 else np.nan,
                    backup_share=backup.sum()/max(demand.sum(), 1e-9))


def seasonal_performance(result, heat_pump, curve, theta_e=None):
    """Seasonal performance of a heat pump for a building simulation.

    Parameters
    ----------
    result : homesweethome.simulation.SimulationResult
        Hourly heating powers of the rooms.
    heat_pump : HeatPump
    curve : HeatingCurve
        Supply temperature as a function of the outside temperature.

    Returns
    -------
    dict
        As `HeatPump.operate`, plus theta_supply.
    """
    te = result.theta_e if theta_e is None else np.asarray(theta_e)
    demand = result.phi_heat.sum(axis=1)
    tv = np.asarray(curve.supply(te))
    tv = np.where(demand > 0, tv, curve.theta_i)
    out = heat_pump.operate(demand, te, tv)
    out["theta_supply"] = tv
    return out
