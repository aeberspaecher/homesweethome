"""Tests of homesweethome.planning, the questions behind the tools of the Hauslabor page."""

import json

import numpy as np
import pytest

from homesweethome import planning as pl
from homesweethome.browser import analyse, quick_house, tool
from homesweethome.building import construction, example, from_dict
from homesweethome.heatload import heat_load
from homesweethome.hvac.heating_curve import HeatingCurve, log_mean_excess
from homesweethome.simulation import simulate

QUICK = {"year": 1965, "length": 10.0, "width": 9.0}


@pytest.fixture(scope="module")
def quick():
    return from_dict(pl.quick_building(QUICK))


@pytest.fixture(scope="module")
def old_house():
    return example("siedlungshaus_1928")


# --- quick house ------------------------------------------------------------------------------
def test_later_insulation_adds_its_resistance():
    plain, better = (pl.quick_building({**QUICK, "wall_insulation": d}) for d in (0.0, 0.14))
    U0, U1 = (d["assemblies"]["aussenwand"]["U"] for d in (plain, better))
    assert 1/U1 == pytest.approx(1/U0 + 0.14/0.035, rel=3e-3)


def test_quick_building_rejects_windows_older_than_the_house():
    with pytest.raises(ValueError, match="Fenster"):
        pl.quick_building({**QUICK, "window_year": 1950})


def test_window_known_by_U_and_g_lets_the_sun_in():
    c = construction("fenster", {"U": 2.7, "g": 0.5})
    assert c.kind == "window" and c.g_w == 0.5
    assert construction("wand", {"U": 1.0}).kind == "opaque"
    d = pl.quick_building(QUICK)
    sun = from_dict(d)
    del d["assemblies"]["fenster"]["g"]
    dark = from_dict(d)
    # same heat load (no sun in the norm), less heating over the year
    assert heat_load(sun).phi_HL == pytest.approx(heat_load(dark).phi_HL)
    c = pl._year("mittel")
    assert simulate(sun, c).Q_h < 0.95*simulate(dark, c).Q_h


# --- measures and roadmap -----------------------------------------------------------------------
def test_insulate_plain_and_layered(quick, old_house):
    c = quick.constructions["aussenwand"]
    assert pl.insulate(c, 0.2).U == pytest.approx(0.2)
    assert pl.insulate(c, 5.0) is c
    wall = old_house.constructions["aussenwand"]
    new = pl.insulate(wall, 0.2)
    d = new.assembly.thickness - wall.assembly.thickness
    assert d == pytest.approx(0.035*(1/0.2 - 1/wall.U), abs=1e-4)
    with pytest.raises(ValueError):
        pl.insulate(wall, 0.0)


def test_measures_with_subsidy(quick):
    specs = pl.default_measures(quick)
    by = {s["key"]: s for s in specs}
    assert by["fenster"]["on"] and by["wand"]["on"] and by["waermepumpe"]["on"]
    wall = dict(by["wand"], cost=40000.0)
    ms, notes = pl.make_measures(quick, [wall, dict(by["fenster"], on=False)], subsidy=True)
    # BEG single measure without roadmap: 15 % of at most 30 000 EUR per dwelling
    assert [m.name for m in ms] == ["Außenwände"]
    assert notes["Außenwände"]["subsidy"] == pytest.approx(4500.0)
    assert ms[0].cost == pytest.approx(35500.0)
    assert notes["Außenwände"]["U"] == pytest.approx(0.2)
    with pytest.raises(ValueError, match="kein Bauteil"):
        pl.make_measures(quick, [{"key": "bauteil:gibtsnicht", "label": "x", "U_new": 0.2}])
    with pytest.raises(ValueError, match="denselben Namen"):
        pl.make_measures(quick, [wall, wall])


