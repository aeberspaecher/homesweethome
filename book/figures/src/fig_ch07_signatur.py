"""Energy signature of the example house from weekly gas readings (Chapter 7).

The "readings" come from the hourly simulation with everyday use (rooms
below 20 degC, night setback, boiler efficiency 90 %, hot water and 8 %
noise), as in Notebook 330; the line is fitted with
homesweethome.climate.energy_signature.
"""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from _houses import haus
from homesweethome.climate import synthetic_year, energy_signature, period_means
from homesweethome.heatload import heat_load
from homesweethome.simulation import simulate

klima = synthetic_year(latitude=51, longitude=10)
alltag = {"Wohnen": 21.0, "Küche": 20.0, "Arbeiten": 19.0, "Bad": 22.0, "WC": 18.0, "Flur": 16.0,
          "Eltern": 17.0, "Kind 1": 19.0, "Kind 2": 19.0, "Flur OG": 16.0}
r = simulate(haus, klima, theta_heat=alltag, setback=(3.0, (22, 6)))
eta = 0.90
P_ww = 2600/8.76/eta
rng = np.random.default_rng(330)
P_gas = (r.phi_heat.sum(axis=1)/eta + P_ww)*(1 + 0.08*rng.standard_normal(8760))
te_w = period_means(klima.hour, klima.theta_e, 168)
P_w = period_means(klima.hour, P_gas, 168)
sig = energy_signature(te_w, P_w)
hl = heat_load(haus)

fig, ax = plt.subplots(figsize=(bs.FULL, 2.6))
te = np.linspace(-14, 24, 200)
ax.plot(te_w, P_w/1000, "o", ms=3.5, mfc="none", color=bs.BRICK, label="Wochenmittel vom Gaszähler")
ax.plot(te, sig.power(te)/1000, color=bs.BLUE, label="Energiesignatur (Gerade mit Knick)")
ax.axhline(sig.P0/1000, color=bs.GREY, ls=":", lw=0.8)
ax.text(23.5, sig.P0/1000 + 0.25, "Sockel: Warmwasser", ha="right", fontsize=7.5, color=bs.GREY)
ax.axvline(sig.theta_b, color=bs.GREY, ls=":", lw=0.8)
ax.text(sig.theta_b + 0.3, 18.8, f"Heizgrenze {sig.theta_b:.1f}".replace(".", "{,}") + r"\,\si{\celsius}",
        fontsize=7.5, color=bs.GREY)
ax.plot(-12, hl.phi_HL/eta/1000, "s", color="k", ms=4.5, label=r"Normheizlast / $\eta$")
ax.plot(-12, (sig.heat_load(-12) + sig.P0)/1000, "D", color=bs.BLUE, ms=4.5, label=r"Signatur bei $-12\,\si{\celsius}$")
ax.annotate(f"Steigung $H/\\eta = {sig.H:.0f}$" + r"\,\si{\watt\per\kelvin}", xy=(0, sig.power(0)/1000),
            xytext=(-9, 3), fontsize=7.5, arrowprops=dict(arrowstyle="-", lw=0.5, color=bs.BLUE))
ax.set_xlabel(r"mittlere Außentemperatur der Woche [\si{\celsius}]")
ax.set_ylabel("Gasleistung [kW]")
ax.set_xlim(-14, 24)
ax.set_ylim(0, 20)
bs.comma_axes(ax)
ax.legend(loc="upper right", bbox_to_anchor=(1, 0.9))
fig.tight_layout()
bs.save(fig, "ch07_signatur")
print(sig.H, sig.theta_b, sig.P0, sig.heat_load(-12)*eta, hl.phi_HL)
