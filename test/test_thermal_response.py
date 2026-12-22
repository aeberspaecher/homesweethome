"""Heat wave, cooling down and heating up, time shift of a component, against hand calculations."""

import json

import numpy as np
import pytest

from homesweethome import thermal_response as tr
from homesweethome.assembly import Assembly, Layer
from homesweethome.browser import assembly_report, tool
from homesweethome.building import example, from_dict
from homesweethome.climate import heat_wave
from homesweethome.materials import default_db
from homesweethome.simulation import BuildingModel, simulate
from homesweethome.transient import DAY, dynamic_characteristics, mean_matrix, reduce, temperature_amplitude_ratio

DB = default_db()


def framed_roof(infill="mineralwolle_035"):
    return Assembly([Layer(DB["gipskarton"], 0.0125),
                     Layer.framed(0.20, DB["nadelholz"], DB[infill], 0.08, 0.70),
                     Layer(DB["holzfaser_040"], 0.06)], heat_flow="up", outside="ventilated")


def box(layers=(("vollziegel", 0.24),), windows=()):
    """One room of 5 x 4 x 2.5 m; walls to the outside, everything else adiabatic."""
    return from_dict({"name": "Box", "n50": 1.0, "delta_U_tb": 0.0,
                      "assemblies": {"aussenwand": {"layers": [list(l) for l in layers]}, "fenster": {"U": 1.3, "g": 0.6}},
                      "rooms": [{"name": "R", "area": 20.0, "height": 2.5, "elements":
                                 [{"assembly": "aussenwand", "area": 45.0, "to": "outside", "orientation": "N"},
                                  *[{"assembly": "fenster", "area": a, "to": "outside", "orientation": o} for o, a in windows]]}]})


@pytest.fixture(scope="module")
def house():
    return example("einfamilienhaus_1995")


@pytest.fixture(scope="module")
def week(house):
    return tr.heat_week(house, days=4)


@pytest.fixture(scope="module")
def cold(house):
    return tr.cooling_down(house, setback=4.0)


# --- components ---------------------------------------------------------------------------------------

def test_mean_matrix_is_the_area_mean_of_the_admittances():
    a = framed_roof()
    d, parts = dynamic_characteristics(a), a.sections()
    for name in ("Y_ii", "Y_ie", "Y_ee"):
        by_hand = sum(f*getattr(dynamic_characteristics(s), name) for f, _, s in parts)
        assert getattr(d, name) == pytest.approx(by_hand)
    assert np.linalg.det(mean_matrix(a)) == pytest.approx(1.0)
    # long periods: the upper limit of DIN EN ISO 6946
    assert abs(dynamic_characteristics(a, 1e10).Y_ie) == pytest.approx(1.0/a.R_upper, rel=1e-4)
    assert d.U == pytest.approx(1.0/a.R_upper)


def test_reduced_framed_element_keeps_the_u_value():
    a = framed_roof()
    el = reduce(a)
    assert el.R.sum() == pytest.approx(a.R_T)
    got, want = el.characteristics(), dynamic_characteristics(a)
    assert abs(got.Y_ie) == pytest.approx(abs(want.Y_ie), rel=0.1)
    assert got.time_shift == pytest.approx(want.time_shift, abs=1800)


def test_phase_shift_beyond_a_day_is_not_wrapped():
    heavy = Assembly([Layer(DB["hlz_daemm_010"], 0.60)])
    delta = np.sqrt(0.10*DAY/(np.pi*700*1000))
    _, lag = temperature_amplitude_ratio(heavy)
    assert lag > DAY
    # a thick layer delays by d/delta/(2 pi) periods, up to the surfaces' eighths
    assert lag/DAY == pytest.approx(0.60/delta/(2*np.pi), abs=0.13)


