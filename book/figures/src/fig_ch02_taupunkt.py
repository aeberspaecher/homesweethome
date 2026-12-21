"""Why cold surfaces get wet (Chapter 2): room air cooled at constant vapour
pressure, and surface temperatures against U for the mould criterion."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.moisture import (absolute_humidity, dew_point, mould_surface_temperature,
                                    vapour_pressure)

TI, PHI, TE = 20.0, 0.5, -5.0
deg = r"\textdegree{}C"
p = vapour_pressure(TI, PHI)
t_d = dew_point(p)
t_m = mould_surface_temperature(TI, PHI)


def theta_si(U, Rsi, Rse=0.04):
    """Inner surface temperature of a component with U (standard Rsi 0.13), at Rsi."""
    R = 1/U - 0.17 + Rsi + Rse
    return TI - (TI - TE)*Rsi/R


fig, axes = plt.subplots(1, 2, figsize=(bs.FULL, 2.7), gridspec_kw={"width_ratios": [1.2, 1]})
ax = axes[0]
t = np.linspace(-6, 25, 200)
for phi, ls, lab, xl in [(1.0, "-", r"$100\,\%$", 21.0), (0.8, "--", r"$80\,\%$", 24.8),
                        (0.5, ":", r"$50\,\%$", 24.5)]:
    ax.plot(t, 1000*absolute_humidity(t, phi), color=bs.BLUE, ls=ls, lw=1.0)
    ax.text(xl, 1000*absolute_humidity(xl, phi), lab, fontsize=7, color=bs.BLUE, ha="right",
            va="bottom")
ax.fill_between(t, 1000*absolute_humidity(t, 0.8), 1000*absolute_humidity(t, 1.0), color=bs.YELLOW,
                alpha=0.18, lw=0)
ax.fill_between(t, 1000*absolute_humidity(t, 1.0), 30, color=bs.SKY, alpha=0.18, lw=0)
tl = np.linspace(-6, TI, 100)
rho = 1000*np.minimum(p, vapour_pressure(tl, 1.0))/(461.5*(tl + 273.15))
ax.plot(tl, rho, color=bs.BRICK, lw=1.4)
ax.plot([TI], [1000*absolute_humidity(TI, PHI)], "o", color=bs.BRICK, ms=4)
ax.annotate(r"Raumluft", (TI, 1000*absolute_humidity(TI, PHI)), (21.0, 5.2), fontsize=8,
            arrowprops=dict(arrowstyle="-", lw=0.5, color=bs.GREY))
flaechen = [  # label, surface temperature, label offset
    (r"Altbauwand", theta_si(1.38, 0.13), (2.0, 7.0)),
    (r"Ecke, M\"obel", theta_si(1.38, 0.25), (-2.0, 4.6)),
    (r"hinter Schrank", theta_si(1.38, 1.0), (0.5, 5.5)),
    (r"Einfachglas", theta_si(5.8, 0.13), (-1.5, 4.5)),
]
for name, ts, (dx, dy) in flaechen:
    y = 1000*min(p, vapour_pressure(ts, 1.0))/(461.5*(ts + 273.15))
    ax.plot([ts], [y], "o", ms=3, color="k")
    ax.annotate(rf"{name} {ts:.1f}\,{deg}".replace(".", ","), (ts, y), (ts + dx, y + dy),
                fontsize=7, ha="center", arrowprops=dict(arrowstyle="-", lw=0.5, color=bs.GREY))
ax.text(-5.0, 19.5, r"Tauwasser", fontsize=8, color=bs.BLUE)
ax.text(10.6, 1.5, r"Schimmel ab $80\,\%$" + "\n" + rf"($\le {t_m:.1f}$\,{deg})".replace(".", "{,}"),
        fontsize=7, color=bs.YELLOW)
ax.set_xlim(-6, 25)
ax.set_ylim(0, 22)
ax.set_xlabel(rf"Temperatur [{deg}]")
ax.set_ylabel(r"Wasser in der Luft [g/m$^3$]")
ax.set_title(r"(a) Raumluft k\"uhlt an der Wand ab")
bs.comma_axes(ax)

ax = axes[1]
U = np.linspace(0.1, 3.0, 200)
ax.plot(U, theta_si(U, 0.13), color=bs.BLUE, label=r"freie Wand, $R_\mathrm{si} = 0{,}13$")
ax.plot(U, theta_si(U, 0.25), color=bs.ORANGE, label=r"Ecke, M\"obel, $R_\mathrm{si} = 0{,}25$")
ax.axhline(t_m, color=bs.YELLOW, lw=0.8, ls="--")
ax.axhline(t_d, color=bs.SKY, lw=0.8, ls="--")
ax.text(0.15, t_m - 1.4, r"Schimmelgrenze", fontsize=7, color=bs.YELLOW)
ax.text(0.15, t_d - 1.4, r"Taupunkt", fontsize=7, color=bs.SKY)
ax.axvline(1.2, color=bs.GREY, lw=0.5)
ax.text(1.25, 19.2, r"$U = 1{,}2$", fontsize=7, color=bs.GREY)
ax.set_xlim(0, 3)
ax.set_ylim(0, 20.5)
ax.set_xlabel(r"$U$ [W/(m$^2$\,K)]")
ax.set_ylabel(rf"$\theta_\mathrm{{si}}$ bei ${TE:g}$\,{deg} au{{\ss}}en [{deg}]")
ax.legend(loc="lower left", fontsize=7)
ax.set_title(r"(b) Oberfl\"ache innen")
bs.comma_axes(ax)
fig.tight_layout()
bs.save(fig, "ch02_taupunkt")
print("t_d", t_d, "t_m", t_m, [(n, round(ts, 1)) for n, ts, _ in flaechen])
