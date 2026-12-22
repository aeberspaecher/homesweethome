"""Battens under plasterboard and the covering outside a ventilated cavity."""
import json

import matplotlib
import pytest

matplotlib.use("Agg")

from homesweethome.assembly import Assembly, Layer  # noqa: E402
from homesweethome.browser import assembly_report  # noqa: E402
from homesweethome.building import construction, example  # noqa: E402
from homesweethome.fem2d import framed_geometry  # noqa: E402
from homesweethome.hauslabor import _spec, constructions  # noqa: E402
from homesweethome.lattice import lattice  # noqa: E402
from homesweethome.materials import default_db  # noqa: E402

RAFTER = {"d": 0.20, "frame": "nadelholz", "infill": "mineralwolle_035", "frame_width": 0.08, "spacing": 0.70}
BATTEN = {"d": 0.03, "frame": "nadelholz", "frame_width": 0.05, "spacing": 0.40}
TILES = [{"d": 0.03, "frame": "nadelholz", "frame_width": 0.05, "spacing": 0.70},
         {"d": 0.03, "frame": "nadelholz", "frame_width": 0.05, "spacing": 0.34}, ["dachziegel", 0.015]]


def roof(*lining, **extra):
    return {"heat_flow": "up", "outside": "ventilated",
            "layers": [["gipskarton", 0.0125], *lining, ["dampfbremse_2", 0.0002], RAFTER], **extra}


def test_crossing_battens_by_hand():
    a = construction("dach", roof(BATTEN)).assembly
    R_air = 0.16                            # Table 8, upwards; the bay is wider than 10 d
    base = 0.10 + 0.0125/0.25 + 0.0002/0.20 + 0.10
    f, g = 0.05/0.40, 0.08/0.70
    batten, rafter = {f: 0.03/0.13, 1 - f: R_air}, {g: 0.20/0.13, 1 - g: 0.20/0.035}
    upper = 1/sum(p*q/(base + R1 + R2) for p, R1 in batten.items() for q, R2 in rafter.items())
    lower = (base + 0.03/(f*0.13 + (1 - f)*0.03/R_air) + 0.20/(g*0.13 + (1 - g)*0.035))
    assert len(a.sections()) == 4
    assert a.R_T == pytest.approx(0.5*(upper + lower))


def test_equal_framing_is_aligned_and_grid_overrides():
    same = {**RAFTER, "d": 0.04}
    aligned = construction("dach", roof(same)).assembly
    crossed = construction("dach", roof({**same, "grid": "B"})).assembly
    assert len(aligned.sections()) == 2 and len(crossed.sections()) == 4
    assert crossed.U < aligned.U            # the crossing layer covers the rafters
    # same wood fraction, other size: crosses, too
    assert len(construction("dach", roof({**BATTEN, "frame_width": 0.04, "spacing": 0.35})).assembly.sections()) == 4


@pytest.mark.parametrize("lining", [BATTEN, {**RAFTER, "d": 0.04, "grid": "B"}])
def test_spec_round_trip_keeps_grid_and_cladding(lining):
    c = construction("dach", roof(lining, cladding=TILES))
    back = construction("dach", json.loads(json.dumps(_spec(c))))
    assert back.U == pytest.approx(c.U, rel=1e-12)
    assert [l.grid for l in back.assembly.cladding] == [l.grid for l in c.assembly.cladding]
    assert len(back.assembly.cladding) == 3


def test_cladding_changes_no_number():
    bare, tiled = (json.loads(assembly_report(json.dumps(roof(BATTEN, **kw))))
                   for kw in ({}, {"cladding": TILES}))
    assert bare == tiled
    with pytest.raises(ValueError, match="ventilated"):
        Assembly([Layer(default_db()["vollziegel"], 0.24)], cladding=[Layer.air(0.04)])


def test_crossing_layers_have_no_plane_section():
    a = construction("dach", roof({**RAFTER, "d": 0.04, "grid": "B"})).assembly
    for f in (lattice, framed_geometry):
        with pytest.raises(ValueError, match="crossing"):
            f(a)


def test_report_explains_aligned_battens_of_another_fraction():
    spec = roof({**BATTEN, "grid": "A"})
    spec["layers"][-1] = {**RAFTER, "grid": "A"}
    assert "quer" in json.loads(assembly_report(json.dumps(spec)))["error"]


def test_example_roof_lists_its_tiles():
    c = {c["name"]: c for c in constructions(example("siedlungshaus_1928"))}["dachschraege"]
    assert [l["name"] for l in c["cladding"]] == ["Lattung 5/3, e = 34 cm", "Dachziegel (Ton)"]
    assert len(c["layers"]) == 3


def test_drawing_marks_the_covering_as_not_counted():
    from homesweethome.plotting import show_assembly
    fig = show_assembly(construction("dach", roof(BATTEN, cladding=TILES)).assembly)
    text = "\n".join(t.get_text() for t in fig.axes[0].texts)
    assert "5 bis 7 zählen nicht im U-Wert" in text
    assert text.count("quer, gedreht") == 2 and "belüftet" in text
