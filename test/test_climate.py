import pytest
import numpy as np

from homesweethome.climate import (ClimateData, declination, incidence_cosine,
                                   irradiance_on_surface, read_try, solar_position,
                                   synthetic_year, write_try)


def test_declination_extremes():
    # 21 June about +23.4 degrees, 21 December about -23.4, equinox about 0
    assert abs(declination(24*171) - 23.44) < 0.3
    assert abs(declination(24*354) + 23.44) < 0.3
    assert abs(declination(24*79)) < 1.0


def test_noon_elevation_and_azimuth():
    # at solar noon the sun stands in the south at 90 - latitude + declination
    for day in (20, 100, 171, 300):
        hours = 24*day + np.linspace(11.0, 13.0, 2001)
        h, a = solar_position(hours, latitude=48.0, longitude=15.0)
        k = np.argmax(h)
        assert abs(h[k] - (90 - 48 + declination(24*day))) < 0.1
        assert abs(a[k] - 180) < 1.0


def test_morning_sun_in_the_east():
    h, a = solar_position(24*171 + 7.0, latitude=50.0, longitude=15.0)
    assert h > 0 and 60 < a < 110


def test_irradiance_horizontal_plane_is_global():
    B, D = np.array([500.0, 0.0]), np.array([150.0, 80.0])
    h, a = np.array([40.0, 30.0]), np.array([180.0, 120.0])
    r = irradiance_on_surface(B, D, h, a, tilt=0, surface_azimuth=0)
    assert np.allclose(r["total"], B + D)


def test_vertical_facade_by_hand():
    # sun 30 degrees high in the south, south facade: cos i = cos(30 deg)
    B, D, rho = 400.0, 100.0, 0.2
    r = irradiance_on_surface(B, D, 30.0, 180.0, tilt=90, surface_azimuth=180, albedo=rho)
    beam = B*np.cos(np.radians(30))/np.sin(np.radians(30))
    assert np.isclose(r["beam"], beam)
    assert np.isclose(r["diffuse"], D/2)
    assert np.isclose(r["reflected"], rho*(B + D)/2)
    # north facade: no beam
    assert incidence_cosine(30.0, 180.0, 90, 0) == 0


def test_degree_days_constant_temperature():
    hour = np.arange(8760.0)
    c = ClimateData(hour, np.full(8760, 5.0), np.full(8760, 0.8), np.zeros(8760), np.zeros(8760))
    G, days = c.degree_days()
    assert days == 365 and np.isclose(G, 15*365)


def test_try_roundtrip(tmp_path):
    c = synthetic_year(seed=3)
    path = tmp_path / "TRY_Jahr.dat"
    write_try(path, c)
    r = read_try(path, latitude=c.latitude, longitude=c.longitude)
    assert len(r.theta_e) == 8760
    assert np.allclose(r.theta_e, c.theta_e, atol=0.051)
    assert np.allclose(r.beam, c.beam, atol=0.51)
    assert r.month()[0] == 1 and r.month()[-1] == 12


def test_synthetic_year_is_plausible():
    c = synthetic_year()
    assert 7 < c.theta_e.mean() < 11
    assert 900 < c.annual_irradiation() < 1300
    # a south facade gets less than the roof at 35 degrees, a north facade far less
    assert c.annual_irradiation(90, 0) < c.annual_irradiation(90, 180) < c.annual_irradiation(35, 180)


def test_energy_signature_recovers_synthetic_parameters():
    from homesweethome.climate import energy_signature, period_means
    rng = np.random.default_rng(1)
    te = rng.uniform(-8, 22, 60)
    p = 350.0*np.maximum(15.0 - te, 0) + 400.0
    sig = energy_signature(te, p)
    assert sig.H == pytest.approx(350.0, rel=1e-6)
    assert sig.theta_b == pytest.approx(15.0, abs=1e-6)
    assert sig.P0 == pytest.approx(400.0, rel=1e-6)
    assert sig.heat_load(-12.0) == pytest.approx(350.0*27)
    assert sig.power(20.0) == pytest.approx(400.0)
    # with noise the fit stays close
    noisy = energy_signature(te, p + rng.normal(0, 150, te.size))
    assert noisy.H == pytest.approx(350.0, rel=0.05)
    assert noisy.theta_b == pytest.approx(15.0, abs=0.7)
    assert np.allclose(period_means(np.arange(10), np.arange(10.0), period=4), [1.5, 5.5])
