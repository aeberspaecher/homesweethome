"""U-value and saving against insulation thickness (Chapter 1)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.assembly import Assembly, Layer
from homesweethome.materials import default_db

db = default_db()
base = [Layer(db["kalkputz"], 0.015), Layer(db["vollziegel"], 0.365), Layer(db["kalkzementputz"], 0.020)]
d = np.linspace(1e-4, 0.30, 121)
fig, axes = plt.subplots(1, 2, figsize=(bs.FULL, 2.3))
for key, label in [("pir_024", r"$\lambda = 0{,}024$"), ("mineralwolle_035", r"$\lambda = 0{,}035$"),
                   ("holzfaser_040", r"$\lambda = 0{,}040$")]:
    U = np.array([Assembly(base + [Layer(db[key], di)]).U for di in d])
    axes[0].plot(100*d, U, label=label)
    axes[1].plot(100*d, U**2/db[key].lambda_/100, label=label)
axes[0].set_xlabel("Dämmdicke [cm]")
axes[0].set_ylabel(r"$U$ [W/(m$^2$\,K)]")
axes[0].set_ylim(0, 1.6)
axes[0].legend()
axes[1].set_xlabel("Dämmdicke [cm]")
axes[1].set_ylabel(r"$-\mathrm{d}U/\mathrm{d}d$ [W/(m$^2$\,K\,cm)]")
axes[1].set_yscale("log")
for ax, t in zip(axes, ("(a)", "(b)")):
    ax.set_title(t)
bs.comma_axes(axes[0])
fig.tight_layout()
bs.save(fig, "ch01_insulation")
