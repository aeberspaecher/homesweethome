"""Heated walls and ceilings (hvac.floor, emission, building file, form) against finite elements, a maker and hand calculations."""

import copy
import json
from math import log, pi

import numpy as np
import pytest

from homesweethome.building import from_dict
from homesweethome.comfort import warm_ceiling_excess
from homesweethome.constants import PANEL_SYSTEMS, R_SI
from homesweethome.emission import Emission, panel_elements
from homesweethome.fem2d import Boundary, Geometry, Rect
from homesweethome.heating3d import heating_3d
from homesweethome.heating_form import write_form
from homesweethome.hvac.emitters import Emitter
from homesweethome.hvac.floor import LAMBDA_INSULATION, CeilingBuildup, FloorBuildup, WallBuildup
from homesweethome.hvac.system import balance, emitter_from_dict, floor_overload
from homesweethome.simulation import BuildingModel, simulate


def fem(b, q_up=50.0):
    """Excess of a square pipe (same circumference, no wall) over the rooms on both sides for the output q_up, K."""
    s = b._s
    D, w = s["pipe"][0], b.spacing/2
    a, top, lam = pi*D/8, b.cover + D/2, s["lambda"]
    back = s["old"] or (0.0, 1.0, 0.0)
    y1 = -D/2 - back[0]
    y2 = y1 - b.insulation
    rects = [Rect(a, -a, w, a, "s", lam), Rect(0, a, w, top, "s", lam), Rect(0, -D/2, w, -a, "s", lam), Rect(0, y2, w, y1, "i", LAMBDA_INSULATION)]
    if back[0]:
        rects.append(Rect(0, y1, w, -D/2, "m", back[1]))
    pipe = [Boundary("p1", (0, a), (a, a), 1.0, 0), Boundary("p2", (a, -a), (a, a), 1.0, 0), Boundary("p3", (0, -a), (a, -a), 1.0, 0)]
    f = Geometry(rects, pipe + [Boundary("up", (0, top), (w, top), 0.0, 1/b.h),
                                Boundary("down", (0, y2), (w, y2), 0.0, R_SI["down"])]).solve(h=0.0015)
    return q_up*w/-f.flow("up")


@pytest.mark.parametrize("cls", [WallBuildup, CeilingBuildup])
@pytest.mark.parametrize("system", ["putz", "putz_daemmung"])
@pytest.mark.parametrize("spacing", [0.10, 0.20])
def test_against_finite_elements(cls, system, spacing):
    b = cls(system, spacing)
    D, wall, lam_p = b._s["pipe"]
    R_wall = spacing*log(D/(D - 2*wall))/(2*pi*lam_p)
    ours = 50*(b.R_up + (b.R_pipe - R_wall)*(1 + b.R_up/b.R_down))
    assert ours == pytest.approx(fem(b), rel=0.04)


def test_plaster_ceiling_against_a_maker(monkeypatch):
    # Uponor Fix 9,9, 10 mm of plaster with 0.5 W/(m K) above the pipe, 10 K excess
    monkeypatch.setitem(PANEL_SYSTEMS, "fix", {**PANEL_SYSTEMS["putz"], "pipe": (0.0099, 0.0011, 0.35), "lambda": 0.5})
    for T, q in ((0.08, 44.0), (0.10, 41.9), (0.14, 37.8)):
        assert CeilingBuildup("fix", T).excess(q) == pytest.approx(10.0, rel=0.06)


def test_surface_law():
    # DIN EN 1264-5: 8.0 and 6.5 W/(m^2 K); wall 40 degC, ceiling 29 degC in a room of 20 degC
    assert WallBuildup().surface_excess(80.0) == pytest.approx(10.0)
    assert CeilingBuildup().surface_excess(65.0) == pytest.approx(10.0)
    assert Emitter.heated_surface(5, WallBuildup()).output_max == pytest.approx(160.0)
    assert Emitter.heated_surface(5, CeilingBuildup()).output_max == pytest.approx(58.5)
    assert Emitter.panel(22, 0.6, 1.0).output_max is None
    assert WallBuildup().lag < 0.5*FloorBuildup().lag
    # the warm ceiling fills half of what a very large room lets one see: excess and asymmetry are equal
    assert warm_ceiling_excess(1e4, 1e4, 2.5) == pytest.approx(5.0, rel=1e-3)


def house(*emitters, insulation=0.0, two_rooms=False):
    wall = [["kalkputz", 0.015], *([["calciumsilikat", insulation]] if insulation else []), ["vollziegel", 0.24], ["kalkzementputz", 0.02]]
    rooms = [{"name": "R", "floor": "EG", "area": 20.0, "height": 2.5, "theta": 20.0, "emitters": list(emitters),
              "elements": [{"assembly": "wand", "area": 25.0, "to": "outside"}, {"assembly": "innen", "area": 20.0, "to": "S"},
                           {"assembly": "dach", "area": 20.0, "to": "outside", "tilt": 0}]},
             {"name": "S", "floor": "EG", "area": 20.0, "height": 2.5, "theta": 20.0, "elements": [{"assembly": "wand", "area": 25.0, "to": "outside"}]}]
    names = [e["name"] for e in emitters]
    return {"name": "Box", "location": {"theta_e": -10.0, "theta_me": 10.0}, "n50": 1.0, "delta_U_tb": 0.0,
            "assemblies": {"wand": {"layers": wall}, "innen": {"outside": "unheated", "layers": [["kalkputz", 0.015], ["vollziegel", 0.115]]},
                           "dach": {"heat_flow": "up", "layers": [["gipskarton", 0.0125], ["steinwolle_040", 0.20]]}},
            "rooms": rooms, "heating": {"circuits": [{"name": "K", "theta_v": 38, "theta_r": 32, "strands": [{"emitters": [[n, 5.0] for n in names]}]}]}}


