"""Tests of the storey of the heat generator and the circuits of a heat pump."""

import json

import numpy as np
import pytest

from homesweethome.browser import tool
from homesweethome.building import example, from_dict
from homesweethome.constants import CP_WATER, RHO_WATER
from homesweethome.heatload import heat_load
from homesweethome.hvac import balance
from homesweethome.hvac.hydraulics import M3H, Pipe
from homesweethome.hvac.placement import (LEAD, buoyancy, fill_pressure, floor_levels, generator_floor,
                                          heat_pump_balance, move_generator, segments, water_density)
from homesweethome.planning import default_measures, heat_pump_circuits


def tower(generator="KG", layout="zweirohr", floors=("EG", "OG", "DG")):
    """One room per storey, 2.7 m high, on one riser from the cellar."""
    rooms = [{"name": f, "use": "wohnen", "floor": f, "area": 20.0, "height": 2.7,
              "emitters": [{"phi_n": 2000}],
              "elements": [{"assembly": "wand", "area": 40.0, "to": "outside"}]} for f in floors]
    d = {"name": "Turm", "location": {"theta_e": -10.0}, "n50": 3.0, "assemblies": {"wand": {"U": 0.6}}, "rooms": rooms,
         "heating": {"generator": generator, "circuits": [
             {"name": "HK", "theta_v": 55, "theta_r": 45, "strands": [
                 {"name": "S", "layout": layout,
                  "emitters": [[f, 4.0 + k, d] for k, (f, d) in enumerate(zip(floors, (0.020, 0.016, 0.013), strict=True))]}]}]}}
    if not generator:
        del d["heating"]["generator"]
    return from_dict(d)


def taps(building):
    return {s.name: [(t.emitter, t.length, t.d) for t in s.taps] for s in building.heating.circuits[0].strands}


def test_floor_levels():
    assert floor_levels(tower()) == pytest.approx({"KG": -2.5, "EG": 0.0, "OG": 3.0, "DG": 6.0})
    b = tower(floors=("OG", "2. OG", "EG"))              # sorted by name, not by the order of the rooms
    assert list(floor_levels(b)) == ["KG", "EG", "OG", "2. OG"]
    assert generator_floor(tower("")) == "KG" and generator_floor(tower("OG")) == "OG"
    assert "KG" not in floor_levels(example())            # slab on the ground: no cellar


def test_strand_is_cut_at_the_new_storey():
    """From the cellar: EG, OG, DG. From the OG: upwards OG, DG; downwards EG through the old pipe."""
    b = tower()
    m = move_generator(b, "OG")
    assert taps(m) == {"S aufwärts": [("OG", LEAD, 0.016), ("DG", 6.0, 0.013)], "S abwärts": [("EG", LEAD + 5.0, 0.016)]}
    # under the roof: everything downwards, thin pipes first
    assert taps(move_generator(b, "DG")) == {"S aufwärts": [("DG", LEAD, 0.013)],
                                              "S abwärts": [("OG", LEAD + 6.0, 0.013), ("EG", 5.0, 0.016)]}
    # one storey up from the cellar: the whole strand, but shorter
    assert taps(move_generator(b, "EG")) == {"S": [("EG", LEAD, 0.020), ("OG", 5.0, 0.016), ("DG", 6.0, 0.013)]}
    assert taps(b)["S"][0][0] == "EG" and b.heating.generator == "KG"      # the original stays
    assert taps(move_generator(b, "KG")) == taps(b)
    assert m.check() == []
    with pytest.raises(ValueError, match="no storey"):
        move_generator(b, "Turmzimmer")


def test_strand_that_does_not_reach_the_storey():
    b = tower("KG", floors=("EG", "OG", "DG"))
    s = b.heating.circuits[0].strands[0]
    s.taps, own = s.taps[:1], s.taps
    # EG radiator only, generator in the DG: attached at the radiator, two storeys of pipe more
    m = move_generator(b, "DG")
    assert taps(m)["S"] == [("EG", LEAD + 6.0, own[0].d)]
    # from the EG down to the cellar: the way to the old start gets longer by the cellar's height
    b = tower("EG")
    assert taps(move_generator(b, "KG"))["S"][0] == ("EG", 4.0 + 2.5, 0.020)


def test_ring_return_ends_with_the_cut():
    b = tower(layout="tichelmann")
    assert {s.layout for s in move_generator(b, "OG").heating.circuits[0].strands} == {"zweirohr"}
    assert move_generator(b, "EG").heating.circuits[0].strands[0].layout == "tichelmann"


def test_height_does_not_load_the_pump_but_the_way_does():
    b = tower()
    heads = {f: balance(move_generator(b, f)).head["HK"] for f in floor_levels(b)}
    # in the middle of the riser the longest way is shortest and shares its water with nobody below
    assert heads["OG"] == min(heads.values())
    flow = {f: balance(move_generator(b, f)).flow["HK"] for f in heads}
    assert max(flow.values()) == pytest.approx(min(flow.values()))
    # every segment by hand
    r = balance(b)
    seg = segments(r)
    q = [r.row(f).flow for f in ("EG", "OG", "DG")]
    assert [s["flow"] for s in seg] == pytest.approx([sum(q), q[1] + q[2], q[2]])
    assert seg[0]["v"] == pytest.approx(sum(q)/3600/(np.pi*0.010**2))
    assert r.row("DG").dp_path - r.row("OG").dp_path == pytest.approx(2*6.0*seg[2]["R"])


