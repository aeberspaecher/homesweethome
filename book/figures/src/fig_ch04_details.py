"""psi and f_Rsi of four junctions before and after an ETICS retrofit (Chapter 4, notebook 201)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome import details as dt
from homesweethome.assembly import Assembly, Layer
from homesweethome.materials import default_db

db = default_db()
walls = [("Bestand", Assembly([Layer(db["kalkputz"], 0.015), Layer(db["vollziegel"], 0.365),
                               Layer(db["kalkzementputz"], 0.02)]), bs.BRICK),
         ("mit 14\\,cm WDVS", Assembly([Layer(db["kalkputz"], 0.015), Layer(db["vollziegel"], 0.365),
                                        Layer(db["eps_035"], 0.14), Layer(db["kunstharzputz"], 0.005)]),
          bs.BLUE)]
fns = [("Außenecke", dt.outside_corner), ("Deckenauflager", dt.slab_edge),
       ("Balkonplatte", dt.balcony_slab), ("Fensterlaibung", dt.window_reveal)]
res = {(w, d): fn(a) for w, a, _ in walls for d, fn in fns}
for k, v in res.items():
    print(k, round(v.psi, 3), round(v.f_rsi, 2))

y = np.arange(len(fns))
fig, axes = plt.subplots(1, 2, figsize=(bs.FULL, 2.2), sharey=True)
for k, (w, _, col) in enumerate(walls):
    rs = [res[(w, d)] for d, _ in fns]
    axes[0].barh(y + (k - 0.5)*0.38, [r.psi for r in rs], 0.38, color=col, label=w)
    axes[1].barh(y + (k - 0.5)*0.38, [r.f_rsi for r in rs], 0.38, color=col)
axes[0].axvline(0, color="k", lw=0.6)
axes[1].axvline(0.70, color="k", ls="--", lw=0.8)
axes[1].text(0.69, -0.75, r"$f_{Rsi} = 0{,}70$", ha="right", fontsize=7)
axes[0].set_xlabel(r"$\psi_e$ [W/(m\,K)]")
axes[1].set_xlabel(r"$f_{Rsi}$")
axes[1].set_xlim(0.4, 1.0)
axes[0].legend(loc="lower left", fontsize=7)
for ax in axes:
    ax.tick_params(axis="y", length=0)
    bs.comma_axes(ax)
axes[0].set_yticks(y)
axes[0].set_yticklabels([d for d, _ in fns])
axes[0].invert_yaxis()
fig.tight_layout()
bs.save(fig, "ch04_details")
