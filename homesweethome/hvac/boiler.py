"""Condensing gas boilers: efficiency from the flue gas temperature.

A condensing boiler gains the heat of evaporation of the water in its flue
gas only where the gas is cooled below its dew point, and the gas leaves the
heat exchanger a few kelvin above the return water. The efficiency therefore
depends on the return temperature, and a boiler that runs with a high
return because of a steep heating curve, a large pump or an open bypass
loses most of its condensing gain.

The model burns methane (the main part of natural gas H) with the air ratio
lambda in dry air,

    CH4 + 2 lambda (O2 + 3.76 N2) -> CO2 + 2 H2O + 2 (lambda - 1) O2 + 7.52 lambda N2,

and cools the flue gas to theta_f. Vapour beyond saturation at theta_f
condenses. The combustion efficiency related to the lower heating value is

    eta = 1 + n_c Delta_vap H/H_i - sum(n_j c_p,j) (theta_f - theta_air)/H_i,

with n_c the moles of water condensed per mole of methane. Losses of the
casing and of standby are left out, so the values are upper bounds of what a
boiler reaches over the year (typically 2 to 4 percentage points less).
Values above 1 are usual for the lower heating value; the upper bound is
H_s/H_i = 1.11.

References
----------
NIST Chemistry WebBook, SRD 69 (heats of combustion and evaporation,
heat capacities).
DIN EN 15502-1:2022, Heizkessel für gasförmige Brennstoffe (efficiency
related to the net calorific value).
Recknagel, Taschenbuch für Heizung und Klimatechnik, chapter on condensing
boilers (dew point of the flue gas of natural gas about 55 to 57 degC).

Examples
--------
>>> round(flue_dew_point(1.3), 1)
54.2
>>> round(condensing_efficiency(35.0), 3), round(condensing_efficiency(65.0), 3)
(1.066, 0.977)
"""

import numpy as np
from scipy.optimize import brentq

from ..constants import AIR_N2_PER_O2, FLUE_GAS_CP, METHANE_HI, WATER_EVAPORATION
from ..moisture import saturation_pressure

P_ATM = 101325.0


def flue_gas(excess_air=1.3):
    """Moles of the flue gas components per mole of methane (dry air, complete combustion)."""
    if excess_air < 1.0:
        raise ValueError("Die Luftzahl muss mindestens 1 sein.")
    o2 = 2.0*excess_air
    return {"CO2": 1.0, "H2O": 2.0, "O2": o2 - 2.0, "N2": AIR_N2_PER_O2*o2}


def flue_dew_point(excess_air=1.3, p=P_ATM):
    """Dew point of the flue gas in degC."""
    g = flue_gas(excess_air)
    p_v = p*g["H2O"]/sum(g.values())
    return brentq(lambda t: saturation_pressure(t) - p_v, 0.0, 100.0)


def condensing_efficiency(theta_flue, excess_air=1.3, theta_air=20.0, p=P_ATM):
    """Combustion efficiency related to the lower heating value H_i.

    Parameters
    ----------
    theta_flue : float or array_like
        Temperature of the flue gas leaving the boiler, degC.
    excess_air : float
        Air ratio lambda (modern modulating boilers 1.2 to 1.4).
    theta_air : float
        Temperature of the combustion air, degC.

    Returns
    -------
    float or ndarray
    """
    t = np.asarray(theta_flue, dtype=float)
    g = flue_gas(excess_air)
    dry = sum(v for k, v in g.items() if k != "H2O")
    ps = np.minimum(saturation_pressure(t), 0.999*p)
    vapour = np.minimum(g["H2O"], dry*ps/(p - ps))
    condensed = g["H2O"] - vapour
    sensible = (sum(g[k]*FLUE_GAS_CP[k] for k in ("CO2", "O2", "N2")) + vapour*FLUE_GAS_CP["H2O"])*(t - theta_air)
    eta = 1.0 + (condensed*WATER_EVAPORATION - sensible)/METHANE_HI
    return float(eta) if eta.ndim == 0 else eta


def boiler_efficiency(theta_return, approach=5.0, excess_air=1.3, theta_air=20.0):
    """Efficiency (H_i) of a condensing boiler whose flue gas leaves `approach` K above the return."""
    return condensing_efficiency(np.asarray(theta_return, dtype=float) + approach, excess_air, theta_air)
