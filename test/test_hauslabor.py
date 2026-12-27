"""Tests of homesweethome.hauslabor against the heat load calculation."""

import json

import pytest

from homesweethome.building import example
from homesweethome.hauslabor import house_data, save_house
from homesweethome.heatload import heat_load


def test_groups_sum_to_heat_load_without_partitions():
    b = example()
    d = house_data(b, simulate_reference=False)
    hl = heat_load(b)
    dT = 20.0 - b.location.theta_e
    partitions = sum(phi for k, phi in hl.by_construction().items()
                     if k not in ("aussenwand", "oberste_decke", "bodenplatte", "kellerdecke", "fenster", "tuer"))
    total = sum(g["H"] for g in d["groups"].values()) + d["H_V"]
    assert total == pytest.approx(hl.phi_HL/dT - partitions/dT, rel=1e-3)
    assert d["Q_ref"] is None
    # window areas by orientation add up to the window group
    assert sum(d["windows"].values()) == pytest.approx(d["groups"]["fenster"]["area"], abs=0.05)


def test_save_house_writes_json(tmp_path):
    p = tmp_path/"haus.json"
    d = save_house(example(), p, label="Test")
    back = json.loads(p.read_text(encoding="utf-8"))
    assert back["label"] == "Test" and back["format"] == "homesweethome-hauslabor-1"
    assert back["Q_ref"] == d["Q_ref"] > 0


def test_floor_plans_fill_each_floor_with_the_room_areas():
    b = example("siedlungshaus_1928")
    d = house_data(b, simulate_reference=False)
    hl = heat_load(b)
    assert [f["name"] for f in d["floors"]] == ["EG", "OG", "DG"]
    for f in d["floors"]:
        areas = [r["area"] for r in f["rooms"]]
        assert f["side"]**2 == pytest.approx(sum(areas), rel=1e-3)
        for r in f["rooms"]:
            x0, y0, x1, y1 = r["rect"]
            assert (x1 - x0)*(y1 - y0) == pytest.approx(r["area"], rel=2e-3)
    # the room heat loads add up to the sum over the rooms of the heat load calculation
    total = sum(r["phi"] for f in d["floors"] for r in f["rooms"])
    assert total == pytest.approx(sum(r.phi_T + r.phi_V + r.phi_RH for r in hl.rooms), abs=len(b.rooms))
    # every window to the outside is listed once
    n = sum(1 for r in b.rooms for e in r.elements
            if e.to == "outside" and e.construction.kind == "window" and e.orientation)
    assert sum(len(r["windows"]) for f in d["floors"] for r in f["rooms"]) == n


def test_constructions_list_the_layers_inside_to_outside():
    b = example("siedlungshaus_1928")
    cs = {c["name"]: c for c in house_data(b, simulate_reference=False)["constructions"]}
    assert "innenwand" not in cs                       # partitions are left out
    wall = cs["aussenwand"]
    assert wall["group"] == "wand" and wall["label"] == "Außenwand"
    assert [l["parts"][0]["key"] for l in wall["layers"]] == ["kalkputz", "vollziegel", "kalkzementputz"]
    assert sum(l["d"] for l in wall["layers"]) == pytest.approx(0.415)
    # inhomogeneous layer: beams and fill with their area shares
    fill = cs["kellerdecke"]["layers"][1]
    assert sum(p["share"] for p in fill["parts"]) == pytest.approx(1.0, abs=1e-3)
    assert {p["key"] for p in fill["parts"]} == {"nadelholz", "schlacke"}
    assert cs["fenster"]["U_g"] == 2.8 and "layers" not in cs["fenster"]
    # areas per group agree with the group areas
    d = house_data(b, simulate_reference=False)
    for g, v in d["groups"].items():
        assert sum(c["area"] for c in cs.values() if c["group"] == g) == pytest.approx(v["area"], abs=0.05)


def test_standard_years_differ_only_in_climate():
    import numpy as np
    from homesweethome.climate import STANDARD_YEARS, standard_year
    ys = {k: standard_year(k) for k in STANDARD_YEARS}
    for k, c in ys.items():
        assert c.theta_e.mean() == pytest.approx(STANDARD_YEARS[k]["theta_mean"])
    # same weather sequence: the day-to-day anomalies of kalt and warm agree closely
    a = ys["kalt"].theta_e - ys["kalt"].theta_e.mean()
    b = ys["warm"].theta_e - ys["warm"].theta_e.mean()
    assert np.corrcoef(a, b)[0, 1] > 0.98


