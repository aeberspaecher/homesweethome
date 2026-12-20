"""Tests of homesweethome.dhw against hand calculations."""

import numpy as np
import pytest

from homesweethome import dhw


def test_draw_energy_and_mixing():
    assert dhw.draw_energy(100, 60, 10) == pytest.approx(1.163*100*50/1000)
    # 40 l at 40 degC from 60 degC hot water and 10 degC cold water: 24 l hot
    assert dhw.mixed_volume(40, 40, 60, 10) == pytest.approx(24.0)


def test_storage_loss_scales_with_difference():
    assert dhw.storage_loss(90, 65, 20) == pytest.approx(90)
    assert dhw.storage_loss(90, 50, 20) == pytest.approx(60)


def test_gmodg_insulation_table():
    assert dhw.gmodg_insulation(0.016) == 0.020
    assert dhw.gmodg_insulation(0.028) == 0.030
    assert dhw.gmodg_insulation(0.050) == pytest.approx(0.050)
    assert dhw.gmodg_insulation(0.150) == pytest.approx(0.100)


def test_pipe_loss_hand_calculation():
    # 18 mm pipe, 20 mm insulation lambda 0.035, 55 degC water, 20 degC air
    D = 0.058
    R = np.log(D/0.018)/(2*np.pi*0.035) + 1/(8*np.pi*D)
    assert dhw.pipe_loss(0.018, 0.020, 55, 20) == pytest.approx(35/R)
    bare = dhw.pipe_loss(0.018, 0.0, 55, 20)
    assert bare == pytest.approx(35*8*np.pi*0.018)
    assert bare > 2*dhw.pipe_loss(0.018, 0.020, 55, 20)


def test_pipe_volume_and_hygiene():
    assert dhw.pipe_volume(0.016, 10) == pytest.approx(np.pi/4*0.016**2*10*1000)
    h = dhw.hygiene_check(58, 52, storage_volume=300, pipe_litres=2.0)
    assert not h["large"] and not h["storage_ok"] and not h["return_ok"]
    assert dhw.hygiene_check(60, 55, storage_volume=500)["large"]


def test_pipe_heat_capacity():
    c = dhw.pipe_heat_capacity(0.016, 0.018, 1.0)
    assert c == pytest.approx(np.pi/4*0.016**2*4.18e6 + np.pi/4*(0.018**2 - 0.016**2)*3.45e6)
