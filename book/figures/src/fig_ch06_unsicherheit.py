"""Uncertainty of the design heat load of the example house (Chapter 6,
Notebook 301): Monte Carlo distribution and what a measurement narrows."""
import numpy as np
import matplotlib.pyplot as plt

import bookstyle as bs
from _houses import haus
from homesweethome.heatload import heat_load
from homesweethome.uncertainty import heat_load_samples, lognormal, sample, uniform

N = 1500
k = {name: c.U for name, c in haus.constructions.items()}
roh = sample({
    "lambda_hlz": lognormal(0.58, 0.20),
    "fenster": lognormal(k["fenster"], 0.10),
    "oberste_decke": lognormal(k["oberste_decke"], 0.25),
    "bodenplatte": lognormal(k["bodenplatte"], 0.15),
    "n50": lognormal(6.0, 0.35),
    "delta_U_tb": uniform(0.05, 0.15),
}, n=N, seed=1)


def wand_U(lam):
    R_rest = 1/k["aussenwand"] - 0.30/0.58
    return 1/(R_rest + 0.30/lam)


def lasten(s):
    e = {"aussenwand": wand_U(s["lambda_hlz"]), **{n: v for n, v in s.items() if n != "lambda_hlz"}}
    return heat_load_samples(haus, e)/1000


def mit(**neu):
    s = dict(roh)
    s.update(sample(neu, n=N, seed=2))
    return lasten(s)


phi = lasten(roh)
nominal = heat_load(haus).phi_HL/1000
faelle = [("ohne Messung", phi),
          ("Blower-Door", mit(n50=lognormal(6.0, 0.10))),
          ("Ziegel bekannt", mit(lambda_hlz=lognormal(0.58, 0.05))),
          ("beides", mit(n50=lognormal(6.0, 0.10), lambda_hlz=lognormal(0.58, 0.05)))]

fig, (a1, a2) = plt.subplots(1, 2, figsize=(bs.FULL, 2.4), gridspec_kw={"width_ratios": [1.2, 1]})
p5, p50, p95 = np.percentile(phi, [5, 50, 95])
a1.hist(phi, bins=40, color=bs.SKY, alpha=0.8)
a1.axvspan(p5, p95, color=bs.BLUE, alpha=0.08, lw=0)
a1.axvline(nominal, color="k", lw=0.8)
for v, t in ((p5, "5\\,\\%"), (p95, "95\\,\\%")):
    a1.axvline(v, color=bs.BLUE, ls="--", lw=0.8)
    a1.text(v, a1.get_ylim()[1]*0.97, " " + t, fontsize=7, va="top", color=bs.BLUE)
a1.text(nominal + 0.1, a1.get_ylim()[1]*0.97, r"Nennwerte", fontsize=7, va="top", bbox=dict(facecolor="white", edgecolor="none", pad=0.5))
a1.set_xlabel("Heizlast [kW]")
a1.set_ylabel(f"Anzahl von {N}")
a1.set_title("(a)")
y = np.arange(len(faelle))
for i, (name, v) in enumerate(faelle):
    a, q1, m, q3, b = np.percentile(v, [5, 25, 50, 75, 95])
    a2.plot([a, b], [i, i], color=bs.BLUE, lw=1)
    a2.add_patch(plt.Rectangle((q1, i - 0.22), q3 - q1, 0.44, facecolor=bs.SKY, edgecolor=bs.BLUE, lw=0.6))
    a2.plot([m, m], [i - 0.22, i + 0.22], color="k", lw=0.8)
    a2.text(b + 0.2, i, r"%s\,kW" % f"{b - a:.1f}".replace(".", "{,}"), va="center", fontsize=7)
    print(name, round(a, 1), round(b, 1), round(b - a, 1))
a2.set_yticks(y, [n for n, _ in faelle], fontsize=7.5)
a2.invert_yaxis()
a2.tick_params(axis="y", length=0)
a2.set_xlabel(r"Heizlast [kW], 90-\%-Bereich")
a2.set_xlim(min(p5, 12) - 0.5, p95 + 2.2)
a2.set_title("(b)")
bs.comma_axes(a1)
fig.tight_layout()
bs.save(fig, "ch06_unsicherheit")
print("nominal", nominal, p5, p50, p95)
