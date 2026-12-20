"""Heating curves: supply temperature as a function of the outside temperature.

A heating curve gives the supply temperature theta_V(theta_e) that makes
the emitters deliver exactly the heat loss of the rooms. With the relative
load phi = (theta_i - theta_e)/(theta_i - theta_e,design) and constant flow
(the spread falls with the load), the emitter characteristic of DIN EN 442
gives

    theta_V = theta_i + (dT_V,d + dT_R,d)/2 phi^(1/n) + (dT_V,d - dT_R,d)/2 phi,

in the usual arithmetic approximation (dT = excess over room temperature),
and the exact curve follows from the logarithmic mean excess temperature
(`HeatingCurve.supply`). Controllers describe the same curve by a slope
(Steilheit) and a parallel shift (Niveau); `HeatingCurve.slope` gives the
slope of a physical curve at its design point.

References
----------
Recknagel, Taschenbuch für Heizung und Klimatechnik, Heizkurven.
VDI 6030-1, Auslegung von freien Raumheizflächen.
"""

from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq

from .emitters import log_mean_excess


@dataclass
class HeatingCurve:
    """Heating curve from the design point of the emitters.

    Attributes
    ----------
    theta_v : float
        Design supply temperature in degC at theta_e_design.
    theta_r : float
        Design return temperature in degC.
    theta_e_design : float
        Design outside temperature in degC (DIN/TS 12831-1).
    theta_i : float
        Room temperature in degC.
    n : float
        Emitter exponent.
    heating_limit : float
        Outside temperature above which the heating is off, degC.
    """

    theta_v: float = 55.0
    theta_r: float = 45.0
    theta_e_design: float = -12.0
    theta_i: float = 20.0
    n: float = 1.3
    heating_limit: float = 15.0

    def load(self, theta_e):
        """Relative load phi = (theta_i - theta_e)/(theta_i - theta_e,design), 0 ... 1."""
        phi = (self.theta_i - np.asarray(theta_e, float))/(self.theta_i - self.theta_e_design)
        return np.clip(phi, 0.0, None)

    def supply_return(self, theta_e):
        """Supply and return temperature in degC (constant flow, exact log mean)."""
        theta_e = np.atleast_1d(np.asarray(theta_e, float))
        dt_d = log_mean_excess(self.theta_v, self.theta_r, self.theta_i)
        spread_d = self.theta_v - self.theta_r
        tv, tr = np.full_like(theta_e, self.theta_i), np.full_like(theta_e, self.theta_i)
        for k, te in enumerate(theta_e):
            phi = float(self.load(te))
            if phi <= 0 or te >= self.heating_limit:
                continue
            dt = dt_d*phi**(1/self.n)
            s = spread_d*phi              # constant flow: spread proportional to load
            # theta_V from log mean excess dt with spread s
            g = lambda a: log_mean_excess(self.theta_i + a, self.theta_i + a - s, self.theta_i) - dt
            a = brentq(g, s + 1e-9, 300.0)
            tv[k], tr[k] = self.theta_i + a, self.theta_i + a - s
        return (tv, tr) if len(tv) > 1 else (float(tv[0]), float(tr[0]))

    def supply(self, theta_e):
        """Supply temperature in degC."""
        return self.supply_return(theta_e)[0]

    def slope(self):
        """Slope (Steilheit) of the curve: (theta_V,d - theta_i)/(theta_i - theta_e,d)."""
        return (self.theta_v - self.theta_i)/(self.theta_i - self.theta_e_design)

    @classmethod
    def from_slope(cls, slope, shift=0.0, theta_i=20.0, theta_e_design=-12.0, spread=10.0,
                   n=1.3):
        """Curve of a controller setting: slope and parallel shift (K) at room temperature theta_i."""
        tv = theta_i + slope*(theta_i - theta_e_design) + shift
        return cls(tv, tv - spread, theta_e_design, theta_i, n)
