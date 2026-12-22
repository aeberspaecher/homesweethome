"""The terraced house of 1905: party walls, a listed facade, box-type windows and the lessons it is built for."""

import numpy as np
import pytest

from homesweethome import planning
from homesweethome.building import example, from_dict
from homesweethome.climate import standard_year
from homesweethome.constants import B_U_EMPTY_NEIGHBOUR
from homesweethome.hauslabor import house_data
from homesweethome.heatload import heat_load
from homesweethome.model3d import building_3d
from homesweethome.renovation import supply_by_room
from homesweethome.simulation import BuildingModel, simulate

DEPTH, WIDTH, STOREY = 12.0, 6.5, 3.5


@pytest.fixture(scope="module")
def house():
    return example("stadthaus_1905")


def _area(house, to, names=None, side=None):
    return sum(e.area for r in house.rooms for e in r.elements if e.to == to
               and (names is None or e.construction.name in names) and side in (None, e.orientation))


def _empty(sides):
    b = example("stadthaus_1905")
    for r in b.rooms:
        for e in r.elements:
            if e.to == "neighbour" and e.orientation in sides:
                e.b_u = B_U_EMPTY_NEIGHBOUR
    return b


def test_envelope_adds_up_to_the_outside_dimensions(house):
    assert house.check() == []
    for side in "WE":       # two storeys and the knee wall of 0.8 m
        walls = _area(house, "outside", {"aussenwand_strasse", "aussenwand_hof", "fenster", "tuer"}, side)
        assert walls == pytest.approx(WIDTH*(2*STOREY + 0.8), abs=0.1)
        # slope of 45 degrees from the knee wall to the ceiling at 2.4 m
        assert _area(house, "outside", {"dachschraege", "dachfenster"}, side) == pytest.approx(WIDTH*1.6*2**0.5, abs=0.05)
    for side in "NS":       # party wall: two storeys and the gable up to the ceiling
        assert _area(house, "neighbour", side=side) == pytest.approx(DEPTH*(2*STOREY + 2.4) - 1.6**2, abs=0.1)
    assert _area(house, "unheated", {"kellerdecke"}) == pytest.approx(DEPTH*WIDTH, abs=0.1)
    assert _area(house, "unheated", {"kehlbalkendecke"}) == pytest.approx(WIDTH*(DEPTH - 2*1.6), abs=0.1)
    assert house.envelope_area() == pytest.approx(sum(_area(house, to) for to in ("outside", "unheated")))


def test_partitions_match_in_both_rooms(house):
    pairs = {}
    for r in house.rooms:
        for e in r.elements:
            if e.to not in ("outside", "unheated", "neighbour"):
                pairs.setdefault((frozenset((r.name, e.to)), e.construction.name), []).append(e.area)
    assert pairs and all(len(v) == 2 and v[0] == v[1] for v in pairs.values())


def test_heat_load_of_a_room_by_hand(house):
    # Salon: street wall and windows with the surcharge 0.10, vaulted cellar ceiling with b_u = 0.5
    U = 1/(0.13 + 0.015/0.87 + 0.38/0.81 + 0.03/0.87 + 0.04)
    U_w = house.constructions["fenster"].U
    U_k = 1/(0.17 + 0.028/0.13 + 0.12/0.62 + 0.12/0.81 + 0.04)
    salon = next(r for r in heat_load(house).rooms if r.name == "Salon")
    assert salon.phi_T == pytest.approx(32*(10.32*(U + 0.1) + 4.4*(U_w + 0.1) + 20.96*0.5*(U_k + 0.1)), rel=1e-6)


def test_party_walls_lose_heat_only_to_an_empty_house(house):
    full = heat_load(house)
    assert full.by_construction()["trennwand_nachbar"] == 0.0
    U = house.constructions["trennwand_nachbar"].U
    north = heat_load(_empty("N"))
    assert north.phi_HL - full.phi_HL == pytest.approx(32*B_U_EMPTY_NEIGHBOUR*U*_area(house, "neighbour", side="N"))
    # the factor: an empty house of the same build that gets heat through one party wall
    H_e = full.phi_HL/32
    H_i = U*_area(house, "neighbour", side="N")
    assert H_e/(H_e + H_i) == pytest.approx(B_U_EMPTY_NEIGHBOUR, abs=0.05)


