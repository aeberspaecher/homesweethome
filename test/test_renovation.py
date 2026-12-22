import numpy as np
import pytest

from homesweethome.building import construction, example
from homesweethome.climate import synthetic_year
from homesweethome.constants import CO2_FACTOR, DHW_DEMAND, PRIMARY_ENERGY_FACTOR
from homesweethome.renovation import Measure, Planner, Prices, efficiency_class, supply_needed


def test_efficiency_class_limits():
    assert efficiency_class(30.0) == "A+"
    assert efficiency_class(30.1) == "A"
    assert efficiency_class(100.0) == "C"
    assert efficiency_class(250.0) == "G"
    assert efficiency_class(251.0) == "H"


@pytest.fixture(scope="module")
def planner():
    measures = [
        Measure("Decke", {"oberste_decke": construction("oberste_decke", {
            "heat_flow": "up", "outside": "unheated",
            "layers": [["gipskarton", 0.0125], ["mineralwolle_035", 0.24]]})}, cost=5000.0),
        Measure("Heizkörper", radiators={"Bad": 2.0}, cost=1000.0),
        Measure("WP", heating="waermepumpe", cost=20000.0),
    ]
    return Planner(example(), synthetic_year(), measures, boiler_efficiency=0.9,
                   prices=Prices(gas=0.1, strom_wp=0.3))


def test_boiler_state_by_hand(planner):
    s = planner.evaluate(())
    Q_w = DHW_DEMAND*s.area
    assert np.isclose(s.Q_w, Q_w)
    assert np.isclose(s.final_energy, (s.Q_h + Q_w)/0.9)
    assert np.isclose(s.co2, s.final_energy*CO2_FACTOR["gas"])
    assert np.isclose(s.primary_energy, s.final_energy*PRIMARY_ENERGY_FACTOR["gas"])
    assert np.isclose(s.energy_cost, 0.1*s.final_energy)
    assert planner.evaluate(()) is s                     # cached


def test_measures_change_the_state(planner):
    base, decke = planner.plan(["Decke"])
    assert decke.phi_HL < base.phi_HL and decke.Q_h < base.Q_h
    # bigger radiator in the bathroom lowers the supply temperature it needs
    b, rad, _ = planner.state_building(["Heizkörper"])
    assert np.allclose([e.phi_n for e in rad["Bad"]], [2*e.phi_n for e in planner.radiators["Bad"]])
    assert supply_needed(b, rad)[0] <= supply_needed(b, planner.radiators)[0]
    # order of the names does not matter for a state
    assert planner.evaluate(["WP", "Decke"]) is planner.evaluate(["Decke", "WP"])


def test_heat_pump_state(planner):
    gas = planner.evaluate(["Decke"])
    wp = planner.evaluate(["Decke", "WP"])
    assert wp.carrier == "strom" and 2.0 < wp.spf < 5.0
    assert np.isclose(wp.final_energy, (wp.Q_h + wp.Q_w)/wp.spf)
    assert wp.final_energy < gas.final_energy
    assert np.isclose(wp.energy_cost, 0.3*wp.final_energy)


def test_cost_over_time_by_hand(planner):
    order = ["Decke", "WP"]
    years, cost, co2 = planner.cost_over_time(order, years_between=2, horizon=4)
    s0, s1, s2 = planner.plan(order)
    # year 0: Decke built, year 2: heat pump
    expected = [0.0, 5000 + s1.energy_cost, s1.energy_cost, 20000 + s2.energy_cost, s2.energy_cost]
    assert np.allclose(cost, np.cumsum(expected))
    assert np.isclose(co2[-1], (2*s1.co2 + 2*s2.co2)/1000)
    rows = planner.compare_orders(order, years_between=2, horizon=4)
    assert len(rows) == 2 and rows[0][1] <= rows[1][1]


def test_operating_measures_set_point_and_electricity():
    measures = [Measure("Kühler", theta_shift=-1.0),
                Measure("Pumpe", electricity=-300.0, cost=300.0),
                Measure("Rollläden", simulation={"shutters": 0.165})]
    p = Planner(example(), synthetic_year(), measures, boiler_efficiency=0.9,
                prices=Prices(gas=0.1, strom=0.3))
    base, cool, pump, shut = (p.evaluate(()), p.evaluate(["Kühler"]), p.evaluate(["Pumpe"]),
                              p.evaluate(["Rollläden"]))
    # set point and shutters act on the simulated demand, not on the design heat load
    assert cool.Q_h < base.Q_h and shut.Q_h < base.Q_h
    assert cool.phi_HL == pytest.approx(base.phi_HL)
    # pump: same heat, 300 kWh electricity less, counted with the electricity factors
    assert pump.Q_h == pytest.approx(base.Q_h)
    assert pump.final_energy == pytest.approx(base.final_energy - 300.0)
    assert pump.energy_cost == pytest.approx(base.energy_cost - 0.3*300.0)
    assert pump.co2 == pytest.approx(base.co2 - 300.0*CO2_FACTOR["strom"])
    assert pump.electricity == pytest.approx(-300.0)


def test_cost_over_time_with_co2_price(planner):
    from homesweethome.economics import co2_surcharge
    order = ["Decke", "WP"]
    _, plain, _ = planner.cost_over_time(order, 2, 4)
    _, priced, _ = planner.cost_over_time(order, 2, 4, co2_scenario="hoch", start_year=2027)
    s1 = planner.plan(order)[1]
    # gas only in years 0 and 1 (2027, 2028); the heat pump pays no CO2 price
    extra = s1.final_energy*(co2_surcharge("gas", 2027, "hoch") + co2_surcharge("gas", 2028, "hoch"))
    assert np.isclose(priced[-1] - plain[-1], extra)
