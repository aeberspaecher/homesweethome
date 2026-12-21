"""Annual heat balance of the example house as a flow diagram (Chapter 5).

Gains (heating, sun, people and appliances) flow in on the left, losses
through the building parts and by ventilation flow out on the right; band
widths are in MWh per year and both houses share one scale. The annual
losses are those of the hourly simulation in the months with heating,
split among the parts by their share of the heat transfer coefficient
(transmission per group from the heat load, ventilation H_V).
"""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path

import bookstyle as bs
from _houses import haus, saniert
from homesweethome.climate import synthetic_year
from homesweethome.hauslabor import GROUPS
from homesweethome.heatload import heat_load
from homesweethome.simulation import simulate

klima = synthetic_year()
NAMES = {"wand": "Wände", "dach": "Dach", "fenster": "Fenster", "boden": "Boden",
         "tuer": "Tür", "lueftung": "Lüftung"}
COLOURS = {"wand": bs.BRICK, "dach": bs.ORANGE, "fenster": bs.SKY, "boden": bs.GREY,
           "tuer": bs.PURPLE, "lueftung": bs.BLUE}


def balance(b):
    r = simulate(b, klima)
    h = r.monthly(r.phi_heat.sum(axis=1))/1e6
    s = r.monthly(r.phi_solar.sum(axis=1))/1e6
    i = r.monthly(r.phi_internal.sum(axis=1))/1e6
    on = h > 0.01*h.max()                   # months with heating
    gains = {"Heizung": h[on].sum(), "Sonne": s[on].sum(), "Menschen, Geräte": i[on].sum()}
    hl = heat_load(b)
    dT = 20.0 - b.location.theta_e
    H = {}
    for key, phi in hl.by_construction().items():
        g = GROUPS.get(key)
        if g:
            H[g] = H.get(g, 0.0) + phi/dT
    H["lueftung"] = hl.phi_V/dT
    total = sum(gains.values())
    Hs = sum(H.values())
    losses = {g: total*v/Hs for g, v in sorted(H.items(), key=lambda kv: -kv[1])}
    return gains, losses, r.Q_h/1000


def band(ax, x0, y0, x1, y1, w, colour):
    """A band of width w from (x0, y0..y0+w) to (x1, y1..y1+w), with S-shaped edges."""
    xm = (x0 + x1)/2
    verts = [(x0, y0), (xm, y0), (xm, y1), (x1, y1), (x1, y1 + w), (xm, y1 + w), (xm, y0 + w),
             (x0, y0 + w), (x0, y0)]
    codes = [Path.MOVETO, Path.CURVE4, Path.CURVE4, Path.CURVE4, Path.LINETO,
             Path.CURVE4, Path.CURVE4, Path.CURVE4, Path.CLOSEPOLY]
    ax.add_patch(PathPatch(Path(verts, codes), fc=colour, ec="none", alpha=0.85))


def mwh(v):
    return f"{v:.1f}".replace(".", "{,}")


def sankey(ax, gains, losses, title, scale):
    total = sum(gains.values())
    gap = 0.06*scale
    # house block in the middle
    hb = (0.42, 0.58)
    ax.add_patch(plt.Rectangle((hb[0], 0), hb[1] - hb[0], total, fc="#F2E6DA", ec=bs.BRICK, lw=0.6))
    ax.text(0.5, total/2, "Haus", ha="center", va="center", rotation=90, fontsize=8)
    # gains, stacked on the left with gaps
    gc = {"Heizung": bs.BRICK, "Sonne": bs.YELLOW, "Menschen, Geräte": bs.GREEN}
    y_in = 0.0
    y_src = total + gap*(len(gains) - 1)
    for k, v in gains.items():
        y_src -= v
        band(ax, 0.08, y_src, hb[0], total - y_in - v, v, gc[k])
        ax.text(0.06, y_src + v/2, f"{k}\n{mwh(v)}", ha="right", va="center", fontsize=7.5)
        y_in += v
        y_src -= gap
    # losses on the right
    y_out = total
    y_dst = total + gap*(len(losses) - 1)
    for k, v in losses.items():
        y_out -= v
        y_dst -= v
        band(ax, hb[1], y_out, 0.92, y_dst, v, COLOURS[k])
        ax.text(0.94, y_dst + v/2, f"{NAMES[k]} {mwh(v)}", ha="left", va="center", fontsize=7.5)
        y_dst -= gap
    ax.set_title(title)
    ax.set_xlim(-0.32, 1.32)
    ax.set_ylim(-0.02*scale, scale*1.02)
    ax.axis("off")


data = [("Bestand", balance(haus)), ("saniert", balance(saniert))]
scale = max(sum(g.values()) + 0.06*max(len(g), len(l)) * sum(g.values()) for _, (g, l, _) in data)
fig, axs = plt.subplots(1, 2, figsize=(bs.FULL, 2.9))
for ax, (name, (g, l, q)) in zip(axs, data):
    sankey(ax, g, l, f"{name} (MWh/a)", scale)
fig.tight_layout(w_pad=0.5)
bs.save(fig, "ch05_sankey")
for name, (g, l, q) in data:
    print(name, {k: round(v, 2) for k, v in g.items()}, {k: round(v, 2) for k, v in l.items()})
