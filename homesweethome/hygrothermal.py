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

Not modelled: the moisture dependence of the thermal conductivity, freezing,
hysteresis of sorption, air flow through the assembly, and the
temperature dependence of the liquid transport. The model is a teaching
tool. For a proof in the sense of DIN 4108-3 or WTA 6-5 a validated program
(WUFI, Delphin) with measured material data is needed.

Numerics: finite volumes with cells of at most `dx`, implicit Euler, heat
and moisture solved one after the other in each step (tridiagonal systems).
The moisture step uses w as the unknown with phi and p linearised around the
old state, so mass is conserved to rounding. Thin layers with a fixed s_d
(membranes) get one cell with mu = s_d/d. With constant climate and no
condensation the steady state is the Glaser vapour pressure profile, a
condensation zone fills at the Glaser rate, and capillary uptake from
water contact follows m = A sqrt(t) (test/test_hygrothermal.py).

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
"""

import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.linalg.lapack import dgtsv

from .constants import (DELTA_AIR, EN15026_PHI_HIGH_LOAD, EN15026_PHI_I, EN15026_THETA_I,
                        R_SE_MOISTURE, R_SI_MOISTURE)
from .moisture import saturation_pressure

#: Latent heat of evaporation of water near 10 degC, J/kg.
H_V = 2.47e6
#: Specific heat capacity of liquid water, J/(kg K).
C_WATER = 4190.0
#: Rise of phi per kg/m^3 of water above free saturation (keeps phi at 1).
_OVERSATURATION = 1e-5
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
    """

    w80: float
    wf: float
    A: float = 0.0
    redistribution: float = 0.1
    source: str = ""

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


#: Stand-in for materials without hygric data: no storage, no capillarity.
NON_HYGROSCOPIC = Hygric(w80=1e-3, wf=1.0, A=0.0, source="non-hygroscopic")


def load_hygric(path=_DATA):
    """Hygric data per material key from a CSV file (`data/hygric.csv`)."""
    out = {}
    with open(path, encoding="utf-8") as f:
        rows = csv.DictReader(line for line in f if not line.startswith("#"))
        for row in rows:
            out[row["key"]] = Hygric(w80=float(row["w80"]), wf=float(row["wf"]),
                                     A=float(row["A"] or 0.0), source=row["source"])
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


