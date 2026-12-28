"""Heated floors from their build-up (homesweethome.hvac.floor) against finite elements and tables of makers."""

import pytest

from homesweethome.building import from_dict
from homesweethome.constants import EMITTER_LAG, FLOOR_SYSTEMS, H_FLOOR_HEATED
from homesweethome.emission import Emission
from homesweethome.fem2d import Boundary, Geometry, Rect
from homesweethome.heating_form import write_form
from homesweethome.hvac.emitters import Emitter
from homesweethome.hvac.floor import LAMBDA_INSULATION, FloorBuildup
from homesweethome.hvac.system import balance, emitter_from_dict
from homesweethome.simulation import BuildingModel


def fem(b, q_up=50.0):
    """Excess of a square pipe (same circumference, no wall) over room and cellar at 0 degC for the output q_up, K."""
    s = FLOOR_SYSTEMS[b.system]
    D = s["pipe"][0]
    a, w = 0.785398*D/2, b.spacing/2
    top = b.cover + D/2
    (_, d, lam_c, _), lam = b.layers_above()[0], s["lambda"]
    rects = [Rect(a, -a, w, a, "s", lam), Rect(0, a, w, top, "s", lam), Rect(0, -D/2, w, -a, "s", lam),
             Rect(0, top, w, top + d, "c", lam_c), Rect(0, -D/2 - b.insulation, w, -D/2, "i", LAMBDA_INSULATION)]
    pipe = [Boundary("p1", (0, a), (a, a), 1.0, 0), Boundary("p2", (a, -a), (a, a), 1.0, 0), Boundary("p3", (0, -a), (a, -a), 1.0, 0)]
    f = Geometry(rects, pipe + [Boundary("up", (0, top + d), (w, top + d), 0.0, 1/H_FLOOR_HEATED),
                                Boundary("down", (0, -D/2 - b.insulation), (w, -D/2 - b.insulation), 0.0, 0.17)]).solve(h=0.002)
    return q_up*w/-f.flow("up")


@pytest.mark.parametrize("spacing", [0.10, 0.20, 0.30])
@pytest.mark.parametrize("covering", ["fliesen", "teppich"])
def test_series_against_finite_elements(spacing, covering):
    b = FloorBuildup(spacing=spacing, covering=covering)
    # the finite elements have neither the wall of the pipe nor the surface law of the norm
    D, wall, lam_p = FLOOR_SYSTEMS["nass"]["pipe"]
    from math import log, pi
    R_wall = spacing*log(D/(D - 2*wall))/(2*pi*lam_p)
    ours = 50*(b.R_up + (b.R_pipe - R_wall)*(1 + b.R_up/b.R_down))
    assert ours == pytest.approx(fem(b), rel=0.02)


#: VOGEL&NOOT Floortec, pipe 16 x 2, 45 mm of screed above, 20 K excess: W/m^2 for spacings of 10, 15, 20, 25, 30 cm.
TABLE = {0.0: (130, 112, 97, 84, 73), 0.05: (95, 84, 75, 66, 59), 0.10: (75, 68, 61, 55, 50), 0.15: (62, 57, 52, 48, 44)}


def test_wet_system_against_the_tables_of_a_maker():
    for R, row in TABLE.items():
        for T, q in zip((0.10, 0.15, 0.20, 0.25, 0.30), row, strict=True):
            b = FloorBuildup(spacing=T, covering=R)
            assert b.excess(q) == pytest.approx(20.0, rel=0.08), (R, T)


def test_thin_and_dry_system_against_makers():
    # Uponor Minitec: spacing, W/m^2, excess in K
    for T, q, dT in ((0.05, 94.4, 11.59), (0.10, 82.6, 12.33), (0.15, 71.8, 12.91)):
        assert FloorBuildup("duennschicht", T, 0.0).excess(q) == pytest.approx(dT, rel=0.12)
    # Foerdetherm TBE 30-16: aluminium sheets below 2 x 12.5 mm of gypsum fibre board, 15 K
    for T, q in ((0.125, 71.0), (0.25, 55.0)):
        assert FloorBuildup("trocken", T, 0.0).excess(q) == pytest.approx(15.0, rel=0.15)


