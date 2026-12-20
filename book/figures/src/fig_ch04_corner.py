"""Inner surface temperature at an outside corner, uninsulated and with ETICS (Chapter 4)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.fem2d import Boundary, Geometry, Rect
from homesweethome.materials import default_db

db = default_db()


def corner(layers, L=1.5, Rsi=0.25, Rse=0.04):
    D = sum(d for _, d in layers)
    rects, t0 = [], 0.0
    for m, d in reversed(layers):
        rects += [Rect.of(m, t0, t0, L, t0 + d), Rect.of(m, t0, t0, t0 + d, L)]
        t0 += d
    b = [Boundary("ia", (D, D), (L, D), 20, Rsi), Boundary("ib", (D, D), (D, L), 20, Rsi),
         Boundary("ea", (0, 0), (L, 0), -5, Rse), Boundary("eb", (0, 0), (0, L), -5, Rse)]
    return Geometry(rects, b).solve(h=0.01, refine=[(D, D, 0.002)])


cases = [("ungedämmt", [(db["kalkputz"], 0.015), (db["vollziegel"], 0.365), (db["kalkzementputz"], 0.02)], bs.BRICK),
         ("mit 14\\,cm WDVS", [(db["kalkputz"], 0.015), (db["vollziegel"], 0.365), (db["eps_035"], 0.14),
                               (db["kunstharzputz"], 0.005)], bs.BLUE)]
fig, ax = plt.subplots(figsize=(bs.HALF*1.25, 2.2))
for name, layers, colour in cases:
    f = corner(layers)
    s, t = f.surface_temperatures("ia")
    ax.plot(100*s, t, color=colour, label=name)
ax.axhline(12.6, color=bs.GREY, ls="--", lw=0.8)
ax.text(30, 13.1, r"$12{,}6$\,\textdegree C (80\,\% an der Oberfläche)", fontsize=7, color=bs.GREY)
ax.set_xlabel("Abstand von der Innenecke [cm]")
ax.set_ylabel(r"$\theta_\mathrm{si}$ [\textdegree C]")
ax.set_xlim(0, 100)
ax.legend(loc="lower right")
bs.comma_axes(ax)
fig.tight_layout()
bs.save(fig, "ch04_corner")
