"""Heat load per m2 of unrenovated houses by year of construction
(Appendix D, Notebook 002), from the 2020 typology values."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.building import from_dict
from homesweethome.heatload import heat_load
from homesweethome.typology import quick_house

jahre = [1900, 1930, 1955, 1965, 1975, 1980, 1990, 2000, 2005]
spez = []
for j in jahre:
    b = from_dict(quick_house(j, 10.0, 10.0))
    spez.append(heat_load(b).phi_HL/b.heated_area)
fig, ax = plt.subplots(figsize=(bs.FULL, 2.1))
x = np.arange(len(jahre))
ax.bar(x, spez, width=0.7, color=[bs.BRICK if j < 1979 else bs.BLUE for j in jahre])
for k, s in enumerate(spez):
    ax.text(k, s + 3, f"{s:.0f}", ha="center", fontsize=8)
ax.axvline(4.5, color=bs.GREY, lw=0.6, ls="--")
ax.text(4.55, 140, r"1. W\"armeschutz-VO 1977", fontsize=7, color=bs.GREY, va="top")
ax.set_xticks(x, [str(j) for j in jahre])
ax.tick_params(axis="x", length=0)
ax.set_xlabel(r"Baujahr, unsaniert")
ax.set_ylabel(r"Heizlast [W/m$^2$]")
ax.set_ylim(0, 145)
ax.yaxis.grid(True, lw=0.3, alpha=0.5)
fig.tight_layout()
bs.save(fig, "appD_baujahr")
print(dict(zip(jahre, np.round(spez))))
