"""Tests of homesweethome.interior_insulation: wall with interior insulation over the years."""

import json

import numpy as np
import pytest

from homesweethome import interior_insulation as ii
from homesweethome.assembly import Assembly, Layer
from homesweethome.browser import tool
from homesweethome.building import example
from homesweethome.climate import standard_year
from homesweethome.hygrothermal import simulate
from homesweethome.materials import default_db
from homesweethome.planning import interior_run, quick_building

DB = default_db()
WALL = "beispiel_ziegel_24"


@pytest.fixture(scope="module")
def west():
    run = ii.LongRun(ii.example_wall(WALL), facade="putz_alt")
    for case in ("innen", "trocken"):
        run.advance(case)
        run.advance(case)
    return run


def test_u_values_by_hand():
    run = ii.LongRun(ii.example_wall(WALL), thickness=0.06)
    R = 0.13 + 0.015/0.51 + 0.24/0.81 + 0.02/1.0 + 0.04
    assert run.walls["heute"].U == pytest.approx(1/R)
    assert run.walls["innen"].U == pytest.approx(1/(R + 0.005/0.87 + 0.06/0.06))


def test_going_on_equals_one_run():
    # two halves joined by w0 and theta0 give the same as one run
    wall, ti, te = ii.example_wall(WALL), np.full(480, 20.0), 5 + 5*np.sin(np.arange(480)/24*2*np.pi)
    kw = dict(hygric=ii.hygric_data(wall, "putz_dicht")[0], dx=0.01, tolerance=1e-9)
    one = simulate(wall, ti, 0.5, te, 0.8, phi0=0.8, theta0=10.0, **kw)
    a = simulate(wall, ti[:240], 0.5, te[:240], 0.8, phi0=0.8, theta0=10.0, **kw)
    b = simulate(wall, ti[240:], 0.5, te[240:], 0.8, w0=a.w[-1], theta0=a.theta[-1], **kw)
    assert b.w[-1] == pytest.approx(one.w[-1], rel=1e-4)
    assert b.theta[-1] == pytest.approx(one.theta[-1], abs=1e-3)


def test_insulation_starts_on_the_settled_wall(west):
    assert west.settled and west.summary("heute")["trend"] == "gleich"
    old, new = west._runs["heute"][-1], west._runs["innen"][0]
    assert new.w[0][new.layer >= west.n_inner] == pytest.approx(old.w[-1])


def test_extrapolation_finds_the_steady_cycle(west):
    # further plain years without extrapolation stay where the wall has settled
    r, w = west._runs["heute"][-1], None
    for _ in range(3):
        w = simulate(west.walls["heute"], west._ti, west._fi, west._te, west._fe, hygric=west._hygric["heute"],
                     rain=west._rain, dx=[0.01, 0.01, 0.002], w0=r.w[-1], theta0=r.theta[-1], store_every=24, tolerance=1e-4)
        assert w.total_water()[-1] == pytest.approx(r.total_water()[-1], rel=0.03)


def test_rain_and_insulation_make_the_wall_wetter(west):
    s = {k: west.summary(k) for k in ii.CASES}
    assert s["innen"]["water_mean"] > s["heute"]["water_mean"] > s["trocken"]["water_mean"]
    assert s["innen"]["phi_max"] > s["trocken"]["phi_max"] > s["heute"]["phi_max"]
    assert s["trocken"]["trend"] == "trockener"
    # rain on the west wall as in the climate module
    assert west.driving_rain == pytest.approx(standard_year("mittel").driving_rain(270).sum())


def test_facades():
    wall = ii.example_wall(WALL)
    assert ii.default_facade(wall) == "putz_dicht"
    bare = ii.with_facade(wall, "sicht")
    assert bare.layers[-1].parts[0][0].key == "vollziegel" and ii.default_facade(bare) == "sicht"
    assert len(ii.with_facade(bare, "putz_alt").layers) == len(wall.layers)
    # w = 0.5 kg/(m^2 h^0.5) is 0.5/60 kg/(m^2 s^0.5)
    assert ii.hygric_data(wall, "putz_dicht")[0][2].A == pytest.approx(0.5/60)


def test_unknown_masonry_is_refused_and_perforated_brick_noted():
    with pytest.raises(ValueError, match="fehlen Feuchtewerte"):
        ii.LongRun(Assembly([Layer(DB["naturstein"], 0.4)]))
    _, notes = ii.hygric_data(Assembly([Layer(DB["hlz_1400"], 0.3), Layer(DB["kalkzementputz"], 0.02)]), "putz_dicht")
    assert len(notes) == 1 and "Vollziegel" in notes[0]


def test_house_wall_and_side():
    run = interior_run(example("siedlungshaus_1928"))
    assert run.orientation == "W" and run.walls["heute"].thickness == pytest.approx(0.415)


def test_tool_year_by_year():
    text = json.dumps(quick_building({"year": 1930, "length": 10.0, "width": 9.0}))
    assert "Schichten nicht bekannt" in json.loads(tool("interior", text, json.dumps({"run": {}})))["error"]
    run = {"wall": WALL, "orientation": "N", "thickness": 0.05}
    r = json.loads(tool("interior_year", text, json.dumps({"run": run, "case": "innen", "year": 1})))
    assert r["settled"] and r["years"]["innen"] == 1
    tool("interior_year", text, json.dumps({"run": run, "case": "trocken", "year": 1}))
    r = json.loads(tool("interior", text, json.dumps({"run": run})))
    assert r["years"] == 1 and r["verdict"] == "offen"          # one year shows no trend
    assert len(r["cases"]["innen"]["phi"]) == len(r["cases"]["innen"]["water"]) == len(r["cases"]["heute"]["phi"]) == 52
    p = r["cases"]["innen"]["profile"]
    assert sum(x["d"] for x in p["layers"]) == pytest.approx(0.33) and [x["new"] for x in p["layers"]] == [True, True, False, False, False]
