"""Tests of the ventilation concept after DIN 1946-6 against the worked example of MAICO and hand calculations."""
import json
from importlib import resources

import pytest

from homesweethome import ventilation_concept as vc
from homesweethome.building import example
from homesweethome.ventilation import nominal_air_flow


@pytest.fixture(scope="module")
def house():
    return example("einfamilienhaus_1965")


def heated(building):
    return [r for r in building.rooms if r.heated]


def test_example_of_the_planning_guide():
    # MAICO: flat of 54 m^2, 135 m^3, n50 = 1.0, one storey, little wind, many people, well insulated; kitchen and bathroom
    assert round(vc.infiltration(135.0, 1.0)) == 5
    assert round(vc.moisture_flow(54.0, "hoch", "hoch")) == 20
    total = vc.total_flow(54.0, [40.0, 40.0])
    assert round(total) == 80                                   # the sum, below 1.2 x 67.3 = 80.7
    q = vc.stages(total)
    assert (round(q["RL"]), round(q["NL"]), round(q["IL"])) == (56, 80, 104)


def test_infiltration_by_wind_and_storeys():
    assert [vc.infiltration(100.0, 2.0, n, w) for w in ("schwach", "stark") for n in (1, 2)] == pytest.approx([8.0, 12.0, 16.0, 18.0])
    assert vc.infiltration(100.0, 2.0, 3) == vc.infiltration(100.0, 2.0, 2)
    with pytest.raises(ValueError, match="Windlage"):
        vc.infiltration(100.0, 2.0, 1, "sturm")


def test_moisture_factors_and_occupancy():
    q = -0.002*100**2 + 1.15*100 + 11
    assert [vc.moisture_flow(100.0, i, o)/q for i in ("hoch", "gering") for o in ("gering", "hoch")] == pytest.approx([0.2, 0.3, 0.3, 0.4])
    assert vc.occupancy(120.0, 3) == "gering" and vc.occupancy(119.0, 3) == "hoch"


def test_total_flow_lies_between_nominal_flow_and_its_limit():
    q = nominal_air_flow(100.0)["NL"]
    assert vc.total_flow(100.0, [40.0, 20.0]) == q                            # few wet rooms: the nominal flow
    assert vc.total_flow(100.0, [40.0, 40.0, 20.0, 20.0]) == 120.0            # their sum
    assert vc.total_flow(100.0, [40.0]*5) == pytest.approx(1.2*q)             # never more than 1.2 times


def test_nominal_flow_outside_the_curve():
    assert nominal_air_flow(12.0) == nominal_air_flow(20.0)
    assert nominal_air_flow(20.0)["NL"] == pytest.approx(33.2)
    assert nominal_air_flow(250.0)["NL"] == pytest.approx(nominal_air_flow(210.0)["NL"] + 16.0)


def test_rooms_share_the_total(house):
    rows = vc.room_flows(heated(house), 4)
    total = vc.total_flow(house.heated_area, [40.0, 40.0, 20.0])
    assert sum(r["supply"] for r in rows) == pytest.approx(total) == pytest.approx(sum(r["exhaust"] for r in rows))
    by = {r["name"]: r for r in rows}
    assert by["Küche"]["exhaust"] == pytest.approx(0.4*total) and by["WC"]["exhaust"] == pytest.approx(0.2*total)
    assert by["Flur"]["supply"] == by["Flur"]["exhaust"] == 0.0
    # two sleepers need 30 m^3/h: with the factor 2.0 of 10.5 it would be 24, 2.5 of 11 gives 28.7, 3.0 of 11.5 gives 32.9
    assert by["Eltern"]["factor"] == 3.0 and by["Eltern"]["enough"]
    assert by["Eltern"]["supply"] == pytest.approx(3.0/11.5*total)
    assert by["Kind 1"]["factor"] == 2.0 and by["Kind 1"]["enough"]


def test_concept_of_the_house(house):
    leaky = vc.ventilation_concept(house, 4)
    tight = vc.ventilation_concept(house, 4, n50=1.5)
    assert leaky["due"] and not leaky["needed"] and leaky["missing"] == 0.0
    assert tight["needed"] and tight["storeys"] == 2
    assert tight["infiltration"] == pytest.approx(0.06*house.heated_volume*1.5)
    assert tight["infiltration"] + tight["missing"] == pytest.approx(tight["flows"]["FL"])
    assert tight["infiltration"] + tight["inlets"] == pytest.approx(tight["flows"]["RL"])
    # at this airtightness the joints would just do
    assert not vc.ventilation_concept(house, 4, n50=1.0001*tight["n50_enough"])["needed"]
    assert vc.ventilation_concept(house, 4, n50=0.9999*tight["n50_enough"])["needed"]
    assert leaky["design"] == {"n50": 2.0, "needed": True}
    assert vc.ventilation_concept(house, 4, reason="neubau")["design"]["n50"] == 1.5
    assert not vc.ventilation_concept(house, 4, reason="nichts")["due"]
    # wind and better insulation both help
    assert vc.ventilation_concept(house, 4, n50=2.0, wind="stark")["needed"] is False
    assert tight["other_wind"] == vc.ventilation_concept(house, 4, n50=1.5, wind="stark")["needed"]


def test_wrong_input(house):
    for kw in ({"reason": "umzug"}, {"insulation": "mittel"}, {"persons": 0}, {"n50": -1.0}):
        with pytest.raises(ValueError):
            vc.ventilation_concept(house, **kw)


def test_through_the_page():
    pytest.importorskip("yaml")
    from homesweethome.browser import tool
    text = (resources.files("homesweethome")/"data"/"buildings"/"einfamilienhaus_1965.yaml").read_text(encoding="utf-8")
    r = json.loads(tool("ventilation_check", text, json.dumps({"persons": 4, "n50": 1.5, "wind": "stark", "insulation": "hoch"})))
    c = r["concept"]
    assert c["wind"] == "stark" and c["insulation"] == "hoch" and r["needed"] == c["needed"]
    assert sum(q["supply"] for q in c["rooms"]) == pytest.approx(c["stages"]["NL"], abs=3)
