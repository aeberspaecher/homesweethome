"""Night setback of single heating circuits, against hand calculations and energy balances."""

import json
from importlib import resources

import numpy as np
import pytest

from homesweethome import night_setback as ns
from homesweethome.browser import tool
from homesweethome.building import example, from_dict
from homesweethome.constants import CP_WATER, EMITTER_LAG, RHO_WATER
from homesweethome.hvac.hydraulics import M3H


@pytest.fixture(scope="module")
def study():
    return ns.SetbackStudy(example("siedlungshaus_1928"))


@pytest.fixture(scope="module")
def base(study):
    return study.run()


@pytest.fixture(scope="module")
def house():
    return ns.night_setback(example("siedlungshaus_1928"), cost=100.0)


def constant(study, hours, supply=60.0):
    """Emitters whose circuits run at a constant supply."""
    m = len(study.names)
    one = np.ones((hours, m))
    return ns.CircuitEmitters(study.balance, study.rooms, supply*one, supply*one, one, 0*one)


def test_clock_and_shares_of_the_hours():
    assert ns.clock("22:30") == 22.5 and ns.clock("05:15") == 5.25 and ns.clock(22) == 22.0
    for bad in ("25:00", "10:75", "abends", None, float("nan")):
        with pytest.raises(ValueError):
            ns.clock(bad)
    h = np.arange(48)
    for start, end, hours in ((22.5, 5.5, 7.0), (1.0, 4.25, 3.25), (22.2, 22.7, 0.5), (18.0, 8.0, 14.0)):
        assert ns.night_share(h, start, end).sum() == pytest.approx(2*hours)
    assert ns.night_share([22, 23, 0, 4, 5, 6], 22.5, 5.5) == pytest.approx([0.5, 1, 1, 1, 0.5, 0])


def test_output_of_the_full_flow_is_that_of_the_emitter(study):
    e = constant(study, 2)
    phi = e.output(35.0*np.ones(len(e.rows)))
    for r, p in zip(e.rows, phi, strict=True):
        assert p == pytest.approx(r.emitter.outlet(55.0, r.flow*M3H, 20.0)[1], rel=1e-6)
    # at design the balanced flow gives the heat the room needs
    design = {c.name: c.theta_v for c in study.circuits}
    phi = e.output(np.array([design[r.circuit] - r.theta_i for r in e.rows])*e.arrives)
    assert phi == pytest.approx([r.phi_out for r in e.rows], rel=1e-3)


def test_emitters_follow_their_water_and_keep_the_energy(study):
    e, rooms = constant(study, 400), np.full(len(study.rooms), 20.0)
    given = 0.0
    for k in range(200):                              # valves open
        lo, hi = e.bounds(k, rooms)
        assert np.all(lo <= hi + 1e-9)
        e.give(k, hi)
        given += e.phi
    full = e._most(e.at_emitters(e.supply[0][0]) - 20.0)
    assert e.phi == pytest.approx(full, rel=1e-6)
    for k in range(200, 400):                         # valves shut: the heat of the body comes out
        lo, _ = e.bounds(k, rooms)
        before = e.phi
        e.give(k, lo)
        assert e.phi == pytest.approx(before/(1 + 1/e.lag))
        given += e.phi
    assert e.water.sum(axis=0) == pytest.approx(given, rel=1e-6)
    assert e.lag.max() == EMITTER_LAG["fussbodenheizung"]


def test_return_carries_the_heat_away(study):
    e, rooms = constant(study, 100), np.full(len(study.rooms), 20.0)
    for k in range(100):
        e.give(k, e.bounds(k, rooms)[1])
    back = e.back(np.full((100, len(study.names)), 60.0))[-1]
    arrives = e.at_emitters(e.supply[0][-1])
    W = RHO_WATER*CP_WATER*M3H*np.array([r.flow for r in e.rows])
    assert W*(arrives - back) == pytest.approx(e.water[-1], rel=1e-3)


