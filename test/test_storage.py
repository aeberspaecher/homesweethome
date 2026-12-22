"""Buffer and hot water tank with a heat pump: hand calculations and a simulation in small steps."""

import numpy as np
import pytest

from homesweethome.building import example
from homesweethome.heat_pump_comparison import compare_heat_pumps, heat_pump_units
from homesweethome.hvac import HeatPump, example_heat_pump
from homesweethome.hvac.storage import Storage, cycle, heating_starts, hot_water_tank, water_for_run
from homesweethome.planning import _year
from homesweethome.simulation import simulate


def test_cycle_against_steps_of_a_second():
    """A tank that is heated and drawn from second by second."""
    q, p, volume, band = 1500.0, 4000.0, 120.0, 5.0
    C = 1.163*3600*volume                                  # J/K
    theta, on, starts, running, seconds = 0.0, False, 0, 0, 200*3600
    for _ in range(seconds):
        if not on and theta <= 0:
            on, starts = True, starts + 1
        elif on and theta >= band:
            on = False
        running += on
        theta += ((p if on else 0.0) - q)/C
    n, run = cycle(q, p, volume, band)
    assert starts/200 == pytest.approx(n, rel=0.02)
    assert running/60/starts == pytest.approx(run, rel=0.02)
    assert running/seconds == pytest.approx(q/p, rel=0.02)   # energy balance


def test_most_starts_at_half_the_smallest_capacity():
    q = np.linspace(100, 3900, 381)
    n, _ = cycle(q, 4000.0, 100.0, 5.0)
    assert q[np.argmax(n)] == pytest.approx(2000)
    assert n.max() == pytest.approx(4000/(4*1.163*100*5))
    assert cycle(q, 4000.0, 200.0, 5.0)[0] == pytest.approx(n/2)


def _hours(hp, minimum):
    hp, minimum = np.array(hp, float), np.array(minimum, float)
    return {"hp_heat": hp, "minimum": minimum, "cycling": (hp > 0) & (hp < minimum)}


def test_starts_without_cycling_are_counted_once():
    o = _hours([0, 0, 5000, 5000, 0, 5000] + [0]*18, [3000]*24)
    r = heating_starts(o, 100.0)
    assert (r["starts"], r["per_day"], r["run"]) == (2, 2, None)
    assert water_for_run(o) == 0


def test_water_for_run_gives_that_run():
    o = _hours([500, 1000, 2500, 6000]*6, [3000]*24)
    V = water_for_run(o, 10.0, 5.0)
    assert V == pytest.approx(2500/6/(1.163*5))
    r = heating_starts(o, V, 5.0)
    assert r["run_shortest"] == pytest.approx(10.0) and r["short_share"] == 0
    assert heating_starts(o, V/2, 5.0)["short_share"] > 0


def test_hot_water_tank_by_hand():
    unit = HeatPump(10000.0, capacity_slope=0.0)
    r = hot_water_tank(unit, 1500.0, np.full(8760, 2.0), Storage(tank=300.0))
    S = 16.66 + 8.33*300**0.4
    assert r["loss"] == pytest.approx(S*35/45*8.76)
    assert r["charge"] == pytest.approx(0.3*300*1.163*45/1000)
    assert r["per_day"] == pytest.approx((1500 + r["loss"])/365/r["charge"])
    assert r["minutes"] == pytest.approx(r["charge"]/10*60)


@pytest.fixture(scope="module")
def house():
    b = example("einfamilienhaus_1965")
    return b, simulate(b, _year("mittel"))


def test_buffer_and_tank_are_separate(house):
    """The buffer changes the starts, the hot water tank only the hot water."""
    b, sim = house
    run = lambda **k: compare_heat_pumps(b, [example_heat_pump("nibe_s2125_16")], theta_v=55, simulation=sim, storage=Storage(**k))
    none, buffer, tank, hot = run(), run(buffer=200), run(tank=300), run(buffer=200, lift=3)
    u, v, w, x = (r["units"][0] for r in (none, buffer, tank, hot))
    assert v["heating"]["starts"] == pytest.approx(u["heating"]["starts"]*none["water"]/(none["water"] + 200), rel=0.1)
    assert v["W_dhw"] == u["W_dhw"] and v["W_heat"] > u["W_heat"]
    assert w["heating"] == u["heating"] and w["W_heat"] == u["W_heat"] and w["W_dhw"] > u["W_dhw"]
    assert x["W_heat"] > v["W_heat"]
    # the loss of the buffer is delivered by unit and back-up heater
    assert (v["hours"]["hp_heat"] + v["hours"]["backup_heat"]).sum()/1000 == pytest.approx(none["Q_h"] + buffer["buffer_loss"], rel=1e-3)


def test_page_result():
    b = example("einfamilienhaus_1965")
    r = heat_pump_units(b, ["nibe_s2125_16", "lg_therma_v_r290_12"], theta_v=55, buffer=120, tank=300, parallel=True)
    s = r["storage"]
    assert s["lift"] == 3 and 120 in s["sizes"]
    for u in r["units"]:
        starts = [q["starts"] for q in u["heating"]["sizes"]]
        assert starts == sorted(starts, reverse=True)
        k = s["sizes"].index(120)
        assert u["heating"]["sizes"][k]["W"] == u["W"]
        assert u["minimum_assumed"] == u["name"].startswith("LG")
    with pytest.raises(ValueError, match="Speicher bis"):
        heat_pump_units(b, buffer=-1)


def test_water_of_the_radiators_in_place():
    """After a renovation the old radiators stay, so their water does too."""
    b = example("einfamilienhaus_1965")
    old = {r.name: 4000.0 for r in b.rooms}
    r = heat_pump_units(b, ["nibe_s2125_16"], radiators=old, theta_v=70)
    assert r["storage"]["water"] == pytest.approx(0.5*8.7*4*len(old), abs=1)