def test_year_results_add_up_and_order_by_climate():
    from homesweethome.climate import standard_year
    from homesweethome.hauslabor import year_results
    from homesweethome.simulation import simulate
    b = example()
    y = year_results(b, standard_year("mittel"), "B")
    # the days add up to the year (rounding of 365 values to 0.1 kWh)
    assert sum(y["heat_day"]) == pytest.approx(y["Q"], abs=0.05*365 + 1)
    assert sum(y["monthly"]) == pytest.approx(y["Q"], abs=12)
    assert y["Q"] == round(simulate(b, standard_year("mittel")).Q_h)
    assert y["overheating"]["theta_limit"] == 26.0 and y["overheating"]["limit"] == 1200.0
    assert all(hi >= m for hi, m in zip(y["theta_op_max_day"], y["theta_op_mean_day"], strict=True))
    d = house_data(b)
    Q = [d["years"][k]["Q"] for k in ("kalt", "mittel", "warm")]
    assert Q[0] > Q[1] > Q[2] and d["Q_ref"] == Q[1]


def _recompute(d, theta=None):
    """The page's formulas: room loads from the exported coefficients."""
    th = {r["name"]: r["theta"] for r in d["rooms"]}
    th.update(theta or {})
    ref = {"e": d["theta_e"], "me": d["theta_me"]}
    rooms, building = {}, 0.0
    for r in d["rooms"]:
        if not r["heated"]:
            continue
        t = th[r["name"]]
        phi_T = sum(e["H"]*(t - ref.get(e["ref"], th.get(e["ref"]))) for e in r["elements"])
        phi_V = d["rho_cp"]*max(r["V_inf"], r["V_min"])*(t - d["theta_e"])
        rooms[r["name"]] = phi_T + phi_V + r["phi_RH"]
        building += sum(e["H"]*(t - ref[e["ref"]]) for e in r["elements"] if e["ref"] in ref) \
            + d["rho_cp"]*max(0.5*r["V_inf"], r["V_min"])*(t - d["theta_e"]) + r["phi_RH"]
    return rooms, building


def test_heat_load_details_reproduce_the_heat_load():
    import copy
    for name in ("einfamilienhaus_1965", "siedlungshaus_1928"):
        b = example(name)
        d = house_data(b, simulate_reference=False)["heatload"]
        hl = heat_load(b)
        rooms, building = _recompute(d)
        for r in hl.rooms:
            assert rooms[r.name] == pytest.approx(r.phi_HL, abs=0.5)
        assert building == pytest.approx(hl.phi_HL, abs=1.0)
        # other room temperatures: the same as the library with these temperatures
        b2 = copy.deepcopy(b)
        first = b2.rooms[0].name
        b2.room(first).theta = 23.0
        rooms2, building2 = _recompute(d, {first: 23.0})
        hl2 = heat_load(b2)
        for r in hl2.rooms:
            assert rooms2[r.name] == pytest.approx(r.phi_HL, abs=0.5)
        assert building2 == pytest.approx(hl2.phi_HL, abs=1.0)


def test_moisture_checks_look_at_the_rafters_too():
    # insulation on the room side of the vapour retarder: in front of the rafters, which insulate less than
    # the bay, the retarder is colder and water condenses on it; the bay stays dry
    from homesweethome.assembly import Assembly, Layer
    from homesweethome.glaser import glaser
    from homesweethome.hauslabor import moisture_checks
    from homesweethome.materials import default_db
    db = default_db()
    roof = Assembly([Layer(db["gipskarton"], 0.0125), Layer(db["holzfaser_040"], 0.06), Layer(db["dampfbremse_var"], 0.0002),
                     Layer.framed(0.12, db["nadelholz"], db["holzfaser_038"], 0.08, 0.70)], heat_flow="up", outside="ventilated")
    (f_rafter, rafter, a), (f_bay, _, b) = roof.sections()
    assert f_rafter < f_bay and glaser(b, kind="roof").check()["passed"] and not glaser(a, kind="roof").check()["passed"]
    m = moisture_checks(roof, "roof")
    assert m["section"] == rafter and not m["glaser"]["passed"]
    assert m["glaser"]["mass"] == pytest.approx(glaser(a, kind="roof", n_sub=4).mass, abs=1e-4)
