"""Performance maps and heat pump files: datasheet points are met, gaps are filled as documented."""

import numpy as np
import pytest

from homesweethome.constants import HP_COLD_SLOPE
from homesweethome.hvac import HeatingCurve, HeatPump, example_heat_pump, heat_pump_names, load_heat_pump
from homesweethome.hvac.devices import from_dict
from homesweethome.hvac.performance_map import PointMap, TableMap, cop_carnot

DATA = {"name": "Test", "supply_max": {-20: 55, -10: 65}, "source_min": -20, "part_load_gain": 0.0,
        "cop": {35: {-7: 3.0, 7: 5.0}, 55: {-7: 2.0}},
        "capacity_kW": {35: {-7: 8.0, 7: 10.0}, 55: {-7: 6.0, 7: 9.0}},
        "min_capacity_kW": {35: {-7: 2.0, 7: 3.0}}}


def test_points_are_met_and_gaps_follow_carnot():
    wp = from_dict(DATA)
    assert np.allclose(wp.cop(35, [-7, 7]), [3.0, 5.0])
    # W55 has only A-7; at A7 its second-law efficiency is kept (5 K at each heat exchanger)
    assert wp.cop(55, 7) == pytest.approx(2.0*cop_carnot(60, 2)/cop_carnot(60, -12))
    # halfway between the supply temperatures the efficiency is the mean of the two rows
    eta = (3.0/cop_carnot(40, -12) + 2.0/cop_carnot(60, -12))/2
    assert wp.cop(45, -7) == pytest.approx(eta*cop_carnot(50, -12))


def test_capacity_inside_and_beyond_the_data():
    wp = from_dict(DATA)
    assert wp.capacity(0.0, 45.0) == pytest.approx((9000 + 7500)/2)
    assert wp.capacity(15.0, 35.0) == pytest.approx(10000)
    assert wp.capacity(-11.0, 35.0) == pytest.approx(8000*(1 - 4*HP_COLD_SLOPE))
    assert wp.capacity(-21.0, 35.0) == 0.0
    assert np.isclose(wp.map.supply_max(-15.0), 60.0)


def test_formula_is_unchanged_as_a_map():
    wp = HeatPump(phi_nominal=8000, min_modulation=0.3)
    assert wp.map.min_capacity(2.0, 50.0) == pytest.approx(2400)
    assert wp.cop(35, 2) == pytest.approx(0.45*cop_carnot(40, -3))


def test_operate_limits_supply_and_backup_heater():
    wp = from_dict(DATA)
    wp.backup_max = 1000.0
    o = wp.operate([9500.0, 5000.0, 1000.0], [-7.0, -20.0, -7.0], [35.0, 60.0, 35.0])
    # 9.5 kW: unit 8, heater 1, missing 0.5; at -20 degC W60 is out of reach; 1 kW is half the smallest capacity
    assert np.allclose(o["hp_heat"], [8000, 0, 1000])
    assert np.allclose(o["unmet"], [500, 4000, 0])
    assert o["too_hot"].tolist() == [False, True, False]
    assert o["cop"][2] == pytest.approx(3.0*0.5/0.55)
    assert o["cycling_loss"] == pytest.approx(1/(3.0*0.5/0.55) - 1/3.0)
    W = 8/3.0 + 1 + 1 + 1/(3.0*0.5/0.55)
    assert o["W"] == pytest.approx(W)
    assert o["spf"] == pytest.approx((15.5 - 4.5)/W)


def test_bivalence_point_along_the_heating_curve():
    wp = from_dict(DATA)
    curve = HeatingCurve(55, 45, -12)
    cold = wp.bivalence_point(9000.0, curve=curve)
    assert cold > wp.bivalence_point(9000.0)           # less capacity at a higher supply temperature
    demand = 9000*(15 - cold)/27
    assert float(wp.capacity(cold, curve.supply(cold))) == pytest.approx(demand, rel=0.01)


