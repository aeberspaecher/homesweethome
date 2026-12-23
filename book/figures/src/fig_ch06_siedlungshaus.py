"""The house of 1928 pulled apart, coloured by specific heat load (Chapter 6, Notebook 302)."""
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome import plotting
from homesweethome.building import example
from homesweethome.heatload import heat_load

bs.schematic_style()
haus = example("siedlungshaus_1928")
fig, ax = plt.subplots(figsize=(0.72*bs.FULL, 4.3))
plotting.plot_building_3d(haus, {r.name: r.specific for r in heat_load(haus).rooms}, label="Heizlast [W/m²]",
                          ax=ax, fontsize=5.5, dpi=400)
bs.save(fig, "ch06_siedlungshaus")
