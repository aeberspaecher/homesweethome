"""Temperature profile through a solid brick wall before and after insulation (Chapter 1)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.assembly import Assembly, Layer
from homesweethome.materials import default_db

db = default_db()
old = Assembly([Layer(db["kalkputz"], 0.015), Layer(db["vollziegel"], 0.365),
                Layer(db["kalkzementputz"], 0.020)])
new = Assembly(old.layers + [Layer(db["eps_035"], 0.14), Layer(db["kunstharzputz"], 0.005)])

fig, axes = plt.subplots(1, 2, figsize=(bs.FULL, 2.4), sharey=True)
for ax, a, title in zip(axes, (old, new), ("(a) Bestand", "(b) mit 14\\,cm EPS")):
    xb = 100*a.boundaries()
    for k, layer in enumerate(a.layers):
        ax.axvspan(xb[k], xb[k + 1], color=bs.LAYER[layer.parts[0][0].category], lw=0)
    p = a.temperature_profile(20.0, -5.0)
    span = xb[-1]
    ax.plot(np.r_[-0.1*span, 100*p.x, 1.1*span], np.r_[20.0, p.theta, -5.0], color=bs.BRICK)
    ax.axhline(12.6, color=bs.BLUE, ls="--", lw=0.8)
    ax.set_xlim(-0.1*span, 1.1*span)
    ax.set_xlabel(r"Position von innen [cm]")
    ax.set_title(title + f", $U = {a.U:.2f}$".replace(".", "{,}") + r"\,W/(m$^2$K)")
axes[0].set_ylabel(r"$\theta$ [\si{\celsius}]")
axes[0].text(2, 13.2, r"\SI{12.6}{\celsius}: 80\,\% an der Oberfläche", color=bs.BLUE, fontsize=7)
bs.comma_axes(*axes)
fig.tight_layout()
bs.save(fig, "ch01_profile")