def test_without_setback_the_rooms_stay_warm(study, base):
    winter = study.season
    # the heating curve is made for rooms at 20 degC: the bathroom at 24 degC gets too little on milder days
    tolerance = np.where(study.set_points > 22.0, 2.0, 1.0)
    for j, rooms in enumerate(study.rooms_of):
        T = base["theta"][winter][:, rooms]
        assert np.all(np.abs(T.mean(axis=0) - study.set_points[rooms]) < tolerance[rooms]), study.names[j]


def test_nothing_lowered_changes_nothing(study, base):
    s = ns.SetbackStudy(example("siedlungshaus_1928"), boost=0.0)
    assert s.run({0: 0.0, 1: 0.0})["cost"] == pytest.approx(base["cost"], rel=1e-9)


def test_runs_at_once_are_those_one_after_the_other(study, base):
    plans = [{}, {0: 10.0}, {0: None}, {0: 15.0, 1: None}]
    for plan, x in zip(plans, study.runs(plans), strict=True):
        y = base if not plan else study.run(plan)
        assert x["cost"] == pytest.approx(y["cost"], rel=1e-9)
        assert x["theta"] == pytest.approx(y["theta"], abs=1e-6)


def test_bounded_control_keeps_the_set_points_as_far_as_the_power_goes():
    from homesweethome.simulation import _BoundedControl
    rng = np.random.default_rng(1)
    n, runs = 5, 7
    K = np.diag(rng.uniform(5, 20, n))                  # losses and links between the rooms, W/K
    for i in range(n - 1):
        g = rng.uniform(5, 30)
        K[i, i], K[i + 1, i + 1], K[i, i + 1], K[i + 1, i] = K[i, i] + g, K[i + 1, i + 1] + g, -g, -g
    G, goal, heated = np.linalg.inv(K), np.full(n, 20.0), np.array([True]*4 + [False])
    control = _BoundedControl(G, goal, heated, runs)
    for _ in range(50):
        free = rng.uniform(5, 23, (runs, n))
        least = rng.uniform(0, 60, (runs, n))*(rng.random((runs, n)) < 0.5)
        most = least + rng.uniform(0, 400, (runs, n))
        P = control(free, least, most)
        T = (free + P @ G.T)[:, heated]
        p, lo, hi = P[:, heated], least[:, heated], most[:, heated]
        assert np.all(p >= lo - 1e-4) and np.all(p <= hi + 1e-4)
        assert np.all(T[p > lo + 1e-3] < 20 + 1e-4)                  # warmer only with the valve shut
        assert np.all(T[p < hi - 1e-3] > 20 - 1e-4)                  # cooler only with the valve open
        assert np.allclose(P[:, ~heated], least[:, ~heated])


def test_return_from_the_log_mean():
    for a, b in ((30.0, 20.0), (30.0, 29.9), (40.0, 0.5)):
        assert a*ns._return_share((a - b)/np.log(a/b)/a) == pytest.approx(b, rel=1e-4)


def test_a_cooler_house_loses_less(house):
    for c in house["circuits"]:
        heat, low, drop = ([r[k] for r in c["rows"]] for k in ("heat", "low", "drop"))
        assert heat == sorted(heat) and drop == sorted(drop) and low == sorted(low, reverse=True)
        assert c["rows"][-1]["offset"] is None and c["rows"][-1]["pumps"] > 0
        assert all(r["pumps"] == 0 for r in c["rows"][:-1])         # the pump goes on with cooler water


def test_saving_is_energy_times_price(house):
    from homesweethome.constants import ELECTRICITY_PRICE, GAS_PRICE_HS
    for c in house["circuits"]:
        for r in c["rows"]:
            assert r["saving"] == pytest.approx(r["energy"]*GAS_PRICE_HS + r["pumps"]*ELECTRICITY_PRICE, abs=1.0)
            if r["saving"] > 20:
                assert r["payback"] == pytest.approx(100.0/r["saving"], rel=0.05, abs=0.05)


