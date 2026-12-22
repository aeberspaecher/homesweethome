"""Two-dimensional steady heat conduction by finite elements (thermal bridges).

A thermal bridge is a place where heat flows not straight through the
envelope but sideways as well: a rafter in the insulation, a wall corner, a
slab support, a window reveal. The one-dimensional U-value cannot describe
it; one solves the steady heat equation

    div(lambda grad theta) = 0

in a cross-section, with the surface condition q = (theta_air - theta_s)/R_s
on the inner and outer surfaces (DIN EN ISO 10211). From the field follow

- the thermal coupling coefficient L_2D = Phi/(theta_i - theta_e) per metre
  of the bridge, W/(m K);
- the linear thermal transmittance psi = L_2D - sum(U_j l_j), the extra loss
  of the bridge over the plain components, with the lengths l_j of the
  chosen dimension system (external, internal or overall internal);
- the temperature factor f_Rsi = (theta_si,min - theta_e)/(theta_i - theta_e)
  at the coldest point of the inner surface, checked against 0.70
  (DIN 4108-2); note R_si = 0.25 for this check (DIN EN ISO 13788).

Discretization: linear triangles (P1) on a mesh made from axis-parallel
rectangles, which covers rafter bays, corners, slab edges and most details
in the catalogues. Each rectangle carries a material (its lambda and mu); a
later rectangle overrides an earlier one where they overlap, so one can draw
a wall and then cut an insulation strip into it. The P1 element reproduces
linear fields exactly; the error of temperatures and heat flows falls with
h^2 for smooth fields. Near re-entrant corners the field is singular and the
mesh must be finer.

The same machinery solves steady vapour diffusion (div(delta_0/mu grad p) =
0) for the relative humidity field p/p_sat(theta); like the Glaser method it
does not move water once p would exceed p_sat, so values above 1 mark the
regions where condensation would occur.

References
----------
DIN EN ISO 10211:2018: Wärmebrücken im Hochbau, Wärmeströme und
Oberflächentemperaturen, detaillierte Berechnungen.
DIN 4108 Beiblatt 2:2019: Wärmebrücken, Planungs- und Ausführungsbeispiele.
O. C. Zienkiewicz, R. L. Taylor: The Finite Element Method, vol. 1, 2000.

Examples
--------
A homogeneous wall in 2D gives the U-value of DIN EN ISO 6946 exactly:

>>> from homesweethome.fem2d import Rect, Geometry, Boundary
>>> g = Geometry([Rect(0, 0, 0.3, 0.5, "brick", lambda_=0.5)],
...              [Boundary("inside", (0, 0), (0, 0.5), theta=20, R=0.13),
...               Boundary("outside", (0.3, 0), (0.3, 0.5), theta=0, R=0.04)])
>>> field = g.solve(h=0.05)
>>> round(field.flow("inside")/20/0.5, 4)   # U = 1/(0.13 + 0.6 + 0.04)
1.2987
"""

from dataclasses import dataclass, field

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

from .constants import DELTA_AIR
from .moisture import saturation_pressure


@dataclass
class Rect:
    """An axis-parallel rectangle of one material.

    Parameters
    ----------
    x0, y0, x1, y1 : float
        Corners in m.
    name : str
        Region name, shown in plots.
    lambda_ : float
        Thermal conductivity in W/(m K).
    mu : float
        Vapour diffusion resistance factor (for the moisture field).
    colour : str, optional
        Colour for plots.
    """

    x0: float
    y0: float
    x1: float
    y1: float
    name: str
    lambda_: float
    mu: float = 1.0
    colour: str = None

    @classmethod
    def of(cls, material, x0, y0, x1, y1, name=None, mu="mean"):
        """Rectangle filled with a `homesweethome.materials.Material`."""
        from .plotting import _colour
        m = material.mu_value(mu)
        if material.sd is not None:     # membranes: mu from s_d over the thinner side
            m = material.sd/max(min(abs(y1 - y0), abs(x1 - x0)), 1e-6)
        return cls(x0, y0, x1, y1, name or material.name, material.lambda_,
                   m if m is not None else 1e6, _colour(material))

    def contains(self, x, y):
        return (self.x0 <= x) & (x <= self.x1) & (self.y0 <= y) & (y <= self.y1)


