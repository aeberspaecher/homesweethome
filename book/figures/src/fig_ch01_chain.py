"""The existing wall of example 1.1 as a chain of resistances (Chapter 1)."""
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome import circuits
from homesweethome.assembly import Assembly, Layer
from homesweethome.materials import default_db

bs.schematic_style()
db = default_db()
wand = Assembly([Layer(db["kalkputz"], 0.015), Layer(db["vollziegel"], 0.365),
                 Layer(db["kalkzementputz"], 0.02)])
fig, ax = plt.subplots(figsize=(bs.FULL, 1.55))
circuits.plot_resistance_chain(ax, wand, theta_i=20, theta_e=-5)
ax.set_title("")
import re
subs = {"R_si": r"$R_\mathrm{si}$", "R_se": r"$R_\mathrm{se}$",
        "θ_i": r"$\theta_\mathrm{i}$", "θ_e": r"$\theta_\mathrm{e}$"}
for t in ax.texts:
    txt = t.get_text()
    for a, b in subs.items():
        txt = txt.replace(a, b)
    txt = re.sub(r"(?<=\d)\.(?=\d)", ",", txt).replace("-", "−")
    t.set_text(txt)
    t.set_fontsize(min(t.get_fontsize(), 8))
bs.save(fig, "ch01_chain")
