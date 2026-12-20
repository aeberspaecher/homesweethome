"""Glaser diagrams of a timber-frame wall with and without vapour retarder (Chapter 2)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.assembly import Assembly, Layer
from homesweethome.glaser import glaser
from homesweethome.materials import default_db

db = default_db()
base = [Layer(db["gipskarton"], 0.0125), Layer(db["mineralwolle_035"], 0.12), Layer(db["osb"], 0.015)]
cases = [("ohne Dampfbremse", Assembly(base)),
         (r"Dampfbremse $s_\mathrm{d} = 2$\,m",
          Assembly(base[:1] + [Layer(db["dampfbremse_2"], 0.0002)] + base[1:]))]
fig, axes = plt.subplots(1, 2, figsize=(bs.FULL, 2.4), sharey=True)
for ax, (title, a) in zip(axes, cases):
    r = glaser(a)
    bounds = np.concatenate([[0.0], np.cumsum(r.sd_layers)])
    for k, layer in enumerate(a.layers):
        ax.axvspan(bounds[k], bounds[k + 1], color=bs.LAYER[layer.parts[0][0].category], lw=0, alpha=0.8)
    ax.plot(r.sd, r.p_sat, color=bs.BRICK, label=r"$p_\mathrm{sat}(\theta)$")
    ax.plot(r.sd, r.p, color=bs.BLUE, label=r"$p$")
    ax.plot([0, r.sd_total], [r.p_i, r.p_e], color=bs.BLUE, ls=":", lw=0.8)
    for z in r.zones:
        ax.axvline(z.sd_in, color=bs.GREEN, lw=1.5)
    m = r"$m_\mathrm{c} = " + f"{1000*r.mass:.0f}".replace(".", "{,}") + r"$\,g/m$^2$"
    ax.set_title(f"{title}: {m}")
    ax.set_xlabel(r"$s_\mathrm{d}$ von innen [m]")
    ax.set_xlim(0, r.sd_total)
axes[0].set_ylabel("Dampfdruck [Pa]")
axes[0].legend(loc="upper right")
bs.comma_axes(*axes)
fig.tight_layout()
bs.save(fig, "ch02_glaser")
