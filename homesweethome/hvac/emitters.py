"""Heat emitters: radiators, convectors and underfloor heating.

The heat output of an emitter follows the characteristic of DIN EN 442-2,

    Phi = Phi_n (Delta theta / Delta theta_n)^n,

with the logarithmic mean excess temperature

    Delta theta = (theta_V - theta_R) / ln((theta_V - theta_i)/(theta_R - theta_i)),

the rated output Phi_n at the rating conditions 75/65/20 degC
(Delta theta_n = 49.83 K) and the exponent n (about 1.3 for panel radiators,
1.1 for underfloor heating, whose output is in essence that of DIN EN 1264
for a given floor build-up).

For a given water flow and supply temperature the return temperature follows
from the energy balance Phi = m c_p (theta_V - theta_R) and the
characteristic; `Emitter.outlet` solves both.

References
----------
DIN EN 442-2:2015, Radiators and convectors, test methods and rating.
DIN EN 1264-2:2021, Water based surface embedded heating and cooling systems.
Recknagel, Taschenbuch für Heizung und Klimatechnik, chapter on emitters.
"""

from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq

from ..constants import CP_WATER, EN442_RATING, RADIATOR_EXPONENT, RHO_WATER


def log_mean_excess(theta_v, theta_r, theta_i):
    """Logarithmic mean excess temperature in K (arithmetic mean for theta_V = theta_R,
    0 if the water is not warmer than the room)."""
    a = np.asarray(theta_v, float) - theta_i
    b = np.asarray(theta_r, float) - theta_i
    a, b = np.broadcast_arrays(a, b)
    ok = (a > 0) & (b > 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        lm = (a - b)/np.log(np.where(ok, a, 1.0)/np.where(ok, b, 1.0))
    same = np.abs(a - b) <= 1e-9*np.maximum(np.abs(a), 1.0)
    out = np.where(ok, np.where(same, 0.5*(a + b), lm), 0.0)
    return out if out.ndim else float(out)


DT_N = log_mean_excess(*EN442_RATING)


@dataclass
class Emitter:
    """A heat emitter with the characteristic Phi = Phi_n (dT/dT_n)^n.

    Attributes
    ----------
    phi_n : float
        Rated output in W at the rating excess temperature `dt_n`.
    n : float
        Exponent of the characteristic.
    dt_n : float
        Rating log mean excess temperature in K (EN 442: 49.83 K).
    name : str
    """

    phi_n: float
    n: float = 1.3
    dt_n: float = DT_N
    name: str = ""

    @classmethod
    def radiator(cls, phi_n, kind="plattenheizkoerper", name=""):
        """Radiator rated at 75/65/20 degC (catalogue value)."""
        return cls(phi_n, RADIATOR_EXPONENT[kind], DT_N, name)

    @classmethod
    def from_design(cls, phi, theta_v, theta_r, theta_i=20.0, n=1.3, name=""):
        """Emitter that gives phi (W) at the design temperatures theta_v/theta_r/theta_i."""
        dt = log_mean_excess(theta_v, theta_r, theta_i)
        return cls(phi*(DT_N/dt)**n, n, DT_N, name)

    @classmethod
    def underfloor(cls, area, q_design=50.0, theta_v=35.0, theta_r=28.0, theta_i=20.0, name=""):
        """Underfloor heating of `area` m^2 giving q_design W/m^2 at the design temperatures."""
        return cls.from_design(q_design*area, theta_v, theta_r, theta_i,
                               RADIATOR_EXPONENT["fussbodenheizung"], name)

    def output(self, theta_v, theta_r, theta_i=20.0):
        """Heat output in W for supply and return temperature."""
        dt = log_mean_excess(theta_v, theta_r, theta_i)
        return self.phi_n*(np.maximum(dt, 0.0)/self.dt_n)**self.n

    def output_mean(self, theta_mean, theta_i=20.0):
        """Heat output in W for an arithmetic mean water temperature (approximation)."""
        return self.phi_n*(np.maximum(theta_mean - theta_i, 0.0)/self.dt_n)**self.n

    def outlet(self, theta_in, flow, theta_i=20.0):
        """Return temperature and output for a volume flow (m^3/s) and inlet temperature.

        Returns
        -------
        theta_out, phi : float
        """
        if theta_in <= theta_i + 1e-9 or flow <= 0:
            return (theta_in if flow > 0 else theta_i), 0.0
        W = RHO_WATER*CP_WATER*flow

        def f(theta_out):
            return W*(theta_in - theta_out) - self.output(theta_in, theta_out, theta_i)

        lo = theta_i + 1e-9*(theta_in - theta_i)
        theta_out = brentq(f, lo, theta_in - 1e-12, xtol=1e-10)
        return theta_out, W*(theta_in - theta_out)

    def required_supply(self, phi, theta_i=20.0, spread=None, flow=None):
        """Supply temperature in degC needed for the output phi.

        Give either the spread theta_V - theta_R in K or the volume flow in m^3/s.
        """
        if phi <= 0:
            return theta_i
        if flow is not None:
            spread = phi/(RHO_WATER*CP_WATER*flow)
        if spread is None:
            raise ValueError("give spread or flow")

        def f(theta_v):
            return self.output(theta_v, theta_v - spread, theta_i) - phi

        return brentq(f, theta_i + spread + 1e-9, 200.0, xtol=1e-8)

    def design_flow(self, theta_v, theta_r, theta_i=20.0):
        """Volume flow in m^3/s at the given temperatures."""
        return self.output(theta_v, theta_r, theta_i)/(RHO_WATER*CP_WATER*(theta_v - theta_r))
