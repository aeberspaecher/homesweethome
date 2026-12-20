"""Ventilation: CO2 and humidity over the air flow, and heat recovery (Chapter 12)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs

# CO2 in a bedroom with two sleepers: steady state c = c_e + G/V_dot
G = 2*0.012*1e6          # 2 persons x 12 l/h CO2 while sleeping, in ppm m^3/h (l/h * 1000 /1000 m^3)
c_e = 420.0
V = np.linspace(5, 80, 200)  # m^3/h
c = c_e + 2*12.0/1000/V*1e6  # 12 l/h per sleeping person
# humidity: moisture production 2 x 40 g/h, outside 0 degC 80 % (3.9 g/m^3), inside 20 degC
x_e = 0.8*4.85
x_i = x_e + 2*40.0/V
phi = x_i/17.3
fig, (a1, a2) = plt.subplots(1, 2, figsize=(bs.FULL, 2.4))
a1.plot(V, c, color=bs.BLUE, label=r"CO$_2$ [ppm]")
a1.axhline(1000, color=bs.BLUE, ls=":", lw=0.8)
a1.text(78, 1050, "1000 ppm", ha="right", fontsize=7, color=bs.BLUE)
a1.set_xlabel(r"Außenluftvolumenstrom [m$^3$/h]")
a1.set_ylabel(r"CO$_2$-Konzentration [ppm]")
a1.set_ylim(0, 3000)
a1b = a1.twinx()
a1b.plot(V, 100*np.minimum(phi, 1), color=bs.BRICK)
a1b.axhline(60, color=bs.BRICK, ls=":", lw=0.8)
a1b.set_ylabel(r"relative Feuchte bei 20\,\textdegree C [\%]", color=bs.BRICK)
a1b.set_ylim(0, 100)
a1.tick_params(right=False)
Vh = 322*0.4                       # m^3/h, air change 0.4 per hour in the example house
Q0 = 0.34*Vh*3825*24/1000          # kWh/a ventilation heat loss over the heating season (G20/15)
systeme = [("Fenster", 1.0, 0.0), ("Abluft", 1.0, 0.15), (r"WRG 80\,\%", 0.2, 0.35)]
x = np.arange(len(systeme))
Qs = [Q0*f for _, f, _ in systeme]
Ws = [p*Vh*8760/1000 for _, _, p in systeme]
a2.bar(x, Qs, 0.6, color=bs.BRICK, label="Lüftungswärmeverlust")
a2.bar(x, Ws, 0.6, bottom=Qs, color=bs.BLUE, label="Ventilatorstrom")
a2.set_xticks(x)
a2.set_ylabel("Energie [kWh/a]")
a2.set_ylim(0, 5600)
a2.legend(loc="upper right", fontsize=7)
bs.comma_axes(a1, a2)
a2.set_xticks(x)
a2.set_xticklabels([n for n, _, _ in systeme])
fig.tight_layout()
bs.save(fig, "ch12_lueftung")
print("V for 1000ppm", 2*12/1000/(1000-c_e)*1e6, "phi at 30", (x_e + 80/30)/17.3, "Q", Qs, "W", Ws)
