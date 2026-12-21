"""Heating circuits of the 1928 house, hydraulically balanced (Chapter 10)."""
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.building import example
from homesweethome.hvac import balance
from homesweethome.hvac.schematic import draw_network

bs.schematic_style()
b = balance(example("siedlungshaus_1928"))
net = b.network()
fig, ax = plt.subplots(figsize=(bs.FULL, 4.3))
sm = draw_network(ax, net, b.layout(dx=3.6, dy=5.6), net.solve(), fontsize=5)
fig.colorbar(sm, ax=ax, orientation="horizontal", shrink=0.35, aspect=25, pad=0.04, label="Wassertemperatur [°C]")
bs.save(fig, "ch10_haus")
