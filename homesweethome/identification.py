"""Grey-box models of a whole house identified from measured data.

A house in winter behaves, seen from its thermostat, much like a small
electric circuit: the room air (capacity C_i) is coupled to the outside air
directly (windows, ventilation; H_ie) and through the heavy building mass
(C_m; H_im between air and mass, H_me between mass and outside). This
"2R2C" model with solar and internal gains,

    C_i dtheta_i/dt = H_ie (theta_e - theta_i) + H_im (theta_m - theta_i) + Phi_h + Phi_0 + f_i A_sol I
    C_m dtheta_m/dt = H_im (theta_i - theta_m) + H_me (theta_e - theta_m) + (1 - f_i) A_sol I,

has six parameters that a week or two of hourly data (indoor and outdoor
temperature, heating power, solar irradiance) determine well, provided the
data are excited: a night setback or a cool-down test helps. The steady
heat loss coefficient follows as

    H = H_ie + H_im H_me/(H_im + H_me),

the same quantity the energy signature (`homesweethome.climate`) and the
co-heating test measure. The identification is an output-error fit: the
model is simulated with the measured inputs (implicit Euler, one step per
sample) and the parameters minimise the squared error of theta_i
(scipy.optimize.least_squares on the logarithms, so that they stay
positive).

References
----------
H. Madsen, J. Holst: Estimation of continuous-time models for the heat
dynamics of a building, Energy and Buildings 22 (1995) 67-79.
P. Bacher, H. Madsen: Identifying suitable models for the heat dynamics of
buildings, Energy and Buildings 43 (2011) 1511-1522.
"""

from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares

HOUR = 3600.0


@dataclass
class RC2:
    """The 2R2C house model (see the module docstring).

    Attributes
    ----------
    H_ie, H_im, H_me : float
        Heat transfer coefficients air-outside, air-mass, mass-outside, W/K.
    C_i, C_m : float
        Heat capacities of air node (air, furniture, light linings) and mass, J/K.
    A_sol : float
        Effective solar aperture, m^2 (gains per W/m^2 of the measured irradiance).
    phi_0 : float
        Constant gains (persons, appliances, heat from the ground), W.
    f_i : float
        Share of the solar gains on the air node.
    theta_m_start : float, optional
        Temperature of the mass at the first sample of the record the model was fitted to
        (set by `fit_rc2`), degC.
    """

    H_ie: float
    H_im: float
    H_me: float
    C_i: float
    C_m: float
    A_sol: float = 0.0
    phi_0: float = 0.0
    f_i: float = 0.5
    theta_m_start: float = None

    @property
    def H(self):
        """Steady heat loss coefficient in W/K."""
        return self.H_ie + self.H_im*self.H_me/(self.H_im + self.H_me)

    @property
    def time_constants(self):
        """The two time constants of the free (unheated) house in hours, long first."""
        A = np.array([[-(self.H_ie + self.H_im)/self.C_i, self.H_im/self.C_i],
                      [self.H_im/self.C_m, -(self.H_im + self.H_me)/self.C_m]])
        return tuple(sorted(-1/np.linalg.eigvals(A).real/HOUR, reverse=True))

    def simulate(self, theta_e, phi_h, irradiance=None, theta0=20.0, dt=HOUR, theta_m0=None):
        """Indoor air temperature for given inputs (one value per step).

        Parameters
        ----------
        theta_e, phi_h : array_like
            Outside temperature (degC) and heating power (W) per step.
        irradiance : array_like, optional
            Solar irradiance in W/m^2 per step.
        theta0, theta_m0 : float
            Start temperatures of air and mass (mass default: theta0).

        Returns
        -------
        theta_i, theta_m : ndarray
        """
        from scipy.signal import lfilter      # slow to load in the browser, few tools need it
        te = np.asarray(theta_e, float)
        ph = np.asarray(phi_h, float)
        I = np.zeros_like(te) if irradiance is None else np.asarray(irradiance, float)
        Ci, Cm = self.C_i/dt, self.C_m/dt
        M = np.array([[Ci + self.H_ie + self.H_im, -self.H_im],
                      [-self.H_im, Cm + self.H_im + self.H_me]])
        q = self.A_sol*I
        b = np.array([self.H_ie*te + ph + self.phi_0 + self.f_i*q, self.H_me*te + (1 - self.f_i)*q])
        # x_k = M^-1 (C x_{k-1} + b_k). With y = C^(1/2) x the step matrix is symmetric, so its two
        # modes decay independently, each a first-order filter.
        root = np.sqrt([Ci, Cm])
        w, V = np.linalg.eigh(M/np.outer(root, root))
        y0 = V.T @ (root*np.array([theta0, theta0 if theta_m0 is None else theta_m0], float))
        g = (V/root[:, None]).T @ b
        y = np.array([lfilter([1/wk], [1.0, -1/wk], gk, zi=[yk/wk])[0] for wk, gk, yk in zip(w, g, y0, strict=True)])
        out = ((V/root[:, None]) @ y).T
        return out[:, 0], out[:, 1]

    def heating(self, theta_e, set_point, irradiance=None, max_power=np.inf, dt=HOUR, warmup=168):
        """Ideal heating that holds the air at the set point (no cooling).

        Parameters
        ----------
        theta_e : array_like
            Outside temperature per step, degC.
        set_point : float or array_like
            Heating set point per step, degC (e.g. with a night setback).
        irradiance : array_like, optional
        max_power : float
            Largest heating power, W.
        warmup : int
            Steps of the start repeated first, so that the mass starts warm.

        Returns
        -------
        phi_h, theta_i : ndarray
            Heating power (W) and air temperature per step.
        """
        te = np.asarray(theta_e, float)
        n = len(te)
        sp = np.broadcast_to(np.asarray(set_point, float), (n,))
        I = np.zeros(n) if irradiance is None else np.asarray(irradiance, float)
        Ci, Cm = self.C_i/dt, self.C_m/dt
        M = np.array([[Ci + self.H_ie + self.H_im, -self.H_im],
                      [-self.H_im, Cm + self.H_im + self.H_me]])
        Minv = np.linalg.inv(M)
        x = np.array([sp[0], sp[0]], float)
        w = min(int(warmup), n)
        steps = np.r_[np.arange(w), np.arange(n)]
        P, T = np.zeros(n), np.zeros(n)
        for j, k in enumerate(steps):
            q = self.A_sol*I[k]
            b = np.array([Ci*x[0] + self.H_ie*te[k] + self.phi_0 + self.f_i*q,
                          Cm*x[1] + self.H_me*te[k] + (1 - self.f_i)*q])
            free = Minv @ b
            p = min(max((sp[k] - free[0])/Minv[0, 0], 0.0), max_power)
            x = free + Minv[:, 0]*p
            if j >= w:
                P[k], T[k] = p, x[0]
        return P, T

    def steady_power(self, theta_i, theta_e, irradiance=0.0):
        """Heating power in W that holds theta_i at constant conditions."""
        return self.H*(theta_i - theta_e) - self.phi_0 - self.A_sol*irradiance


