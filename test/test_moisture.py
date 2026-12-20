import numpy as np
import pytest

from homesweethome import moisture


@pytest.mark.parametrize("theta, p_table", [
    # Saturation pressures from the table of DIN 4108-3 (Pa).
    (20.0, 2337.0), (10.0, 1227.0), (0.0, 611.0), (-5.0, 401.0), (-10.0, 260.0),
])
def test_saturation_pressure_table(theta, p_table):
    assert moisture.saturation_pressure(theta) == pytest.approx(p_table, rel=5e-3)


def test_saturation_pressure_continuous_at_zero():
    eps = 1e-9
    assert moisture.saturation_pressure(-eps) == pytest.approx(moisture.saturation_pressure(eps), rel=1e-6)


def test_dew_point_inverts_saturation_pressure():
    theta = np.linspace(-25, 40, 131)
    assert np.allclose(moisture.dew_point(moisture.saturation_pressure(theta)), theta, atol=1e-9)


def test_dew_point_of_room_air():
    # 20 degC and 50 % give a dew point of 9.3 degC.
    assert moisture.dew_point_from_rh(20.0, 0.5) == pytest.approx(9.3, abs=0.05)


def test_mould_surface_temperature_din_4108_2():
    assert moisture.mould_surface_temperature() == pytest.approx(12.6, abs=0.05)


def test_absolute_humidity_saturated_20c():
    # About 17.3 g/m^3 at saturation and 20 degC.
    assert moisture.absolute_humidity(20.0, 1.0) == pytest.approx(0.01728, rel=5e-3)


def test_room_balance_analytic_step():
    # constant source and air flow from the outside state: exponential approach
    V, Vd, G, ce = 22.5, 15.0, 60.0, 4.0
    t = np.arange(1, 25)
    c, phi = moisture.room_balance(np.full(24, G), V, Vd, ce, theta_i=20.0, c0=ce)
    expect = ce + G/Vd*(1 - np.exp(-Vd*t/V))
    assert np.allclose(c, expect, rtol=1e-12)
    assert phi[-1] == pytest.approx(c[-1]/(1000*moisture.absolute_humidity(20.0, 1.0)))


def test_room_balance_steady_state_and_step_size():
    # the steady state c_e + G/V' does not depend on the time step
    c1, _ = moisture.room_balance(np.full(48, 50.0), 20.0, 10.0, 3.9)
    c2, _ = moisture.room_balance(np.full(48*60, 50.0), 20.0, 10.0, 3.9, dt=60.0, c0=3.9)
    assert c1[-1] == pytest.approx(3.9 + 5.0)
    assert c2[-1] == pytest.approx(3.9 + 5.0, rel=1e-6)
    with pytest.raises(ValueError):
        moisture.room_balance(1.0, 20.0, 0.0, 3.9)


def test_max_room_humidity_matches_mould_temperature():
    # inverse of mould_surface_temperature: 12.6 degC allows 50 % at 20 degC
    theta = moisture.mould_surface_temperature(20.0, 0.5)
    assert moisture.max_room_humidity(theta, 20.0) == pytest.approx(0.5, rel=1e-9)
