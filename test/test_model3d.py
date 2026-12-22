"""Faces for the 3D view: areas and heights against the building files and hand calculations."""

import json
import math

import numpy as np
import pytest

from homesweethome.building import example, from_dict
from homesweethome.hauslabor import house_data
from homesweethome.model3d import building_3d
from homesweethome.typology import quick_house


def normal(p):
    """Vector area of a polygon in space."""
    p = np.array(p)
    return 0.5*sum(np.cross(p[i] - p[0], p[(i + 1) % len(p)] - p[0]) for i in range(len(p)))


def area(m, kinds, c=None, room=None):
    return sum(np.linalg.norm(normal(f["p"])) for f in m["faces"]
               if f["kind"] in kinds and (c is None or f.get("c") == c) and (room is None or f["room"] == room))


@pytest.fixture(scope="module")
def ex():
    return {k: building_3d(example(k)) for k in ("einfamilienhaus_1965", "siedlungshaus_1928", "einfamilienhaus_1995")}


def test_exercise_house_has_its_external_dimensions(ex):
    m = ex["einfamilienhaus_1995"]
    assert m["scaled"] and m["missing"] == [] and m["assumed_roof"]
    assert m["size"] == pytest.approx([4.5 + 10.0, 8.5])
    # facades with openings, by hand: house 2 x 2.8 m high, extension 2.8 m high, less the contact
    assert area(m, ["wall"]) == pytest.approx(2.8*(2*2*(10 + 8.5) + 2*4.5), rel=0.001)
    # the L: 26.01 m^2 under the flat roof and on the slab, 22.41 m^2 over the cellar
    # (the drawn wall to the hall lies 0.1 m further in than the file's split between the two parts)
    assert area(m, ["roof"], "flachdach", "Wohnen-Essen") == pytest.approx(26.01, rel=0.01)
    assert area(m, ["floor"], "kellerdecke", "Wohnen-Essen") == pytest.approx(22.41, rel=0.01)
    # assumed gable roof of 40 degrees over 10 x 8.5 m: two planes and two gables
    planes, gables = 85.0/math.cos(math.radians(40)), 2*0.5*8.5*4.25*math.tan(math.radians(40))
    assert area(m, ["attic"]) == pytest.approx(planes + gables, rel=0.001)


def test_openings_keep_their_area(ex):
    for k, m in ex.items():
        b = example(k)
        listed = sum(e.area for r in b.rooms for e in r.elements if e.to == "outside" and e.is_opening)
        assert area(m, ["window", "door"]) == pytest.approx(listed, rel=0.005), k


def test_sloped_storey(ex):
    m = ex["siedlungshaus_1928"]
    # facades of 9 x 8 m at 3 m storey height, although the file has no outlines
    assert m["size"] == pytest.approx([9.0, 8.0]) and not m["scaled"] and not m["assumed_roof"]
    # knee wall 1 m; at 45 degrees the slope rises 1.5 m to the ceiling at 2.5 m
    assert area(m, ["wall"], "kniestock") == pytest.approx(2*9*1.0)
    assert area(m, ["slope"]) == pytest.approx(2*9*1.5*math.sqrt(2), rel=0.001)
    assert area(m, ["roof"], "kehlbalkendecke") == pytest.approx(9*(8 - 2*1.5))
    # gables below the ceiling, and the cold triangle of 5 m x 2.5 m above it
    assert area(m, ["wall"], "aussenwand_dg") == pytest.approx(2*(8*2.5 - 1.5**2), rel=0.001)
    assert area(m, ["attic"]) == pytest.approx(2*9*2.5*math.sqrt(2) + 2*0.5*5*2.5, rel=0.001)
    assert max(p[2] for f in m["faces"] for p in f["p"]) == pytest.approx(6.0 + 1.0 + 4.0)


def test_every_storey_is_closed(ex):
    # the vector areas of a closed surface sum to zero, room by room
    houses = dict(ex)
    for s in "NSEW":
        houses[s] = building_3d(from_dict(quick_house(1965, 10, 9, annex={"width": 4, "depth": 3, "side": s})))
    for k, m in houses.items():
        for room in {f["room"] for f in m["faces"]} - {None}:
            total = sum(normal(f["p"]) for f in m["faces"]
                        if f["room"] == room and f["kind"] not in ("window", "door"))
            assert np.abs(total).max() < 0.02, (k, room)


def test_wrong_orientation_is_reported():
    data = {"name": "x", "assemblies": {"aw": {"U": 1.0}, "f": {"U": 1.3, "g": 0.5}}, "rooms": [
        {"name": "Links", "floor": "EG", "outline": [[0, 0], [4, 0], [4, 4], [0, 4]], "elements": [
            {"assembly": "aw", "area": 11.2, "to": "outside", "orientation": o} for o in "SNW"]},
        {"name": "Rechts", "floor": "EG", "outline": [[4.1, 0], [8, 0], [8, 4], [4.1, 4]], "elements": [
            {"assembly": "aw", "area": 11.2, "to": "outside", "orientation": o} for o in "SNE"]
            + [{"assembly": "f", "area": 1.5, "to": "outside", "orientation": "E"}]}]}
    assert building_3d(from_dict(data))["missing"] == []
    data["rooms"][1]["elements"][2]["orientation"] = "W"
    data["rooms"][1]["elements"][3]["orientation"] = "W"
    text = " ".join(building_3d(from_dict(data))["missing"])
    assert text.count("Rechts") == 3 and "Links" not in text
    assert "Außenkante nach Osten" in text and "Fenster mit 1,5 m² ohne Außenkante nach Westen" in text


def test_house_data_carries_the_model():
    d = house_data(example("einfamilienhaus_1995"), simulate_reference=False)
    assert json.loads(json.dumps(d["model3d"])) == d["model3d"]
    assert {q["room"] for q in d["model3d"]["labels"]} == {r["name"] for f in d["floors"] for r in f["rooms"]}
