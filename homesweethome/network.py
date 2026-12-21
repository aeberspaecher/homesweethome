"""Linear thermal networks of resistances and capacitances (RC networks).

A thermal network has *nodes* with heat capacities C_k (J/K, or J/(m^2 K)
for networks per unit area), *conductances* G (W/K) between nodes and
between nodes and *boundaries* whose temperatures are prescribed (inside
air, outside air, ground), and heat flux *inputs* into nodes (solar gains,
heating power). Energy balance at every node gives

    C dT/dt = -K T + B_T theta_b(t) + B_Q Phi(t),

with the symmetric conductance matrix K. A node with zero capacity is
algebraic (a surface node, for example); the integrators handle such
differential-algebraic systems because they are implicit.

The same class serves the finite-volume discretization of a wall
(`homesweethome.transient`), the reduced 2R1C or 3R2C models of a component
and, later, the network of a whole building.

Examples
--------
A single capacity C behind a resistance R relaxes with time constant RC:

>>> import numpy as np
>>> from homesweethome.network import ThermalNetwork
>>> net = ThermalNetwork()
>>> _ = net.add_node("m", C=1000.0)
>>> net.add_conductance("m", "out", 1.0)
>>> t = np.linspace(0, 5000, 501)
>>> res = net.simulate(t, {"out": np.zeros_like(t)}, T0={"m": 1.0})
>>> round(float(res["m"][-1]), 4) == round(float(np.exp(-5)), 4)
True
"""

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla


