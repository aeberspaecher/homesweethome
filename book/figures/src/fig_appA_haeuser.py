"""The three example houses of the Notebooks 303 to 305 pulled apart (Appendix A)."""
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome import plotting
from homesweethome.building import example
from homesweethome.heatload import heat_load

HOUSES = [("einfamilienhaus_1995", "(a) Übungshaus 1995"), ("stadthaus_1905", "(b) Stadthaus 1905"),
          ("fertighaus_1975", "(c) Fertighaus 1975")]

bs.schematic_style()
fig, axs = plt.subplot_mosaic([["a", "b"], ["c", "b"]], figsize=(bs.FULL, 7.2), width_ratios=[1.75, 1],
                              gridspec_kw={"wspace": 0.05, "hspace": 0.1})
for ax, (name, title) in zip(axs.values(), HOUSES, strict=True):
    haus = example(name)
    values = {r.name: r.specific for r in heat_load(haus).rooms}
    plotting.plot_building_3d(haus, values, vmin=0, vmax=150, ax=ax, lift=3.8, fontsize=4.8 if name.endswith("1995") else 5.5,
                              colorbar=False, dpi=400)
    ax.set_title(title, fontsize=9)
sm = plotting._room_scale([0], "Reds", 0, 150)[2]
fig.colorbar(sm, ax=list(axs.values()), orientation="horizontal", shrink=0.4, aspect=25, pad=0.03, label="Heizlast [W/m²]")
bs.save(fig, "appA_haeuser")
