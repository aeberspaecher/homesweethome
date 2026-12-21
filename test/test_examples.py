"""The example buildings load, are consistent and match hand calculations."""
import pytest

from homesweethome.building import example


def test_siedlungshaus_outside_wall_by_hand():
    # R_si + plaster + 38 cm solid brick + render + R_se, lambda from materials.csv
    R = 0.13 + 0.015/0.87 + 0.38/0.81 + 0.02/1.0 + 0.04
    b = example("siedlungshaus_1928")
    assert b.constructions["aussenwand"].U == pytest.approx(1/R, rel=1e-6)


def test_siedlungshaus_is_consistent():
    b = example("siedlungshaus_1928")
    assert b.check() == []
    # 4 + 4 rooms of 18 + 16 + 12 + 10 m^2, two attic rooms of 28 m^2
    assert b.heated_area == pytest.approx(2*56.0 + 2*28.0)


def test_siedlungshaus_fill_lies_between_the_bounds():
    # framed layer of beams and slag: the ISO 6946 value lies between the bounds
    a = example("siedlungshaus_1928").constructions["kellerdecke"].assembly
    assert 1/a.R_upper <= a.U <= 1/a.R_lower
