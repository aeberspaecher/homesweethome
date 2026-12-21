"""Reduced RC elements against the exact wall: frequency and step response (Chapter 3)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.assembly import Assembly, Layer
from homesweethome.materials import default_db
from homesweethome.network import ThermalNetwork
from homesweethome import transient as tr

DAY = 86400.0
db = default_db()
wall = Assembly([Layer(db["gipsputz"], 0.015), Layer(db["ks_1800"], 0.175),
                 Layer(db["eps_035"], 0.16), Layer(db["kunstharzputz"], 0.005)])
periods = np.logspace(np.log10(3*3600), np.log10(60*DAY), 80)
net, _ = tr.assembly_network(wall, dx=0.005)
t = np.arange(0, 4*DAY + 1, 600.0)
step = np.where(t > 0, 1.0, 0.0)
ref = net.simulate(t, {"i": 0.0, "e": step}, T0=0.0, theta=1.0)["si"]/wall.R_si

fig, axes = plt.subplots(1, 2, figsize=(bs.FULL, 2.3))
axes[0].loglog(periods/3600, [abs(tr.dynamic_characteristics(wall, P).Y_ie) for P in periods],
               "k", lw=2.0, label="exakt")
axes[1].plot(t/DAY, ref/wall.U, "k", lw=2.0, label="exakt")
for order, colour in zip((1, 2, 3), (bs.ORANGE, bs.GREEN, bs.BLUE)):
    el = tr.reduce(wall, order=order)
    axes[0].loglog(periods/3600, [abs(el.characteristics(P, unwrap=False).Y_ie) for P in periods],
                   color=colour, lw=1.0, label=f"Ordnung {order}")
    small = ThermalNetwork()
    names = el.add_to(small, "i", "e", "w")
    r = small.simulate(t, {"i": 0.0, "e": step}, T0=0.0, theta=1.0)
    axes[1].plot(t/DAY, r[names[0]]/el.R[0]/wall.U, color=colour, lw=1.0)
axes[0].axvline(24, color="0.6", lw=0.5, ls=":")
axes[0].axvline(72, color="0.6", lw=0.5, ls=":")
axes[0].set_xlabel("Periode [h]")
axes[0].set_ylabel(r"$|Y_{ie}|$ [W/(m$^2$\,K)]")
axes[0].legend(fontsize=7)
axes[1].set_xlabel("Zeit [d]")
axes[1].set_ylabel(r"$q_\mathrm{i}/(U\,\Delta\theta_\mathrm{e})$")
axes[0].set_title("(a)")
axes[1].set_title("(b)")
bs.comma_axes(axes[1])
fig.tight_layout()
bs.save(fig, "ch03_reduction")
