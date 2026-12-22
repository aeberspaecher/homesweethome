"""Users' logger files: reading, hourly means, U-value of a wall and model of the house."""

import json

import numpy as np
import pytest

from homesweethome import browser
from homesweethome.building import example
from homesweethome.field_data import describe_files, example_files, hourly, house_from_data, wall_from_data
from homesweethome.identification import RC2
from homesweethome.logger import Series, interval_means, meter_means, read_series

T0 = 1768086000.0                # 2026-01-10 23:00 UTC = 11 January 0:00 CET
CET0 = T0 + 3600


def stamp(t, form="%d.%m.%Y %H:%M"):
    return np.datetime64(int(t), "s").astype(object).strftime(form)


@pytest.mark.parametrize("text", ["11.01.2026 12:00", "11.01.26 12:00:00", "2026-01-11 12:00:00", "1768129200",
                                  "2026-01-11T11:00:00.000Z", "2026-01-11T12:00:00+01:00"])
def test_time_formats_agree(text):
    # noon of 11 January 2026 in Germany
    s, = read_series(f"Zeit;Temperatur\n{text};20,5\n12.01.2026 12:00;20,6")
    assert s.t[0] == CET0 + 12*3600
    assert s.v[0] == 20.5


def test_us_dates_and_half_days():
    s, = read_series("Time,Indoor (C)\n1/11/2026 1:00 PM,20.5\n1/13/2026 12:30 AM,20.7")
    assert s.t.tolist() == [CET0 + 13*3600, CET0 + 2*86400 + 1800]


def test_home_assistant_export_is_split_by_entity():
    text = ("entity_id,state,last_changed\n"
            "sensor.wohnzimmer_temperature,20.5,2026-01-11T11:00:00.000Z\n"
            "sensor.wohnzimmer_temperature,unavailable,2026-01-11T11:30:00.000Z\n"
            "sensor.wohnzimmer_temperature,21.0,2026-01-11T12:00:00.000Z\n"
            "sensor.outdoor_temperature,-1.5,2026-01-11T11:00:00.000Z\n"
            "sensor.outdoor_temperature,-1.0,2026-01-11T13:00:00.000Z\n")
    a, b = read_series(text)
    assert (a.role, a.v.tolist(), a.t[0]) == ("theta_i", [20.5, 21.0], CET0 + 12*3600)
    assert (b.role, b.v.tolist()) == ("theta_e", [-1.5, -1.0])


def test_dwd_station_file():
    text = ("STATIONS_ID;MESS_DATUM;QN_9;TT_TU;RF_TU;eor\n"
            "       4931;2026011100;    3;  -2.1;  85.0;eor\n"
            "       4931;2026011101;    3;  -999;  85.0;eor\n"
            "       4931;2026011102;    3;  -2.5;  86.0;eor\n")
    s = {x.name: x for x in read_series(text)}
    assert s["TT_TU"].role == "theta_e" and s["RF_TU"].role == ""
    assert s["TT_TU"].v.tolist() == [-2.1, -2.5]
    assert s["TT_TU"].t[0] == CET0 + 3600          # UTC
    sun = read_series("MESS_DATUM;FG_LBERG;MESS_DATUM_WOZ\n2026011110:23;36,0;2026011111:00\n2026011111:23;72,0;2026011112:00")
    assert [(x.role, x.unit) for x in sun] == [("sun", "J/cm2")]


def test_errors_are_said_in_german():
    for text, word in (("", "keine Messwerte"), ("a;b\n1;2\n3;4", "Datum"), ("Zeit;x\n11.01.2026 12:00;ja\n12.01.2026 12:00;nein", "Zahlen")):
        with pytest.raises(ValueError, match=word):
            read_series(text)


def test_interval_means_by_hand():
    # 0 -> 4 in two hours: means 1 and 3; the mean of a held value is the value
    t = np.array([0.0, 7200.0])
    edges = np.array([0.0, 3600.0, 7200.0])
    assert interval_means(Series("x", t, np.array([0.0, 4.0])), edges).tolist() == [1.0, 3.0]
    # sensor reporting changes only: 0 W until 5 h, then 6000 W
    s = Series("p", np.array([0, 1, 2, 3, 5*3600 - 0.0, 5*3600 + 1, 6*3600]), np.array([0, 0, 0, 0, 6000.0, 6000, 6000]))
    m = interval_means(s, np.arange(7)*3600.0, hold=True)
    assert np.allclose(m, [0, 0, 0, 0, 0, 6000])


def test_gap_is_left_out():
    t = np.r_[np.arange(0, 11), np.arange(20, 31)]*3600.0
    m = interval_means(Series("x", t, np.ones(22)), np.arange(31)*3600.0)
    assert np.isnan(m[10:20]).all() and np.isfinite(m[:10]).all() and np.isfinite(m[20:]).all()


def test_meter_in_whole_steps_and_reset():
    # 1 kWh in four hours is 0.25 kWh in each, and the meter restarts at zero
    t = np.arange(9)*3600.0
    m = meter_means(Series("z", t, np.array([5.0, 5, 5, 5, 6, 0, 0, 0, 1])), np.arange(9)*3600.0)
    assert np.allclose(m*3600, 0.25)


