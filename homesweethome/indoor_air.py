"""Pollutants in indoor air: what a measured value says about other conditions.

No model tells whether a house is polluted; a measurement does. This module starts from the measured value.

**Formaldehyde from particle board.** In a well-mixed room with a constant release E the steady concentration is
c = E/(n V). The release rises with the temperature T (in K) and the relative humidity phi. The regression of
Parthasarathy et al. gives ln E = const - B/T + b ln phi, so a value measured under conditions 1 becomes

    c_2 = c_1 (n_1/n_2) exp(B (1/T_1 - 1/T_2)) (phi_2/phi_1)^b.

Boards release more into cleaner air. With a constant release the formula therefore overstates the rise in a
tighter house and the gain from more ventilation. The formaldehyde of the outside air is left out.

**Asbestos clearance measurement.** The laboratory counts k fibres on the part of the filter that stands for the
evaluated air volume V_a (VDI 3492). Such small counts scatter like a Poisson variable, so the result is k/V_a
with an upper limit of the 95 % confidence interval, m_o(k)/V_a. A room is released if the result is below 500 and the
upper limit below 1000 fibres/m^3 (TRGS 519).

References
----------
Parthasarathy, S., Maddalena, R. L., Russell, M. L., Apte, M. G.: Effect of temperature and humidity on
formaldehyde emissions in temporary housing units. J. Air & Waste Manage. Assoc. 61 (2011), 689-695.
TRGS 519, Asbest: Abbruch-, Sanierungs- oder Instandhaltungsarbeiten (values as quoted by DGUV/IFA).
VDI 3492, Messen anorganischer faserförmiger Partikel, rasterelektronenmikroskopisches Verfahren.
"""

import numpy as np
from scipy.stats import chi2, poisson

from .constants import (ASBESTOS_CLEARANCE, FORMALDEHYDE_GUIDE, FORMALDEHYDE_HUMIDITY, FORMALDEHYDE_TEMPERATURE,
                        T_ZERO_CELSIUS)


def formaldehyde_factor(theta_1, theta_2, phi_1=0.5, phi_2=0.5, B=FORMALDEHYDE_TEMPERATURE[1], b=FORMALDEHYDE_HUMIDITY):
    """Ratio of the release at theta_2 (degC), phi_2 to that at theta_1, phi_1.

    Examples
    --------
    >>> round(float(formaldehyde_factor(20.0, 30.0)), 2)
    2.57
    """
    T1, T2 = np.asarray(theta_1) + T_ZERO_CELSIUS, np.asarray(theta_2) + T_ZERO_CELSIUS
    return np.exp(B*(1/T1 - 1/T2))*(np.asarray(phi_2)/phi_1)**b


def formaldehyde_after(c, n_1, n_2, **conditions):
    """Concentration (unit of c) at the air change rate n_2 from a value c measured at n_1.

    `conditions` are those of `formaldehyde_factor`; without them only the air change differs.
    """
    return c*n_1/np.asarray(n_2, dtype=float)*(formaldehyde_factor(**conditions) if conditions else 1.0)


def air_change_needed(c, n, guide=FORMALDEHYDE_GUIDE, factor=1.0):
    """Air change rate in 1/h that keeps the guide value (mg/m^3), from c measured at n; `factor` on the release."""
    return n*c*factor/guide


def fibre_upper_limit(count, volume):
    """Upper limit of the 95 % confidence interval in fibres/m^3 for `count` fibres in `volume` m^3 of evaluated air.

    Without a fibre the interval is one-sided (3.0 fibres), otherwise two-sided (97.5 % quantile), as in VDI 3492.
    """
    count = np.asarray(count)
    return chi2.ppf(np.where(count == 0, 0.95, 0.975), 2*count + 2)/2/volume


def clearance_passed(count, volume):
    """True if a clearance measurement with `count` asbestos fibres in `volume` m^3 of evaluated air releases the room."""
    value, upper = ASBESTOS_CLEARANCE
    return (np.asarray(count)/volume < value) & (fibre_upper_limit(count, volume) < upper)


def clearance_probability(concentration, volume):
    """Probability that one measurement releases a room whose air really holds `concentration` fibres/m^3."""
    counts = np.arange(int(ASBESTOS_CLEARANCE[0]*volume) + 2)
    allowed = counts[clearance_passed(counts, volume)]
    mean = np.asarray(concentration, dtype=float)*volume
    return poisson.cdf(allowed.max(), mean) if len(allowed) else np.zeros_like(mean)
