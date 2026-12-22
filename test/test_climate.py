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


def test_driving_rain_by_hand():
    from homesweethome.climate import driving_rain
    # free field: drops falling at 4.5 m/s in a 9 m/s wind cross a vertical plane at twice
    # the rate of the ground
    assert driving_rain(1.0, 9.0, 270.0, 270.0, coefficient=1/4.5) == pytest.approx(2.0)
    # 60 degrees off the normal: half; parallel wind and lee side: nothing
    assert driving_rain(1.0, 10.0, 210.0, 270.0, 0.07) == pytest.approx(0.35)
    assert driving_rain(1.0, 10.0, 0.0, 270.0) == 0
    assert driving_rain(1.0, 10.0, 90.0, 270.0) == 0
    assert driving_rain(1.0, 10.0, np.nan, 270.0) == 0
    # north is 0 = 360 degrees
    assert driving_rain(1.0, 10.0, 350.0, 10.0) == pytest.approx(0.7*np.cos(np.radians(20)))


def test_rain_has_the_prescribed_monthly_sums_and_days():
    from homesweethome.constants import RAIN_DAYS_MONTHLY, RAIN_MONTHLY
    c = synthetic_year(seed=4, annual_rain=700.0)
    assert c.rain.sum() == pytest.approx(700.0)
    assert c.rain.min() == 0
    days = c.rain.reshape(365, 24).sum(axis=1)
    month = c.month()[::24]
    for m in range(1, 13):
        assert days[month == m].sum() == pytest.approx(700.0*RAIN_MONTHLY[m - 1]/sum(RAIN_MONTHLY))
        assert (days[month == m] > 0).sum() == round(RAIN_DAYS_MONTHLY[m - 1])
    # it rains in 5 to 12 % of the hours, never a cloudburst beyond 30 mm/h
    assert 0.05 < (c.rain > 0).mean() < 0.12
    assert c.rain.max() < 30


def test_rain_falls_on_cloudy_days_and_from_the_west():
    c = synthetic_year()
    wet = c.rain.reshape(365, 24).sum(axis=1) > 0
    sun = c.global_horizontal.reshape(365, 24).sum(axis=1)
    month = c.month()[::24]
    # within every summer month rain days are the duller ones
    assert all(sun[wet & (month == m)].mean() < sun[~wet & (month == m)].mean() for m in (5, 6, 7, 8))
    # rain days come in spells: more often after a rain day than after a dry one
    assert wet[1:][wet[:-1]].mean() > wet[1:][~wet[:-1]].mean()
    assert c.wind.mean() == pytest.approx(3.0)
    load = {az: c.driving_rain(az).sum() for az in (0, 90, 180, 270)}
    assert load[270] > load[180] > load[90] and load[270] > 3*load[0]


def test_rain_leaves_the_other_columns_unchanged():
    # the rain has its own random numbers: temperatures do not depend on it
    a, b = synthetic_year(annual_rain=500.0), synthetic_year(annual_rain=1000.0)
    for k in ("theta_e", "phi_e", "beam", "diffuse"):
        assert np.array_equal(getattr(a, k), getattr(b, k))
    # reference values of the year without rain; the mean temperature belongs to
    # the daily wave without a jump at midnight (with the jump it was 8.934636)
    assert a.theta_e.mean() == pytest.approx(9.162079, abs=1e-6)
    assert a.global_horizontal.sum()/1000 == pytest.approx(1090.192, abs=1e-3)


def test_with_rain_on_a_test_reference_year(tmp_path):
    from homesweethome.climate import with_rain
    path = tmp_path / "TRY_Jahr.dat"
    write_try(path, synthetic_year())
    c = read_try(path)
    assert c.rain is None and c.wind_direction is not None
    with pytest.raises(ValueError, match="no rain"):
        c.driving_rain(270)
    r = with_rain(c, 850.0, seed=2)
    assert r.rain.sum() == pytest.approx(850.0)
    assert np.array_equal(r.theta_e, c.theta_e) and r.driving_rain(270).sum() > 0


def test_synthetic_temperature_has_no_jump_at_midnight():
    from homesweethome.climate import standard_year
    th = standard_year("mittel").theta_e
    step = np.abs(np.diff(th))
    at_midnight = step[23::24]
    # the wave falls through midnight, slower than it rises in the morning
    assert at_midnight.max() < step.max() and step.max() < 2.0
    day = th[24*200:24*201]
    assert day.argmin() in (4, 5, 6) and day.argmax() in (14, 15, 16)
