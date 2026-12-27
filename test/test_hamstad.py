"""Transient hygrothermal model against test cases of the HAMSTAD project.

C.-E. Hagentoft et al., J. Thermal Envelope Building Sci. 27 (2004) 327-352.
"""

import numpy as np
import pytest

from homesweethome.assembly import Assembly, Layer
from homesweethome.constants import R_VAPOUR
from homesweethome.hygrothermal import HygricTable, simulate
from homesweethome.materials import Material


def _table(w_of_phi, k_of_w):
    """`HygricTable` from w(phi) and D_phi(w, phi, dw/dphi)."""
    # fine near saturation, where the isotherms are steep
    phi = np.r_[np.linspace(0, 0.9, 181), 1 - np.geomspace(0.0995, 1e-6, 200), 1.0]
    w = np.r_[0.0, w_of_phi(phi[1:])]
    slope = np.gradient(w, phi)
    k = np.r_[0.0, k_of_w(w[1:], phi[1:], slope[1:])]
    return HygricTable(w80=float(np.interp(0.8, phi, w)), wf=float(w[-1]), phi_points=phi, w_points=w, k_points=k)


def test_case_2_isothermal_drying_meets_the_analytic_solution():
    # Diffusivity constant in w, so that dw/dt = D d2w/dx2 has a Fourier series
    # although the isotherm is curved. Surfaces kept at 45 and 65 %, start at 95 %. The case is
    # isothermal by definition: a very large conductivity carries the latent heat away.
    D, L = 6e-10, 0.2

    def isotherm(phi):
        return 116/(1 - np.log(phi)/0.118)**0.869

    wall = Assembly([Layer(Material("t", "Prüfstoff", lambda_=1e3, rho=525, c=800, mu_min=1e5, mu_max=1e5), L)])
    table = _table(isotherm, lambda w, phi, slope: D*slope)
    hours = [100, 300, 1000]
    r = simulate(wall, 20.0, 0.65, 20.0, 0.45, hygric={0: table}, dx=0.002, phi0=0.95, theta0=20.0,
                 rsi=1e-4, rse=1e-4, beta_i=1e-4, beta_e=1e-4, steps=1000, store_every=100)
    w0, wi, we = isotherm(np.array([0.95, 0.65, 0.45]))
    n = np.arange(1, 400)[:, None]
    for t in hours:
        steady = wi + (we - wi)*r.x/L
        # start minus steady state, in sines
        c = 2/(n*np.pi)*((w0 - wi) - (w0 - we)*(-1.0)**n)
        exact = steady + (c*np.sin(n*np.pi*r.x/L)*np.exp(-D*(n*np.pi/L)**2*t*3600)).sum(axis=0)
        assert r.w[t//100] == pytest.approx(exact, abs=0.02*(w0 - we))


def _van_genuchten(wsat, parts):
    """Isotherm of the HAMSTAD materials; parts: (weight, alpha in 1/Pa, m)."""
    def w(phi):
        suction = -1000.0*R_VAPOUR*293.15*np.log(phi)
        return wsat*sum(a*(1 + (alpha*suction)**(1/(1 - m)))**(-m) for a, alpha, m in parts)
    return w


def _permeability(coefficients, T):
    def k(w, phi, slope):
        ln_k = sum(a*(w/1000)**i for i, a in enumerate(coefficients))
        return np.exp(ln_k)*1000.0*R_VAPOUR*T/phi
    return k


def test_case_5_capillary_active_interior_insulation():
    # Brick 365 mm, mortar 15 mm, insulation 40 mm inside; 0 degC/80 % outside, 20 degC/60 % inside.
    # Reference: the profile of hamopy after 150 days, read off its published plot
    # (S. Rouchier, srouchier.github.io/hamopy, example Hamstad BM5). Material functions from the same source.
    air = 2.0/1.88                   # delta_0 of this model over that of the case near 10 degC
    data = {
        "ins": (0.06, 212, 1000, 5.6, _van_genuchten(871, [(0.41, 6.122e-7, 0.6), (0.59, 1.224e-6, 0.5833)]),
                (-46.245, 294.506, -1439, 3249, -3370, 1305), 0.56),
        "mortar": (0.6, 230, 920, 50, _van_genuchten(700, [(0.2, 5.102e-5, 0.333), (0.8, 4.082e-7, 0.737)]),
                   (-40.425, 83.319, -175.961, 123.863), 0.56),
        "brick": (0.682, 1600, 1000, 7.5, _van_genuchten(373.5, [(0.46, 4.796e-5, 0.333), (0.54, 2.041e-5, 0.737)]),
                  (-36.484, 461.325, -5240, 2.907e4, -7.41e4, 6.997e4), 0.0)}
    layers, hygric = [], {}
    for k, (key, d) in enumerate([("ins", 0.04), ("mortar", 0.015), ("brick", 0.365)]):
        lam, rho, c, mu, isotherm, coefficients, rise = data[key]
        hygric[k] = _table(isotherm, _permeability(coefficients, 280.0))
        b = rise/1000*rho/lam
        # the case gives lambda of the dry material, the library wants it at 80 %
        layers.append(Layer(Material(key, key, lambda_=lam*(1 + b*hygric[k].w80/rho), rho=rho, c=c,
                                     mu_min=mu*air, mu_max=mu*air), d))
        hygric[k].lambda_supplement = b
    r = simulate(Assembly(layers), 20.0, 0.6, 0.0, 0.8, hygric=hygric, dx=[0.001, 0.001, 0.005], phi0=0.6, theta0=25.0,
                 rsi=1/8, rse=1/25, beta_i=5.8823e-8, beta_e=1.8382e-7, steps=150*24, store_every=150*24)
    x = 0.42 - r.x                   # the case counts from outside
    phi, w = (np.interp([0.36, 0.37, 0.38, 0.39, 0.40, 0.41, 0.42], x[::-1], v[-1][::-1]) for v in (r.phi, r.w))
    assert phi == pytest.approx([0.815, 0.865, 0.948, 0.945, 0.907, 0.788, 0.68], abs=0.015)
    assert w[[3, 4, 5]] == pytest.approx([59.5, 27.0, 7.5], rel=0.12)
