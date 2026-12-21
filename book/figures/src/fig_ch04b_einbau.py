"""Installation thermal bridge psi of a new window by its position in the wall (Notebook 130).

FEM of homesweethome.details.window_reveal for a 3-fold window (U_f 1.1,
U_g 0.6) in 30 cm vertically perforated brick with 14 cm ETICS, with and
without 3 cm insulation on the outer reveal; right axis: surcharge on U_w
of a 1.23 m x 1.48 m window.
"""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from _fenster import FENSTER
from homesweethome.assembly import Assembly, Layer
from homesweethome.details import window_reveal
from homesweethome.materials import default_db

db = default_db()
wand = Assembly([Layer(db["kalkputz"], 0.015), Layer(db["hlz_1400"], 0.30),
                 Layer(db["eps_035"], 0.14), Layer(db["kunstharzputz"], 0.005)])
w = FENSTER["heute: 3-fach, Kunststoff"]
umfang = 2*(w.width + w.height)
lagen = np.arange(0.04, 0.33, 0.02)
fig, ax = plt.subplots(figsize=(bs.FULL, 2.4))
ax.axvspan(1.5, 31.5, color="#E3A88A", alpha=0.35, lw=0)
ax.axvspan(31.5, 45.5, color="#F6E58D", alpha=0.6, lw=0)
for name, kw, col in [("Dämmung endet an der Laibung", {}, bs.BRICK),
                      ("3 cm Dämmung auf der Laibung", {"reveal_insulation": (db["eps_035"], 0.03)}, bs.BLUE)]:
    psi = [window_reveal(wand, position=x, U_f=1.1, U_g=0.6, h=0.01, **kw).psi for x in lagen]
    ax.plot(lagen*100, psi, "o-", ms=3, color=col, label=name)
    print(name, [round(p, 3) for p in psi])
ax.text(16.5, 0.42, "Mauerwerk", ha="center", fontsize=8)
ax.text(38.5, 0.42, "WDVS", ha="center", fontsize=8)
ax.set_xlim(0, 46)
ax.set_ylim(-0.05, 0.47)
ax.set_xlabel("Lage der Rahmeninnenkante ab Innenoberfläche [cm]")
ax.set_ylabel(r"$\psi_\mathrm{Einbau}$ [\si{\watt\per\metre\per\kelvin}]")
sec = ax.secondary_yaxis("right", functions=(lambda p: p*umfang/w.A_w, lambda d: d*w.A_w/umfang))
sec.set_ylabel(r"Zuschlag auf $U_w$")
ax.legend(loc="upper center", fontsize=7, bbox_to_anchor=(0.5, 0.88))
bs.comma_axes(ax)
fig.tight_layout()
bs.save(fig, "ch04b_einbau")
