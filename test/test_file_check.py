"""Warnings about entries of a building file that would otherwise go wrong in silence."""

import copy
import json

import pytest

from homesweethome import browser
from homesweethome.building import from_dict, load
from homesweethome.file_check import unknown_to_hauslabor
from homesweethome.heatload import heat_load

HOUSE = {
    "name": "Probe", "location": {"theta_e": -12.0, "theta_me": 9.0}, "n50": 6.0,
    "ground": {"area": 40.0, "perimeter": 26.0},
    "assemblies": {
        "aussenwand": {"layers": [["kalkputz", 0.015], ["vollziegel", 0.365]]},
        "innenwand": {"U": 2.0}, "fenster": {"U": 2.7, "g": 0.6},
        "dach": {"heat_flow": "up", "layers": [
            {"frame": "nadelholz", "infill": "mineralwolle_035", "d": 0.16, "frame_width": 0.08, "spacing": 0.7}]},
        "bodenplatte": {"U": 1.0}},
    "rooms": [
        {"name": n, "floor": "EG", "use": "wohnen", "area": 20.0, "height": 2.5, "elements": [
            {"assembly": "aussenwand", "area": 30.0, "orientation": "S"},
            {"assembly": "fenster", "area": 3.0, "orientation": "S"},
            {"assembly": "dach", "area": 20.0, "tilt": 0},
            {"assembly": "bodenplatte", "area": 20.0, "to": "ground"},
            {"assembly": "innenwand", "area": 10.0, "to": m}]} for n, m in (("A", "B"), ("B", "A"))],
    "heating": {"circuits": [{"theta_v": 55.0, "theta_r": 45.0, "strands": [
        {"d": 0.02, "emitters": [["A", 5.0, 0.016], ["B", 5.0]]}]}]}}
for room in HOUSE["rooms"]:
    room["emitters"] = [{"name": room["name"], "phi_n": 2000.0}]


def changed(path, value):
    """The house with the entry at `path` set to `value`, or taken out for None."""
    data = copy.deepcopy(HOUSE)
    at = data
    for k in path[:-1]:
        at = at[k]
    if value is None:
        del at[path[-1]]
    else:
        at[path[-1]] = value
    return data


WALL, WINDOW, ROOF = (("rooms", 0, "elements", i) for i in range(3))
STRAND = ("heating", "circuits", 0, "strands", 0)


def test_correct_house_has_no_warning():
    assert from_dict(HOUSE).check() == []


@pytest.mark.parametrize("path, value, words", [
    (("n_50",), 3.0, ("'n_50'", "'n50'")),
    (("ground", "perimetre"), 3.0, ("ground", "'perimeter'")),
    (("assemblies", "dach", "heatflow"), "up", ("Aufbau dach", "'heat_flow'")),
    (("assemblies", "dach", "layers", 0, "infil"), "eps", ("Aufbau dach", "'infill'")),
    (("assemblies", "aussenwand", "U"), 0.5, ("nur 'U'", "'layers' wird nicht")),
    (("assemblies", "aussenwand", "layers", 0), ["kalkputz", 15], ("15 m dick",)),
    (("assemblies", "fenster", "g"), 60, ("g = 60",)),
    (("rooms", 0, "use"), "wohnem", ("A:", "'wohnem'", "'wohnen'")),
    ((*WALL, "orientation"), "SO", ("'SO'", "'SE'")),
    ((*WALL, "orientation"), False, ("'NE'",)),
    ((*WINDOW, "orientation"), None, ("Süden",)),
    ((*ROOF, "tilt"), None, ("tilt: 0",)),
    (("rooms", 0, "elements", 4), None, ("B, innenwand", "fehlt im Raum A")),
    (("rooms", 0, "elements", 4, "area"), 12.0, ("12 m²", "10 m²")),
    ((*STRAND, "d"), 20, ("20 m Durchmesser",)),
    ((*STRAND, "emitters", 0, 2), 16, ("16 m Durchmesser",)),
])
def test_mistake_is_reported_once(path, value, words):
    issues = from_dict(changed(path, value)).check()
    assert len(issues) == 1, issues
    assert all(w in issues[0] for w in words), issues[0]


def test_b_u_out_of_range():
    data = changed(("rooms", 0, "elements", 3), {"assembly": "bodenplatte", "area": 20.0, "to": "unheated", "b_u": 50})
    assert any("b_u = 50" in i for i in from_dict(data).check())


def test_decimal_comma_in_a_pipe_diameter_is_an_error():
    with pytest.raises(ValueError, match="not positive"):
        from_dict(changed((*STRAND, "emitters", 0), ["A", 5, 0]))


def test_storey_may_be_a_number():
    data = copy.deepcopy(HOUSE)
    for r in data["rooms"]:
        r["floor"] = 0
    house = from_dict(data)
    assert [r.floor for r in house.rooms] == ["0", "0"]
    assert heat_load(house).phi_HL == pytest.approx(heat_load(from_dict(HOUSE)).phi_HL)


def test_name_unknown_to_the_hauslabor():
    data = json.loads(json.dumps(HOUSE).replace('"aussenwand"', '"ausenwand"'))
    house = from_dict(data)
    assert house.check() == []                  # in Python the names are free
    assert unknown_to_hauslabor(from_dict(HOUSE)) == []     # partitions are not asked for
    message, = unknown_to_hauslabor(house)
    assert "Aufbau ausenwand" in message and "Gemeint ist wohl 'aussenwand'" in message
    data["n_50"] = 3.0
    warnings = json.loads(browser.analyse(json.dumps(data)))["warnings"]
    assert len(warnings) == 2 and "'n_50'" in warnings[0] and warnings[1] == message


def test_load_warns(tmp_path):
    pytest.importorskip("yaml")
    p = tmp_path/"haus.yaml"
    p.write_text(json.dumps(changed(("n_50",), 3.0)), encoding="utf-8")
    with pytest.warns(UserWarning, match="n_50"):
        load(p)