def test_proposal_keeps_the_rooms_warm(house):
    radiators, floor = house["circuits"]
    assert (radiators["kind"], floor["kind"]) == ("heizkoerper", "fussboden")
    best = radiators["rows"][radiators["best"]]
    assert best["ok"] and best["saving"] == max(r["saving"] for r in radiators["rows"] if r["ok"])
    off = radiators["rows"][-1]
    assert off["saving"] > best["saving"] and not off["ok"] and off["low"] < house["room_min"]
    assert floor["best"] is None                    # the small floor circuit saves a few euros
    assert house["together"] is None


def test_several_offsets_are_compared_and_refined(house):
    for c, steps in zip(house["circuits"], (ns.OFFSETS["warm"], ns.OFFSETS["cool"]), strict=True):
        tried = [r["offset"] for r in c["rows"][:-1]]
        assert tried == sorted(tried) and set(steps) <= set(tried)
        ok = [r["offset"] for r in c["rows"][:-1] if r["ok"] and r["offset"] in steps]
        if max(ok) < max(steps):                    # the middle between the last good and the first bad step
            assert (max(ok) + min(k for k in steps if k > max(ok)))/2 in tried


def test_saving_stays_below_the_ideal_heating():
    """Notebook 310: with any power in the morning, four kelvins less from 22 to 6 h save about ten per cent."""
    from homesweethome.simulation import simulate
    s = ns.SetbackStudy(example("einfamilienhaus_1965"), start=22, end=6)
    b, off = s.run(), s.run({0: None})
    ideal = [simulate(s.model, s.year, setback=k).Q_h for k in (None, (20.0, (22, 6)))]
    # slower heating up leaves the house cooler in the morning, so it can save more, but not much more
    assert 0.8 < (b["heat"] - off["heat"])/(ideal[0] - ideal[1]) < 1.6
    assert b["heat"] == pytest.approx(ideal[0], rel=0.05)


def test_heat_pump_gains_from_cooler_water_and_loses_with_the_boost():
    s = ns.SetbackStudy(example("einfamilienhaus_1965"), source="waermepumpe", boost=0.0)
    b, low, off = s.run(), s.run({0: 5.0}), s.run({0: None})
    assert low["factor"] > b["factor"]
    s.boosts = s.boosts + 10.0
    boosted = s.run({0: None})
    assert boosted["factor"] < off["factor"]
    assert np.isfinite([x["cost"] for x in (b, low, off, boosted)]).all()


def test_cold_nights_are_heated_through(study):
    s = ns.SetbackStudy(example("siedlungshaus_1928"), cold_limit=5.0)
    assert 0 < s.night.sum() < study.night.sum()


def test_bad_input_is_reported():
    b = example("siedlungshaus_1928")
    for kw in ({"start": "7:00", "end": "23:00"}, {"start": 5, "end": 5}, {"boost": -1}, {"source": "holz"},
               {"theta_v": 20}, {"spread": 1}, {"power": 0}, {"cost": -1}, {"offset": -2}):
        with pytest.raises(ValueError):
            ns.night_setback(b, **kw)
    with pytest.raises(ValueError, match="Heizkreise"):
        ns.night_setback(from_dict({"name": "x", "assemblies": {"w": {"U": 1.0}}, "rooms": [
            {"name": "a", "area": 10, "height": 2.5, "elements": [{"assembly": "w", "area": 10, "to": "outside"}]}]}))


def test_browser_tool():
    text = (resources.files("homesweethome")/"data"/"buildings"/"fertighaus_1975.yaml").read_text(encoding="utf-8")
    r = json.loads(tool("night_setback", text, json.dumps(
        {"climate": "warm", "source": "waermepumpe", "start": "22:30", "end": "05:30", "offset": 7,
         "renovated": [{"key": "wand", "label": "Wand", "U_new": 0.2, "cost": 0}]})))
    assert "error" not in r and r["hours"] == 7
    assert 7 in [q["offset"] for q in r["circuits"][0]["rows"]]
    assert r["circuits"][0]["kind"] == "einrohr" and r["circuits"][0]["rows"][-1]["pumps"] > 0
    assert "Uhrzeit" in json.loads(tool("night_setback", text, '{"start": "abends"}'))["error"]