def test_roadmap_steps_lower_the_heat_load_by_hand(quick):
    wall = next(s for s in pl.default_measures(quick) if s["key"] == "wand")
    hp = {"key": "waermepumpe", "label": "Wärmepumpe", "cost": 30000}
    planner, notes = pl.make_planner(quick, [wall, hp])
    r = pl.plan_result(planner, ["Außenwände", "Wärmepumpe"], notes)
    s0, s1, s2 = r["steps"]
    A = sum(e.area for _, e in quick.envelope() if e.construction.name == "aussenwand")
    dU = quick.constructions["aussenwand"].U - 0.2
    assert s0["phi_HL"] - s1["phi_HL"] == pytest.approx(A*dU*(20 - quick.location.theta_e), rel=0.01)
    assert s2["phi_HL"] == s1["phi_HL"] and s2["spf"] > 2 and s1["spf"] is None
    # nothing but energy in the unchanged house: the same costs grow every year
    assert len(r["years"]) == len(r["cost"]) == 21 and np.all(np.diff(r["cost0"]) > 0)
    o = pl.order_result(planner)
    assert o["n"] == 2 and o["best"][0]["cost"] <= o["worst"]["cost"]


# --- the single questions -----------------------------------------------------------------------
def test_summer_shading_and_night_air_help(quick):
    r = pl.summer(quick)
    Kh = np.array([c["Kh"] for c in r["cases"]])
    assert np.all(Kh[1:] <= Kh[0]) and np.all(Kh[3] <= Kh[1])
    assert len(r["week"]["before"]) == 168 and r["worst"] in r["rooms"]


def test_cold_corners(quick, old_house):
    r = pl.cold_corners(old_house, balcony=True)
    assert [d["name"] for d in r["details"]][0] == "Außenecke" and len(r["details"]) == 4
    U = r["U"]
    for d in r["details"]:
        # definition of f_Rsi between 20 and -5 degC, and always colder than the plain wall
        assert d["theta_si"] == pytest.approx(-5 + 25*d["f_rsi"], abs=0.2)
        assert d["f_rsi"] < 1 - 0.25/(1/U + 0.12) + 0.01
        T = [t for row in d["field"]["theta"] for t in row if t is not None]
        assert min(T) >= -5.1 and max(T) <= 20.1
        # room and outside air are both marked and named, and the coldest point is in the picture
        assert {q["side"] for q in d["field"]["air"]} == {"innen", "außen"}
        assert {"innen", "außen"} <= {t["text"].split(",")[0] for t in d["field"]["tags"]}
        x0, y0, x1, y1 = d["field"]["view"]
        for x, y in [d["field"]["coldest"], *((t["x"], t["y"]) for t in d["field"]["tags"])]:
            assert x0 <= x <= x1 and y0 <= y <= y1
        # the inner surface: coldest where the check says so, pointing into the room, not into the body
        assert min(t for q in d["field"]["surface"] for t in q["theta"]) == pytest.approx(d["theta_si"], abs=0.06)
        for q in d["field"]["surface"]:
            x, y = ((a + b)/2 + 1e-3*n for a, b, n in zip(q["start"], q["end"], q["room"], strict=True))
            assert not any(g["rect"][0] < x < g["rect"][2] and g["rect"][1] < y < g["rect"][3] for g in d["field"]["rects"])
    # in the corner the surface gets steadily warmer with the distance, up to the undisturbed wall
    for q in r["details"][0]["field"]["surface"]:
        assert np.all(np.diff(q["theta"]) >= 0) and q["theta"][-1] - q["theta"][0] > 1
        assert q["theta"][-1] == pytest.approx(r["theta_wall"], abs=0.5)
    # surface temperatures by hand: 25 K over R = 1/U - 0.17 + 0.25 + 0.04
    assert r["theta_wall"] == pytest.approx(20 - 25*0.25/(1/U + 0.12), abs=0.1)
    assert (r["theta_mould"], r["theta_dew"]) == (12.6, 9.3)
    # the outside corner is coldest right in the corner of the room
    D = old_house.constructions[r["wall"]].assembly.thickness
    assert r["details"][0]["field"]["coldest"] == pytest.approx([D, D])
    with pytest.raises(ValueError, match="Aufbau"):
        pl.cold_corners(quick)


def test_heat_load_range_shrinks_with_knowledge(quick):
    r = pl.heat_load_range(quick, n=200)
    assert r["p5"] < r["nominal"] < r["p95"] and sum(r["hist"]["counts"]) == 200
    known = pl.heat_load_range(quick, {i["name"]: "gemessen" for i in r["inputs"]}, n=200)
    assert known["p95"] - known["p5"] < 0.5*(r["p95"] - r["p5"])
    assert r["inputs"][0]["name"] == "aussenwand"


