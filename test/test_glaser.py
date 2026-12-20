import numpy as np
import pytest

from homesweethome.assembly import Assembly, Layer
from homesweethome.constants import DAY, DELTA_AIR
from homesweethome.glaser import glaser, mould_check
from homesweethome.materials import Material
from homesweethome.moisture import saturation_pressure, vapour_pressure

BOARD = Material("gk", "Gipskarton", lambda_=0.25, rho=900, c=1000, mu_min=8, mu_max=8)
INS = Material("mw", "Mineralwolle", lambda_=0.035, rho=30, c=1030, mu_min=1, mu_max=1)
OSB = Material("osb", "OSB", lambda_=0.13, rho=650, c=1700, mu_min=200, mu_max=200)
FOIL = Material("pe", "PE-Folie", lambda_=0.4, rho=980, c=1800, sd=100.0)
BRICK = Material("vz", "Vollziegel", lambda_=0.81, rho=1800, c=1000, mu_min=10, mu_max=10)


def frame_wall(*inner):
    return Assembly([Layer(BOARD, 0.0125), *inner, Layer(INS, 0.12), Layer(OSB, 0.015)])


def test_condensation_plane_rate_by_hand():
    wall = frame_wall()
    res = glaser(wall)
    assert len(res.zones) == 1
    zone = res.zones[0]
    # condensation at the insulation/OSB interface
    sd_in = 0.0125*8 + 0.12
    sd_out = 0.015*200
    assert zone.sd_in == pytest.approx(sd_in)
    assert zone.x_in == pytest.approx(0.1325)
    R_T = 0.25 + 0.0125/0.25 + 0.12/0.035 + 0.015/0.13 + 0.04
    q = 25.0/R_T
    theta_c = -5.0 + q*(0.015/0.13 + 0.04)
    p_c = saturation_pressure(theta_c)
    p_i, p_e = vapour_pressure(20, 0.5), vapour_pressure(-5, 0.8)
    rate = DELTA_AIR*((p_i - p_c)/sd_in - (p_c - p_e)/sd_out)
    assert zone.rate == pytest.approx(rate, rel=1e-9)
    assert zone.mass == pytest.approx(rate*90*DAY, rel=1e-9)
    # evaporation: 1700 Pa in the plane, 1200 Pa on both sides
    evap = DELTA_AIR*(500/sd_in + 500/sd_out)*90*DAY
    assert zone.evaporation == pytest.approx(evap, rel=1e-9)
    assert not res.check()["passed"]


def test_vapour_barrier_prevents_condensation():
    res = glaser(frame_wall(Layer(FOIL, 0.0002)))
    assert not res.condensation
    assert res.check()["passed"]
    assert res.sd_total == pytest.approx(100 + 0.1 + 0.12 + 3.0)


def test_string_stays_below_saturation_and_hits_ends():
    for wall in (frame_wall(), frame_wall(Layer(FOIL, 0.0002))):
        res = glaser(wall)
        assert np.all(res.p <= res.p_sat + 1e-9)
        assert res.p[0] == pytest.approx(res.p_i)
        assert res.p[-1] == pytest.approx(res.p_e)


def test_no_condensation_is_straight_line():
    wall = Assembly([Layer(BRICK, 0.365)])
    res = glaser(wall)
    assert not res.condensation
    expected = res.p_i + (res.p_e - res.p_i)*res.sd/res.sd[-1]
    assert np.allclose(res.p, expected)


def test_roof_evaporates_more_than_wall():
    wall = frame_wall()
    assert glaser(wall, kind="roof").evaporation > glaser(wall, kind="wall").evaporation


def test_inhomogeneous_raises():
    roof = Assembly([Layer.mixed(0.2, [(OSB, 0.1), (INS, 0.9)])])
    with pytest.raises(ValueError):
        glaser(roof)


def test_mould_check_old_brick_wall():
    # 36.5 cm solid brick, plastered: f_Rsi below 0.7 -> mould risk
    wall = Assembly([Layer(BRICK, 0.365)])
    res = mould_check(wall)
    R_T = 0.25 + 0.365/0.81 + 0.04
    assert res["f_rsi"] == pytest.approx(1 - 0.25/R_T)
    assert not res["passed"]
    insulated = Assembly([Layer(BRICK, 0.365), Layer(INS, 0.1)])
    assert mould_check(insulated)["passed"]
