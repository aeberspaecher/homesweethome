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
DIN EN 14825:2022, seasonal performance (SCOP), part load and cycling.
TA Lärm 1998 (6.1), immission guide values; LAI, Leitfaden für die
Verbesserung des Schutzes gegen Lärm bei stationären Geräten, 2013/2020.
"""

from dataclasses import dataclass

import numpy as np

from ..constants import HP_APPROACH, HP_CDH, HP_EXERGETIC_EFFICIENCY, SOUND_DIRECTIVITY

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
    min_modulation : float
        Lowest power as a fraction of the capacity (inverter units about 0.25
        to 0.4). Below it the unit cycles on and off and loses efficiency
        by the degradation coefficient `cdh` (DIN EN 14825). 0 means no
        cycling losses.
    cdh : float
        Degradation coefficient for cycling.
    """

    phi_nominal: float = 8000.0
    eta: float = HP_EXERGETIC_EFFICIENCY
    approach: float = HP_APPROACH
    capacity_slope: float = 0.03
    theta_supply_max: float = 60.0
    theta_source_min: float = -20.0
    source: str = "air"
    theta_ground: float = 3.0
    min_modulation: float = 0.0
    cdh: float = HP_CDH

    @classmethod
    def from_datasheet(cls, points, source="air", theta_ground=3.0, **kwargs):
        """Fit the model to the test points of a datasheet (DIN EN 14511).

        Parameters
        ----------
        points : sequence of tuple
            (theta_source, theta_supply, COP, capacity) per test point, for
            example (2, 35, 3.8, 7000) for A2/W35. theta_source is the outside
            air (air/water) or the brine temperature (B0/W35: 0); the
            capacity in W may be None.
        source : str
            "air" or "ground".
        theta_ground : float
            Brine temperature used in operation for a ground source, degC.
        **kwargs
            Further attributes (theta_supply_max, min_modulation, ...).

        Returns
        -------
        HeatPump
            With eta and approach from a least-squares fit of log COP over
            all points and, if at least two capacities are given at
            different source temperatures, phi_nominal and capacity_slope
            from a straight line through them (at the lowest supply
            temperature in the data). The datasheet values contain the
            defrosting losses; the smooth model cannot follow the dip they
            cause around A2, which can show up as a negative residual there.
        """
        from scipy.optimize import least_squares

        pts = [tuple(p) + (None,)*(4 - len(p)) for p in points]
        tq = np.array([p[0] for p in pts], float)
        tv = np.array([p[1] for p in pts], float)
        cop = np.array([p[2] for p in pts], float)

        def res(x):
            return np.log(x[0]*cop_carnot(tv + x[1], tq - x[1])) - np.log(cop)

        fit = least_squares(res, [HP_EXERGETIC_EFFICIENCY, HP_APPROACH],
                            bounds=([0.05, 0.0], [1.0, 20.0]), xtol=1e-12, ftol=1e-12)
        eta, approach = fit.x
        ref = 2.0 if source == "air" else 0.0
        cap = [(p[0], p[3]) for p in pts if p[3] is not None and p[1] == tv.min()]
        if len({c[0] for c in cap}) >= 2:
            x, y = np.array(cap, float).T
            b, a = np.polyfit(x - ref, y, 1)
            kwargs.setdefault("phi_nominal", float(a))
            kwargs.setdefault("capacity_slope", float(b/a))
        elif cap:
            kwargs.setdefault("phi_nominal", float(cap[0][1]))
        if source != "air":
            kwargs.setdefault("capacity_slope", 0.0)
        return cls(eta=float(eta), approach=float(approach), source=source,
                   theta_ground=theta_ground, **kwargs)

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
            cop (per hour, with cycling losses), cycling (True in hours with
            on/off operation), and the totals Q (kWh), W (kWh), spf (seasonal
            performance factor including the back-up heater), backup_share,
            cycling_hours.
        """
        demand = np.asarray(demand, float)
        theta_e = np.asarray(theta_e, float)
        ts = np.asarray(theta_supply, float)
        too_hot = ts > self.theta_supply_max
        cap = np.where(too_hot, 0.0, self.capacity(theta_e))
        hp = np.minimum(demand, cap)
        backup = demand - hp
        cop = self.cop(np.minimum(ts, self.theta_supply_max), theta_e)
        p_min = self.min_modulation*cap
        cycling = (hp > 0) & (hp < p_min)
        cr = np.where(cycling, hp/np.maximum(p_min, 1e-9), 1.0)
        cop = cop*cr/(self.cdh*cr + 1 - self.cdh)
        w_hp = np.where(hp > 0, hp/cop, 0.0)
        w = w_hp + backup
        Q = demand.sum()/1000.0
        W = w.sum()/1000.0
        return dict(hp_heat=hp, backup_heat=backup, hp_electricity=w_hp, electricity=w, cop=cop,
                    Q=Q, W=W, spf=Q/W if W > 0 else np.nan,
                    backup_share=backup.sum()/max(demand.sum(), 1e-9),
                    cycling=cycling, cycling_hours=int(cycling.sum()))


def sound_pressure_level(L_W, distance, place="frei"):
    """A-weighted sound pressure level of a heat pump at a distance.

    Point source with directivity factor Q,

        L_p = L_W + 10 lg(Q/(4 pi r^2)),

    Q = 2 for a unit free on the ground, 4 in front of a wall and 8 in a
    corner (`SOUND_DIRECTIVITY`). Air absorption, screening and the tonality
    surcharge of the TA Lärm are not included.

    Parameters
    ----------
    L_W : float
        Sound power level of the outdoor unit, dB(A) (data sheet, often
        given for the night mode as well).
    distance : float or array_like
        Distance to the window of the neighbour, m.
    place : str or float
        "frei", "Wand", "Ecke" or a directivity factor.

    Returns
    -------
    float or ndarray
        Sound pressure level in dB(A).

    Examples
    --------
    At 1 m from a source on the ground the level is 8 dB below the sound power:

    >>> round(float(sound_pressure_level(50.0, 1.0)), 1)
    42.0
    >>> round(float(sound_pressure_level(50.0, 1.0, "Ecke") - sound_pressure_level(50.0, 1.0)), 1)
    6.0
    """
    Q = SOUND_DIRECTIVITY[place] if isinstance(place, str) else float(place)
    r = np.asarray(distance, float)
    return L_W + 10*np.log10(Q/(4*np.pi*r**2))


def distance_for_level(L_W, L_p, place="frei"):
    """Distance in m at which the sound pressure level falls to L_p (inverse of
    `sound_pressure_level`).

    >>> round(distance_for_level(55.0, 35.0, "Wand"), 1)
    5.6
    """
    Q = SOUND_DIRECTIVITY[place] if isinstance(place, str) else float(place)
    return float(np.sqrt(Q/(4*np.pi)*10**((L_W - L_p)/10)))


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
