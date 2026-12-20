"""Temperature wave in a thick brick wall (Chapter 3)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.materials import default_db
from homesweethome.transient import penetration_depth

m = default_db()["vollziegel"]
delta = penetration_depth(m)
x = np.linspace(0, 0.45, 300)
fig, ax = plt.subplots(figsize=(bs.FULL, 2.2))
colours = [bs.BLUE, bs.SKY, bs.GREEN, bs.YELLOW, bs.ORANGE, bs.BRICK, bs.PURPLE, bs.GREY]
for k, hour in enumerate(range(0, 24, 3)):
    ax.plot(100*x, np.exp(-x/delta)*np.cos(2*np.pi*hour/24 - x/delta), lw=0.9, color=colours[k],
            label=f"${hour}$\\,h")
ax.plot(100*x, np.exp(-x/delta), "k--", lw=0.6)
ax.plot(100*x, -np.exp(-x/delta), "k--", lw=0.6)
ax.axvline(100*delta, color="0.6", lw=0.5)
ax.text(100*delta + 0.5, 0.85, r"$x = \delta$", fontsize=8)
ax.set_xlabel("Tiefe $x$ [cm]")
ax.set_ylabel(r"$\theta/\hat\theta$")
ax.legend(ncol=8, loc="lower center", bbox_to_anchor=(0.5, 1.0), fontsize=7, handlelength=1.2)
bs.comma_axes(ax)
fig.tight_layout()
bs.save(fig, "ch03_wave")
