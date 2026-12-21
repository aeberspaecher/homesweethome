"""PV and heat pump in the renovated example house (Chapter 11, Notebook 411):
monthly generation and demand, self-consumption and autarky."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from _houses import saniert
from homesweethome import pv
from homesweethome.climate import synthetic_year
from homesweethome.constants import DHW_DEMAND, DHW_TEMPERATURE
from homesweethome.hvac import HeatPump, HeatingCurve, seasonal_performance
from homesweethome.simulation import simulate

klima = synthetic_year(latitude=51, longitude=10)
wp = HeatPump(phi_nominal=5000)
heizen = seasonal_performance(simulate(saniert, klima), wp, HeatingCurve(45, 38, -12))["electricity"]/1000
cop_ww = np.asarray(wp.cop(DHW_TEMPERATURE, klima.theta_e))
ww = np.zeros(8760)
q_ww = DHW_DEMAND*saniert.heated_area/365
for tag in range(365):
    for h in (11, 12, 13):
        ww[24*tag + h] = q_ww/3/cop_ww[24*tag + h]
haushalt = pv.household_load(3500.0)
bedarf = heizen + ww + haushalt
erz = pv.pv_power(klima, 8.0)
monat = klima.month()
m = np.arange(1, 13)

fig, (a1, a2) = plt.subplots(1, 2, figsize=(bs.FULL, 2.5), gridspec_kw={"width_ratios": [1.3, 1]})
s = lambda x: np.array([x[monat == k].sum() for k in m])
a1.bar(m - 0.2, s(erz), 0.4, color=bs.YELLOW, label=r"PV, 8\,kWp")
a1.bar(m + 0.2, s(haushalt), 0.4, color=bs.GREY, label="Haushalt")
a1.bar(m + 0.2, s(ww), 0.4, bottom=s(haushalt), color=bs.SKY, label="Warmwasser")
a1.bar(m + 0.2, s(heizen), 0.4, bottom=s(haushalt) + s(ww), color=bs.BLUE, label="Heizen")
a1.set_xticks(m, ["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"])
a1.tick_params(axis="x", length=0)
a1.set_ylabel(r"kWh im Monat")
a1.legend(fontsize=6.5, loc="upper left", ncol=2)
a1.set_ylim(0, 1500)
a1.set_title("(a)")

kwp = np.arange(2, 16, 1.0)
for spk, ls in [(0, "-"), (10, "--")]:
    ev, au = [], []
    for g in kwp:
        r = pv.self_consumption(pv.pv_power(klima, g), bedarf, battery_kWh=spk)
        ev.append(100*r["self_consumption_rate"]); au.append(100*r["autarky"])
    a2.plot(kwp, ev, color=bs.BLUE, ls=ls)
    a2.plot(kwp, au, color=bs.BRICK, ls=ls)
a2.text(14.5, 20, "Eigenverbrauch", color=bs.BLUE, ha="right", fontsize=7)
a2.text(14.5, 62, "Autarkie", color=bs.BRICK, ha="right", fontsize=7)
a2.plot([], [], color="k", ls="-", label="ohne Speicher")
a2.plot([], [], color="k", ls="--", label=r"10\,kWh Speicher")
a2.legend(fontsize=6.5, loc="upper center")
a2.set_xlabel("PV-Leistung [kWp]")
a2.set_ylabel(r"Anteil [\%]")
a2.set_ylim(0, 100)
a2.set_title("(b)")
fig.tight_layout()
bs.save(fig, "ch11_pv")
for spk in (0, 10):
    r = pv.self_consumption(erz, bedarf, battery_kWh=spk)
    print(spk, r["self_consumption_rate"], r["autarky"], erz.sum(), bedarf.sum())
