"""Hydraulic schematic of the 1928 example house for docs/architektur.md.

    python docs/figures/heizkreise.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from homesweethome.building import example
from homesweethome.hvac import balance
from homesweethome.hvac.schematic import draw_network

b = balance(example("siedlungshaus_1928"))
net = b.network()
fig, ax = plt.subplots(figsize=(15, 6.5))
sm = draw_network(ax, net, b.layout(), net.solve())
fig.colorbar(sm, ax=ax, shrink=0.6, label="Wassertemperatur [°C]")
fig.savefig(Path(__file__).with_suffix(".png"), dpi=110, bbox_inches="tight")