def test_density_and_buoyancy():
    # tabulated: 998.21 (20 degC), 990.2 (45), 977.8 (70)
    assert water_density([20.0, 45.0, 70.0]) == pytest.approx([998.21, 990.21, 977.77], abs=0.03)
    # 70/55 degC over 3 m: 9.81*3*(985.69 - 977.77)
    assert buoyancy(70, 55, 3.0) == pytest.approx(9.81*3*7.92, rel=0.01)
    assert buoyancy(70, 55, -3.0) == -buoyancy(70, 55, 3.0)


def test_fill_pressure():
    p = fill_pressure(15.0)                               # 15 m of water: 1.46 bar
    assert p["precharge"] == pytest.approx(1.66, abs=0.01) and p["fill"] == pytest.approx(1.96, abs=0.01)
    assert not p["ok"]                                    # 3 bar safety valve leaves less than 1.5 bar
    roof = fill_pressure(0.0, 9.0)
    assert roof["precharge"] == 1.0 and roof["low"] == pytest.approx(3.0 + 0.876, abs=0.01) and roof["ok"]


def test_heat_pump_balance_energy_and_separator():
    b = tower()
    phi = sum(r.phi_HL for r in heat_load(b).rooms)
    W = RHO_WATER*CP_WATER*M3H
    r = heat_pump_balance(b, "OG", spread=5.0, flow_min=0.05)
    assert not r.separator and r.flow_line == r.flow_circuits
    assert W*r.flow_circuits*(r.theta_v - r.theta_r) == pytest.approx(phi)
    assert r.flow_design == pytest.approx(phi/(W*5.0))
    assert r.balance.row(r.room).theta_r == pytest.approx(r.theta_v - 5.0, abs=1e-3)
    line = Pipe(2*8.0, 0.026, zeta=10.0).dp(r.flow_circuits*M3H)
    assert r.line_length == 8.0 and r.dp_line == pytest.approx(line)
    assert r.dp_needed == pytest.approx(line + r.balance.head["HK"]*RHO_WATER*9.81, rel=1e-3)
    # more water than the circuits take: the rest goes through the separator, the heat stays the same
    s = heat_pump_balance(b, "OG", spread=5.0, flow_min=2*r.flow_circuits)
    assert s.separator and s.flow_circuits == pytest.approx(r.flow_circuits)
    assert W*s.flow_line*(s.theta_v - s.theta_r_hp) == pytest.approx(phi)
    assert s.theta_r_hp > s.theta_r and s.dp_needed == s.dp_line
    # a hotter supply takes less water
    assert heat_pump_balance(b, "OG", spread=5.0, theta_v=r.theta_v + 8).flow_circuits < 0.7*r.flow_circuits


def test_check_knows_the_storeys():
    b = tower("Turmzimmer")
    assert any("Turmzimmer" in i for i in b.check())
    with pytest.raises(ValueError, match="unknown key"):
        from_dict({"rooms": [], "heating": {"erzeuger": "KG", "circuits": []}})


def test_example_house():
    """Siedlungshaus 1928: the upper storey in the middle of the risers needs the least head."""
    b = example("siedlungshaus_1928")
    r = heat_pump_circuits(b, floor="OG")
    head = {f["floor"]: f["head"] for f in r["floors"]}
    assert min(head, key=head.get) == "OG" and head["OG"] < 0.65*head["KG"]
    assert r["floor"] == "OG" and r["floor_file"] == "KG"
    names = [t["emitter"] for c in r["circuits"] for s in c["strands"] for t in s["rows"]]
    assert sorted(names) == sorted(e.name for x in b.rooms for e in x.emitters)
    assert r["curve"]["flow"] == sorted(r["curve"]["flow"], reverse=True)
    # the network with these valves gives every emitter its heat
    x = heat_pump_balance(b, "OG", power=r["power"]).balance
    net = x.network(source="Wärmepumpe").solve()
    for row in x.rows:
        assert -net.heat[row.emitter.name] == pytest.approx(row.phi, rel=0.015)


def test_browser_tool():
    text = json.dumps({"name": "x", "rooms": []})
    assert "error" in json.loads(tool("heat_pump_circuits", text))
    from pathlib import Path

    import homesweethome
    data = Path(homesweethome.__file__).parent/"data"/"buildings"
    old = (data/"einfamilienhaus_1965.yaml").read_text(encoding="utf-8").split("\nheating:")[0]
    assert "keine Heizkreise" in json.loads(tool("heat_pump_circuits", old))["error"]
    house = (data/"siedlungshaus_1928.yaml").read_text(encoding="utf-8")
    p = {"floor": "OG", "renovated": default_measures(example("siedlungshaus_1928"))}
    r = json.loads(tool("heat_pump_circuits", house, json.dumps(p)))
    assert r["theta_v"] < 50 and not r["separator"] and r["spread_circuits"] > r["spread"]
    r = json.loads(tool("heat_pump_circuits", house, json.dumps({**p, "flow_min": 900})))
    assert r["separator"] and r["theta_r_hp"] > r["theta_r"]
    assert "Spreizung" in json.loads(tool("heat_pump_circuits", house, json.dumps({"spread": 0})))["error"]
