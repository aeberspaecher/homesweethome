"""Sloped roofs in the building model, and the Styropor (EPS) materials."""
import pytest

from homesweethome.building import from_dict, sloped_room_volume
from homesweethome.constants import R_SE, R_SI
from homesweethome.heatload import heat_load
from homesweethome.materials import default_db

ROOF = {"heat_flow": "up", "layers": [["gipskarton", 0.0125], ["mineralwolle_035", 0.20]]}


def attic(**room):
    data = {"name": "Dach", "location": {"theta_e": -12.0},
            "assemblies": {"schraege": ROOF, "wand": {"layers": [["kalkputz", 0.015], ["hlz_1400", 0.30]]}},
            "rooms": [dict({"name": "DG", "area": 14.0, "height": 2.5, "elements": [
                {"assembly": "schraege", "area": 9.5, "to": "outside", "orientation": "S", "tilt": 45},
                {"assembly": "schraege", "area": 3.0, "to": "outside", "orientation": "E", "tilt": 75},
                {"assembly": "wand", "area": 4.0, "to": "outside", "orientation": "S"}]}, **room)]}
    return from_dict(data)


def by_hand_U(rsi):
    """1/U from the layer table: lambda of Gipskarton 0.25, mineral wool 0.035."""
    db = default_db()
    R = 0.0125/db["gipskarton"].lambda_ + 0.20/db["mineralwolle_035"].lambda_
    return 1.0/(rsi + R + R_SE)


def test_slope_keeps_up_steep_element_turns_horizontal():
    b = attic()
    slope, cheek, _ = b.rooms[0].elements
    assert slope.construction.assembly.heat_flow == "up"
    assert slope.U == pytest.approx(by_hand_U(R_SI["up"]))
    assert cheek.construction.assembly.heat_flow == "horizontal"
    assert cheek.U == pytest.approx(by_hand_U(R_SI["horizontal"]))
    assert cheek.construction.base == "schraege"


def test_explicit_heat_flow_on_element():
    data_room = {"elements": [{"assembly": "schraege", "area": 5.0, "to": "outside", "tilt": 90,
                               "heat_flow": "up"}]}
    b = attic(**data_room)
    assert b.rooms[0].elements[0].construction.assembly.heat_flow == "up"


def test_volume_override_enters_ventilation_loss():
    full = heat_load(attic())
    v = sloped_room_volume(4.0, 3.5, 1.0, 45.0, 2.5)
    assert v == pytest.approx(4.0*(2.5*3.5 - 1.5**2/2))
    low = heat_load(attic(volume=v))
    assert attic(volume=v).rooms[0].volume == pytest.approx(v)
    # ventilation loss scales with the volume (minimum air change dominates)
    assert low.rooms[0].phi_V/full.rooms[0].phi_V == pytest.approx(v/35.0)
    assert low.rooms[0].phi_T == pytest.approx(full.rooms[0].phi_T)


def test_replacing_a_construction_reaches_oriented_copies():
    from homesweethome.building import construction
    b = attic()
    better = construction("schraege", {"heat_flow": "up", "layers": [["gipskarton", 0.0125],
                                                                     ["mineralwolle_035", 0.30]]})
    nb = b.with_constructions({"schraege": better})
    slope, cheek, _ = nb.rooms[0].elements
    assert slope.U == pytest.approx(better.U)
    assert cheek.construction.assembly.heat_flow == "horizontal"
    assert cheek.U < b.rooms[0].elements[1].U


def test_styropor_in_database():
    db = default_db()
    keys = {m.key for m in db.search("Styropor")}
    assert {"eps_032", "eps_035", "eps_040", "eps_t_045"} <= keys
    assert db["eps_040"].lambda_ == pytest.approx(0.040)
