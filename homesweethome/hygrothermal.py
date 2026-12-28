"""Transient heat and moisture transport in one dimension (DIN EN 15026).

The Glaser method (`homesweethome.glaser`) is a steady-state check with a
fixed block climate: it tells whether vapour condenses, not how wet a layer
becomes over the years or how fast it dries. This module integrates the
coupled balances of heat and moisture through an assembly in time, in the
form of Künzel (1994) on which DIN EN 15026 and the programs WUFI and
Delphin rest:

    d/dt [(rho c + c_w w) theta] = d/dx (lambda dtheta/dx) + h_v d/dx (delta_p dp/dx)
    dw/dt                         = d/dx (D_phi dphi/dx + delta_p dp/dx),

with the moisture content w (kg/m^3), the relative humidity phi, the vapour
pressure p = phi p_sat(theta), the vapour permeability delta_p = delta_0/mu,
the latent heat h_v, and the liquid conduction coefficient
D_phi = D_w dw/dphi. Relative humidity is continuous across layer
boundaries, the moisture content is not; both fluxes are therefore driven by
phi and p, not by w.

Material functions, following Künzel (1994) and Krus (1995):

- sorption isotherm w(phi) = w_f (b - 1) phi/(b - phi), with b > 1 fixed by
  the moisture content w_80 at 80 % relative humidity and the free water
  saturation w_f. Above w_f the model lets phi rise only marginally, so
  condensate collects as liquid at saturation;
- capillary transport coefficient for suction from the water absorption
  coefficient A: D_ws(w) = 3.8 (A/w_f)^2 1000^(w/w_f - 1) m^2/s, and for
  redistribution (no water on the surface) D_ww = `redistribution` D_ws,
  one tenth by default (one decade lower at w_f, Künzel 1994).

Boundary conditions: heat and vapour exchange with the inside and outside
air through surface resistances; on the outside optionally driving rain
(kg/m^2 per hour, of which the share `rain_absorption` stays on the surface
and is taken up as fast as the material can suck, the rest runs off) or contact with liquid water (capillary uptake test).

The thermal conductivity rises with the moisture content where the data give
a supplement; the design value holds at 80 % relative humidity. Wood and
moisture-variable vapour retarders let more vapour through in humid air
(`constants.SD_HUMIDITY`; wood from the dry to the wet value of mu). Room air
that leaks into a component is a source of moisture at its cold side
(`leak`), after the infiltration model of WTA 6-2.

Not modelled: freezing, hysteresis of sorption, the temperature dependence of
sorption and of the liquid transport, and the heat that leaking air carries. The model is a teaching
tool. For a proof in the sense of DIN 4108-3 or WTA 6-5 a validated program
(WUFI, Delphin) with measured material data is needed.

Numerics: finite volumes with cells of at most `dx`, implicit Euler, heat
and moisture solved one after the other in each step (tridiagonal systems).
The moisture step uses w as the unknown with phi and p linearised around the
old state, so mass is conserved to rounding. Thin layers with a fixed s_d
(membranes) get one cell with mu = s_d/d. With constant climate and no
condensation the steady state is the Glaser vapour pressure profile, a
condensation zone fills at the Glaser rate, and capillary uptake from
water contact follows m = A sqrt(t) (test/test_hygrothermal.py). Cases 2 and 5
of the HAMSTAD project, the drying of a wall with an analytic solution and a wall with
capillary active interior insulation, are met too (test/test_hamstad.py).

The time loop exists twice: here in Python, and compiled from C in `homesweethome.kernel`, which is some
25 times faster in the browser. Change both together.

Hygric data come from `homesweethome/data/hygric.csv` (`load_hygric`), keyed
like the material database; materials without an entry are treated as
non-hygroscopic and non-capillary (mineral wool, EPS, membranes).

References
----------
H. M. Künzel: Verfahren zur ein- und zweidimensionalen Berechnung des
gekoppelten Wärme- und Feuchtetransports in Bauteilen mit einfachen
Kennwerten. Dissertation, Universität Stuttgart, 1994.
M. Krus: Feuchtetransport- und Speicherkoeffizienten poröser mineralischer
Baustoffe. Dissertation, Universität Stuttgart, 1995.
M. Krus, A. Holm: Approximationsverfahren für die Bestimmung
feuchtetechnischer Materialkennwerte. 10. Bauklimatisches Symposium,
Dresden 1999.
O. Tuominen u. a.: Thermal and moisture properties of calcium silicate
insulation boards. MATEC Web of Conferences 282 (2019) 02065.
DIN EN 15026:2007-07: Wärme- und feuchtetechnisches Verhalten von
Bauteilen und Bauelementen, Bewertung der Feuchteübertragung durch
numerische Simulation.
WTA-Merkblatt 6-2:2014: Simulation wärme- und feuchtetechnischer Prozesse.
C.-E. Hagentoft u. a.: Assessment method of numerical prediction models for
combined heat, air and moisture transfer in building components: benchmarks
for one-dimensional cases. J. Thermal Envelope Building Sci. 27 (2004) 327-352.
Wood Handbook, FPL-GTR-190, Forest Products Laboratory 2010, chapter 4 (`wood_equilibrium`).
"""

