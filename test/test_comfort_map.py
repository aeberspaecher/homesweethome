"""Comfort by room and hour (homesweethome.comfort_map) against hand calculations."""

import json

import numpy as np
import pytest

from homesweethome import comfort_map as cm
from homesweethome.browser import tool
from homesweethome.building import example, from_dict
from homesweethome.climate import standard_year
from homesweethome.comfort import pmv_ppd
from homesweethome.moisture import absolute_humidity
from homesweethome.simulation import BuildingModel, SimulationResult

HOUSE = {"name": "Box", "n50": 1.0, "delta_U_tb": 0.0,
         "assemblies": {"aussenwand": {"layers": [["vollziegel", 0.24]]}, "fenster": {"U": 2.8, "g": 0.6}},
         "rooms": [{"name": "R", "area": 20.0, "height": 2.5, "theta": 20.0, "elements": [
             {"assembly": "aussenwand", "area": 20.0, "to": "outside", "orientation": "N"},
             {"assembly": "fenster", "area": 5.0, "to": "outside", "orientation": "S"}]}]}


@pytest.fixture(scope="module")
def house():
    return example("einfamilienhaus_1995")


@pytest.fixture(scope="module")
def year(house):
    return cm.comfort_year(house)


def values(r):
    x = cm.unpack(r["data"], (len(r["series"]), len(r["rooms"]), r["hours"]))
    return {s: x[k]/r["scale"][s] for k, s in enumerate(r["series"])}


def test_pmv_of_arrays_is_that_of_every_element():
    t = np.array([15.0, 20.0, 26.0, 33.0])
    pmv, ppd = pmv_ppd(t, t - 1.0, 0.1, 0.5, 1.2, 0.7)
    for k, x in enumerate(t):
        assert (pmv[k], ppd[k]) == pytest.approx(pmv_ppd(x, x - 1.0, 0.1, 0.5, 1.2, 0.7), abs=2e-3)


def test_radiant_temperature_in_the_steady_state_by_hand():
    b = from_dict(HOUSE)
    m = BuildingModel(b)
    # steady state at 20 degC inside and -5 degC outside without sun

    class Dark:
        theta_e = np.full(3, -5.0)
        hour = np.arange(3.0)

        def on_surface(self, tilt, azimuth):
            return np.zeros(3)
    dark = Dark()
    U, _ = m.boundary_temperatures(dark)
    free = np.setdiff1d(np.arange(m.n), m.ia)
    T = np.full(m.n, 20.0)
    T[free] = np.linalg.solve(m.K[np.ix_(free, free)], (m.BT @ U[:, 0])[free] - m.K[np.ix_(free, m.ia)] @ T[m.ia])
    states = np.tile(T, (3, 1))
    z = np.zeros((3, 1))
    res = SimulationResult(m, dark.hour, dark.theta_e, states[:, m.ia], states[:, m.im], z, z, z, z, z, states)
    U_wall = b.constructions["aussenwand"].U
    wall, window = 20 - 0.13*U_wall*25, 20 - 0.13*2.8*25
    # floor, ceiling and four walls of a square room; what is not described has the air temperature
    A = 2*20 + 4*np.sqrt(20)*2.5
    by_hand = (20*wall + 5*window + (A - 25)*20.0)/A
    assert cm.radiant_temperature(res, dark)[0, 0] == pytest.approx(by_hand, abs=0.02)


def test_humidity_reaches_the_steady_balance():
    n, V, G = 0.5, 250.0, 0.25                       # 1/h, m^3, kg/h
    v_e = np.full(48, absolute_humidity(0.0, 0.8))
    rh = cm.room_humidity(np.full((48, 1), 20.0), np.full((48, 1), n), v_e, np.array([G/V]))
    # 3.9 g/m^3 outside and 250/125 = 2 g/m^3 from the residents, 17.3 g/m^3 at saturation
    assert rh[-1, 0] == pytest.approx((v_e[0] + G/(n*V))/absolute_humidity(20.0, 1.0), rel=1e-3)
    assert rh[-1, 0] == pytest.approx(0.34, abs=0.01)
    wet = cm.room_humidity(np.full((48, 1), 20.0), np.full((48, 1), 0.1), v_e, np.array([0.01]))
    assert wet.max() <= 1.0


def test_clothing_follows_the_room():
    cold, mild, hot = cm.dressed_vote(np.array([16.0, 23.0, 30.0]), np.array([16.0, 23.0, 30.0]), 0.5)
    assert cold == pytest.approx(pmv_ppd(16, 16, 0.1, 0.5, 1.2, 1.0)[0], abs=2e-3)
    assert mild == 0.0
    assert hot == pytest.approx(pmv_ppd(30, 30, 0.1, 0.5, 1.2, 0.5)[0], abs=2e-3)


def test_year_is_packed_with_the_shares_of_its_numbers(year):
    v = values(year)
    for i, q in enumerate(year["rooms"]):
        assert sum(q["share"].values()) == pytest.approx(1.0, abs=3e-4)
        assert q["share"]["warm"] == pytest.approx((v["pmv"][i] > 0.7).mean(), abs=2e-3)
    assert "Geräteraum" not in [q["name"] for q in year["rooms"]]
    assert year["air_change"] == 0.5                                  # n50/20 is smaller
    # in winter the surfaces are colder than the air of a heated room, but not in the small WC between warm
    # rooms, where the radiator makes up for its one window
    outer = [q["name"] != "WC" for q in year["rooms"]]
    assert (v["radiant"][outer, :744].mean(axis=1) < v["air"][outer, :744].mean(axis=1)).all()
    te = cm.unpack(year["outside"], (2, year["hours"]))[0]/year["scale"]["air"]
    assert te == pytest.approx(standard_year("mittel").theta_e, abs=0.006)


def test_airing_and_shading_cool_the_house_and_dry_the_air(house, year):
    open_ = cm.comfort_year(house, night_ventilation=2.0, shading="aussen_jalousie")
    assert open_["house"]["warm"] < 0.2*year["house"]["warm"]
    # the bathroom is heated to 24 degC: its window stays closed in winter all the same
    bath = [q["name"] for q in year["rooms"]].index("Bad")
    assert values(open_)["rh"][bath, :744] == pytest.approx(values(year)["rh"][bath, :744], abs=2e-3)
    airy = cm.comfort_year(house, air_change=1.0)
    assert values(airy)["rh"][:, :744].mean() < values(year)["rh"][:, :744].mean() - 0.03


def test_tool_of_the_page():
    r = json.loads(tool("comfort_year", json.dumps(HOUSE), json.dumps({"climate": "warm", "air_change": None, "persons": 2})))
    assert r["moisture"] == 4.0 and len(r["rooms"]) == 1
    assert "error" in json.loads(tool("comfort_year", json.dumps(HOUSE), json.dumps({"air_change": 0})))


def test_the_warm_floor_is_felt(house, year):
    rooms = {q["name"]: q["heating"] for q in year["rooms"]}
    # 38 m^2 of heated floor in the L, radiators elsewhere
    assert rooms["Wohnen-Essen"]["floor"] > 0.5 and rooms["Gast"]["floor"] == 0
    assert 0.3 < rooms["Wohnen-Essen"]["rise"] < 1.5 > rooms["Gast"]["rise"] > 0
    assert year["floor_loss"] > 0 and year["emitters"]
