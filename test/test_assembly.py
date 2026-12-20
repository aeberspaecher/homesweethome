import numpy as np
import pytest

from homesweethome.assembly import Assembly, Layer, air_layer_resistance
from homesweethome.materials import Material

A = Material("a", "A", lambda_=1.0, rho=1000, c=1000, mu_min=10, mu_max=10)
B = Material("b", "B", lambda_=0.04, rho=30, c=1000, mu_min=1, mu_max=1)
W = Material("w", "Holz", lambda_=0.13, rho=500, c=1600, mu_min=40, mu_max=40)


def test_homogeneous_u_value_by_hand():
    wall = Assembly([Layer(A, 0.2), Layer(B, 0.1)])
    R_T = 0.13 + 0.2/1.0 + 0.1/0.04 + 0.04
    assert wall.R_T == pytest.approx(R_T)
    assert wall.U == pytest.approx(1/R_T)
    assert wall.R == pytest.approx(0.2 + 2.5)


@pytest.mark.parametrize("heat_flow, outside, rsi, rse", [
    ("horizontal", "air", 0.13, 0.04),
    ("up", "air", 0.10, 0.04),
    ("down", "air", 0.17, 0.04),
    ("up", "ventilated", 0.10, 0.10),
    ("horizontal", "unheated", 0.13, 0.13),
    ("down", "ground", 0.17, 0.0),
])
def test_surface_resistances(heat_flow, outside, rsi, rse):
    a = Assembly([Layer(A, 0.1)], heat_flow=heat_flow, outside=outside)
    assert a.R_si == rsi and a.R_se == rse


def test_air_layer_table_values():
    assert air_layer_resistance(0.025, "horizontal") == pytest.approx(0.18)
    assert air_layer_resistance(0.100, "down") == pytest.approx(0.22)
    assert air_layer_resistance(0.010, "up") == pytest.approx(0.15)
    assert air_layer_resistance(1.0, "up") == pytest.approx(0.16)
    a = Assembly([Layer(A, 0.1), Layer.air(0.04), Layer(A, 0.1)])
    assert a.R == pytest.approx(0.2 + 0.18)


def test_upper_and_lower_limit_by_hand():
    # 10 % timber, 90 % insulation in a 0.2 m layer, plus 0.0125 m board.
    roof = Assembly([Layer(A, 0.0125), Layer.mixed(0.2, [(W, 0.1), (B, 0.9)])], heat_flow="up")
    rs = 0.10 + 0.04 + 0.0125
    R_wood, R_ins = rs + 0.2/0.13, rs + 0.2/0.04
    R_upper = 1/(0.1/R_wood + 0.9/R_ins)
    R_lower = rs + 0.2/(0.1*0.13 + 0.9*0.04)
    assert roof.R_upper == pytest.approx(R_upper)
    assert roof.R_lower == pytest.approx(R_lower)
    assert roof.R_T == pytest.approx(0.5*(R_upper + R_lower))
    assert roof.R_lower <= roof.R_T <= roof.R_upper
    assert 0 < roof.U_error < 0.1


def test_homogeneous_limits_coincide():
    wall = Assembly([Layer(A, 0.2), Layer(B, 0.1)])
    assert wall.R_upper == pytest.approx(wall.R_lower)


def test_sections_aligned_and_crossed():
    rafter = Layer.mixed(0.2, [(W, 0.1), (B, 0.9)], grid="rafter")
    counter = Layer.mixed(0.04, [(W, 0.1), (B, 0.9)], grid="rafter")
    batten = Layer.mixed(0.03, [(W, 0.2), (B, 0.8)], grid="batten")
    aligned = Assembly([Layer(A, 0.01), rafter, counter])
    assert len(aligned.sections()) == 2
    crossed = Assembly([Layer(A, 0.01), rafter, batten])
    secs = crossed.sections()
    assert len(secs) == 4
    assert sum(f for f, _, _ in secs) == pytest.approx(1.0)
    assert all(s.homogeneous for _, _, s in secs)


def test_framed_fraction():
    layer = Layer.framed(0.2, W, B, frame_width=0.06, spacing=0.625)
    assert layer.parts[0][1] == pytest.approx(0.096)


def test_mismatched_grid_raises():
    a = Assembly([Layer.mixed(0.1, [(W, 0.1), (B, 0.9)]), Layer.mixed(0.1, [(W, 0.2), (B, 0.8)])])
    with pytest.raises(ValueError, match="different fractions"):
        a.sections()


def test_temperature_profile():
    wall = Assembly([Layer(A, 0.2), Layer(B, 0.1)])
    prof = wall.temperature_profile(20.0, -10.0)
    assert prof.q == pytest.approx(30.0*wall.U)
    assert prof.theta_si == pytest.approx(20.0 - prof.q*0.13)
    assert prof.theta_se == pytest.approx(-10.0 + prof.q*0.04)
    assert np.all(np.diff(prof.theta) < 0)
    assert prof.x[-1] == pytest.approx(0.3)
    # the drop over each layer is q*R
    assert prof.theta[1] - prof.theta[2] == pytest.approx(prof.q*2.5)


def test_inhomogeneous_profile_needs_section():
    roof = Assembly([Layer.mixed(0.2, [(W, 0.1), (B, 0.9)])])
    with pytest.raises(ValueError):
        roof.temperature_profile()
    assert roof.temperature_profile(section=0).theta_si < roof.temperature_profile(section=1).theta_si


def test_mass_and_heat_capacity():
    wall = Assembly([Layer(A, 0.2), Layer.mixed(0.1, [(W, 0.5), (B, 0.5)])])
    assert wall.mass == pytest.approx(200 + 0.1*(250 + 15))
    assert wall.heat_capacity == pytest.approx(0.2*1e6 + 0.1*(0.5*500*1600 + 0.5*30*1000))
