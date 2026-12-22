"""Three pipe rings under a cellar ceiling, seen from above: how to tell them apart (Chapter 10)."""
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import patches

import bookstyle as bs
from homesweethome.hvac import Emitter, HydraulicNetwork, Pipe, Pump, Source, Valve
from homesweethome.hvac.schematic import draw_network

bs.schematic_style()
N = 5
D = (0.025, 0.020, 0.020, 0.016, 0.013)       # supply towards radiator 1 to 5
GAP = 0.8                                      # between the two pipes of the ring
A, B = 10.0, 8.0                               # ring of the supply
# where the radiators hang: point on the supply ring, outward normal, direction of the water
PLACES = [((0.0, 5.4), (-1, 0), (0, 1)), ((2.4, B), (0, 1), (1, 0)), ((7.0, B), (0, 1), (1, 0)),
          ((A, 5.0), (1, 0), (0, -1)), ((7.6, 0.0), (0, -1), (-1, 0))]
CORNERS = {1: (0.0, B), 3: (A, B), 4: (A, 0.0)}          # corner before radiator k


def inner(p, along=0.0, k=0):
    """Point on the inner ring next to a point of the outer one."""
    (x, y), (nx, ny), (tx, ty) = p, PLACES[k][1], PLACES[k][2]
    return (x - GAP*nx + along*tx, y - GAP*ny + along*ty)


def ring(kind):
    """Network and layout of a ring: 'zweirohr', 'tichelmann' or 'einrohr'."""
    net = HydraulicNetwork()
    net.add_branch("Kessel", "R", "V", Pump(H0=6, Q0=4, mode="constant", setting=2.0), source=Source(60.0, name=" "))
    nodes, paths = {"V": (0.0, 2.6), "R": (GAP, 2.6)}, {"Kessel": [(GAP, 1.6), (0.0, 1.6)]}
    corner_in = {1: (GAP, B - GAP), 3: (A - GAP, B - GAP), 4: (A - GAP, GAP)}
    prev = "V"
    for k in range(N):
        p, n, t = PLACES[k]
        v, r = f"v{k}", f"r{k}"
        nodes[v] = p
        end = inner(p, 0.9, k) if kind != "einrohr" else (p[0] + 1.1*t[0], p[1] + 1.1*t[1])
        nodes[r] = end
        net.add_branch(f"VL {k}", prev, v, Pipe(6.0, D[k] if kind != "einrohr" else D[0]))
        paths[f"VL {k}"] = [CORNERS[k]] if k in CORNERS else []
        far = [(p[0] + 1.5*n[0], p[1] + 1.5*n[1]),
               (p[0] + 1.5*n[0] + (0.9 if kind != "einrohr" else 1.1)*t[0],
                p[1] + 1.5*n[1] + (0.9 if kind != "einrohr" else 1.1)*t[1])]
        net.add_branch(f"HK {k + 1}", v, r, Pipe(3.0, 0.013, zeta=6), Valve(0.4 if kind != "einrohr" else 1.2),
                       emitter=Emitter.radiator(1500.0, name=str(k + 1)))
        paths[f"HK {k + 1}"] = far
        if kind == "einrohr":
            net.add_branch(f"Bypass {k}", v, r, Pipe(0.5, D[0], zeta=60.0))
            prev = r
            continue
        prev = v
        if kind == "zweirohr":
            net.add_branch(f"RL {k}", r, f"r{k - 1}" if k else "R", Pipe(6.0, D[k]))
            paths[f"RL {k}"] = [corner_in[k]] if k in corner_in else []
        elif k:
            net.add_branch(f"RL {k}", f"r{k - 1}", r, Pipe(6.0, D[N - k]))
            paths[f"RL {k}"] = [corner_in[k]] if k in corner_in else []
    if kind != "zweirohr":
        net.add_branch("Heim", f"r{N - 1}", "R", Pipe(4.0, D[0]))
        y = GAP if kind == "tichelmann" else 0.0
        nodes["R"] = (GAP + 1.0, 2.6)
        paths["Kessel"] = [(GAP + 1.0, 1.6), (0.0, 1.6)]
        paths["Heim"] = [(GAP + 1.0, y)]
    return net, {"nodes": nodes, "paths": paths}


if __name__ == "__main__":
    fig, axs = plt.subplots(1, 3, figsize=(bs.FULL, 2.15))
    for ax, (kind, title) in zip(axs, {"zweirohr": "Zweirohr, Rücklauf kehrt um", "tichelmann": "Tichelmann",
                                       "einrohr": "Einrohr"}.items()):
        net, lay = ring(kind)
        res = net.solve()
        ax.add_patch(patches.Rectangle((-2.2, -2.2), A + 4.4, B + 4.4, fc="#F6F3EC", ec="0.6", lw=0.8, zorder=0))
        draw_network(ax, net, lay, res, labels=False, tlim=(52, 61), size=0.95, lw=3.0, by_diameter=True)
        for k, (p, n, _) in enumerate(PLACES):
            t = PLACES[k][2]
            ax.text(p[0] + 3.0*n[0] + 0.5*t[0], p[1] + 3.0*n[1] + 0.5*t[1], str(k + 1), ha="center", va="center",
                    fontsize=8)
        ax.text(lay["nodes"]["R"][0]/2 + 1.6, 1.6, "Kessel", ha="left", va="center", fontsize=6.5)
        ax.set_title(title, fontsize=8.5)
        print(kind, {k: round(1000*q) for k, q in res.flow.items() if k.startswith("HK")}, np.round(res.theta["R"], 1))
    bs.save(fig, "ch10_ringe")
