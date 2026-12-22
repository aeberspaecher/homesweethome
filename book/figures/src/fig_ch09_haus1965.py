"""Heating of the 1965 house (Chapter 9, Notebook 400): schematic of the balanced
circuits, a reversed-return ring downstairs and a two-pipe strand upstairs."""
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.building import example
from homesweethome.hvac import balance
from homesweethome.hvac.schematic import draw_network

bs.schematic_style()
b = balance(example("einfamilienhaus_1965"))
net = b.network()
result = net.solve()
for br in net.branches:                    # short labels for the narrow page
    if br.emitter is not None:
        br.emitter.name = br.emitter.name.replace("Arbeiten", "Arb.").replace("Fenster", "Fe.").replace("Handtuch", "Ht.")
STRETCH = 2.5                              # seven radiators in a row: taller rows give the labels room
layout = b.layout(dx=5.0, dy=4.2)
layout["nodes"] = {k: (x, STRETCH*y) for k, (x, y) in layout["nodes"].items()}
layout["paths"] = {k: [(x, STRETCH*y) for x, y in p] for k, p in layout["paths"].items()}
fig, ax = plt.subplots(figsize=(bs.FULL, 3.8))
sm = draw_network(ax, net, layout, result, fontsize=4.6, size=0.9, lw=1.3)
fig.colorbar(sm, ax=ax, orientation="horizontal", shrink=0.35, aspect=25, pad=0.04, label="Wassertemperatur [°C]")
bs.save(fig, "ch09_haus1965")
