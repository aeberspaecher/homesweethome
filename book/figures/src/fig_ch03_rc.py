"""The reduced RC element (order 3) of a sand-lime wall with ETICS (Chapter 3)."""
import re
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome import circuits
from homesweethome import transient as tr
from homesweethome.assembly import Assembly, Layer
from homesweethome.materials import default_db

bs.schematic_style()
db = default_db()
wand = Assembly([Layer(db["gipsputz"], 0.015), Layer(db["ks_1800"], 0.175),
                 Layer(db["eps_035"], 0.16), Layer(db["kunstharzputz"], 0.005)])
el = tr.reduce(wand, order=3)
fig, ax = plt.subplots(figsize=(bs.FULL, 1.7))
circuits.plot_rc_element(ax, el, title="")
for t in ax.texts:
    txt = t.get_text()
    txt = re.sub(r"\b([RC])(\d)\b", r"$\1_{\2}$", txt).replace("θ_i", r"$\theta_\mathrm{i}$")
    txt = txt.replace("θ_e", r"$\theta_\mathrm{e}$")
    t.set_text(re.sub(r"(?<=\d)\.(?=\d)", ",", txt))
    t.set_fontsize(min(t.get_fontsize(), 8))
print("R", el.R, "C", el.C)
bs.save(fig, "ch03_rc")
