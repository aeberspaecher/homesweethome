"""Where the vapour resistance sits: s_d of each layer, inside left (Chapter 2)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.assembly import Assembly, Layer
from homesweethome.glaser import glaser
from homesweethome.materials import default_db

db = default_db()
gk, mw = Layer(db["gipskarton"], 0.0125), Layer(db["mineralwolle_035"], 0.12)
cases = [("OSB außen, ohne Dampfbremse", [gk, mw, Layer(db["osb"], 0.015)]),
         ("OSB außen, Dampfbremse 2\\,m", [gk, Layer(db["dampfbremse_2"], 0.0002), mw, Layer(db["osb"], 0.015)]),
         ("Holzfaser außen, ohne Dampfbremse", [gk, mw, Layer(db["holzfaser_040"], 0.06)])]
short = {"gipskarton": "GK", "mineralwolle_035": "MW", "osb": "OSB", "dampfbremse_2": "DB",
         "holzfaser_040": "HF"}
fig, ax = plt.subplots(figsize=(bs.FULL, 1.9))
for k, (name, layers) in enumerate(cases):
    a = Assembly(layers)
    r = glaser(a)
    left = 0.0
    for layer, sd, colour in zip(a.layers, r.sd_layers, bs.layer_colours(a)):
        m = layer.parts[0][0]
        ax.barh(k, sd, left=left, color=colour, edgecolor="0.3", lw=0.5, height=0.6)
        if sd > 0.12:
            ax.text(left + sd/2, k, short[m.key], ha="center", va="center", fontsize=7)
        left += sd
    mc = f"{1000*r.mass:.0f}".replace(".", "{,}")
    ax.text(left + 0.04, k, f"$m_\\mathrm{{c}} = {mc}$\\,g/m$^2$", va="center", fontsize=7)
ax.set_yticks(range(len(cases)))
ax.set_yticklabels([c[0] for c in cases])
ax.invert_yaxis()
ax.set_xlim(0, 3.6)
ax.set_xlabel(r"aufsummiertes $s_\mathrm{d}$ von innen [m]")
ax.tick_params(axis="y", length=0)
bs.comma_axes(ax)
ax.set_yticks(range(len(cases)))
ax.set_yticklabels([c[0] for c in cases])
fig.tight_layout()
bs.save(fig, "ch02_sd")
