"""Tests of homesweethome.heating_comparison against hand calculations."""

import json
import re
from pathlib import Path

import numpy as np
import pytest

from homesweethome import heating_comparison as hc
from homesweethome.browser import tool
from homesweethome.building import example, from_dict
from homesweethome.planning import quick_building

QUICK = {"year": 1965, "length": 10.0, "width": 9.0}


@pytest.fixture(scope="module")
def house():
    return example("einfamilienhaus_1965")


@pytest.fixture(scope="module")
def result(house):
    return hc.compare_heating(house)


def by(r):
    return {s["key"]: s for s in r["systems"]}


def test_yearly_cost_of_gas_by_hand():
    # 10000 kWh in 2028 and 2035, scenario mittel: 80 and 150 EUR/t; 0.20196 kg/kWh, 19 % VAT
    cost, co2 = hc.yearly_cost({"gas": 1e4}, [2028, 2035], hc.PRICES, bio=True)
    base = 0.12*1.11 - 60*0.20196e-3*1.19
    assert cost[0] == pytest.approx(1e4*(base + 80*0.20196e-3*1.19))
    assert cost[1] == pytest.approx(1e4*(base + 0.7*150*0.20196e-3*1.19 + 0.3*0.06))
    assert co2 == pytest.approx([2400.0, 1e4*(0.7*0.24 + 0.3*0.02)])


def test_escalation_and_cleaner_electricity():
    cost, co2 = hc.yearly_cost({"strom": 1000.0}, [2027, 2028, 2045], hc.PRICES, escalation=0.02)
    assert cost == pytest.approx(274*np.array([1, 1.02, 1.02**18]))
    assert co2[2] == pytest.approx(50.0) and co2[0] == pytest.approx(560 - 2/20*510)


def test_boilers_need_the_same_heat(result):
    s = by(result)
    heat = result["Q_h"] + result["Q_w"]
    assert s["gas"]["energy"]["gas"]*0.92 == pytest.approx(heat, rel=1e-3)
    assert s["pellets"]["energy"]["pellets"]*0.85 == pytest.approx(heat, rel=1e-3)
    # total = own share + years * (energy + maintenance), constant prices
    p = s["pellets"]
    assert p["total"] == pytest.approx(p["net"] + 20*(p["energy"]["pellets"]*0.09 + 450), rel=1e-4)
    assert p["cumulative"][0] == p["net"] and p["cumulative"][-1] == pytest.approx(p["total"], abs=2)
    assert p["range"][0] == p["range"][1] and s["gas"]["range"][0] < s["gas"]["total"] < s["gas"]["range"][1]


def test_subsidy(result, house):
    s = by(result)
    # application in March 2027: 30 + 12 %, cost cap 27250 EUR; hybrid on 16000 EUR; nothing for gas
    assert s["waermepumpe"]["subsidy"] == pytest.approx(0.42*27250)
    assert s["hybrid"]["subsidy"] == pytest.approx(0.42*16000)
    assert s["fernwaerme"]["subsidy"] == pytest.approx(0.42*12000)
    assert s["gas"]["subsidy"] == 0
    r = by(hc.compare_heating(house, date="2027-07-15", eu_heat_pump=False))
    assert r["waermepumpe"]["rate"] == pytest.approx(0.27) and r["pellets"]["rate"] == pytest.approx(0.42)
    assert all(x["subsidy"] == 0 for x in hc.compare_heating(house, subsidy=False)["systems"])


def test_heat_pump_gets_radiators_for_its_supply_temperature(result, house):
    s = by(result)["waermepumpe"]
    assert result["theta_v"] > 55 and s["theta_v"] == pytest.approx(55, abs=0.1)
    assert s["extra"] == 900*len(s["rooms"]) > 0
    # the hybrid keeps them, and its heat pump has more than 30 % of the heat load
    h = by(result)["hybrid"]
    assert h["extra"] == 0 and h["power"]*1000 > 0.3*result["phi_HL"] and 0.5 < h["share"] < 1
    warm = by(hc.compare_heating(house, theta_max=60, radiator=0))["waermepumpe"]
    assert warm["spf"] < s["spf"] and warm["extra"] == 0


def test_break_even_price_makes_both_equal(result, house):
    s = by(hc.compare_heating(house, prices={"strom": result["break_even"]}))
    assert s["gas"]["total"] == pytest.approx(s["waermepumpe"]["total"], rel=2e-3)


def test_tool_for_the_page_and_the_renovated_house():
    d = quick_building(QUICK)
    text = json.dumps(d)
    r = json.loads(tool("compare_heating", text, json.dumps({"systems": {"gas": {"invest": 10000}, "waermepumpe": {}}})))
    assert [s["key"] for s in r["systems"]] == ["gas", "waermepumpe"] and r["systems"][0]["invest"] == 10000
    wall = [{"key": "wand", "label": "Wand", "U_new": 0.2, "cost": 0}]
    after = json.loads(tool("compare_heating", text, json.dumps({"renovated": wall})))
    assert after["Q_h"] < 0.9*r["Q_h"] and after["phi_HL"] < r["phi_HL"]
    assert after["theta_v"] < r["theta_v"]            # the radiators of today serve a smaller load


def test_bad_input_gets_a_message():
    b = from_dict(quick_building(QUICK))
    for kw in ({"systems": {}}, {"systems": {"kohle": {}}}, {"systems": {"gas": {"invest": -1}}}, {"years": 0},
               {"prices": {"gas": 0}}, {"theta_max": 80}):
        with pytest.raises(ValueError):
            hc.compare_heating(b, **kw)


def test_page_shows_the_guide_values_of_the_library():
    page = Path(__file__).resolve().parent.parent/"docs"/"_extra"/"hauslabor"/"werkzeuge.js"
    rows = json.loads(re.search(r"^const HEAT = (\[\[.*\]\]);", page.read_text(encoding="utf-8"), re.M).group(1))
    assert rows == [[k, v["label"], v["invest"], v["maintenance"]] for k, v in hc.HEATINGS.items()]