@dataclass
class Boundary:
    """A boundary condition on a straight segment of the outline.

    Mesh edges whose both end points lie on the segment get the condition;
    edges of the outline without a condition are adiabatic (symmetry planes
    and cut-off planes far from the bridge).

    Parameters
    ----------
    name : str
        Name used to ask for the heat flow, e.g. "inside".
    start, end : tuple of float
        End points of the segment, m.
    theta : float
        Air temperature in degC (or the surface temperature if R = 0).
    R : float
        Surface resistance in m^2 K/W; 0 gives a fixed surface temperature.
    p : float, optional
        Vapour pressure in Pa at this boundary, for the moisture field.
    """

    name: str
    start: tuple
    end: tuple
    theta: float
    R: float = 0.13
    p: float = None

    def on(self, x, y, tol=1e-9):
        (ax, ay), (bx, by) = self.start, self.end
        dx, dy = bx - ax, by - ay
        L2 = dx*dx + dy*dy
        t = ((x - ax)*dx + (y - ay)*dy)/L2
        dist = np.abs((x - ax)*dy - (y - ay)*dx)/np.sqrt(L2)
        return (dist < tol) & (t > -tol) & (t < 1 + tol)


@dataclass
class Mesh:
    """Triangle mesh: nodes (N, 2), triangles (M, 3), region index per triangle."""

    nodes: np.ndarray
    triangles: np.ndarray
    region: np.ndarray
    regions: list
    boundary_edges: np.ndarray      # (K, 2) node indices on the outline

    @property
    def n_nodes(self):
        return len(self.nodes)

    def areas(self):
        p = self.nodes[self.triangles]
        return 0.5*np.abs((p[:, 1, 0] - p[:, 0, 0])*(p[:, 2, 1] - p[:, 0, 1])
                          - (p[:, 2, 0] - p[:, 0, 0])*(p[:, 1, 1] - p[:, 0, 1]))


def _axis(values, h):
    """Sorted grid coordinates through all given values, no step above h."""
    v = np.unique(np.round(np.asarray(values, dtype=float), 12))
    out = [v[0]]
    for a, b in zip(v[:-1], v[1:], strict=True):
        n = max(1, int(np.ceil((b - a)/h - 1e-9)))
        out.extend(a + (b - a)*np.arange(1, n + 1)/n)
    return np.array(out)


def rect_mesh(rects, h, refine=None):
    """Mesh a union of rectangles with right triangles on a tensor grid.

    Parameters
    ----------
    rects : list of Rect
        Later rectangles override earlier ones where they overlap.
    h : float
        Largest element edge along x and y, m.
    refine : list of (x, y, h_local), optional
        Additional grid lines: around each point the grid is refined to
        h_local within 5 h_local (for corners and the coldest spots).

    Returns
    -------
    Mesh
    """
    xs = [r.x0 for r in rects] + [r.x1 for r in rects]
    ys = [r.y0 for r in rects] + [r.y1 for r in rects]
    for (px, py, hl) in (refine or []):
        k = np.arange(-5, 6)*hl
        xs.extend(px + k)
        ys.extend(py + k)
    xmin, xmax = min(r.x0 for r in rects), max(r.x1 for r in rects)
    ymin, ymax = min(r.y0 for r in rects), max(r.y1 for r in rects)
    xs = [x for x in xs if xmin <= x <= xmax]
    ys = [y for y in ys if ymin <= y <= ymax]
    gx, gy = _axis(xs, h), _axis(ys, h)
    nx, ny = len(gx), len(gy)
    cx, cy = 0.5*(gx[:-1] + gx[1:]), 0.5*(gy[:-1] + gy[1:])
    CX, CY = np.meshgrid(cx, cy, indexing="ij")
    cell_region = np.full(CX.shape, -1)
    for k, r in enumerate(rects):
        cell_region[r.contains(CX, CY)] = k
    used = cell_region >= 0
    node_id = lambda i, j: i*ny + j
    I, J = np.nonzero(used)
    a, b = node_id(I, J), node_id(I + 1, J)
    c, d = node_id(I + 1, J + 1), node_id(I, J + 1)
    tris = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    reg = np.concatenate([cell_region[I, J], cell_region[I, J]])
    # drop unused nodes
    keep = np.unique(tris)
    remap = -np.ones(nx*ny, dtype=int)
    remap[keep] = np.arange(len(keep))
    GX, GY = np.meshgrid(gx, gy, indexing="ij")
    nodes = np.stack([GX.ravel(), GY.ravel()], 1)[keep]
    tris = remap[tris]
    # outline: edges of exactly one triangle
    edges = np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), axis=1)
    uniq, counts = np.unique(edges, axis=0, return_counts=True)
    return Mesh(nodes, tris, reg, list(rects), uniq[counts == 1])


