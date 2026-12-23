"""Heat pumps in the same house: energy balance, back-up heater and the order of obvious cases."""

from importlib import resources

import numpy as np
import pytest
import yaml

from homesweethome.building import example
from homesweethome.heat_pump_comparison import compare_heat_pumps, heat_pump_units
from homesweethome.hvac import HeatPump
from homesweethome.planning import _year
from homesweethome.simulation import simulate


def _yaml_points(name):
    path = resources.files("homesweethome")/"data"/"heat_pumps"/f"{name}.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))["points"]


@pytest.fixture(scope="module")
def house():
    b = example("einfamilienhaus_1965")
    return b, simulate(b, _year("mittel"))


def test_energy_balance_and_cost(house):
    b, sim = house
    r = compare_heat_pumps(b, [HeatPump(12000.0, min_modulation=0.3)], theta_v=55, price=0.3, simulation=sim)
    u = r["units"][0]
    assert u["W"] == pytest.approx(u["W_heat"] + u["W_backup"] + u["W_dhw"])
    assert u["cost"] == pytest.approx(0.3*u["W"])
    assert u["spf_total"] == pytest.approx((r["Q_h"] - u["unmet"] + r["Q_w"])/u["W"], rel=1e-3)


def test_without_backup_the_gap_is_unmet(house):
    b, sim = house
    small = HeatPump(6000.0)
    none = compare_heat_pumps(b, [small], theta_v=55, backup_max=0, simulation=sim)["units"][0]
    some = compare_heat_pumps(b, [small], theta_v=55, backup_max=20000, simulation=sim)["units"][0]
    assert none["W_backup"] == 0 and some["unmet"] == 0
    assert none["unmet"] == pytest.approx(some["W_backup"])
    assert none["backup_need"] == pytest.approx(some["backup_need"])


def test_supply_out_of_reach_and_size(house):
    b, sim = house
    units = [HeatPump(12000.0, theta_supply_max=60), HeatPump(12000.0, theta_supply_max=75), HeatPump(6000.0)]
    a, c, small = compare_heat_pumps(b, units, theta_v=70, simulation=sim)["units"]
    assert a["too_hot_hours"] > 0 == c["too_hot_hours"]
    assert a["W"] > c["W"]
    assert small["bivalence"] > c["bivalence"]


def test_lower_supply_temperature_saves(house):
    b, sim = house
    W = [compare_heat_pumps(b, [HeatPump(12000.0, theta_supply_max=75)], theta_v=t, simulation=sim)["units"][0]["W"]
         for t in (70, 55)]
    assert W[1] < W[0]


OWN = """
name: Eigenes Gerät
supply_max: 65
reference: {title: Datenblatt, url: "javascript:alert(1)"}
points: [[-7, 35, 2.9, 8.0], [7, 55, 3.1, 4.5]]
capacity_kW: {35: {-7: 8.0, 7: 10.0}}
"""


def test_units_for_the_page():
    house = example("einfamilienhaus_1965")
    r = heat_pump_units(house, own=[OWN], theta_v=55)
    names = [u["name"] for u in r["units"]]
    assert "Eigenes Gerät" in names and not set(names) & set(r["left_out"])
    # only web addresses become links
    assert "url" not in next(u for u in r["units"] if "own" in u)["reference"]
    for u in r["units"]:
        assert u["W"] == pytest.approx(u["W_heat"] + u["W_backup"] + u["W_dhw"], abs=2)
        assert u["years"]["kalt"] > u["years"]["mittel"] > u["years"]["warm"]
        assert u["years"]["mittel"] == u["W"]
        assert len(u["capacity"]) == len(r["line"]["theta_e"])
    assert [u["W"] + u["unmet"] for u in r["units"]] == sorted(u["W"] + u["unmet"] for u in r["units"])
    every = heat_pump_units(house, theta_v=55, fitting=False)
    assert len(every["units"]) == 12 and every["left_out"] == []
    with pytest.raises(ValueError, match="mindestens ein Gerät"):
        heat_pump_units(house, units=[])


def test_units_that_are_not_hot_enough_are_named_apart():
    house = example("einfamilienhaus_1965")
    r = heat_pump_units(house, theta_v=70)
    assert all(u["supply_max"] >= 69.5 for u in r["units"])
    cool = {u["name"]: u["supply_max"] for u in r["too_cool"]}
    # the size fits at 55 degC, so that these are not called too small
    fits = {u["name"] for u in heat_pump_units(house, theta_v=55)["units"]}
    assert cool["Bosch Compress 5800i AW, 12 OR-T"] == 60 and any(n.startswith("LG") for n in cool)
    assert set(cool) <= fits and not set(cool) & set(r["left_out"])
    assert fits == set(cool) | {u["name"] for u in r["units"]}


def test_one_unit_is_left_if_none_is_hot_enough():
    r = heat_pump_units(example("einfamilienhaus_1965"), theta_v=85)
    assert len(r["units"]) == 1
    assert r["units"][0]["supply_max"] == max(u["supply_max"] for u in r["units"] + r["too_cool"])


def test_supply_out_of_reach_has_no_capacity():
    r = heat_pump_units(example("einfamilienhaus_1965"), units=["bosch_compress_5800i_12"], theta_v=70)
    u, line = r["units"][0], r["line"]
    assert u["supply_max"] == 60
    assert [c is None for c in u["capacity"]] == [tv > 60 for tv in line["theta_v"]]


def test_wolf_points_reproduce_the_scop_of_the_data_sheet():
    # EN 14825, average climate: hours per bin from -10 to 15 degC, part load (t - 16)/(-26), bivalent point -7 degC.
    # The data sheet (4801847, p. 47) gives SCOP 5.46 at 35 degC and 3.92 at 55 degC.
    hours = [1, 25, 23, 24, 27, 68, 91, 89, 165, 173, 240, 280, 320, 357, 356, 303, 330, 326, 348, 335, 315, 215, 169, 151, 105, 74]
    assert sum(hours) == 4910
    points = _yaml_points("wolf_cha_16")
    for rows, scop in ((points[:5], 5.46), (points[5:10], 3.92)):
        t, _, cop, load = (list(c) for c in zip(*rows, strict=True))
        design = load[1]*26/23
        heat = power = 0.0
        for theta, h in zip(range(-10, 16), hours, strict=True):
            need = design*(16 - theta)/26
            top = cop[-1] + (cop[-1] - cop[-2])/5*(theta - 12)
            own = need*min(1.0, np.interp(theta, t, load)/need) if theta < -7 else need
            heat += need*h
            power += (own/(top if theta > 12 else np.interp(theta, t, cop)) + need - own)*h
        assert heat/power == pytest.approx(scop, rel=0.015)
