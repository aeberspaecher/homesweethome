"""Moist air: saturation vapour pressure, dew point, absolute humidity.

The saturation vapour pressure uses the Magnus-type formula of DIN 4108-3
(and DIN EN ISO 13788), with separate coefficients over water and over ice:

    p_sat = 610.5 Pa * exp(a * theta / (b + theta)),
    a = 17.269, b = 237.3 degC  for theta >= 0 degC,
    a = 21.875, b = 265.5 degC  for theta <  0 degC.

It agrees with the tables of DIN 4108-3 to better than 0.5 % between -20 and
+40 degC. All functions take temperatures in degrees Celsius and relative
humidities as fractions (0.5 for 50 %), and accept numpy arrays.

`room_balance` adds the water vapour balance of a well-mixed room air
volume V with a moisture source G(t) and an outside air flow V'(t),

    V dc/dt = G - V' (c - c_e),

integrated exactly for inputs that are constant over each time step. It
ignores the moisture buffering of the surfaces (plaster, furniture), which
damps the peaks after a shower; daily means are not affected by it. The
moisture production of a household (persons, cooking, showers, drying
laundry) varies widely; typical values are 40 to 60 g/h per person at rest
and 6 to 12 kg a day for a household of four, to be treated as assumptions.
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


def max_room_humidity(theta_si, theta_i=20.0, phi_crit=0.8):
    """Highest relative humidity of the room air that keeps a surface below phi_crit.

    Parameters
    ----------
    theta_si : float or array_like
        Surface temperature in degC (e.g. the coldest point of a corner).
    theta_i : float
        Room air temperature in degC.
    phi_crit : float
        Critical surface humidity (0.8 for mould, DIN 4108-2).

    Returns
    -------
    phi : float or ndarray
        Relative humidity of the room air (fraction).
    """
    return phi_crit*saturation_pressure(theta_si)/saturation_pressure(theta_i)


def room_balance(G, V, air_flow, c_e, theta_i=20.0, dt=3600.0, c0=None):
    """Water vapour balance of a well-mixed room.

    Solves V dc/dt = G - V' (c - c_e) exactly for inputs that are constant
    over each time step:

        c(t + dt) = c_inf + (c(t) - c_inf) exp(-V' dt/V),  c_inf = c_e + G/V'.

    Parameters
    ----------
    G : float or array_like
        Moisture source in g/h for each time step.
    V : float
        Air volume of the room in m^3.
    air_flow : float or array_like
        Outside air flow in m^3/h for each time step (> 0).
    c_e : float or array_like
        Absolute humidity of the supply (outside) air in g/m^3.
    theta_i : float or array_like
        Room air temperature in degC, for the relative humidity.
    dt : float
        Length of a time step in s.
    c0 : float, optional
        Absolute humidity at the start in g/m^3 (default: the steady state
        of the first step).

    Returns
    -------
    c : ndarray
        Absolute humidity at the end of each step in g/m^3.
    phi : ndarray
        Relative humidity of the room air at the end of each step
        (fraction; values above 1 mean condensation on cold surfaces such
        as mirrors and windows, which the balance does not remove).
    """
    G, Vd, ce, th = np.broadcast_arrays(np.atleast_1d(np.asarray(G, float)),
                                        np.atleast_1d(np.asarray(air_flow, float)),
                                        np.atleast_1d(np.asarray(c_e, float)),
                                        np.atleast_1d(np.asarray(theta_i, float)))
    if np.any(Vd <= 0):
        raise ValueError("air_flow must be positive")
    c_inf = ce + G/Vd
    decay = np.exp(-Vd*dt/3600.0/V)
    c = np.empty_like(c_inf)
    cur = c_inf[0] if c0 is None else float(c0)
    for k in range(len(c)):
        cur = c_inf[k] + (cur - c_inf[k])*decay[k]
        c[k] = cur
    c_sat = 1000.0*absolute_humidity(th, 1.0)
    return c, c/c_sat
