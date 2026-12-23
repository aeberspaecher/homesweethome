"""Tests of homesweethome.dhw against hand calculations."""

import numpy as np
import pytest

from homesweethome import dhw


def test_draw_energy_and_mixing():
    assert dhw.draw_energy(100, 60, 10) == pytest.approx(1.163*100*50/1000)
    # 40 l at 40 degC from 60 degC hot water and 10 degC cold water: 24 l hot
    assert dhw.mixed_volume(40, 40, 60, 10) == pytest.approx(24.0)


def test_storage_loss_scales_with_difference():
    assert dhw.storage_loss(90, 65, 20) == pytest.approx(90)
    assert dhw.storage_loss(90, 50, 20) == pytest.approx(60)


def test_gmodg_insulation_table():
    assert dhw.gmodg_insulation(0.016) == 0.020
    assert dhw.gmodg_insulation(0.028) == 0.030
    assert dhw.gmodg_insulation(0.050) == pytest.approx(0.050)
    assert dhw.gmodg_insulation(0.150) == pytest.approx(0.100)


def test_pipe_loss_hand_calculation():
    # 18 mm pipe, 20 mm insulation lambda 0.035, 55 degC water, 20 degC air
    D = 0.058
    R = np.log(D/0.018)/(2*np.pi*0.035) + 1/(8*np.pi*D)
    assert dhw.pipe_loss(0.018, 0.020, 55, 20) == pytest.approx(35/R)
    bare = dhw.pipe_loss(0.018, 0.0, 55, 20)
    assert bare == pytest.approx(35*8*np.pi*0.018)
    assert bare > 2*dhw.pipe_loss(0.018, 0.020, 55, 20)


def test_pipe_volume_and_hygiene():
    assert dhw.pipe_volume(0.016, 10) == pytest.approx(np.pi/4*0.016**2*10*1000)
    h = dhw.hygiene_check(58, 52, storage_volume=300, pipe_litres=2.0)
    assert not h["large"] and not h["storage_ok"] and not h["return_ok"]
    assert dhw.hygiene_check(60, 55, storage_volume=500)["large"]


def test_pipe_heat_capacity():
    c = dhw.pipe_heat_capacity(0.016, 0.018, 1.0)
    assert c == pytest.approx(np.pi/4*0.016**2*4.18e6 + np.pi/4*(0.018**2 - 0.016**2)*3.45e6)


# --- pipes through the day and the whole system -------------------------------------------------
def test_class_loss_table_of_the_regulation():
    # ecodesign limit (class C) as tabulated by BDH, Informationsblatt 60: 69.2 W at 100 l, 116.7 W at 500 l
    assert dhw.class_loss(100, "C") == pytest.approx(69.2, abs=0.05)
    assert dhw.class_loss(500, "C") == pytest.approx(116.7, abs=0.05)
    assert dhw.class_loss(0, "C") == 0.0


def test_pipe_day_against_exponential_cooling():
    # filled in the first of 24 hours, then 23 h of cooling with a time constant of 2 h
    C, UA = 7200.0, 1.0
    filled = np.arange(24) == 0
    theta, before, loss = dhw.pipe_day(filled, 60, 20, C, UA)
    assert theta[0] == 60 and theta[4] == pytest.approx(20 + 40*np.exp(-4*3600/7200))
    assert before[0] == theta[-1]
    # by the energy balance: one hour at 60 degC and the heat content released in 23 hours
    assert loss == pytest.approx((UA*40*3600 + C*40*(1 - np.exp(-23*3600/7200)))/3.6e6)
    # never filled: at room temperature without loss
    theta, _, loss = dhw.pipe_day(np.zeros(24, bool), 60, 20, C, UA)
    assert (theta == 20).all() and loss == 0


def test_hot_water_hand_calculation():
    r = dhw.hot_water(persons=4, litres=50, volume=300, standing_loss=90, theta_store=60, length=10, cellar_length=10,
                      insulation=None, pump_power=10, gas=0.10, electricity=0.30)
    useful = 4*50*1.163*30/1000*365
    store = 90*(60 - 15)/45*8.76
    pipes = (dhw.pipe_loss(0.018, 0.02, 60, 15) + dhw.pipe_loss(0.015, 0.02, 55, 15))*10*8.76     # day and night
    assert r["useful"] == pytest.approx(useful, abs=1) and r["store"] == pytest.approx(store, abs=1)
    assert r["pipe_cellar"] == pytest.approx(pipes, abs=1) and r["pipe_heated"] == 0 and r["gain"] == 0
    assert r["final"] == pytest.approx((useful + store + pipes)/0.9, abs=2)
    assert r["pump_energy"] == pytest.approx(10*8.76, abs=1)
    assert r["cost"] == pytest.approx((useful + store + pipes)/0.9*0.10 + 87.6*0.30, abs=1)
    # flow that carries the loss with a drop of 5 K
    assert r["flow"] == pytest.approx(pipes/8.76/(1.163*5), abs=1)


