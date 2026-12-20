"""Comfort field (PMV over air and radiant temperature) and draught at a cold window (Chapter 8)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome import comfort as cf
from homesweethome.assembly import Assembly, Layer
from homesweethome.materials import default_db
from homesweethome.windows import GLAZINGS

db = default_db()
bestand = Assembly([Layer(db["kalkputz"], 0.015), Layer(db["vollziegel"], 0.365),
                    Layer(db["kalkzementputz"], 0.020)])
saniert = Assembly(bestand.layers + [Layer(db["eps_035"], 0.14), Layer(db["kunstharzputz"], 0.005)])
R_SI, THETA_E = 0.13, -5.0
fenster = (-1.23/2, 1.23/2, 0.85, 0.85 + 1.48)
varianten = [("1965", bestand, "einfach", "s"), ("1985", bestand, "zweifach_luft", "D"),
             ("saniert", saniert, "dreifach", "o")]


def strahlung(ta, wand, glas):
    """Mean radiant temperature of a seated person 1 m in front of the window (corner room)."""
    tw = wand.temperature_profile(ta, THETA_E).theta_si
    tg = ta - GLAZINGS[glas].U_g*R_SI*(ta - THETA_E)
    ti = ta - 0.5
    vorne = cf.plane_radiant_temperature(1.0, fenster, tg, tw)
    return cf.mean_radiant_from_planes(ti, ti, tw, ti, vorne, ti)


def luft_fuer(top, wand, glas):
    r1, r2 = strahlung(15.0, wand, glas), strahlung(25.0, wand, glas)
    b = (r2 - r1)/10.0
    return (2*top - r1 + 15.0*b)/(1.0 + b)


fig, (ax, bx) = plt.subplots(1, 2, figsize=(bs.FULL, 2.7), gridspec_kw={"width_ratios": [1, 1.15]})
ta = np.linspace(16, 26, 81)
tr = np.linspace(14, 26, 97)
TA, TR = np.meshgrid(ta, tr)
PMV = np.vectorize(lambda a, r: cf.pmv_ppd(a, r, 0.1, 0.5, 1.2, 1.0)[0])(TA, TR)
ax.contourf(TA, TR, np.abs(PMV), levels=[0, 0.5], colors=["#DCE8D0"])
cs = ax.contour(TA, TR, PMV, levels=[-0.5, 0.5], colors="0.35", linewidths=0.6,
                linestyles="solid")
ax.text(24.6, 23.3, "zu warm", fontsize=6.5, rotation=-45, ha="center", va="center")
ax.text(17.6, 15.6, "zu kühl", fontsize=6.5, rotation=-45, ha="center", va="center")
ax.text(22.6, 21.4, r"$|\mathrm{PMV}| \le 0{,}5$", fontsize=6.5, rotation=-45, ha="center",
        va="center")
ax.text(23.9, 16.6, r"$\theta_\mathrm{op} = 20$\,°C", fontsize=6, rotation=-45, color=bs.GREY,
        ha="center", va="center")
for name, wand, glas, m in varianten:
    a = luft_fuer(20.0, wand, glas)
    ax.plot(a, strahlung(a, wand, glas), m, color="k", mfc=bs.BRICK if name != "saniert" else bs.BLUE,
            ms=4.5, mew=0.5, label=name)
ax.plot(ta, 40 - ta, color=bs.GREY, ls=":", lw=0.8)
ax.set_xlim(16, 26); ax.set_ylim(14, 26); ax.set_aspect("equal")
ax.set_xticks([16, 18, 20, 22, 24, 26])
ax.set_xlabel(r"$\theta_\mathrm{Luft}$ [°C]")
ax.set_ylabel(r"$\bar\theta_\mathrm{r}$ [°C]")
ax.set_title("(a) PMV", fontsize=8)

x = np.linspace(0.2, 3.0, 57)
for (label, key), col in zip([("Einfachglas", "einfach"), ("Isolierglas 1985", "zweifach_luft"),
                              ("2-fach WSG", "zweifach"), ("3-fach", "dreifach")],
                             [bs.BRICK, bs.ORANGE, bs.GREEN, bs.BLUE]):
    tg = 20 - GLAZINGS[key].U_g*R_SI*(20 - THETA_E)
    v = cf.downdraught_velocity(20 - tg, 1.48, x)
    bx.plot(x, cf.draught_rating(19.0, v), color=col, lw=1.2, label=label)
bx.axhline(20, color="k", ls="--", lw=0.7)
bx.text(2.95, 21, "Kategorie B", ha="right", fontsize=6.5)
bx.axhline(10, color="k", ls=":", lw=0.7)
bx.text(2.95, 11, "Kategorie A", ha="right", fontsize=6.5)
bx.set_xlim(0.2, 3.0); bx.set_ylim(0, 50)
bx.set_xlabel("Abstand vom Fenster [m]")
bx.set_ylabel(r"Zugluftrisiko DR [\%]")
bx.legend(fontsize=6.5, loc="upper right")
bx.set_title(r"(b) Kaltluftabfall bei $-5$\,°C", fontsize=8)
bs.comma_axes(ax, bx)
fig.tight_layout()
bs.save(fig, "ch08_comfort")
