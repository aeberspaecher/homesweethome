"""Setting of the heating pumps: mode, head, part load, spread and hydraulic separator."""

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
from test_onepipe import book_house

from homesweethome.building import example, from_dict
from homesweethome.constants import CP_WATER, PUMP_EFFICIENCY, PUMP_PROFILE, PUMP_SIZES, RHO_WATER
from homesweethome.hvac.heat_pump import HeatPump
from homesweethome.hvac.heating_curve import HeatingCurve
from homesweethome.hvac.hydraulics import M3H, Pump
from homesweethome.hvac.pump_control import (PRESSURE, pump_setting, rooms_to_keep_open, season_factor,
                                             separator_temperatures, valve_pressure)
from homesweethome.hvac.system import balance
from homesweethome.planning import heat_pump_circuits

PAGE = Path(__file__).resolve().parent.parent/"docs"/"_extra"/"hauslabor"


@pytest.fixture(scope="module")
def gas():
    return heat_pump_circuits(example("einfamilienhaus_1965"), source="gas", spread=15, pump_head=3.5, pump_power=80)


@pytest.fixture(scope="module")
def hp():
    return heat_pump_circuits(example("einfamilienhaus_1965"), spread=7)


@pytest.fixture(scope="module")
def separator():
    return heat_pump_circuits(from_dict(book_house()), source="gas", spread=15)


def test_setting_by_hand_and_example_of_wilo():
    # 4-m pump, 1.2 m^3/h at 1.5 m: the control line H_s (1/2 + Q/(2 Q_n)) with Q_n = 2.4 sqrt(1 - H_s/4) passes the point
    p = pump_setting("heizkoerper", 1.2, 1.5)
    s = p.pump.setting
    assert p.mode == "proportional" and s*(0.5 + 0.5*1.2/(2.4*np.sqrt(1 - s/4))) == pytest.approx(1.5, abs=1e-6)
    assert p.head_at(1.0) == pytest.approx(1.5) and p.head_at(1e-6) == pytest.approx(s/2, rel=1e-4)
    # Wilo, Hydraulischer Abgleich: 0.92 m^3/h at 1.51 m, dial at 1.9 m
    assert pump_setting("heizkoerper", 0.92, 1.51).pump.setting == pytest.approx(1.9, abs=0.1)
    assert pump_setting("fussboden", 0.5, 1.5).head_at(0.25) == 1.5
    assert pump_setting("einrohr", 0.5, 1.5).mode == "constant" and pump_setting("geraet", 0.5, 1.5).mode == "flow"


def test_size_and_a_pump_that_does_not_exist():
    assert pump_setting("fussboden", 1.0, 3.0).pump.H0 == 4 and pump_setting("fussboden", 1.0, 5.0).pump.H0 == 6
    assert not pump_setting("heizkoerper", 3.0, 7.0).ok


def test_energy_is_the_sum_over_the_profile():
    assert sum(t for _, t in PUMP_PROFILE) == pytest.approx(1)
    p = pump_setting("fussboden", 1.0, 2.0)
    by_hand = sum(t*p.pump.power(x*M3H, 2.0) for x, t in PUMP_PROFILE)*6000/1000
    assert p.energy(6000) == pytest.approx(by_hand)
    fixed = pump_setting("geraet", 1.0, 2.0)
    assert fixed.energy(6000) == pytest.approx(6*fixed.power())


def test_efficiency_index_of_the_smallest_pump():
    """EEI = 0.49 P_L/P_ref at the point of largest hydraulic power, Regulation (EC) 641/2009."""
    H0, Q0 = PUMP_SIZES[0]
    p = Pump(H0=H0, Q0=Q0, eta_max=PUMP_EFFICIENCY)
    q = Q0/np.sqrt(3)
    H = 2/3*H0
    hyd = PRESSURE*H*q*M3H
    ref = 1.7*hyd + 17*(1 - np.exp(-0.3*hyd))
    load = sum(t*p.power(x*q*M3H, H*(0.5 + 0.5*x)) for x, t in PUMP_PROFILE)
    assert 0.49*load/ref == pytest.approx(0.21, abs=0.01)


def test_valves_at_part_load():
    b = balance(example("einfamilienhaus_1965"))
    c = b.building.heating.circuits[0].name
    # at full flow the largest valve pressure is that of the balancing, at no flow all of the head
    assert valve_pressure(b, [c], b.head[c], 1.0) == pytest.approx(max(r.dp_valve for r in b.rows), rel=1e-6)
    assert valve_pressure(b, [c], 2.0, 0.0) == pytest.approx(2*PRESSURE)


def test_separator_keeps_the_energy_balance():
    for q1, q2 in ((1.0, 2.0), (2.0, 1.0), (1.0, 1.0)):
        s, r = separator_temperatures(60.0, 40.0, q1, q2)
        assert q1*(s - r) == pytest.approx(q2*20.0)


