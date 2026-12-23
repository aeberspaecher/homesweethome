"""Cost of saved energy of single measures as a step curve (Chapter 14,
Notebook 600 and Notebook 610): width = final energy saved per year, height =
energy-related cost per saved kWh (annuity, 3 %, VDI 2067-1 service lives)."""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

import bookstyle as bs
from _houses import NEU, haus
from homesweethome import economics as ec
from homesweethome.building import construction
from homesweethome.climate import synthetic_year
from homesweethome.constants import ELECTRICITY_PRICE, GAS_PRICE
from homesweethome.renovation import Measure, Planner, Prices
from homesweethome.windows import shutter_delta_R

ZINS = 0.03
glas = construction("fenster", {"window": {"width": 1.2, "height": 1.3, "glazing": "zweifach",
                                           "frame": "holz_alt", "spacer": "warme_kante"}})
# name, measure, service life, part of the cost due anyway (Ohnehin-Kosten)
liste = [
    (r"1\,K k\"uhler", Measure("1K", theta_shift=-1.0), 1, 0),
    (r"Rolll\"aden nachts zu", Measure("Roll", simulation={"shutters": shutter_delta_R(0.10, 3)}), 1, 0),
    (r"Pumpe, Abgleich", Measure("Pumpe", electricity=-450.0, cost=1000), 10, 0),
    (r"Decke selbst", Measure("Decke", {"oberste_decke": NEU["oberste_decke"]}, cost=1500), 40, 0),
    (r"neue Scheiben", Measure("Scheiben", {"fenster": glas}, cost=5000), 25, 0),
    (r"Fassade", Measure("Fassade", {"aussenwand": NEU["aussenwand"]}, {"n50": 3.0}, cost=45000), 40, 20000),
    (r"Fenster neu", Measure("Fenster", {"fenster": NEU["fenster"], "tuer": NEU["tuer"]}, cost=30000), 30, 21000),
]
plan = Planner(haus, synthetic_year(), [m for _, m, _, _ in liste], heating="gas",
               boiler_efficiency=0.90, prices=Prices())
b0 = plan.evaluate(())
rows = []
for label, m, n, ohnehin in liste:
    kwh = b0.final_energy - plan.evaluate([m.name]).final_energy
    ct = 100*ec.cost_of_saved_energy(m.cost - ohnehin, kwh, n, ZINS) if m.cost else 0.0
    ref = 100*(ELECTRICITY_PRICE if m.electricity else GAS_PRICE)   # price of the energy saved, ct/kWh
    rows.append((label, kwh, ct, ref))
    print(f"{label:28s} {kwh:7.0f} kWh/a {ct:5.1f} ct/kWh")
rows.sort(key=lambda r: r[2])

gas_heute = 100*GAS_PRICE
gas_2035 = 100*(GAS_PRICE - ec.co2_surcharge("gas", 2026) + ec.co2_surcharge("gas", 2035, "mittel"))
fig, ax = plt.subplots(figsize=(bs.FULL, 2.7))
x = 0.0
farben = [bs.GREEN if ct == 0 else (bs.BLUE if ct < ref else bs.GREY) for _, _, ct, ref in rows]
for (label, kwh, ct, ref), c in zip(rows, farben):
    w = kwh/1000
    ax.add_patch(Rectangle((x, 0), w, max(ct, 0.25), facecolor=c, edgecolor="white", lw=0.8))
    txt = label + ("" if ct else r" (gratis)") + (r" (Strom)" if ref > gas_heute else "")
    if w > 10:
        ax.text(x + w/2, ct/2, txt, ha="center", va="center", fontsize=7.5, color="white")
    else:
        ax.text(x + w/2, max(ct, gas_2035) + 1.0, txt, rotation=90, ha="center", va="bottom", fontsize=7)
    x += w
ax.axhline(gas_heute, color=bs.BRICK, lw=0.9)
ax.text(19, gas_heute - 0.5, r"Gaspreis heute", va="top", ha="center", fontsize=7, color=bs.BRICK)
ax.axhline(gas_2035, color=bs.BRICK, lw=0.9, ls="--")
ax.text(19, gas_2035 + 0.5, r"Gaspreis 2035, CO$_2$-Preis mittel", va="bottom", ha="center", fontsize=7,
        color=bs.BRICK)
ax.set_xlim(0, x + 0.5)
ax.set_ylim(0, 50)
ax.set_xlabel(r"Eingesparte Endenergie, je Ma{\ss}nahme allein [MWh/a]")
ax.set_ylabel(r"Kosten je eingesparter kWh [ct]")
fig.tight_layout()
bs.save(fig, "ch14_hebelkurve")
print("gas 2035 mittel", gas_2035, "sum MWh", x)
