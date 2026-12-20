"""The unusual existing system of Notebook 401: separator, one-pipe valve block, mixer (Chapter 10)."""
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.hvac.examples import etagenanlage
from homesweethome.hvac.schematic import draw_network, etagenanlage_layout

bs.schematic_style()
fig, ax = plt.subplots(figsize=(bs.FULL, 4.6))
net = etagenanlage("CPmax")
r = net.solve()
sm = draw_network(ax, net, etagenanlage_layout(), r, tlim=(26, 48), fontsize=5.5)
fig.colorbar(sm, ax=ax, orientation="horizontal", shrink=0.35, aspect=25, pad=0.05,
             label="Wassertemperatur [°C]")
bs.save(fig, "ch10_etagenanlage")
for stufe in ("CPmax", "CP2", "CP1"):
    r = etagenanlage(stufe).solve()
    print(stufe, "Kessel", round(r.flow["Kessel"], 2), "Kreise", round(r.flow["Vorlauf Sammler"], 2),
          "Weiche", round(r.flow["Weiche"], 2), "VLk", round(r.theta_out["Kessel"], 1), "WV", round(r.theta["WV"], 1),
          "R", round(r.theta["R"], 1), "M", round(r.theta["M"], 1), "mix", round(r.mixers["Mischer HK2"], 2),
          "Q", round(r.heat["Kessel"]), "P", round(r.pump_power["HK1 Pumpe"], 1))
