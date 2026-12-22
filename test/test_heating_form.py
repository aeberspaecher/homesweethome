"""Form of radiators and strands: file -> form -> file, drafts and rebuilt strands."""

import copy
import json
import math
from pathlib import Path

import pytest
import yaml

import homesweethome
from homesweethome.browser import heating_form
from homesweethome.building import from_dict
from homesweethome.constants import CP_WATER, RHO_WATER
from homesweethome.heatload import heat_load
from homesweethome.heating_form import DIAMETERS, DRAFT_FRICTION, read_form, reroute, suggest, to_yaml, write_form
from homesweethome.hvac.emitters import Emitter
from homesweethome.hvac.hydraulics import Pipe
from homesweethome.hvac.system import check_system
from homesweethome.planning import heat_pump_circuits

DATA = Path(homesweethome.__file__).parent/"data"/"buildings"


def load(name):
    return yaml.safe_load((DATA/f"{name}.yaml").read_text(encoding="utf-8"))


def without_heating(name="einfamilienhaus_1965"):
    data = load(name)
    data.pop("heating")
    for r in data["rooms"]:
        r.pop("emitters", None)
    return data


def rows(form):
    return [r for c in form["circuits"] for s in c["strands"] for r in s["rows"]]


@pytest.mark.parametrize("name", ["siedlungshaus_1928", "einfamilienhaus_1965"])
def test_round_trip(name):
    """Reading the form and writing it back changes nothing in the calculation."""
    data = load(name)
    form = read_form(data)
    assert not form["drafted"] and not form["loose"]
    back = yaml.safe_load(to_yaml(write_form(data, json.loads(json.dumps(form)))))
    a, b = heat_pump_circuits(from_dict(data)), heat_pump_circuits(from_dict(back))
    assert json.dumps(a) == json.dumps(b)
    assert read_form(back) == form


def test_reroute_keeps_the_pipes():
    """From the cellar to the upper storey: the same radiators, and strands in both directions."""
    data = load("siedlungshaus_1928")
    form = read_form(data)
    up = reroute(data, form, "OG")
    assert up["generator"] == "OG"
    assert sorted(r["room"] for r in rows(up)) == sorted(r["room"] for r in rows(form))
    assert sum(len(c["strands"]) for c in up["circuits"]) > sum(len(c["strands"]) for c in form["circuits"])
    assert write_form(data, up)["heating"]["generator"] == "OG"


def test_cellar_under_a_part_of_the_house():
    """The 1995 house has rooms on the ground and its boiler in the cellar: that storey stays available."""
    data = load("einfamilienhaus_1995")
    form = read_form(data)
    assert form["generator"] == "KG"
    assert heat_pump_circuits(from_dict(write_form(data, form)), power=8) == heat_pump_circuits(from_dict(data), power=8)
    up = reroute(data, form, "OG")
    assert "KG" in up["levels"] and reroute(data, up, "KG")["generator"] == "KG"


def test_draft():
    """Panel radiators cover the heat load at 70/55, pipes stay below the friction chosen for them."""
    data = without_heating()
    form = suggest(data)
    assert form["drafted"] and read_form(data) == form
    strands = form["circuits"][0]["strands"]
    assert len(strands) == 2
    theta = {r.name: r.theta for r in heat_load(from_dict(data)).rooms}
    load_of = {r["name"]: r["phi"] for r in form["rooms"]}
    share = {n: sum(r["room"] == n for r in rows(form)) for n in load_of}
    assert all(share.values())
    for n, phi in load_of.items():
        total = 0.0
        for r in rows(form):
            if r["room"] == n:
                # EN 442: phi = phi_n (dT_ln/dT_ln,n)^n
                e = Emitter.panel(r["spec"]["type"], r["spec"]["height"], r["spec"]["length"])
                ln = lambda v, b, i: (v - b)/math.log((v - i)/(b - i))
                total += e.phi_n*(ln(70, 55, theta[n])/ln(75, 65, 20))**e.n
        assert total >= phi - 1
    for s in strands:
        for k, r in enumerate(s["rows"]):
            q = sum(load_of[x["room"]]/share[x["room"]] for x in s["rows"][k:])/(RHO_WATER*CP_WATER*15)
            assert r["d"] in DIAMETERS and Pipe(1.0, r["d"]).dp(q) <= 1.01*DRAFT_FRICTION
    house = from_dict(write_form(data, form))
    assert not check_system(house) and heat_pump_circuits(house)["cold_rooms"] == []


def test_room_without_radiator():
    """A heated room without a radiator is named, not refused."""
    data = without_heating()
    form = suggest(data)
    for s in form["circuits"][0]["strands"]:
        s["rows"] = [r for r in s["rows"] if r["room"] != "WC"]
    r = heat_pump_circuits(from_dict(write_form(data, form)))
    assert [x["room"] for x in r["cold_rooms"]] == ["WC"]


@pytest.mark.parametrize("change, text", [
    (lambda c, r: r.update(d=0.001), "Strang 1, 1. Heizfläche .*Innendurchmesser"),
    (lambda c, r: r.update(length=None), "Rohrlänge"),
    (lambda c, r: r.update(room="Mond"), "beheizten Raum"),
    (lambda c, r: r["spec"].update(length=40), "Länge"),
    (lambda c, r: r["spec"].update(type=99), "Katalog"),
    (lambda c, r: r.update(spec={"phi_n": 0}), "Normleistung"),
    (lambda c, r: c.update(theta_r=c["theta_v"]), "kälter"),
    (lambda c, r: c.update(strands=[]), "mindestens einen"),
])
def test_errors_name_the_place(change, text):
    data = without_heating()
    form = copy.deepcopy(suggest(data))
    c = form["circuits"][0]
    change(c, c["strands"][0]["rows"][0])
    with pytest.raises(ValueError, match=text):
        write_form(data, form)


def test_browser_function():
    text = to_yaml(without_heating())
    form = json.loads(heating_form(text))
    assert form["drafted"]
    moved = heating_form(text, json.dumps(form), "OG", "reroute")
    assert json.loads(moved)["generator"] == "OG"
    out = json.loads(heating_form(text, moved, "", "write"))
    assert yaml.safe_load(out["yaml"])["heating"]["generator"] == "OG"
    form["circuits"] = []
    assert "Heizkörper" in json.loads(heating_form(text, json.dumps(form), "", "write"))["error"]
