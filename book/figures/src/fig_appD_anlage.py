"""Radiator output and heat-pump COP against the supply temperature
(Appendix D, Notebook 002)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.hvac.emitters import Emitter
from homesweethome.hvac.heat_pump import HeatPump

hk = Emitter(1000.0)
nenn = hk.output(75, 65)
tv = np.linspace(30, 75, 91)
rel = np.array([hk.output(t, t - 10) for t in tv])/nenn
wp = HeatPump()
deg = r"\textdegree{}C"

fig, axes = plt.subplots(1, 2, figsize=(bs.FULL, 2.4))
ax = axes[0]
ax.plot(tv, 100*rel, color=bs.BRICK)
for t in (45, 55, 70):
    r = hk.output(t, t - 10)/nenn
    ax.plot([t], [100*r], "o", ms=3, color=bs.BRICK)
    ax.annotate(rf"{t}/{t-10}: \SI{{{100*r:.0f}}}{{\percent}}", (t, 100*r), (t + 1.5, 100*r - 11) if t < 70 else (t - 20, 100*r + 2), fontsize=8)
ax.set_xlabel(rf"Vorlauf [{deg}], Spreizung 10\,K")
ax.set_ylabel(r"Heizk\"orperleistung [\%]")
ax.set_xlim(30, 76)
ax.set_ylim(0, 110)
ax.set_title(r"(a) Heizk\"orper, Nenn 75/65")
ax = axes[1]
ts = np.linspace(30, 65, 71)
for te, c in [(7, bs.GREEN), (2, bs.SKY), (-7, bs.BLUE)]:
    ax.plot(ts, wp.cop(ts, te), color=c, label=rf"au{{\ss}}en ${te}$\,{deg}")
ax.set_xlabel(rf"Vorlauf [{deg}]")
ax.set_ylabel("COP")
ax.set_ylim(0, 6.5)
ax.legend()
ax.set_title(r"(b) Luft-W\"armepumpe")
bs.comma_axes(ax)
fig.tight_layout()
bs.save(fig, "appD_anlage")
c35, c55 = wp.cop(35, 2), wp.cop(55, 2)
print("COP 35/55 at 2:", c35, c55, "per K", (c35/c55)**(1/20) - 1)