def _stiffness(mesh, k_elem):
    """Assemble sum_e k_e int grad Ni . grad Nj over P1 triangles."""
    p = mesh.nodes[mesh.triangles]                         # (M, 3, 2)
    b = np.stack([p[:, 1, 1] - p[:, 2, 1], p[:, 2, 1] - p[:, 0, 1], p[:, 0, 1] - p[:, 1, 1]], 1)
    c = np.stack([p[:, 2, 0] - p[:, 1, 0], p[:, 0, 0] - p[:, 2, 0], p[:, 1, 0] - p[:, 0, 0]], 1)
    area = mesh.areas()
    Ke = (k_elem/(4*area))[:, None, None]*(b[:, :, None]*b[:, None, :] + c[:, :, None]*c[:, None, :])
    rows = np.repeat(mesh.triangles, 3, axis=1).ravel()
    cols = np.tile(mesh.triangles, (1, 3)).ravel()
    n = mesh.n_nodes
    return coo_matrix((Ke.ravel(), (rows, cols)), shape=(n, n)).tocsr()


def _solve_robin(mesh, k_elem, conditions):
    """Solve div(k grad u) = 0 with u_air/R conditions; R = 0 gives Dirichlet.

    conditions: list of (edge array (K, 2), u_air, R).
    """
    n = mesh.n_nodes
    K = _stiffness(mesh, k_elem).tolil()
    f = np.zeros(n)
    fixed = {}
    for edges, u, R in conditions:
        if len(edges) == 0:
            continue
        if R == 0:
            for node in np.unique(edges):
                fixed[int(node)] = u
            continue
        L = np.linalg.norm(mesh.nodes[edges[:, 0]] - mesh.nodes[edges[:, 1]], axis=1)
        h = 1.0/R
        for (i, j), l in zip(edges, L, strict=True):
            K[i, i] += h*l/3
            K[j, j] += h*l/3
            K[i, j] += h*l/6
            K[j, i] += h*l/6
            f[i] += h*u*l/2
            f[j] += h*u*l/2
    K = K.tocsr()
    if fixed:
        idx = np.array(sorted(fixed))
        val = np.array([fixed[i] for i in idx])
        free = np.setdiff1d(np.arange(n), idx)
        u = np.zeros(n)
        u[idx] = val
        rhs = f[free] - K[free][:, idx] @ val
        u[free] = spsolve(K[free][:, free].tocsc(), rhs)
        return u
    return spsolve(K.tocsc(), f)


@dataclass
class Geometry:
    """A 2D detail: rectangles of material and boundary conditions.

    Parameters
    ----------
    rects : list of Rect
    boundaries : list of Boundary
    name : str
    """

    rects: list
    boundaries: list
    name: str = ""

    def mesh(self, h=0.01, refine=None):
        return rect_mesh(self.rects, h, refine)

    def _edges(self, mesh, b):
        e = mesh.boundary_edges
        p, q = mesh.nodes[e[:, 0]], mesh.nodes[e[:, 1]]
        return e[b.on(p[:, 0], p[:, 1]) & b.on(q[:, 0], q[:, 1])]

    def solve(self, h=0.01, refine=None, mesh=None):
        """Temperature field; returns a `Field2D`."""
        mesh = mesh or self.mesh(h, refine)
        lam = np.array([r.lambda_ for r in self.rects])[mesh.region]
        edges = {b.name: self._edges(mesh, b) for b in self.boundaries}
        for b in self.boundaries:
            if len(edges[b.name]) == 0:
                raise ValueError(f"boundary {b.name!r} does not lie on the outline of the mesh")
        theta = _solve_robin(mesh, lam, [(edges[b.name], b.theta, b.R) for b in self.boundaries])
        return Field2D(self, mesh, theta, edges)


