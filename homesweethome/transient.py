"""Transient heat conduction through layered components.

Two complementary descriptions of a wall whose temperatures change in time:

* **Harmonic (matrix) method** of DIN EN ISO 13786. For a temperature that
  oscillates with period P, every homogeneous layer has a 2x2 transfer
  matrix that maps temperature and heat flux amplitudes from one face to the
  other. Their product gives the dynamic characteristics of the component:
  thermal admittances, periodic thermal transmittance, decrement factor,
  time shift (Phasenverschiebung), the temperature amplitude ratio (TAV) of
  DIN 4108 and the effective areal heat capacities.
* **Finite volumes in time** (`assembly_network`): the component is cut
  into thin slices, each a capacity with resistances to its neighbours, and
  the resulting RC network (`homesweethome.network`) is integrated for
  arbitrary weather.

Both meet in `reduce`, which replaces the layer stack by a small RC element
(2R1C or 3R2C) whose steady resistance equals R_T and whose admittances at the
period of one day match those of the matrix method. These small elements are
the building blocks of the building model.

Conventions
-----------
Complex amplitudes vary as exp(+i omega t). The state vector is
[theta, q] with the heat flux density q positive from inside to outside, and

    [theta, q]_outside = M [theta, q]_inside,
    M = M_se M_N ... M_1 M_si,

with the layers numbered from the inside. A layer of thickness d has, with
k = (1 + i)/delta and the periodic penetration depth
delta = sqrt(lambda P/(pi rho c)),

    M = [[cosh kd, -sinh(kd)/(lambda k)], [-lambda k sinh kd, cosh kd]],

a surface resistance R the matrix [[1, -R], [0, 1]], and a lumped
capacity C the matrix [[1, 0], [-i omega C, 1]].

References
----------
DIN EN ISO 13786:2018, Thermal performance of building components - Dynamic
thermal characteristics - Calculation methods.

H. S. Carslaw and J. C. Jaeger, "Conduction of Heat in Solids", 2nd ed.,
Oxford (1959), chapter 2.6.
"""

from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares

from .network import ThermalNetwork

DAY = 86400.0


# --- the matrix method ---------------------------------------------------------
def penetration_depth(material, period=DAY):
    """Periodic penetration depth delta = sqrt(lambda P/(pi rho c)) in m."""
    return np.sqrt(material.lambda_*period/(np.pi*material.rho*material.c))


def layer_matrix(layer, period=DAY, heat_flow="horizontal"):
    """Transfer matrix of a homogeneous layer (air layers: pure resistance)."""
    m = layer.parts[0][0]
    if layer.is_air or m.rho*m.c == 0:
        return resistance_matrix(layer.resistance(heat_flow))
    k = (1 + 1j)/penetration_depth(m, period)
    kd = k*layer.d
    ch, sh = np.cosh(kd), np.sinh(kd)
    return np.array([[ch, -sh/(m.lambda_*k)], [-m.lambda_*k*sh, ch]])


def resistance_matrix(R):
    """Transfer matrix of a resistance R (m^2 K/W)."""
    return np.array([[1.0, -R], [0.0, 1.0]], dtype=complex)


def capacity_matrix(C, period=DAY):
    """Transfer matrix of a lumped capacity C (J/(m^2 K))."""
    return np.array([[1.0, 0.0], [-2j*np.pi/period*C, 1.0]], dtype=complex)


def assembly_matrix(assembly, period=DAY, rsi=None, rse=None, surfaces=True):
    """Transfer matrix of a homogeneous assembly, inside air to outside air.

    With ``surfaces=False`` the surface resistances are left out (surface to
    surface).
    """
    if not assembly.homogeneous:
        raise ValueError("inhomogeneous assembly: use a section")
    rsi = assembly.R_si if rsi is None else rsi
    rse = assembly.R_se if rse is None else rse
    M = resistance_matrix(rsi) if surfaces else np.eye(2, dtype=complex)
    for layer in assembly.layers:
        M = layer_matrix(layer, period, assembly.heat_flow) @ M
    if surfaces:
        M = resistance_matrix(rse) @ M
    return M


