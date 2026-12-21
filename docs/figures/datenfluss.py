"""Draw the data flow of homesweethome for docs/architektur.md.

    python docs/figures/datenfluss.py      # writes docs/figures/datenfluss.png
"""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

HERE = Path(__file__).resolve().parent

# (x, y, text, colour): columns = input, description, models, results
BOXES = {
    "mat": (0.0, 3.0, "Materialien\nmaterials.csv", "#DDE6F0"),
    "typ": (0.0, 2.0, "Baujahr, Grundriss\ntypology.quick_house", "#DDE6F0"),
    "yaml": (0.0, 1.0, "Gebäudedatei\nbuildings/*.yaml", "#DDE6F0"),
    "klima": (1.0, 0.0, "Klima und Standort\nclimate, sky", "#DDE6F0"),
    "bauteil": (1.0, 3.0, "Bauteil 1D\nassembly, glaser,\ntransient, hygrothermal", "#F6E3C5"),
    "detail": (1.0, 2.0, "Detail 2D\nfem2d, lattice, details", "#F6E3C5"),
    "geb": (1.0, 1.0, "Gebäude\nbuilding (Raum-Graph)", "#F6E3C5"),
    "hl": (2.0, 2.4, "Heizlast\nheatload, uncertainty", "#D9EAD3"),
    "sim": (2.0, 1.2, "RC-Netzwerk\nsimulation, network", "#D9EAD3"),
    "mess": (2.0, 0.0, "Messdaten\nidentification", "#D9EAD3"),
    "anl": (3.0, 2.4, "Anlage\nhvac, dhw, ventilation", "#EADCF0"),
    "san": (3.0, 1.2, "Sanierung\nrenovation, economics", "#EADCF0"),
}
ARROWS = [("mat", "bauteil"), ("bauteil", "geb"), ("detail", "geb"), ("typ", "geb"),
          ("yaml", "geb"), ("klima", "geb"), ("geb", "hl"), ("geb", "sim"), ("klima", "sim"),
          ("mess", "sim"), ("hl", "anl"), ("sim", "anl"), ("sim", "san"), ("anl", "san"),
          ("mat", "detail")]
W, H = 0.78, 0.62

fig, ax = plt.subplots(figsize=(11, 5.2))
for key, (x, y, text, colour) in BOXES.items():
    ax.add_patch(FancyBboxPatch((x - W/2, y - H/2), W, H, boxstyle="round,pad=0.02",
                                fc=colour, ec="#555555", lw=1))
    ax.text(x, y, text, ha="center", va="center", fontsize=9)
for a, b in ARROWS:
    (x0, y0), (x1, y1) = BOXES[a][:2], BOXES[b][:2]
    if x0 == x1:
        start, end = (x0, y0 - H/2*(1 if y1 < y0 else -1)), (x1, y1 + H/2*(1 if y1 < y0 else -1))
    else:
        start, end = (x0 + W/2, y0), (x1 - W/2, y1)
    ax.annotate("", end, start, arrowprops=dict(arrowstyle="-|>", color="#555555", lw=1.1,
                                                 shrinkA=2, shrinkB=2))
for x, title in enumerate(["Eingaben", "Beschreibung", "Rechenmodelle", "Anwendungen"]):
    ax.text(x, 3.55, title, ha="center", fontsize=11, weight="bold", color="#333333")
ax.set_xlim(-0.5, 3.5); ax.set_ylim(-0.45, 3.75); ax.axis("off")
plt.tight_layout()
fig.savefig(HERE/"datenfluss.png", dpi=150)
