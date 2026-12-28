"""The compiled loop of the moisture calculation against the one in Python, and the state of the .wasm file."""
import hashlib
from pathlib import Path

import numpy as np
import pytest

import homesweethome.kernel as kernel
from homesweethome import interior_insulation as ii
from homesweethome import roof_moisture as rm
from homesweethome.assembly import Assembly, Layer
from homesweethome.climate import standard_year
from homesweethome.hygrothermal import Hygric, HygricTable, simulate
from homesweethome.materials import Material, default_db

DB = default_db()
HOURS = 60*24
YEAR = standard_year("mittel")
TE, PHI = YEAR.theta_e[:HOURS], YEAR.phi_e[:HOURS]
RAIN = np.where(np.arange(HOURS) % 31 < 6, 2.0*(np.arange(HOURS) % 5), 0.0)
BRICK = Assembly([Layer(DB["kalkputz"], 0.015), Layer(DB["vollziegel"], 0.24)])
ROOF = rm.main_section(rm.example_roof("beispiel_flach"))
BOARD = Material("probe", "Probe", 0.2, 500.0, 1000.0, 20.0, 20.0)
TABLE = HygricTable(w80=40.0, wf=100.0, phi_points=np.array([0.0, 0.5, 0.8, 1.0]), w_points=np.array([0.0, 20.0, 40.0, 100.0]),
                    k_points=np.array([0.0, 1e-10, 1e-9, 1e-8]))

CASES = {
    "rain on brick": (BRICK, {"rain": RAIN, "dx": 0.01, "phi0": 0.8}),
    "rain beyond the suction of a plaster": (
        Assembly([*BRICK.layers, Layer(DB["kalkzementputz"], 0.02)]),
        {"rain": 5*RAIN, "dx": [0.01, 0.01, 0.002], "hygric": {1: Hygric(10, 200, 0.1), 2: Hygric(20, 250, 0.01)}}),
    "roof with leaks and a variable retarder": (
        ROOF, {"leak": 0.02, "leak_layer": rm.cold_layer(ROOF), "hygric": rm.roof_hygric(ROOF)[0], "phi0": 0.85}),
    "contact with water": (BRICK, {"contact": np.arange(HOURS) % 100 < 50, "store_every": 24}),
    "no liquid transport": (BRICK, {"liquid": "none", "sd_si": 2.0, "sd_se": 0.1}),
    "suction all the time": (BRICK, {"liquid": "suction", "w0": np.full(26, 120.0), "theta0": 5.0, "dx": 0.01}),
    "table with liquid transport": (Assembly([Layer(BOARD, 0.05)]), {"hygric": {0: TABLE}, "phi0": 0.9}),
}


@pytest.fixture(scope="module")
def compiled():
    pytest.importorskip("wasmtime")
    assert kernel.load() is not None


@pytest.mark.parametrize("name", CASES)
def test_compiled_loop_gives_the_numbers_of_the_python_loop(compiled, name):
    wall, options = CASES[name]
    a, b = (simulate(wall, 20.0, 0.55, TE, PHI, compiled=c, **options) for c in (False, True))
    assert np.array_equal(a.time, b.time)
    assert np.allclose(a.theta, b.theta, rtol=0, atol=1e-8)
    assert np.allclose(a.w, b.w, rtol=1e-9, atol=1e-8)
    assert np.allclose(a.phi, b.phi, rtol=0, atol=1e-9)
    assert np.ptp(a.total_water()) > 0.01


def test_cases_reach_both_branches_of_the_rain(compiled):
    wall, options = CASES["rain beyond the suction of a plaster"]
    kept = simulate(wall, 20.0, 0.55, TE, PHI, **options).total_water()
    free = simulate(wall, 20.0, 0.55, TE, PHI, **{**options, "rain": 50*RAIN}).total_water()
    assert np.allclose(kept[-1], free[-1], rtol=0.05)       # ten times the rain, hardly more water: the rest runs off


def test_python_does_the_work_without_the_kernel(monkeypatch):
    monkeypatch.setattr("homesweethome.hygrothermal.load_kernel", lambda: None)
    assert simulate(BRICK, 20.0, 0.5, 0.0, 0.8, steps=2).w.shape[0] == 3
    with pytest.raises(RuntimeError):
        simulate(BRICK, 20.0, 0.5, 0.0, 0.8, steps=2, compiled=True)


def test_wasm_file_belongs_to_the_source():
    folder = Path(kernel.__file__).parent
    source = (folder/"hygrothermal.c").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(source).hexdigest() == (folder/"hygrothermal.sha256").read_text().strip(), \
        "hygrothermal.c has changed: run scripts/build_kernel.sh"


@pytest.mark.slow
def test_years_of_a_wall_and_a_roof_do_not_drift_apart(compiled, monkeypatch):
    def years():
        run = ii.LongRun(ii.example_wall("beispiel_ziegel_24"))
        run.advance("heute")
        run.advance("heute")
        roof = rm.roof_years(rm.example_roof("beispiel_flach"), years=2)
        return run.series("heute")["water"], roof.water()
    fast = years()
    monkeypatch.setattr("homesweethome.hygrothermal.load_kernel", lambda: None)
    for a, b in zip(fast, years(), strict=True):
        assert np.allclose(a, b, rtol=1e-8)
