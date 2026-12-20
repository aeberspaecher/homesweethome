"""Overheating degree-hours of the upper floor under summer measures (Chapter 8)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from _houses import saniert
from homesweethome.climate import synthetic_year
from homesweethome.constants import DIN4108_2_SIMULATION as RB
from homesweethome.simulation import BuildingModel, simulate

klima = synthetic_year()
m = BuildingModel(saniert, air_change=RB["air_change"])
din = dict(internal_gains=RB["internal_gains"], theta_heat=RB["theta_heat"],
           shading_threshold=RB["shading_threshold"])
faelle = [("ohne", {}), (r"innen $F_\mathrm{c}=0{,}8$", dict(shading=0.8)),
          (r"außen $F_\mathrm{c}=0{,}25$", dict(shading=0.25)), (r"Nacht $2\,\mathrm{h}^{-1}$", dict(night_ventilation=2.0)),
          (r"Nacht $5\,\mathrm{h}^{-1}$", dict(night_ventilation=5.0)),
          ("außen + Nacht 2", dict(shading=0.25, night_ventilation=2.0))]
raeume = ["Eltern", "Kind 1", "Bad", "Kind 2", "Flur OG"]
fig, ax = plt.subplots(figsize=(bs.FULL, 2.4))
w = 0.8/len(faelle)
x = np.arange(len(raeume))
for k, (name, kw) in enumerate(faelle):
    r = simulate(m, klima, **din, **kw)
    gh = r.overheating("B")
    ax.bar(x + (k - len(faelle)/2 + 0.5)*w, [gh[r.room_names.index(n)] for n in raeume], w, label=name,
           color=bs.CYCLE[k % len(bs.CYCLE)])
ax.axhline(1200, color="k", ls="--", lw=0.8)
ax.text(4.45, 1300, r"$1200\,\mathrm{Kh/a}$", ha="right", fontsize=7)
ax.set_xticks(x)
ax.set_ylabel("Übertemperaturgradstunden [Kh/a]")
ax.legend(ncol=3, loc="upper right", fontsize=7)
bs.comma_axes(ax)
ax.set_xticks(x)
ax.set_xticklabels(raeume)
fig.tight_layout()
bs.save(fig, "ch08_measures")
