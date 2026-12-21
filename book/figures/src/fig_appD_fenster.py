"""Windows as heaters: solar gain minus heat loss over the heating season
by orientation and glazing (Appendix D, Notebook 002)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.climate import synthetic_year

klima = synthetic_year(latitude=51, longitude=10)
heiz = klima.theta_e < 15.0
gt = (20.0 - klima.theta_e[heiz]).sum()/1000  # kKh
F_GLAS, F_S = 0.7, 0.9  # glass share of the window, shading
richtungen = [("Nord", 0), ("Ost", 90), ("S\\\"ud", 180), ("West", 270)]
sonne = {n: klima.on_surface(90, az)[heiz].sum()/1000 for n, az in richtungen}  # kWh/m2
fenster = [  # label, U_w, g
    ("Einfachglas", 5.0, 0.85),
    ("Isolierglas (1970er)", 2.8, 0.75),
    (r"Zweifach-W\"armeschutz", 1.3, 0.60),
    ("Dreifach", 0.8, 0.50),
]
farben = [bs.GREY, bs.YELLOW, bs.SKY, bs.BLUE]
fig, ax = plt.subplots(figsize=(bs.FULL, 2.5))
x = np.arange(len(richtungen))
w = 0.2
for k, ((name, U, g), c) in enumerate(zip(fenster, farben)):
    bilanz = [g*F_GLAS*F_S*sonne[n] - U*gt for n, _ in richtungen]
    ax.bar(x + (k - 1.5)*w, bilanz, width=0.9*w, color=c, label=rf"{name}, $U_w = {U:g}$".replace(".", "{,}"))
    print(name, [round(b) for b in bilanz])
ax.axhline(0, color="k", lw=0.6)
ax.set_xticks(x, [n for n, _ in richtungen])
ax.tick_params(axis="x", length=0)
ax.set_ylabel(r"Gewinn $-$ Verlust [kWh/(m$^2$\,a)]")
ax.text(3.45, 100, r"Gewinn", ha="right", fontsize=8, color=bs.GREEN)
ax.text(3.45, -10, r"Verlust", ha="right", va="top", fontsize=8, color=bs.BRICK)
ax.yaxis.grid(True, lw=0.3, alpha=0.5)
ax.legend(loc="lower right", ncol=2, fontsize=7)
ax.set_ylim(-500, 130)
fig.tight_layout()
bs.save(fig, "appD_fenster")
print("Gt", gt, sonne)
