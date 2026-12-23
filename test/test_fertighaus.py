"""The prefabricated house of 1975: light walls behind a foil and two complete one-pipe rings."""

import json
from dataclasses import replace
from importlib import resources

import pytest
import yaml

from homesweethome import planning
from homesweethome.assembly import Layer
from homesweethome.building import construction, example, from_dict
from homesweethome.constants import CP_WATER, ONEPIPE_SHARE, RHO_WATER
from homesweethome.glaser import drying_reserve
from homesweethome.hauslabor import house_data
from homesweethome.heating_form import read_form, to_yaml, write_form
from homesweethome.heatload import heat_load
from homesweethome.hvac.hydraulics import M3H, Pipe
from homesweethome.hvac.placement import heat_pump_balance, move_generator
from homesweethome.hvac.system import balance, ring_drops, ring_output
from homesweethome.materials import default_db
from homesweethome.model3d import building_3d
from homesweethome.planning import heat_pump_circuits
from homesweethome.renovation import supply_by_room

W = RHO_WATER*CP_WATER*M3H
LENGTH, WIDTH, HEIGHT = 13.0, 9.0, 2.75


def _data():
    path = resources.files("homesweethome")/"data"/"buildings"/"fertighaus_1975.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def house():
    return example("fertighaus_1975")


@pytest.fixture(scope="module")
def balanced(house):
    return balance(house)


def _area(house, to, side=None):
    return sum(e.area for r in house.rooms for e in r.elements if e.to == to and side in (None, e.orientation))


def test_envelope_adds_up_to_the_outside_dimensions(house):
    assert house.check() == []
    for side, length in (("N", LENGTH), ("S", LENGTH), ("E", WIDTH), ("W", WIDTH)):
        assert _area(house, "outside", side) == pytest.approx(length*HEIGHT, abs=0.05)
    assert _area(house, "unheated") == pytest.approx(2*LENGTH*WIDTH, abs=0.1)
    m = building_3d(house)
    assert m["missing"] == [] and m["size"] == pytest.approx([LENGTH, WIDTH], abs=0.06)      # drawn without the boards


def test_partitions_match_in_both_rooms(house):
    pairs = {}
    for r in house.rooms:
        for e in r.elements:
            if e.to not in ("outside", "unheated"):
                pairs.setdefault(frozenset((r.name, e.to)), []).append(e.area)
    assert pairs and all(len(v) == 2 and v[0] == v[1] for v in pairs.values())


def test_heat_load_of_a_room_by_hand(house):
    # Kind 2: wall and window with the surcharge 0.10, ceiling b_u 0.9, cellar ceiling b_u 0.5,
    # and a little heat from the bathroom at 24 degC through 5.90 m^2 of partition
    U = {k: c.U + 0.10 for k, c in house.constructions.items()}
    kind = next(r for r in heat_load(house).rooms if r.name == "Kind 2")
    H = (8.33 + 9.52)*U["aussenwand"] + 1.56*U["fenster"] + 12.21*(0.9*U["oberste_decke"] + 0.5*U["kellerdecke"])
    assert kind.phi_T == pytest.approx(32*H - 4*5.90*house.constructions["innenwand"].U, rel=1e-6)


def test_ring_by_hand(house, balanced):
    """The same water passes every radiator; behind each it is colder by Phi/(rho c Q)."""
    ring = balanced.rings["Heizkörper", "Ring Süd"]
    rows = [balanced.row(n) for n in ("Wohnen-Essen 1", "Wohnen-Essen 2", "Schlafen", "Kind 1")]
    # the spread of the circuit, 75 - 60 K, sets the water of this ring
    assert ring.flow == pytest.approx(sum(r.phi_out for r in rows)/(W*15), rel=1e-6)
    supply = 75.0
    for r in rows:
        assert r.theta_v == pytest.approx(supply, abs=1e-6) and r.flow <= ONEPIPE_SHARE*ring.flow*(1 + 1e-9)
        supply -= r.phi_out/(W*ring.flow)
    assert ring.theta_r == pytest.approx(supply, abs=1e-6) == pytest.approx(60.0)
    # pressure: pipes 9 + 6 + 5 + 4 m and 14 m home, one block per radiator
    q = ring.flow*M3H
    tap = house.heating.circuits[0].strands[0].taps[0]
    pipes = sum(Pipe(length, 0.016).dp(q) for length in (9, 6, 5, 4, 14))
    assert ring.dp == pytest.approx(pipes + 4*1e5*(ring.flow/tap.kvs)**2, rel=1e-9)


def test_a_small_radiator_at_the_end_needs_more_water(balanced):
    ring, kind = balanced.rings["Heizkörper", "Ring Nord"], balanced.row("Kind 2")
    assert kind.flow == pytest.approx(ONEPIPE_SHARE*ring.flow, rel=1e-6)      # its block is fully used
    assert ring.theta_r > 60.0


def test_network_confirms_the_balance(balanced):
    net = balanced.network().solve()
    for r in balanced.rows:
        assert -net.heat[r.emitter.name] == pytest.approx(r.phi_out, rel=0.01)


def test_drops_by_hand(house):
    # one radiator per room in the northern ring
    loads = {"Küche": 400.0, "Flur": 300.0, "WC": 100.0, "Bad": 100.0, "Kind 2": 100.0}
    drops = ring_drops(house, loads, spread=10.0)
    first, last = drops["Küche"], drops["Kind 2"]
    assert first == pytest.approx((0.0, 4.0/ONEPIPE_SHARE)) and last == pytest.approx((9.0, 1.0/ONEPIPE_SHARE))
    e = house.room("Kind 2").emitters[0]
    assert ring_output(e, 70.0, 20.0, drops) == pytest.approx(e.output(61.0, 61.0 - last[1], 20.0))
    assert ring_output(e, 30.0, 20.0, drops) == 0.0                          # water too cold for it


