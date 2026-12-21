"""Power scale of a house: 'Watt im Haus' (Appendix D, Notebook 002)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.building import example, from_dict
from homesweethome.heatload import heat_load
from homesweethome.climate import synthetic_year
from homesweethome.typology import quick_house
from homesweethome.hvac.heat_pump import HeatPump
from homesweethome.constants import MET, CP_WATER

haus = example()
last = heat_load(haus)
klima = synthetic_year(latitude=51, longitude=10)
heizzeit = klima.theta_e < 15.0
dT = 20.0 - haus.location.theta_e
H = last.phi_HL/dT
januar = klima.month() == 1
sonne = (0.5*0.7*klima.on_surface(90, 180)[januar]).max()
wp = HeatPump(phi_nominal=last.phi_HL)
neubau = heat_load(from_dict(quick_house(2005, 10.0, 10.0)))
deg = r"\textdegree{}C"
watt = [  # label, W, computed by the library?
    (rf"Duschen, 8\,l/min, 38\,{deg}", 8/60*CP_WATER*28, True),
    (rf"Heizlast Beispielhaus bei $-12$\,{deg}", last.phi_HL, True),
    ("Heizlast im Mittel der Heizzeit", H*(20 - klima.theta_e[heizzeit].mean()), True),
    (rf"Heizlast Haus von 2005 bei $-12$\,{deg}", neubau.phi_HL, True),
    (rf"W\"armepumpe, Strom bei $-12$\,{deg}, 55\,{deg}", last.phi_HL/wp.cop(55, -12), True),
    ("Wasserkocher", 2000, False),
    (rf"L\"uftung Beispielhaus bei $-12$\,{deg}", last.phi_V, True),
    (r"Sonne durch 1\,m$^2$ S\"udfenster, Januar", sonne, True),
    (r"1\,m$^2$ Einfachfenster bei $-12$\," + deg, 5.0*dT, True),
    ("Mensch in Ruhe", MET*1.8, True),
    (r"Alte Umw\"alzpumpe, ungeregelt", 80, False),
    ("Kerze", 80, False),
    (r"1\,m$^2$ Altbauwand ($U = 1{,}4$)", 1.4*dT, True),
    (r"1\,m$^2$ Dreifachfenster", 0.7*dT, True),
    (r"K\"uhlschrank im Jahresmittel", 150/8.76, False),
    ("Internet-Router", 10, False),
    ("LED-Lampe", 8, False),
    (r"1\,m$^2$ ged\"ammte Wand ($U = 0{,}2$)", 0.2*dT, True),
    ("Hocheffizienzpumpe", 6, False),
]
watt.sort(key=lambda w: -w[1])
fig, ax = plt.subplots(figsize=(bs.FULL, 3.6))
y = np.arange(len(watt))
ax.barh(y, [w for _, w, _ in watt], height=0.7,
        color=[bs.BLUE if b else "#B0B0B0" for _, _, b in watt])
for k, (_, w, _) in enumerate(watt):
    ax.text(w*1.12, k, r"\num{%d}" % round(w), va="center", fontsize=7)
ax.set_yticks(y, [n for n, _, _ in watt], fontsize=7)
ax.invert_yaxis()
ax.tick_params(axis="y", length=0)
ax.set_xscale("log")
ax.set_xlim(3, 1e5)
ax.set_xlabel(r"Leistung [W]")
ax.xaxis.grid(True, which="major", lw=0.3, alpha=0.5)
fig.tight_layout()
bs.save(fig, "appD_watt")
