"""Window pane temperature and heating-season balance by orientation (Notebook 130).

Left: inner surface temperature in the middle of the pane,
theta_si = theta_i - U_g R_si (theta_i - theta_e), against the dew point of
room air at 20 degC and 50 %. Right: loss U_w (sum of theta_i - theta_e) and
gain F_W g_w (sum of I) per m2 of window over the heating hours (days below
15 degC) of the synthetic year, by orientation.
"""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from _fenster import FENSTER
from homesweethome.climate import synthetic_year
from homesweethome.moisture import dew_point_from_rh
from homesweethome.windows import GLAZINGS

fig, (a1, a2) = plt.subplots(1, 2, figsize=(bs.FULL, 2.45), gridspec_kw={"width_ratios": [1, 1.25]})
te = np.linspace(-15, 10, 100)
for key, col, lab in [("einfach", bs.GREY, "Einfachglas"), ("zweifach_luft", bs.ORANGE, "Isolierglas 1985"),
                      ("zweifach", bs.GREEN, "2-fach WSG"), ("dreifach", bs.BLUE, "3-fach WSG")]:
    a1.plot(te, 20 - GLAZINGS[key].U_g*0.13*(20 - te), color=col, label=lab)
td = dew_point_from_rh(20, 0.5)
a1.axhline(td, color="k", ls="--", lw=0.8)
a1.text(9.5, td - 1.6, "Taupunkt (20\\,\\textdegree C, 50\\,\\%)", ha="right", fontsize=7)
a1.set_xlabel(r"Außentemperatur [\textdegree C]")
a1.set_ylabel(r"Scheibe innen [\textdegree C]")
a1.set_ylim(-2, 20)
a1.legend(loc="lower right", fontsize=6.5, ncol=2, columnspacing=0.8, handlelength=1.2)
bs.comma_axes(a1)

klima = synthetic_year(latitude=51, longitude=10)
heiz = np.repeat(klima.daily_mean_temperature() < 15, 24)[:len(klima.theta_e)]
G = np.sum(20 - klima.theta_e[heiz])/1000
I = {r: klima.on_surface(90, az)[heiz].sum()/1000 for r, az in [("N", 0), ("O", 90), ("S", 180), ("W", 270)]}
keys = ["1965: Einfachglas, Holz", "2000: 2-fach WSG, Kunststoff", "heute: 3-fach, Kunststoff"]
cols = [bs.GREY, bs.GREEN, bs.BLUE]
x = np.arange(4)
wbar = 0.26
for k, (key, col) in enumerate(zip(keys, cols)):
    w = FENSTER[key]
    gain = np.array([0.9*w.g_w*I[r] for r in I])
    loss = w.U_w*G
    a2.bar(x + (k - 1)*wbar, gain - loss, wbar*0.92, color=col, label=key.replace(", Kunststoff", "").replace(", Holz", ""))
a2.axhline(0, color="k", lw=0.6)
bs.comma_axes(a2)
a2.set_xticks(x)
a2.set_xticklabels(["Nord", "Ost", "Süd", "West"])
a2.set_ylabel(r"Gewinn $-$ Verlust [kWh/(m$^2$\,a)]")
a2.set_ylim(-320, 130)
a2.set_xlim(-0.5, 5.3)
a2.legend(loc="lower right", fontsize=6.5, handlelength=1.2)
fig.tight_layout()
bs.save(fig, "ch04b_bilanz")
for key in FENSTER:
    w = FENSTER[key]
    print(key, round(w.U_w*G), {r: round(0.9*w.g_w*v) for r, v in I.items()})
