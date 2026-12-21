"""Draw the hydraulic schematic of the heat pump tool of the Hauslabor page.

An example system, not the user's house: a heat pump that feeds two radiators
and a floor heating directly, pipes coloured by water temperature. Written to
docs/_extra/hauslabor/schema_wp.svg::

    python scripts/make_hauslabor_schema.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from homesweethome.hvac import Emitter, HydraulicNetwork, Pipe, Pump, Source, Valve
from homesweethome.hvac.schematic import draw_network

plt.rcParams.update({"font.size": 12, "svg.hashsalt": "hauslabor"})
net = HydraulicNetwork("Wärmepumpe direkt")
net.add_branch("Wärmepumpe", "R", "V", Pipe(8, 0.026, zeta=8),
               Pump(H0=7, Q0=3.0, mode="constant", setting=3.0), source=Source(45.0, name="Wärmepumpe"))
emitters = [("Wohnen", [Valve(0.5)], Emitter.from_design(1500, 45, 38, name="Wohnen")),
            ("Bad", [Valve(0.4)], Emitter.from_design(700, 45, 38, name="Bad")),
            ("Fußboden", [Pipe(80, 0.012, roughness="kunststoff"), Valve(1.5)],
             Emitter.underfloor(40.0, theta_v=45.0, theta_r=38.0, name="Fußboden"))]
nodes = {"V": (2.5, 2.5), "R": (2.5, 0)}
for k, (name, parts, emitter) in enumerate(emitters, start=1):
    net.add_branch(name, f"V{k}", f"R{k}", *parts, emitter=emitter)
    net.add_branch(f"VL{k}", "V" if k == 1 else f"V{k-1}", f"V{k}", Pipe(5, 0.020))
    net.add_branch(f"RL{k}", f"R{k}", "R" if k == 1 else f"R{k-1}", Pipe(5, 0.020))
    nodes[f"V{k}"], nodes[f"R{k}"] = (1.5 + 3.5*k, 2.5), (1.5 + 3.5*k, 0)
fig, ax = plt.subplots(figsize=(10, 4.2))
sm = draw_network(ax, net, {"nodes": nodes, "paths": {"Wärmepumpe": [(0, 0), (0, 2.5)]}}, net.solve())
fig.colorbar(sm, ax=ax, orientation="horizontal", shrink=0.5, pad=0.08, aspect=30, label="Wassertemperatur [°C]")
out = Path(__file__).resolve().parent.parent/"docs"/"_extra"/"hauslabor"/"schema_wp.svg"
fig.savefig(out, bbox_inches="tight", metadata={"Date": None})
print("wrote", out)
