"""Tests of homesweethome.room_ventilation against hand calculations and balances."""

import json
import math

import numpy as np
import pytest

from homesweethome import room_ventilation as rv
from homesweethome.browser import tool
from homesweethome.building import example, from_dict
from homesweethome.constants import GAS_PRICE
from homesweethome.moisture import absolute_humidity
from homesweethome.planning import quick_building
from homesweethome.ventilation import nominal_air_flow

HOUSES = ["einfamilienhaus_1965", "einfamilienhaus_1995", "fertighaus_1975", "siedlungshaus_1928", "stadthaus_1905"]


def heated(b):
    return [r for r in b.rooms if r.heated]


def test_door_exchange_by_numerical_integration():
    # velocity sqrt(2 dp/rho) with dp = rho g z dT/T over the upper half of the door
    z = (np.arange(20000) + 0.5)/20000
    v = np.sqrt(2*9.81*z*0.5/293)
    assert rv.door_exchange(0.5) == pytest.approx(3600*0.6*0.9*v.mean(), rel=1e-4)


@pytest.mark.parametrize("name", HOUSES)
def test_doors_form_a_tree_and_all_air_balances(name):
    b = example(name)
    rooms = heated(b)
    n = len(rooms)
    doors = rv.door_graph(rooms)
    seen = {doors[0][0]}
    for _ in range(n):
        seen |= {j for d in doors if seen & set(d) for j in d}
    assert len(doors) == n - 1 and len(seen) == n
    for variant in ("abluft", "einzel", "zentral"):
        f = rv.system_flows(rooms, variant, b.n50)
        q = nominal_air_flow(sum(r.area for r in rooms))["NL"]
        assert f.exhaust.sum() == pytest.approx(q)
        net = np.zeros(n)
        for (i, j), t in zip(f.doors, f.transfer, strict=True):
            net[i] -= t
            net[j] += t
        # what the doors bring and the fans blow in, the fans take out; joints alone balance themselves
        if variant == "abluft":
            natural = f.outside.sum() - q
            assert f.outside.sum() == pytest.approx(math.hypot(0.07*b.n50*sum(r.volume for r in rooms), q))
            assert (net + f.outside - f.exhaust).sum() == pytest.approx(natural)
            assert (net + f.outside - f.exhaust).min() > -1e-6
        else:
            assert np.allclose(net + f.supply, f.exhaust, atol=1e-6)


def test_doors_of_the_house_of_1965():
    rooms = heated(example("einfamilienhaus_1965"))
    pairs = {(rooms[a].name, rooms[b].name) for a, b in rv.door_graph(rooms)}
    assert ("Flur", "Flur OG") in pairs and ("Eltern", "Flur OG") in pairs and ("Küche", "Flur") in pairs


def test_exhaust_inflow_by_hand():
    # joints only: q = C (dp/50)^(2/3)
    q, dp = rv.exhaust_inflow(100.0, np.array([400.0, 400.0]), np.zeros(2))
    assert dp == pytest.approx(50*(100/800)**1.5) and np.allclose(q, 50.0)
    # a tight house draws its air through the inlets, a leaky one through the joints
    rooms = heated(example("einfamilienhaus_1965"))
    tight, leaky = (rv.system_flows(rooms, "abluft", n) for n in (0.6, 6.0))
    assert tight.inlets.sum() > 0.7*tight.exhaust.sum() and leaky.inlets.sum() < 0.3*leaky.exhaust.sum()


def test_household_releases_what_it_should():
    rooms = heated(example("einfamilienhaus_1965"))
    for persons, moisture in ((1, None), (4, None), (4, 12.0), (3, 1.0)):
        h = rv.household(rooms, persons, moisture)
        assert h.vapour.sum()*rv.DT == pytest.approx(1000*(2*persons if moisture is None else moisture))
        assert sum(h.beds.values()) == persons and h.people.sum(axis=1).max() == persons
    h = rv.household(rooms, 4)
    parents = [r.name for r in rooms].index("Eltern")
    assert h.beds[parents] == 2
    assert h.co2[5, parents] == pytest.approx(2*12.0)
    with pytest.raises(ValueError, match="Person"):
        rv.household(rooms, 0)


def test_periodic_solution_of_one_room():
    # x' = -a x + f with f = 1 in the first half of the day
    a, f = 0.3, np.zeros((288, 1))
    f[:144] = 1.0
    x = rv._periodic([np.array([[-a]])], np.zeros(288, dtype=int), f)[:, 0]
    end = 1/a*(1 - math.exp(-12*a))/(1 - math.exp(-24*a))        # at the end of the first half
    assert x[143] == pytest.approx(end) and x[287] == pytest.approx(end*math.exp(-12*a))