def test_consumption_check_finds_its_own_number(quick):
    r = pl.consumption_check(quick, 30000)
    assert r["measured"] == pytest.approx(30000/1.11, abs=1)
    assert r["calculated"] == pytest.approx((r["Q_h"] + 12.5*quick.heated_area)/0.9, abs=2)
    same = pl.consumption_check(quick, r["calculated"]/10.0, "oel_l")
    assert same["factor"] == pytest.approx(1.0, abs=1e-3) and same["theta_shift"] == pytest.approx(0.0, abs=0.05)
    with pytest.raises(ValueError, match="Einheit"):
        pl.consumption_check(quick, 100)


def test_heat_pump_check(quick):
    r = pl.heat_pump_check(quick, kWp=8.0, L_W=55.0, distance=6.0, place="Wand")
    # point source with directivity 4: L = L_W + 10 lg(Q/(4 pi r^2))
    assert r["sound"]["level"] == pytest.approx(55 + 10*np.log10(4/(4*np.pi*36)), abs=0.06)
    assert 0 < r["power"] <= 1.4*r["phi_HL"]/1000 + 0.5
    p = r["pv"]
    assert p["import"] + p["generation"] == pytest.approx(p["demand"] + p["export"], abs=3)
    assert p["cost"] < p["cost_without"]
    small = pl.heat_pump_check(quick, power=0.5*r["power"])
    assert small["backup_share"] > r["backup_share"] and small["bivalence"] > r["bivalence"]


@pytest.mark.parametrize("name", ["einfamilienhaus_1965", "stadthaus_1905"])
def test_every_tool_proposes_the_same_heat_pump(name):
    from homesweethome.heat_pump_design import search
    from homesweethome.heating_comparison import compare_heating
    from homesweethome.thermal_response import cooling_down
    house = example(name)
    size = pl.heat_pump_check(house)["power"]
    # the supply temperature is a matter of the radiators, not of the size
    big = {k: 3*v if isinstance(v, (int, float)) else v for k, v in pl.default_radiators(house).items()}
    assert pl.heat_pump_check(house, radiators=big)["power"] == size
    assert pl.heat_pump_circuits(house)["power"] == size and search(house).power == size
    heat_pump = next(h for h in compare_heating(house, systems={"waermepumpe": {}})["systems"] if h["key"] == "waermepumpe")
    assert heat_pump["power"] == size and cooling_down(house)["year"]["hp"] == size


def test_energy_prices_are_the_same_everywhere():
    import inspect

    from homesweethome import constants, heat_pump_design
    from homesweethome.heating_comparison import PRICES
    from homesweethome.renovation import Prices
    # a bill of 1 kWh (gross calorific value) pays for 1/1.11 kWh of net calorific value
    assert Prices().gas == pytest.approx(PRICES["gas"]*1.11) == pytest.approx(constants.GAS_PRICE)
    default = lambda f, name: inspect.signature(f).parameters[name].default
    assert {Prices().strom_wp, PRICES["strom"], default(pl.make_planner, "electricity"),
            default(heat_pump_design.search, "price")} == {constants.HP_ELECTRICITY_PRICE}
    assert {Prices().strom, default(pl.heat_pump_check, "price")} == {constants.ELECTRICITY_PRICE}
    assert default(pl.make_planner, "gas") == constants.GAS_PRICE