def test_simulation_agrees_with_the_heat_load(house):
    for b in (house, _empty("NS")):
        m = BuildingModel(b)
        P = m.steady_heat_loss(b.location.theta_e)
        vent = m.H_vent*(np.array([r.theta for r in b.rooms]) - b.location.theta_e)
        assert P.sum() - vent.sum() == pytest.approx(heat_load(b).phi_T, rel=1e-6)


def test_party_wall_to_a_heated_house_only_stores():
    wall = {"layers": [["vollziegel", 0.38]], "outside": "unheated"}
    room = {"name": "R", "area": 20.0, "elements": [{"assembly": "aw", "area": 20.0, "orientation": "N"}]}
    data = {"assemblies": {"aw": {"layers": [["vollziegel", 0.24]]}, "tw": wall}, "rooms": [room]}
    alone = BuildingModel(from_dict(data))
    room["elements"].append({"assembly": "tw", "area": 30.0, "to": "neighbour"})
    both = BuildingModel(from_dict(data))
    assert both.steady_heat_loss(-12.0) == pytest.approx(alone.steady_heat_loss(-12.0))
    # half the wall belongs to this house: 15 m^2 of 0.38 m with rho c = 1.8 MJ/(m^3 K), of which the RC element
    # keeps what takes part in the daily cycle
    extra = both.C.sum() - alone.C.sum()
    assert 0.2*15*0.38*1.8e6 < extra < 1.05*15*0.38*1.8e6


def test_listed_facade_is_insulated_inside(house):
    street, yard = house.constructions["aussenwand_strasse"], house.constructions["aussenwand_hof"]
    assert street.protected and street.joist_ends and yard.joist_ends and not yard.protected
    new = planning.insulate(street, 0.45)
    assert new.U == pytest.approx(0.45, abs=1e-4) and new.protected and new.joist_ends
    assert [la.parts[0][0].key for la in new.assembly.layers[:2]] == ["kalkputz", "calciumsilikat"]
    assert new.assembly.layers[2:] == street.assembly.layers
    assert planning.insulate(yard, 0.2).assembly.layers[-1].parts[0][0].key == "mineralwolle_035"


def test_measures_treat_street_and_yard_apart(house):
    ms = {m["key"]: m for m in planning.default_measures(house)}
    assert ms["bauteil:aussenwand_strasse"]["inside"] and ms["fenster"]["glazing"] == "kasten_saniert"
    assert ms["wand"]["area"] + ms["bauteil:aussenwand_strasse"]["area"] == pytest.approx(
        _area(house, "outside", {"aussenwand_strasse", "aussenwand_hof"}), abs=0.2)
    (m,), _ = planning.make_measures(house, [ms["wand"]])
    assert set(m.constructions) == {"aussenwand_hof"}
    (m,), _ = planning.make_measures(house, [ms["fenster"]])
    # box-type windows are refurbished, roof windows replaced
    assert m.constructions["fenster"].window.glazing.name.startswith("Kastenfenster")
    assert m.constructions["dachfenster"].window.glazing.U_g == 0.6
    # other houses: as before
    keys = {m["key"] for m in planning.default_measures(example("siedlungshaus_1928"))}
    assert not any("aussenwand" in k for k in keys)


def test_after_the_renovation_the_inner_bathroom_sets_the_supply_temperature(house):
    # no outside wall: insulation does not help it
    better = {k: planning.insulate(house.constructions[k], u) for k, u in (
        ("aussenwand_strasse", 0.45), ("aussenwand_hof", 0.2), ("kellerdecke", 0.25), ("kehlbalkendecke", 0.14))}
    before, after = supply_by_room(house), supply_by_room(house.with_constructions(better))
    assert after["Bad"] == pytest.approx(before["Bad"], abs=0.1)
    assert max(after, key=after.get) == "Bad"


def test_data_for_the_page(house):
    d = house_data(house, simulate_reference=False)
    assert set(d["neighbour"]["sides"]) == {"N", "S"} and d["neighbour"]["b_u"] == 0
    assert "trennwand_nachbar" not in {c["name"] for c in d["constructions"]}
    assert {c["name"] for c in d["constructions"] if c["joist_ends"]} == {"aussenwand_strasse", "aussenwand_hof"}
    assert house_data(example(), simulate_reference=False)["neighbour"] is None
    m = building_3d(house)
    assert m["missing"] == [] and m["size"] == pytest.approx([DEPTH, WIDTH], abs=0.01)


def test_heating_demand_rises_with_empty_neighbours(house):
    c = standard_year("mittel")
    assert simulate(_empty("NS"), c).Q_h > 1.3*simulate(house, c).Q_h
