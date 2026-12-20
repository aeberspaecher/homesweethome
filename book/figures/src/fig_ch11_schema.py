"""Hydraulic schematic of a heat pump feeding radiators and floor heating directly (Chapter 11)."""
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.hvac import Emitter, HydraulicNetwork, Pipe, Pump, Source, Valve
from homesweethome.hvac.schematic import draw_network

bs.schematic_style()
net = HydraulicNetwork("Wärmepumpe direkt")
net.add_branch("Wärmepumpe", "R", "V", Pipe(8, 0.026, zeta=8), Pump(H0=7, Q0=3.0, mode="constant", setting=3.0),
               source=Source(45.0, name="WP"))
net.add_branch("Überströmer", "V", "R", Valve(0.15))
net.add_branch("Wohnen", "V1", "R1", Valve(0.5), emitter=Emitter.from_design(1500, 45, 38, name="Wohnen"))
net.add_branch("Bad", "V2", "R2", Valve(0.4), emitter=Emitter.from_design(700, 45, 38, name="Bad"))
net.add_branch("Fußboden", "V3", "R3", Pipe(80, 0.012, roughness="kunststoff"), Valve(1.5),
               emitter=Emitter.underfloor(40.0, theta_v=45.0, theta_r=38.0, name="Fußboden"))
for k in (1, 2, 3):
    net.add_branch(f"VL{k}", "V" if k == 1 else f"V{k-1}", f"V{k}", Pipe(5, 0.020))
    net.add_branch(f"RL{k}", f"R{k}", "R" if k == 1 else f"R{k-1}", Pipe(5, 0.020))
lay = {"nodes": {"V": (2.5, 2.5), "R": (2.5, 0), "V1": (5, 2.5), "R1": (5, 0), "V2": (8.5, 2.5), "R2": (8.5, 0),
                 "V3": (12, 2.5), "R3": (12, 0)},
       "paths": {"Wärmepumpe": [(0, 0), (0, 2.5)]}}
r = net.solve()
print({k: (round(r.flow[k]*1000), round(r.theta_out[k], 1), round(r.heat[k])) for k in ("Wärmepumpe", "Überströmer", "Wohnen", "Bad", "Fußboden")})
fig, ax = plt.subplots(figsize=(bs.FULL, 2.4))
sm = draw_network(ax, net, lay, r, tlim=(25, 46), size=0.6)
fig.colorbar(sm, ax=ax, orientation="horizontal", shrink=0.35, pad=0.16, aspect=25, label="Wassertemperatur [°C]")
bs.save(fig, "ch11_schema")
