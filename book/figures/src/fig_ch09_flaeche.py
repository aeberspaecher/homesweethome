"""Retrofitting underfloor heating (Chapter 9, Notebook 410): heat flux each
room needs from its floor before and after renovation against the limits of
DIN EN 1264, and the seasonal performance of a heat pump by system."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from _houses import haus, saniert
from homesweethome.climate import synthetic_year
from homesweethome.heatload import heat_load
from homesweethome.hvac import HeatPump, HeatingCurve, seasonal_performance
from homesweethome.simulation import simulate

K_FLOOR = 8.92          # W/(m2 K^1.1), basic characteristic of DIN EN 1264-2


def q_max(theta_surface, theta_i):
    return K_FLOOR*(theta_surface - theta_i)**1.1


raeume = [r for r in heat_load(haus).rooms if r.name != "Flur OG"]
sanierte = {r.name: r for r in heat_load(saniert).rooms}
fig, (a1, a2) = plt.subplots(1, 2, figsize=(bs.FULL, 2.6), gridspec_kw={"width_ratios": [1.5, 1]})
x = np.arange(len(raeume))
area = {r.name: r.area for r in haus.rooms}
q_b = [r.phi_HL/area[r.name] for r in raeume]
q_s = [max(sanierte[r.name].phi_HL, 0)/area[r.name] for r in raeume]
a1.bar(x - 0.2, q_b, 0.4, color=bs.BRICK, label="Bestand")
a1.bar(x + 0.2, q_s, 0.4, color=bs.BLUE, label="saniert")
lim = q_max(29, 20)
a1.axhline(lim, color=bs.GREY, ls="--", lw=0.8, label=r"Grenze: Boden 9\,K \"uber Raum")
a1.set_xticks(x, [r.name.replace("ü", r"\"u") for r in raeume], rotation=45, ha="right", fontsize=7)
a1.tick_params(axis="x", length=0)
a1.set_ylabel(r"n\"otige Leistung [W/m$^2$ Boden]")
a1.set_ylim(0, 260)
a1.legend(fontsize=7, loc="upper left")
a1.set_title("(a)")

klima = synthetic_year(latitude=51, longitude=10)
sim = simulate(saniert, klima)
wp = HeatPump(phi_nominal=5000)
faelle = [(r"Heizk\"orper 50/42", HeatingCurve(50, 42, -12)),
          (r"zwei getauscht 46/39", HeatingCurve(46, 39, -12)),
          (r"Fu{\ss}boden 35/30", HeatingCurve(35, 30, -12, n=1.1))]
jaz = [seasonal_performance(sim, wp, c)["spf"] for _, c in faelle]
a2.barh(np.arange(3), jaz, color=[bs.GREY, bs.SKY, bs.BLUE], height=0.6)
for i, j in enumerate(jaz):
    a2.text(j + 0.05, i, f"{j:.2f}".replace(".", ","), va="center", fontsize=7.5)
a2.set_yticks(np.arange(3), [n for n, _ in faelle], fontsize=7.5)
a2.invert_yaxis()
a2.tick_params(axis="y", length=0)
a2.set_xlim(0, 5)
a2.set_xlabel("Jahresarbeitszahl, saniert")
a2.set_title("(b)")
fig.tight_layout()
bs.save(fig, "ch09_flaeche")
print("limit", lim, "q_b", np.round(q_b), "q_s", np.round(q_s), "jaz", np.round(jaz, 2))
