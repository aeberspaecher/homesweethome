"""Radiation and convection of the emitters (homesweethome.emission) against hand calculations."""

import numpy as np
import pytest

from homesweethome.building import example, from_dict
from homesweethome.climate import ClimateData
from homesweethome.constants import R_SI
from homesweethome.emission import Emission, RadiantOperator, emitter_radiant_rise, floor_elements, radiant_share, surface_area
from homesweethome.hvac.emitters import Emitter
from homesweethome.planning import _year
from homesweethome.simulation import BuildingModel, simulate

FLOOR = {"heat_flow": "down", "layers": [["zementestrich", 0.065], ["eps_040", 0.05], ["stahlbeton", 0.16]]}


def cold(theta, days=30):
    z = np.zeros(24*days)
    return ClimateData(hour=np.arange(24*days) + 0.5, theta_e=z + theta, phi_e=z + 0.8, beam=z, diffuse=z)


def box(emitters, to="unheated", **more):
    """Room of 20 m^2 with 40 m^2 of light outside wall (U = 1) and a floor over a cellar at b_u = 0.5."""
    return from_dict({
        "name": "Box", "location": {"theta_e": -10.0, "theta_me": 10.0}, "n50": 1.0, "delta_U_tb": 0.0,
        "assemblies": {"wand": {"U": 1.0}, "boden": FLOOR},
        "rooms": [{"name": "R", "floor": "EG", "area": 20.0, "height": 2.5, "theta": 20.0, "emitters": emitters, "elements": [
            {"assembly": "wand", "area": 40.0, "to": "outside"},
            {"assembly": "boden", "area": 20.0, "to": to, "b_u": 0.5, "tilt": 0}]}], **more})


FBH = [{"kind": "fussbodenheizung", "area": 20.0, "q": 50.0, "theta_v": 35.0, "theta_r": 28.0}]
PANEL = [{"type": 11, "height": 0.6, "length": 2.0}]


def steady(b, **kw):
    m = BuildingModel(b, air_change=0.5)
    return m, simulate(m, cold(-10.0), internal_gains=0.0, warmup_days=20, store_states=True, **kw)


def test_shares():
    assert radiant_share(Emitter.panel(22, 0.6, 1.0)) == 0.15
    assert radiant_share(Emitter.panel(11, 0.6, 1.0).installed("gardine_duenn")) == 0.35
    assert radiant_share(Emitter.underfloor(10.0)) == pytest.approx(0.51, abs=0.005)
    with pytest.raises(ValueError, match="unknown emitter"):
        Emission(BuildingModel(box(PANEL)), "kachelofen")


def test_convection_alone_is_the_heating_of_the_air():
    b = box(PANEL)
    m, plain = steady(b)
    e = Emission(m)
    e.E = np.zeros_like(e.E)
    e.E[m.ia, 0] = 1.0
    e.radiant[:] = e.warmed[:] = 0.0
    same = simulate(m, cold(-10.0), internal_gains=0.0, warmup_days=20, emission=e, store_states=True)
    assert same.phi_heat == pytest.approx(plain.phi_heat)
    U, _ = m.boundary_temperatures(cold(-10.0))
    assert same.theta_radiant == pytest.approx(RadiantOperator(m)(plain.states, U))


def test_radiation_on_a_light_wall_by_hand():
    """What falls on the wall (U = 1) leaves through it by the share U R_si; the rest warms the air. Power for 20 degC air."""
    b = box(PANEL)
    m, plain = steady(b)
    _, r = steady(b, emission="file")
    A = surface_area(b.rooms[0])
    # the floor has storage: in the steady state it passes on the same way, to the cellar at 20 - 0.5*30 = 5 degC
    on = 0.35*(40*1.0*R_SI["horizontal"] + 20*b.constructions["boden"].U*R_SI["down"])/A
    assert r.phi_heat[-1, 0] == pytest.approx(plain.phi_heat[-1, 0]/(1 - on), rel=5e-3)
    assert r.theta_air[-1, 0] == pytest.approx(20.0)
    # surfaces absorb 0.35 P/A per m^2 through R_si, and the radiator is seen itself
    P = r.phi_heat[-1, 0]
    rise = emitter_radiant_rise(P, Emitter.panel(11, 0.6, 1.0), A)
    walls = 0.35*P/A**2*(40*0.13*(1 - 0.13) + 20*0.17*(1 - 0.17*b.constructions["boden"].U))
    mass = (r.theta_mass - plain.theta_mass)[-1, 0]*(A - 60)/A
    assert (r.theta_radiant[-1, 0] - RadiantOperator(m)(plain.states, m.boundary_temperatures(cold(-10.0))[0])[-1, 0]
            == pytest.approx(rise + walls + mass, abs=0.02))


