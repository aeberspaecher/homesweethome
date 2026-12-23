"""Tests of the search for a heat pump with little work (`homesweethome.heat_pump_design`)."""

import itertools
import json
from importlib import resources

import pytest
import yaml

from homesweethome.browser import design_file, tool
from homesweethome.building import example, from_dict
from homesweethome.constants import PIPE_FRICTION_OLD
from homesweethome.heat_pump_design import (COSTS, SPREAD, THETA_HP, TOLERANCE, WIDER_MAX, Option, apply_design, choose_radiators,
                                            heat_pump_design, hydraulics, longer_radiator, options, radiator_cost, search)
from homesweethome.heatload import heat_load
from homesweethome.hvac import Emitter
from homesweethome.hvac.placement import heat_pump_balance, segments
from homesweethome.planning import default_measures

HOUSES = ("einfamilienhaus_1965", "einfamilienhaus_1995", "siedlungshaus_1928", "stadthaus_1905", "fertighaus_1975")


def _text(name):
    return (resources.files("homesweethome")/"data"/"buildings"/f"{name}.yaml").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def found():
    return {n: search(example(n)) for n in HOUSES}


def test_radiator_cost_by_hand():
    # 65 % fixed, 35 % with the output: 900 (0.65 + 0.35*3000/2000)
    assert radiator_cost(3000.0, 900.0) == pytest.approx(1057.5)


def test_longer_radiator_by_hand():
    def swap(t, length, **more):
        return Option(Emitter.panel(t, 0.6, length), 900.0, "tausch", {"type": t, "height": 0.6, "length": length, **more})
    # type 33: 2356 W/m, type 22: 1709 W/m, type 11: 1018 W/m
    o = longer_radiator(Emitter.panel(11, 0.6, 1.2, "Kind"), swap(33, 1.2))      # 2827/1709 = 1.65 m
    assert o.spec == {"type": 22, "height": 0.6, "length": 1.7} and o.emitter.name == "Kind"
    assert o.cost == pytest.approx(radiator_cost(1.7*1709) + COSTS["anschluss"])
    o = longer_radiator(Emitter.panel(11, 0.6, 1.0), swap(22, 1.0))              # 1709/1018 = 1.68 m
    assert o.spec == {"type": 11, "height": 0.6, "length": 1.7}
    # the installation reduces both alike
    o = longer_radiator(Emitter.panel(22, 0.6, 1.0), swap(33, 1.0, installation=0.9))
    assert o.emitter.phi_n == pytest.approx(0.9*1.4*1709) and o.spec["installation"] == 0.9
    # no change of type, too long, nothing to replace
    assert longer_radiator(Emitter.panel(22, 0.6, 1.0), swap(22, 1.4)) is None
    assert longer_radiator(Emitter.panel(22, 0.6, 2.4), swap(33, 2.4)) is None
    assert longer_radiator(Emitter.panel(22, 0.6, 1.0), Option(Emitter.panel(22, 0.6, 1.0))) is None


def test_longer_radiators_do_the_same(found):
    n = 0
    for s in found.values():
        old = {e.name: e for r in s.building.rooms for e in r.emitters}
        for d in s.designs:
            for name, o in d.changed.items():
                x = longer_radiator(old[name], o)
                if x is not None:
                    n += 1
                    assert x.emitter.phi_n >= o.emitter.phi_n - 1e-6
                    assert o.spec["length"] < x.spec["length"] <= WIDER_MAX and x.spec["type"] < o.spec["type"]
    assert n > 10


def test_options_in_order_of_effort():
    e = Emitter.panel(11, 0.6, 1.24, "Kind")
    o = options(e)
    assert o[0].action == "bleibt" and o[0].cost == 0
    assert o[1].action == "tausch" and o[1].spec == {"type": 22, "height": 0.6, "length": 1.2}
    assert o[1].emitter.phi_n == pytest.approx(1.2*1709)
    assert all(a.cost < b.cost and a.emitter.phi_n < b.emitter.phi_n for a, b in itertools.pairwise(o))
    assert all(x.emitter.name == "Kind" for x in o)
    # nothing can be done about a floor
    assert len(options(Emitter.underfloor(10.0))) == 1


