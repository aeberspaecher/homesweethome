"""Emitter types (DIN EN 442), heating circuits, order on the strand and balancing."""
import json

import numpy as np
import pytest

from homesweethome.building import construction, example, from_dict
from homesweethome.constants import CP_WATER, RHO_WATER, VALVE_DP_MIN
from homesweethome.hauslabor import heating_data
from homesweethome.heatload import heat_load
from homesweethome.hvac import Emitter, Pipe, balance
from homesweethome.hvac.emitters import DT_N, radiator_catalogue
from homesweethome.hvac.hydraulics import M3H
from homesweethome.hvac.system import floor_overload, room_supply, system_from_dict
from homesweethome.renovation import Measure, Planner, default_radiators, supply_by_room, supply_needed

W = RHO_WATER*CP_WATER


def house(layout="zweirohr", order=("A", "B", "C"), **circuit):
    """Three equal rooms with equal radiators on one strand."""
    rooms = [{"name": n, "area": 20.0, "elements": [{"assembly": "w", "area": 30.0}],
              "emitters": [{"phi_n": 2000}]} for n in "ABC"]
    return from_dict({"name": "t", "assemblies": {"w": {"U": 1.0}}, "rooms": rooms, "heating": {"circuits": [
        {"name": "HK", "theta_v": 60, "theta_r": 50, "strands": [
            {"layout": layout, "d": 0.013, "emitters": [[n, 8.0] for n in order]}], **circuit}]}})


def test_panel_and_sections_from_catalogue():
    e = Emitter.panel(22, 0.6, 1.4)
    assert e.phi_n == pytest.approx(1709*1.4) and e.n == pytest.approx(1.336)
    # halfway between the rows of 600 and 900 mm
    assert Emitter.panel("22", 0.75, 1.0).phi_n == pytest.approx((1709 + 2388)/2)
    g = Emitter.sections(0.6, 0.16, 10)
    assert g.phi_n == 730 and g.n == 1.3 and g.kind == "gliederheizkoerper"
    with pytest.raises(ValueError, match="outside the catalogue"):
        Emitter.panel(22, 1.2, 1.0)
    with pytest.raises(ValueError, match="unknown panel radiator type"):
        Emitter.panel(44, 0.6, 1.0)


def test_catalogue_is_ordered_like_the_construction():
    """More panels and convector plates give more heat, a taller radiator too."""
    rows = {(r["type"], r["height"]): r["phi_n"] for r in radiator_catalogue() if r["type"]}
    for h in (0.4, 0.6, 0.9):
        v = [rows[t, h] for t in ("10", "11", "21", "22", "33")]
        assert v == sorted(v)
    for t in ("11", "21", "22", "33"):
        v = [rows[t, h] for h in (0.3, 0.4, 0.5, 0.6, 0.9)]
        assert v == sorted(v)


def test_catalogue_matches_maker_values_at_other_temperatures():
    # HG-TEC lists 97 W at 75/65/20 as 77 W at 70/55/20 and 49 W at 55/45/20
    e = Emitter.sections(0.6, 0.22, 1)
    assert e.output(70, 55) == pytest.approx(77, abs=1)
    assert e.output(55, 45) == pytest.approx(49, abs=1)


def test_old_rating_90_70():
    e = Emitter.radiator(1000.0, rating=(90, 70, 20))
    assert e.output(90, 70, 20) == pytest.approx(1000.0)
    assert e.phi_n == pytest.approx(1000*(DT_N/(20/np.log(70/50)))**1.3)


def test_exponent_decides_at_low_temperature():
    """Same rated output: the convector loses most at 45/38, the floor least."""
    out = [Emitter.radiator(1000, k).output(45, 38) for k in
           ("konvektor", "plattenheizkoerper", "badheizkoerper", "fussbodenheizung")]
    assert out == sorted(out)


def test_required_return_inverts_the_characteristic():
    e = Emitter.radiator(1500.0)
    tr = e.required_return(e.output(60, 43), 60.0)
    assert tr == pytest.approx(43.0)
    assert e.required_return(5000.0, 60.0) is None
    assert e.required_return(1.0, 60.0) == 20.0            # far too large: water leaves at room temperature


def test_room_supply_adds_emitters():
    one, two = Emitter.radiator(2000.0), [Emitter.radiator(1000.0)]*2
    assert room_supply(1200.0, 20.0, two) == pytest.approx(one.required_supply(1200.0, spread=7.0))


def test_balance_by_hand():
    b = house()
    r = balance(b)
    phi = heat_load(b).rooms[0].phi_HL
    tr = Emitter.radiator(2000.0).required_return(phi, 60.0)
    Q = phi/(W*(60 - tr))
    pipe, branch = Pipe(8.0, 0.013), Pipe(3.0, 0.013, zeta=6.0)
    # the first segment carries 3 Q, the second 2 Q, the third Q; there and back
    paths = 2*np.cumsum([pipe.dp(3*Q), pipe.dp(2*Q), pipe.dp(Q)]) + branch.dp(Q)
    assert [x.dp_path for x in r.rows] == pytest.approx(list(paths))
    dv = paths[-1] + VALVE_DP_MIN - paths
    assert [x.kv for x in r.rows] == pytest.approx(list(Q/M3H/np.sqrt(dv/1e5)))
    assert r.head["HK"] == pytest.approx((paths[-1] + VALVE_DP_MIN)/(RHO_WATER*9.81))
    assert r.theta_return == pytest.approx(tr)