def _grid(assembly, hygric, dx_max):
    """Cells: width, lambda, rho c, mu, Hygric, layer index."""
    rows = []
    for k, layer in enumerate(assembly.layers):
        mat = layer.parts[0][0]
        lam = sum(f*layer.part_lambda(k, assembly.heat_flow) for k, (m, f) in enumerate(layer.parts))
        rc = layer.heat_capacity()/layer.d if layer.d > 0 else 0.0
        n = 1 if mat.sd is not None else max(2, int(np.ceil(layer.d/dx_max[k])))
        mu = layer.sd()/layer.d
        hy = hygric.get(k, hygric.get(getattr(mat, "key", None), NON_HYGROSCOPIC))
        for _ in range(n):
            rows.append((layer.d/n, lam, rc, mu, hy, k))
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
             sd_si=0.0, sd_se=0.0, rain=0.0, rain_absorption=0.7, contact=False,
             liquid="auto", steps=None, store_every=1, iterations=8, tolerance=1e-6):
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
    sd_si, sd_se : float
        s_d values of coatings on the inner and outer surface, m.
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
        Largest number of Picard iterations per step for the nonlinear
        moisture functions.
    tolerance : float
        Change of the moisture content between two iterations, relative to the
        wettest cell, at which a step counts as converged. The water balance
        closes for any value.

    Returns
    -------
    HygrothermalResult
    """
    hygric = load_hygric() if hygric is None else hygric
    cells = _grid(assembly, hygric, np.broadcast_to(np.asarray(dx, float), len(assembly.layers)))
    h = np.array([c[0] for c in cells])
    lam = np.array([c[1] for c in cells])
    rc = np.array([c[2] for c in cells])
    delta = DELTA_AIR/np.array([c[3] for c in cells])
    hy = [c[4] for c in cells]
    layer = np.array([c[5] for c in cells])
    x = np.cumsum(h) - h/2
    n = len(cells)

    lengths = [np.size(v) for v in (theta_i, phi_i, theta_e, phi_e, rain, contact)]
    if steps is None:
        steps = max(lengths)
    ti, fi, te, fe, rn = _series((theta_i, phi_i, theta_e, phi_e, rain), steps)
    ct = np.resize(np.atleast_1d(np.asarray(contact, bool)), steps)

    G = 1.0/(h[:-1]/(2*lam[:-1]) + h[1:]/(2*lam[1:]))
    G_i = 1.0/(rsi + h[0]/(2*lam[0]))
    G_e = 1.0/(rse + h[-1]/(2*lam[-1]))
    Dv = 1.0/(h[:-1]/(2*delta[:-1]) + h[1:]/(2*delta[1:]))
    Dv_i = 1.0/((sd_si + 1e-4)/DELTA_AIR + h[0]/(2*delta[0]))
    Dv_e = 1.0/((sd_se + 1e-4)/DELTA_AIR + h[-1]/(2*delta[-1]))

    theta = np.full(n, 0.5*(ti[0] + te[0]) if theta0 is None else theta0, dtype=float)
    w = (np.array([m.w(phi0) for m in hy], float) if w0 is None
         else np.asarray(w0, float).copy())
    # material functions as arrays over the cells (vectorised Hygric methods)
    wf = np.array([m.wf for m in hy])
    bb = np.array([m.b for m in hy])
    AA = np.array([m.A for m in hy])
    red = np.array([m.redistribution for m in hy])
    aa = wf*(bb - 1)

    def phi_of(w):
        wc = np.minimum(np.maximum(w, 0.0), wf)
        return bb*wc/(aa + wc) + _OVERSATURATION*np.maximum(w - wf, 0.0)

    def dphi_of(w):
        wc = np.minimum(np.maximum(w, 0.0), wf)
        return np.where(w < wf, bb*aa/(aa + wc)**2, _OVERSATURATION)

    def k_liq(w, suction):
        wc = np.clip(w, 0.0, wf)
        D = 3.8*(AA/wf)**2*1000.0**(wc/wf - 1)*(1.0 if suction else red)
        return D/dphi_of(w)

    same = np.array([hy[i] is hy[i + 1] for i in range(n - 1)], bool)

    # conductance between a wet outer surface (w_f) and the centre of the last cell
    K_wet = 2*hy[-1].liquid_conductivity(hy[-1].wf, True)/h[-1] if hy[-1].A > 0 else 0.0

    T_out, W_out, F_out, t_out = [], [], [], []

    def store(k):
        T_out.append(theta.copy()); W_out.append(w.copy()); F_out.append(phi_of(w)); t_out.append(k*dt)

    store(0)
    source = np.zeros(n)                     # net vapour inflow per cell in the last step, kg/(m^2 s)
    for k in range(steps):
        # heat; vapour that condenses or is sorbed in a cell releases its latent heat
        C = (rc + C_WATER*w)*h/dt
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
        pi_ = fi[k]*saturation_pressure(ti[k])
        pe_ = fe[k]*saturation_pressure(te[k])

        def moisture_step(contact_now, g_rain):
            """New w after the step, with water on the surface or a rain flux (kg/(m^2 s)).

            Also returns the liquid uptake through the outer surface in kg/(m^2 s).
            """
            w_it = w.copy()
            # water on the surface: the surface is saturated, conductance at w_f
            Ke = K_wet if contact_now else 0.0
            for _ in range(iterations):
                f = dphi_of(w_it)
                phi_it = phi_of(w_it)
                Kc = np.zeros(n) if liquid == "none" else k_liq(w_it, suction)
                # liquid conductance between cells: arithmetic mean of the cell values
                # within a material (the exponential D_w makes a harmonic mean stall a
                # wetting front), harmonic mean across material boundaries
                harm = np.where((Kc[:-1] > 0) & (Kc[1:] > 0),
                                1.0/(h[:-1]/(2*np.maximum(Kc[:-1], 1e-300))
                                     + h[1:]/(2*np.maximum(Kc[1:], 1e-300))), 0.0)
                arith = 0.5*(Kc[:-1] + Kc[1:])/(0.5*(h[:-1] + h[1:]))
                KL = np.where(same, arith, harm)
                cL = Dv*ps[:-1] + KL
                cR = Dv*ps[1:] + KL
                diag = h/dt + 0.0
                lower = -cL*f[:-1]
                upper = -cR*f[1:]
                net0 = np.zeros(n)
                flow = cR*phi_it[1:] - cL*phi_it[:-1]
                net0[:-1] += flow
                net0[1:] -= flow
                diag[:-1] += cL*f[:-1]
                diag[1:] += cR*f[1:]
                net0[0] += Dv_i*(pi_ - ps[0]*phi_it[0])
                diag[0] += Dv_i*ps[0]*f[0]
                net0[-1] += Dv_e*(pe_ - ps[-1]*phi_it[-1]) + Ke*(1.0 - phi_it[-1]) + g_rain
                diag[-1] += (Dv_e*ps[-1] + Ke)*f[-1]
                rhs = h/dt*w + net0 + (diag - h/dt)*w_it
                rhs[:-1] += upper*w_it[1:]
                rhs[1:] += lower*w_it[:-1]
                w_new = np.maximum(_tridiag(lower, diag, upper, rhs), 0.0)
                done = np.max(np.abs(w_new - w_it)) < tolerance*max(1.0, np.max(w_new))
                uptake = Ke*(1.0 - phi_it[-1] - f[-1]*(w_new[-1] - w_it[-1])) + g_rain
                w_it = w_new
                if done:
                    break
            return w_new, uptake

        if rn[k] > 0 and not ct[k] and K_wet > 0:
            # rain: taken up completely while the material sucks faster than it rains;
            # beyond that the surface is saturated and the rest runs off
            offered = rain_absorption*rn[k]/3600.0
            w_new, uptake = moisture_step(False, offered)
            if offered > K_wet*(1.0 - phi_of(w_new)[-1]):
                w_wet, uptake_wet = moisture_step(True, 0.0)
                if uptake_wet < uptake:
                    w_new = w_wet
        else:
            w_new, _ = moisture_step(bool(ct[k]), 0.0)
        # vapour condensing (or sorbed) in each cell releases latent heat in the next step
        pv = ps*phi_of(w_new)
        fv = Dv*(pv[1:] - pv[:-1])
        source = np.zeros(n)
        source[:-1] += fv
        source[1:] -= fv
        source[0] += Dv_i*(pi_ - pv[0])
        source[-1] += Dv_e*(pe_ - pv[-1])
        w = w_new
        if (k + 1) % store_every == 0:
            store(k + 1)

    return HygrothermalResult(x=x, layer=layer, dx=h, time=np.array(t_out), theta=np.array(T_out),
                              w=np.array(W_out), phi=np.array(F_out))