def mean_matrix(assembly, period=DAY, rsi=None, rse=None):
    """Transfer matrix of any assembly, inside air to outside air.

    For a homogeneous assembly this is `assembly_matrix`. The sections of an
    inhomogeneous one (rafters and the bays between them) lie side by side between the
    same two air temperatures, so their admittances add up by area. That neglects the
    heat flow between wood and insulation, like the upper limit R'_T of DIN EN ISO
    6946, whose U-value the matrix has for long periods.
    """
    if assembly.homogeneous:
        return assembly_matrix(assembly, period, rsi, rse)
    Y_ii = Y_ie = Y_ee = 0.0
    for f, _, s in assembly.sections():
        M = assembly_matrix(s, period, rsi, rse)
        Y_ii = Y_ii - f*M[0, 0]/M[0, 1]
        Y_ie = Y_ie - f/M[0, 1]
        Y_ee = Y_ee - f*M[1, 1]/M[0, 1]
    # back from the admittances to a matrix with determinant one
    return np.array([[Y_ii/Y_ie, -1.0/Y_ie], [Y_ie - Y_ii*Y_ee/Y_ie, Y_ee/Y_ie]])


@dataclass
class DynamicCharacteristics:
    """Dynamic thermal characteristics of a component for one period.

    Attributes
    ----------
    period : float
        Period in s.
    M : ndarray
        Transfer matrix, inside air to outside air.
    Y_ii, Y_ee : complex
        Thermal admittances in W/(m^2 K): heat flux into the component per
        temperature amplitude on the same side, the other side held constant.
    Y_ie : complex
        Periodic thermal transmittance in W/(m^2 K): heat flux into the room
        per outside temperature amplitude, the inside held constant.
    U : float
        Steady thermal transmittance.
    """

    period: float
    M: np.ndarray
    U: float
    phase_ie: float = None

    @property
    def Y_ii(self):
        return -self.M[0, 0]/self.M[0, 1]

    @property
    def Y_ee(self):
        return -self.M[1, 1]/self.M[0, 1]

    @property
    def Y_ie(self):
        return -1.0/self.M[0, 1]

    @property
    def decrement(self):
        """Decrement factor f = abs(Y_ie)/U (Amplitudendämpfung des Wärmestroms)."""
        return abs(self.Y_ie)/self.U

    def _lag(self, z):
        return (-np.angle(z) % (2*np.pi))*self.period/(2*np.pi)

    @property
    def time_shift(self):
        """Time shift in s of the heat flux into the room behind the outside temperature.

        Followed continuously from long periods, so it may exceed one period
        for very heavy components.
        """
        if self.phase_ie is not None:
            return -self.phase_ie*self.period/(2*np.pi)
        return self._lag(self.Y_ie)

    @property
    def kappa_i(self):
        """Effective areal heat capacity on the inside, J/(m^2 K) (DIN EN ISO 13786)."""
        return self.period/(2*np.pi)*abs((self.M[0, 0] - 1)/self.M[0, 1])

    @property
    def kappa_e(self):
        """Effective areal heat capacity on the outside, J/(m^2 K)."""
        return self.period/(2*np.pi)*abs((self.M[1, 1] - 1)/self.M[0, 1])


def dynamic_characteristics(assembly, period=DAY, rsi=None, rse=None):
    """Dynamic characteristics of an assembly (DIN EN ISO 13786).

    For ISO 13786 values use the surface resistances of ISO 6946 (the
    default). The sections of an inhomogeneous assembly count by area
    (`mean_matrix`). Returns a `DynamicCharacteristics`.
    """
    M = mean_matrix(assembly, period, rsi, rse)
    rsi_ = assembly.R_si if rsi is None else rsi
    rse_ = assembly.R_se if rse is None else rse
    U = sum(f/(rsi_ + s.layer_resistances().sum() + rse_) for f, _, s in assembly.sections())
    phase = _unwrapped_phase(lambda P: -1.0/mean_matrix(assembly, P, rsi, rse)[0, 1], period)
    return DynamicCharacteristics(period=period, M=M, U=float(U), phase_ie=phase)


def _unwrapped_phase(fun, period, n=400):
    """Phase of fun(period), followed continuously from very long periods."""
    periods = np.logspace(np.log10(period) + 6, np.log10(period), n)
    return float(np.unwrap(np.angle([fun(P) for P in periods]))[-1])


