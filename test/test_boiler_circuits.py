"""Hydraulic balancing with a condensing gas boiler in place of the heat pump."""

import json
from pathlib import Path

import pytest

import homesweethome
from homesweethome.browser import tool
from homesweethome.building import example
from homesweethome.constants import CP_WATER, RHO_WATER
from homesweethome.hvac.boiler import boiler_efficiency, flue_dew_point
from homesweethome.planning import heat_pump_circuits

DATA = Path(homesweethome.__file__).parent/"data"/"buildings"
LPH = RHO_WATER*CP_WATER/3.6e6            # W/K per l/h


@pytest.fixture(scope="module")
def house():
    return example("siedlungshaus_1928")


@pytest.fixture(scope="module")
def gas(house):
    return heat_pump_circuits(house, source="gas", spread=15)


def test_same_balance_for_both(house):
    """At the same supply temperature and spread the radiators need the same water and valves."""
    a, b = (heat_pump_circuits(house, source=s, spread=10, theta_v=70, power=12) for s in ("gas", "waermepumpe"))
    rows = lambda r: [(t["emitter"], t["flow"], t["kv"]) for c in r["circuits"] for s in c["strands"] for t in s["rows"]]
    assert rows(a) == rows(b) and a["theta_r"] == b["theta_r"]
    assert a["boiler"] and b["boiler"] is None
    # no line to an outdoor unit: the pump only drives the circuits (9.81 kPa per m of water)
    head = max(f["head"] for f in a["floors"] if f["floor"] == a["floor"])
    assert a["line_length"] == 0 and a["dp_needed"] == pytest.approx(9.79*head, abs=0.15)


def test_flows_and_efficiency_by_hand(gas):
    """Heat load = flow x spread; the efficiency follows from the return, the nominal flow from 20 K."""
    assert gas["flow_circuits"]*LPH*(gas["theta_v"] - gas["theta_r"]) == pytest.approx(gas["phi_HL"], rel=0.01)
    assert gas["flow_unit"]*LPH*20 == pytest.approx(gas["phi_HL"], rel=0.01)
    b = gas["boiler"]
    assert b["dew"] == pytest.approx(flue_dew_point() - 5, abs=0.06)
    assert b["eta"] == pytest.approx(float(boiler_efficiency(gas["theta_r_hp"])), abs=1e-3)
    assert b["eta"] < b["eta_year"] < 1.11 and 0 < b["condensing"] <= 1
    assert gas["theta_r_hp"] > b["dew"] and b["theta_e"] > -12      # too warm on the coldest day only
    assert not gas["separator"] and gas["flow_max"] == 1400


def test_more_supply_cools_the_return(gas, house):
    """With balanced valves less water flows at a higher supply temperature and it comes back colder."""
    assert gas["curve"]["theta_r"] == sorted(gas["curve"]["theta_r"], reverse=True)
    hot = heat_pump_circuits(house, source="gas", spread=15, theta_v=80)
    assert hot["theta_r_hp"] < gas["boiler"]["dew"] and hot["boiler"]["eta"] > gas["boiler"]["eta"]
    assert hot["boiler"]["condensing"] == 1


def test_wide_spread_leaves_the_floor_heating_alone():
    """25 K wanted for the radiators does not take the load from the mixed underfloor circuit."""
    a, b = (heat_pump_circuits(example("einfamilienhaus_1995"), source="gas", spread=s) for s in (15, 25))
    floor = lambda r: sum(t["phi"] for c in r["circuits"] if c["mixed"] for s in c["strands"] for t in s["rows"])
    assert floor(b) == pytest.approx(floor(a), rel=0.15) and b["theta_r"] < a["theta_r"]


def test_browser_and_errors():
    text = (DATA/"einfamilienhaus_1995.yaml").read_text(encoding="utf-8")
    r = json.loads(tool("heat_pump_circuits", text, json.dumps({"source": "gas", "spread": 25, "flow_min": 900})))
    assert r["source"] == "gas" and r["separator"] and r["flow_min"] == 900
    assert "30 K" in json.loads(tool("heat_pump_circuits", text, json.dumps({"source": "gas", "spread": 40})))["error"]
    assert "20 K" in json.loads(tool("heat_pump_circuits", text, json.dumps({"spread": 25})))["error"]
    assert "Wärmeerzeuger" in json.loads(tool("heat_pump_circuits", text, json.dumps({"source": "holz"})))["error"]