def test_supply_by_room_agrees_with_the_heat_pump_balance(house):
    need = supply_by_room(house, spread=7.0)
    o = heat_pump_balance(house, spread=7.0, line_length=0.0, flow_min=0.0)
    assert max(need, key=need.get) == o.room == "Kind 2"
    assert max(need.values()) == pytest.approx(o.theta_v, abs=0.1)


def test_smaller_spread_lowers_the_supply_and_costs_pressure(house):
    a, b = (heat_pump_balance(house, spread=s, line_length=0.0, flow_min=0.0) for s in (5.0, 10.0))
    assert a.theta_v < b.theta_v - 3
    assert a.flow_circuits == pytest.approx(2*b.flow_circuits, rel=0.01)
    assert 3 < a.dp_needed/b.dp_needed < 4                                   # turbulent: between Q^1.75 and Q^2


def test_moving_the_boiler_keeps_the_order_of_the_rings(house):
    new = move_generator(house, "EG")
    order = lambda b: [[t.emitter for t in s.taps] for s in b.heating.circuits[0].strands]
    assert order(new) == order(house) and all(s.ring for s in new.heating.circuits[0].strands)


def test_heating_form_round_trip(house):
    data = _data()
    form = read_form(data)
    assert not form["drafted"] and not form["loose"]
    assert [(s["layout"], s["home"]) for s in form["circuits"][0]["strands"]] == [("einrohr", 14.0), ("einrohr", 10.0)]
    back = yaml.safe_load(to_yaml(write_form(data, json.loads(json.dumps(form)))))
    assert json.dumps(heat_pump_circuits(from_dict(back))) == json.dumps(heat_pump_circuits(house))
    assert read_form(back) == form


def test_outside_insulation_replaces_the_old_boards(house):
    old = house.constructions["aussenwand"]
    new = planning.insulate(old, 0.20)
    assert old.light_frame and old.assembly.cladding and new.light_frame and not new.assembly.cladding
    assert new.U == pytest.approx(0.20, abs=1e-4)


def test_drying_reserve_wants_open_insulation(house):
    """Outside mineral wool keeps the reserve of 100 g/m^2, rigid foam does not, insulation inside spoils it."""
    db, wall = default_db(), house.constructions["aussenwand"].assembly

    def reserve(plane, inside=(), outside=()):
        a = replace(wall, layers=[Layer(db[k], d) for k, d in inside] + list(wall.layers)
                    + [Layer(db[k], d) for k, d in outside], cladding=[], outside="air" if outside else "ventilated")
        return drying_reserve(max(a.sections(), key=lambda s: s[0])[2], kind="wall", plane=plane)
    assert reserve(4)["passed"]
    assert reserve(4, outside=[("mineralwolle_035", 0.14), ("silikatputz", 0.01)])["passed"]
    assert not reserve(4, outside=[("eps_035", 0.14), ("kunstharzputz", 0.01)])["passed"]
    r = reserve(6, inside=[("gipskarton", 0.0125), ("mineralwolle_035", 0.06)])
    assert r["condensate"] > 1.0 and not r["passed"]


def test_heavy_twin_overheats_less(house):
    """Same U-values, other mass: sand-lime brick instead of timber panels."""
    U = {k: c.U for k, c in house.constructions.items()}

    def heavy(layers, name, **kw):
        return construction(name, {"layers": layers, **kw})
    twin = house.with_constructions({
        "aussenwand": planning.insulate(heavy([["gipsputz", 0.015], ["ks_1800", 0.175]], "aussenwand"), U["aussenwand"]),
        "innenwand": heavy([["ks_1800", 0.115]], "innenwand", outside="unheated")})
    assert heat_load(twin).phi_T == pytest.approx(heat_load(house).phi_T, rel=1e-3)

    def hours(b):
        s = planning.summer(b)
        return s["cases"][0]["Kh"][s["rooms"].index("Kind 1")]
    assert hours(twin) < 0.7*hours(house)


def test_data_for_the_page(house):
    d = house_data(house, simulate_reference=False)
    assert {c["name"] for c in d["constructions"] if c["light_frame"]} == {"aussenwand"}
    rows = [r for c in d["heating"]["circuits"] for r in c["rows"]]
    assert len(rows) == 9 and all(r["share"] == ONEPIPE_SHARE for r in rows)


# --- asbestos cement facade ---------------------------------------------------------------------
def test_wall_cost_includes_the_removal_of_the_boards(house):
    area = _area(house, "outside") - sum(e.area for r in house.rooms for e in r.elements
                                         if e.to == "outside" and e.construction.name != "aussenwand")
    assert planning.asbestos_facade_area(house) == pytest.approx(area)
    wall = next(m for m in planning.default_measures(house) if m["key"] == "wand")
    assert wall["asbestos"] == pytest.approx(95*area, abs=50)
    assert wall["asbestos_range"] == pytest.approx([70*area, 120*area], abs=50)
    assert wall["cost"] == pytest.approx((220 + 95)*area, abs=50)


@pytest.mark.parametrize("change", [{"year": 1995}, {"year": None}])
def test_no_removal_without_an_old_year(house, change):
    new = replace(house, **change)
    assert planning.asbestos_facade_area(new) == 0
    assert "asbestos" not in next(m for m in planning.default_measures(new) if m["key"] == "wand")


def test_other_houses_have_no_asbestos_facade():
    assert planning.asbestos_facade_area(example("einfamilienhaus_1965")) == 0