#: Assumed error of the model in K, correlated over a day, that `gains` is weighed against.
MODEL_ERROR = 0.3

_NAMES = ("H_ie", "H_im", "H_me", "C_i", "C_m", "A_sol", "phi_0")


def fit_rc2(theta_i, theta_e, phi_h, irradiance=None, dt=HOUR, start=None, f_i=0.5, gains=None):
    """Identify an `RC2` model from measured series by an output-error fit.

    Parameters
    ----------
    theta_i, theta_e : array_like
        Measured indoor (mean air) and outdoor temperature, degC.
    phi_h : array_like
        Measured heating power, W.
    irradiance : array_like, optional
        Measured solar irradiance (e.g. global horizontal), W/m^2.
    dt : float
        Sampling interval, s.
    start : RC2, optional
        Initial guess (default: a guess from the mean heat balance).
    gains : (float, float), optional
        Expected constant gains phi_0 and their uncertainty in W. Without them only
        the weather changes separate phi_0 from H: in the mean, more gains and a larger H
        fit equally well. The expectation enters like a measurement (maximum a
        posteriori), against model errors of `MODEL_ERROR` that persist for a day.

    Returns
    -------
    model : RC2
    rmse : float
        Root mean square error of theta_i in K.

    Examples
    --------
    Data made by a known model are recovered:

    >>> import numpy as np
    >>> t = np.arange(24*14)
    >>> te = 2 + 4*np.sin(2*np.pi*t/24)
    >>> ph = np.where((t % 24) < 16, 9000.0, 0.0)
    >>> true = RC2(H_ie=120, H_im=1500, H_me=280, C_i=4e6, C_m=6e7, A_sol=0.0, phi_0=400.0)
    >>> ti, _ = true.simulate(te, ph, theta0=18.0)
    >>> m, rmse = fit_rc2(ti, te, ph)
    >>> round(float(m.H/true.H), 3), round(float(m.phi_0)), rmse < 1e-6
    (1.0, 400, True)
    """
    ti = np.asarray(theta_i, float)
    te = np.asarray(theta_e, float)
    ph = np.asarray(phi_h, float)
    I = None if irradiance is None else np.asarray(irradiance, float)
    if start is None:
        H0 = max(np.mean(ph)/max(np.mean(ti - te), 1.0), 1.0)
        start = RC2(H_ie=0.3*H0, H_im=5*H0, H_me=0.8*H0, C_i=H0*3*HOUR, C_m=H0*100*HOUR,
                    A_sol=1.0 if I is not None else 0.0, phi_0=0.1*H0)
    use_sol = I is not None
    names = [n for n in _NAMES if use_sol or n != "A_sol"]

    def unpack(p):
        kw = dict(zip(names, np.exp(np.clip(p[:-1], -30, 30)), strict=True))
        kw.setdefault("A_sol", 0.0)
        return RC2(f_i=f_i, **kw), p[-1]

    def residual(p):
        m, tm0 = unpack(p)
        # the first sample is the start state; the model predicts the rest
        sim, _ = m.simulate(te[1:], ph[1:], None if I is None else I[1:], theta0=ti[0], dt=dt,
                            theta_m0=tm0)
        if gains is None:
            return sim - ti[1:]
        return np.r_[sim - ti[1:], MODEL_ERROR*np.sqrt(24*HOUR/dt)*(m.phi_0 - gains[0])/gains[1]]

    # several starts that split the loss differently between the direct path
    # and the path through the mass; the best fit wins
    best = None
    for share in (0.2, 0.5, 0.8):
        guess = dict((n, max(getattr(start, n), 1e-3)) for n in names)
        H_path = start.H
        guess["H_ie"] = share*H_path
        guess["H_me"] = (1 - share)*H_path*1.2
        guess["H_im"] = max(guess["H_im"], 4*guess["H_me"])
        p0 = np.r_[np.log([guess[n] for n in names]), ti[0]]
        sol = least_squares(residual, p0, method="trf", x_scale="jac", max_nfev=3000,
                            ftol=1e-12, xtol=1e-12, gtol=1e-12)
        if best is None or sol.cost < best.cost:
            best = sol
    sol = best
    model, model.theta_m_start = unpack(sol.x)
    return model, float(np.sqrt(np.mean(sol.fun[:len(ti) - 1]**2)))
