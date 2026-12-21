"""Material colours: every material its own colour, distinct within a drawing."""
import numpy as np

from homesweethome.materials import default_db
from homesweethome.plotting import (MATERIAL_COLOURS, MIN_COLOUR_DISTANCE, _lab, _colour,
                                    distinct_colours)


def test_lab_of_white_and_black():
    # CIE L*a*b* of the reference white and of black, by definition
    assert np.allclose(_lab("#FFFFFF"), [100.0, 0.0, 0.0], atol=0.05)
    assert np.allclose(_lab("#000000"), [0.0, 0.0, 0.0], atol=0.05)


def test_every_material_has_a_colour_of_its_own():
    db = default_db()
    keys = [m.key for m in db]
    assert set(keys) <= set(MATERIAL_COLOURS)
    assert len({_colour(db[k]) for k in keys}) == len(keys)


def test_distinct_colours_separates_equal_colours():
    out = distinct_colours([("a", "#F6E58D"), ("b", "#F6E58D"), ("c", "#F6E58D"), ("a", "#000000")])
    assert out["a"] == "#F6E58D"                       # first one keeps its colour
    labs = [_lab(out[n]) for n in "abc"]
    for i in range(3):
        for j in range(i):
            assert np.linalg.norm(labs[i] - labs[j]) >= MIN_COLOUR_DISTANCE


def test_distinct_colours_keeps_colours_that_are_far_apart():
    out = distinct_colours([("Ziegel", "#C8694A"), ("Dämmung", "#F6E58D")])
    assert out == {"Ziegel": "#C8694A", "Dämmung": "#F6E58D"}