@pytest.mark.parametrize("variant", list(rv.VARIANTS))
def test_co2_and_water_are_conserved(variant):
    b = example("einfamilienhaus_1965")
    rooms = heated(b)
    # doors shut or not: over a day as much leaves the house as is released
    d = rv.simulate_day(b, variant, persons=4, n50=2.0, moisture=6.0, theta_e=0.0, phi_e=0.8)
    f, V = d.flows, np.array([r.volume for r in rooms])
    assert d.co2.min() > 420 and d.rh.max() <= 1
    if variant == "zentral":                 # the fans take air from the wet rooms, the joints from every room
        out = f.exhaust + f.joints
        gone = float((out*(d.co2 - 420)).sum()*rv.DT/1000)
        assert gone == pytest.approx(d.home.co2.sum()*rv.DT, rel=0.01)
        c = d.rh*1000*absolute_humidity(np.array([r.theta for r in rooms]), 1.0)
        c_e = 1000*float(absolute_humidity(0.0, 0.8))
        assert float((out*(c - c_e)).sum()*rv.DT) == pytest.approx(6000, rel=0.01)
    if variant == "fugen":
        gone = float((f.joints*(d.co2 - 420)).sum()*rv.DT/1000)
        assert gone == pytest.approx(d.home.co2.sum()*rv.DT, rel=0.01)
    assert V.sum() == pytest.approx(b.heated_volume)


def test_a_sealed_bedroom_reaches_the_value_of_one_zone():
    # no exchange through the closed door: with the door shut all night the room is a single zone
    b = example("einfamilienhaus_1965")
    d = rv.simulate_day(b, "fugen", persons=2, n50=6.0, closed_door=0.0)
    k = d.names.index("Eltern")
    q, V = d.flows.joints[k], heated(b)[k].volume
    c_inf = 420 + 1000*24.0/q
    # from midnight (end of step 0) to half past six
    c0, c1 = d.co2[0, k], d.co2[77, k]
    assert c1 == pytest.approx(c_inf + (c0 - c_inf)*math.exp(-q/V*77/12), rel=1e-6)


def test_what_helps_a_tight_bedroom():
    b = example("einfamilienhaus_1965")
    night = {v: rv.simulate_day(b, v, persons=4, n50=1.5).night_co2("Eltern") for v in rv.VARIANTS}
    assert night["fugen"] > 2000 and night["kipp"] < night["zentral"] < night["einzel"] < night["stoss"] < night["fugen"]
    ajar = rv.simulate_day(b, "fugen", persons=4, n50=1.5, doors_closed=False).night_co2("Eltern")
    assert ajar < 0.8*night["fugen"]


def test_yearly_heat_by_hand():
    b = example("einfamilienhaus_1965")
    months = [(0.0, 10000.0), (18.0, 0.0)]
    q_inf = 0.07*1.5*b.heated_volume
    assert rv.yearly_heat(b, "fugen", months, n50=1.5) == pytest.approx(0.34*q_inf*10, rel=0.01)
    q = nominal_air_flow(b.heated_area)["NL"]
    assert rv.yearly_heat(b, "zentral", months, n50=1.5) == pytest.approx(0.34*(q_inf + 0.2*q)*10, rel=0.01)


def test_comparison_for_the_page():
    b = example("einfamilienhaus_1965")
    r = rv.compare_ventilation(b, persons=4, n50=1.5, f_rsi=0.56)
    assert [v["key"] for v in r["variants"]] == list(rv.VARIANTS)
    by = {v["key"]: v for v in r["variants"]}
    assert len(r["hour"]) == len(by["stoss"]["co2"][0]) == 144
    assert by["zentral"]["heat"] < by["abluft"]["heat"] and by["zentral"]["fan"] == pytest.approx(0.35*126*8.76, abs=3)
    assert by["fugen"]["cost"] == pytest.approx(by["fugen"]["heat"]*GAS_PRICE/0.9, abs=1)
    pump = rv.compare_ventilation(b, persons=4, n50=1.5, f_rsi=0.56, heating="waermepumpe")
    assert pump["variants"][0]["heat"] == by["fugen"]["heat"] and pump["variants"][0]["cost"] < by["fugen"]["cost"]
    # a house without rooms has no bedroom; the page shows the sentence
    text = json.dumps(quick_building({"year": 1965, "length": 10, "width": 9}))
    assert "Schlafzimmer" in json.loads(tool("compare_ventilation", text))["error"]
    with pytest.raises(ValueError, match="Lüftungsstufe"):
        rv.compare_ventilation(b, level="FL")


def test_house_without_wet_rooms_gets_no_fans():
    d = {"name": "x", "location": {"theta_e": -12, "theta_me": 9}, "assemblies": {"w": {"U": 1.0}},
         "rooms": [{"name": "A", "use": "schlafen", "area": 15, "elements": [{"assembly": "w", "area": 20, "to": "outside", "orientation": "S"}]},
                   {"name": "B", "use": "wohnen", "area": 25, "elements": [{"assembly": "w", "area": 30, "to": "outside", "orientation": "N"}]}]}
    r = rv.compare_ventilation(from_dict(d), persons=2, f_rsi=0.7)
    assert [v["key"] for v in r["variants"]] == ["fugen", "stoss", "kipp"]


def test_plan_of_the_air_paths():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from homesweethome.plotting import plot_air_paths
    b = example("einfamilienhaus_1995")
    fig = plot_air_paths(b, rv.simulate_day(b, "zentral", n50=1.0))
    texts = [t.get_text() for ax in fig.axes for t in ax.texts]
    assert any("über die Treppe" in ax.get_title() for ax in fig.axes) and len(texts) > 20
    plt.close(fig)