def test_time_constant_by_hand():
    b = FloorBuildup(covering="ohne")
    # 53 mm of screed above the axis of the pipe, 8 mm and the water below it
    R = 1/10.8 + 0.053/1.4
    C = 2.0e6*0.053*(1/10.8 + 0.5*0.053/1.4) + 2.0e6*0.008*R + 4186*998*3.1416*0.006**2/0.15*R
    assert b.lag == pytest.approx(C/3600, rel=0.01)
    assert b.lag == pytest.approx(EMITTER_LAG["fussbodenheizung"], abs=1.0)
    assert FloorBuildup("trocken", covering="ohne").lag < 0.6*b.lag


def test_emitter_follows_the_build_up():
    b = FloorBuildup(covering="parkett", spacing=0.10)
    e = Emitter.heated_surface(12.0, b)
    assert e.area == 12.0 and e.spacing == 0.10 and e.lag == b.lag
    for q in (25.0, 50.0, 80.0):
        T = 20.0 + b.excess(q)
        assert e.output(T, T, 20.0) == pytest.approx(12.0*q, rel=0.005)


def test_building_file():
    e = emitter_from_dict({"kind": "fussbodenheizung", "area": 10, "covering": "teppich"})
    assert e.buildup == FloorBuildup(covering="teppich")
    assert emitter_from_dict({"kind": "fussbodenheizung", "area": 10}).buildup is None
    for bad in ({"covering": "marmor"}, {"covering": "parkett", "q": 50}, {"system": "wand"}, {"spacing": 0.9, "covering": "ohne"},
                {"covering": -0.1}, {"screed": 0.5}, {"insulation": -1}):
        with pytest.raises(ValueError):
            emitter_from_dict({"kind": "fussbodenheizung", "area": 10, **bad})


def house(**floor):
    return {"name": "Box", "location": {"theta_e": -10.0, "theta_me": 10.0}, "n50": 1.0, "delta_U_tb": 0.0,
            "assemblies": {"wand": {"U": 0.4}, "boden": {"heat_flow": "down", "layers": [["zementestrich", 0.065], ["eps_040", 0.05], ["stahlbeton", 0.16]]}},
            "rooms": [{"name": "R", "floor": "EG", "area": 20.0, "height": 2.5, "theta": 20.0,
                       "emitters": [{"kind": "fussbodenheizung", "area": 20.0, **floor}],
                       "elements": [{"assembly": "wand", "area": 40.0, "to": "outside"},
                                    {"assembly": "boden", "area": 20.0, "to": "unheated", "b_u": 0.5, "tilt": 0}]}],
            "heating": {"circuits": [{"name": "Boden", "theta_v": 35, "theta_r": 30, "strands": [{"emitters": [["R", 5.0]]}]}]}}


def test_covering_reaches_balance_and_losses():
    rows = {c: balance(from_dict(house(covering=c))).rows[0] for c in ("fliesen", "teppich")}
    assert rows["teppich"].phi_max < 0.75*rows["fliesen"].phi_max
    down = {c: Emission(BuildingModel(from_dict(house(covering=c)))).down[0] for c in ("fliesen", "teppich")}
    # the plane of the pipes is warmer in proportion to the resistance above it
    b = {c: FloorBuildup(covering=c).R_up for c in down}
    assert down["teppich"]/down["fliesen"] == pytest.approx(b["teppich"]/b["fliesen"])


def test_form_names_an_unknown_covering_in_german():
    form = {"generator": "EG", "circuits": [{"name": "Boden", "theta_v": 35, "theta_r": 30, "strands": [{"name": "A", "rows": [
        {"room": "R", "length": 5.0, "d": 0.016, "spec": {"kind": "fussbodenheizung", "area": 20.0, "covering": "marmor"}}]}]}]}
    with pytest.raises(ValueError, match="Der Belag „marmor“ ist unbekannt"):
        write_form(house(), form)
    form["circuits"][0]["strands"][0]["rows"][0]["spec"].update(covering="parkett", system="trocken")
    assert from_dict(write_form(house(), form)).rooms[0].emitters[0].buildup == FloorBuildup("trocken", covering="parkett")
