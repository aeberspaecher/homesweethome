"""Radiator types of DIN EN 442: output by height and output at low temperature (Chapter 9)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.constants import RADIATOR_EXPONENT
from homesweethome.hvac import Emitter
from homesweethome.hvac.emitters import radiator_catalogue

fig, (a1, a2) = plt.subplots(1, 2, figsize=(bs.FULL, 2.5))
for typ, col in zip(("10", "11", "21", "22", "33"), (bs.GREY, bs.SKY, bs.BLUE, bs.ORANGE, bs.BRICK)):
    rows = [r for r in radiator_catalogue() if r["type"] == typ]
    a1.plot([1000*r["height"] for r in rows], [r["phi_n"]/1000 for r in rows], "o-", ms=2.5, color=col, label=f"Typ {typ}")
a1.set_xlabel(r"Bauhöhe [mm]")
a1.set_ylabel(r"$\Phi_\mathrm{n}$ je Meter [kW/m]")
a1.set_ylim(0, 3.6)
a1.legend(loc="upper left")
names = {"fussbodenheizung": "Fußboden", "badheizkoerper": "Bad", "plattenheizkoerper": "Platte, Glieder",
         "konvektor": "Konvektor"}
tv = np.arange(30, 76)
for (kind, name), col in zip(names.items(), (bs.BLUE, bs.PURPLE, bs.ORANGE, bs.GREY)):
    e = Emitter.radiator(1.0, kind)
    n = f"{RADIATOR_EXPONENT[kind]:.2f}".replace(".", "{,}")
    a2.plot(tv, [e.output(t, t - 7) for t in tv], color=col, label=f"{name}, $n = {n}$")
    print(kind, round(float(e.output(45, 38)), 3))
a2.set_xlabel(r"Vorlauf [\textdegree C], Spreizung 7 K")
a2.set_ylabel(r"$\Phi/\Phi_\mathrm{n}$")
a2.set_ylim(0, 1.1)
a2.legend(loc="upper left")
bs.comma_axes(a1, a2)
fig.tight_layout()
bs.save(fig, "ch09_typen")
