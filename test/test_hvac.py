import numpy as np
import pytest

from homesweethome.constants import CP_WATER, RHO_WATER
from homesweethome.hvac import Emitter, HeatingCurve, HeatPump, HydraulicNetwork, Pipe, Pump, Source, Valve
from homesweethome.hvac.emitters import DT_N, log_mean_excess
from homesweethome.hvac.examples import etagenanlage
from homesweethome.hvac.heat_pump import cop_carnot
from homesweethome.hvac.hydraulics import primary_fraction, separator_mixing

G = 9.81


def test_log_mean_and_rating():
    assert np.isclose(DT_N, 10/np.log(55/45))
    assert np.isclose(log_mean_excess(40, 40, 20), 20.0)
    r = Emitter.radiator(1000.0)
    assert np.isclose(r.output(75, 65, 20), 1000.0)
    # 55/45/20 by hand: dT = 10/ln(35/25)
    assert np.isclose(r.output(55, 45, 20), 1000*((10/np.log(35/25))/DT_N)**1.3)


def test_log_mean_of_numbers_and_of_arrays_agree():
    v, r = np.array([70.0, 50.0, 40.0, 19.0, 60.0]), np.array([55.0, 50.0, 19.0, 18.0, 59.9999999999])
    assert np.allclose(log_mean_excess(v, r, 20.0), [log_mean_excess(a, b, 20) for a, b in zip(v, r, strict=True)],
                       rtol=1e-12)


def test_emitter_outlet_and_supply_are_consistent():
    r = Emitter.radiator(1500.0)
    flow = r.design_flow(55, 45)
    t_out, phi = r.outlet(55.0, flow)
    assert np.isclose(t_out, 45.0, atol=1e-6)
    assert np.isclose(phi, RHO_WATER*CP_WATER*flow*10)
    assert np.isclose(r.required_supply(phi, spread=10.0), 55.0, atol=1e-6)


def test_heating_curve_design_point_and_load():
    c = HeatingCurve(55, 45, -12, 20, 1.3)
    assert np.allclose(c.supply_return(-12.0), (55, 45))
    assert c.supply(16.0) == 20.0
    # at half load the emitter delivers half its design output
    r = Emitter.from_design(1000.0, 55, 45, 20, 1.3)
    tv, tr = c.supply_return(4.0)
    assert np.isclose(r.output(tv, tr, 20), 500.0, rtol=1e-6)
    assert np.isclose(tv - tr, 5.0)
    assert np.isclose(c.slope(), 35/32)


def loop(pump, kv):
    net = HydraulicNetwork()
    net.add_branch("pumpe", "a", "b", pump)
    net.add_branch("ventil", "b", "a", Valve(kv))
    return net


def test_operating_point_constant_pressure():
    kv = 1.0
    r = loop(Pump(H0=6, Q0=3, mode="constant", setting=2.0), kv).solve()
    # Delta p = rho g H = 1 bar (Q/kv)^2
    Q = kv*np.sqrt(RHO_WATER*G*2.0/1e5)
    assert np.isclose(r.flow["ventil"], Q, rtol=1e-4)


def test_operating_point_max_curve_and_parallel_valves():
    kv, H0, Q0 = 0.8, 4.0, 2.5
    net = HydraulicNetwork()
    net.add_branch("pumpe", "a", "b", Pump(H0=H0, Q0=Q0))
    net.add_branch("v1", "b", "a", Valve(kv/2))
    net.add_branch("v2", "b", "a", Valve(kv/2))
    r = net.solve()
    k = 1e5/(RHO_WATER*G*kv**2)
    Q = np.sqrt(H0/(H0/Q0**2 + k))
    assert np.isclose(r.flow["pumpe"], Q, rtol=1e-4)
    assert np.isclose(r.flow["v1"], Q/2, rtol=1e-4)


def test_pipe_laminar_by_hand():
    p = Pipe(10.0, 0.01)
    Q = 1e-6                          # Re = v d / nu << 2000
    v = Q/(np.pi*0.01**2/4)
    Re = v*0.01/0.658e-6
    assert np.isclose(p.dp(Q), 64/Re*10/0.01*RHO_WATER*v**2/2)


def separator_net(primary, head):
    net = HydraulicNetwork()
    net.add_branch("kessel", "WR", "WV", Pump(mode="flow", setting=primary), source=Source(60.0))
    net.add_branch("weiche", "WV", "WR", Valve(40.0))
    net.add_branch("kreis", "WV", "WR", Pump(H0=6, Q0=3, mode="constant", setting=head), Valve(1.0),
                   emitter=Emitter.radiator(6000.0))
    return net


def test_separator_mixing_and_energy_balance():
    r = separator_net(0.3, 2.0).solve()
    Vs = r.flow["kreis"]
    assert Vs > 0.3
    assert np.isclose(r.flow["weiche"], 0.3 - Vs, rtol=1e-6)
    t_ret = r.theta_out["kreis"]
    assert np.isclose(r.theta["WV"], separator_mixing(60.0, t_ret, 0.3, Vs), atol=1e-6)
    assert np.isclose(primary_fraction(60.0, t_ret, r.theta["WV"]), 0.3/Vs)
    assert np.isclose(r.heat["kessel"], -r.heat["kreis"], rtol=1e-6)
    # primary flow larger than secondary: the circuit gets the boiler temperature
    r2 = separator_net(1.5, 1.0).solve()
    assert r2.flow["kreis"] < 1.5 and np.isclose(r2.theta["WV"], 60.0)


