"""FEM mesh of the outside corner of chapter 4, with the refinement at the inner corner."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.fem2d import Boundary, Geometry, Rect
from homesweethome.materials import default_db
from homesweethome import plotting

db = default_db()
layers = [(db["kalkputz"], 0.015), (db["vollziegel"], 0.365), (db["kalkzementputz"], 0.02)]
L = 1.5
D = sum(d for _, d in layers)
rects, t0 = [], 0.0
for m, d in reversed(layers):
    rects += [Rect.of(m, t0, t0, L, t0 + d), Rect.of(m, t0, t0, t0 + d, L)]
    t0 += d
b = [Boundary("ia", (D, D), (L, D), 20, 0.25), Boundary("ib", (D, D), (D, L), 20, 0.25),
     Boundary("ea", (0, 0), (L, 0), -5, 0.04), Boundary("eb", (0, 0), (0, L), -5, 0.04)]
mesh = Geometry(rects, b).mesh(h=0.1, refine=[(D, D, 0.01)])

fig, axes = plt.subplots(1, 2, figsize=(bs.FULL, 2.75))
for ax in axes:
    plotting.plot_mesh(ax, mesh, scale=100.0, lw=0.2)
    ax.set_xlabel("$x$ [cm]")
    ax.set_ylabel("$y$ [cm]")
mitte = mesh.nodes[mesh.triangles].mean(axis=1)
k = int(np.argmin(np.hypot(mitte[:, 0] - 0.9, mitte[:, 1] - 0.2)))
plotting.plot_mesh(axes[0], mesh, scale=100.0, lw=0.2, highlight=k)
axes[0].set_xlabel("$x$ [cm]")
axes[0].set_ylabel("$y$ [cm]")
axes[1].set_xlim(25, 55)
axes[1].set_ylim(25, 55)
axes[1].plot([100*D], [100*D], "o", ms=3, color=bs.BRICK)
axes[1].annotate("Innenecke", (100*D, 100*D), (44, 47), fontsize=8,
                 arrowprops=dict(arrowstyle="-", lw=0.6))
axes[0].text(-0.2, 1.02, "(a)", transform=axes[0].transAxes)
axes[1].text(-0.2, 1.02, "(b)", transform=axes[1].transAxes)
for ax in axes:
    bs.comma_axes(ax)
fig.tight_layout()
bs.save(fig, "ch04_mesh")