WALL = {"name": "Wand", "kind": "wandheizung", "area": 10.0}


def test_loss_through_the_outer_wall_by_hand():
    for d in (0.0, 0.06):
        b = from_dict(house(WALL, insulation=d))
        em, wall = Emission(BuildingModel(b)), b.rooms[0].elements[0]
        # from the plane of the pipes: 1/8.0 + 17 mm of plaster to the room, all but R_si and the inner plaster outwards
        up = 1/8.0 + 0.017/0.8
        out = 1/wall.U - 0.13 - 0.015/wall.construction.assembly.layers[0].material.lambda_
        assert em.down[0] == pytest.approx(up/out)
        assert em.down_lost[0] == em.down[0]
    assert em.down[0] < 0.12                    # 6 cm of calcium silicate


def test_partition_heats_the_neighbour_and_nothing_is_lost():
    m = BuildingModel(from_dict(house({**WALL, "assembly": "innen"})))
    em = Emission(m)
    assert [(x.construction.name, r) for x, r in panel_elements(m, 0, em.emitters["R"][0])] == [("innen", "S")]
    assert em.down[0] > 0.3 and em.down_lost[0] == 0
    assert em.E[m.ia[1], 0] >= em.down[0]
    with pytest.raises(ValueError, match="no wall of the assembly 'dach'"):
        Emission(BuildingModel(from_dict(house({**WALL, "assembly": "dach"}))))


def test_every_watt_arrives_somewhere():
    ceiling = {"name": "Decke", "kind": "deckenheizung", "area": 15.0}
    for es in ([WALL], [ceiling], [WALL, ceiling], [{"name": "Boden", "kind": "fussbodenheizung", "area": 15.0}, WALL]):
        em = Emission(BuildingModel(from_dict(house(*es))))
        assert em.E.sum(axis=0) + em.lost + em.down_lost == pytest.approx(1.0 + em.down)
    assert [e.construction.name for e, _ in panel_elements(BuildingModel(from_dict(house(ceiling))), 0, emitter_from_dict(ceiling))] == ["dach"]


def test_year_with_interior_insulation():
    # insulation behind the pipes saves what the wall would lose and what the pipes lose on top
    n = 24*14
    from homesweethome.climate import standard_year
    year = standard_year("mittel")
    Q = {}
    for d in (0.0, 0.06):
        r = simulate(BuildingModel(from_dict(house(WALL, insulation=d))), year, emission="file")
        assert np.all(r.phi_down[:n, 0] >= 0)
        Q[d] = r.Q_down/r.Q_heat
    assert Q[0.0] > 3*Q[0.06] > 0


def test_building_file():
    e = emitter_from_dict({"kind": "wandheizung", "area": 6, "system": "platte", "spacing": 0.05, "assembly": "aussenwand"})
    assert e.buildup == WallBuildup("platte", 0.05) and e.assembly == "aussenwand" and e.description == "6 m² Wandheizung"
    assert emitter_from_dict({"kind": "deckenheizung", "area": 6, "plaster": 0.015}).buildup == CeilingBuildup(screed=0.015)
    q = emitter_from_dict({"kind": "wandheizung", "area": 6, "q": 90, "theta_v": 45, "theta_r": 40})
    assert q.buildup is None and q.output(45, 40, 20) == pytest.approx(540.0)
    for bad in ({"screed": 0.02}, {"q": 50, "plaster": 0.02}, {"system": "nass"}, {"covering": "stuck"}):
        with pytest.raises(ValueError):
            emitter_from_dict({"kind": "wandheizung", "area": 6, **bad})


def test_balance_limit_and_drawing():
    b = from_dict(house({**WALL, "area": 1.0}))
    assert [n for n, _ in floor_overload(b)] == ["Wand"]
    assert balance(b).rows[0].emitter.kind == "wandheizung"
    data = house(WALL, {"name": "Decke", "kind": "deckenheizung", "area": 15.0})
    for r, x in zip(data["rooms"], (0.0, 5.2), strict=True):
        r["outline"] = [[x, 0], [x + 5, 0], [x + 5, 4], [x, 4]]
    scene = heating_3d(from_dict(data))
    assert json.dumps(scene)


def test_form():
    data = house(WALL)
    row = {"room": "R", "length": 5.0, "d": 0.016, "spec": {"kind": "wandheizung", "area": 10.0, "spacing": 0.10, "system": "putz_daemmung"}}
    form = {"generator": "EG", "circuits": [{"name": "W", "theta_v": 35, "theta_r": 30, "strands": [{"name": "A", "rows": [row]}]}]}
    assert from_dict(write_form(data, form)).rooms[0].emitters[0].buildup == WallBuildup("putz_daemmung")
    bad = copy.deepcopy(form)
    bad["circuits"][0]["strands"][0]["rows"][0]["spec"]["system"] = "nass"
    with pytest.raises(ValueError, match="Der Aufbau „nass“ ist unbekannt"):
        write_form(data, bad)
