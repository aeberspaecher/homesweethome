"""The example house of 1965 pulled apart, coloured by U-value (Chapter 5, Notebook 300)."""
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome import plotting
from homesweethome.building import example

bs.schematic_style()
fig, ax = plt.subplots(figsize=(0.72*bs.FULL, 3.5))
plotting.plot_building_3d(example("einfamilienhaus_1965"), "U", ax=ax, fontsize=7, dpi=400)
bs.save(fig, "ch05_haus")
