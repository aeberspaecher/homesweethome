"""Tests of homesweethome.pv against hand calculations."""

import numpy as np
import pytest

from homesweethome import pv


class _Sky:
    """A climate with a fixed irradiance on every plane."""

    def __init__(self, G, theta_e):
        self.G = np.asarray(G, float)
        self.theta_e = np.asarray(theta_e, float)

    def on_surface(self, tilt, azimuth):
        return self.G


def test_pv_power_by_hand():
    # 1000 W/m2 at 0 degC: cell at 0 + 1000*25/800 = 31.25 degC
    p = pv.pv_power(_Sky([1000.0, 0.0], [0.0, 0.0]), 10.0, performance_ratio=0.9, gamma=-0.004,
                    noct=45.0)
    assert p[0] == pytest.approx(10*0.9*(1 - 0.004*6.25))
    assert p[1] == 0.0


def test_household_load_sums_and_shape():
    d = pv.household_load(4000.0)
    assert d.sum() == pytest.approx(4000.0)
    day = d[:24]
    assert day[19] > day[12] > day[3]           # evening peak above midday above night
    assert d[:24*31].sum() > d[24*181:24*212].sum()   # January above July


def test_self_consumption_without_battery():
    r = pv.self_consumption([3.0, 0.0, 1.0], [1.0, 2.0, 1.0])
    assert r["self_consumed"] == pytest.approx(2.0)
    assert r["grid_export"] == pytest.approx(2.0) and r["grid_import"] == pytest.approx(2.0)
    assert r["self_consumption_rate"] == pytest.approx(0.5)
    assert r["autarky"] == pytest.approx(0.5)


def test_battery_shifts_surplus_with_losses():
    # 2 kWh surplus, then 2 kWh deficit; 81 % round trip: 2*0.9 stored, 1.8*0.9 delivered
    r = pv.self_consumption([3.0, 0.0], [1.0, 2.0], battery_kWh=5.0, battery_kW=5.0, efficiency=0.81)
    assert r["grid_export"] == pytest.approx(0.0)
    assert r["battery_out"] == pytest.approx(2*0.9*0.9)
    assert r["grid_import"] == pytest.approx(2 - 1.62)
    # energy balance: generation + import = demand + export + losses
    loss = 2.0 - r["battery_out"]
    assert 3 + r["grid_import"] == pytest.approx(3 + r["grid_export"] + loss)


def test_electricity_cost():
    r = pv.self_consumption([3.0, 0.0], [1.0, 2.0])
    assert pv.electricity_cost(r, 0.30, 0.08, base_fee=100) == pytest.approx(2*0.30 - 2*0.08 + 100)
    assert pv.electricity_cost(r, np.array([0.1, 0.4]), 0.0) == pytest.approx(0.8)