def test_pump_runs_on_the_electricity_of_the_household():
    kw = {"heating": "waermepumpe", "pump_power": 100, "electricity": 0.20}
    one, two = dhw.hot_water(**kw), dhw.hot_water(**kw, household_price=0.40)
    assert two["cost"] - one["cost"] == pytest.approx(100*8.76*0.20, abs=1)
    # direct electric heating too: no heat pump, no tariff for it
    r = dhw.hot_water(heating="strom", pump="keine", store_in_cellar=True, cellar_length=12, electricity=0.20, household_price=0.40)
    assert r["cost"] == pytest.approx(0.40*r["final"], abs=1)


def test_hot_water_pump_and_levers():
    day = dhw.hot_water()
    night = dhw.hot_water(hours=range(6, 22))
    button = dhw.hot_water(pump="taster")
    none = dhw.hot_water(pump="keine")
    assert day["heat"] > night["heat"] > button["heat"] > none["heat"]
    assert day["waste"] == 0 and none["waste"] > button["waste"] == 0
    levers = {x["key"]: x for x in day["levers"]}
    assert levers["pump_button"]["euro"] == pytest.approx(day["cost"] - button["cost"], abs=1)
    assert levers["pump_off"]["euro"] == pytest.approx(day["cost"] - none["cost"], abs=1)
    # together: button and insulation; the new tank does not pay back
    assert day["together"]["parts"] == ["Pumpe nur auf Knopfdruck", "Rohre dämmen wie vorgeschrieben"]
    both = dhw.hot_water(pump="taster", insulation=None)
    assert day["together"]["euro"] == pytest.approx(day["cost"] - both["cost"], abs=1)
    assert not {"pump_night", "pump_button", "pump_off"} & {x["key"] for x in none["levers"]}
    # losses inside the heated rooms count less, because they help to heat in winter
    inside = dhw.hot_water(cellar_length=0, store_in_cellar=False)
    assert 0 < inside["gain"] < inside["store"] + inside["pipe_heated"]
    assert dhw.hot_water(hours=[])["circulation"] == "keine"


def test_hot_water_hygiene():
    h = dhw.hot_water(hours=range(6, 22))["hygiene"]
    assert not h["large"] and h["storage_ok"] and h["return_ok"] and h["off_ok"] and h["off_hours"] == 8
    r = dhw.hot_water(length=16, diameter=0.016, hours=range(8, 20))       # 3.2 l: large, pump off for 12 h
    assert r["hygiene"]["large"] and r["hygiene"]["off_ok"] is False
    assert not {"pump_button", "pump_off"} & {x["key"] for x in dhw.hot_water(length=16)["levers"]}
    # small and without circulation 50 degC are enough, with circulation not
    assert dhw.hot_water(theta_store=52, pump="keine")["raise"] is None
    r = dhw.hot_water(theta_store=52)
    assert not r["hygiene"]["storage_ok"] and not r["hygiene"]["return_ok"] and r["raise"]["euro"] < 0
    assert any(x["key"] == "cooler" for x in dhw.hot_water(theta_store=65)["levers"])


@pytest.mark.parametrize("wrong", [{"cellar_length": 20}, {"length": 0}, {"theta_store": 90}, {"pump": "x"},
                                   {"heating": "x"}, {"persons": -1}, {"diameter": 0.017}, {"standing_loss": -5}])
def test_hot_water_refuses_nonsense(wrong):
    with pytest.raises(ValueError):
        dhw.hot_water(**wrong)


def test_hot_water_through_the_page():
    import json
    from pathlib import Path

    from homesweethome.browser import tool
    pytest.importorskip("yaml")
    text = (Path(dhw.__file__).parent/"data"/"buildings"/"einfamilienhaus_1965.yaml").read_text(encoding="utf-8")
    r = json.loads(tool("hot_water", text, json.dumps({"heating": "waermepumpe", "insulation": None})))
    assert r["heat"] > r["useful"] and len(r["day"]["supply"]) == len(r["day"]["hour"]) == 288
    assert r["final"] < r["heat"]/2
    assert "error" in json.loads(tool("hot_water", text, json.dumps({"length": 0})))