import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.linalg.lapack import dgtsv

from .constants import (BETA_E, BETA_I, DELTA_AIR, EN15026_PHI_HIGH_LOAD, EN15026_PHI_I, EN15026_THETA_I,
                        R_SE_MOISTURE, R_SI_MOISTURE, R_VAPOUR, SD_HUMIDITY, T_ZERO_CELSIUS, VAPOUR_PHI)
from .kernel import load as load_kernel
from .moisture import saturation_pressure

#: Latent heat of evaporation of water near 10 degC, J/kg.
H_V = 2.47e6
#: Specific heat capacity of liquid water, J/(kg K).
C_WATER = 4190.0
#: Rise of phi per kg/m^3 of water above free saturation (keeps phi at 1).
_OVERSATURATION = 1e-5
#: A time step whose iteration does not converge is split into at most this many moisture steps.
_SUBSTEPS = 16
_DATA = Path(__file__).parent/"data"/"hygric.csv"


@dataclass
class Hygric:
    """Hygric material functions after Künzel (1994).

    Attributes
    ----------
    w80 : float
        Equilibrium moisture content at 80 % relative humidity, kg/m^3.
    wf : float
        Free water saturation, kg/m^3.
    A : float
        Water absorption coefficient, kg/(m^2 s^0.5); 0 for no capillary
        transport.
    redistribution : float
        Ratio of the redistribution to the suction coefficient.
    source : str
        Where the values come from.
    lambda_supplement : float
        Rise of the thermal conductivity in per cent per mass per cent of
        moisture, b in lambda = lambda_dry (1 + b w/rho) (Künzel 1994, eq. 27).
    """

    w80: float
    wf: float
    A: float = 0.0
    redistribution: float = 0.1
    source: str = ""
    lambda_supplement: float = 0.0

    @property
    def b(self):
        """Approximation factor b > 1 from w80 = wf (b - 1) 0.8/(b - 0.8)."""
        r = self.w80/(0.8*self.wf)
        return (1 - 0.8*r)/(1 - r)

    def w(self, phi):
        """Moisture content in kg/m^3 at relative humidity phi (0 ... 1)."""
        phi = np.clip(np.asarray(phi, float), 0.0, 1.0)
        b = self.b
        return self.wf*(b - 1)*phi/(b - phi)

    def phi(self, w):
        """Relative humidity at moisture content w (marginally above 1 beyond wf)."""
        w = np.maximum(np.asarray(w, float), 0.0)
        b = self.b
        wc = np.minimum(w, self.wf)
        return b*wc/(self.wf*(b - 1) + wc) + _OVERSATURATION*np.maximum(w - self.wf, 0.0)

    def dphi_dw(self, w):
        """Slope of the inverse isotherm, m^3/kg."""
        w = np.maximum(np.asarray(w, float), 0.0)
        b = self.b
        a = self.wf*(b - 1)
        return np.where(w < self.wf, b*a/(a + np.minimum(w, self.wf))**2,
                        _OVERSATURATION)

    def D_ws(self, w):
        """Capillary transport coefficient for suction, m^2/s (Künzel 1994)."""
        w = np.clip(np.asarray(w, float), 0.0, self.wf)
        return 3.8*(self.A/self.wf)**2*1000.0**(w/self.wf - 1)

    def liquid_conductivity(self, w, suction=True):
        """D_phi = D_w dw/dphi in kg/(m s), the coefficient of the phi gradient."""
        D = self.D_ws(w)*(1.0 if suction else self.redistribution)
        return D/self.dphi_dw(w)


