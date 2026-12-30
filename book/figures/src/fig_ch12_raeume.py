"""CO2 in the parents' bedroom: over the day and over the airtightness (Chapter 12)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome import room_ventilation as rv
from homesweethome.building import example

haus = example("einfamilienhaus_1965")
ways = [("fugen", "niemand lüftet", bs.BRICK, "-"), ("stoss", "Stoßlüften", bs.BRICK, "--"), ("abluft", "Abluftanlage", bs.BLUE, ":"),
        ("einzel", "Einzelgeräte", bs.BLUE, "--"), ("zentral", "zentrale Anlage", bs.BLUE, "-")]
n50 = np.linspace(0.6, 8.0, 25)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(bs.FULL, 2.7), sharey=True)
for key, label, color, ls in ways:
    d = rv.simulate_day(haus, key, persons=4, n50=1.5)
    a1.plot(rv.HOURS, d.co2[:, d.names.index("Eltern")], color=color, ls=ls, label=label)
    a2.plot(n50, [rv.simulate_day(haus, key, persons=4, n50=n).night_co2("Eltern") for n in n50], color=color, ls=ls)
    print(label, round(d.night_co2("Eltern")))
for a in (a1, a2):
    a.axhline(1000, color="0.3", lw=0.7)
a1.set_xlim(0, 24)
a1.set_ylim(0, 3000)
a1.set_xticks(range(0, 25, 6))
a1.set_xlabel("Uhrzeit")
a1.set_ylabel(r"CO$_2$ [ppm]")
a2.set_xlabel(r"Luftdichtheit $n_{50}$ [1/h]")
fig.legend(*a1.get_legend_handles_labels(), loc="upper center", ncol=5, fontsize=7, frameon=False, columnspacing=1.2, handlelength=1.8)
fig.tight_layout(rect=(0, 0, 1, 0.93))
bs.save(fig, "ch12_raeume")