def test_order_on_the_strand_decides_the_valve():
    a, b = balance(house()), balance(house(order=("C", "B", "A")))
    assert a.row("A").kv < a.row("B").kv < a.row("C").kv
    assert b.row("C").kv == pytest.approx(a.row("A").kv)
    assert b.row("A").kv == pytest.approx(a.row("C").kv)


def test_tichelmann_needs_less_balancing():
    direct, tich = balance(house()), balance(house("tichelmann"))
    ratio = lambda r: max(x.kv for x in r.rows)/min(x.kv for x in r.rows)
    assert ratio(tich) - 1 < 0.5*(ratio(direct) - 1)


@pytest.mark.parametrize("layout", ["zweirohr", "tichelmann"])
def test_network_confirms_the_balancing(layout):
    """The full network with the computed valves gives every room its heat."""
    r = balance(house(layout))
    s = r.network().solve()
    for x in r.rows:
        assert s.flow[x.emitter.name] == pytest.approx(x.flow, rel=0.02)
        assert -s.heat[x.emitter.name] == pytest.approx(x.phi, rel=0.01)
    # before the balancing the first radiator gets more water than the last (two-pipe)
    u = r.network(kv=0.6, head=1.5).solve()
    if layout == "zweirohr":
        assert u.flow["A"] > u.flow["B"] > u.flow["C"]


def test_example_house_two_circuits():
    """Siedlungshaus 1928: radiators at 70 degC and a mixed underfloor circuit at 42 degC."""
    b = example("siedlungshaus_1928")
    assert b.check() == []
    r = balance(b)
    assert not any(x.short for x in r.rows) and floor_overload(b) == []
    # the two emitters of the bathroom share its heat load
    bad = [x.phi for x in r.rows if x.room == "Bad"]
    assert len(bad) == 2 and sum(bad) == pytest.approx(next(x.phi_HL for x in heat_load(b).rooms if x.name == "Bad"))
    net = r.network()
    s = net.solve()
    assert s.theta["Fußboden OG:M"] == pytest.approx(42.0, abs=0.05)
    for x in r.rows:
        assert -s.heat[x.emitter.name] == pytest.approx(x.phi, rel=0.01)
    assert s.theta["R"] == pytest.approx(r.theta_return, abs=0.5)
    layout = r.layout()
    assert set(net.nodes) <= set(layout["nodes"])
    # one generator temperature: the radiators of the rooms need less than their 70 degC
    tv, room = supply_needed(b, default_radiators(b))
    # the child's room (65.6 degC) decides; the hall upstairs, mostly heated by its floor, needs least
    sup = supply_by_room(b)
    assert room == "Kind" and tv < 70 and sup["Flur OG"] == min(sup.values())


def test_room_without_heat_load_gets_no_water():
    b = house()
    hl = heat_load(b)
    hl.rooms[1].phi_T = -hl.rooms[1].phi_V - hl.rooms[1].phi_RH - 50.0       # warmed by its neighbours
    r = balance(b, hl)
    assert r.row("B").flow == 0.0 and r.row("B").kv == 0.0 and r.row("A").flow > 0
    s = r.network().solve()
    assert -s.heat["A"] == pytest.approx(r.row("A").phi, rel=0.02)


def test_lower_supply_makes_radiators_short():
    b = example("siedlungshaus_1928")
    r = balance(b, theta_v={"Heizkörper": 50.0})
    # every radiator is too small at 50 degC, except the one beside the floor heating of the hall
    assert all(x.short for x in r.rows if x.circuit == "Heizkörper" and x.room != "Flur OG")
    assert "zu klein" in r.table()
    assert b.heating.circuits[0].theta_v == 70.0           # the building keeps its own


def test_check_and_bad_input():
    b = house(order=("A", "A", "X"))
    text = " / ".join(b.check())
    assert "'X' is no emitter" in text and "'A' is on more than one" in text and "'B' is on no strand" in text
    with pytest.raises(ValueError, match="no emitter"):
        balance(b)
    with pytest.raises(ValueError, match="layout"):
        house("ringleitung")
    with pytest.raises(ValueError, match="theta_r"):
        system_from_dict({"circuits": [{"theta_v": 50, "theta_r": 50}]})
    with pytest.raises(ValueError, match="no heating circuits"):
        b = example()
        b.heating = None
        balance(b)


