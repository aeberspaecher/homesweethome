"""Two-dimensional resistance-capacitance lattice of a framed assembly.

A layer with frame members (rafters, studs) is not a one-dimensional
chain: heat flows through the timber and through the insulation in
parallel, and between them sideways. DIN EN ISO 6946 brackets the truth by
two one-dimensional networks,

- the *upper limit* R'_T: the sections (frame, infill) as separate chains in
  parallel, no heat exchange between them, and
- the *lower limit* R''_T: isothermal planes, every layer with its area
  weighted conductivity, unlimited heat exchange sideways,

and takes the mean. The real assembly lies between: a lattice of nodes,
each the centre of a small cell, joined through the thickness and sideways
by thermal resistances, and each node with the heat capacity of its cell.
This is the same network that a finite-volume or finite-element solution
uses (`homesweethome.fem2d`), only coarse enough to draw. Switching the
sideways resistances off gives the upper limit, making them infinite gives
the lower limit; with them the lattice converges to the two-dimensional
solution as the cells get smaller.

The lattice covers half a bay (from the middle of a frame member to the
middle of the infill), which is a symmetry cell of the periodic assembly,
per metre of length along the members. Conductances are per metre of
length, in W/(m K); heat flows are given per square metre of wall.

References
----------
DIN EN ISO 6946:2018-03, 6.7.2 (upper and lower limit of the total thermal
resistance).
DIN EN ISO 10211:2018-04 (numerical calculation of heat flow in two
dimensions).
"""

from dataclasses import dataclass

import numpy as np
from scipy.sparse import lil_matrix
from scipy.sparse.linalg import spsolve


@dataclass
class Lattice:
    """A rectangular lattice of cells through an assembly (x) and along half a bay (y).

    Attributes
    ----------
    x_edges : ndarray
        Cell edges through the thickness, m, from the inner surface.
    y_edges : ndarray
        Cell edges along the bay, m, from the middle of a frame member.
    lam : ndarray
        Thermal conductivity per cell, shape (ny, nx).
    rc : ndarray
        Volumetric heat capacity rho c per cell, J/(m^3 K).
    material : ndarray
        Material object per cell (for colours).
    layer : ndarray
        Layer index per column of cells.
    rsi, rse : float
        Surface resistances, m^2 K/W.
    """

    x_edges: np.ndarray
    y_edges: np.ndarray
    lam: np.ndarray
    rc: np.ndarray
    material: np.ndarray
    layer: np.ndarray
    rsi: float
    rse: float

    @property
    def dx(self):
        return np.diff(self.x_edges)

    @property
    def dy(self):
        return np.diff(self.y_edges)

    @property
    def xc(self):
        return 0.5*(self.x_edges[1:] + self.x_edges[:-1])

    @property
    def yc(self):
        return 0.5*(self.y_edges[1:] + self.y_edges[:-1])

    @property
    def width(self):
        return self.y_edges[-1] - self.y_edges[0]

    def capacities(self):
        """Heat capacity of each node, J/(m K) (per metre along the members)."""
        return self.rc*np.outer(self.dy, self.dx)

    def conductances(self):
        """Conductances through the thickness and sideways, W/(m K).

        Returns
        -------
        Gx : ndarray, shape (ny, nx + 1)
            Column 0 joins the inside air to the first node, column nx the
            last node to the outside air, the others neighbouring nodes.
        Gy : ndarray, shape (ny - 1, nx)
            Between neighbouring rows.
        """
        dx, dy, lam = self.dx, self.dy, self.lam
        half_x = dx[None, :]/(2*lam)/dy[:, None]          # K m / W per m length
        Gx = np.empty((len(dy), len(dx) + 1))
        Gx[:, 0] = 1.0/(self.rsi/dy + half_x[:, 0])
        Gx[:, -1] = 1.0/(self.rse/dy + half_x[:, -1])
        Gx[:, 1:-1] = 1.0/(half_x[:, :-1] + half_x[:, 1:])
        half_y = dy[:, None]/(2*lam)/dx[None, :]
        Gy = 1.0/(half_y[:-1, :] + half_y[1:, :])
        return Gx, Gy

    def solve(self, theta_i=20.0, theta_e=-5.0, lateral="full"):
        """Steady temperatures and heat flows.

        Parameters
        ----------
        theta_i, theta_e : float
            Inside and outside air temperature, degC.
        lateral : str
            "full" (the two-dimensional lattice), "none" (no sideways flow:
            ISO 6946 upper limit of R) or "isothermal" (unlimited sideways
            flow, every column of cells one temperature: lower limit).

        Returns
        -------
        dict
            theta (ny, nx) in degC, qx (ny, nx + 1) and qy (ny - 1, nx) heat
            flows through each conductance in W per m of length, q the heat
            flow density through the assembly in W/m^2 and U = q/(theta_i -
            theta_e).
        """
        Gx, Gy = self.conductances()
        ny, nx = self.lam.shape
        if lateral == "isothermal":
            # each column of cells one node: area weighted conductivity per column
            lam_m = (self.lam*self.dy[:, None]).sum(axis=0)/self.width
            R = self.rsi + (self.dx/lam_m).sum() + self.rse
            q = (theta_i - theta_e)/R
            r = self.rsi + np.cumsum(self.dx/lam_m) - self.dx/(2*lam_m)
            theta = np.tile(theta_i - q*r, (ny, 1))
            qx = np.outer(self.dy, np.full(nx + 1, q))
            return dict(theta=theta, qx=qx, qy=np.zeros((ny - 1, nx)), q=q,
                        U=q/(theta_i - theta_e))
        if lateral == "none":
            Gy = np.zeros_like(Gy)
        elif lateral != "full":
            raise ValueError("lateral must be 'full', 'none' or 'isothermal'")
        idx = np.arange(ny*nx).reshape(ny, nx)
        K = lil_matrix((ny*nx, ny*nx))
        b = np.zeros(ny*nx)
        for j in range(ny):
            for i in range(nx):
                k = idx[j, i]
                for g, other in ((Gx[j, i], idx[j, i - 1] if i > 0 else None),
                                 (Gx[j, i + 1], idx[j, i + 1] if i < nx - 1 else None)):
                    K[k, k] += g
                    if other is not None:
                        K[k, other] -= g
                if i == 0:
                    b[k] += Gx[j, 0]*theta_i
                if i == nx - 1:
                    b[k] += Gx[j, -1]*theta_e
                for jj, g in ((j - 1, Gy[j - 1, i] if j > 0 else 0.0),
                              (j + 1, Gy[j, i] if j < ny - 1 else 0.0)):
                    if g:
                        K[k, k] += g
                        K[k, idx[jj, i]] -= g
        theta = spsolve(K.tocsr(), b).reshape(ny, nx)
        ext = np.hstack([np.full((ny, 1), theta_i), theta, np.full((ny, 1), theta_e)])
        qx = Gx*(ext[:, :-1] - ext[:, 1:])
        qy = Gy*(theta[:-1, :] - theta[1:, :])
        q = qx[:, 0].sum()/self.width
        return dict(theta=theta, qx=qx, qy=qy, q=q, U=q/(theta_i - theta_e))