def test_ventilation_check(quick):
    r = pl.ventilation_check(quick, persons=3, n50=1.0, f_rsi=0.7)
    # 0.06 n50 V through the joints: two storeys, little wind (DIN 1946-6)
    assert r["infiltration"] == pytest.approx(0.06*quick.heated_volume, abs=1)
    assert r["needed"] and r["infiltration"] < r["flows"]["FL"]
    # over the year 0.07 n50 V (DIN V 18599-2); 80 % of the nominal flow comes back, but not of the air through the joints, which bypasses the unit
    h = r["heat"]
    assert h["with"] == pytest.approx(0.2*h["without"] + h["joints"], abs=2)
    assert h["joints"] == pytest.approx(h["without"]*0.07*quick.heated_volume/r["flows"]["NL"], rel=0.02)
    leaky = pl.ventilation_check(quick, persons=3, n50=12.0, f_rsi=0.7)["heat"]
    assert leaky["with"] > leaky["without"] == leaky["joints"]      # no gain in a leaky house
    m = r["months"]
    assert all(a >= b for a, b in zip(m["infiltration"], m["NL"], strict=True))
    assert not pl.ventilation_check(quick, n50=12.0)["needed"]


# --- heating curve in closed form -------------------------------------------------------------
def test_heating_curve_gives_the_log_mean_excess():
    c = HeatingCurve(55.0, 45.0, -12.0, 20.0)
    te = np.array([-12.0, -3.0, 5.0, 12.0, 30.0])
    tv, tr = c.supply_return(te)
    assert (tv[0], tr[0]) == pytest.approx((55.0, 45.0))
    assert tv[-1] == tr[-1] == 20.0
    design = log_mean_excess(55.0, 45.0, 20.0)
    for a, b, t in zip(tv[:4], tr[:4], te[:4], strict=True):
        assert log_mean_excess(a, b, 20.0) == pytest.approx(design*c.load(t)**(1/c.n))


# --- through the entry points of the page -------------------------------------------------------
def test_page_entry_points():
    pytest.importorskip("yaml")
    text = json.loads(quick_house(json.dumps({**QUICK, "name": "Test"})))["yaml"]
    d = json.loads(analyse(text, simulate=False))
    assert d["warnings"] == [] and d["source"]["name"] == "Test"
    specs = d["measures"]
    now = json.loads(tool("ventilation_check", text, json.dumps({"persons": 2})))
    assert now["n50"] == from_dict(d["source"]).n50
    tight = next(s for s in specs if s["key"] == "dichtheit") | {"on": True, "n50_new": 1.5}
    after = json.loads(tool("ventilation_check", text, json.dumps({"persons": 2, "renovated": [tight]})))
    assert after["n50"] == 1.5
    assert "error" in json.loads(tool("gibtsnicht", text))
    assert "error" in json.loads(tool("summer", "name: x"))
    assert "error" in json.loads(quick_house(json.dumps({**QUICK, "wall": "gibtsnicht"})))


# --- small levers ---------------------------------------------------------------------------------
def test_small_levers_hand_calculations(quick):
    from homesweethome.dhw import pipe_loss
    r = pl.small_levers(quick, persons=4, cellar_pipes=30.0, climate="mittel")
    rows = {x["label"]: x for x in r["levers"]}
    # shower head: 4 x 5 min x 365 d x 3 l/min, heated by 30 K, boiler 90 %
    assert rows["Sparduschkopf 6 statt 9 l/min"]["final"] == pytest.approx(4*5*365*3*1.163*30/1000/0.9, abs=1)
    hours = float(np.sum(pl._year("mittel").daily_mean_temperature() < 15.0))*24
    dq = (pipe_loss(0.022, 0.0, 45, 12) - pipe_loss(0.022, 0.02, 45, 12))*30*hours/1000/0.9
    assert rows["Heizungsrohre im Keller dämmen"]["final"] == pytest.approx(dq, abs=1)
    # sorted by the cost of a saved kWh; free levers first
    ct = [x["ct"] for x in r["levers"] if x["ct"] is not None]
    assert ct == sorted(ct) and ct[0] == 0.0
    assert rows["1 Grad weniger in allen Räumen"]["final"] > 0
    assert "Zirkulation dämmen, Zeitschaltuhr 4 h am Tag" not in rows


def test_small_levers_through_the_page():
    pytest.importorskip("yaml")
    text = json.loads(quick_house(json.dumps({**QUICK, "name": "Test"})))["yaml"]
    r = json.loads(tool("small_levers", text, json.dumps({"persons": 2, "circulation": 10})))
    assert any(x["label"].startswith("Zirkulation") for x in r["levers"])
    assert r["together"]["final"] > max(x["final"] for x in r["levers"])
