"""Tests of homesweethome.airtightness against hand calculations."""

import numpy as np
import pytest

from homesweethome import airtightness as at


def test_fit_recovers_power_law():
    dp = np.array([10, 20, 30, 40, 50, 60, 70.0])
    r = at.fit_blower_door(dp, 120*dp**0.62, volume=300, envelope_area=350)
    assert r.C == pytest.approx(120) and r.n == pytest.approx(0.62)
    assert r.Q50 == pytest.approx(120*50**0.62)
    assert r.n50 == pytest.approx(120*50**0.62/300)
    assert r.q50 == pytest.approx(120*50**0.62/350)


def test_gmodg_limits():
    ok = at.BlowerDoorResult(C=900/50**0.65, n=0.65, volume=400)     # n50 = 2.25
    assert ok.n50 == pytest.approx(2.25)
    assert ok.passes() and not ok.passes(ventilation=True)
    big = at.BlowerDoorResult(C=8000/50**0.65, n=0.65, volume=2000, envelope_area=2000)
    assert big.q50 == pytest.approx(4.0) and big.passes() and not big.passes(True)


def test_stack_pressure_hand_calculation():
    # rho = p/(R T): 101325/(287.05*268.15) - 101325/(287.05*293.15)
    drho = 101325/287.05*(1/268.15 - 1/293.15)
    assert at.stack_pressure(5.0, 20.0, -5.0) == pytest.approx(9.81*5*drho)
    assert 5.5 < at.stack_pressure(5.0, 20.0, -5.0) < 6.0


def test_slot_flow_poiseuille_and_reynolds():
    q = at.slot_flow(1e-3, 5.0, length=1.0, depth=0.2)            # m^3/h
    assert q == pytest.approx(1e-9*5/(12*1.76e-5*0.2)*3600)
    v = q/3600/1e-3                                               # mean velocity, m/s
    assert v*1e-3/1.5e-5 < 100                                    # laminar


def test_condensate_and_diffusion():
    # no condensation when the cold side is above the dew point
    assert at.leak_condensate(1.0, 20.0, 0.5, 12.0) == 0.0
    g = at.leak_condensate(1.0, 20.0, 0.5, 0.0)
    assert 3.5 < g < 4.0                                          # 8.6 - 4.85 g/m^3
    d = at.diffusion_flux(2.0, 20.0, 0.5, 0.0)                    # g/(m^2 h)
    p_i = 0.5*2337.0
    assert d == pytest.approx(2e-10*(p_i - 610.5)/2.0*3.6e6, rel=0.01)


def test_infiltration_and_recovery():
    assert at.infiltration_air_change(3.0) == pytest.approx(0.21)
    assert at.effective_heat_recovery(0.8, 0.4, 0.0) == pytest.approx(0.8)
    assert at.effective_heat_recovery(0.8, 0.4, 0.4) == pytest.approx(0.4)
