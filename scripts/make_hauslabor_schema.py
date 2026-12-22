"""Draw the hydraulic schematics of the Hauslabor page.

Example systems, not the user's house, pipes coloured by water temperature, written to
docs/_extra/hauslabor/:

- schema_wp.svg, for the heat pump tool: a heat pump that feeds two radiators and a
  floor heating directly.
- schema_hybrid.svg, for the comparison of heatings: a small heat pump preheats the return,
  the gas boiler heats up the rest (the system of notebook 440 (Heizungen im Vergleich)).
- schema_hahnblock.svg, for the help: a radiator on a one-pipe valve block whose bypass
  feeds the radiators of the storey above.
- schema_warmwasser.svg, for the hot water tool: storage tank, supply to the taps and
  circulation return with its pump.
- schema_speicher.svg, for the comparison of heat pumps: buffer for heating water in the return and hot
  water tank for drinking water, during heating operation.

::

    python scripts/make_hauslabor_schema.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from homesweethome.hvac import Emitter, HydraulicNetwork, Pipe, Pump, Source, Valve
from homesweethome.hvac.schematic import _tank, _valve, draw_network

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

# hot water circulation without a draw: the heat losses of the pipes sit in hidden branches of no
# length, so that the water cools down along the loop from 60 to about 55 degC
net = HydraulicNetwork("Zirkulation")
net.add_branch("Speicher", "R", "V", Pipe(1, 0.016), source=Source(60.0, name="Speicher"))
way = [("V", 1, 0.016), ("1", 5, 0.016), ("2", 7, 0.016), ("3", 7, 0.013), ("4", 5, 0.013)]
losses = {"1": 60.0, "2": 60.0, "3": 50.0, "4": 50.0}
for (a, length, d), (b, *_) in zip(way, way[1:], strict=False):
    net.add_branch(f"Rohr {b}", a if a == "V" else a + "b", b, Pipe(length, d))
    net.add_branch(f"Verlust {b}", b, b + "b", Pipe(0.1, 0.016),
                   emitter=Emitter.from_design(losses[b], 59, 57, name="Verlust"))
net.add_branch("Zirkulationspumpe", "4b", "R", Pipe(3, 0.013), Pump(H0=1, Q0=0.5, mode="flow", setting=0.040))
xy = {"V": (0, 6), "R": (0, 0), "1": (6, 6), "2": (13, 6), "3": (13, 3.2), "4": (6, 3.2)}
layout = {"nodes": {**xy, **{k + "b": xy[k] for k in losses}}, "hide": [f"Verlust {k}" for k in losses],
          "paths": {"Zirkulationspumpe": [(6, 0)]}, "symbol_at": {"Speicher": 0.5, "Zirkulationspumpe": 0.7}}
fig, ax = plt.subplots(figsize=(8.4, 5.2))
res = net.solve()
sm = draw_network(ax, net, layout, res, labels=False, tlim=(48, 61), size=1.0)
ax.text(-1.4, 3.0, f"Austritt {res.theta['V']:.0f} °C\nRücklauf {res.theta['R']:.0f} °C", ha="right", va="center", fontsize=11)
ax.text(3.2, -0.9, "Zirkulationspumpe, 40 l/h", ha="center", va="top", fontsize=11)
for x, name in ((6, "Küche"), (13, "Bad")):              # taps on short branches, no draw at the moment
    ax.plot([x, x, x + 1.3, x + 1.3], [6, 7.6, 7.6, 7.1], color="#888888", lw=2.2, solid_capstyle="round")
    ax.plot([x - 0.35, x + 0.35], [8.0, 8.0], color="k", lw=2)
    ax.plot([x, x], [7.6, 8.0], color="k", lw=2)
    ax.text(x + 0.6, 8.3, name, ha="center", va="bottom", fontsize=12, fontweight="bold")
ax.annotate("Kaltwasser", (0, 0), (-4.6, 0), ha="center", va="center", fontsize=11,
            arrowprops={"arrowstyle": "-|>", "lw": 1.8, "color": "#1F4E79"})
ax.text(9.5, 6.25, "Warmwasser", ha="center", va="bottom", fontsize=11)
ax.text(9.5, 2.95, "Zirkulation", ha="center", va="top", fontsize=11)
ax.set_xlim(-6, 15)
ax.set_ylim(-2.2, 9.4)
fig.colorbar(sm, ax=ax, orientation="horizontal", shrink=0.5, pad=0.04, aspect=30, label="Wassertemperatur [°C]")
fig.savefig(OUT/"schema_warmwasser.svg", bbox_inches="tight", metadata={"Date": None})
# heating operation: the diverter valve sends no water through the coil of the hot water tank
net = HydraulicNetwork("Wärmepumpe mit zwei Speichern")
net.add_branch("Wärmepumpe", "R", "V", Pipe(8, 0.026, zeta=8),
               Pump(H0=7, Q0=3.0, mode="constant", setting=3.0), source=Source(45.0, name="Wärmepumpe"))
net.add_branch("Zum Heizkreis", "V", "VH", Pipe(3, 0.026))
net.add_branch("Pufferspeicher", "RH", "R", Pipe(3, 0.026, zeta=2))
nodes = {"V": (5, 8), "R": (5, 0), "VH": (9.5, 8), "RH": (13, 0)}
for k, (name, phi) in enumerate([("Wohnen", 1500), ("Bad", 700), ("Schlafen", 900)], start=1):
    net.add_branch(name, f"V{k}", f"R{k}", Valve(0.4), emitter=Emitter.from_design(phi, 45, 38, name=name))
    net.add_branch(f"VL{k}", "VH" if k == 1 else f"V{k-1}", f"V{k}", Pipe(5, 0.020))
    net.add_branch(f"RL{k}", f"R{k}", "RH" if k == 1 else f"R{k-1}", Pipe(5, 0.020))
    nodes[f"V{k}"], nodes[f"R{k}"] = (9 + 5.5*k, 8), (9 + 5.5*k, 0)
layout = {"nodes": nodes, "paths": {"Wärmepumpe": [(0, 0), (0, 8)]}, "symbol_at": {"Pufferspeicher": 0.42}}
fig, ax = plt.subplots(figsize=(10, 5.4))
sm = draw_network(ax, net, layout, net.solve(), size=1.15, fontsize=8)
ax.plot([5, 5], [0, 8], color="#BBBBBB", lw=2.2, zorder=1)
_tank(ax, (5, 4.8), 1.15, "Warmwasserspeicher", drinking=True)
ax.text(5, 8.6, "Umschaltventil", ha="center", va="bottom", fontsize=8.5)
_valve(ax, np.array([5.0, 8.0]), np.array([1.0, 0.0]), 0.9, third=True)
fig.colorbar(sm, ax=ax, orientation="horizontal", shrink=0.5, pad=0.08, aspect=30, label="Wassertemperatur [°C]")
fig.savefig(OUT/"schema_speicher.svg", bbox_inches="tight", metadata={"Date": None})
print("wrote", *(OUT/f"schema_{n}.svg" for n in ("wp", "hybrid", "hahnblock", "warmwasser", "speicher")))