def test_a_cover_comes_off_for_free_and_a_niche_stays():
    e = Emitter.sections(0.6, 0.16, 20, "Wohnen")
    o = options(e.installed("verkleidung_glieder"))
    assert o[1].action == "frei" and o[1].cost == 0 and o[1].emitter.phi_n == pytest.approx(e.phi_n)
    assert o[1].emitter.description == e.description
    tight = options(e.installed("nische_anstossend"))
    assert "frei" not in [x.action for x in tight]
    new = next(x for x in tight if x.action == "tausch")
    assert new.spec["installation"] == "nische_anstossend"
    assert new.emitter.phi_n == pytest.approx(0.5*Emitter.panel(new.spec["type"], 0.6, 1.0).phi_n)


def test_the_choice_is_the_cheapest_of_all_combinations():
    b = example("einfamilienhaus_1995")
    theta = 52.0
    choice = choose_radiators(b, [theta])[0]
    for r in heat_load(b).rooms:
        emitters = [e for e in b.room(r.name).emitters if e.name in choice]
        if not emitters or any(e.area for e in b.room(r.name).emitters):
            continue
        give = lambda c, r=r: sum(o.emitter.output(theta, theta - SPREAD, r.theta) for o in c)
        best = min(sum(o.cost for o in c) for c in itertools.product(*map(options, emitters)) if give(c) >= r.phi_HL)
        assert sum(choice[e.name].cost for e in emitters) == pytest.approx(best)
        assert give([choice[e.name] for e in emitters]) >= r.phi_HL - 1e-6


def test_a_room_without_solution_is_named():
    b = example("einfamilienhaus_1965")
    room = choose_radiators(b, [36.0])[0]
    assert room in [r.name for r in b.rooms]


def test_hydraulics_adds_what_the_water_needs():
    b = example("siedlungshaus_1928")
    hl = heat_load(b)
    assert max(s["R"] for s in segments(heat_pump_balance(b, spread=5.0, heat_load=hl).balance)) > PIPE_FRICTION_OLD
    o, pipes, separator = hydraulics(b, 5.0, hl, 15.0)
    assert pipes and all(p["new"] > p["old"] for p in pipes)
    assert max(s["R"] for s in segments(o.balance)) <= PIPE_FRICTION_OLD
    assert separator == "" and not o.separator
    assert hydraulics(b, 5.0, hl, 15.0, head=8e3)[2] == "druck"
    assert hydraulics(b, 5.0, hl, 15.0, flow_min=5.0)[2] == "menge"


@pytest.mark.parametrize("name", HOUSES)
def test_every_design_heats_every_room(found, name):
    s = found[name]
    assert s.small and s.cheap
    assert s.small.theta_v <= s.theta_max + TOLERANCE
    assert s.cheap.total == min(d.total for d in s.designs if d.theta_v <= THETA_HP + TOLERANCE)
    assert s.cheap.invest <= s.small.invest
    for d in s.designs:
        assert not any(r.short for r in d.result.balance.rows)
        assert max(x["R"] for x in segments(d.result.balance)) <= PIPE_FRICTION_OLD
        assert d.total == pytest.approx(d.invest + 20*0.274*(d.electricity + d.pumps))
    inv = [d.invest for d in s.designs]
    assert inv == sorted(inv)


def test_cooler_water_needs_less_electricity(found):
    d = found["einfamilienhaus_1965"].designs
    a, b = max(d, key=lambda x: x.theta_v), min(d, key=lambda x: x.theta_v)
    per_kelvin = (a.electricity/b.electricity - 1)/(a.theta_v - b.theta_v)
    assert 0.008 < per_kelvin < 0.025


