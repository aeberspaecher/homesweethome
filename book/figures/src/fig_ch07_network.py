"""Heating failure and load duration curve from the RC network (Chapter 7)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from _houses import haus, saniert
from homesweethome.climate import ClimateData, synthetic_year
from homesweethome.heatload import heat_load
from homesweethome.simulation import BuildingModel, simulate, time_constant

n = 24*5
z = np.zeros(n)
kalt = ClimateData(hour=np.arange(n) + 0.5, theta_e=np.full(n, -5.0), phi_e=z + 0.8, beam=z, diffuse=z)
klima = synthetic_year()
fig, (a1, a2) = plt.subplots(1, 2, figsize=(bs.FULL, 2.3))
for (name, b), col in zip([("Bestand", haus), ("saniert", saniert)], [bs.BRICK, bs.BLUE]):
    m = BuildingModel(b)
    r = simulate(m, kalt, heating=False, internal_gains=0.0, warmup_days=0, theta0=20.0)
    mittel = (r.theta_air*r.area).sum(axis=1)/r.area.sum()
    a1.plot(r.hour/24, mittel, color=col, label=rf"{name}, $\tau = {time_constant(m):.0f}$\,h")
    y = simulate(m, klima)
    P = np.sort(y.phi_heat.sum(axis=1))[::-1]/1000
    a2.plot(np.arange(len(P)), P, color=col, label=name)
    a2.axhline(heat_load(b).phi_HL/1000, color=col, ls="--", lw=0.8)
a1.set_xlabel("Tage nach Heizungsausfall")
a1.set_ylabel(r"mittlere Raumluft [\textdegree C]")
a1.legend(loc="upper right")
a2.set_xlabel("Stunden im Jahr")
a2.set_ylabel("Heizleistung [kW]")
a2.set_xlim(0, 8760)
a2.legend(loc="upper right")
bs.comma_axes(a1, a2)
fig.tight_layout()
bs.save(fig, "ch07_network")
