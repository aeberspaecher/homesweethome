"""U-value of a window from glazing, frame and glass edge (Chapter on windows, Notebook 130).

Left: front views of the window of 1965 and of today, drawn with
homesweethome.plotting.plot_window. Right: contributions of glazing, frame
and glass edge to U_w (DIN EN ISO 10077-1) for five generations.
"""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from _fenster import FENSTER
from homesweethome import plotting

fig = plt.figure(figsize=(bs.FULL, 2.5))
gs = fig.add_gridspec(1, 4, width_ratios=[0.55, 0.55, 0.62, 2.0], wspace=0.12, left=0.02, right=0.97, bottom=0.17, top=0.95)
for k, key in enumerate(["1965: Einfachglas, Holz", "heute: 3-fach, Kunststoff"]):
    ax = fig.add_subplot(gs[0, k])
    plotting.plot_window(ax, FENSTER[key], annotate=False)
    ax.set_title(key.split(":")[0], fontsize=8)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
ax = fig.add_subplot(gs[0, 3])
names = list(FENSTER)
ws = list(FENSTER.values())
glass = np.array([w.A_g*w.glazing.U_g/w.A_w for w in ws])
frame = np.array([w.A_f*w.frame.U_f/w.A_w for w in ws])
edge = np.array([w.l_g*w.psi_g/w.A_w for w in ws])
y = np.arange(len(names))
ax.barh(y, glass, color=bs.SKY, label="Verglasung", height=0.6)
ax.barh(y, frame, left=glass, color=bs.YELLOW, label="Rahmen", height=0.6)
ax.barh(y, edge, left=glass + frame, color=bs.BRICK, label="Glasrand", height=0.6)
for k, w in enumerate(ws):
    ax.text(w.U_w + 0.08, k, f"{w.U_w:.2f}".replace(".", "{,}"), va="center", fontsize=7)
bs.comma_axes(ax)
ax.set_yticks(y)
ax.set_yticklabels([n.replace(": ", "\n") if len(n) > 16 else n for n in names], fontsize=7)
ax.set_ylim(len(names) - 0.4, -0.6)
ax.set_xlim(0, 6)
ax.set_xlabel(r"Beitrag zu $U_w$ [\si{\watt\per\square\metre\per\kelvin}]")
ax.legend(loc="lower right", fontsize=7)
bs.save(fig, "ch04b_uw")
