"""Domestic hot water: a day of draws and the heat a central system supplies (Chapter 11).

Left: draws of a four-person household at 40 degC, as useful heat per hour
(homesweethome.dhw.draw_energy). Right: heat from the generator per year,
split into useful heat, storage loss and circulation loss, for three states
of a central system with a 300 l tank at 55 degC (as in Notebook 430).
"""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome import dhw

zapf = {6: 40, 7: 55, 8: 5, 12: 10, 13: 5, 17: 10, 19: 25, 20: 5, 21: 45}
liter = np.zeros(24)
for h, v in zapf.items():
    liter[h] = v
e = dhw.draw_energy(liter, 40.0, 10.0)
nutz = e.sum()*365

d_a, d_i, L = 0.018, 0.016, 20.0
inhalt = dhw.pipe_heat_capacity(d_i, d_a, L)*(55.0 - 18.0)/3.6e6


def zirk(s, betrieb):
    q = dhw.pipe_loss(d_a, s, 55.0, 18.0)
    stunden, starts = {"24h": (24, 0), "uhr": (16, 1), "taster": (1.2, 6)}[betrieb]
    return (q*L*stunden/1000 + starts*inhalt)*365


g = dhw.gmodg_insulation(d_i)
var = [("Bestand: alter Speicher,\n9 mm, Zirkulation 24 h", 150, zirk(0.009, "24h")),
       ("neuer Speicher,\nGModG-Dämmung, 6--22 Uhr", 70, zirk(g, "uhr")),
       ("bester Speicher, GModG,\nZirkulation auf Taster", 50, zirk(g, "taster"))]

fig, (a1, a2) = plt.subplots(1, 2, figsize=(bs.FULL, 2.3), gridspec_kw={"width_ratios": [1, 1.5]})
a1.bar(np.arange(24), e*1000, color=bs.BRICK, width=0.8)
for h, lab in [(7, "Duschen"), (21, "Dusche"), (19, "Spülen")]:
    a1.text(h, e[h]*1000 + 40, lab, ha="center", fontsize=6.5, rotation=90, va="bottom")
a1.set_xticks(range(0, 24, 4))
a1.set_xlabel("Stunde")
a1.set_ylabel("Nutzwärme [Wh]")
a1.set_ylim(0, 3300)
a1.set_title(f"{liter.sum():.0f} l bei 40\\,\\textdegree C am Tag")

y = np.arange(len(var))
left = np.zeros(len(var))
for k, (lab, col) in enumerate([("Nutzwärme", bs.BRICK), ("Speicher", bs.YELLOW), ("Zirkulation", bs.GREY)]):
    w = np.array([(nutz, dhw.storage_loss(S, 55.0, 15.0)*8.76, z)[k] for _, S, z in var])
    a2.barh(y, w, left=left, color=col, label=lab, height=0.6)
    left += w
for yy, tot in zip(y, left):
    a2.text(tot + 80, yy, f"{tot:.0f} kWh, {nutz/tot:.0%}".replace("%", r"\,\%"), va="center", fontsize=7)
a2.set_yticks(y)
a2.set_yticklabels([v[0] for v in var], fontsize=7)
a2.set_ylim(len(var) - 0.1, -0.5)
a2.set_xlim(0, left.max()*1.42)
a2.set_xlabel("Wärme ab Erzeuger [kWh/a]")
a2.legend(loc="lower center", ncol=3, fontsize=7, handlelength=1, columnspacing=1)
a2.set_title("Speicher und Zirkulation")
bs.comma_axes(a1)
fig.tight_layout()
bs.save(fig, "ch11_warmwasser")
print(nutz, [(v[0], v[1]*40/45*8.76, v[2]) for v in var])