class ThermalNetwork:
    """A linear network of thermal capacities and conductances.

    Nodes are added with `add_node`; any name used in `add_conductance`
    that is not a node is a boundary with a prescribed temperature.
    """

    def __init__(self):
        self.nodes = []
        self._index = {}
        self.capacity = []
        self.edges = []          # (a, b, G)
        self.inputs = {}         # input name -> list of (node, factor)

    # --- building the network ------------------------------------------------
    def add_node(self, name, C=0.0):
        """Add a node with heat capacity C (0 for a massless node)."""
        if name in self._index:
            raise ValueError(f"node {name!r} exists")
        self._index[name] = len(self.nodes)
        self.nodes.append(name)
        self.capacity.append(float(C))
        return name

    def add_conductance(self, a, b, G):
        """Connect a and b (nodes or boundaries) by the conductance G (W/K)."""
        if G <= 0:
            raise ValueError("conductance must be positive")
        if a not in self._index and b not in self._index:
            raise ValueError("at least one end must be a node")
        self.edges.append((a, b, float(G)))

    def add_resistance(self, a, b, R):
        """Connect a and b by the resistance R (K/W)."""
        self.add_conductance(a, b, 1.0/R)

    def add_input(self, name, node, factor=1.0):
        """Feed the heat flux input `name` (W) into node, scaled by factor."""
        self.inputs.setdefault(name, []).append((node, float(factor)))

    @property
    def boundaries(self):
        """Names of the boundaries (prescribed temperatures), sorted."""
        names = set()
        for a, b, _ in self.edges:
            for n in (a, b):
                if n not in self._index:
                    names.add(n)
        return sorted(names)

    def index(self, name):
        """Index of a node."""
        return self._index[name]

    # --- matrices ----------------------------------------------------------------
    def matrices(self):
        """Capacity vector C, conductance matrix K, boundary matrix B_T, input matrix B_Q.

        Columns of B_T follow `boundaries`, columns of B_Q follow
        ``sorted(inputs)``.
        """
        n = len(self.nodes)
        bnames = self.boundaries
        bidx = {b: j for j, b in enumerate(bnames)}
        rows, cols, vals = [], [], []
        brows, bcols, bvals = [], [], []
        for a, b, G in self.edges:
            ia, ib = self._index.get(a), self._index.get(b)
            if ia is not None and ib is not None:
                rows += [ia, ib, ia, ib]
                cols += [ia, ib, ib, ia]
                vals += [G, G, -G, -G]
            else:
                i, bnd = (ia, b) if ia is not None else (ib, a)
                rows.append(i), cols.append(i), vals.append(G)
                brows.append(i), bcols.append(bidx[bnd]), bvals.append(G)
        K = sp.csr_matrix((vals, (rows, cols)), shape=(n, n))
        BT = sp.csr_matrix((bvals, (brows, bcols)), shape=(n, len(bnames)))
        qnames = sorted(self.inputs)
        qrows, qcols, qvals = [], [], []
        for j, name in enumerate(qnames):
            for node, factor in self.inputs[name]:
                qrows.append(self._index[node]), qcols.append(j), qvals.append(factor)
        BQ = sp.csr_matrix((qvals, (qrows, qcols)), shape=(n, len(qnames)))
        return np.array(self.capacity), K, BT, BQ

    # --- solutions -----------------------------------------------------------------
    def _inputs(self, boundary, fluxes, nt=None):
        bnames, qnames = self.boundaries, sorted(self.inputs)
        fluxes = fluxes or {}
        missing = [b for b in bnames if b not in boundary]
        if missing:
            raise ValueError(f"missing boundary temperatures for {missing}")
        def col(value):
            v = np.asarray(value, dtype=float)
            return v if nt is None or v.ndim else np.full(nt, float(v))
        u = [col(boundary[b]) for b in bnames]
        q = [col(fluxes.get(name, 0.0)) for name in qnames]
        return u, q

    def steady_state(self, boundary, fluxes=None):
        """Steady temperatures for constant boundary temperatures and inputs.

        Returns a dict node -> temperature.
        """
        C, K, BT, BQ = self.matrices()
        u, q = self._inputs(boundary, fluxes)
        rhs = BT @ np.array(u, dtype=float).reshape(-1) if u else np.zeros(len(C))
        if q:
            rhs = rhs + BQ @ np.array(q, dtype=float).reshape(-1)
        T = spla.spsolve(K.tocsc(), rhs)
        return dict(zip(self.nodes, np.atleast_1d(T), strict=True))

    def frequency_response(self, omega, boundary, fluxes=None):
        """Complex amplitudes of the node temperatures for harmonic inputs exp(i omega t).

        `boundary` and `fluxes` map names to complex amplitudes.
        """
        C, K, BT, BQ = self.matrices()
        u, q = self._inputs(boundary, fluxes)
        rhs = BT @ np.array(u, dtype=complex).reshape(-1) if u else np.zeros(len(C), complex)
        if q:
            rhs = rhs + BQ @ np.array(q, dtype=complex).reshape(-1)
        A = (sp.diags(1j*omega*C) + K).tocsc()
        T = spla.spsolve(A, rhs)
        return dict(zip(self.nodes, np.atleast_1d(T), strict=True))

    def simulate(self, t, boundary, fluxes=None, T0=None, theta=0.5):
        """Integrate the network over the time points t.

        Parameters
        ----------
        t : array_like
            Time points in s (need not be equidistant).
        boundary : dict
            Boundary name -> temperatures at the time points (array or constant).
        fluxes : dict, optional
            Input name -> heat flux in W at the time points.
        T0 : dict or float, optional
            Initial temperatures (node -> value, or one value for all nodes).
            By default the steady state of the first time point.
        theta : float
            0.5 for Crank-Nicolson (second order), 1.0 for implicit Euler
            (first order, no oscillations after jumps of the inputs).

        Returns
        -------
        dict
            Node name -> temperature history, plus "t".
        """
        t = np.asarray(t, dtype=float)
        nt = len(t)
        C, K, BT, BQ = self.matrices()
        u, q = self._inputs(boundary, fluxes, nt)
        U = np.array(u).reshape(len(u), nt) if u else np.zeros((0, nt))
        Q = np.array(q).reshape(len(q), nt) if q else np.zeros((0, nt))
        F = BT @ U + (BQ @ Q if Q.shape[0] else 0.0)   # forcing, n x nt
        F = np.asarray(F)
        if T0 is None:
            T = spla.spsolve(K.tocsc(), F[:, 0])
        elif isinstance(T0, dict):
            T = np.array([T0.get(name, 0.0) for name in self.nodes], dtype=float)
        else:
            T = np.full(len(C), float(T0))
        out = np.empty((len(C), nt))
        out[:, 0] = T
        Cd = sp.diags(C)
        cache = {}
        for k in range(1, nt):
            dt = t[k] - t[k - 1]
            key = round(dt, 9)
            if key not in cache:
                A = (Cd/dt + theta*K).tocsc()
                cache[key] = (spla.factorized(A), (Cd/dt - (1 - theta)*K).tocsr())
            solve, Bm = cache[key]
            rhs = Bm @ T + theta*F[:, k] + (1 - theta)*F[:, k - 1]
            T = solve(rhs)
            out[:, k] = T
        result = {name: out[i] for i, name in enumerate(self.nodes)}
        result["t"] = t
        return result

    def heat_flow(self, temperatures, a, b):
        """Heat flow in W from a to b through their direct conductances.

        `temperatures` maps node and boundary names to values or arrays.
        """
        total = 0.0
        for x, y, G in self.edges:
            if (x, y) == (a, b):
                total = total + G*(np.asarray(temperatures[a]) - np.asarray(temperatures[b]))
            elif (x, y) == (b, a):
                total = total + G*(np.asarray(temperatures[a]) - np.asarray(temperatures[b]))
        return total
