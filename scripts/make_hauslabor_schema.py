"""Draw the hydraulic schematics of the Hauslabor page.

Example systems, not the user's house, pipes coloured by water temperature, written to
docs/_extra/hauslabor/:

- schema_wp.svg, for the heat pump tool: a heat pump that feeds two radiators and a
  floor heating directly.
- schema_hybrid.svg, for the comparison of heatings: a small heat pump preheats the return,
  the gas boiler heats up the rest (the system of notebook 440 (Heizungen im Vergleich)).
- schema_hahnblock.svg, for the help: a radiator on a one-pipe valve block whose bypass
  feeds the radiators of the storey above.

::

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
OUT = Path(__file__).resolve().parent.parent/"docs"/"_extra"/"hauslabor"
fig.savefig(OUT/"schema_wp.svg", bbox_inches="tight", metadata={"Date": None})

# gas hybrid on a cold day: the heat pump warms the return, the boiler adds the last kelvins
net = HydraulicNetwork("Gas-Hybridheizung")
net.add_branch("Wärmepumpe", "R", "M", Pipe(4, 0.025, zeta=6), Pump(H0=6, Q0=2.6, mode="constant", setting=3.0),
               source=Source(60.0, phi_max=5000, name="Wärmepumpe"))
net.add_branch("Gaskessel", "M", "V", Pipe(2, 0.025, zeta=4), source=Source(65.0, name="Gaskessel"))
nodes = {"R": (0, 0), "M": (0, 1.5), "V": (0, 3.0)}
for k, (name, phi) in enumerate([("Wohnen", 4500), ("Bad", 2500), ("Schlafen", 3500)], start=1):
    net.add_branch(name, f"V{k}", f"R{k}", Valve(0.6), emitter=Emitter.radiator(phi, name=name))
    net.add_branch(f"VL{k}", "V" if k == 1 else f"V{k-1}", f"V{k}", Pipe(5, 0.020))
    net.add_branch(f"RL{k}", f"R{k}", "R" if k == 1 else f"R{k-1}", Pipe(5, 0.020))
    nodes[f"V{k}"], nodes[f"R{k}"] = (3.5*k, 3.0), (3.5*k, 0)
fig, ax = plt.subplots(figsize=(10, 4.2))
sm = draw_network(ax, net, {"nodes": nodes, "paths": {}}, net.solve())
fig.colorbar(sm, ax=ax, orientation="horizontal", shrink=0.5, pad=0.08, aspect=30, label="Wassertemperatur [°C]")
fig.savefig(OUT/"schema_hybrid.svg", bbox_inches="tight", metadata={"Date": None})

# one-pipe block: the radiator between H1 and H2, beside it the bypass, behind it the riser
net = HydraulicNetwork("Hahnblock mit Steigleitung")
net.add_branch("Gerät", "R", "V", Pipe(8, 0.020, zeta=8),
               Pump(H0=5, Q0=2.5, mode="constant", setting=2.0), source=Source(60.0, name="Gerät"))
net.add_branch("Zuleitung", "V", "H1", Pipe(6, 0.016))
net.add_branch("1. OG", "H1", "H2", Valve(0.6),
               emitter=Emitter.from_design(1000, 60, 48, name="1. OG"))
net.add_branch("Bypass", "H1", "H2", Valve(1.0))
net.add_branch("Steigleitung", "H2", "V1", Pipe(4, 0.016))
net.add_branch("Rücklauf", "R1", "R", Pipe(10, 0.016))
net.add_branch("VL", "V1", "V2", Pipe(4, 0.013))
net.add_branch("RL", "R2", "R1", Pipe(4, 0.013))
for k in (1, 2):
    net.add_branch(f"2. OG, Raum {k}", f"V{k}", f"R{k}", Valve(0.25),
                   emitter=Emitter.from_design(900, 60, 45, name=f"2. OG, Raum {k}"))
layout = {"nodes": {"V": (2, 2.8), "R": (2, -3.6), "H1": (4, 2.8), "H2": (8, 2.8),
                    "V1": (12, 9.0), "R1": (12, 4.4), "V2": (18.5, 9.0), "R2": (18.5, 4.4)},
          "labels": {"1. OG": (0.3, -0.9)},
          "symbol_at": {"2. OG, Raum 1": 0.35, "2. OG, Raum 2": 0.35},
          "paths": {"Gerät": [(0, -3.6), (0, 2.8)], "1. OG": [(4, 0.9), (8, 0.9)],
                    "Steigleitung": [(9.5, 2.8), (9.5, 9.0)], "Rücklauf": [(10.6, 4.4), (10.6, -3.6)]}}
fig, ax = plt.subplots(figsize=(7.4, 5.6))
sm = draw_network(ax, net, layout, net.solve(), fontsize=10)
ax.annotate("Bypass", (6, 2.8), (6, 3.9), ha="center", va="bottom", fontsize=11, fontweight="bold",
            arrowprops={"arrowstyle": "-", "lw": 0.8})
fig.colorbar(sm, ax=ax, orientation="horizontal", shrink=0.5, pad=0.06, aspect=30, label="Wassertemperatur [°C]")
fig.savefig(OUT/"schema_hahnblock.svg", bbox_inches="tight", metadata={"Date": None})
print("wrote", OUT/"schema_wp.svg", OUT/"schema_hybrid.svg", OUT/"schema_hahnblock.svg")
