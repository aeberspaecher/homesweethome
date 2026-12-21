"""CO2 price scenarios and gas boiler against heat pump in the renovated
house (Chapter 14, Notebook 610)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from _houses import NEU, haus
from homesweethome import economics as ec
from homesweethome.climate import synthetic_year
from homesweethome.renovation import Measure, Planner, Prices

heizkoerper = {"Bad": 1.6, "Kind 2": 1.5, "Eltern": 1.5, "Küche": 1.5, "Arbeiten": 1.5, "Kind 1": 1.5,
               "Wohnen": 1.4, "Flur": 1.3, "WC": 1.3, "Flur OG": 1.3}
massnahmen = [
    Measure("Fenster", {"fenster": NEU["fenster"], "tuer": NEU["tuer"]}, cost=30000),
    Measure("Oberste Decke", {"oberste_decke": NEU["oberste_decke"]}, cost=5000),
    Measure("Fassade", {"aussenwand": NEU["aussenwand"]}, {"n50": 3.0}, cost=45000),
    Measure("Heizkörper", radiators=heizkoerper, cost=6000),
    Measure("Wärmepumpe", heating="waermepumpe", cost=30000),
]
preise = Prices(gas=0.11, strom_wp=0.27)
plan = Planner(haus, synthetic_year(), massnahmen, heating="gas", boiler_efficiency=0.90, prices=preise)
huelle = ["Fenster", "Oberste Decke", "Fassade", "Heizkörper"]
gas = plan.evaluate(huelle)
wp = plan.evaluate(huelle + ["Wärmepumpe"])
jahre = np.arange(0, 21)
kalender = 2027 + jahre
szen = [("niedrig", ":"), ("mittel", "--"), ("hoch", "-")]

fig, (a1, a2) = plt.subplots(1, 2, figsize=(bs.FULL, 2.5), gridspec_kw={"width_ratios": [1, 1.35]})
k = np.arange(2021, 2048)
for sc, ls in szen:
    a1.plot(k, ec.co2_price(k, sc), color=bs.BRICK, ls=ls, label=sc)
a1.axvline(2027.5, color=bs.GREY, lw=0.5)
a1.text(2026.8, 280, "BEHG", ha="right", fontsize=7, color=bs.GREY)
a1.text(2028.2, 280, "ETS2", ha="left", fontsize=7, color=bs.GREY)
a1.set_xlabel("Jahr")
a1.set_ylabel(r"CO$_2$-Preis [Euro/t]")
a1.set_ylim(0, 320)
a1.legend(loc="center right", fontsize=7)
a1.set_title("(a)")

inv_wp = 30000 - ec.kfw458_subsidy(30000)
inv_gas = 12000
gas_ohne = preise.gas - ec.co2_surcharge("gas", 2026)
brennstoff = gas.final_energy - gas.electricity
a2.plot(jahre, (inv_wp + wp.energy_cost*jahre)/1000, color=bs.BLUE, lw=1.6, label=r"W\"armepumpe")
for sc, ls in szen:
    kosten = brennstoff*(gas_ohne + ec.co2_surcharge("gas", kalender[:-1], sc))
    tot = inv_gas + np.r_[0, np.cumsum(kosten)]
    a2.plot(jahre, tot/1000, color=bs.BRICK, ls=ls, label=rf"Gas, {sc}")
    wp_tot = inv_wp + wp.energy_cost*jahre
    j = np.argmax(wp_tot <= tot)
    print(sc, "break-even year", j, "total gas", tot[-1], "wp", wp_tot[-1])
a2.set_xlabel("Jahre ab 2027")
a2.set_ylabel(r"Investition + Energie [Tsd.\ Euro]")
a2.legend(fontsize=7, loc="upper left")
a2.set_title("(b)")
bs.comma_axes(a2)
fig.tight_layout()
bs.save(fig, "ch14_co2")
print("gas kWh", brennstoff, "gas cost", gas.energy_cost, "wp", wp.energy_cost, wp.spf, "inv_wp", inv_wp)