def test_season_factor_by_hand_and_direction():
    curve = HeatingCurve(55.0, 45.0, -12.0, 20.0)
    te, load = np.array([-12.0, 5.0]), np.array([2.0, 1.0])
    cop = HeatPump().cop(curve.supply(te), te)
    assert season_factor(curve, te, load, gas=False) == pytest.approx(3/(2/cop[0] + 1/cop[1]))
    boiler, pump = (lambda k, g=g: season_factor(curve, te, load, g, k) for g in (True, False))
    # too much water before the separator costs the boiler, too little the heat pump
    assert boiler(2.0) < boiler(1.0) - 0.01 and boiler(0.7) == pytest.approx(boiler(1.0))
    assert pump(0.7) < pump(1.0) - 0.05 and pump(2.0) == pytest.approx(pump(1.0))


def test_boiler(gas):
    c = gas["control"]
    (p,), t = c["pumps"], c["today"]
    assert p["mode"] == "proportional" and p["setting"] > p["head"] and p["head"] == pytest.approx(gas["dp_needed"]/9.733, abs=0.01)
    assert p["valve"]["own"] < p["valve"]["constant"]
    # what the display shows: rho g H Q over the efficiency, and less with less water
    assert p["power"] == p["points"][0]["power"] > p["power_low"] == p["points"][-1]["power"]
    assert 0.15 < 9.733*gas["flow_circuits"]/3600*p["head"]/p["power"] < PUMP_EFFICIENCY
    # the same season as the efficiency of the tool
    now = next(r for r in c["spreads"] if r["spread"] == 15)
    assert now["factor"] == pytest.approx(gas["boiler"]["eta_year"], abs=0.002)
    assert c["spreads"][0]["factor"] < c["spreads"][-1]["factor"] and c["spreads"][0]["pumps"] > c["spreads"][-1]["pumps"]
    # a pump at 3.5 m: more water, warmer return, less condensing
    assert t["strong"] and t["kwh"] == pytest.approx(0.080*c["hours"], abs=1)
    assert t["flow"] > 1.5*gas["flow_circuits"] and t["theta_r"] > t["theta_r_set"] + 5 and t["factor"] < t["factor_set"] - 0.01
    assert c["separator"] is None and c["keep_open"] is None


def test_heat_pump(hp):
    c = hp["control"]
    assert c["pumps"][0]["mode"] == "flow" and c["pumps"][0]["setting"] is None and c["today"] is None
    total = [r["energy"] + r["pumps"] for r in c["spreads"]]
    k = int(np.argmin(total))
    assert 0 < k < len(total) - 1                        # neither the smallest nor the largest spread
    r = c["spreads"][k]
    assert r["energy"] == pytest.approx(c["heat"]/r["factor"], rel=1e-3)
    flow = {t["emitter"]: t["flow"] for q in hp["circuits"] for s in q["strands"] for t in s["rows"]}
    open_ = c["keep_open"]["rooms"]
    assert sum(flow[n] for n in open_) >= hp["flow_min"] - 2 > sum(flow[n] for n in open_[:-1])


def test_rooms_to_keep_open_if_nothing_suffices():
    b = balance(example("einfamilienhaus_1965"))
    assert rooms_to_keep_open(b, 100.0) is None and len(rooms_to_keep_open(b, 1e-6)) == 1


def test_separator_in_the_house(separator):
    c = separator["control"]
    kinds = {p["name"]: p["kind"] for p in c["pumps"]}
    assert kinds == {"Heizkörper": "einrohr", "Fußboden OG": "fussboden"}
    s = c["separator"]
    at = dict(zip(s["ratio"], s["open"], strict=True))
    assert at[1.0] > at[1.5] > at[3.0] and at[0.5] == at[1.0]
    # half the flow behind the separator is like twice the flow before it
    assert s["half"][s["ratio"].index(1.0)] == at[2.0]
    assert s["flow"]*RHO_WATER*CP_WATER/3.6e6*(separator["theta_v"] - separator["theta_r"]) == pytest.approx(
        sum(t["phi_out"] for q in separator["circuits"] for x in q["strands"] for t in x["rows"]), rel=0.01)


def test_values_are_checked():
    with pytest.raises(ValueError, match="größer als null"):
        heat_pump_circuits(example("einfamilienhaus_1965"), pump_head=0)


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_hints(gas, hp, separator):
    js = """global.window = {}; require(process.argv[1]);
const {r, p} = JSON.parse(require("fs").readFileSync(0, "utf8")); console.log(JSON.stringify(window.HINTS.hydraulicHints(r, p)));"""

    def hints(r):
        out = subprocess.run(["node", "-e", js, str(PAGE/"hinweise.js")], input=json.dumps({"r": r, "p": {"heat": 0.12, "power": 0.30}}),
                             capture_output=True, text=True, check=True).stdout
        assert "undefined" not in out and "NaN" not in out and "null" not in out
        return {q["id"]: q for q in json.loads(out)}

    found = hints(gas)
    assert {"pumpe-zu-stark", "pumpe-tauschen", "ueberstroemventil"} <= set(found)
    assert "Wirkungsgrad" in found["pumpe-zu-stark"]["why"] and "3,5 m" in found["pumpe-zu-stark"]["why"]
    assert "mindestwasser" in hints(hp) and "weiche-vorlauf" not in hints(hp)
    found = hints(separator)
    assert "weiche-ruecklauf" in found and "ueberstroemventil" not in found
    right = {**gas, "control": {**gas["control"], "today": None}}
    assert not {"pumpe-zu-stark", "pumpe-zu-schwach", "pumpe-tauschen"} & set(hints(right))
