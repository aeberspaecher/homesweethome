"""Still air between joists: small air voids of DIN EN ISO 6946, annex D."""

import math

import pytest

from homesweethome.assembly import AIR, Layer, air_layer_resistance, air_void_resistance
from homesweethome.building import construction
from homesweethome.materials import default_db


def test_void_by_hand():
    # d = 0.18 m, b = 0.62 m, heat flow up: h_a = 1.95, E = 1/(2/0.9 - 1) = 0.8182,
    # bracket (1 + sqrt(1 + 0.2903^2) - 0.2903)/2 = 0.8755, E h_ro bracket = 3.653
    E = 1/(2/0.9 - 1)
    r = 0.18/0.62
    hand = 1/(1.95 + E*5.1*(1 + math.sqrt(1 + r*r) - r)/2)
    assert hand == pytest.approx(0.1785, abs=5e-4)
    assert air_void_resistance(0.18, 0.62, "up") == pytest.approx(hand)
    # a narrow void radiates less than a wide layer: larger resistance than Table 8
    assert air_void_resistance(0.18, 0.62, "up") > air_layer_resistance(0.18, "up")


def test_wide_void_is_table_8():
    # for b >> d the formula gives the values of Table 8 (rounded there)
    for d, hf, table in [(0.1, "horizontal", 0.18), (0.3, "down", 0.23), (0.05, "up", 0.16)]:
        assert air_void_resistance(d, 1000.0, hf) == pytest.approx(table, abs=0.006)
    # an air layer wider than ten times its thickness keeps Table 8
    assert air_layer_resistance(0.02, "up", width=0.62) == air_layer_resistance(0.02, "up")


def test_joists_with_air():
    db = default_db()
    layer = Layer.framed(0.18, db["nadelholz"], None, 0.08, 0.70)
    assert layer.parts[1][0] is AIR and layer.is_air_part(1) and not layer.is_air_part(0)
    R_void = air_void_resistance(0.18, 0.62, "up")
    assert layer.resistance("up", part=1) == pytest.approx(R_void)
    assert layer.part_lambda(1, "up") == pytest.approx(0.18/R_void)
    # the section through the bay is a homogeneous air void
    sec = layer.section_layer(1)
    assert sec.is_air and sec.resistance("up") == pytest.approx(R_void)
    # lower limit: area-weighted conductivity with lambda_air = d/R_g
    f = 0.08/0.70
    lam = f*db["nadelholz"].lambda_ + (1 - f)*0.18/R_void
    assert layer.lower_limit_resistance("up") == pytest.approx(0.18/lam)


def test_yaml_without_infill():
    c = construction("decke", {"heat_flow": "up", "layers": [
        ["gipskarton", 0.0125], {"d": 0.18, "frame": "nadelholz", "frame_width": 0.08, "spacing": 0.70},
        ["nadelholz", 0.024]]})
    c2 = construction("decke", {"heat_flow": "up", "layers": [
        ["gipskarton", 0.0125], {"d": 0.18, "frame": "nadelholz", "infill": "luft",
                                 "frame_width": 0.08, "spacing": 0.70}, ["nadelholz", 0.024]]})
    assert c.U == pytest.approx(c2.U)
    # roughly 1.6 W/(m^2 K): air between the joists insulates little
    assert 1.2 < c.U < 2.0
