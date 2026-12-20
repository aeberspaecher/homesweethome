"""Monthly heat balance of the example house before and after renovation (Chapter 5)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from _houses import haus, saniert
from homesweethome.climate import synthetic_year
from homesweethome.simulation import simulate

klima = synthetic_year()
monate = ["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"]
fig, axs = plt.subplots(1, 2, figsize=(bs.FULL, 2.3), sharey=True)
for ax, (name, b) in zip(axs, [("Bestand", haus), ("saniert", saniert)]):
    r = simulate(b, klima)
    h = r.monthly(r.phi_heat.sum(axis=1))/1000
    s = r.monthly(r.phi_solar.sum(axis=1))/1000
    i = r.monthly(r.phi_internal.sum(axis=1))/1000
    x = np.arange(12)
    ax.bar(x, h, color=bs.BRICK, label="Heizung", width=0.75)
    ax.bar(x, s, bottom=h, color=bs.YELLOW, label="Sonne", width=0.75)
    ax.bar(x, i, bottom=h + s, color=bs.GREEN, label="innere Gewinne", width=0.75)
    ax.set_xticks(x)
    ax.set_xticklabels(monate)
    ax.set_title(f"{name}: {r.Q_h/1000:.1f} MWh/a Heizwärme".replace(".", "{,}"))
    bs.comma_axes(ax)
    ax.set_xticklabels(monate)
axs[0].set_ylabel("Wärmeeintrag [kWh/Monat]")
axs[0].legend(loc="upper center")
fig.tight_layout()
bs.save(fig, "ch05_bilanz")
