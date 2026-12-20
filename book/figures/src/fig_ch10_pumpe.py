"""Pump curves, system curves and operating points (Chapter 10)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.constants import RHO_WATER
from homesweethome.hvac import HydraulicNetwork, Pump, Valve
from homesweethome.hvac.hydraulics import M3H

G = 9.81
pumpen = [("maximale Drehzahl", Pump(H0=4.0, Q0=2.6, mode="max"), "k"),
          (r"$\Delta p$-c 2\,m", Pump(H0=4.0, Q0=2.6, mode="constant", setting=2.0), bs.ORANGE),
          (r"$\Delta p$-v 3\,m", Pump(H0=4.0, Q0=2.6, mode="proportional", setting=3.0), bs.BLUE)]
Q = np.linspace(0, 2.6, 200)
fig, ax = plt.subplots(figsize=(bs.FULL*0.62, 2.5))
for name, p, col in pumpen:
    ax.plot(Q, [p.head(q*M3H) for q in Q], color=col, label=name)
for kv, ls in [(1.5, "-"), (0.8, "--"), (0.4, ":")]:
    ax.plot(Q, 1e5*(Q/kv)**2/(RHO_WATER*G), color=bs.GREY, ls=ls, lw=0.8,
            label=(r"Anlage $k_v = %s$" % kv).replace(".", "{,}"))
    for name, p, col in pumpen:
        net = HydraulicNetwork()
        net.add_branch("p", "a", "b", p)
        net.add_branch("anlage", "b", "a", Valve(kv))
        r = net.solve()
        ax.plot(r.flow["p"], r.head["p"], "o", color=col, ms=3.5)
ax.set_xlabel(r"Volumenstrom [m$^3$/h]")
ax.set_ylabel(r"Förderhöhe [m]")
ax.set_xlim(0, 2.6)
ax.set_ylim(0, 4.5)
ax.legend(loc="upper right", fontsize=7)
bs.comma_axes(ax)
fig.tight_layout()
bs.save(fig, "ch10_pumpe")
