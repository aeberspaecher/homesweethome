"""Grey emissions of insulation and their payback (Appendix D, Notebook 002):
old brick wall, insulation layer of growing thickness, gas boiler."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.assembly import Assembly, Layer
from homesweethome.embodied import carbon_payback, layer_emission
from homesweethome.materials import default_db

db = default_db()
alt = [Layer(db["kalkputz"], 0.015), Layer(db["hlz_1400"], 0.30), Layer(db["kalkzementputz"], 0.020)]
U0 = Assembly(alt).U
cm = np.arange(1, 41)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(bs.FULL, 2.4))
for key, label, col in [("eps_035", "EPS", bs.ORANGE), ("mineralwolle_035", "Mineralwolle", bs.YELLOW),
                        ("holzfaser_040", "Holzfaser", bs.GREEN)]:
    U = np.array([Assembly(alt + [Layer(db[key], c/100)]).U for c in cm])
    E = np.array([layer_emission(db[key], c/100) for c in cm])
    ganz = np.array([carbon_payback(e, U0, u) for e, u in zip(E, U)])
    U_prev = np.r_[U0, U[:-1]]
    dE = layer_emission(db[key], 0.01)
    letzter = np.array([carbon_payback(dE, up, u) for up, u in zip(U_prev, U)])
    a1.plot(cm, 12*ganz, color=col, label=label)
    a2.plot(cm, letzter, color=col, label=label)
    print(label, "16 cm:", round(12*ganz[15], 1), "Monate; 16. cm:", round(letzter[15], 2), "a; 40. cm:", round(letzter[-1], 1), "a")
a1.set_xlabel(r"D\"ammdicke [cm]")
a1.set_ylabel(r"CO$_2$ zur\"uck nach [Monaten]")
a1.set_xlim(0, 40)
a1.set_ylim(0, None)
a1.legend(fontsize=7)
a1.set_title(r"(a) ganze Schicht")
a2.set_xlabel(r"Zentimeter Nr.")
a2.set_ylabel(r"CO$_2$ zur\"uck nach [Jahren]")
a2.set_xlim(0, 40)
a2.set_ylim(0, None)
a2.set_title(r"(b) jeder weitere Zentimeter")
bs.comma_axes(a1, a2)
fig.tight_layout()
bs.save(fig, "appD_graue")
