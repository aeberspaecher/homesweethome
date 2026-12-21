"""Hydronic networks: pipes, valves, pumps, emitters, mixers and a hydraulic separator.

A heating system is a graph of *nodes* (junctions) and *branches*. A branch
is a series of hydraulic elements (pipe, valve, emitter resistance, pump)
and may carry a thermal element: an emitter that gives heat to a room, or a
heat source (boiler, heat pump) that heats the water to a set temperature.

**Hydraulics.** For every branch j from node a to node b with volume flow
Q_j (m^3/s, positive from a to b)

    p_a - p_b + Delta p_pump,j(Q_j) - sum_k Delta p_k(Q_j) = 0,

and at every node the flows balance (Kirchhoff's laws). Pressure losses are

* pipes: Darcy-Weisbach, Delta p = (lambda L/d + sum zeta) rho v^2/2, with
  lambda = 64/Re (laminar) and Swamee-Jain (turbulent), blended in between;
* valves and emitters: the k_v value, Delta p = 1 bar (Q/k_v)^2 with Q in
  m^3/h, as in valve catalogues and VDI 2073;
* pumps: a maximum curve H = H_0 (1 - (Q/Q_0)^2) and the control modes of
  wet-rotor circulators: constant speed (affinity laws), constant
  differential pressure (Delta p-c), proportional pressure (Delta p-v) and,
  for the internal pump of a boiler, a fixed flow.

The equations are solved with Newton's method for flows and pressures.

**Temperatures.** With the flows known, every node mixes the water that
flows into it, every emitter cools it (`Emitter.outlet`), every source heats
it to its set temperature (up to its maximum power). A **hydraulic
separator** (hydraulische Weiche) is a short, wide branch between the supply
and the return header: when the secondary circuits draw more water than
the primary pump delivers, return water flows up through it and mixes with
the boiler water, so the circuits get a lower supply temperature than the
boiler makes. Notebook 401 (Hydraulik und Pumpen) explains the effect.

**Mixing valve.** `HydraulicNetwork.add_mixer` adds a three-way valve as
two complementary ports; `solve` sets its position so that the mixed water
reaches the set temperature (an ideal controller).

References
----------
VDI 2073-1:2014, Hydraulik in Anlagen der Technischen Gebäudeausrüstung.
DIN EN 16297-1, circulators: method of calculating the energy efficiency index.
Recknagel, Taschenbuch für Heizung und Klimatechnik, Rohrnetzberechnung.
"""

import warnings
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import brentq

from ..constants import CP_WATER, NU_WATER, PIPE_ROUGHNESS, RHO_WATER

G = 9.81
M3H = 1/3600.0      # m^3/h in m^3/s
_REG = 1e4          # small linear term (Pa per m^3/s) that keeps the Jacobian regular


# --- elements -------------------------------------------------------------------------
@dataclass
class Pipe:
    """A straight pipe with fittings.

    Attributes
    ----------
    length : float
        m (supply and return together if the branch stands for both).
    diameter : float
        Inner diameter in m.
    zeta : float
        Sum of the loss coefficients of fittings, bends, valves.
    roughness : float or str
        Absolute roughness in m, or a key of PIPE_ROUGHNESS.
    """

    length: float
    diameter: float
    zeta: float = 0.0
    roughness: object = "kupfer"

    def friction_factor(self, Q):
        eps = PIPE_ROUGHNESS.get(self.roughness, 0.0) if isinstance(self.roughness, str) \
            else self.roughness
        v = abs(Q)/(np.pi*self.diameter**2/4)
        Re = max(v*self.diameter/NU_WATER, 1e-9)
        lam = 64.0/Re
        if Re < 2000:
            return lam
        turb = 0.25/np.log10(eps/(3.7*self.diameter) + 5.74/Re**0.9)**2
        if Re > 4000:
            return turb
        w = (Re - 2000)/2000
        return (1 - w)*64/2000 + w*turb

    def dp(self, Q):
        """Pressure loss in Pa for the volume flow Q (m^3/s), with the sign of Q."""
        A = np.pi*self.diameter**2/4
        v = Q/A
        return (self.friction_factor(Q)*self.length/self.diameter + self.zeta)*RHO_WATER*v*abs(v)/2


@dataclass
class Valve:
    """A valve (or any fixed resistance) given by its k_v value in m^3/h at 1 bar."""

    kv: float

    def dp(self, Q):
        q = Q/M3H
        return 1e5*q*abs(q)/self.kv**2


