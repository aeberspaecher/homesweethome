"""Tests for the second round of small levers: crack flow, boiler, installation, schedules."""

import numpy as np
import pytest

from homesweethome.airtightness import air_density, crack_flow, leak_heat_loss, slot_flow, stack_pressure
from homesweethome.constants import (CRACK_ZETA, FLUE_GAS_CP, METHANE_HI, MU_AIR, WATER_EVAPORATION)
from homesweethome.hvac import Emitter
from homesweethome.hvac.boiler import boiler_efficiency, condensing_efficiency, flue_dew_point, flue_gas
from homesweethome.hvac.system import emitter_from_dict
from homesweethome.identification import RC2


def test_crack_flow_narrow_is_laminar():
    q, q0 = crack_flow(0.0003, 3.0, 2.0, 0.05), slot_flow(0.0003, 3.0, 2.0, 0.05)
    assert q == pytest.approx(q0, rel=1e-3)


def test_crack_flow_solves_quadratic_law():
    w, L, d, dp = 0.004, 3.6, 0.03, 3.0
    Q = float(crack_flow(w, dp, L, d))/3600.0
    a = 12*MU_AIR*d/(w**3*L)
    b = CRACK_ZETA*air_density(20.0)/(2*(w*L)**2)
    assert a*Q + b*Q**2 == pytest.approx(dp, rel=1e-9)
    assert Q*3600.0 < float(slot_flow(w, dp, L, d))


def test_leak_heat_loss_constant_conditions():
    te = np.full(100, -5.0)
    r = leak_heat_loss(0.002, 3.6, 0.03, 2.5, te, theta_i=20.0, phi_i=0.5)
    q = float(crack_flow(0.002, stack_pressure(2.5, 20.0, -5.0), 3.6, 0.03))
    assert r["flow"] == pytest.approx(q)
    assert r["heat"] == pytest.approx(0.34*q*25.0*100/1000.0)
    assert r["hours"] == 100
    # warm hours count for nothing
    assert leak_heat_loss(0.002, 3.6, 0.03, 2.5, np.full(10, 16.0))["heat"] == 0.0


def test_flue_gas_and_dew_point():
    g = flue_gas(1.0)
    assert g["O2"] == 0.0 and g["N2"] == pytest.approx(7.52)
    # more air, drier flue gas
    assert flue_dew_point(1.5) < flue_dew_point(1.2) < 60.0


def test_boiler_without_condensation_hand_calculation():
    g = flue_gas(1.3)
    cp = sum(g[k]*FLUE_GAS_CP[k] for k in g)
    assert condensing_efficiency(80.0, 1.3) == pytest.approx(1 - cp*60.0/METHANE_HI)


def test_boiler_at_air_temperature_gains_condensed_water():
    g = flue_gas(1.3)
    eta = condensing_efficiency(20.0, 1.3, theta_air=20.0)
    dry = g["CO2"] + g["O2"] + g["N2"]
    from homesweethome.moisture import saturation_pressure
    ps = saturation_pressure(20.0)
    vapour = dry*ps/(101325.0 - ps)
    assert eta == pytest.approx(1 + (2 - vapour)*WATER_EVAPORATION/METHANE_HI)
    assert eta < 1.11


def test_boiler_efficiency_falls_with_return():
    eta = boiler_efficiency([30, 40, 50, 60])
    assert np.all(np.diff(eta) < 0)


def test_installation_factor():
    e = Emitter.radiator(2000.0)
    assert e.installed("moebel_vor_nische").phi_n == pytest.approx(1700.0)
    assert e.installed(0.8).output(55, 45) == pytest.approx(0.8*e.output(55, 45))
    d = emitter_from_dict({"phi_n": 2000.0, "installation": "nische_anstossend"})
    assert d.phi_n == pytest.approx(1000.0)
    with pytest.raises(ValueError):
        e.installed("unbekannt")


def test_schedule_equals_shifted_set_point():
    from homesweethome.building import example
    from homesweethome.climate import synthetic_year
    from homesweethome.simulation import simulate
    b = example("einfamilienhaus_1965")
    c = synthetic_year(latitude=51, longitude=10)
    r1 = simulate(b, c, schedule=np.full(len(c.theta_e), -1.0))
    r2 = simulate(b, c, theta_heat={r.name: r.theta - 1.0 for r in b.rooms})
    assert r1.Q_h == pytest.approx(r2.Q_h, rel=1e-9)


def test_rc2_heating_steady_state():
    m = RC2(H_ie=60.0, H_im=500.0, H_me=150.0, C_i=2e6, C_m=4e7, phi_0=300.0)
    P, T = m.heating(np.full(2000, 0.0), 20.0, warmup=2000)
    assert P[-1] == pytest.approx(m.steady_power(20.0, 0.0), rel=1e-4)
    assert T[-1] == pytest.approx(20.0)
    # a setback saves heat
    sp = np.where(np.arange(2000) % 24 < 6, 16.0, 20.0)
    P2, _ = m.heating(np.full(2000, 0.0), sp, warmup=2000)
    assert P2.sum() < P.sum()
