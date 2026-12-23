"""Indoor air pollutants against hand calculations and a published clearance report."""

import math

import pytest

from homesweethome import indoor_air as ia


def test_formaldehyde_scales_with_air_change():
    assert ia.formaldehyde_after(0.06, 0.35, 0.15) == pytest.approx(0.14)
    assert ia.air_change_needed(0.06, 0.35) == pytest.approx(0.21)


def test_warm_and_humid_by_hand():
    f = math.exp(8400*(1/293.15 - 1/300.15))*(55/40)**1.4
    assert ia.formaldehyde_factor(20, 27, 0.40, 0.55) == pytest.approx(f)
    c = ia.formaldehyde_after(0.06, 0.35, 0.35, theta_1=20, theta_2=27, phi_1=0.40, phi_2=0.55)
    assert c == pytest.approx(0.06*f)


@pytest.mark.parametrize("B", ia.FORMALDEHYDE_TEMPERATURE)
def test_ten_kelvin_within_the_measured_range(B):
    # Parthasarathy et al. measured a factor of 1.9 to 3.5
    assert 1.8 < ia.formaldehyde_factor(20, 30, B=B) < 3.6


def test_upper_limits_of_a_clearance_report():
    # Freimessung GS Lüne, 2020: 298 without a fibre, 552 with one fibre worth 99 fibres/m^3
    assert ia.fibre_upper_limit(0, 0.01) == pytest.approx(298, rel=0.01)
    assert ia.fibre_upper_limit(1, 1/99) == pytest.approx(552, rel=0.01)


def test_clearance_at_ten_litres():
    assert [bool(ia.clearance_passed(k, 0.01)) for k in range(6)] == [True]*4 + [False]*2
    # Poisson with mean 5, at most 3 fibres
    p = math.exp(-5)*(1 + 5 + 25/2 + 125/6)
    assert ia.clearance_probability(500, 0.01) == pytest.approx(p)
    assert ia.clearance_probability(500, 0.002) == 0      # too little air: the upper limit is always above 1000