@dataclass
class Pump:
    """A circulator with a parabolic maximum curve and a control mode.

    Attributes
    ----------
    H0 : float
        Head at zero flow on the maximum curve, m.
    Q0 : float
        Flow at zero head on the maximum curve, m^3/h.
    mode : str
        "max" (maximum curve), "speed" (fixed relative speed `setting`, affinity
        laws), "constant" (Delta p-c with head `setting` in m), "proportional"
        (Delta p-v: `setting` m at the flow where it meets the maximum curve,
        half of it at zero flow) or "flow" (fixed flow `setting` in m^3/h).
    setting : float
    eta_max : float
        Best overall efficiency (wet-rotor circulators about 0.2 to 0.3).
    P_min : float
        Electrical standby/minimum power in W.
    name : str
    """

    H0: float = 4.0
    Q0: float = 3.0
    mode: str = "max"
    setting: float = None
    eta_max: float = 0.25
    P_min: float = 3.0
    name: str = ""

    def head_max(self, Q):
        q = Q/M3H/self.Q0
        return self.H0*(1 - q*abs(q))

    def head(self, Q):
        """Pump head in m at the flow Q (m^3/s)."""
        Hmax = self.head_max(Q)
        if self.mode == "max":
            return Hmax
        if self.mode == "speed":
            s = self.setting
            q = Q/M3H/self.Q0
            return self.H0*(s*s - q*abs(q))
        if self.mode == "constant":
            return min(self.setting, Hmax)
        if self.mode == "proportional":
            Qn = self.Q0*np.sqrt(max(1 - self.setting/self.H0, 0.0))*M3H
            H = self.setting*(0.5 + 0.5*Q/Qn) if Qn > 0 else self.setting
            return min(H, Hmax)
        raise ValueError(f"head undefined for mode {self.mode!r}")

    def power(self, Q, H):
        """Electrical power in W (approximate efficiency curve)."""
        if Q <= 0:
            return self.P_min
        x = min(Q/M3H/self.Q0, 1.0)
        rel = max(H/self.H0, 0.05)
        eta = self.eta_max*max(4*x*(1 - x), 0.15)*min(1.0, rel**0.3)
        return max(RHO_WATER*G*H*Q/eta, self.P_min)


@dataclass
class Source:
    """A heat source that heats the water to theta_set, up to phi_max (W)."""

    theta_set: float
    phi_max: float = np.inf
    name: str = ""


@dataclass
class Branch:
    """A branch of the network from node a to node b: elements in series (pipes,
    valves, pumps), optionally an emitter in a room at theta_room or a heat
    source that sets the outlet temperature."""

    name: str
    a: str
    b: str
    elements: list = field(default_factory=list)
    emitter: object = None
    theta_room: float = 20.0
    source: Source = None

    @property
    def pump(self):
        for e in self.elements:
            if isinstance(e, Pump):
                return e
        return None

    def dp(self, Q):
        return sum(e.dp(Q) for e in self.elements if not isinstance(e, Pump)) + _REG*Q

    def dp_pump(self, Q):
        p = self.pump
        return 0.0 if p is None or p.mode == "flow" else RHO_WATER*G*p.head(Q)


@dataclass
class Mixer:
    """Three-way mixing valve: mixes supply and bypass (return) water at node
    out to theta_set; kvs is the flow coefficient of the valve."""

    name: str
    supply: str
    bypass: str
    out: str
    kvs: float
    theta_set: float
    position: float = 0.5


# --- network ----------------------------------------------------------------------------
@dataclass
class NetworkResult:
    """Flows, pressures and temperatures of a solved network.

    Flows in m^3/h, pressures in Pa, temperatures in degC, heat in W.
    """

    network: object
    flow: dict
    pressure: dict
    theta: dict
    theta_out: dict
    heat: dict
    head: dict
    pump_power: dict
    mixers: dict

    def table(self):
        """Branch table as text."""
        lines = [f"{'Zweig':22s} {'V [m³/h]':>9s} {'θ_ein':>7s} {'θ_aus':>7s} {'Q [W]':>8s}"]
        for br in self.network.branches:
            q = self.flow[br.name]
            a, b = (br.a, br.b) if q >= 0 else (br.b, br.a)
            lines.append(f"{br.name:22s} {q:9.3f} {self.theta[a]:7.1f} {self.theta_out[br.name]:7.1f} "
                         f"{self.heat[br.name]:8.0f}")
        return "\n".join(lines)