def temperature_amplitude_ratio(assembly, period=DAY, rsi=None):
    """TAV and phase shift of the inner surface behind the outer surface temperature.

    The outer surface temperature oscillates (sun on a roof); the room air is
    held constant. Returns (TAV, phase shift in s): TAV is the ratio of the
    amplitude of the inner surface temperature to that of the outer surface
    temperature, the phase shift the delay of its maximum. These are the
    quantities that online calculators report for summer heat protection.
    The phase is followed continuously from long periods, so it may exceed a
    day for very heavy components. Inhomogeneous assemblies: see `mean_matrix`.
    """
    rsi = assembly.R_si if rsi is None else rsi
    ratio = lambda P: -rsi/mean_matrix(assembly, P, rsi=rsi, rse=0.0)[0, 1]      # theta_si / theta_se
    return float(abs(ratio(period))), -_unwrapped_phase(ratio, period)*period/(2*np.pi)


# --- finite volumes ----------------------------------------------------------------
def assembly_network(assembly, dx=0.01, rsi=None, rse=None, network=None, prefix=""):
    """RC network of a homogeneous assembly, per m^2, by finite volumes.

    Every layer is cut into slices no thicker than dx (at least one); each
    slice is a node with capacity rho c d_slice, connected to its neighbours
    through half-slice resistances. Air layers and membranes are pure
    resistances. The boundaries are named "i" and "e" (prefixed by prefix),
    the inner and outer surface nodes "<prefix>si" and "<prefix>se", and the
    inputs "<prefix>q_si" and "<prefix>q_se" are heat fluxes (W/m^2) absorbed
    at the surfaces (solar radiation, for example).

    Returns the network and the positions (m from the inner surface) of its
    nodes, in network order.
    """
    if not assembly.homogeneous:
        raise ValueError("inhomogeneous assembly: use a section")
    rsi = assembly.R_si if rsi is None else rsi
    rse = assembly.R_se if rse is None else rse
    net = network if network is not None else ThermalNetwork()
    p = prefix
    net.add_node(p + "si", 0.0)
    # a surface resistance of zero (prescribed surface temperature) becomes a
    # very small one, which the implicit integrators handle without trouble
    net.add_resistance(p + "i", p + "si", max(rsi, 1e-6))
    net.add_input(p + "q_si", p + "si")
    positions = {p + "si": 0.0}
    last, pending_R, x = p + "si", 0.0, 0.0
    count = 0
    for layer in assembly.layers:
        m = layer.parts[0][0]
        R_layer = layer.resistance(assembly.heat_flow)
        if layer.is_air or m.rho*m.c == 0 or layer.d < 1e-3:
            pending_R += R_layer
            x += layer.d
            continue
        n = max(1, int(np.ceil(layer.d/dx - 1e-9)))
        h = layer.d/n
        for _ in range(n):
            name = f"{p}n{count}"
            count += 1
            net.add_node(name, m.rho*m.c*h)
            net.add_resistance(last, name, pending_R + 0.5*h/m.lambda_)
            positions[name] = x + 0.5*h
            last, pending_R, x = name, 0.5*h/m.lambda_, x + h
    net.add_node(p + "se", 0.0)
    net.add_resistance(last, p + "se", pending_R)
    positions[p + "se"] = x
    net.add_resistance(p + "se", p + "e", max(rse, 1e-6))
    net.add_input(p + "q_se", p + "se")
    return net, np.array([positions[name] for name in net.nodes if name in positions])


# --- reduced models -------------------------------------------------------------------
@dataclass
class ReducedElement:
    """A small RC element for a component, per m^2.

    R holds the resistances from the inside air to the outside air
    (m^2 K/W), C the capacities between them (J/(m^2 K)), so a 3R2C element
    is inside - R[0] - C[0] - R[1] - C[1] - R[2] - outside.
    """

    R: np.ndarray
    C: np.ndarray
    residual: float = 0.0

    @property
    def order(self):
        """Number of capacities."""
        return len(self.C)

    def matrix(self, period=DAY):
        """Transfer matrix of the element."""
        M = resistance_matrix(self.R[0])
        for C, R in zip(self.C, self.R[1:], strict=True):
            M = resistance_matrix(R) @ capacity_matrix(C, period) @ M
        return M

    def characteristics(self, period=DAY, unwrap=True):
        """`DynamicCharacteristics` of the element."""
        phase = (_unwrapped_phase(lambda P: -1.0/self.matrix(P)[0, 1], period, n=100)
                 if unwrap else None)
        return DynamicCharacteristics(period=period, M=self.matrix(period), U=1.0/self.R.sum(),
                                      phase_ie=phase)

    def add_to(self, network, inside, outside, prefix, area=1.0):
        """Insert the element between two nodes or boundaries of a network, scaled by area."""
        names = [f"{prefix}c{k}" for k in range(self.order)]
        for name, C in zip(names, self.C, strict=True):
            network.add_node(name, C*area)
        chain = [inside] + names + [outside]
        for a, b, R in zip(chain[:-1], chain[1:], self.R, strict=True):
            network.add_resistance(a, b, R/area)
        return names