@dataclass
class HygricTable(Hygric):
    """Hygric material functions given as a table over the relative humidity.

    For materials whose sorption isotherm the approximation of `Hygric` does
    not meet, above all wood (`wood_hygric`), and for the test cases of
    HAMSTAD. Between the points w and D_phi are linear in phi.

    Attributes
    ----------
    phi_points, w_points : ndarray
        Points of the isotherm, both strictly increasing, from (0, 0) to (1, w_f).
    k_points : ndarray, optional
        Liquid conduction coefficient D_phi in kg/(m s) at these points; it
        holds for suction and redistribution alike. Default: none.
    """

    phi_points: np.ndarray = None
    w_points: np.ndarray = None
    k_points: np.ndarray = None

    def __post_init__(self):
        self._slopes = np.append(np.diff(self.phi_points)/np.diff(self.w_points), _OVERSATURATION)

    def w(self, phi):
        """Moisture content in kg/m^3 at relative humidity phi (0 ... 1)."""
        return np.interp(phi, self.phi_points, self.w_points)

    def phi(self, w):
        """Relative humidity at moisture content w (marginally above 1 beyond wf)."""
        w = np.asarray(w, float)
        return np.interp(w, self.w_points, self.phi_points) + _OVERSATURATION*np.maximum(w - self.wf, 0.0)

    def dphi_dw(self, w):
        """Slope of the inverse isotherm, m^3/kg."""
        k = np.searchsorted(self.w_points, w, side="right") - 1
        return self._slopes[np.maximum(k, 0)]

    def liquid_conductivity(self, w, suction=True):
        """D_phi in kg/(m s), the coefficient of the phi gradient."""
        if self.k_points is None:
            return np.zeros(np.shape(w))
        return np.interp(np.interp(w, self.w_points, self.phi_points), self.phi_points, self.k_points)


def wood_equilibrium(phi, theta=20.0):
    """Equilibrium moisture content of wood as a mass fraction (Wood Handbook, eq. 4-5).

    Parameters
    ----------
    phi : float or array_like
        Relative humidity, 0 ... 1.
    theta : float
        Temperature, degC.

    Examples
    --------
    >>> [round(100*float(wood_equilibrium(p)), 1) for p in (0.5, 0.8, 0.95)]
    [9.3, 16.0, 23.9]
    """
    t = theta
    W = 349 + 1.29*t + 0.0135*t**2
    K = 0.805 + 0.000736*t - 0.00000273*t**2
    K1 = 6.27 - 0.00938*t - 0.000303*t**2
    K2 = 1.91 + 0.0407*t - 0.000293*t**2
    h = K*np.asarray(phi, float)
    return 18.0/W*(h/(1 - h) + (K1*h + 2*K1*K2*h**2)/(1 + K1*h + K1*K2*h**2))


def wood_hygric(w80, source="", lambda_supplement=0.0):
    """`HygricTable` with the shape of the isotherm of wood through w80 (kg/m^3).

    The table ends at fibre saturation. Free water beyond it stays in its
    cell and leaves only as vapour, which is on the safe side for wood that is
    wetted from one face.
    """
    phi = np.linspace(0.0, 1.0, 101)
    w = w80*wood_equilibrium(phi)/wood_equilibrium(0.8)
    return HygricTable(w80=w80, wf=float(w[-1]), source=source, lambda_supplement=lambda_supplement,
                       phi_points=phi, w_points=w)


#: Stand-in for materials without hygric data: only the vapour in their air (9.4 g/m^3
#: at saturation and 10 degC), no capillarity.
NON_HYGROSCOPIC = HygricTable(w80=0.8*9.4e-3, wf=9.4e-3, source="non-hygroscopic",
                              phi_points=np.array([0.0, 1.0]), w_points=np.array([0.0, 9.4e-3]))


def load_hygric(path=_DATA):
    """Hygric data per material key from a CSV file (`data/hygric.csv`)."""
    out = {}
    with open(path, encoding="utf-8") as f:
        rows = csv.DictReader(line for line in f if not line.startswith("#"))
        for row in rows:
            b = float(row["b"] or 0.0)
            if row["wf"] == "holz":
                out[row["key"]] = wood_hygric(float(row["w80"]), row["source"], b)
            else:
                out[row["key"]] = Hygric(w80=float(row["w80"]), wf=float(row["wf"]), A=float(row["A"] or 0.0),
                                         source=row["source"], lambda_supplement=b)
    return out


@dataclass
class HygrothermalResult:
    """Stored states of a hygrothermal simulation.

    Attributes
    ----------
    x : ndarray
        Cell centres, m from the inner surface.
    layer : ndarray
        Layer index of each cell.
    dx : ndarray
        Cell widths, m.
    time : ndarray
        Time of each stored state, s (0 = start).
    theta, w, phi : ndarray
        Temperature (degC), moisture content (kg/m^3) and relative humidity
        per stored state (rows) and cell (columns).
    """

    x: np.ndarray
    layer: np.ndarray
    dx: np.ndarray
    time: np.ndarray
    theta: np.ndarray
    w: np.ndarray
    phi: np.ndarray

    def layer_water(self, k):
        """Water content of layer k over time, kg/m^2."""
        m = self.layer == k
        return (self.w[:, m]*self.dx[m]).sum(axis=1)

    def total_water(self):
        """Water content of the whole assembly over time, kg/m^2."""
        return (self.w*self.dx).sum(axis=1)

    def layer_mass_percent(self, k, rho):
        """Mean moisture of layer k in mass per cent of the dry material."""
        m = self.layer == k
        return 100*self.layer_water(k)/(rho*self.dx[m].sum())