class HydraulicNetwork:
    """A hydronic heating network (see the module docstring).

    Nodes are created by naming them in `add_branch`.
    """

    def __init__(self, name=""):
        self.name = name
        self.branches = []
        self.mixers = []

    @property
    def nodes(self):
        seen = []
        for br in self.branches:
            for n in (br.a, br.b):
                if n not in seen:
                    seen.append(n)
        return seen

    def branch(self, name):
        for br in self.branches:
            if br.name == name:
                return br
        raise KeyError(name)

    def add_branch(self, name, a, b, *elements, emitter=None, theta_room=20.0, source=None):
        """Add a branch from node a to node b (the positive flow direction)."""
        if any(br.name == name for br in self.branches):
            raise ValueError(f"branch {name!r} exists")
        br = Branch(name, a, b, list(elements), emitter, theta_room, source)
        self.branches.append(br)
        return br

    def add_mixer(self, name, supply, bypass, out, kvs, theta_set):
        """Three-way mixing valve: ports from `supply` and from `bypass` (circuit return) to `out`."""
        m = Mixer(name, supply, bypass, out, kvs, theta_set)
        self.add_branch(name + ":vorlauf", supply, out, Valve(kvs))
        self.add_branch(name + ":bypass", bypass, out, Valve(kvs))
        self.mixers.append(m)
        return m

    def _set_mixer(self, m, x):
        m.position = x
        leak = 1e-3
        self.branch(m.name + ":vorlauf").elements[0].kv = m.kvs*max(x, leak)
        self.branch(m.name + ":bypass").elements[0].kv = m.kvs*max(1 - x, leak)

    # --- hydraulics ---------------------------------------------------------------------
    def solve_flows(self, tol=1e-9, max_iter=200):
        """Newton solution of the flows (m^3/s) and pressures (Pa); first node is p = 0."""
        nodes = self.nodes
        idx = {n: i for i, n in enumerate(nodes)}
        nb, nn = len(self.branches), len(nodes)
        x = np.r_[np.full(nb, 1e-5), np.zeros(nn - 1)]

        def residual(x):
            Q, p = x[:nb], np.r_[0.0, x[nb:]]
            r = np.zeros(nb + nn - 1)
            for j, br in enumerate(self.branches):
                pump = br.pump
                if pump is not None and pump.mode == "flow":
                    r[j] = (Q[j] - pump.setting*M3H)*1e6
                else:
                    r[j] = p[idx[br.a]] - p[idx[br.b]] + br.dp_pump(Q[j]) - br.dp(Q[j])
            bal = np.zeros(nn)
            for j, br in enumerate(self.branches):
                bal[idx[br.a]] -= Q[j]
                bal[idx[br.b]] += Q[j]
            r[nb:] = bal[1:]*1e6
            return r

        def jacobian(x):
            Q = x[:nb]
            J = np.zeros((nb + nn - 1, nb + nn - 1))
            for j, br in enumerate(self.branches):
                pump = br.pump
                if pump is not None and pump.mode == "flow":
                    J[j, j] = 1e6
                    continue
                h = max(abs(Q[j])*1e-6, 1e-10)
                f = lambda q: br.dp_pump(q) - br.dp(q)
                J[j, j] = (f(Q[j] + h) - f(Q[j] - h))/(2*h)
                ia, ib = idx[br.a], idx[br.b]
                if ia > 0:
                    J[j, nb + ia - 1] += 1.0
                if ib > 0:
                    J[j, nb + ib - 1] -= 1.0
            for j, br in enumerate(self.branches):
                ia, ib = idx[br.a], idx[br.b]
                if ia > 0:
                    J[nb + ia - 1, j] -= 1e6
                if ib > 0:
                    J[nb + ib - 1, j] += 1e6
            return J

        r = residual(x)
        for _ in range(max_iter):
            J = jacobian(x)
            scale = np.abs(J).max(axis=1)     # nearly closed valves: rows differ by many decades
            scale[scale == 0] = 1.0
            try:
                dx = np.linalg.solve(J/scale[:, None], -r/scale)
            except np.linalg.LinAlgError:
                dx = np.linalg.lstsq(J, -r, rcond=None)[0]
            t, n0 = 1.0, np.linalg.norm(r)
            while t > 1e-4:
                xn = x + t*dx
                rn = residual(xn)
                if np.linalg.norm(rn) < n0*(1 - 1e-4*t) or n0 < 1e-12:
                    break
                t *= 0.5
            x, r = xn, rn
            if np.max(np.abs(t*dx[:nb])) < tol*1e-3 and np.linalg.norm(r) < 1e-3:
                break
        if np.linalg.norm(r[nb:]) > 1.0:          # flows that miss the balance by more than 1e-6 m^3/s
            warnings.warn("hydraulic network not converged: the flows do not balance", RuntimeWarning,
                          stacklevel=2)
        Q = x[:nb]
        p = np.r_[0.0, x[nb:]]
        return dict(zip([b.name for b in self.branches], Q, strict=True)), dict(zip(nodes, p, strict=True))

    # --- temperatures -----------------------------------------------------------------
    def solve_temperatures(self, Q, theta_start=20.0, tol=1e-8, max_sweeps=500):
        """Node temperatures, branch outlet temperatures and heat for given flows (m^3/s)."""
        nodes = self.nodes
        theta = {n: theta_start for n in nodes}
        out = {br.name: theta_start for br in self.branches}
        heat = {br.name: 0.0 for br in self.branches}
        W = RHO_WATER*CP_WATER
        # order: topological on the graph without sources
        oriented = []
        for br in self.branches:
            q = Q[br.name]
            if abs(q) < 1e-12:
                continue
            a, b = (br.a, br.b) if q > 0 else (br.b, br.a)
            oriented.append((br, a, b, abs(q)))
        indeg = {n: 0 for n in nodes}
        for br, _a, b, _q in oriented:
            if br.source is None:
                indeg[b] += 1
        order, ready = [], [n for n in nodes if indeg[n] == 0]
        while ready:
            n = ready.pop()
            order.append(n)
            for br, a, b, _q in oriented:
                if a == n and br.source is None:
                    indeg[b] -= 1
                    if indeg[b] == 0:
                        ready.append(b)
        order += [n for n in nodes if n not in order]
        inflow = {n: [(br, a, q) for br, a, b, q in oriented if b == n] for n in nodes}
        for _ in range(max_sweeps):
            change = 0.0
            for n in order:
                ins = inflow[n]
                if not ins:
                    continue
                # outlet temperatures of the branches flowing into n
                s = qs = 0.0
                for br, a, q in ins:
                    t_in = theta[a]
                    if br.source is not None:
                        t_out = br.source.theta_set
                        phi = W*q*(t_out - t_in)
                        if phi > br.source.phi_max:
                            phi = br.source.phi_max
                            t_out = t_in + phi/(W*q)
                        if phi < 0:        # a boiler does not cool
                            phi, t_out = 0.0, t_in
                    elif br.emitter is not None:
                        t_out, phi = br.emitter.outlet(t_in, q, br.theta_room)
                        phi = -phi
                    else:
                        t_out, phi = t_in, 0.0
                    out[br.name] = t_out
                    heat[br.name] = float(phi)
                    s += q*t_out
                    qs += q
                new = s/qs
                change = max(change, abs(new - theta[n]))
                theta[n] = new
            if change < tol:
                break
        return theta, out, heat

    # --- everything -----------------------------------------------------------------------
    def _solve_once(self):
        Q, p = self.solve_flows()
        theta, out, heat = self.solve_temperatures(Q)
        return Q, p, theta, out, heat

    def solve(self):
        """Solve flows and temperatures, with ideal control of all mixing valves.

        Returns
        -------
        NetworkResult
        """
        for m in self.mixers:
            def err(x):
                self._set_mixer(m, x)
                return self._solve_once()[2][m.out] - m.theta_set
            lo, hi = 0.0, 1.0
            if err(hi) <= 0:
                self._set_mixer(m, hi)
            elif err(lo) >= 0:
                self._set_mixer(m, lo)
            else:
                self._set_mixer(m, brentq(err, lo, hi, xtol=1e-10))
        Q, p, theta, out, heat = self._solve_once()
        head, power = {}, {}
        for br in self.branches:
            pump = br.pump
            if pump is None:
                continue
            q = Q[br.name]
            H = (br.dp(q)/(RHO_WATER*G) - (p[br.a] - p[br.b])/(RHO_WATER*G)) if pump.mode == "flow" \
                else pump.head(q)
            head[br.name] = H
            power[br.name] = pump.power(q, H)
        return NetworkResult(self, {k: v/M3H for k, v in Q.items()}, p, theta, out, heat, head, power,
                             {m.name: m.position for m in self.mixers})


def separator_mixing(theta_primary, theta_return, flow_primary, flow_secondary):
    """Secondary supply temperature behind a hydraulic separator, degC.

    If the secondary flow exceeds the primary flow, return water mixes into the
    supply; otherwise the secondary gets the primary temperature (and the
    excess primary water short-circuits to the boiler return).
    """
    if flow_secondary <= flow_primary:
        return theta_primary
    x = flow_primary/flow_secondary
    return x*theta_primary + (1 - x)*theta_return


def primary_fraction(theta_primary, theta_return, theta_secondary):
    """Share of the secondary flow that comes from the primary side (inverse of `separator_mixing`)."""
    return (theta_secondary - theta_return)/(theta_primary - theta_return)
