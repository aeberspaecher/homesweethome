"""Perez sky model: invariance on the horizontal and a hand calculation."""

import numpy as np
import pytest

from homesweethome.climate import irradiance_on_surface, synthetic_year
from homesweethome.sky import air_mass, brightening, climate_on_surface, perez_diffuse


def test_horizontal_plane_keeps_diffuse():
    for el, D, I in ((40.0, 100.0, 600.0), (20.0, 300.0, 50.0), (60.0, 80.0, 850.0)):
        d = perez_diffuse(D, I, el, 150.0, 0.0, 180.0, 1361.0)
        assert float(d) == pytest.approx(D, rel=1e-12)


def test_overcast_hand_calculation():
    # Overcast (beam 0): epsilon = 1, first bin. Sun at 30 deg in the south.
    el, D, I0 = 30.0, 100.0, 1361.0
    z = np.radians(60.0)
    m = 1/(np.cos(z) + 0.50572*(96.07995 - 60.0)**-1.6364)
    assert float(air_mass(el)) == pytest.approx(m)
    delta = D*m/I0
    F1 = -0.008 + 0.588*delta - 0.062*z
    F2 = -0.060 + 0.072*delta - 0.022*z
    f1, f2 = brightening(D, 0.0, el, I0)
    assert float(f1) == pytest.approx(F1) and float(f2) == pytest.approx(F2)
    # Vertical south facade: a = cos 30 deg, b = sin 30 deg.
    expected = D*((1 - F1)*0.5 + F1*np.cos(np.radians(30))/0.5 + F2)
    assert float(perez_diffuse(D, 0.0, el, 180.0, 90.0, 180.0, I0)) == pytest.approx(expected)
    assert expected == pytest.approx(44.3, abs=0.1)


def test_sun_down_falls_back_to_isotropic():
    assert float(perez_diffuse(50.0, 0.0, -5.0, 0.0, 90.0, 180.0, 1361.0)) == pytest.approx(25.0)


def test_south_facade_gains_north_loses():
    c = synthetic_year()
    h, a = c.sun()
    south = climate_on_surface(c, 90, 180)["total"].sum()
    north = climate_on_surface(c, 90, 0)["total"].sum()
    iso_s = irradiance_on_surface(c.beam, c.diffuse, h, a, 90, 180)["total"].sum()
    iso_n = irradiance_on_surface(c.beam, c.diffuse, h, a, 90, 0)["total"].sum()
    assert 1.05 < south/iso_s < 1.2
    assert north < iso_n