def indoor_climate(theta_e, load="normal", hours_per_day=24):
    """Indoor temperature and humidity of DIN EN 15026, Annex C.

    Parameters
    ----------
    theta_e : array_like
        Hourly outside temperature, degC; the daily mean drives the indoor
        climate (a running 24 h mean is used).
    load : str
        "normal" or "high" moisture load.

    Returns
    -------
    theta_i, phi_i : ndarray
        Hourly inside temperature (degC) and relative humidity.
    """
    te = np.asarray(theta_e, float)
    k = np.ones(hours_per_day)/hours_per_day
    pad = np.r_[te[-hours_per_day//2:], te, te[:hours_per_day//2 - 1]]
    tm = np.convolve(pad, k, mode="valid")[:len(te)]
    (t0, v0), (t1, v1) = EN15026_THETA_I
    theta_i = np.interp(tm, [t0, t1], [v0, v1])
    (t0, v0), (t1, v1) = EN15026_PHI_I
    phi_i = np.interp(tm, [t0, t1], [v0, v1])
    if load == "high":
        phi_i = phi_i + EN15026_PHI_HIGH_LOAD
    return theta_i, phi_i


def _mu_curve(layer, sd_humidity):
    """mu of a layer at the humidities `VAPOUR_PHI`; constant except for wood and variable membranes."""
    mat = layer.parts[0][0]
    if mat.key in sd_humidity:
        return tuple(sd/layer.d for sd in sd_humidity[mat.key])
    if mat.category == "Holz und Holzwerkstoffe":
        return mat.mu_max, mat.mu_min, mat.mu_min
    return (layer.sd()/layer.d,)*len(VAPOUR_PHI)


def _grid(assembly, hygric, dx_max, sd_humidity=SD_HUMIDITY):
    """Cells: width, lambda, rho c, mu at the humidities `VAPOUR_PHI`, Hygric, layer index, rho."""
    rows = []
    for k, layer in enumerate(assembly.layers):
        mat = layer.parts[0][0]
        lam = sum(f*layer.part_lambda(k, assembly.heat_flow) for k, (m, f) in enumerate(layer.parts))
        rc = layer.heat_capacity()/layer.d if layer.d > 0 else 0.0
        n = 1 if mat.sd is not None else max(2, int(np.ceil(layer.d/dx_max[k])))
        mu = _mu_curve(layer, sd_humidity)
        hy = hygric.get(k, hygric.get(getattr(mat, "key", None), NON_HYGROSCOPIC))
        for _ in range(n):
            rows.append((layer.d/n, lam, rc, mu, hy, k, mat.rho))
    return rows


def _tridiag(lower, diag, upper, rhs):
    """Solve a tridiagonal system (LAPACK directly: `solve_banded` spends most of its time on checks)."""
    x, info = dgtsv(lower, diag, upper, rhs)[-2:]
    if info:
        raise np.linalg.LinAlgError("singular matrix")
    return x


def _series(values, steps):
    out = []
    for v in values:
        a = np.atleast_1d(np.asarray(v, float))
        if len(a) == 1:
            a = np.full(steps, a[0])
        if len(a) != steps:
            raise ValueError("climate series must have equal length or be scalars")
        out.append(a)
    return out


def simulate(assembly, theta_i, phi_i, theta_e, phi_e, hygric=None, dt=3600.0, dx=0.005,
             w0=None, phi0=0.5, theta0=None, rsi=R_SI_MOISTURE, rse=R_SE_MOISTURE,
             beta_i=BETA_I, beta_e=BETA_E, sd_si=0.0, sd_se=0.0, leak=0.0, leak_layer=None, rain=0.0, rain_absorption=0.7, contact=False,
             liquid="auto", steps=None, store_every=1, iterations=8, tolerance=1e-4, sd_humidity=None, compiled=None):
    """Transient heat and moisture transport through an assembly.

    Parameters
    ----------
    assembly : homesweethome.assembly.Assembly
        Layers from inside to outside; the first part of each layer gives mu
        and the hygric data, the area weighted conductivity the heat flow.
    theta_i, phi_i, theta_e, phi_e : float or array_like
        Inside and outside air temperature (degC) and relative humidity per
        time step; scalars are held constant.
    hygric : dict, optional
        `Hygric` per layer index or material key. Default: `load_hygric()`.
        Layers without an entry are non-hygroscopic and non-capillary.
    dt : float
        Time step, s.
    dx : float or sequence of float
        Largest cell width, m; a sequence gives one value per layer. Rain on a
        plaster that sucks slowly needs about 2 mm in that layer: too wide a
        cell takes up too much before its surface counts as saturated.
    w0 : array_like, optional
        Initial moisture content per cell, kg/m^3; by default the isotherm
        value at `phi0`.
    phi0 : float
        Initial relative humidity of all cells when `w0` is not given.
    theta0 : float or array_like, optional
        Initial temperature of all cells or of each cell (with `w0`, to go on
        from the last state of an earlier run); default the mean of the first
        inside and outside temperature.
    rsi, rse : float
        Surface heat transfer resistances, m^2 K/W.
    beta_i, beta_e : float
        Vapour transfer coefficients of the inner and outer surface, kg/(m^2 s Pa).
    sd_si, sd_se : float
        s_d values of coatings on the inner and outer surface, m.
    leak : float or array_like
        Room air that leaks into the assembly per step, m^3/(m^2 h). The vapour
        it holds beyond saturation at the inner face of `leak_layer` stays there
        (infiltration model of WTA 6-2), up to free saturation.
    leak_layer : int, optional
        Index of the layer on whose inner 5 mm the leaking air condenses.
    rain : float or array_like
        Driving rain on the outer surface per step, kg/(m^2 h), e.g. from
        `homesweethome.climate.ClimateData.driving_rain`. A surface without
        hygric data (non-capillary) takes up none.
    rain_absorption : float
        Share of the driving rain that the surface can take up (DIN EN 15026
        practice 0.7; the rest splashes off).
    contact : bool or array_like
        Outer surface in contact with liquid water (capillary uptake).
    liquid : str
        "auto" (suction in steps with rain or water contact, redistribution
        otherwise), "suction", "redistribution" or "none".
    steps : int, optional
        Number of time steps if the climate is given as scalars.
    store_every : int
        Store every n-th state.
    iterations : int
        Largest number of Picard iterations for the nonlinear moisture
        functions; a step that needs more is split in two.
    tolerance : float
        Change of the moisture content between two iterations, relative to the
        wettest cell, at which a step counts as converged. The water balance
        closes for any value.
    sd_humidity : dict, optional
        s_d values of variable vapour retarders at `constants.VAPOUR_PHI`, by
        material key. Default: `constants.SD_HUMIDITY`.
    compiled : bool, optional
        True: only with the compiled loop of `homesweethome.kernel`, False: with the loop in Python.
        Default: compiled where that is possible. The results agree up to rounding.

    Returns
    -------
    HygrothermalResult
    """
    hygric = load_hygric() if hygric is None else hygric
    cells = _grid(assembly, hygric, np.broadcast_to(np.asarray(dx, float), len(assembly.layers)),
                  SD_HUMIDITY if sd_humidity is None else sd_humidity)
    h = np.array([c[0] for c in cells])
    lam = np.array([c[1] for c in cells])
    rc = np.array([c[2] for c in cells])
    mu = np.array([c[3] for c in cells]).T
    variable = bool(np.any(mu != mu[0]))
    delta = DELTA_AIR/mu[0]
    hy = [c[4] for c in cells]
    layer = np.array([c[5] for c in cells])
    x = np.cumsum(h) - h/2
    n = len(cells)

    lengths = [np.size(v) for v in (theta_i, phi_i, theta_e, phi_e, rain, contact, leak)]
    if steps is None:
        steps = max(lengths)
    ti, fi, te, fe, rn, lk = _series((theta_i, phi_i, theta_e, phi_e, rain, leak), steps)
    ct = np.resize(np.atleast_1d(np.asarray(contact, bool)), steps)

    def series(k, r_in, r_out):
        """Conductances between the cells and to the inside and outside for conductivities k."""
        r = h/(2*k)
        return 1.0/(r[:-1] + r[1:]), 1.0/(r_in + r[0]), 1.0/(r_out + r[-1])

    # the design value of lambda holds at 80 % relative humidity
    lam_rise = np.array([c[4].lambda_supplement/c[6] if c[4].lambda_supplement else 0.0 for c in cells])
    lam_dry = lam/(1 + lam_rise*np.array([c[4].w80 for c in cells]))
    wet_lambda = bool(lam_rise.any())
    G, G_i, G_e = series(lam, rsi, rse)
    rv_i, rv_e = 1/beta_i + sd_si/DELTA_AIR, 1/beta_e + sd_se/DELTA_AIR
    Dv, _, _ = series(delta, rv_i, rv_e)
    if leak_layer is None:
        if lk.any():
            raise ValueError("leak needs leak_layer")
        i_leak = 0
        share = np.ones(1)
    else:
        i_leak = int(np.argmax(layer == leak_layer))
        depth = np.cumsum(h[layer == leak_layer])
        share = h[layer == leak_layer][:int(np.searchsorted(depth, 0.005 - 1e-9)) + 1]
        share = share/share.sum()
    leaking = slice(i_leak, i_leak + len(share))

    theta = np.full(n, 0.5*(ti[0] + te[0]) if theta0 is None else theta0, dtype=float)
    w = (np.array([m.w(phi0) for m in hy], float) if w0 is None
         else np.asarray(w0, float).copy())
    # material functions as arrays over the cells (vectorised Hygric methods)
    wf = np.array([m.wf for m in hy])
    bb = np.array([2.0 if isinstance(m, HygricTable) else m.b for m in hy])     # tables: overwritten below
    AA = np.array([m.A for m in hy])
    red = np.array([m.redistribution for m in hy])
    aa = wf*(bb - 1)

    # Materials with a table: all tables in one, each shifted along w behind the one before, so that one
    # search serves every cell. A call of NumPy costs far more than the arithmetic on some 30 cells.
    is_table = np.array([isinstance(m, HygricTable) for m in hy])
    tables = sorted({id(m): m for m in hy if isinstance(m, HygricTable)}.values(), key=lambda m: m.wf)
    shift, end = np.zeros(n), 0.0
    for t in tables:
        shift[[m is t for m in hy]] = end
        end += t.wf + 1.0
    if tables:
        ends = np.cumsum([0.0] + [t.wf + 1.0 for t in tables[:-1]])
        knots = np.concatenate([t.w_points + e for t, e in zip(tables, ends, strict=True)])
        knot_w, knot_phi, knot_slope = (np.concatenate(v) for v in zip(
            *((t.w_points, t.phi_points, t._slopes) for t in tables), strict=True))
    conducting = [(np.flatnonzero([m is t for m in hy]), t) for t in tables if t.k_points is not None]
    capillary = bool(AA.any() or conducting) and liquid != "none"
    ab, logD, factor = bb*aa, np.log(1000.0)/wf, {True: 3.8*(AA/wf)**2/1000.0}
    factor[False] = factor[True]*red

    def state_of(w):
        """Relative humidity and its slope dphi/dw at the moisture content w >= 0."""
        wc = np.minimum(w, wf)
        s_ = 1.0/(aa + wc)
        phi = bb*wc*s_ + _OVERSATURATION*(w - wc)
        slope = np.where(w < wf, ab*s_*s_, _OVERSATURATION)
        if tables:
            i = knots.searchsorted(wc + shift, "right") - 1
            sl = knot_slope[i]
            phi = np.where(is_table, knot_phi[i] + sl*(w - knot_w[i]), phi)
            slope = np.where(is_table, sl, slope)
        return phi, slope

    def k_liq(w, slope, suction):
        out = factor[suction]*np.exp(logD*np.minimum(w, wf))/slope      # tables have A = 0
        for cells_, table in conducting:
            out[cells_] = table.liquid_conductivity(w[cells_], suction)
        return out

    # faces between two materials; within a material the liquid conductance is an arithmetic mean
    borders = np.flatnonzero([hy[i] is not hy[i + 1] for i in range(n - 1)])
    h_mid, h_in, h_out = h[:-1] + h[1:], h[borders]/2, h[borders + 1]/2

    # conductance between a wet outer surface (w_f) and the centre of the last cell
    K_wet = 2*hy[-1].liquid_conductivity(hy[-1].wf, True)/h[-1] if hy[-1].A > 0 else 0.0

    kernel = None if compiled is False else load_kernel()
    if kernel is not None and n <= kernel.max_cells:
        first, count, leaks = np.zeros(n), np.zeros(n), np.zeros(n)
        leaks[leaking] = share
        at = 0
        for t in tables:
            own = [m is t for m in hy]
            first[own], count[own] = at, len(t.w_points)
            at += len(t.w_points)
        knot_k = [np.zeros(len(t.w_points)) if t.k_points is None else t.k_points for t in tables]
        kinds = [id(m) for m in hy]
        out = kernel.run(
            steps, store_every, iterations, {"auto": 0, "suction": 1, "none": 3}.get(liquid, 2), capillary,
            [dt, rsi, rse, rv_i, rv_e, K_wet, tolerance, rain_absorption, DELTA_AIR, H_V, C_WATER, R_VAPOUR,
             T_ZERO_CELSIUS, *VAPOUR_PHI],
            np.array([h, lam_dry, lam_rise, rc, *mu, wf, bb, aa, factor[True], factor[False],
                      [kinds.index(k) for k in kinds], leaks, first, count]),
            np.array([knot_w, knot_phi, knot_slope, np.concatenate(knot_k)]) if tables else np.zeros((4, 0)),
            i_leak, np.array([ti, fi, te, fe, rn, lk, ct]), theta, w)
        out = np.concatenate([[[theta, w, state_of(w)[0]]], out])
        return HygrothermalResult(x=x, layer=layer, dx=h, time=np.arange(len(out))*store_every*dt,
                                  theta=out[:, 0], w=out[:, 1], phi=out[:, 2])
    if compiled:
        raise RuntimeError("the compiled kernel is not available here or takes fewer cells")

    T_out, W_out, F_out, t_out = [], [], [], []

    def store(k):
        T_out.append(theta.copy()); W_out.append(w.copy()); F_out.append(state[0]); t_out.append(k*dt)

    state = state_of(w)                      # phi and dphi/dw at w, kept from step to step
    ps_i, ps_e = saturation_pressure(ti), saturation_pressure(te)
    dry_points, d_points = np.array(VAPOUR_PHI), np.diff(VAPOUR_PHI)
    mu_low, mu_rise, cell = mu[:-1], np.diff(mu, axis=0)/d_points[:, None], np.arange(n)
    half = h/2
    store(0)
    source = np.zeros(n)                     # net vapour inflow per cell in the last step, kg/(m^2 s)
    for k in range(steps):
        # heat; vapour that condenses or is sorbed in a cell releases its latent heat
        C = (rc + C_WATER*w)*h/dt
        if wet_lambda:
            G, G_i, G_e = series(lam_dry*(1 + lam_rise*np.minimum(w, wf)), rsi, rse)
        if variable:
            # vapour permeability at the humidity at the start of the step
            f0 = np.minimum(np.maximum(state[0], VAPOUR_PHI[0]), VAPOUR_PHI[-1])
            j = (f0 > VAPOUR_PHI[1]).astype(int)
            delta = DELTA_AIR/(mu_low[j, cell] + mu_rise[j, cell]*(f0 - dry_points[j]))
            rv = half/delta
            Dv = 1.0/(rv[:-1] + rv[1:])
        diag = C.copy()
        diag[:-1] += G
        diag[1:] += G
        diag[0] += G_i
        diag[-1] += G_e
        rhs = C*theta + H_V*source
        rhs[0] += G_i*ti[k]
        rhs[-1] += G_e*te[k]
        theta = _tridiag(-G, diag, -G, rhs)

        # moisture: unknown w, Picard iterations with phi linearised around the
        # current iterate w_it: phi = phi(w_it) + f(w_it) (w - w_it), p = ps phi
        ps = saturation_pressure(theta)
        suction = {"auto": bool(rn[k] > 0 or ct[k]), "suction": True}.get(liquid, False)
        pi_ = fi[k]*ps_i[k]
        pe_ = fe[k]*ps_e[k]

        # vapour that leaking room air leaves at the cold face, kg/(m^2 s)
        g_leak = 0.0
        if lk[k] > 0 and w[leaking] @ share < wf[i_leak]:
            c_i = pi_/(R_VAPOUR*(ti[k] + T_ZERO_CELSIUS))
            c_s = ps[i_leak]/(R_VAPOUR*(theta[i_leak] + T_ZERO_CELSIUS))
            g_leak = lk[k]/3600.0*max(0.0, c_i - c_s)

        def moisture_step(w, state, dt_w, contact_now, g_rain):
            """New w after a step of dt_w from w, with water on the surface or a rain flux (kg/(m^2 s)).

            `state` is `state_of(w)`. Also returns that of the new w, the liquid uptake through the outer
            surface in kg/(m^2 s) and the vapour conductances of the surfaces.
            """
            w_it, start, storage = w, state, h/dt_w
            # water on the surface: the surface is saturated, conductance at w_f
            Ke = K_wet if contact_now else 0.0
            for it in range(iterations):
                phi_it, f = state
                cL, cR = Dv*ps[:-1], Dv*ps[1:]
                liquid_i = liquid_e = 0.0
                if capillary:
                    # liquid conductance between cells: arithmetic mean of the cell values
                    # within a material (the exponential D_w makes a harmonic mean stall a
                    # wetting front), harmonic mean across material boundaries
                    Kc = k_liq(w_it, f, suction)
                    KL = (Kc[:-1] + Kc[1:])/h_mid
                    if len(borders):
                        k0, k1 = Kc[borders], Kc[borders + 1]
                        KL[borders] = k0*k1/np.maximum(h_in*k1 + h_out*k0, 1e-300)
                    cL, cR = cL + KL, cR + KL
                    liquid_i, liquid_e = Kc[0]/ps[0], Kc[-1]/ps[-1]
                lower, upper = -cL*f[:-1], -cR*f[1:]
                flow = cR*phi_it[1:] - cL*phi_it[:-1]
                gain = np.zeros(n)                  # diagonal without the storage
                gain[:-1] -= lower
                gain[1:] -= upper
                net0 = np.zeros(n)
                net0[:-1] += flow
                net0[1:] -= flow
                # the surface dries as vapour through the air film; the half cell behind it
                # supplies vapour and liquid side by side
                Dv_i = 1.0/(rv_i + 1.0/(2*(delta[0] + liquid_i)/h[0]))
                Dv_e = 1.0/(rv_e + 1.0/(2*(delta[-1] + liquid_e)/h[-1]))
                net0[0] += Dv_i*(pi_ - ps[0]*phi_it[0])
                gain[0] += Dv_i*ps[0]*f[0]
                net0[-1] += Dv_e*(pe_ - ps[-1]*phi_it[-1]) + Ke*(1.0 - phi_it[-1]) + g_rain
                gain[-1] += (Dv_e*ps[-1] + Ke)*f[-1]
                if g_leak:
                    net0[leaking] += g_leak*share
                rhs = storage*w + net0 + gain*w_it
                rhs[:-1] += upper*w_it[1:]
                rhs[1:] += lower*w_it[:-1]
                w_raw = _tridiag(lower, storage + gain, upper, rhs)
                w_new = np.maximum(w_raw, 0.0)
                # a cell cut off at zero would add water to the balance
                cut = w_raw.min() < 0 and (w_new - w_raw) @ h > 1e-9
                done = not cut and np.abs(w_new - w_it).max() < tolerance*max(1.0, w_new.max())
                uptake = Ke*(1.0 - phi_it[-1] - f[-1]*(w_new[-1] - w_it[-1])) + g_rain
                # after two full steps half steps, which end the to and fro of a front
                w_it = w_new if done or it < 2 else 0.5*(w_it + w_new)
                if done:
                    break
                state = state_of(w_it)
            if not done and dt_w > dt/_SUBSTEPS:
                # steep fronts: the same in two halves
                w_half, state, up1, _, _ = moisture_step(w, start, dt_w/2, contact_now, g_rain)
                w_new, state, up2, Dv_i, Dv_e = moisture_step(w_half, state, dt_w/2, contact_now, g_rain)
                return w_new, state, 0.5*(up1 + up2), Dv_i, Dv_e
            if cut:
                # keep the balance: the little water added at the cut-off cells comes from all cells
                w_new = w_new*(w_raw @ h)/(w_new @ h)
            return w_new, state_of(w_new), uptake, Dv_i, Dv_e

        if rn[k] > 0 and not ct[k] and K_wet > 0:
            # rain: taken up completely while the material sucks faster than it rains;
            # beyond that the surface is saturated and the rest runs off
            offered = rain_absorption*rn[k]/3600.0
            w_new, new, uptake, Dv_i, Dv_e = moisture_step(w, state, dt, False, offered)
            if offered > K_wet*(1.0 - new[0][-1]):
                w_wet, wet, uptake_wet, wet_i, wet_e = moisture_step(w, state, dt, True, 0.0)
                if uptake_wet < uptake:
                    w_new, new, Dv_i, Dv_e = w_wet, wet, wet_i, wet_e
        else:
            w_new, new, _, Dv_i, Dv_e = moisture_step(w, state, dt, bool(ct[k]), 0.0)
        # vapour condensing (or sorbed) in each cell releases latent heat in the next step
        pv = ps*new[0]
        fv = Dv*(pv[1:] - pv[:-1])
        source = np.zeros(n)
        source[:-1] += fv
        source[1:] -= fv
        source[0] += Dv_i*(pi_ - pv[0])
        source[-1] += Dv_e*(pe_ - pv[-1])
        source[leaking] += g_leak*share
        w, state = w_new, new
        if (k + 1) % store_every == 0:
            store(k + 1)

    return HygrothermalResult(x=x, layer=layer, dx=h, time=np.array(t_out), theta=np.array(T_out),
                              w=np.array(W_out), phi=np.array(F_out))