@dataclass
class Field2D:
    """Solution of a 2D heat conduction problem."""

    geometry: Geometry
    mesh: Mesh
    theta: np.ndarray
    edges: dict = field(repr=False)
    p: np.ndarray = None

    def _boundary(self, name):
        return next(b for b in self.geometry.boundaries if b.name == name)

    def flow(self, name):
        """Heat flow into the body through a boundary, W per metre of depth.

        With R > 0 it is the exact integral of (theta_air - theta)/R over
        the edges (theta linear on each edge). With R = 0 it is computed
        from the residual of the equations at the boundary nodes.
        """
        b = self._boundary(name)
        e = self.edges[name]
        if b.R > 0:
            L = np.linalg.norm(self.mesh.nodes[e[:, 0]] - self.mesh.nodes[e[:, 1]], axis=1)
            mean = 0.5*(self.theta[e[:, 0]] + self.theta[e[:, 1]])
            return float(np.sum((b.theta - mean)*L)/b.R)
        lam = np.array([r.lambda_ for r in self.geometry.rects])[self.mesh.region]
        K = _stiffness(self.mesh, lam)
        r = K @ self.theta
        return float(np.sum(r[np.unique(e)]))

    def coupling(self, inside="inside", outside="outside"):
        """Thermal coupling coefficient L_2D = Phi/(theta_i - theta_e), W/(m K)."""
        bi, be = self._boundary(inside), self._boundary(outside)
        return self.flow(inside)/(bi.theta - be.theta)

    def surface_temperatures(self, name):
        """Positions along the boundary (m from its start) and surface temperatures."""
        b = self._boundary(name)
        nodes = np.unique(self.edges[name])
        p = self.mesh.nodes[nodes]
        (ax, ay), (bx, by) = b.start, b.end
        L = np.hypot(bx - ax, by - ay)
        s = ((p[:, 0] - ax)*(bx - ax) + (p[:, 1] - ay)*(by - ay))/L
        order = np.argsort(s)
        return s[order], self.theta[nodes][order]

    def theta_si_min(self, inside="inside"):
        """Lowest inner surface temperature, degC (several names allowed as a tuple)."""
        names = (inside,) if isinstance(inside, str) else inside
        return min(self.surface_temperatures(n)[1].min() for n in names)

    def f_rsi(self, inside="inside", outside="outside"):
        """Temperature factor at the coldest point of the inner surface."""
        names = (inside,) if isinstance(inside, str) else inside
        bi, be = self._boundary(names[0]), self._boundary(outside)
        return (self.theta_si_min(names) - be.theta)/(bi.theta - be.theta)

    def at(self, x, y):
        """Temperature at a point by linear interpolation."""
        from matplotlib.tri import LinearTriInterpolator, Triangulation
        tri = Triangulation(self.mesh.nodes[:, 0], self.mesh.nodes[:, 1], self.mesh.triangles)
        return float(LinearTriInterpolator(tri, self.theta)(x, y))

    def vapour(self):
        """Solve steady vapour diffusion with the p of the boundaries.

        Boundaries with p set are held at that vapour pressure (surface
        resistances to diffusion are negligible); the others are tight.
        Sets and returns ``self.p`` in Pa.
        """
        mu = np.array([r.mu for r in self.geometry.rects])[self.mesh.region]
        conds = [(self.edges[b.name], b.p, 0.0) for b in self.geometry.boundaries
                 if b.p is not None]
        if not conds:
            raise ValueError("no boundary has a vapour pressure p")
        self.p = _solve_robin(self.mesh, DELTA_AIR/mu, conds)
        return self.p

    def relative_humidity(self):
        """Relative humidity p/p_sat(theta) at the nodes (values above 1: condensation)."""
        if self.p is None:
            self.vapour()
        return self.p/saturation_pressure(self.theta)


def psi(coupling, plain):
    """Linear thermal transmittance psi = L_2D - sum(U_j l_j), W/(m K).

    Parameters
    ----------
    coupling : float
        L_2D from the 2D calculation, W/(m K).
    plain : iterable of (U, l)
        U-values of the adjoining plain components and their lengths in the
        model, in the chosen dimension system.
    """
    return coupling - sum(U*l for U, l in plain)


