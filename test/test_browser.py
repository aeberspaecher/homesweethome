"""Tests of homesweethome.browser, the entry points of the Hauslabor page."""

import json
from pathlib import Path

import pytest

from homesweethome.browser import analyse, assembly_report, catalogue, heat_pump_file, tight_roof, tool

DATA = Path(__file__).resolve().parent.parent/"homesweethome"/"data"/"buildings"


def test_assembly_report_brick_wall_by_hand():
    spec = {"layers": [["kalkputz", 0.015], ["vollziegel", 0.38], ["kalkzementputz", 0.02]]}
    r = json.loads(assembly_report(json.dumps(spec)))
    R_T = 0.13 + 0.015/0.87 + 0.38/0.81 + 0.02/1.0 + 0.04
    assert r["U"] == pytest.approx(1/R_T)
    assert r["thickness"] == pytest.approx(0.415)
    # s_d = sum mu d with the mean mu: 10*0.015 + 7.5*0.38 + 25*0.02
    assert r["sd"] == pytest.approx(0.15 + 2.85 + 0.5)
    # profile from 20 to -5 degC with the inner surface at 20 - 25*0.13/R_T
    assert r["profile"]["theta"][0] == pytest.approx(20 - 25*0.13/R_T)
    m = r["moisture"]
    # little water with the unfavourable mu (15 inside, 35 outside), it dries
    assert 0 < m["glaser"]["mass"] < 0.5 and m["glaser"]["passed"] and len(m["glaser"]["x"]) == len(m["glaser"]["p"])


def test_assembly_report_inhomogeneous_and_window():
    spec = {"heat_flow": "up", "outside": "ventilated", "layers": [
        ["gipskarton", 0.0125],
        {"d": 0.2, "frame": "nadelholz", "infill": "mineralwolle_035", "frame_width": 0.06, "spacing": 0.625}]}
    r = json.loads(assembly_report(json.dumps(spec)))
    assert [round(s["fraction"], 3) for s in r["sections"]] == [0.096, 0.904]
    assert r["main_section"] == 1 and r["U_error"] > 0
    w = json.loads(assembly_report(json.dumps({"window": {"width": 1.2, "height": 1.4, "glazing": "dreifach",
                                                          "frame": "kunststoff"}})))
    assert w["U_g"] == 0.6 and w["U"] < 1.0


def test_bad_input_gives_an_error_message():
    assert "error" in json.loads(assembly_report(json.dumps({"layers": [["gibtsnicht", 0.1]]})))
    assert "error" in json.loads(analyse("name: nur ein Name"))


def test_analyse_yaml_like_house_data():
    pytest.importorskip("yaml")
    from homesweethome.building import load
    from homesweethome.hauslabor import house_data
    text = (DATA/"siedlungshaus_1928.yaml").read_text(encoding="utf-8")
    d = json.loads(analyse(text, simulate=False))
    ref = house_data(load(DATA/"siedlungshaus_1928.yaml"), simulate_reference=False)
    assert d["format"] == "homesweethome-hauslabor-1" and d["warnings"] == []
    assert d["phi_HL"] == pytest.approx(ref["phi_HL"])
    assert [c["name"] for c in d["constructions"]] == [c["name"] for c in ref["constructions"]]


def test_catalogue_lists_every_material_once():
    from homesweethome.materials import default_db
    c = json.loads(catalogue())
    keys = [m["key"] for m in c["materials"]]
    # every material of the database once, and still air for joists and air layers
    assert len(keys) == len(set(keys)) == len(list(default_db())) + 1
    assert keys[-1] == "luft"
    assert {g["key"] for g in c["glazings"]} >= {"zweifach", "dreifach"}


def test_heat_pump_file():
    r = json.loads(heat_pump_file("name: X\nsupply_max: 60\npoints: [[7, 35, 4.5]]\ncapacity_kW: {35: {-7: 7}}"))
    assert r["name"] == "X" and r["power"] == 7.0 and r["supply_max"] == 60 and r["assumptions"]
    assert "Zeile 2" in json.loads(heat_pump_file("a: 1\nb: [1"))["error"]
    assert "capacity_kW" in json.loads(heat_pump_file("name: X"))["error"]


def test_heating_schematic_draws_the_balanced_circuits():
    pytest.importorskip("matplotlib")
    from homesweethome.building import load
    from homesweethome.hvac.placement import heat_pump_balance
    path = DATA/"siedlungshaus_1928.yaml"
    text = path.read_text(encoding="utf-8")
    r = json.loads(tool("heating_schematic", text, json.dumps({"source": "gas", "spread": 15, "theta_v": 70})))
    assert "error" not in r and r["svg"].count("<svg") == 1
    # the colours reach from the coldest return to the supply
    o = heat_pump_balance(load(path), spread=15, theta_v=70, line_length=0.0)
    coldest = min(row.theta_r for row in o.balance.rows if row.flow > 0)
    assert r["theta_max"] == 70 and r["theta_min"] == pytest.approx(coldest, abs=1.0)
    assert "error" in json.loads(tool("heating_schematic", json.dumps({"name": "x", "rooms": []})))


def test_tight_roof_only_for_roofs_tight_outside():
    layers = [["gipskarton", 0.0125], ["dampfbremse_var", 0.0002], ["mineralwolle_035", 0.2], ["osb", 0.022]]
    dense = json.dumps({"heat_flow": "up", "layers": [*layers, ["bitumenbahn", 0.005]]})
    assert json.loads(assembly_report(dense))["tight_roof"] is True
    assert json.loads(assembly_report(json.dumps({"heat_flow": "up", "layers": layers})))["tight_roof"] is False
    # unanswered questions stay open, a covered membrane needs a simulation
    assert json.loads(tight_roof(dense, '{"pitch": 2}'))["verdict"] == "open"
    good = {"pitch": 2, "dark": True, "shaded": False, "covered": False, "q50": 1.0, "dry_wood": True}
    assert json.loads(tight_roof(dense, json.dumps(good)))["verdict"] == "ok"
    assert json.loads(tight_roof(dense, json.dumps({**good, "covered": True})))["verdict"] == "simulate"
    assert "error" in json.loads(tight_roof('{"layers": [["gibtsnicht", 0.1]]}'))