def test_mixer_reaches_setpoint():
    r = etagenanlage("CP1", theta_boiler=55.0, theta_hk2=38.0).solve()
    assert np.isclose(r.theta["M"], 38.0, atol=0.05)
    assert 0 < r.mixers["Mischer HK2"] < 1


def test_example_system_pump_setting():
    """Higher HK1 pump head: more secondary flow, colder separator, more pump power."""
    lo = etagenanlage("CP1").solve()
    hi = etagenanlage("CPmax").solve()
    sec = lambda r: r.flow["Vorlauf Sammler"]
    assert sec(hi) > sec(lo) > r_flow(lo, "Kessel")
    assert hi.theta["WV"] < lo.theta["WV"] < 47.1
    assert hi.pump_power["HK1 Pumpe"] > lo.pump_power["HK1 Pumpe"]
    # energy balance: boiler heat = emitter heat
    emit = -sum(v for k, v in hi.heat.items() if k != "Kessel")
    assert np.isclose(hi.heat["Kessel"], emit, rtol=1e-5)


def r_flow(r, name):
    return r.flow[name]


def test_heat_pump_by_hand():
    hp = HeatPump(phi_nominal=8000, eta=0.5, approach=5, capacity_slope=0.03)
    # W35/A2: Carnot between 40 degC and -3 degC
    assert np.isclose(hp.cop(35.0, 2.0), 0.5*313.15/43.0)
    assert np.isclose(cop_carnot(40, -3), 313.15/43)
    assert np.isclose(hp.capacity(2.0), 8000.0)
    assert np.isclose(hp.capacity(-8.0), 8000*0.7)
    # bivalence: 8000(1 + 0.03(t - 2)) = 10000 (15 - t)/27
    t = (10000*15/27 - 8000*(1 - 0.06))/(8000*0.03 + 10000/27)
    assert np.isclose(hp.bivalence_point(10000.0, -12.0, 20.0, 15.0), t, atol=0.02)
    out = hp.operate([5000.0, 12000.0], [5.0, -10.0], [35.0, 45.0])
    assert np.isclose(out["backup_heat"][1], 12000 - 8000*(1 - 0.36))
    assert np.isclose(out["W"], (5000/hp.cop(35, 5) + 8000*0.64/hp.cop(45, -10) + out["backup_heat"][1])/1000)


def test_schematic_draws_every_component():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    from homesweethome.hvac.schematic import draw_network, etagenanlage_layout
    net = etagenanlage("CP1")
    fig, ax = plt.subplots()
    sm = draw_network(ax, net, etagenanlage_layout(), net.solve())
    lines = [c for c in ax.collections if isinstance(c, LineCollection)]
    assert len(lines) == 2*len(net.branches)        # each branch in two halves
    assert sm is not None and sm.norm.vmin < sm.norm.vmax
    plt.close(fig)
    # without result: grey schematic, no colour bar
    fig, ax = plt.subplots()
    assert draw_network(ax, net, etagenanlage_layout()) is None
    plt.close(fig)


def test_heat_pump_cycling_losses():
    # EN 14825: COP_cyc = COP CR/(Cdh CR + 1 - Cdh); CR = 0.5, Cdh = 0.9 -> factor 0.5/0.55
    import numpy as np
    from homesweethome.hvac import HeatPump
    wp = HeatPump(phi_nominal=8000, min_modulation=0.3, capacity_slope=0.0)
    p_min = 0.3*8000
    o = wp.operate([p_min/2, 4000.0], [2.0, 2.0], [35.0, 35.0])
    cop = wp.cop(35.0, 2.0)
    assert np.isclose(o["cop"][0], cop*0.5/0.55)
    assert np.isclose(o["cop"][1], cop)
    assert o["cycling_hours"] == 1


def test_sound_point_source():
    # L_p = L_W + 10 lg(Q/(4 pi r^2)); Q = 4, r = 2 m: 10 lg(4/(16 pi)) = -11.0 dB
    from homesweethome.hvac import sound_pressure_level, distance_for_level
    assert abs(sound_pressure_level(60.0, 2.0, "Wand") - (60 - 10.99)) < 0.01
    assert abs(distance_for_level(60.0, float(sound_pressure_level(60.0, 7.0, "Ecke")), "Ecke") - 7.0) < 1e-9


def test_heat_pump_from_datasheet_recovers_model():
    from homesweethome.hvac import HeatPump
    true = HeatPump(eta=0.5, approach=4.0, phi_nominal=9000.0, capacity_slope=0.025)
    pts = [(te, tv, float(true.cop(tv, te)), float(true.capacity(te)))
           for te in (-7, 2, 7) for tv in (35, 55)]
    fit = HeatPump.from_datasheet(pts)
    assert fit.eta == pytest.approx(0.5, rel=1e-6)
    assert fit.approach == pytest.approx(4.0, abs=1e-5)
    # Capacity line through (-7, 6975), (2, 9000), (7, 10125): slope 225 W/K = 0.025*9000.
    assert fit.phi_nominal == pytest.approx(9000.0)
    assert fit.capacity_slope == pytest.approx(0.025)


def test_heat_pump_from_datasheet_ground_source():
    from homesweethome.hvac import HeatPump
    pts = [(0, 35, 4.6, 8000.0), (0, 55, 3.1, None)]
    fit = HeatPump.from_datasheet(pts, source="ground", theta_ground=2.0)
    assert fit.capacity_slope == 0.0 and fit.phi_nominal == 8000.0
    assert float(fit.cop(35, -10)) == pytest.approx(float(fit.cop(35, 5)))
