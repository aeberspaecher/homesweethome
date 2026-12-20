"""Temperature and humidity field in a rafter bay (Chapter 4)."""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.tri import Triangulation

import bookstyle as bs
from homesweethome.assembly import Assembly, Layer
from homesweethome.fem2d import framed_geometry, material_edges
from homesweethome.materials import default_db
from homesweethome.moisture import vapour_pressure

db = default_db()
roof = Assembly([Layer(db["gipskarton"], 0.0125),
                 Layer.framed(0.20, db["nadelholz"], db["mineralwolle_035"], 0.08, 0.70),
                 Layer(db["holzfaser_040"], 0.06)], heat_flow="up")
f = framed_geometry(roof, rsi=0.25, rse=0.04, p_i=vapour_pressure(20, 0.5),
                    p_e=vapour_pressure(-5, 0.8)).solve(h=0.004)
m = f.mesh
tri = Triangulation(100*m.nodes[:, 0], 100*m.nodes[:, 1], m.triangles)
fig, axes = plt.subplots(2, 1, figsize=(bs.FULL, 3.2), sharex=True)
for ax, v, levels, cmap, label in [
        (axes[0], f.theta, np.linspace(-5, 20, 26), "RdYlBu_r", r"$\theta$ [\textdegree C]"),
        (axes[1], 100*f.relative_humidity(), np.linspace(0, 120, 25), "YlGnBu", r"$\varphi$ [\%]")]:
    cs = ax.tricontourf(tri, np.clip(v, levels[0], levels[-1]), levels=levels, cmap=cmap)
    cs.set_rasterized(True)
    ax.tricontour(tri, v, levels=levels[::5], colors="k", linewidths=0.3)
    ax.add_collection(LineCollection(100*material_edges(m, f.geometry.rects), colors="0.2", linewidths=0.5))
    ax.set_aspect("equal")
    ax.set_ylabel("$y$ [cm]")
    cb = fig.colorbar(cs, ax=ax, shrink=0.95, pad=0.02, ticks=levels[::5])
    cb.set_label(label)
axes[1].tricontour(tri, 100*f.relative_humidity(), levels=[100], colors="k", linewidths=1.4)
axes[1].set_xlabel("$x$ [cm]")
bs.comma_axes(*axes)
fig.tight_layout()
bs.save(fig, "ch04_rafter")