def test_component_day():
    a = framed_roof()
    r = tr.component_day(a, theta_i=26.0, outside=(15.0, 65.0))
    # daily mean: steady flow from the mean outer surface temperature
    assert r["day"]["heat"] == pytest.approx(24*(40.0 - 26.0)/(a.R_T - a.R_se), abs=1.0)
    q = np.array(r["day"]["q"])
    assert q.max() == pytest.approx(r["day"]["peak"], abs=0.1)
    assert r["day"]["hour"][int(q.argmax())] == pytest.approx(r["day"]["peak_hour"], abs=0.5)
    # wood fibre shifts more than mineral wool, but hardly changes the heat of the day
    v = {c["key"]: c for c in r["compare"]}
    assert v["holzfaser_040"]["shift"] > v["mineralwolle_035"]["shift"] + 5
    assert r["window"] > 20*r["day"]["heat"]
    assert tr.component_day(Assembly([Layer(DB["vollziegel"], 0.24)]))["compare"] == []


def test_assembly_report_dynamic():
    roof = {"heat_flow": "up", "outside": "ventilated", "layers": [["gipskarton", 0.0125], ["zellulose_040", 0.2]]}
    d = json.loads(assembly_report(json.dumps(roof)))["dynamic"]
    assert max(d["day"]["outside"]) == 65.0 and len(d["compare"]) == len(tr.INSULANTS)
    slab = {"heat_flow": "down", "outside": "ground", "layers": [["stahlbeton", 0.2]]}
    assert json.loads(assembly_report(json.dumps(slab)))["dynamic"] is None


# --- heat wave ----------------------------------------------------------------------------------------

def test_heat_wave_climate():
    c = heat_wave(35.0, 21.0, days=3, before=2, after=1)
    day = c.theta_e.reshape(6, 24)
    assert list(day.argmax(axis=1)) == [15]*6 and list(day.argmin(axis=1)) == [5]*6
    assert day[2:5].max(axis=1) == pytest.approx(35.0) and day[0].max() == pytest.approx(24.0)
    assert np.abs(np.diff(c.theta_e)).max() < 3.5              # no jump at midnight
    assert c.beam[c.meta["hot"]].max() > c.beam[:48].max()
    assert (0 < c.phi_e).all() and (c.phi_e <= 1).all()
    with pytest.raises(ValueError):
        heat_wave(20.0, 25.0)


def test_balance_closes(house):
    """The heat flows into a room are what its air and internal mass take up, hour by hour."""
    c = heat_wave(days=2, before=3, after=0)
    m = BuildingModel(house, framed_storage=True)
    r = simulate(m, c, heating=False, night_ventilation=3.0, warmup_days=0, store_states=True)
    assert r.night_ventilation.any()
    for i in (0, 7):
        q = sum(tr.room_balance(r, i, c, 3.0).values())
        stored = (m.C[m.ia[i]]*np.diff(r.theta_air[:, i]) + m.C[m.im[i]]*np.diff(r.theta_mass[:, i]))/3600
        assert q[1:] == pytest.approx(stored, abs=0.5)


def test_heat_week_ranks_the_measures(week):
    top = {c["key"]: np.array(c["max"]) for c in week["cases"]}
    assert list(top) == ["base", "shading", "night", "heavy", "fibre", "all"]
    for k in ("shading", "night", "heavy", "fibre"):
        assert (top[k] <= top["base"] + 0.05).all()
        assert (top["all"] <= top[k] + 0.05).all()
    i = week["rooms"].index(week["room"])
    drop = {k: top["base"][i] - v[i] for k, v in top.items()}
    # insulated roof, much glass: shading is the big lever, wood fibre hardly any
    assert drop["shading"] > 5 > 1 > drop["fibre"] >= 0
    q = {b["key"]: b for b in week["balance"]}
    assert max(q, key=lambda k: q[k]["base"]) == "sonne"
    assert q["sonne"]["all"] < 0.5*q["sonne"]["base"]
    assert len(week["theta_e"]) == 24*(1 + 4 + 3) == len(week["cases"][0]["theta"])


def test_heat_week_of_a_house_without_roof_layers():
    r = tr.heat_week(box(windows=[("S", 4.0)]), days=2)
    assert "fibre" not in [c["key"] for c in r["cases"]] and r["roof"] is None
    # sun through the window: g A times the irradiation of a hot day
    c = heat_wave(days=1, before=0, after=0)
    assert r["window"]["per_m2"] == pytest.approx(0.6*c.on_surface(90, 180).sum()/1000, rel=0.02)


