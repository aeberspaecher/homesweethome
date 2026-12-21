"""A house with two heated storeys under the roof slopes (Dachgeschoss and Spitzboden)."""

import copy
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

from homesweethome.building import from_dict, sloped_room_volume
from homesweethome.heatload import heat_load

DATA = Path(__file__).resolve().parent.parent/"homesweethome"/"data"/"buildings"


def two_roof_storeys():
    """Siedlungshaus 1928 with the Spitzboden above the collar beams heated as a studio."""
    d = yaml.safe_load((DATA/"siedlungshaus_1928.yaml").read_text(encoding="utf-8"))
    d = copy.deepcopy(d)
    del d["heating"]                       # the studio has no radiator: envelope only
    for r in d["rooms"]:
        del r["emitters"]
    d["assemblies"]["zwischendecke"] = {"heat_flow": "up", "layers": [
        ["nadelholz", 0.024], ["mineralwolle_035", 0.10], ["nadelholz", 0.024]]}
    for r in d["rooms"]:
        if r["floor"] == "DG":
            r["elements"] = [e for e in r["elements"] if e["assembly"] != "kehlbalkendecke"]
            r["elements"].append({"assembly": "zwischendecke", "area": 13.5, "to": "Studio", "tilt": 0})
    # under both slopes up to the ridge, 1.5 m high, no knee wall: one call per side
    volume = 2*sloped_room_volume(9.0, 1.5, 0.0, 45.0)
    d["rooms"].append({"name": "Studio", "use": "wohnen", "floor": "Spitzboden", "area": 27.0,
                       "height": 1.5, "volume": volume, "elements": [
        {"assembly": "dachschraege", "area": 19.1, "to": "outside", "orientation": "S", "tilt": 45},
        {"assembly": "dachschraege", "area": 19.1, "to": "outside", "orientation": "N", "tilt": 45},
        {"assembly": "dachfenster", "area": 1.0, "to": "outside", "orientation": "S", "tilt": 45},
        {"assembly": "aussenwand_dg", "area": 2.25, "to": "outside", "orientation": "E"},
        {"assembly": "aussenwand_dg", "area": 2.25, "to": "outside", "orientation": "W"},
        {"assembly": "zwischendecke", "area": 13.5, "to": "Zimmer DG West", "tilt": 0},
        {"assembly": "zwischendecke", "area": 13.5, "to": "Zimmer DG Ost", "tilt": 0}]})
    return d


def test_volume_under_both_slopes():
    # two triangles of 1.5 m x 1.5 m (45 degrees), 9 m long: 2 * 9 * 1.5^2/2
    assert 2*sloped_room_volume(9.0, 1.5, 0.0, 45.0) == pytest.approx(20.25)


def test_two_heated_roof_storeys():
    b = from_dict(two_roof_storeys())
    assert b.check() == []
    studio = b.room("Studio")
    # slopes at 45 degrees keep the upward heat flow of the roof assembly
    assert all(e.construction.assembly.heat_flow == "up" for e in studio.elements
               if e.construction.name.startswith("dachschraege"))
    hl = heat_load(b)
    r = next(x for x in hl.rooms if x.name == "Studio")
    # hand calculation: sum (U + Delta U_tb) A over the elements to the outside
    H = sum((e.U + b.delta_U_tb)*e.area for e in studio.elements if e.to == "outside")
    assert r.H_ie == pytest.approx(H, rel=1e-9)
    assert r.volume == pytest.approx(20.25)
    # the rooms below now lose heat only to the studio through the new ceiling
    west = next(x for x in hl.rooms if x.name == "Zimmer DG West")
    assert west.phi_T > 0 and r.phi_T > 0