def test_part_load():
    # measured at half load: 4.0; with g = 0.4 the unit has 4.0/1.2 at full load, 1.3*4.0/1.2 at a quarter
    m = PointMap([(2, 35, 4.0, 4000)], {35: {2: 8000}}, min_capacity={35: {2: 2000}}, part_load_gain=0.4)
    assert m.cop(2, 35) == pytest.approx(4.0/1.2)
    assert m.cop(2, 35, 4000) == pytest.approx(4.0)
    assert m.cop(2, 35, 2000) == pytest.approx(1.3*4.0/1.2)
    assert m.cop(2, 35, 500) == pytest.approx(1.3*4.0/1.2)     # no gain below the smallest capacity
    t = TableMap({35: {2: 4.0}}, {35: {2: 8000}}, cop_load={35: {2: 4000}}, part_load_gain=0.4)
    assert t.cop(2, 35, 4000) == pytest.approx(4.0)


def test_points_file():
    d = {"supply_max": 70, "points": [[-7, 52, 2.2, 7.0], [7, 36, 4.8, 3.0]], "capacity_kW": {55: {-7: 7.0}}}
    wp = from_dict(d)
    assert wp.cop(36, 7, 3000) == pytest.approx(4.8, rel=1e-6)
    assert wp.cop(52, -7) == pytest.approx(2.2, rel=1e-6)
    with pytest.raises(ValueError, match="nicht beides"):
        from_dict({**d, "cop": {35: {2: 4.0}}})
    with pytest.raises(ValueError, match="nicht lesbar"):
        from_dict({**d, "points": [[2, 35]]})


def test_ground_source_file():
    wp = from_dict({"source": "ground", "supply_max": 65, "theta_ground": 2, "cop": {35: {0: 4.6, 5: 5.2}},
                    "capacity_kW": {35: {0: 8.0}}})
    assert np.allclose(wp.cop(35, [-10.0, 10.0]), wp.map.cop(2.0, 35))


def test_missing_values_are_named():
    d = {k: v for k, v in DATA.items() if k != "min_capacity_kW"}
    assert any("kleinste Leistung" in a for a in from_dict(d).assumptions)
    assert from_dict(DATA).assumptions == ()
    assert from_dict(d).map.min_capacity(-7, 35) == pytest.approx(2400)


@pytest.mark.parametrize("change, text", [
    ({"cop": {-7: {35: 3.0}}}, "Vorlauftemperatur"), ({"capacity_kW": {35: {-7: 8000}}}, "plausibel"),
    ({"cop": {35: {-7: 6.9}}}, "Carnot"), ({"cop": {35: 3.0}}, "Zeile"), ({"cop": {35: {-7: "3,0"}}}, "Dezimalpunkt"),
    ({"copp": 1}, "Unbekannte Angabe"), ({"supply_max": "heiß"}, "Zahlen"), ({"cop": None}, "fehlen"),
])
def test_bad_files_are_explained(change, text):
    with pytest.raises(ValueError, match=text):
        from_dict({**DATA, **change})


def test_own_file(tmp_path):
    f = tmp_path/"eigene.yaml"
    f.write_text("name: Eigene\nsupply_max: 60\ncop:\n  35: {-7: 2.9, 7: 4.8}\ncapacity_kW:\n  35: {-7: 6.5}\n")
    assert load_heat_pump(f).name == "Eigene"


@pytest.mark.parametrize("name", heat_pump_names())
def test_shipped_units(name):
    wp = example_heat_pump(name)
    assert wp.reference["title"] and wp.reference["url"].startswith("https://")
    te = np.array([-15.0, -7.0, 2.0, 7.0, 12.0])
    for tv in (35.0, 45.0, 55.0):
        cap = wp.capacity(te, tv)
        cop = wp.cop(tv, te, cap/2)
        assert np.all(cop[1:] > 0.97*cop[:-1])            # defrosting around A2 and scatter of the tests
        assert np.all(wp.map.min_capacity(te, tv) < cap)
    assert np.all(wp.cop(35.0, te) > wp.cop(55.0, te))


def test_points_of_the_shipped_units_agree():
    """The part-load gain brings points at nearly the same temperatures to nearly the same efficiency."""
    m = example_heat_pump("bosch_compress_5800i_12").map
    at = (m.te == 2) & (m.tv == 35)
    assert at.sum() == 2 and np.ptp(m.eta[at]) < 0.03
