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
