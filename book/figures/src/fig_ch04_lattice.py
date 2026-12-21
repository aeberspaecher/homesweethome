"""Rafter field as an RC lattice: without and with the sideways resistances (chapter 4)."""
import matplotlib as mpl
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome import circuits
from homesweethome.assembly import Assembly, Layer
from homesweethome.lattice import lattice
from homesweethome.materials import default_db

db = default_db()
dach = Assembly([Layer(db["gipskarton"], 0.0125),
                 Layer.framed(0.20, frame=db["nadelholz"], infill=db["mineralwolle_035"],
                              frame_width=0.08, spacing=0.70),
                 Layer(db["holzfaser_040"], 0.06)], heat_flow="up", outside="ventilated")
netz = lattice(dach, cells_per_layer=2, frame_cells=2, infill_cells=3)

fig, axes = plt.subplots(1, 2, figsize=(bs.FULL, 3.3))
res = {}
for ax, modus, tag in zip(axes, ["none", "full"], ["(a)", "(b)"]):
    res[modus] = circuits.plot_lattice(ax, netz, theta_i=20, theta_e=-5, lateral=modus, colorbar=False,
                                        boundary_labels=(r"$\theta_i$", r"$\theta_e$"),
                                        node_size=45.0, box=0.022)
    ax.set_title(f"{tag} $U = {res[modus]['U']:.4f}$".replace(".", "{,}") + r" W/(m$^2$\,K)", fontsize=8)
    ax.set_xlabel(r"innen $\rightarrow$ außen [cm]", fontsize=8)
    ax.set_ylabel(r"Sparrenmitte $\rightarrow$ Gefachmitte [cm]", fontsize=8)
    for t in ax.texts:
        t.set_fontsize(6)
    bs.comma_axes(ax)
fig.colorbar(mpl.cm.ScalarMappable(norm=mpl.colors.Normalize(-5, 20), cmap="coolwarm"), ax=axes,
             location="bottom", fraction=0.05, pad=0.14, aspect=50, label=r"Knotentemperatur [\textdegree C]")
fig.subplots_adjust(left=0.08, right=0.98, top=0.92, bottom=0.3, wspace=0.3)
bs.save(fig, "ch04_lattice")
