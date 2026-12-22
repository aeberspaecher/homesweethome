"""The practice house of 1995 with a lower extension: geometry of the file and the lessons it is built for."""

import pytest

from homesweethome.building import example
from homesweethome.heatload import heat_load, unheated_temperatures
from homesweethome.hauslabor import floor_plans, heat_load_details
from homesweethome.hvac.placement import floor_levels
from homesweethome.renovation import supply_by_room


@pytest.fixture(scope="module")
def house():
    return example("einfamilienhaus_1995")


def _area(house, to, names=None):
    return sum(e.area for r in house.rooms for e in r.elements
               if e.to == to and (names is None or e.construction.name in names))


def test_envelope_adds_up_to_the_outside_dimensions(house):
    assert house.check() == []
    # house 10 x 8.5 m, two storeys of 2.8 m; extension 4.5 x 8.5 m, one storey, on the west side:
    # 2*(2*10 + 2*8.5) + (2*4.5 + 8.5) - 8.5 m of wall, both storeys of the house less the contact
    walls = 2.8*(2*2*(10 + 8.5) + 2*4.5)
    facade = _area(house, "outside", {"aussenwand", "fenster", "tuer"})
    assert facade == pytest.approx(walls, abs=0.1)
    assert _area(house, "outside", {"flachdach"}) == pytest.approx(4.5*8.5)
    assert _area(house, "ground") == pytest.approx(4.5*8.5) == house.ground["area"]
    assert _area(house, "unheated", {"kellerdecke"}) == pytest.approx(85.0)
    assert _area(house, "unheated", {"oberste_decke"}) == pytest.approx(85.0)
    # the L: 9.82 x 3.62 m and 4.22 x 1.82 m inside
    assert house.room("Wohnen-Essen").area == pytest.approx(9.82*3.62 + 4.22*1.82)


def test_partitions_match_in_both_rooms(house):
    pairs = {}
    for r in house.rooms:
        for e in r.elements:
            if e.to not in ("outside", "ground", "unheated"):
                pairs.setdefault(frozenset((r.name, e.to)), []).append((e.construction.name, e.area))
    assert pairs and all(len(v) == 2 and v[0] == v[1] for v in pairs.values())


def test_extension_lies_under_the_upper_floor_plan(house):
    low, high = floor_plans(house)
    assert low["scaled"] and high["scaled"] and low["width"] == high["width"]
    assert {"Wohnen-Essen", "Geräteraum"} <= {q["name"] for q in high["below"]}


def test_cellar_under_a_part_of_the_house(house):
    # the extension lies on the ground, the boiler stands in the cellar of the house
    assert list(floor_levels(house)) == ["KG", "EG", "OG"]


def test_what_there_is_to_find(house):
    rooms = {r.name: r.specific for r in heat_load(house).rooms}
    assert max(rooms, key=rooms.get) == "Bad"
    tv = supply_by_room(house)
    assert max(tv, key=tv.get) == "Bad" and tv["Bad"] < house.heating.theta_v
    # the shed settles between outside and the house, and the page's data say the same
    theta = unheated_temperatures(house)["Geräteraum"]
    assert -12.0 < theta < 15.0
    shed = next(r for r in heat_load_details(house)["rooms"] if r["name"] == "Geräteraum")
    assert shed["theta"] == pytest.approx(theta, abs=0.01)
