"""Moist air: saturation vapour pressure, dew point, absolute humidity.

The saturation vapour pressure uses the Magnus-type formula of DIN 4108-3
(and DIN EN ISO 13788), with separate coefficients over water and over ice:

    p_sat = 610.5 Pa * exp(a * theta / (b + theta)),
    a = 17.269, b = 237.3 degC  for theta >= 0 degC,
    a = 21.875, b = 265.5 degC  for theta <  0 degC.

It agrees with the tables of DIN 4108-3 to better than 0.5 % between -20 and
+40 degC. All functions take temperatures in degrees Celsius and relative
humidities as fractions (0.5 for 50 %), and accept numpy arrays.
"""

import numpy as np

from .constants import R_VAPOUR, T_ZERO_CELSIUS

_P0 = 610.5
_A_WATER, _B_WATER = 17.269, 237.3
_A_ICE, _B_ICE = 21.875, 265.5


def saturation_pressure(theta):
    """Saturation vapour pressure of water in Pa.

    Parameters
    ----------
    theta : float or array_like
        Temperature in degC.

    Returns
    -------
    p_sat : float or ndarray
        Saturation vapour pressure over water (theta >= 0) or ice (theta < 0)
        in Pa.
    """
    theta = np.asarray(theta, dtype=float)
    water = theta >= 0
    a = np.where(water, _A_WATER, _A_ICE)
    b = np.where(water, _B_WATER, _B_ICE)
    p = _P0*np.exp(a*theta/(b + theta))
    return p[()] if p.ndim == 0 else p


def vapour_pressure(theta, phi):
    """Partial pressure of water vapour in Pa at temperature theta and relative humidity phi."""
    return phi*saturation_pressure(theta)


def dew_point(p):
    """Temperature in degC at which the vapour pressure p (in Pa) saturates.

    The inverse of `saturation_pressure`, over ice below 610.5 Pa.
    """
    p = np.asarray(p, dtype=float)
    ln = np.log(p/_P0)
    water = p >= _P0
    a = np.where(water, _A_WATER, _A_ICE)
    b = np.where(water, _B_WATER, _B_ICE)
    theta = b*ln/(a - ln)
    return theta[()] if theta.ndim == 0 else theta


def dew_point_from_rh(theta, phi):
    """Dew point in degC of air at temperature theta (degC) and relative humidity phi."""
    return dew_point(vapour_pressure(theta, phi))


def absolute_humidity(theta, phi):
    """Water vapour density in kg/m^3 of air at theta (degC) and relative humidity phi."""
    return vapour_pressure(theta, phi)/(R_VAPOUR*(np.asarray(theta) + T_ZERO_CELSIUS))


def relative_humidity(theta, p):
    """Relative humidity (fraction) of air at theta (degC) with vapour pressure p (Pa)."""
    return p/saturation_pressure(theta)


def mould_surface_temperature(theta_i=20.0, phi_i=0.5, phi_crit=0.8):
    """Lowest surface temperature in degC that keeps the surface humidity below phi_crit.

    With the defaults of DIN 4108-2 (20 degC, 50 % inside, 80 % at the
    surface) this gives 12.6 degC.
    """
    return dew_point(vapour_pressure(theta_i, phi_i)/phi_crit)
