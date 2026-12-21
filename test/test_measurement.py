"""In-situ U-value: average method, surface temperature method, logger files."""
import io

import numpy as np
import pytest

from homesweethome.assembly import Assembly, Layer
from homesweethome.materials import default_db
from homesweethome.measurement import (average_method, read_logger, surface_temperature_method,
                                       synthetic_measurement, write_logger)

db = default_db()
WALL = Assembly([Layer(db["kalkputz"], 0.015), Layer(db["vollziegel"], 0.38),
                 Layer(db["kalkzementputz"], 0.02)])


def test_average_method_by_hand():
    # constant 10 K across the surfaces and 20 W/m^2: R = 0.5, U = 1/(0.13 + 0.5 + 0.04)
    t = np.arange(0, 4*86400 + 1, 3600.0)
    r = average_method(t, np.full(t.size, 20.0), np.full(t.size, 15.0), np.full(t.size, 5.0))
    assert r.U == pytest.approx(1/0.67)
    assert r.valid


def test_air_to_air_needs_no_surface_resistances():
    t = np.arange(0, 4*86400 + 1, 3600.0)
    r = average_method(t, np.full(t.size, 30.0), np.full(t.size, 20.0), np.full(t.size, 0.0), surface=False)
    assert r.U == pytest.approx(1.5)


def test_short_test_fails_the_duration_check():
    t = np.arange(0, 48*3600 + 1, 3600.0)
    r = average_method(t, np.full(t.size, 20.0), np.full(t.size, 15.0), np.full(t.size, 5.0))
    assert r.checks["duration"] is False and not r.valid


def test_steady_wall_gives_its_u_value():
    # constant air temperatures and a long spin-up: both methods return U of ISO 6946
    t = np.arange(0, 4*86400 + 1, 900.0)
    m = synthetic_measurement(WALL, t, 20.0, 0.0, spinup=30*86400)
    assert average_method(t, m["q"], m["theta_si"], m["theta_se"]).U == pytest.approx(WALL.U, rel=1e-6)
    assert surface_temperature_method(t, m["theta_i"], m["theta_si"], m["theta_e"]).U \
        == pytest.approx(WALL.U, rel=1e-6)


def test_daily_cycle_averages_out():
    # a sinusoidal day: over whole days the stored heat cancels, U within 1 %
    t = np.arange(0, 10*86400 + 1, 600.0)
    m = synthetic_measurement(WALL, t, 20.0, 2 + 5*np.sin(2*np.pi*t/86400), spinup=20*86400)
    r = average_method(t, m["q"], m["theta_si"], m["theta_se"])
    assert r.U == pytest.approx(WALL.U, rel=0.01)
    assert r.valid


def test_sensor_offset_biases_the_surface_method():
    # 0.3 K too warm at the inner surface: U drops by 0.3/(R_si U dT) of its value
    t = np.arange(0, 4*86400 + 1, 900.0)
    m = synthetic_measurement(WALL, t, 20.0, 0.0, spinup=30*86400, offset_si=0.3)
    U = surface_temperature_method(t, m["theta_i"], m["theta_si"], m["theta_e"]).U
    assert U == pytest.approx(WALL.U - 0.3/(0.13*20.0), rel=1e-6)


def test_read_german_logger_file():
    text = ("Zeit;Innen;Außen;Wand\n"
            "21.12.2026 05:00;20,5;-3,2;17,9\n"
            "21.12.2026 05:10;20,4;-3,4;\n")
    d = read_logger(text)
    assert d["t"].tolist() == [0.0, 600.0]
    assert d["Außen"].tolist() == [-3.2, -3.4]
    assert np.isnan(d["Wand"][1])


def test_logger_round_trip():
    t = np.arange(0, 3*3600 + 1, 600.0)
    data = {"time": np.datetime64("2026-01-01T00:00") + t.astype("int64").astype("timedelta64[s]"),
            "a": np.linspace(-5, 5, t.size), "b": np.linspace(20, 21, t.size)}
    buf = io.StringIO()
    write_logger(buf, data, ["a", "b"])
    back = read_logger(buf.getvalue())
    assert back["t"] == pytest.approx(t)
    assert back["a"] == pytest.approx(data["a"], abs=1e-3)
