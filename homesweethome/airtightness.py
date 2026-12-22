"""Airtightness of the building envelope: blower door test, driving pressures, leakage.

A blower door test (DIN EN ISO 9972) measures the air flow Q through the
envelope at several pressure differences and fits the power law

    Q = C dp^n,   0.5 <= n <= 1,

by linear regression of log Q on log dp. The flow at 50 Pa gives the air
change rate n50 = Q50/V and the envelope-related q50 = Q50/A_E, which the
GModG (§ 26) limits to 3.0 1/h (1.5 1/h with a ventilation system).

Under normal conditions the envelope sees only a few pascals: the stack
effect dp = g h (rho_e - rho_i) and the wind dp = c_p rho v^2/2. The mean
infiltration air change is estimated as n_inf = n50 e_wind with e_wind = 0.07
(DIN V 18599-2), close to the old rule of thumb n50/20.

Air that leaves the heated volume through a gap carries its moisture into
the construction. The flow through a slot of width w, length L and depth d
is laminar for the gaps that matter (Reynolds number of order 10) and follows
plane Poiseuille flow Q = w^3 L dp/(12 mu d). Where the air cools below its
dew point, the difference of absolute humidities condenses, often far more
than diffusion through the intact layer (DIN 4108-7 requires an airtight
layer for this reason).

For wider gaps, such as around an old attic hatch, the entry and exit of the
air add a loss that grows with the square of the flow. `crack_flow` solves

    dp = 12 mu d/(w^3 L) Q + zeta rho/2 (Q/(w L))^2,   zeta = 1.5,

(entry 0.5, exit 1.0), the quadratic crack law of Baker, Sharples and Ward;
for slots of 1 mm and less it equals the laminar value, at 4 mm it gives a
fifth of it. `leak_heat_loss` adds up the heat and the condensate that such
a gap carries over a heating season driven by the stack effect.

References
----------
DIN EN ISO 9972:2018-12, Wärmetechnisches Verhalten von Gebäuden --
Bestimmung der Luftdurchlässigkeit von Gebäuden -- Differenzdruckverfahren.
DIN 4108-7:2011-01, Luftdichtheit von Gebäuden -- Anforderungen,
Planungs- und Ausführungsempfehlungen sowie -beispiele.
DIN V 18599-2:2018-09, Nutzenergiebedarf für Heizen und Kühlen von
Gebäudezonen (infiltration, e_wind).
Gebäudemodernisierungsgesetz (GModG) vom 23.07.2026, § 26.
P. H. Baker, S. Sharples, I. C. Ward: Air flow through cracks, Building and
Environment 22 (1987) 293-304.

Examples
--------
>>> r = fit_blower_door([10, 20, 30, 40, 50, 60], [100*p**0.65 for p in (10, 20, 30, 40, 50, 60)], volume=400)
>>> round(r.n, 3), round(r.n50, 2)
(0.65, 3.18)
"""

from dataclasses import dataclass

import numpy as np

from .constants import (AIRTIGHTNESS_LIMIT_N50, AIRTIGHTNESS_LIMIT_Q50, CRACK_ZETA, DELTA_AIR, E_WIND,
                        GRAVITY, MU_AIR, R_AIR, RHO_CP_AIR, T_ZERO_CELSIUS)
from .moisture import absolute_humidity, saturation_pressure


@dataclass
class BlowerDoorResult:
    """Power law Q = C dp^n of a blower door test.

    Attributes
    ----------
    C : float
        Flow coefficient, m^3/(h Pa^n).
    n : float
        Flow exponent (0.5 turbulent orifice ... 1 laminar).
    volume : float
        Inner air volume V, m^3.
    envelope_area : float or None
        Envelope area A_E, m^2.
    """

    C: float
    n: float
    volume: float
    envelope_area: float = None

    def flow(self, dp):
        """Air flow at the pressure difference dp (Pa), m^3/h."""
        return self.C*np.asarray(dp, dtype=float)**self.n

    @property
    def Q50(self):
        """Air flow at 50 Pa, m^3/h."""
        return float(self.flow(50.0))

    @property
    def n50(self):
        """Air change rate at 50 Pa, 1/h."""
        return self.Q50/self.volume

    @property
    def q50(self):
        """Air permeability at 50 Pa per envelope area, m^3/(h m^2)."""
        return None if self.envelope_area is None else self.Q50/self.envelope_area

    def leakage_area(self, dp=4.0, cd=0.61):
        """Equivalent leakage area at dp (Pa): orifice with discharge coefficient cd, m^2."""
        q = float(self.flow(dp))/3600.0
        return q/(cd*np.sqrt(2.0*dp/1.2))

    def passes(self, ventilation=False):
        """True if n50 (or q50 for volumes over 1500 m^3) meets GModG § 26."""
        key = "mit" if ventilation else "ohne"
        if self.volume > 1500.0 and self.envelope_area is not None:
            return self.q50 <= AIRTIGHTNESS_LIMIT_Q50[key]
        return self.n50 <= AIRTIGHTNESS_LIMIT_N50[key]


def fit_blower_door(dp, Q, volume, envelope_area=None):
    """Fit Q = C dp^n to measured pressure differences dp (Pa) and flows Q (m^3/h).

    Least squares in log-log coordinates, as DIN EN ISO 9972 prescribes.
    """
    x, y = np.log(np.asarray(dp, dtype=float)), np.log(np.asarray(Q, dtype=float))
    n, lnC = np.polyfit(x, y, 1)
    return BlowerDoorResult(C=float(np.exp(lnC)), n=float(n), volume=float(volume),
                            envelope_area=envelope_area)