def framed_geometry(assembly, theta_i=20.0, theta_e=-5.0, rsi=None, rse=None, periods=1,
                    p_i=None, p_e=None, mu="mean"):
    """Cross-section of an assembly with a framed layer (rafters, studs) as a Geometry.

    The layers are stacked along y from the inside (y = 0) to the outside;
    x runs along the assembly over `periods` frame spacings, with a frame
    member centred in each bay, so the left and right edges are symmetry
    planes (adiabatic). Layers made with `Layer.framed` carry the frame
    width and spacing.

    Returns
    -------
    Geometry
        With boundaries "inside" and "outside". The U-value in 2D is
        ``field.coupling()/(periods*spacing)``.
    """
    from .materials import Material
    framed = [layer for layer in assembly.layers if not layer.homogeneous]
    if not framed:
        raise ValueError("the assembly has no inhomogeneous layer")
    if any(layer.spacing is None for layer in framed):
        raise ValueError("framed layers need frame_width and spacing (use Layer.framed)")
    if len({layer.grid for layer in framed}) > 1:
        raise ValueError("crossing framed layers (different grids) have no 2D section")
    sp = framed[0].spacing
    width = periods*sp
    rects = []
    y = 0.0
    for layer in assembly.layers:
        d = layer.d
        if layer.homogeneous:
            m = layer.parts[0][0]
            if isinstance(m, Material):
                rects.append(Rect.of(m, 0, y, width, y + d, mu=mu))
            else:                                 # air layer
                rects.append(Rect(0, y, width, y + d, layer.name, d/layer.resistance(assembly.heat_flow), 1.0, "#E8F1F8"))
        else:
            (frame, _), (infill, _) = layer.parts[0], layer.parts[1]
            w = layer.frame_width
            rects.append(Rect.of(infill, 0, y, width, y + d, mu=mu))
            for k in range(periods):
                xc = (k + 0.5)*layer.spacing
                rects.append(Rect.of(frame, xc - w/2, y, xc + w/2, y + d, mu=mu))
        y += d
    rsi = assembly.R_si if rsi is None else rsi
    rse = assembly.R_se if rse is None else rse
    bounds = [Boundary("inside", (0, 0), (width, 0), theta_i, rsi, p_i),
              Boundary("outside", (0, y), (width, y), theta_e, rse, p_e)]
    return Geometry(rects, bounds, assembly.name)


def material_edges(mesh, rects):
    """Segments (K, 2, 2) between different materials and along the outline."""
    key = [(r.name, r.lambda_, r.mu) for r in rects]
    ids = {k: n for n, k in enumerate(dict.fromkeys(key))}
    mat = np.array([ids[key[r]] for r in mesh.region])
    t = mesh.triangles
    edges = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    owner = np.tile(np.arange(len(t)), 3)
    edges = np.sort(edges, axis=1)
    order = np.lexsort((edges[:, 1], edges[:, 0]))
    edges, owner = edges[order], owner[order]
    same = np.all(edges[1:] == edges[:-1], axis=1)
    keep = np.ones(len(edges), dtype=bool)
    # interior edges appear twice: keep one copy if the materials differ
    pair = np.nonzero(same)[0]
    keep[pair + 1] = False
    keep[pair] = mat[owner[pair]] != mat[owner[pair + 1]]
    e = edges[keep]
    return mesh.nodes[e]


def plot_field(ax, field, quantity="theta", levels=None, isotherms=True, outlines=True,
               cmap=None, colorbar=True, scale=1000.0):
    """Filled contour plot of a 2D field with the material outlines.

    Parameters
    ----------
    quantity : {"theta", "phi", "p"}
        Temperature (degC), relative humidity (%) or vapour pressure (Pa).
    scale : float
        Coordinates are multiplied by this (1000: mm).
    """
    from matplotlib.tri import Triangulation
    m = field.mesh
    tri = Triangulation(scale*m.nodes[:, 0], scale*m.nodes[:, 1], m.triangles)
    if quantity == "theta":
        v, label, cmap = field.theta, "Temperatur [°C]", cmap or "RdYlBu_r"
    elif quantity == "phi":
        v, label, cmap = 100*field.relative_humidity(), "relative Feuchte [%]", cmap or "YlGnBu"
        levels = levels if levels is not None else np.linspace(0, 100, 21)
    else:
        v, label, cmap = field.p if field.p is not None else field.vapour(), "Dampfdruck [Pa]", cmap or "viridis"
    if levels is None:
        levels = np.linspace(v.min(), v.max(), 21)
    cs = ax.tricontourf(tri, np.clip(v, levels[0], levels[-1]), levels=levels, cmap=cmap)
    if isotherms:
        ax.tricontour(tri, v, levels=levels[::2], colors="k", linewidths=0.3)
    if outlines:
        from matplotlib.collections import LineCollection
        segs = material_edges(m, field.geometry.rects)
        ax.add_collection(LineCollection(scale*segs, colors="0.2", linewidths=0.6))
    if colorbar:
        ax.figure.colorbar(cs, ax=ax, label=label, shrink=0.9)
    ax.set_aspect("equal")
    unit = "mm" if scale == 1000 else "m"
    ax.set_xlabel(f"x [{unit}]")
    ax.set_ylabel(f"y [{unit}]")
    return ax
