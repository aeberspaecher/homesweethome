"""Pitched roof with plasterboard on battens and tiles; humidity at the vapour barrier (Chapter 1)."""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Circle

import bookstyle as bs
from homesweethome.assembly import Assembly, Layer
from homesweethome.glaser import lining_check
from homesweethome.materials import default_db
from homesweethome.plotting import plot_assembly

db = default_db()
wood, wool = db["nadelholz"], db["mineralwolle_035"]
board, barrier = Layer(db["gipskarton"], 0.0125), Layer(db["dampfbremse_var"], 0.0002)
tiles = [Layer.framed(0.03, wood, None, 0.05, 0.70), Layer.framed(0.03, wood, None, 0.05, 0.34, grid="B"),
         Layer(db["dachziegel"], 0.015)]
thick = [Layer.framed(0.20, wood, wool, 0.08, 0.70), Layer(db["holzfaser_040"], 0.06)]
thin = [Layer.framed(0.14, wood, wool, 0.08, 0.70), Layer(db["unterdeckbahn"], 0.0005)]


def roof(battens, core):
    return Assembly([board, battens, barrier, *core], heat_flow="up", outside="ventilated", cladding=tiles)


fig, (a1, a2) = plt.subplots(1, 2, figsize=(bs.FULL, 2.3), gridspec_kw={"width_ratios": [1.35, 1]})
plot_assembly(a1, roof(Layer.framed(0.03, wood, None, 0.05, 0.40, grid="B"), thick), legend=False,
              title=False, dimensions=False)
for item in [p for p in a1.patches if isinstance(p, Circle)] + [t for t in a1.texts if t.get_text().isdigit()]:
    item.remove()                       # without the legend the layer numbers mean nothing
a1.set_anchor("C")
a1.set_title("(a)", loc="left")
d = np.linspace(0.02, 0.12, 21)
for core, col, label in [(thin, bs.BRICK, "14 cm"), (thick, bs.BLUE, "20 + 6 cm")]:
    phi = [100*lining_check(roof(Layer.framed(x, wood, wool, 0.06, 0.40, grid="B"), core))["phi"] for x in d]
    a2.plot(100*d, phi, color=col)
    k = 13
    a2.text(100*d[k] + 0.4, phi[k] - 5, label, color=col, ha="left", va="center")
for y in (80, 100):
    a2.axhline(y, color="0.5", lw=0.6, ls="--")
a2.set_xlabel(r"gedämmte Lattung [cm]")
a2.set_ylabel(r"$\varphi$ [\%]")
a2.set_title("(b)", loc="left")
bs.comma_axes(a2)
fig.tight_layout()
bs.save(fig, "ch01_battens")