def test_planner_uses_the_emitters_of_the_file():
    from homesweethome.climate import synthetic_year
    b = example("siedlungshaus_1928")
    p = Planner(b, synthetic_year(), [Measure("HK", radiators={"Bad": 1.5}),
                                      Measure("Schräge", {"dachschraege": construction("dachschraege", {"U": 0.2})})])
    rad = p.state_building(["HK"])[1]
    assert sum(e.phi_n for e in rad["Bad"]) == pytest.approx(1.5*sum(e.phi_n for e in b.room("Bad").emitters))
    assert supply_needed(b, rad)[1] != "Bad"
    # a plain number still means a panel radiator
    assert supply_needed(b, {**rad, "Kind": 500.0})[1] == "Kind"


def test_hauslabor_data():
    bare = example()
    for r in bare.rooms:
        r.emitters = []
    assert heating_data(bare) is None
    d = heating_data(example("siedlungshaus_1928"))
    json.dumps(d)
    assert [c["mixed"] for c in d["circuits"]] == [False, True]
    assert d["circuits"][0]["rows"][0]["emitter"] == "Wohnen 1"
    flur = next(r for r in d["rooms"] if r["name"] == "Flur OG")
    # the floor heating of the mixed circuit carries what it can, the radiator the rest
    assert flur["emitters"][0]["mixed"] and not flur["emitters"][1]["mixed"]
    assert 0 < flur["fixed"] < flur["phi"]


def test_house_of_1965_has_something_to_find():
    """The bathroom, then the kitchen hold the supply temperature up; the free lever only helps after them."""
    b = example("einfamilienhaus_1965")
    assert not b.check() and not any(r.short for r in balance(b).rows)
    need = supply_by_room(b)
    order = sorted(need, key=need.get, reverse=True)
    assert order[:3] == ["Bad", "Küche", "Wohnen"] and 68 < need["Bad"] < 70 and need["Wohnen"] < 65
    rad = default_radiators(b)
    free = {**rad, "Wohnen": [Emitter.sections(0.6, 0.22, 18)]*2}
    assert supply_needed(b, free)[0] == pytest.approx(need["Bad"])
    swapped = {**rad, "Bad": [rad["Bad"][0], Emitter.panel(33, 0.9, 0.6)], "Küche": [Emitter.panel(22, 0.6, 2.0)]}
    assert supply_needed(b, swapped)[1] == "Wohnen"
    assert supply_needed(b, {**swapped, "Wohnen": free["Wohnen"]})[0] < need["Wohnen"]


def test_pressure_profile():
    """Pressure along the strand: the rest between supply and return is what connection and valve use up."""
    for layout in ("zweirohr", "tichelmann"):
        b = balance(house(layout))
        s = b.building.heating.circuits[0].strands[0]
        x, supply, back = b.pressure_profile(s.name)
        assert list(x) == [0.0, 8.0, 16.0, 24.0]
        assert supply[0] == pytest.approx(b.head["HK"]*RHO_WATER*9.81)
        for k, r in enumerate(b.rows):
            branch = Pipe(s.branch_length, s.branch_d, zeta=6.0).dp(r.flow*M3H)
            assert supply[k + 1] - back[k + 1] == pytest.approx(r.dp_valve + branch)
        if layout == "zweirohr":                  # the lines approach each other, mirrored
            assert back[0] == 0.0 and list(supply[0] - supply) == pytest.approx(list(back))
        else:                                     # both fall; the return starts at the first radiator
            assert np.isnan(back[0]) and np.all(np.diff(supply) < 0) and np.all(np.diff(back[1:]) < 0)
    with pytest.raises(KeyError, match="no strand"):
        b.pressure_profile("x")


def test_tichelmann_leaves_least_pressure_in_the_middle():
    """Equal pipes: supply 9 + 4 + 1, return 1 + 4 units, so the paths cost 14, 17 and 14 (see the book)."""
    b = balance(house("tichelmann"))
    first, middle, last = (r.dp_path for r in b.rows)
    assert first == pytest.approx(last) and middle > first


def test_closed_last_valve_tells_the_layouts_apart():
    """The test for existing houses: with the last radiator shut, only the Tichelmann return still flows there."""
    for layout in ("zweirohr", "tichelmann"):
        net = balance(house(layout)).network()
        next(e for e in net.branch("C").elements if hasattr(e, "kv")).kv = 2e-4
        q = net.solve().flow
        assert abs(q["VL C"]) < 0.01*q["VL A"]
        assert abs(q["RL C"]) == pytest.approx(q["VL A"] if layout == "tichelmann" else 0.0, abs=0.01*q["VL A"])


def test_schematic_by_diameter():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from homesweethome.hvac.schematic import draw_network
    b = balance(house())
    fig, ax = plt.subplots()
    draw_network(ax, b.network(), b.layout(), by_diameter=True, lw=4.0)
    widths = {round(float(c.get_linewidths()[0]), 3) for c in ax.collections}
    assert widths == {4.0, 2.0}                   # 26 mm at the generator, 13 mm in the strand
    plt.close(fig)
