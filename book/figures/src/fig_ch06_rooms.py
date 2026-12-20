"""Room heat loads of the example house, existing and renovated (Chapter 6)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from _houses import haus, saniert
from homesweethome.heatload import heat_load

a, b = heat_load(haus), heat_load(saniert)
names = [r.name for r in a.rooms]
y = np.arange(len(names))
fig, ax = plt.subplots(figsize=(bs.FULL, 2.6))
h = 0.38
ax.barh(y - h/2, [r.phi_T/1000 for r in a.rooms], h, color=bs.BRICK, label=r"Bestand $\Phi_\mathrm{T}$")
ax.barh(y - h/2, [r.phi_V/1000 for r in a.rooms], h, left=[r.phi_T/1000 for r in a.rooms],
        color="#D9A08A", label=r"Bestand $\Phi_\mathrm{V}$")
ax.barh(y + h/2, [r.phi_T/1000 for r in b.rooms], h, color=bs.BLUE, label=r"saniert $\Phi_\mathrm{T}$")
ax.barh(y + h/2, [r.phi_V/1000 for r in b.rooms], h, left=[r.phi_T/1000 for r in b.rooms],
        color=bs.SKY, label=r"saniert $\Phi_\mathrm{V}$")
ax.set_yticks(y)
ax.set_yticklabels(names)
ax.invert_yaxis()
ax.set_xlabel("Raumheizlast [kW]")
ax.set_xlim(-0.4, 3.9)
ax.legend(loc="lower right", ncol=1)
bs.comma_axes(ax)
ax.set_yticklabels(names)
fig.tight_layout()
bs.save(fig, "ch06_rooms")
