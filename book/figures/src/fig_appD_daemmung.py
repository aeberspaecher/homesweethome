"""The first centimetre counts most (Appendix D, Notebook 002).

U-value of an old brick wall against insulation thickness, and the heat
saved per year by each further centimetre: Q = dU G_t.
"""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.assembly import Assembly, Layer
from homesweethome.constants import GAS_PRICE
from homesweethome.materials import default_db

db = default_db()
G_T = 93.0  # kKh, degree hours of the heating season (Chapter 5)
base = [Layer(db["kalkputz"], 0.015), Layer(db["hlz_1400"], 0.30), Layer(db["kalkzementputz"], 0.020)]
ins = db["mineralwolle_035"]


def U(d):
    return Assembly(base + ([Layer(ins, d)] if d > 0 else [])).U


cm = np.arange(0, 31)
Us = np.array([U(c/100) for c in cm])
saved = -np.diff(Us)*G_T  # kWh/(m2 a) per further cm

fig, axes = plt.subplots(1, 2, figsize=(bs.FULL, 2.4), gridspec_kw={"width_ratios": [1, 1.25]})
ax = axes[0]
dd = np.linspace(0, 0.30, 121)
ax.plot(100*dd, [U(d) for d in dd], color=bs.BLUE)
ax.plot(100*dd[1:], ins.lambda_/dd[1:], color=bs.GREY, ls="--", lw=0.8)
ax.text(9, 0.62, r"$\lambda/d$", color=bs.GREY, fontsize=8)
ax.annotate(r"$U_0 = %s$" % f"{Us[0]:.2f}".replace(".", "{,}"), (0, Us[0]), (5, Us[0] + 0.05), fontsize=8)
ax.set_xlim(0, 30)
ax.set_ylim(0, 1.6)
ax.set_xlabel(r"D\"ammdicke [cm], $\lambda = 0{,}035$")
ax.set_ylabel(r"$U$ [W/(m$^2$\,K)]")
ax.set_title("(a)")
bs.comma_axes(ax)

ax = axes[1]
k = np.arange(1, len(saved) + 1)
ax.bar(k, saved, width=0.75, color=[bs.BRICK if i in (1, 20) else bs.BLUE for i in k])
for i in (1, 20):
    ax.annotate(r"%d. cm: %s\,kWh" % (i, f"{saved[i-1]:.1f}".replace(".", ",")),
                (i + 0.4, saved[i-1]), (i + 2.5, saved[i-1] - 4 if i == 1 else saved[i-1] + 10), fontsize=8,
                arrowprops=dict(arrowstyle="-", lw=0.5, color=bs.GREY))
ax.text(29.5, 0.55*saved[0], r"1. zu 20. cm: Faktor %d" % round(saved[0]/saved[19]), ha="right", fontsize=8,
        color=bs.BRICK)
ax.set_xlim(0.3, 30.7)
ax.set_xlabel(r"Zentimeter Nr.")
ax.set_ylabel(r"Ersparnis [kWh/(m$^2$\,a)]")
ax.set_title("(b)")
sec = ax.secondary_yaxis("right", functions=(lambda q: q*GAS_PRICE/0.9, lambda e: e*0.9/GAS_PRICE))
sec.set_ylabel(r"Gas [\texteuro{}/(m$^2$\,a)]")
ax.tick_params(axis="y", right=False)
fig.tight_layout()
bs.save(fig, "appD_daemmung")
print("U0", Us[0], "first", saved[0], "20th", saved[19], "ratio", saved[0]/saved[19])