def test_the_ceiling_between_the_storeys_cools_the_upper_rooms(house):
    bare = example("einfamilienhaus_1995")
    for room in bare.rooms:
        room.elements = [e for e in room.elements if e.construction.name != "geschossdecke"]
    a, b = tr.heat_week(house, "Kind 1", days=3), tr.heat_week(bare, "Kind 1", days=3)
    i = a["rooms"].index("Kind 1")
    assert a["cases"][0]["max"][i] < b["cases"][0]["max"][i] - 1.0


# --- cold ---------------------------------------------------------------------------------------------

def test_outage_decays_to_the_steady_temperature(cold):
    o = cold["outage"]
    T = np.array(o["mean"])
    assert T[0] == pytest.approx(20.2, abs=0.2) and (np.diff(T) <= 0).all()
    assert o["hours16"] < o["hours12"]
    assert T[int(o["hours16"])] >= 16.0 >= T[int(o["hours16"]) + 1]
    # gains against losses: a few kelvin above the outside air (the ground helps)
    assert -5.0 < o["theta_end"] < 3.0
    assert o["tau"] < o["tau_total"]


def test_time_constant_of_a_light_box():
    """Without mass in the walls: air and internal mass over the loss coefficient."""
    b = box(layers=(("mineralwolle_035", 0.10),))
    r = tr.cooling_down(b, theta_e=0.0, setback=2.0)
    m = BuildingModel(b, framed_storage=True)
    H = 45.0*b.constructions["aussenwand"].U + m.H_vent[0]
    assert r["outage"]["tau"] == pytest.approx(m.C.sum()/H/3600, rel=0.12)


def test_reheating_needs_more_power_the_faster_it_goes(cold):
    f = [r["factor"] for r in cold["reheat"]]
    assert f[0] > f[1] > f[2] > 1.0
    P0 = cold["night"]["power0"]
    assert cold["reheat"][0]["extra"] == pytest.approx((f[0] - 1)*P0, abs=0.1)


def test_setback_saves_heat_but_costs_efficiency(house, cold):
    y = cold["year"]
    assert y["Q"] < y["Q0"] and y["spf"] < y["spf0"]
    assert 1 - y["W"]/y["W0"] < 1 - y["Q"]/y["Q0"]
    assert y["W"] == pytest.approx(y["Q"]/y["spf"], rel=0.01)
    assert 0 < cold["night"]["saving"] < 0.15


def test_max_power_per_step():
    b = box()
    c = heat_wave(10.0, 0.0, days=3, before=0, after=0)
    cap = np.full((72, 1), 300.0)
    a, s = simulate(b, c, max_power=cap, warmup_days=0), simulate(b, c, max_power=300.0, warmup_days=0)
    assert a.phi_heat == pytest.approx(s.phi_heat) and a.phi_heat.max() == pytest.approx(300.0)
    with pytest.raises(ValueError):
        simulate(b, c, max_power=cap[:5])


def test_bad_input_is_reported():
    b = box()
    for kw in ({"days": 0}, {"night_ventilation": -1.0}, {"peak": 15.0}):
        with pytest.raises(ValueError):
            tr.heat_week(b, **kw)
    for kw in ({"theta_e": 18.0}, {"setback": 0.0}, {"end": 14}):
        with pytest.raises(ValueError):
            tr.cooling_down(b, **kw)


def test_browser_tools():
    from importlib import resources
    text = (resources.files("homesweethome")/"data"/"buildings"/"siedlungshaus_1928.yaml").read_text(encoding="utf-8")
    r = json.loads(tool("heat_week", text, json.dumps({"room": "Zimmer DG West", "days": 2})))
    assert r["room"] == "Zimmer DG West"
    r = json.loads(tool("cooling_down", text, json.dumps(
        {"climate": "mittel", "renovated": [{"key": "wand", "label": "Wand", "U_new": 0.2, "cost": 0}]})))
    assert r["year"]["Q"] < r["year"]["Q0"]
    assert "error" in json.loads(tool("cooling_down", text, '{"theta_e": 19}'))
