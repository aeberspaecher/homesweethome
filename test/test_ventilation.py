"""Tests of homesweethome.ventilation against hand calculations."""

import pytest

from homesweethome import ventilation as vt


def test_din1946_6_flows():
    q = vt.nominal_air_flow(129.0)
    nl = -0.002*129**2 + 1.15*129 + 11
    assert q["NL"] == pytest.approx(nl)
    assert q["FL_hoch"] == pytest.approx(0.3*nl) and q["IL"] == pytest.approx(1.3*nl)


def test_infiltration_check():
    assert vt.infiltration_flow(3.0, 300.0) == pytest.approx(63.0)
    assert not vt.needs_ventilation_measure(129, 322, 6.0)     # 135 m3/h > 38
    assert vt.needs_ventilation_measure(129, 322, 1.5)         # 34 m3/h < 38


def test_steady_values():
    assert vt.steady_humidity(300, 100, 3.0) == pytest.approx(6.0)
    assert vt.steady_humidity(300, 100, 3.0, recovery=0.5) == pytest.approx(9.0)
    assert vt.co2_concentration(2, 36, outdoor=400) == pytest.approx(1400)


def test_energy():
    assert vt.heat_loss(100, 80000) == pytest.approx(0.34*100*80000/1000)
    assert vt.heat_loss(100, 80000, 0.8) == pytest.approx(0.2*0.34*100*80000/1000)
    assert vt.fan_energy(100, 0.3) == pytest.approx(262.8)
