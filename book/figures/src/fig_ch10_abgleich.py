"""Hydraulic balancing of two radiators, without and with balancing (Chapter 10)."""
import matplotlib.pyplot as plt

import bookstyle as bs
from homesweethome.hvac import Emitter, HydraulicNetwork, Pipe, Pump, Source, Valve
from homesweethome.hvac.schematic import draw_network

bs.schematic_style()


def zwei_heizkoerper(kv_nah, kv_fern, kopf):
    net = HydraulicNetwork()
    net.add_branch("Pumpe", "R", "V", Pump(H0=4, Q0=2.6, mode="constant", setting=kopf),
                   source=Source(55.0, name="Kessel"))
    net.add_branch("nah", "V", "R", Pipe(4.0, 0.013, zeta=4), Valve(kv_nah), emitter=Emitter.radiator(2000, name="nah"))
    net.add_branch("Leitung hin", "V", "F", Pipe(25.0, 0.013, zeta=6))
    net.add_branch("fern", "F", "F2", Pipe(4.0, 0.013, zeta=4), Valve(kv_fern),
                   emitter=Emitter.radiator(2000, name="fern"))
    net.add_branch("Leitung zurück", "F2", "R", Pipe(25.0, 0.013, zeta=6))
    return net


FAELLE = [("ohne Abgleich: beide kv = 1,0, Pumpe 1,5 m", 1.0, 1.0, 1.5),
          ("abgeglichen: nah kv = 0,45, Pumpe 0,5 m", 0.45, 1.0, 0.5)]
if __name__ == "__main__":
    lay = {"nodes": {"R": (2, 0), "V": (2, 2.5), "F": (13, 2.5), "F2": (13, 0)},
           "paths": {"Pumpe": [(0, 0), (0, 2.5)], "nah": [(5.5, 2.5), (5.5, 0)]}}
    fig, axs = plt.subplots(2, 1, figsize=(bs.FULL, 3.6))
    for ax, (titel, kn, kf, h) in zip(axs, FAELLE):
        net = zwei_heizkoerper(kn, kf, h)
        r = net.solve()
        sm = draw_network(ax, net, lay, r, tlim=(35, 55), size=0.6)
        ax.set_title(titel, fontsize=8)
        print(titel, {k: (round(r.flow[k]*1000), round(r.theta_out[k], 1), round(-r.heat[k])) for k in ("nah", "fern")},
              "pump", round(r.flow["Pumpe"]*1000), round(r.pump_power["Pumpe"], 1), "R", round(r.theta["R"], 1))
    fig.colorbar(sm, ax=axs, orientation="vertical", shrink=0.5, aspect=20, pad=0.02,
                 label="Wassertemperatur [°C]")
    bs.save(fig, "ch10_abgleich")
