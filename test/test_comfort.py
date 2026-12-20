"""Tests of homesweethome.comfort against DIN EN ISO 7730 and analytic results."""

import numpy as np
import pytest

from homesweethome import comfort


@pytest.mark.parametrize("ta, tr, v, rh, met, clo, pmv, ppd", [
    # DIN EN ISO 7730:2006, annex D, table D.1 (first rows)
    (22.0, 22.0, 0.1, 0.6, 1.2, 0.5, -0.75, 17.0),
    (27.0, 27.0, 0.1, 0.6, 1.2, 0.5, 0.77, 17.0),
    (27.0, 27.0, 0.3, 0.6, 1.2, 0.5, 0.44, 9.0),
    (23.5, 25.5, 0.1, 0.6, 1.2, 0.5, -0.01, 5.0),
])
def test_pmv_ppd_iso7730_table_d1(ta, tr, v, rh, met, clo, pmv, ppd):
    p, d = comfort.pmv_ppd(ta, tr, v, rh, met, clo)
    assert p == pytest.approx(pmv, abs=0.01)
    assert d == pytest.approx(ppd, abs=0.5)


def test_ppd_minimum_is_five_percent():
    assert comfort.pmv_ppd(25.0, 25.0, 0.1, 0.5, 1.2, 0.5)[1] >= 5.0


def test_operative_temperature_weights():
    assert comfort.operative_temperature(21.0, 17.0) == pytest.approx(19.0)
    assert comfort.operative_temperature(20.0, 10.0, v=0.4) == pytest.approx(16.0)
    t_air = comfort.required_air_temperature(20.0, 16.0)
    assert comfort.operative_temperature(t_air, 16.0) == pytest.approx(20.0)


def test_view_factor_limits():
    # a quarter of the infinite plane, the whole plane, a centred square
    assert comfort.view_factor_rectangle(0, 1e6, 0, 1e6, 1.0) == pytest.approx(0.25, abs=1e-5)
    assert comfort.view_factor_rectangle(-1e6, 1e6, -1e6, 1e6, 1.0) == pytest.approx(1.0, abs=1e-5)
    # square 2a x 2a at distance c, centred: 4 corners of the analytic formula
    a, c = 1.0, 1.0
    A = a/c
    f = 4*(2*A/np.sqrt(1 + A*A)*np.arctan(A/np.sqrt(1 + A*A)))/(2*np.pi)
    assert comfort.view_factor_rectangle(-a, a, -a, a, c) == pytest.approx(f)


def test_plane_radiant_temperature_bounds():
    big = comfort.plane_radiant_temperature(1.0, (-1e6, 1e6, -1e6, 1e6), 10.0, 20.0)
    assert big == pytest.approx(10.0, abs=1e-4)
    t = comfort.plane_radiant_temperature(1.0, (-0.75, 0.75, 0.9, 2.2), 10.0, 20.0)
    assert 10.0 < t < 20.0
    # farther away the window matters less
    t2 = comfort.plane_radiant_temperature(2.0, (-0.75, 0.75, 0.9, 2.2), 10.0, 20.0)
    assert t2 > t


def test_radiant_asymmetry_curve():
    # DIN EN ISO 7730, fig. 5: about 5 % dissatisfied at 10 K towards a cold wall
    assert comfort.radiant_asymmetry_dissatisfied(10.0) == pytest.approx(4.0, abs=1.5)


def test_downdraught_is_continuous_enough_and_decays():
    v = comfort.downdraught_velocity(10.0, 1.5, np.array([0.39, 0.41, 1.0, 2.0, 2.1]))
    assert v[1] == pytest.approx(0.095*np.sqrt(15)/1.73)
    assert np.all(np.diff(v[1:4]) < 0)
    assert v[0] == pytest.approx(0.055*np.sqrt(15))


def test_draught_rating_formula():
    # hand calculation: (34-20)(0.2-0.05)^0.62 (0.37*0.2*40 + 3.14)
    dr = comfort.draught_rating(20.0, 0.2, 40.0)
    assert dr == pytest.approx(14*0.15**0.62*(0.37*0.2*40 + 3.14))
    assert comfort.draught_rating(20.0, 0.03) == 0.0


def test_comfort_category():
    assert comfort.comfort_category(pmv=0.1, dr=8) == "A"
    assert comfort.comfort_category(pmv=-0.4) == "B"
    assert comfort.comfort_category(pmv=-0.6, asymmetry_cold_wall=12) == "C"
    assert comfort.comfort_category(pmv=-1.0) == "-"


def test_running_mean_and_adaptive():
    rm = comfort.running_mean_temperature(np.full(30, 20.0))
    assert np.allclose(rm, 20.0)
    step = comfort.running_mean_temperature(np.r_[10.0, np.full(10, 20.0)])
    assert step[2] == pytest.approx(0.2*20 + 0.8*(0.2*10 + 0.8*10))
    tc, up, lo = comfort.adaptive_comfort(np.array([5.0, 20.0]))
    assert np.isnan(tc[0])
    assert tc[1] == pytest.approx(0.33*20 + 18.8)
    assert up[1] - tc[1] == pytest.approx(3.0) and lo[1] - tc[1] == pytest.approx(-4.0)


def test_mean_radiant_from_planes():
    assert comfort.mean_radiant_from_planes(*[20.0]*6) == pytest.approx(20.0)
    # hand calculation, seated: front 14 °C, rest 20 °C -> 20 - 0.30*6/1.4
    t = comfort.mean_radiant_from_planes(20, 20, 20, 20, 14, 20)
    assert t == pytest.approx(20 - 0.30*6/1.4)
