"""Tests of homesweethome.cellar."""

import json
import re
import shutil
import subprocess
from importlib import resources
from pathlib import Path

import numpy as np
import pytest

from homesweethome import cellar
from homesweethome.browser import tool
from homesweethome.building import example
from homesweethome.moisture import absolute_humidity, vapour_pressure

PAGE = Path(__file__).resolve().parent.parent/"docs"/"_extra"/"hauslabor"


def test_airing_on_a_summer_day_wets_and_in_winter_dries():
    # 28 degC, 50 %: p = 1890 Pa, dew point 16.6 degC; at 16 degC saturation is at 1817 Pa
    s = cellar.airing_now(16.0, 0.70, 28.0, 0.50)
    assert s["answer"] == "no" and s["condenses"]
    assert s["dew_e"] == pytest.approx(16.6, abs=0.1)
    assert s["phi_mixed"] == pytest.approx(1890/1817, abs=0.005)
    # cellar air: 0.7*1817 = 1272 Pa; (1272 - 1890)/(461.5*289.15) = -4.6 g/m^3
    assert s["water"] == pytest.approx(-4.6, abs=0.1)
    w = cellar.airing_now(12.0, 0.70, 2.0, 0.90)
    assert w["answer"] == "yes" and w["water"] > 0 and not w["condenses"]


def test_equal_dew_points_do_not_matter_and_the_wall_can_mould():
    assert cellar.airing_now(15.0, 0.70, 15.0, 0.70)["answer"] == "even"
    # wall 2 K colder: 0.70*p_sat(15)/p_sat(13) = 0.70*1704/1497 = 0.797
    r = cellar.airing_now(15.0, 0.70, 15.0, 0.70)
    assert r["phi_wall"] == pytest.approx(0.797, abs=0.002) and not r["mould"]
    assert cellar.airing_now(15.0, 0.70, 15.0, 0.70, theta_wall=10.0)["mould"]
    with pytest.raises(ValueError):
        cellar.airing_now(15.0, 0.0, 15.0, 0.70)


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_the_page_gives_the_same_answer():
    rng = np.random.default_rng(1)
    cases = [[float(rng.uniform(2, 24)), float(rng.uniform(0.3, 1)), float(rng.uniform(-15, 35)), float(rng.uniform(0.2, 1))]
             for _ in range(200)]
    js = "global.window={};require(process.argv[1]);console.log(JSON.stringify(JSON.parse(process.argv[2]).map(c=>window.airingNow(...c))))"
    out = subprocess.run(["node", "-e", js, str(PAGE/"keller.js"), json.dumps(cases)], capture_output=True, text=True, check=True)
    for c, page in zip(cases, json.loads(out.stdout), strict=True):
        ours = cellar.airing_now(*c)
        assert page.keys() == ours.keys()
        for k, v in ours.items():
            assert page[k] == (v if isinstance(v, (str, bool)) else pytest.approx(v, abs=1e-9)), (c, k)


def test_balance_reaches_the_steady_state():
    # q (c_i - c_e) = G_70 (1 - phi)/0.3, with q in series with beta*A
    n, th, area, q, G = 24*900, 14.0, 200.0, 60.0, 30.0
    p_e = float(vapour_pressure(5.0, 0.8))
    phi, film, removed, _ = cellar.cellar_balance(np.full(n, th), np.full(n, p_e), np.full(n, q), G, area)
    qe = q*cellar.BETA*area/(q + cellar.BETA*area)
    cs, ce = 1000*float(absolute_humidity(th, 1.0)), 1000*p_e/(461.5*287.15)
    want = (G/0.3 + qe*ce)/(G/0.3 + qe*cs)
    assert phi[-1] == pytest.approx(want, rel=1e-6) and not film.any()
    assert removed[-1]*1000 == pytest.approx(qe*(want*cs - ce), rel=1e-6)


def test_water_balance_closes_and_damp_air_condenses():
    n, area = 24*60, 200.0
    phi, film, removed, _ = cellar.cellar_balance(np.full(n, 12.0), np.full(n, 1800.0), np.full(n, 100.0), 0.0, area, phi0=0.6)
    # without a source, what the air brings in is in the walls and in the film
    stored = cellar.STORAGE*area*(phi[-1] - 0.6) + film[-1]
    assert -removed.sum() == pytest.approx(stored, rel=1e-9)
    assert film[-1] > 0
    # the room stays at the humidity that saturates the wall, 2 K colder
    assert phi[-1] == pytest.approx(float(vapour_pressure(10.0, 1.0)/vapour_pressure(12.0, 1.0)))


@pytest.fixture(scope="module")
def year():
    return cellar.cellar_year(example("siedlungshaus_1928"))


def test_year_compares_the_habits(year):
    h = {x["key"]: x for x in year["habits"]}
    assert list(h) == ["zu", "tag", "nacht", "immer", "taupunkt"]
    assert year["area"] == 56 and year["area_from"] == "house"
    # night air is drier than day air, and the control never does worse than the fixed hours
    assert h["taupunkt"]["mould_days"] <= h["nacht"]["mould_days"] < h["tag"]["mould_days"] < h["zu"]["mould_days"]
    assert h["taupunkt"]["wet_days"] < h["nacht"]["wet_days"]
    assert h["taupunkt"]["open_hours"] < h["tag"]["open_hours"] == 8*365
    # outside air is dry in the cellar in January and damp in July, damper at noon than before dawn
    f = np.array(year["field"])
    assert f.shape == (12, 8) and f[0].max() < 0.6 < f[6].min() and f[6, 4] > f[6, 1]


def test_a_warmer_or_drier_cellar_stays_drier(year):
    days = lambda **kw: {x["key"]: x["mould_days"] for x in cellar.cellar_year(area=56, **kw)["habits"]}
    base = days()
    assert base == {x["key"]: x["mould_days"] for x in year["habits"]}
    assert days(winter=12, summer=20)["nacht"] < base["nacht"]
    assert days(water=0.2)["zu"] < base["zu"]
    for bad in ({"winter": 20, "summer": 10}, {"area": 0}, {"water": -1}, {"n_open": 0}):
        with pytest.raises(ValueError):
            cellar.cellar_year(**bad)


def test_house_without_cellar_and_the_browser_tool():
    text = (resources.files("homesweethome")/"data"/"buildings"/"einfamilienhaus_1965.yaml").read_text(encoding="utf-8")
    r = json.loads(tool("cellar_year", text, json.dumps({"climate": "warm", "area": None})))
    assert r["area_from"] == "assumed" and len(r["habits"]) == 5
    assert "error" in json.loads(tool("cellar_year", text, json.dumps({"water": -1})))


def test_the_page_uses_the_constants_of_the_library():
    text = (PAGE/"keller.js").read_text(encoding="utf-8")
    assert re.search(r"wall = thetaI - (\d+)", text).group(1) == f"{cellar.WALL_OFFSET:g}"
    assert re.search(r"d >= (\d+)", text).group(1) == f"{cellar.DEW_POINT_MARGIN:g}"
