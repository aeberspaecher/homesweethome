"""Figures of docs/gebaeudedatei.md, all from docs/musterhaus.yaml.

    python docs/figures/gebaeudedatei.py
"""
import copy
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import yaml
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle

from homesweethome.building import from_dict
from homesweethome.heatload import heat_load
from homesweethome.hvac import balance
from homesweethome.hvac.schematic import draw_network
from homesweethome.plotting import plot_floor_plans

HERE = Path(__file__).parent
DATA = yaml.safe_load((HERE.parent/"musterhaus.yaml").read_text(encoding="utf-8"))
BRICK, BLUE, GREY = "#B5532F", "#2E5C8A", "#666666"


def save(fig, name):
    fig.savefig(HERE/f"gebaeudedatei_{name}.png", dpi=130, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def names():
    """Which entry of the file points at which other one, by name."""
    fig, ax = plt.subplots(figsize=(10.5, 4.9))
    boxes = {"assemblies": (0.0, 2.75, "assemblies", ["aussenwand:", "fenster:", "innenwand:"]),
             "elements": (3.7, 2.75, "rooms, elements", ["assembly: aussenwand", "area: 9.78", "to: outside"]),
             "room": (7.4, 2.75, "rooms", ["name: Schlafen", "area, height, use", "floor: EG"]),
             "emitters": (7.4, 0.0, "rooms, emitters", ["type: 22", "height: 0.6", "length: 0.8"]),
             "strands": (3.7, 0.0, "heating, strands", ["emitters:", "  [Bad Handtuch, 4.0]", "  [Schlafen, 6.0]"]),
             "circuits": (0.0, 0.0, "heating, circuits", ["name: Heizkörper", "theta_v: 55", "theta_r: 45"])}
    w, h = 2.6, 1.75
    for x, y, title, lines in boxes.values():
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.04", fc="#F7F3EE", ec=GREY, lw=1.2))
        ax.text(x + 0.12, y + h - 0.26, title, weight="bold", fontsize=11.5, va="center")
        for k, line in enumerate(lines):
            ax.text(x + 0.12, y + h - 0.72 - 0.4*k, line, family="monospace", fontsize=10, va="center")

    def arrow(a, b, text, at, color):
        ax.annotate("", b, a, arrowprops=dict(arrowstyle="-|>", color=color, lw=2, shrinkA=0, shrinkB=0))
        ax.text(*at, text, color=color, fontsize=9.5, ha="center", va="center")

    arrow((3.62, 3.7), (2.68, 3.7), "Name des\nAufbaus", (3.15, 4.1), BRICK)
    arrow((6.38, 3.7), (7.32, 3.7), "gehört zum\nRaum", (6.85, 4.1), GREY)
    ax.annotate("", (8.3, 4.58), (5.0, 4.58), arrowprops=dict(arrowstyle="-|>", color=BRICK, lw=2,
                                                          connectionstyle="arc3,rad=-0.22"))
    ax.text(6.65, 5.18, "to: Name des Nachbarraums", color=BRICK, fontsize=9.5, ha="center")
    arrow((8.7, 1.83), (8.7, 2.67), "hängt im Raum, heißt wie er", (7.15, 2.25), GREY)
    arrow((6.38, 0.9), (7.32, 0.9), "Name des\nHeizkörpers", (6.85, 1.3), BRICK)
    arrow((3.62, 0.9), (2.68, 0.9), "gehört zum\nHeizkreis", (3.15, 1.3), GREY)
    ax.set_xlim(-0.15, 10.15)
    ax.set_ylim(-0.15, 5.4)
    ax.axis("off")
    save(fig, "namen")


def dimensions():
    """Outside dimensions for the envelope, inside dimensions for rooms and partitions."""
    fig, ax = plt.subplots(figsize=(8.6, 7.2))
    ax.add_patch(Rectangle((0, 0), 9, 8, fc="#C9C2B8", ec="k", lw=1.5))
    for r in DATA["rooms"]:
        own = r["name"] == "Schlafen"
        ax.add_patch(Polygon(r["outline"], fc="#F6D9C4" if own else "white", ec="k", lw=1))
    for name, x, y in (("Wohnen", 2.0, 3.2), ("Schlafen", 7.35, 2.9), ("Bad", 7.5, 6.0), ("Flur", 4.85, 6.0)):
        ax.text(x, y, name, ha="center", va="center", fontsize=12, weight="bold")
    ax.text(7.35, 2.35, "area: 14.6 m²\n(innen, 3,65 × 4,00)", ha="center", va="center", fontsize=9.5, color=BLUE)
    ax.plot([4.95, 4.95, 9], [0, 4.4, 4.4], color=BRICK, ls="--", lw=1.6)

    def dim(a, b, text, color, at, rotation=0):
        ax.annotate("", b, a, arrowprops=dict(arrowstyle="<->", color=color, lw=1.6, shrinkA=0, shrinkB=0))
        ax.text(*at, text, color=color, ha="center", va="center", fontsize=9.5, rotation=rotation)

    dim((4.95, -0.35), (9, -0.35), "Südwand außen 4,05 m, mal 2,8 m Höhe = 11,34 m²", BRICK, (6.3, -0.65))
    dim((9.35, 0), (9.35, 4.4), "Ostwand außen 4,40 m, mal 2,8 m = 12,32 m²", BRICK, (9.65, 2.2), 90)
    dim((5.0, 0.8), (8.65, 0.8), "innen 3,65 m", BLUE, (7.35, 1.02))
    dim((5.3, 0.35), (5.3, 4.35), "Wand zu Wohnen: innen\n4,00 m, mal 2,5 m = 10,0 m²", BLUE, (5.68, 2.75), 90)
    ax.set_xlim(-0.2, 10)
    ax.set_ylim(-0.95, 8.2)
    ax.set_aspect("equal")
    ax.axis("off")
    save(fig, "masse")


def plan(building):
    hl = heat_load(building)
    fig = plot_floor_plans(building, {r.name: r.phi_HL for r in hl.rooms}, label="Heizlast [W]")
    save(fig, "grundriss")


def scheme(ax, building, **kw):
    b = balance(building)
    net = b.network()
    return draw_network(ax, net, b.layout(), net.solve(), **kw)


def heating(building):
    fig, ax = plt.subplots(figsize=(13, 9))
    sm = scheme(ax, building)
    fig.colorbar(sm, ax=ax, shrink=0.5, label="Wassertemperatur [°C]")
    save(fig, "heizung")


def layouts():
    """The same four radiators on a two-pipe strand, a Tichelmann strand and a one-pipe ring."""
    fig, axes = plt.subplots(3, 1, figsize=(15, 11), layout="constrained")
    for ax, (layout, title) in zip(axes, (("zweirohr", "layout: zweirohr"), ("tichelmann", "layout: tichelmann"),
                                          ("einrohr", "layout: einrohr")), strict=True):
        d = copy.deepcopy(DATA)
        d["heating"]["circuits"] = [{"name": "Heizkörper", "theta_v": 65, "theta_r": 55, "strands": [
            {"name": "Strang", "layout": layout, "d": 0.016,
             "emitters": [["Flur", 2.0], ["Wohnen 1", 6.0], ["Wohnen 2", 5.0], ["Schlafen", 5.0]]}]}]
        for r in d["rooms"]:
            if r["name"] == "Bad":
                del r["emitters"]                  # left out to keep the schematic short
        sm = scheme(ax, from_dict(d), tlim=(30, 65), size=0.42)
        ax.set_title(title, family="monospace", loc="left", fontsize=14)
    fig.colorbar(sm, ax=axes, shrink=0.5, label="Wassertemperatur [°C]")
    save(fig, "strangarten")


if __name__ == "__main__":
    house = from_dict(DATA)
    names()
    dimensions()
    plan(house)
    heating(house)
    layouts()