def lattice(assembly, cells_per_layer=2, frame_cells=2, infill_cells=4):
    """Build the lattice of an assembly with at most one kind of framed layer.

    Parameters
    ----------
    assembly : homesweethome.assembly.Assembly
        Layers from inside to outside. Framed layers (`Layer.framed`) must
        share frame width and spacing; homogeneous layers fill the whole bay.
    cells_per_layer : int
        Cells through the thickness of each layer of 3 cm or more (thinner
        layers and membranes get one).
    frame_cells, infill_cells : int
        Cells along the half bay in the frame member and in the infill.

    Returns
    -------
    Lattice
    """
    framed = [l for l in assembly.layers if not l.homogeneous]
    if framed:
        fw, sp = framed[0].frame_width, framed[0].spacing
        if fw is None or sp is None:
            fw, sp = framed[0].parts[0][1]*0.625, 0.625
        if len({l.grid for l in framed}) > 1:
            raise ValueError("crossing framed layers (different grids) have no plane lattice")
        if any((l.frame_width, l.spacing) != (framed[0].frame_width, framed[0].spacing)
               for l in framed):
            raise ValueError("all framed layers need the same frame width and spacing")
        y_edges = np.r_[np.linspace(0, fw/2, frame_cells + 1),
                        np.linspace(fw/2, sp/2, infill_cells + 1)[1:]]
    else:
        y_edges = np.linspace(0, 0.3125, frame_cells + infill_cells + 1)
        fw = 0.0
    yc = 0.5*(y_edges[1:] + y_edges[:-1])
    x_edges, lam_cols, rc_cols, mat_cols, layer_idx = [0.0], [], [], [], []
    for k, layer in enumerate(assembly.layers):
        mat0 = layer.parts[0][0]
        n = 1 if (mat0.sd is not None or layer.d < 0.03) else cells_per_layer
        for _ in range(n):
            x_edges.append(x_edges[-1] + layer.d/n)
            col_lam, col_rc, col_mat = [], [], []
            for y in yc:
                part = 0 if (not layer.homogeneous and y < fw/2) else (1 if not layer.homogeneous else 0)
                m = layer.parts[part][0]
                col_lam.append(layer.part_lambda(part, assembly.heat_flow))
                col_rc.append(m.rho*m.c)
                col_mat.append(m)
            lam_cols.append(col_lam); rc_cols.append(col_rc); mat_cols.append(col_mat)
            layer_idx.append(k)
    mat = np.empty((len(yc), len(mat_cols)), dtype=object)
    for i, col in enumerate(mat_cols):
        for j, m in enumerate(col):
            mat[j, i] = m
    return Lattice(x_edges=np.array(x_edges), y_edges=y_edges, lam=np.array(lam_cols).T,
                   rc=np.array(rc_cols).T, material=mat, layer=np.array(layer_idx),
                   rsi=assembly.R_si, rse=assembly.R_se)
