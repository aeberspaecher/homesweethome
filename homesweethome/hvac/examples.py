"""Example heating systems.

`etagenanlage` is an existing system of a kind found in many renovated
houses (based on a reader's system; all sizes are estimates):

* a wall-hung condensing boiler with an internal, flow-controlled pump,
* a hydraulic separator (Weiche) with a common supply and return header,
* circuit HK1 with its own pump for the radiators of the first floor; one
  radiator there sits on a one-pipe valve block (Einrohr-Hahnblock) whose
  bypass feeds the riser to the second floor, where further radiators hang
  in parallel (two-pipe),
* circuit HK2 with a three-way mixing valve and a pump for the underfloor
  heating of the ground floor and two radiators on its manifold.

The parameters are chosen so that the model reproduces the reported
behaviour qualitatively: with the HK1 pump on its maximum constant pressure
the circuits draw several times the boiler flow, return water mixes into
the supply in the separator, and the separator temperature falls well below
the boiler's supply temperature; with a low constant-pressure setting the
separator temperature rises again.
"""

from .emitters import Emitter
from .hydraulics import HydraulicNetwork, Pipe, Pump, Source, Valve

#: Reported operating values of the reader's system (one operating state).
ETAGENANLAGE_MESSWERTE = {
    "theta_boiler_supply": 47.1,   # Vorlauf am Wärmeerzeuger, degC
    "theta_separator": 33.8,       # Temperaturfühler Weiche, HK1-Pumpe auf Maximum, degC
    "theta_return": 28.4,          # gemeinsamer Rücklauf, degC
    "phi_burner": 7400.0,          # Brennerleistung bei 31 % Modulation, W
    "theta_hk2_set": 41.0,         # Vorlaufsoll gemischter Kreis HK2, degC
}

#: Heads in m assumed for the constant-pressure settings of the HK1 circulator.
HK1_SETTINGS = {"CP1": 1.5, "CP2": 2.5, "CPmax": 4.0}


def etagenanlage(hk1="CPmax", hk2_head=1.5, boiler_flow=0.42, theta_boiler=47.1,
                 theta_hk2=41.0, theta_room=20.0, phi_boiler_max=24000.0, separator=True):
    """Storey-wise system with hydraulic separator and one-pipe bypass (see module docstring).

    Parameters
    ----------
    hk1 : str or float
        Setting of the HK1 pump: "CP1", "CP2", "CPmax" (constant pressure, head
        from HK1_SETTINGS) or a head in m.
    hk2_head : float
        Constant-pressure head of the HK2 pump in m.
    boiler_flow : float
        Flow of the boiler's internal pump in m^3/h.
    theta_boiler : float
        Supply temperature set at the boiler, degC.
    theta_hk2 : float
        Supply set point of the mixed circuit HK2, degC.
    theta_room : float
        Room temperature of all heated rooms, degC.
    separator : bool
        False joins the boiler directly to the headers without a separator
        (for comparison: then the boiler pump and the circuit pumps work in series).

    Returns
    -------
    HydraulicNetwork
    """
    H1 = HK1_SETTINGS[hk1] if isinstance(hk1, str) else float(hk1)
    net = HydraulicNetwork("Etagenanlage mit Weiche (Bestand)")
    cu15, cu18, cu22, cu28 = 0.013, 0.016, 0.020, 0.026
    # primary circuit: boiler with internal pump, separator
    net.add_branch("Kessel", "WR", "WV", Pipe(6.0, cu22, zeta=8.0),
                   Pump(H0=6.0, Q0=1.6, mode="flow", setting=boiler_flow, name="Kesselpumpe"),
                   source=Source(theta_boiler, phi_boiler_max, "Brennwertkessel"))
    if separator:
        net.add_branch("Weiche", "WV", "WR", Valve(40.0))
    net.add_branch("Vorlauf Sammler", "WV", "V", Pipe(1.5, cu28, zeta=2.0))
    net.add_branch("Rücklauf Sammler", "R", "WR", Pipe(1.5, cu28, zeta=2.0))
    # HK1: first floor, one-pipe valve block feeding the second floor
    net.add_branch("HK1 Pumpe", "V", "V1", Pipe(4.0, cu22, zeta=4.0),
                   Pump(H0=4.0, Q0=2.6, mode="constant", setting=H1, eta_max=0.22, name="HK1"))
    for k, phi in enumerate([3000.0, 2600.0, 2200.0], start=1):
        net.add_branch(f"1.OG HK{k}", "V1", "R1", Pipe(10.0, cu15, zeta=6.0), Valve(0.45),
                       emitter=Emitter.radiator(phi, name=f"1.OG HK{k}"), theta_room=theta_room)
    net.add_branch("Hahnblock Zuleitung", "V1", "H1", Pipe(6.0, cu18, zeta=3.0))
    net.add_branch("Hahnblock Heizkörper", "H1", "H2", Valve(0.6),
                   emitter=Emitter.radiator(2000.0, name="1.OG Einrohr"), theta_room=theta_room)
    net.add_branch("Hahnblock Bypass", "H1", "H2", Valve(1.2))
    net.add_branch("Steigleitung 2.OG", "H2", "V2", Pipe(8.0, cu18, zeta=4.0))
    for k, phi in enumerate([2400.0, 2000.0, 1600.0], start=1):
        net.add_branch(f"2.OG HK{k}", "V2", "R2", Pipe(8.0, cu15, zeta=6.0), Valve(0.45),
                       emitter=Emitter.radiator(phi, name=f"2.OG HK{k}"), theta_room=theta_room)
    net.add_branch("Rücklauf 2.OG", "R2", "R1", Pipe(8.0, cu18, zeta=4.0))
    net.add_branch("HK1 Rücklauf", "R1", "R", Pipe(4.0, cu22, zeta=3.0))
    # HK2: mixed circuit, underfloor heating and two radiators on the manifold
    net.add_mixer("Mischer HK2", "V", "FR", "M", kvs=2.5, theta_set=theta_hk2)
    net.add_branch("HK2 Pumpe", "M", "F", Pipe(3.0, cu22, zeta=4.0),
                   Pump(H0=6.0, Q0=3.0, mode="constant", setting=hk2_head, eta_max=0.22, name="HK2"))
    for k in (1, 2):
        net.add_branch(f"FBH Kreis {k}", "F", "FR", Pipe(70.0, 0.012, roughness="kunststoff"),
                       Valve(1.5), emitter=Emitter.underfloor(30.0, 60.0, 40.0, 33.0, theta_room,
                                                             name=f"FBH {k}"),
                       theta_room=theta_room)
    for k, phi in enumerate([2000.0, 1600.0], start=1):
        net.add_branch(f"EG HK{k}", "F", "FR", Pipe(6.0, cu15, zeta=6.0), Valve(0.35),
                       emitter=Emitter.radiator(phi, name=f"EG HK{k}"), theta_room=theta_room)
    net.add_branch("HK2 Rücklauf", "FR", "R", Pipe(3.0, cu22, zeta=3.0))
    return net
