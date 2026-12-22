"""Flow of balanced circuits against the least flow of a heat pump, and the storey of the unit (Chapter 11)."""
import matplotlib.pyplot as plt
import numpy as np

import bookstyle as bs
from homesweethome.building import example
from homesweethome.hvac import heat_pump_balance
from homesweethome.hvac.placement import floor_levels
from homesweethome.planning import default_measures, make_planner

old = example("siedlungshaus_1928")
planner, _ = make_planner(old, default_measures(old))
new, radiators, _ = planner.state_building(list(planner.measures))
base = heat_pump_balance(new, "OG", power=4.5, radiators=radiators)

fig, axs = plt.subplots(1, 2, figsize=(bs.FULL, 2.4), layout="constrained")
ax = axs[0]
tv = np.linspace(base.theta_v, 58, 25)
q = [1000*heat_pump_balance(new, "OG", theta_v=t, power=4.5, radiators=radiators).flow_circuits for t in tv]
ax.plot(tv, q, color="C0", lw=1.6)
ax.axhline(1000*base.flow_min, color="C1", ls="--", lw=1.2)
ax.text(58, 1000*base.flow_min + 14, "Mindestvolumenstrom", ha="right", color="C1", fontsize=8)
ax.set_ylim(0, 620)
ax.set_xticks(range(45, 60, 5))
ax.set_xlabel("Vorlauf am kältesten Tag [°C]")
ax.set_ylabel("Volumenstrom [l/h]")
ax = axs[1]
names = {"KG": "Keller", "EG": "Erdgeschoss", "OG": "Obergeschoss", "DG": "Dachgeschoss"}
floors = list(floor_levels(old))
y = np.arange(len(floors))
for k, (label, b, kw, rad) in enumerate([("unsaniert", old, 15.0, None), ("saniert", new, 4.5, radiators)]):
    h = [heat_pump_balance(b, f, power=kw, radiators=rad).balance.head["Heizkörper"] for f in floors]
    ax.barh(y + 0.19 - 0.38*k, h, 0.36, color=f"C{1 - k}", label=label)
ax.set_yticks(y, [names[f] for f in floors])
ax.set_xlabel("Förderhöhe der Heizkörper [m]")
ax.set_xlim(0, 6)
ax.set_xticks(range(7))
ax.legend(fontsize=8, loc="center right")
bs.save(fig, "ch11_geschoss")
