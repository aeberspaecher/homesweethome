"""Direct and Tichelmann return: schematic and pressure along the strand (Chapter 10)."""
import matplotlib.pyplot as plt

import bookstyle as bs
from _tichelmann import DIAMETERS, strand
from homesweethome.hvac.schematic import draw_network

bs.schematic_style()
TITLES = {"zweirohr": "Rücklauf kehrt um (Zweirohr, üblich)", "tichelmann": "Rücklauf läuft weiter (Tichelmann)"}
fig = plt.figure(figsize=(bs.FULL, 5.0))
grid = fig.add_gridspec(3, 2, height_ratios=(1, 1.15, 2.1), hspace=0.2, wspace=0.08, left=0.075, right=0.985)
last = None
for k, (layout, title) in enumerate(TITLES.items()):
    b = strand(layout)
    net = b.network()
    ax = fig.add_subplot(grid[k, :])
    lay = b.layout()
    lay["paths"]["HK Rücklauf"] = []
    draw_network(ax, net, lay, net.solve(), labels=False, tlim=(48, 62), size=0.8, lw=3.6, by_diameter=True)
    ax.set_title(title, fontsize=9)
    mm = [f"{1000*d:.0f}" for d in DIAMETERS]
    back = mm if layout == "zweirohr" else [None] + mm[:0:-1]
    x = [4.4] + [5.4 + 3.5*i for i in range(5)]
    for i in range(5):
        xm = 0.5*(x[i] + x[i + 1]) + (0.0 if i else -0.1)
        ax.text(xm, 2.25, mm[i], ha="center", va="bottom", fontsize=7)
        if back[i]:
            ax.text(xm, 0.2, back[i], ha="center", va="bottom", fontsize=7)
    if layout == "tichelmann":
        ax.text(12.4, -0.75, "drittes Rohr, 20 mm, ohne Abzweig", ha="center", va="top", fontsize=7)
    for i in range(5):
        ax.text(x[i + 1] + 0.7, 1.0, str(i + 1), ha="left", va="center", fontsize=8)

    way, supply, back = (v/1000 if j else v for j, v in enumerate(b.pressure_profile("S")))
    ax = fig.add_subplot(grid[2, k], sharey=last)
    ax.fill_between(way[1:], back[1:], supply[1:], color="#E9E4DA", lw=0)
    ax.plot(way, supply, "o-", color=bs.BRICK, ms=3, label="Vorlauf")
    ax.plot(way, back, "o-", color=bs.BLUE, ms=3, label="Rücklauf")
    for i in range(1, 6):
        ax.annotate("", (way[i], supply[i]), (way[i], back[i]),
                    arrowprops=dict(arrowstyle="<->", lw=0.6, color="0.35", shrinkA=1, shrinkB=1))
        ax.text(way[i] + 0.5, 0.5*(supply[i] + back[i]), f"{supply[i] - back[i]:.1f}".replace(".", ","),
                fontsize=7, va="center")
    ax.set(xlim=(0, 33), ylim=(0, 14.5), yticks=range(0, 15, 2), xlabel="Weg entlang des Vorlaufs [m]")
    if k == 0:
        ax.set_ylabel("Druck [kPa]")
        ax.legend(loc="lower left", bbox_to_anchor=(0.0, 0.1))
    else:
        ax.tick_params(labelleft=False)
    last = ax
    print(b.table())
    for kv, h in ((0.6, b.head["HK"]), (0.6, 1.5)):
        n = b.network(kv=kv, head=h).solve()
        print(kv, h, [round(100*n.flow[f"HK {i}"]/b.row(f"HK {i}").flow) for i in range(1, 6)])
bs.save(fig, "ch10_tichelmann")