def air_density(theta, p=101325.0):
    """Density of dry air, kg/m^3."""
    return p/(R_AIR*(np.asarray(theta, dtype=float) + T_ZERO_CELSIUS))


def stack_pressure(height, theta_i, theta_e):
    """Stack pressure difference g h (rho_e - rho_i) over the height h (Pa).

    Positive when the outside air is heavier (winter): the inside then has
    overpressure above the neutral plane by this amount per height h.
    """
    return GRAVITY*np.asarray(height, dtype=float)*(air_density(theta_e) - air_density(theta_i))


def wind_pressure(v, cp=0.5, theta_e=10.0):
    """Wind pressure c_p rho v^2/2 on a facade (Pa); c_p about +0.5 windward, -0.3 leeward."""
    return cp*0.5*air_density(theta_e)*np.asarray(v, dtype=float)**2


def infiltration_air_change(n50, e_wind=E_WIND):
    """Mean infiltration air change n_inf = n50 e_wind (DIN V 18599-2), 1/h."""
    return np.asarray(n50, dtype=float)*e_wind


def effective_heat_recovery(eta, n_mech, n_inf):
    """Heat recovery efficiency of the whole air change when infiltration bypasses the unit.

    eta_eff = eta n_mech/(n_mech + n_inf).
    """
    return eta*n_mech/(n_mech + np.asarray(n_inf, dtype=float))


def slot_flow(width, dp, length=1.0, depth=0.2, mu=MU_AIR):
    """Laminar air flow through a slot (plane Poiseuille), m^3/h.

    Q = w^3 L dp/(12 mu d) with slot width w, length L along the joint and
    depth d through the construction (all in m), dp in Pa.
    """
    w = np.asarray(width, dtype=float)
    return w**3*length*np.asarray(dp, dtype=float)/(12.0*mu*depth)*3600.0


def crack_flow(width, dp, length=1.0, depth=0.2, mu=MU_AIR, zeta=CRACK_ZETA, theta=20.0):
    """Air flow through a slot with friction and entry/exit losses, m^3/h.

    Solves dp = a Q + b Q^2 with the laminar resistance a = 12 mu d/(w^3 L)
    and b = zeta rho/(2 (w L)^2) (Baker, Sharples and Ward 1987). Never more
    than `slot_flow`; equal to it for narrow slots.

    Examples
    --------
    >>> round(float(crack_flow(0.002, 3.0, 3.6, 0.03)), 1)      # attic hatch, 2 mm
    29.7
    """
    w = np.asarray(width, dtype=float)
    dp = np.asarray(dp, dtype=float)
    a = 12.0*mu*depth/(w**3*length)
    b = zeta*air_density(theta)/(2.0*(w*length)**2)
    q = 2.0*np.abs(dp)/(a + np.sqrt(a*a + 4.0*b*np.abs(dp)))     # stable root of b q^2 + a q = dp
    return q*3600.0


def leak_heat_loss(width, length, depth, height, theta_e, theta_i=20.0, phi_i=0.5, theta_cold=None,
                   heating_limit=15.0, dt=3600.0):
    """Heat and moisture carried by one gap over the climate data.

    The gap sits `height` m above the neutral plane, so the stack pressure
    (`stack_pressure`) pushes the room air out through it while it is colder
    outside. Counted are the hours below `heating_limit`.

    Parameters
    ----------
    width, length, depth : float
        Gap width, length along the joint and depth through the component, m.
    height : float
        Height above the neutral plane, m (about half the heated height).
    theta_e : array_like
        Outside temperature per step, degC.
    theta_i, phi_i : float
        Room air.
    theta_cold : array_like, optional
        Temperature behind the gap where the air cools (default: theta_e,
        a cold attic).

    Returns
    -------
    dict
        flow (mean m^3/h in the heating hours), heat (kWh), condensate (kg)
        and hours.
    """
    te = np.asarray(theta_e, dtype=float)
    cold = te if theta_cold is None else np.broadcast_to(np.asarray(theta_cold, dtype=float), te.shape)
    on = te < heating_limit
    q = crack_flow(width, np.maximum(stack_pressure(height, theta_i, te), 0.0), length, depth, theta=theta_i)
    q = np.where(on, q, 0.0)
    heat = float(np.sum(RHO_CP_AIR/3600.0*q*(theta_i - te))*dt/3.6e6)
    water = float(np.sum(leak_condensate(q, theta_i, phi_i, cold))*dt/3600.0/1000.0)
    n = int(on.sum())
    return {"flow": float(q[on].mean()) if n else 0.0, "heat": heat, "condensate": water, "hours": n}


def leak_condensate(air_flow, theta_i=20.0, phi_i=0.5, theta_cold=0.0):
    """Moisture that condenses from air leaving through a leak, g/h.

    The air (m^3/h) enters at theta_i, phi_i and cools to theta_cold; what
    exceeds the saturation humidity there condenses.
    """
    c_i = absolute_humidity(theta_i, phi_i)*1000.0           # g/m^3
    c_sat = absolute_humidity(theta_cold, 1.0)*1000.0
    return np.asarray(air_flow, dtype=float)*np.maximum(c_i - c_sat, 0.0)


def diffusion_flux(sd, theta_i=20.0, phi_i=0.5, theta_cold=0.0):
    """Vapour diffusion through a layer with s_d (m) towards a saturated cold side, g/(m^2 h).

    g = delta_0 (p_i - p_sat(theta_cold))/s_d with delta_0 = 2e-10 kg/(m s Pa)
    (DIN 4108-3).
    """
    p_i = phi_i*saturation_pressure(theta_i)
    p_c = saturation_pressure(theta_cold)
    return DELTA_AIR*np.maximum(p_i - p_c, 0.0)/np.asarray(sd, dtype=float)*3.6e6
