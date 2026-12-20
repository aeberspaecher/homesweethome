"""Hydraulic schematic of a simple two-pipe heating circuit (Chapter 9)."""
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.hvac import Emitter, HydraulicNetwork, Pipe, Pump, Source, Valve
from homesweethome.hvac.schematic import draw_network

bs.schematic_style()
kreis = HydraulicNetwork("Zweirohr-Heizkreis")
kreis.add_branch("Kessel", "R", "V", Pipe(6, 0.016, zeta=6), Pump(H0=4, Q0=2.6, mode="constant", setting=1.0),
                 source=Source(55.0, name="Kessel"))
for k, (phi, name) in enumerate([(1500, "Wohnen"), (2000, "Kind 1"), (1000, "Bad")], start=1):
    kreis.add_branch(name, f"V{k}", f"R{k}", Valve(0.25), emitter=Emitter.radiator(phi, name=name))
for k in (1, 2, 3):
    kreis.add_branch(f"VL{k}", "V" if k == 1 else f"V{k-1}", f"V{k}", Pipe(5, 0.016))
    kreis.add_branch(f"RL{k}", f"R{k}", "R" if k == 1 else f"R{k-1}", Pipe(5, 0.016))
layout = {"nodes": {"V": (2, 2.5), "R": (2, 0), "V1": (3.5, 2.5), "R1": (3.5, 0), "V2": (7.5, 2.5),
                    "R2": (7.5, 0), "V3": (11.5, 2.5), "R3": (11.5, 0)},
          "paths": {"Kessel": [(0, 0), (0, 2.5)]}}
fig, ax = plt.subplots(figsize=(bs.FULL, 2.4))
sm = draw_network(ax, kreis, layout, kreis.solve(), size=0.6)
fig.colorbar(sm, ax=ax, orientation="horizontal", shrink=0.35, pad=0.16, aspect=25, label="Wassertemperatur [°C]")
bs.save(fig, "ch09_kreis")