def test_heated_floor_loses_to_the_cellar_by_hand():
    b = box(FBH)
    _, r = steady(b, emission="file")
    P = r.phi_heat[-1, 0]
    # 50 W/m^2 at 35/28: 11.1 K from the water to the room. Below the screed 5 cm of EPS, concrete and the outer surface of the file
    R_up, R_down = 11.13/50, 0.05/0.040 + 0.16/2.3 + b.constructions["boden"].assembly.R_se
    assert r.phi_down[-1, 0] == pytest.approx(P*R_up/R_down, rel=0.02)
    assert r.Q_down == pytest.approx(r.phi_down_lost.sum()/1000)
    assert r.Q_heat == pytest.approx(r.Q_h + r.Q_down)
    # the floor counts like its own surface, 10.8 W/(m^2 K)
    m = r.model
    e = Emission(m)
    excess = e.surface_excess(0, P)
    assert excess == pytest.approx(P/20/10.8)
    assert emitter_radiant_rise(P, "fussbodenheizung", surface_area(b.rooms[0])) == pytest.approx(excess*20/surface_area(b.rooms[0]))


def test_every_watt_arrives_somewhere():
    for name in ("einfamilienhaus_1995", "siedlungshaus_1928"):
        m = BuildingModel(example(name), framed_storage=True)
        for kind in (None, "fussbodenheizung", "konvektor"):
            e = Emission(m, kind)
            assert e.E.sum(axis=0) + e.lost + e.down_lost - e.down == pytest.approx(1.0)
            assert (e.E >= 0).all()


def test_energy_balance_of_a_year():
    b = example("einfamilienhaus_1995")
    m, c = BuildingModel(b, framed_storage=True), _year("mittel")
    r = simulate(m, c, emission="file", control="operative", store_states=True)
    e = Emission(m)
    U, _ = m.boundary_temperatures(c)
    flow = m.K @ r.states.T - m.BT @ U                              # W out of every node
    stored = (m.C*(r.states[-1] - r.states[0])).sum()/3600
    given = (r.phi_solar + r.phi_internal)[1:].sum() + (r.phi_heat[1:] @ e.E.sum(axis=0)).sum()
    assert given == pytest.approx(flow[:, 1:].sum() + stored, rel=1e-8)


def test_operative_control_holds_the_operative_temperature():
    b = box(FBH)
    _, warm = steady(b, emission="file", control="operative")
    _, conv = steady(box([{"kind": "konvektor", "phi_n": 3000}]), emission="file", control="operative")
    for r in (warm, conv):
        assert r.theta_op[-1, 0] == pytest.approx(20.0)
        assert r.theta_op[-1, 0] == pytest.approx(0.5*(r.theta_air + r.theta_radiant)[-1, 0])
    # with the warm floor cooler air will do
    assert warm.theta_air[-1, 0] < conv.theta_air[-1, 0] - 0.5
    with pytest.raises(ValueError, match="cooling"):
        steady(b, emission="file", theta_cool=26.0)
    with pytest.raises(ValueError, match="control"):
        steady(b, control="gefühlt")


def test_night_ventilation_and_shutters_with_radiation():
    """The Woodbury update of the open window keeps the heat of the emitters: air at the set point, balance closed."""
    b = example("einfamilienhaus_1995")
    m, c = BuildingModel(b), _year("mittel")
    r = simulate(m, c, emission="file", night_ventilation=2.0, shutters=0.17, store_states=True)
    heated = np.array([q.heated for q in m.rooms])
    on = (r.phi_heat > 0) & heated
    assert (np.abs(r.theta_air - [q.theta for q in m.rooms])[on] < 1e-6).all()


def test_floor_of_a_room():
    b = example("einfamilienhaus_1995")
    m = BuildingModel(b)
    floors = lambda name: {(e.construction.base or e.construction.name, below) for e, below in floor_elements(m, m.room_names.index(name))}
    assert floors("Wohnen-Essen") == {("bodenplatte", ""), ("kellerdecke", "")}     # not the flat roof nor the ceiling
    assert {x for _, x in floors("Bad")} == {"Gast", "WC", "Flur EG"}
    # a heated floor upstairs helps the room below
    e = Emission(m, {"Bad": [Emitter.underfloor(8.0)]})
    k = m.room_names.index("Bad")
    assert e.down[k] > 0 and e.down_lost[k] == 0
    assert e.E[m.ia[m.room_names.index("WC")], k] > 0
