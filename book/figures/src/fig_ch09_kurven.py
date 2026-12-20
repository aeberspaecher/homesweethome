"""Radiator characteristic and heating curves (Chapter 9)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.hvac import HeatingCurve
from homesweethome.hvac.emitters import log_mean_excess

fig, (a1, a2) = plt.subplots(1, 2, figsize=(bs.FULL, 2.4))
dtn = log_mean_excess(75, 65, 20)
dt = np.linspace(0, 60, 200)
a1.plot(dt, (dt/dtn)**1.3, color=bs.BRICK, label=r"$n = 1{,}3$ (Heizkörper)")
a1.plot(dt, (dt/dtn)**1.1, color=bs.BLUE, label=r"$n = 1{,}1$ (Fußboden)")
a1.plot(dt, dt/dtn, color=bs.GREY, ls=":", lw=0.8, label="linear")
for (tv, tr) in [(75, 65), (55, 45), (45, 35), (35, 28)]:
    d = log_mean_excess(tv, tr, 20)
    a1.plot(d, (d/dtn)**1.3, "o", color=bs.BRICK, ms=3)
    a1.annotate(f"{tv}/{tr}", (d, (d/dtn)**1.3), xytext=(-4, 5), textcoords="offset points", ha="right", fontsize=7)
a1.set_xlabel(r"logarithmische Übertemperatur $\Delta\theta$ [K]")
a1.set_ylabel(r"$\Phi/\Phi_\mathrm{n}$")
a1.set_xlim(0, 60)
a1.set_ylim(0, 1.3)
a1.legend(loc="upper left")
te = np.linspace(-14, 14, 80)
for (tv, tr, n), col in zip([(75, 65, 1.3), (55, 45, 1.3), (45, 35, 1.3), (35, 28, 1.1)],
                            [bs.BRICK, bs.ORANGE, bs.YELLOW, bs.BLUE]):
    c = HeatingCurve(tv, tr, -12, 20, n)
    v, r = c.supply_return(te)
    a2.plot(te, v, color=col, label=f"{tv}/{tr}")
    a2.plot(te, r, color=col, ls="--", lw=0.8)
a2.axvline(-12, color=bs.GREY, ls=":", lw=0.8)
a2.set_xlabel(r"Außentemperatur $\theta_\mathrm{e}$ [\textdegree C]")
a2.set_ylabel(r"Vorlauf, Rücklauf [\textdegree C]")
a2.invert_xaxis()
a2.legend(loc="upper left", title="Auslegung")
bs.comma_axes(a1, a2)
fig.tight_layout()
bs.save(fig, "ch09_kurven")