def test_the_critical_room_comes_first(found):
    s = found["einfamilienhaus_1965"]
    assert s.room_today == "Bad"
    one = min((d for d in s.designs if d.changed), key=lambda d: d.invest)
    assert set(one.changed) <= {"Bad Fenster", "Bad Handtuch"}


def test_cheap_radiators_or_dear_electricity_pay_for_more():
    b = example("einfamilienhaus_1965")
    base = search(b).cheap
    more = search(b, price=0.6, costs={"heizkoerper": 200.0, "anschluss": 0.0}).cheap
    assert more.theta_v < base.theta_v and len(more.changed) > len(base.changed)


def test_an_insulated_house_keeps_its_radiators():
    specs = [m for m in default_measures(example("einfamilienhaus_1965")) if m["key"] != "waermepumpe"]
    for m in specs:
        m["on"] = True
    r = json.loads(tool("heat_pump_design", _text("einfamilienhaus_1965"), json.dumps({"renovated": specs})))
    small = next(d for d in r["designs"] if "klein" in d["tags"])
    assert r["theta_today"] < 55 and small["items"]["heizkoerper"] == 0


@pytest.mark.parametrize("name", HOUSES)
def test_a_design_becomes_a_building_file(name):
    data = yaml.safe_load(_text(name))
    r = heat_pump_design(from_dict(data))
    assert len(r["designs"]) <= 8
    d = next(x for x in r["designs"] if "klein" in x["tags"])
    new = from_dict(apply_design(data, json.loads(json.dumps(d["change"]))))
    o = heat_pump_balance(new, spread=d["spread"], power=r["power"])
    assert o.theta_v == pytest.approx(d["theta_v"], abs=0.06)
    assert 1000*o.flow_circuits == pytest.approx(d["flow_circuits"], abs=1)
    assert new.heating.separator == bool(d["separator"])


def test_page_interface():
    text = _text("einfamilienhaus_1995")
    r = json.loads(tool("heat_pump_design", text, json.dumps({"costs": {"heizkoerper": 800}, "years": 15})))
    assert r["costs"]["heizkoerper"] == 800 and r["costs"]["rohr"] == COSTS["rohr"]
    assert sum(d["tags"].count("guenstig") for d in r["designs"]) == 1
    bath = next(x for d in r["designs"] if d["theta_v"] < 58 for x in d["rooms"] if x["room"] == "Bad")
    assert bath["gap"] > 0 and bath["theta_after"] < bath["theta_before"]
    assert "yaml" in json.loads(design_file(text, json.dumps(r["designs"][-1]["change"])))
    for bad in ({"theta_max": 20}, {"costs": {"heizkoerper": -1}}, {"years": 0}, {"power": 0}, {"costs": {"gold": 1}}):
        assert "error" in json.loads(tool("heat_pump_design", text, json.dumps(bad)))


def test_design_with_a_product():
    house = example("einfamilienhaus_1965")
    r = heat_pump_design(house, unit={"name": "bosch_compress_5800i_12"}, power=5)
    assert r["unit"].startswith("Bosch") and r["power"] == 12.6 and r["theta_hp"] == 60     # its data win
    assert all(d["theta_v"] <= 60.5 for d in r["designs"] if d["tags"])
    with pytest.raises(ValueError, match="höchstens 60 °C"):
        heat_pump_design(house, theta_max=65, unit={"name": "bosch_compress_5800i_12"})


def test_pumps_run_on_the_electricity_of_the_household():
    b = example("einfamilienhaus_1995")
    for d in heat_pump_design(b, price=0.20, household_price=0.40)["designs"]:
        assert d["running"] == pytest.approx(0.20*d["electricity"] + 0.40*d["pumps"], abs=1)
    with pytest.raises(ValueError):
        heat_pump_design(b, household_price=-1)
