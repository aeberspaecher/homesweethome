"""Heat pump: COP over the outside temperature, capacity and bivalence point (Chapter 11)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from _houses import haus, saniert
from homesweethome.climate import synthetic_year
from homesweethome.heatload import heat_load
from homesweethome.hvac import HeatingCurve, HeatPump
from homesweethome.hvac.heat_pump import seasonal_performance
from homesweethome.simulation import simulate

te = np.linspace(-15, 15, 100)
hp = HeatPump(phi_nominal=6000.0)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(bs.FULL, 2.4))
for tv, col in [(35, bs.BLUE), (45, bs.YELLOW), (55, bs.ORANGE), (65, bs.BRICK)]:
    a1.plot(te, hp.cop(tv, te), color=col, label=rf"Vorlauf ${tv}$\,\textdegree C")
a1.set_xlabel(r"Außentemperatur $\theta_\mathrm{e}$ [\textdegree C]")
a1.set_ylabel("COP")
a1.set_ylim(0, 7)
a1.legend(loc="upper left", fontsize=7)
hl = heat_load(saniert).phi_HL
cap = hp.capacity(te)
demand = np.clip(hl*(15 - te)/(15 + 12), 0, None)
a2.plot(te, cap/1000, color=bs.BLUE, label="Wärmepumpe 6\\,kW (A2/W35)")
a2.plot(te, demand/1000, color=bs.BRICK, label="Bedarf, saniert")
tb = hp.bivalence_point(hl)
a2.plot(tb, hp.capacity(tb)/1000, "o", color="k", ms=4)
a2.annotate(rf"Bivalenzpunkt ${tb:.1f}$\,\textdegree C".replace(".", "{,}"), (tb, hp.capacity(tb)/1000),
            xytext=(8, 10), textcoords="offset points", fontsize=7)
a2.fill_between(te, cap/1000, demand/1000, where=demand > cap, color=bs.BRICK, alpha=0.25, lw=0)
a2.set_xlabel(r"Außentemperatur $\theta_\mathrm{e}$ [\textdegree C]")
a2.set_ylabel("Leistung [kW]")
a2.legend(loc="upper right", fontsize=7)
bs.comma_axes(a1, a2)
fig.tight_layout()
bs.save(fig, "ch11_wp")

klima = synthetic_year()
print("HL", hl, "tb", tb)
for name, b, curves in [("Bestand", haus, [(70, 55, 1.3), (55, 45, 1.3)]), ("saniert", saniert, [(55, 45, 1.3), (45, 38, 1.3), (35, 28, 1.1)])]:
    r = simulate(b, klima)
    h = HeatPump(phi_nominal=0.8*heat_load(b).phi_HL)
    for tv, tr, n in curves:
        sp = seasonal_performance(r, h, HeatingCurve(tv, tr, -12, 20, n))
        print(name, tv, tr, "Pnom", round(h.phi_nominal), "JAZ", round(sp["spf"], 2), "backup", round(100*sp["backup_share"], 1), "W", round(sp["W"]))
print("COP A2W35", hp.cop(35, 2), "A2W55", hp.cop(55, 2), "A-7W35", hp.cop(35, -7), "A-7W55", hp.cop(55, -7), "A7W35", hp.cop(35, 7))
