"""Tests of homesweethome.embodied against hand calculations."""

import pytest

from homesweethome import embodied
from homesweethome.materials import default_db


def test_layer_emission_by_hand():
    db = default_db()
    # 16 cm mineral wool, 30 kg/m3: 4.8 kg/m2 at 1233 kg/t
    assert embodied.layer_emission(db["mineralwolle_035"], 0.16, 10.0) == pytest.approx(1233*0.0048*10)
    assert embodied.layer_emission(db["eps_035"], 0.1, gwp=1000.0) == pytest.approx(2.0)


def test_carbon_payback_by_hand():
    # U 1.4 -> 0.2 on gas: 1.2*93/0.9*0.24 = 30.4 kg/a
    assert embodied.carbon_payback(30.4, 1.4, 0.2) == pytest.approx(30.4/(1.2*93/0.9*0.24))
    assert embodied.carbon_payback(10.0, 0.5, 0.5) == float("inf")
