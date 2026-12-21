"""Airtightness: blower door test, stack pressure and a bedroom night (Chapter 12).

Left: synthetic blower door measurements of the example house before and
after renovation, fitted with homesweethome.airtightness.fit_blower_door
(as in Notebook 320). Middle: stack pressure over the height of a two-storey
house. Right: CO2 in a bedroom of 35 m3 with two sleeping people from a
mass balance V dc/dt = G - Vdot (c - c_e) for three outdoor air flows.
"""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome import airtightness as at
from homesweethome.constants import CO2_OUTDOOR

fig, axs = plt.subplots(1, 3, figsize=(bs.FULL, 2.35))

# --- blower door ---------------------------------------------------------------
ax = axs[0]
rng = np.random.default_rng(320)
V = 320.0
dp = np.arange(10.0, 71.0, 10.0)
for (name, n50, n), col in zip([("Bestand", 5.5, 0.64), ("saniert", 1.4, 0.66)], [bs.BRICK, bs.BLUE]):
    Q = n50*V/50**n*dp**n*(1 + 0.03*rng.standard_normal(dp.size))
    r = at.fit_blower_door(dp, Q, V)
    p = np.linspace(8, 80, 50)
    ax.loglog(dp, Q, "o", ms=3, mfc="none", color=col)
    ax.loglog(p, r.flow(p), color=col, lw=1,
              label=f"{name}: $n_{{50}} = {r.n50:.1f}$".replace(".", "{,}") + r"\,\si{\per\hour}")
ax.axvline(50, color=bs.GREY, ls=":", lw=0.8)
ax.set_xlabel(r"$\Delta p$ [\si{\pascal}]")
ax.set_ylabel(r"Volumenstrom [\si{\cubic\metre\per\hour}]")
ax.set_xticks([10, 20, 50])
ax.set_xticklabels(["10", "20", "50"])
ax.set_yticks([200, 500, 1000, 2000])
ax.set_yticklabels(["200", "500", "1000", "2000"])
ax.minorticks_off()
ax.set_ylim(120, 6500)
ax.legend(loc="upper left", fontsize=7, handlelength=1.2)
ax.set_title("Blower-Door-Test")

# --- stack pressure ------------------------------------------------------------
ax = axs[1]
h = np.linspace(0, 5.5, 50)
for te, col in zip([-10, 0, 10], [bs.BLUE, bs.SKY, bs.YELLOW]):
    ax.plot(at.stack_pressure(h - 2.75, 20.0, te), h, color=col, label=f"${te}$" + r"\,\si{\celsius}")
ax.axvline(0, color="k", lw=0.5)
ax.axhline(2.75, color=bs.GREY, ls=":", lw=0.8)
ax.text(-3.3, 5.5, "oben drückt\ndie Luft hinaus", fontsize=7, va="top")
ax.text(3.3, 0.0, "unten zieht\nsie herein", fontsize=7, ha="right")
ax.set_xlabel(r"Überdruck innen [\si{\pascal}]")
ax.set_ylabel(r"Höhe [\si{\metre}]")
ax.set_xlim(-3.5, 3.5)
ax.legend(loc="center left", title="außen", title_fontsize=7, fontsize=7, handlelength=1.2)
ax.set_title("Kamineffekt")
bs.comma_axes(ax)

# --- bedroom night -------------------------------------------------------------
ax = axs[2]
Vr, G = 35.0, 2*12.0/1000          # m3, m3/h CO2 of two sleeping people
t = np.linspace(0, 8, 481)
for Vdot, col, lab in [(8.0, bs.BRICK, "Fenster zu, dicht"), (20.0, bs.ORANGE, "Fenster zu, alt"),
                       (41.0, bs.GREEN, "Lüfter")]:
    c_inf = CO2_OUTDOOR + G/Vdot*1e6
    c = c_inf + (CO2_OUTDOOR + 300 - c_inf)*np.exp(-Vdot/Vr*t)
    ax.plot(t + 22, c, color=col, label=f"{Vdot:.0f}" + r"\,\si{\cubic\metre\per\hour}: " + lab)
ax.axhline(1000, color=bs.GREY, ls=":", lw=0.8)
ax.set_xticks([22, 24, 26, 28, 30])
ax.set_xticklabels(["22", "0", "2", "4", "6"])
ax.set_xlabel("Uhrzeit")
ax.set_ylabel(r"CO$_2$ [ppm]")
ax.set_ylim(400, 4300)
ax.legend(loc="upper left", fontsize=6.5, handlelength=1.2)
ax.set_title("Schlafzimmer, zwei Personen")
fig.tight_layout(w_pad=0.6)
bs.save(fig, "ch12_dichtheit")
