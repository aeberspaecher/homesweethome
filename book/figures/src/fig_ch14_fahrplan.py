"""Renovation roadmap: cumulative cost and CO2 for different orders of measures (Chapter 14)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from _houses import NEU, haus
from homesweethome.building import construction
from homesweethome.climate import synthetic_year
from homesweethome.renovation import Measure, Planner, Prices

massnahmen = [
    Measure("Fenster", {"fenster": NEU["fenster"], "tuer": NEU["tuer"]}, cost=30000),
    Measure("Oberste Decke", {"oberste_decke": NEU["oberste_decke"]}, cost=5000),
    Measure("Fassade", {"aussenwand": NEU["aussenwand"]}, {"n50": 3.0}, cost=45000),
    Measure("Heizkörper", radiators={"Bad": 1.6, "Kind 2": 1.5, "Eltern": 1.5, "Küche": 1.5, "Arbeiten": 1.5,
                                     "Kind 1": 1.5, "Wohnen": 1.4, "Flur": 1.3, "WC": 1.3}, cost=6000),
    Measure("Wärmepumpe", heating="waermepumpe", cost=30000),
]
plan = Planner(haus, synthetic_year(), massnahmen, heating="gas", boiler_efficiency=0.90,
               prices=Prices(gas=0.11, strom_wp=0.27))
huelle = ["Fenster", "Oberste Decke", "Fassade", "Heizkörper", "Wärmepumpe"]
for name, s in zip(["Bestand"] + huelle, plan.plan(huelle)):
    print(f"{name:14s} HL {s.phi_HL/1000:5.1f} q_h {s.q_h:4.0f} VL {s.theta_supply:3.0f} JAZ {s.spf:5.2f} "
          f"E {s.final_specific:4.0f} {s.efficiency_class:3s} CO2 {s.co2/1000:4.1f} EUR {s.energy_cost:5.0f}")
rang = plan.compare_orders(years_between=2, horizon=20)
for o, k, c in rang[:3] + rang[-2:]:
    print(round(k), round(c), " > ".join(o))
zeigen = [("beste", rang[0][0], bs.BLUE), ("Hülle zuerst", tuple(huelle), bs.SKY),
          ("Wärmepumpe zuerst", ("Wärmepumpe", "Heizkörper", "Fenster", "Oberste Decke", "Fassade"), bs.ORANGE),
          ("schlechteste", rang[-1][0], bs.BRICK)]
fig, (a1, a2) = plt.subplots(1, 2, figsize=(bs.FULL, 2.4))
for name, order, col in zeigen:
    j, kosten, co2 = plan.cost_over_time(list(order), 2, 20)
    print(name, round(kosten[-1]), round(co2[-1]))
    lab = name.replace("Hülle", r"H\"ulle").replace("Wärme", r"W\"arme")
    a1.plot(j, kosten/1000, color=col, label=lab)
    a2.plot(j, co2, color=col, label=lab)
a1.set_xlabel("Jahr")
a1.set_ylabel(r"Investition + Energie [Tsd.\ Euro]")
a2.set_xlabel("Jahr")
a2.set_ylabel(r"CO$_2$, kumuliert [t]")
a1.legend(loc="lower right", fontsize=6.5)
bs.comma_axes(a1, a2)
fig.tight_layout()
bs.save(fig, "ch14_fahrplan")
