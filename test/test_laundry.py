"""Drying laundry: measured drying test, water and heat balance, limits."""
from dataclasses import replace

import numpy as np
import pytest

from homesweethome import laundry as la
from homesweethome.building import example
from homesweethome.moisture import absolute_humidity, saturation_pressure

ROOM = la.DryingRoom(volume=40.0, H=70.0, capacity=950.0, surface=72.0, pane_area=2.5, pane_f=0.64,
                     open_area=1.0, open_height=1.1, air_change=0.4, spots={"Ecke": 0.55})


def test_glasgow_drying_test():
    # 88 % of the water within four hours and about 1 kg in the first two, at 21 degC and 47.5 %
    hall = replace(ROOM, volume=1e5, H=0.0, capacity=1e6, surface=1e4, pane_area=0.0, air_change=1.0)
    r = la.simulate(hall, 8, 21.0, 0.475, 21.0, loads=[(0, 2.25)], phi0=0.475, area=4.3*la.AREA_PER_KG)
    assert r.phi[-1] == pytest.approx(0.475, abs=0.002)
    assert 1 - r.laundry[239]/2.25 == pytest.approx(0.88, abs=0.02)
    assert 2.25 - r.laundry[119] == pytest.approx(1.0, abs=0.05)
    assert 1 - r.laundry[419]/2.25 > 0.98                     # "over a period of about seven hours"


def test_wet_cloth_is_a_wet_bulb():
    # without radiation: the psychrometer, 20 degC and 50 % give 13.8 degC (psychrometric tables)
    c = float(absolute_humidity(20.0, 0.5))
    t = la.wet_cloth_temperature(20.0, c)
    assert 13.8 < t < 16.0                                    # radiation warms it a little
    left = (la.H_CONVECTION + la.H_RADIATION)*(20.0 - t)
    assert left == pytest.approx(1000*la._L*la._BETA*(float(absolute_humidity(t, 1.0)) - c), rel=1e-6)
    assert la.wet_cloth_temperature(20.0, float(absolute_humidity(20.0, 1.0))) == pytest.approx(20.0)


def test_buffer_constants_follow_from_the_measured_inertia():
    C, tau = la.buffer_from_inertia()
    assert (la.BUFFER_CAPACITY, la.BUFFER_TIME) == pytest.approx((C, tau), rel=2e-3)


@pytest.mark.parametrize("kw", [{}, {"airing_wet": la.daily_hours(48, spells=[(h, 10) for h in range(0, 24, 2)])},
                                {"dehumidifier": la.Dehumidifier()}])
def test_water_balance_closes(kw):
    r = la.simulate(ROOM, 48, 0.0, 0.85, loads=[(0, 4.0)], source=0.04, phi0=0.6, **kw)
    before = 4.0 + 0.6*float(absolute_humidity(20.0, 1.0))*40 + 0.6*la.BUFFER_CAPACITY*40
    after = r.laundry[-1] + r.air[-1] + r.buffer[-1] + r.film[-1]
    assert before + r.released.sum() - r.vented.sum() - r.extracted.sum() == pytest.approx(after, abs=1e-9)
    assert min(r.laundry.min(), r.film.min(), r.phi.min()) >= 0


def test_steady_humidity_and_heat():
    # constant source: c = c_e + G/q; heater: H and ventilation times 20 K
    r = la.simulate(ROOM, 200, 0.0, 0.85, source=0.05)
    c = float(absolute_humidity(0.0, 0.85)) + 0.05/16.0
    assert r.air[-1]/40 == pytest.approx(c, rel=1e-3)
    assert r.heat[-1]*60 == pytest.approx((70.0 + 0.34*16.0)*20/1000, rel=1e-3)
    p = c*461.5*293.15
    assert r.spots["Ecke"][-1] == pytest.approx(p/saturation_pressure(11.0), rel=2e-3)


def test_drying_costs_the_heat_of_evaporation():
    # far beyond the drying all stores are back: the extra heat is L m plus nothing else
    run = [la.simulate(ROOM, 240, 0.0, 0.85, loads=w, phi0=0.27) for w in ([], [(0, 2.0)])]
    assert run[1].film.max() < 0.1
    assert run[1].heat_use() - run[0].heat_use() == pytest.approx(2.0*la._L, rel=0.03)


def test_dehumidifier_table():
    d = la.Dehumidifier()
    assert d.performance(20.0, 0.6) == pytest.approx((8.5/24, 216.0))
    rate, power = d.performance(26.7, 0.6)                    # in the sheet, but not in the table: 11.9 l, 239.6 W
    assert rate*24 == pytest.approx(11.9, rel=0.03) and power == pytest.approx(239.6, rel=0.05)


def test_window_flow_by_hand():
    # 1 m^2, 1.2 m high, 20 K, 2 m/s: 1800 sqrt(0.01 + 0.004 + 0.084) = 563
    assert la.window_flow(1.0, 1.2, 20.0, 0.0) == pytest.approx(1800*np.sqrt(0.098))


def test_order_of_the_three_ways():
    room = la.DryingRoom.from_building(example("einfamilienhaus_1965"), "Eltern")
    assert room.volume == 40.0 and room.air_change == pytest.approx(0.42)
    kw = dict(loads=[(0, 2.25)], phi0=0.4)
    air = la.daily_hours(48, spells=[(h, 10) for h in range(0, 15, 2)])
    shut, aired, dried = (la.simulate(room, 48, 0.0, 0.85, **kw, **k) for k in
                          ({}, {"airing_wet": air}, {"dehumidifier": la.Dehumidifier()}))
    assert dried.drying_time() < aired.drying_time() < shut.drying_time()
    assert aired.theta.min() < 15 < shut.theta.min()
    assert shut.extracted.sum() == 0 and dried.electricity.sum() > 0


def test_step_size_does_not_matter():
    a, b = (la.simulate(ROOM, 24, 0.0, 0.85, loads=[(0, 2.25)], dt=dt) for dt in (1/60, 1/240))
    assert a.drying_time() == pytest.approx(b.drying_time(), rel=0.01)
    assert a.phi.max() == pytest.approx(b.phi.max(), abs=0.005)


def test_hourly_climate_must_cover_the_run():
    with pytest.raises(ValueError):
        la.simulate(ROOM, 48, np.zeros(24), 0.8)
