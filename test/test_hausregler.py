"""Tests of homesweethome.hausregler against the heat load calculation."""

import json

import pytest

from homesweethome.building import example
from homesweethome.hausregler import house_data, save_house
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
    assert back["label"] == "Test" and back["format"] == "homesweethome-hausregler-1"
    assert back["Q_ref"] == d["Q_ref"] > 0