def reduce(assembly, order=3, periods=(DAY, 3*DAY), rsi=None, rse=None):
    """Reduce an assembly to an RC element with `order` capacities.

    The resistances add up to R_T exactly (the steady heat loss is kept);
    the remaining parameters are fitted so that the admittances Y_ii and
    Y_ee and the periodic transmittance Y_ie of the element match those of
    the matrix method at the given periods (relative error, least squares).
    An inhomogeneous assembly gets the admittances of its sections by area
    (`mean_matrix`), scaled to its U-value of DIN EN ISO 6946.

    Parameters
    ----------
    assembly : Assembly
    order : int
        Number of capacities: 1 (2R1C), 2 (3R2C), 3 (4R3C, the default:
        a few per cent error for typical walls) or more.
    periods : sequence of float
        Periods in s at which the dynamic behaviour is matched. The default,
        one and three days, balances the daily cycle against the response to
        slower changes (a cold spell, a step).

    Returns
    -------
    ReducedElement
    """
    # the fit takes longer than the rest of a building model, and the same assemblies come again and
    # again; the text of an assembly names every material value and thickness
    key = (repr(assembly), order, tuple(periods), rsi, rse)
    if key not in _REDUCED:
        if len(_REDUCED) >= 256:
            _REDUCED.clear()
        _REDUCED[key] = _reduce(assembly, order, periods, rsi, rse)
    return _REDUCED[key]


#: Elements that `reduce` has fitted.
_REDUCED = {}


def _reduce(assembly, order, periods, rsi, rse):
    given = rsi is not None or rse is not None
    rsi = assembly.R_si if rsi is None else rsi
    rse = assembly.R_se if rse is None else rse
    targets = [dynamic_characteristics(assembly, P, rsi, rse) for P in periods]
    # the parallel sections conduct a little more than the mean of the ISO 6946 limits
    R_T = 1.0/targets[0].U if assembly.homogeneous or given else assembly.R_T
    scale = 1.0/(R_T*targets[0].U)
    C_total = max(assembly.heat_capacity, 1.0)

    def unpack(z):
        w = np.exp(np.r_[z[:order], 0.0])
        R = R_T*w/w.sum()
        C = C_total*np.exp(z[order:])
        return R, C

    def residual(z):
        R, C = unpack(z)
        el = ReducedElement(R, C)
        res = []
        for tgt in targets:
            got = el.characteristics(tgt.period, unwrap=False)
            for a, b in ((got.Y_ii, tgt.Y_ii), (got.Y_ee, tgt.Y_ee), (got.Y_ie, scale*tgt.Y_ie)):
                e = np.log(a/b)    # relative error of magnitude and phase
                res += [e.real, e.imag]
        return np.array(res)

    # start: resistances spread evenly, capacity split evenly
    best = None
    for spread in (0.0, -1.0, 1.0):
        z0 = np.r_[np.full(order, spread), np.full(order, np.log(1.0/order))]
        sol = least_squares(residual, z0)
        if best is None or sol.cost < best.cost:
            best = sol
    R, C = unpack(best.x)
    return ReducedElement(R=R, C=C, residual=float(np.sqrt(2*best.cost/len(best.fun))))


# --- simple climate signals ---------------------------------------------------------------
def sinusoid(t, mean, amplitude, period=DAY, t_max=15*3600.0):
    """A temperature oscillating about mean with its maximum at t_max (s after midnight)."""
    return mean + amplitude*np.cos(2*np.pi*(np.asarray(t) - t_max)/period)