@pytest.mark.parametrize("plate", [True, False])
def test_wall_of_the_example_house(plate):
    b = example("einfamilienhaus_1965")
    files = example_files(b, "wall", plate=plate)["files"]
    columns = describe_files(files)["columns"]
    r = wall_from_data(b, files, columns, wall="aussenwand")
    assert r["method"] == ("plate" if plate else "thermometer")
    assert r["U"] == pytest.approx(r["U_file"], rel=0.05)
    assert r["U_low"] < r["U_file"] < r["U_high"]
    assert r["days"] == 14 and all(r["checks"].values())


def test_steady_wall_by_hand():
    # 10 K across the surfaces and -20 W/m^2 (plate turned): U = 1/(0.13 + 0.5 + 0.04); the design heat load
    # changes by area x (U - U_file) x 32 K
    b = example("einfamilienhaus_1965")
    text = "Zeit;q;theta_si;theta_se\n" + "\n".join(f"{stamp(CET0 + 3600*k)};-20;15;5" for k in range(97))
    files = [{"name": "a.csv", "text": text}]
    r = wall_from_data(b, files, describe_files(files)["columns"], wall="aussenwand")
    assert r["turned"] and r["U"] == pytest.approx(1/0.67, abs=1e-3)
    assert r["phi_measured"] - r["phi_file"] == pytest.approx(r["area"]*(1/0.67 - r["U_file"])*32, rel=0.05)


def test_wall_needs_the_right_columns():
    b = example("einfamilienhaus_1965")
    files = example_files(b, "wall")["files"]
    columns = [c for c in describe_files(files)["columns"] if c["role"] in ("theta_i", "theta_si")]
    with pytest.raises(ValueError, match="drei Temperaturen"):
        wall_from_data(b, files, columns)


def test_house_of_the_example():
    b = example("einfamilienhaus_1965")
    files = example_files(b, "house")["files"]
    r = house_from_data(b, files, describe_files(files)["columns"])
    assert r["H"] == pytest.approx(r["H_file"], rel=0.05)
    assert r["H_low"] <= r["H"] <= r["H_high"]
    assert r["rmse"] < 0.5 and r["rmse_test"] < 0.6


def known_house(days=14):
    """Hourly course of a known RC model, with the state at the end of each hour."""
    k = np.arange(24*days)
    te = 2 + 4*np.sin(2*np.pi*(k - 9)/24) + 4*np.sin(2*np.pi*k/(24*5))
    ph = np.where((k % 24 >= 6) & (k % 24 < 22), 9000.0, 1500.0)
    true = RC2(H_ie=120, H_im=1500, H_me=280, C_i=4e6, C_m=6e7, phi_0=400.0)
    return true, te, ph, true.simulate(te, ph, theta0=18.0)[0]


def test_house_from_files_of_separate_devices():
    # indoor from a smart home in UTC, outdoor from a logger every hour, heat from a meter in steps of 1 kWh
    true, te, ph, ti = known_house()
    n = len(te)
    utc = [stamp(T0 + 3600*(k + 1), "%Y-%m-%dT%H:%M:%S.000Z") for k in range(n)]
    files = [{"name": "ha.csv", "text": "entity_id,state,last_changed\n" + "\n".join(f"sensor.raum_temperatur,{v:.2f},{s}" for v, s in zip(ti, utc, strict=True))},
             {"name": "aussen.csv", "text": "Zeit;Außen\n" + "\n".join(f"{stamp(CET0 + 3600*k + 1800)};{v:.2f}".replace(".", ",").replace(",", ".", 2) for k, v in enumerate(te))},
             {"name": "zaehler.csv", "text": "Zeit;Wärmemenge kWh\n" + "\n".join(f"{stamp(CET0 + 3600*k)};{int(v)}" for k, v in enumerate(12000 + np.r_[0, np.cumsum(ph)/1000]))}]
    d = describe_files(files)
    assert [(c["role"], c["unit"]) for c in d["columns"]] == [("theta_i", ""), ("theta_e", ""), ("power", "kWh_meter")]
    h = hourly(files, d["columns"])
    assert h["power"].mean() == pytest.approx(ph.mean(), rel=0.02)
    r = house_from_data(example("einfamilienhaus_1965"), files, d["columns"])
    assert r["H"] == pytest.approx(true.H, rel=0.05)
    assert r["tau"] == pytest.approx(true.time_constants[0], rel=0.15)


def test_hot_water_is_subtracted():
    true, te, ph, ti = known_house()
    rows = "\n".join(f"{stamp(CET0 + 3600*(k + 1))};{a:.3f};{b:.3f};{c + 500:.0f}" for k, (a, b, c) in enumerate(zip(ti, te, ph, strict=True)))
    files = [{"name": "a.csv", "text": "Zeit;Raum;Außen;Heizleistung [W]\n" + rows}]
    r = house_from_data(example("einfamilienhaus_1965"), files, describe_files(files)["columns"], hot_water=12.0)
    assert r["H"] == pytest.approx(true.H, rel=0.02)
    assert r["phi_0"] == pytest.approx(400, abs=100)


def test_page_entry_points():
    b = json.dumps({"rooms": []})
    assert "error" in json.loads(browser.logger_columns(json.dumps([{"name": "x", "text": "a"}])))
    assert "error" in json.loads(browser.tool("wall_from_data", b, json.dumps({"files": [], "columns": []})))
