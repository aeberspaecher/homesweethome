"""Climate of the book: temperatures and solar irradiation by orientation (Chapter 13)."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.climate import synthetic_year

k = synthetic_year()
mon = k.month() if callable(getattr(k, "month", None)) else k.month
m = np.arange(1, 13)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(bs.FULL, 2.4))
tage = k.hour/24
dm = k.theta_e.reshape(365, 24)
a1.fill_between(np.arange(365) + 0.5, dm.min(axis=1), dm.max(axis=1), color=bs.SKY, alpha=0.5, lw=0,
                label="Tagesspanne")
a1.plot(np.arange(365) + 0.5, dm.mean(axis=1), color=bs.BLUE, lw=0.8, label="Tagesmittel")
a1.axhline(15, color=bs.GREY, ls=":", lw=0.8)
a1.text(360, 15.5, "Heizgrenze", ha="right", fontsize=7, color=bs.GREY)
a1.set_xlim(0, 365)
a1.set_xlabel("Tag im Jahr")
a1.set_ylabel(r"Außentemperatur [\textdegree C]")
a1.legend(loc="upper left", fontsize=7)
flaechen = [("horizontal", 0, 180, "k"), (r"Dach 35\textdegree{} S\"ud", 35, 180, bs.BRICK),
            (r"S\"ud", 90, 180, bs.ORANGE), ("Ost", 90, 90, bs.GREEN), ("West", 90, 270, bs.PURPLE),
            ("Nord", 90, 0, bs.BLUE)]
for name, tilt, az, col in flaechen:
    I = k.on_surface(tilt, az)
    monthly = np.array([I[mon == j].sum() for j in m])/1000
    a2.plot(m, monthly, "o-", ms=2.5, color=col, label=f"{name} ({I.sum()/1000:.0f})")
    print(name, round(I.sum()/1000), "Okt-Apr", round(I[(mon >= 10) | (mon <= 4)].sum()/1000))
a2.set_xticks(m)
a2.set_xticklabels(["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"])
a2.set_ylabel(r"Einstrahlung [kWh/(m$^2$\,Monat)]")
a2.legend(loc="upper left", fontsize=6, ncol=2, title=r"Jahressumme in kWh/(m$^2$\,a)", title_fontsize=6)
a2.set_ylim(0, 300)
bs.comma_axes(a1, a2)
a2.set_xticklabels(["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"])
fig.tight_layout()
bs.save(fig, "ch13_klima")
for tm in (9.5, 11.0):
    kk = synthetic_year(theta_mean=tm)
    print(tm, "G", kk.degree_days(), "min", kk.theta_e.min(), "max", kk.theta_e.max(), "h>25", (kk.theta_e > 25).sum())
