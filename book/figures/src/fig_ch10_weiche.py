"""Hydraulic separator with too much and too little primary flow (Chapter 10)."""
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.hvac import Emitter, HydraulicNetwork, Pipe, Pump, Source, Valve
from homesweethome.hvac.schematic import draw_network

bs.schematic_style()


def weiche_netz(primaer, kopf):
    net = HydraulicNetwork()
    net.add_branch("Kessel", "WR", "WV", Pipe(4, 0.02, zeta=6),
                   Pump(H0=6, Q0=1.6, mode="flow", setting=primaer), source=Source(55.0, name="Kessel"))
    net.add_branch("Weiche", "WV", "WR", Valve(40.0))
    net.add_branch("Kreispumpe", "WV", "K", Pump(H0=4, Q0=2.6, mode="constant", setting=kopf))
    net.add_branch("Heizkörper", "K", "WR", Valve(1.0), emitter=Emitter.radiator(8000, name="Heizkörper"))
    return net


lay = {"nodes": {"WR": (3, 0), "WV": (3, 2.5), "K": (6, 2.5)},
       "paths": {"Kessel": [(0, 0), (0, 2.5)], "Heizkörper": [(11, 2.5), (11, 0)]}}
fig, axs = plt.subplots(2, 1, figsize=(bs.FULL, 3.4))
for ax, (prim, kopf) in zip(axs, [(1.0, 1.0), (0.3, 2.0)]):
    net = weiche_netz(prim, kopf)
    r = net.solve()
    print(prim, kopf, {k: round(r.flow[k], 3) for k in ("Kessel", "Kreispumpe", "Weiche")},
          "WV", round(r.theta["WV"], 1), "WR", round(r.theta["WR"], 1), "Q", round(r.heat["Kessel"]))
    sm = draw_network(ax, net, lay, r, tlim=(30, 56), size=0.6)
    t = "primär > sekundär" if r.flow["Weiche"] > 0 else "primär < sekundär"
    ax.set_title(t, fontsize=8)
fig.colorbar(sm, ax=axs, orientation="vertical", shrink=0.5, aspect=20, pad=0.02,
             label="Wassertemperatur [°C]")
bs.save(fig, "ch10_weiche")
