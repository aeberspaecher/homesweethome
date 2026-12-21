"""Sun paths over the year and the warming climate (Chapter 13).

Left: sun elevation over azimuth at 51 degN, 10 degE on 21 December,
21 March and 21 June (homesweethome.climate.solar_position), with the
facade directions and full hours marked. Right: duration curve of the
outdoor temperature of the synthetic year today and with a 1.5 K warmer
annual mean (homesweethome.climate.synthetic_year).
"""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.climate import solar_position, synthetic_year

fig, (a1, a2) = plt.subplots(1, 2, figsize=(bs.FULL, 2.5), gridspec_kw={"width_ratios": [1.25, 1]})
for (name, day), col in zip([("21. Juni", 171), ("21. März", 79), ("21. Dezember", 354)],
                            [bs.ORANGE, bs.GREEN, bs.BLUE]):
    h = day*24 + np.linspace(0, 24, 24*60, endpoint=False)
    el, az = solar_position(h, 51.0, 10.0)
    up = el > 0
    a1.plot(az[up], el[up], color=col, label=name)
    hh = day*24 + np.arange(24) + 0.0
    e2, a2_ = solar_position(hh, 51.0, 10.0)
    a1.plot(a2_[e2 > 0], e2[e2 > 0], "o", ms=2, color=col)
    noon = np.argmax(el)
    a1.text(az[noon], el[noon] + 2.5, f"{el[noon]:.0f}\\textdegree", ha="center", fontsize=7, color=col)
for az, lab in [(90, "Ost"), (180, "Süd"), (270, "West")]:
    a1.axvline(az, color=bs.GREY, ls=":", lw=0.7)
    a1.text(az, 71, lab, ha="center", fontsize=7, color=bs.GREY)
a1.set_xlim(40, 320)
a1.set_ylim(0, 76)
a1.set_xticks([60, 90, 120, 150, 180, 210, 240, 270, 300])
a1.set_xlabel(r"Azimut [\textdegree]")
a1.set_ylabel(r"Sonnenhöhe [\textdegree]")
a1.legend(loc="upper left", fontsize=7, bbox_to_anchor=(0, 0.92))
a1.set_title(r"Sonnenbahnen bei 51\textdegree{} Nord (Punkte: volle Stunden MEZ)")

for tm, col, lab in [(9.5, bs.BLUE, "heute"), (11.0, bs.BRICK, r"$+1{,}5$\,K im Mittel")]:
    k = synthetic_year(theta_mean=tm)
    t = np.sort(k.theta_e)[::-1]
    a2.plot(np.arange(8760), t, color=col, label=f"{lab}: {(k.theta_e > 25).sum()} h über 25\\,\\textdegree C")
a2.axhline(25, color=bs.GREY, ls=":", lw=0.7)
a2.axhline(15, color=bs.GREY, ls=":", lw=0.7)
a2.text(8600, 15.6, "Heizgrenze", ha="right", fontsize=7, color=bs.GREY)
a2.set_xlim(0, 8760)
a2.set_xticks([0, 2000, 4000, 6000, 8000])
a2.set_xlabel("Stunden im Jahr, nach Temperatur sortiert")
a2.set_ylabel(r"Außentemperatur [\textdegree C]")
a2.legend(loc="lower left", fontsize=7)
a2.set_title("Jahresdauerlinie")
bs.comma_axes(a1, a2)
fig.tight_layout()
bs.save(fig, "ch13_sonnenbahn")
