"""Tests of the experimental search for other ways to connect radiators (`homesweethome.heating_topology`)."""

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest
import yaml

import homesweethome
from homesweethome.browser import design_file, tool
from homesweethome.building import example, from_dict
from homesweethome.constants import CP_WATER, PIPE_FRICTION_MAX, PIPE_FRICTION_OLD, RHO_WATER
from homesweethome.economics import kfw458_cost_cap
from homesweethome.heat_pump_design import heat_pump_design, hydraulics
from homesweethome.heating_comparison import HEATINGS, device_cost
from homesweethome.heating_topology import (COSTS, GENERATOR, Topologies, Topology, Way, _sorted, apply_topology,
                                            heating_topology)
from homesweethome.hvac.hydraulics import M3H
from homesweethome.hvac.placement import heat_pump_balance, segments

DATA = Path(homesweethome.__file__).parent/"data"/"buildings"


def block_house():
    """The Siedlungshaus with its generator upstairs and a one-pipe block that feeds the attic."""
    d = yaml.safe_load((DATA/"siedlungshaus_1928.yaml").read_text(encoding="utf-8"))
    d["heating"] = {"generator": "OG", "separator": True, "circuits": [{"name": "Heizkörper", "theta_v": 70, "theta_r": 55, "strands": [
        {"name": "OG", "emitters": [["Schlafen", 4, 0.02], ["Bad Heizkörper", 4, 0.02], ["Flur OG Heizkörper", 4, 0.016]]},
        {"name": "EG", "emitters": [["Wohnen 1", 5, 0.02], ["Wohnen 2", 4, 0.02], ["Essen", 4, 0.02], ["Küche", 4, 0.016], ["Flur EG", 4, 0.016]]},
        {"name": "Hahnblock", "emitters": [{"emitter": "Kind", "length": 6, "d": 0.02, "onepipe": 0.35, "kvs": 1.6}, ["Zimmer DG West 1", 5, 0.02],
                                           ["Zimmer DG West 2", 4, 0.02], ["Zimmer DG Ost 1", 4, 0.02], ["Zimmer DG Ost 2", 4, 0.016]]}]},
        *[c for c in d["heating"]["circuits"] if c.get("mixed")]]}
    return d


@lru_cache(maxsize=1)
def topologies():
    return Topologies(example("siedlungshaus_1928"))


@lru_cache(maxsize=2)
def found(theta=55.0):
    return heating_topology(from_dict(block_house()), theta=theta)


def chains(t):
    return {frozenset(c) for c in t.chains}


def test_the_topology_of_today_uses_every_old_pipe_and_no_new_one():
    T = topologies()
    pipes, homes, new, unused, _ = T.route(T.start)
    assert not new and not unused and not homes
    taps = {t.emitter: t for s in T.main.strands for t in s.taps}
    for p in pipes.values():
        for e, length, d in p:
            assert (length, d) == (taps[e].length, taps[e].d)


def test_a_reversed_tail_keeps_the_pipes_between_the_radiators():
    T = topologies()
    c = T.start.chains[0]
    topo = _sorted([c[:-2], c[-2:][::-1], *T.start.chains[1:]], [False]*(len(T.start.chains) + 1), (), False)
    _, _, new, unused, _ = T.route(topo)
    # the last two radiators stay connected with each other, a pipe has to come from the generator
    assert {frozenset((u.a, u.b)) for u in unused}.isdisjoint({frozenset(c[-2:])})
    assert new and sum(w.cost for w in new) > 0


def test_a_new_pipe_costs_its_length_and_the_passage():
    T = topologies()
    a, b = "Wohnen 1", "Essen"                                  # same storey: along the axes of the house
    w = T.new_pipe(a, b)
    way = sum(abs(p - q) for p, q in zip(T.at[a][:2], T.at[b][:2], strict=True))
    assert w.length == pytest.approx(way) and w.cost == pytest.approx(way*COSTS["rohr"]) and w.beside + w.holes == 0
    up = T.new_pipe("Wohnen 1", "Schlafen")
    assert up.beside + up.holes == 1
    assert up.cost == pytest.approx(up.length*COSTS["rohr"] + up.beside*COSTS["durchbruch_alt"] + up.holes*COSTS["durchbruch_neu"])
    assert up.length >= T.levels["OG"] - T.levels["EG"]


def test_given_places_and_closed_rooms_count():
    b = example("siedlungshaus_1928")
    T = Topologies(b, risers={"OG": "Bad"}, closed=["Küche"])
    assert T.risers["OG"] == [tuple(T._middle("Bad"))]
    # from the hall to the dining room past the kitchen
    way = T.new_pipe("Flur EG", "Essen")
    assert way.room == "" and not any(T._closed(p, q, set()) for p, q in zip(way.points, way.points[1:], strict=False))
    # the radiator of the closed room itself may be connected
    assert T.new_pipe("Küche", "Essen")
    with pytest.raises(ValueError, match="Garage"):
        Topologies(b, room="Garage")
    with pytest.raises(ValueError, match="nicht im Geschoss"):
        Topologies(b, risers={"OG": "Küche"})


def test_a_block_at_the_end_of_a_chain_is_none():
    t = _sorted([("b", "a"), (), ("c",)], [False]*3, {"a", "b"}, True)
    assert t == Topology((("b", "a"), ("c",)), (False, False), frozenset({"b"}), True)


def test_neighbours_keep_every_radiator():
    T = topologies()
    all_ = sorted(e for c in T.start.chains for e in c)
    near = set(T.neighbours(T.start))
    assert len(near) > 50
    assert all(sorted(e for c in t.chains for e in c) == all_ for t in near)


def test_proposals_heat_every_room_quietly_and_without_the_block():
    r = found()
    assert r["proposals"] and r["proposals"][0]["worth"] and r["blocks"] == ["Kind"]
    data = block_house()
    for p in r["proposals"]:
        new = from_dict(apply_topology(data, json.loads(json.dumps(p["change"]))))
        assert sorted(new.heating.circuits[0].emitters()) == sorted(from_dict(data).heating.circuits[0].emitters())
        o = heat_pump_balance(new, spread=p["state"]["spread"], power=r["power"])
        assert not any(x.short for x in o.balance.rows)
        assert o.theta_v == pytest.approx(p["state"]["theta_v"], abs=0.1)
        assert o.theta_v <= 56.05
        assert max(s["R"] for s in segments(o.balance)) <= PIPE_FRICTION_OLD*1.01
    assert not any(t.onepipe for s in new.heating.circuits[0].strands for t in s.taps)
    kinds = [c["kind"] for c in r["proposals"][0]["changes"]]
    assert "hahnblock" in kinds and kinds[-1] == "abgleich"


def test_the_benefit_adds_up():
    r = found()
    today = r["today"]["state"]
    for p in r["proposals"]:
        s, b = p["state"], p["benefit"]
        assert s["invest"] == pytest.approx(sum(p["items"].values()), abs=3)
        assert s["invest"] == pytest.approx(sum(c["cost"] for c in p["changes"]), abs=5)
        assert s["running"] == pytest.approx(s["energy"]*r["prices"]["energy"] + s["pumps"]*r["prices"]["electricity"], abs=1)
        assert s["total"] == pytest.approx(s["invest"] + r["years"]*s["running"], abs=r["years"])
        assert b["running"] == pytest.approx(today["running"] - s["running"], abs=1)
        assert b["heat"] == pytest.approx(sum(x["after"] - x["before"] for x in b["rooms"]), abs=len(b["rooms"]))
        assert 0 < b["heat_topology"] < b["heat"]                # larger radiators bring the rest
        assert s["heat"] == pytest.approx(r["phi_HL"], rel=0.01)
        # heat = water times spread
        W = s["flow"]/1000*M3H*RHO_WATER*CP_WATER
        assert W*(s["supply"] - s["back"]) == pytest.approx(s["heat"], rel=0.02)
    if len(r["proposals"]) > 1:
        assert [p["state"]["total"] for p in r["proposals"]] == sorted(p["state"]["total"] for p in r["proposals"])


def test_no_benefit_is_invented_for_good_pipework():
    r = heating_topology(example("stadthaus_1905"))
    assert r["keep"] and not any(p["worth"] for p in r["proposals"])
    for p in r["proposals"]:
        assert p["benefit"]["against_keep"] < 0 and p["benefit"]["heat"] == 0 and p["tags"] == []


def test_a_hotter_supply_today_makes_the_saving_larger_but_not_that_of_the_pipes():
    b = from_dict(block_house())
    a, h = heating_topology(b), heating_topology(b, theta_today=80, pump_power=200)
    assert h["today"]["state"]["supply"] == 80
    assert h["today"]["state"]["pumps"] == pytest.approx(0.2*h["hours"], abs=1)
    x, y = a["proposals"][0]["benefit"], h["proposals"][0]["benefit"]
    assert y["running"] > x["running"] and y["topology"] == x["topology"]


def test_assumptions_name_what_was_asked():
    b = example("siedlungshaus_1928")
    r = heating_topology(b)
    origin = lambda r: {a["key"]: a["origin"] for a in r["assumptions"]}
    assert {origin(r)[k] for k in ("room", "pump_head", "theta_today", "closed", "costs")} == {"angenommen"}
    assert all(a["value"] and a["why"] for a in r["assumptions"])
    r = heating_topology(b, pump_head=3.0, closed=["Küche"], theta_today=70, costs={"rohr": 90})
    assert {origin(r)[k] for k in ("pump_head", "closed", "theta_today", "costs")} == {"angegeben"}
    assert next(a["value"] for a in r["assumptions"] if a["key"] == "pump_head") == "3,0 m"


def test_drawing_joins_the_places():
    r = found()
    for d in [r["today"]["drawing"], r["proposals"][0]["drawing"]]:
        for p in d:
            ends = {tuple(p["points"][0]), tuple(p["points"][-1])}
            assert ends == {tuple(r["places"][p["a"]]), tuple(r["places"][p["b"]])}
            for a, b in zip(p["points"], p["points"][1:], strict=False):       # along the axes, up only in place
                assert np.isclose(a[0], b[0], atol=0.02) or np.isclose(a[1], b[1], atol=0.02)
                assert a[2] == b[2] or a[:2] == b[:2]
    states = {p["state"] for p in r["proposals"][0]["drawing"]}
    assert "bleibt" in states and "neu" in states and GENERATOR in r["places"]


def test_page_interface():
    text = json.dumps(block_house())
    r = json.loads(tool("heating_topology", text, json.dumps({"source": "gas"})))
    assert "error" not in r and r["source"] == "gas" and r["today"]["state"]["factor"] < 1.12
    p = found()["proposals"][0]
    out = json.loads(design_file(text, json.dumps(p["change"])))
    assert yaml.safe_load(out["yaml"])["heating"]["circuits"][0]["strands"][0]["name"]
    for bad in ({"source": "holz"}, {"costs": {"gold": 1}}, {"years": 0}, {"pump_head": 0}, {"theta": 20}, {"theta_today": 200}, {"max_work": -1}):
        assert "error" in json.loads(tool("heating_topology", text, json.dumps(bad)))
    assert "error" in json.loads(tool("heating_topology", json.dumps({"name": "x", "rooms": []})))


def test_both_tools_count_the_same_electricity():
    b = from_dict(block_house())
    keep = heating_topology(b)["keep"]["state"]
    same = [d for d in heat_pump_design(b, household_price=0.32, most=50)["designs"]
            if d["theta_v"] == keep["theta_v"] and d["spread"] == keep["spread"] and not d["items"]["heizkoerper"]]
    assert same and same[0]["electricity"] == keep["energy"] and same[0]["spf_total"] == keep["spf_total"]
    assert same[0]["pumps"] == keep["pumps"] and same[0]["backup_share"] == keep["backup_share"] > 0


def test_less_water_through_the_generator_costs_electricity():
    b = from_dict(block_house())
    T = Topologies(b, pump_flow=0.8)
    o = T.balance(b, 7.0)
    assert o.flow_circuits > 0.8
    raised, usual = T.season(o, 7.0), Topologies(b).season(o, 7.0)
    # mixing at the separator: supply of the generator = return + spread times the ratio of the flows
    assert raised[0] - raised[1] == pytest.approx((o.theta_v - o.theta_r)*o.flow_circuits/0.8, rel=0.01)
    assert raised[2]["W"] > usual[2]["W"]


def test_change_from_gas_to_a_heat_pump():
    b, funding = from_dict(block_house()), {"date": "2027-03-01"}
    r = heating_topology(b, today_source="gas", today_price=0.12, funding=funding, devices={"waermepumpe": {"invest": 28000}})
    same = heating_topology(b)
    today, keep = r["today"]["state"], r["keep"]["state"]
    assert r["switched"] and not same["switched"] and same["today"]["state"]["device"] is None
    assert (today["source"], keep["source"]) == ("gas", "waermepumpe")
    assert today["factor"] < 1.12 < keep["factor"]
    assert today["energy_cost"] == pytest.approx(0.12*today["energy"], abs=1)
    assert (keep["energy"], keep["running"]) == (same["keep"]["state"]["energy"], same["keep"]["state"]["running"])       # the pipes do not know what was before
    d = device_cost("waermepumpe", keep["invest"], invest=28000, date="2027-03-01")
    assert keep["device"]["subsidy"] == pytest.approx(d["subsidy"], abs=1) and d["subsidy"] == pytest.approx(d["rate"]*kfw458_cost_cap(date="2027-03-01"))
    assert keep["device"]["paid"] == pytest.approx(28000 - d["subsidy"], abs=1)
    for s in (today, keep, r["proposals"][0]["state"]):
        assert s["total"] == pytest.approx(s["invest"] + s["device"]["paid"] + r["years"]*(s["running"] + s["device"]["maintenance"]), abs=r["years"] + 2)
    x = r["proposals"][0]
    assert x["benefit"]["topology"] == same["proposals"][0]["benefit"]["topology"]
    care = today["device"]["maintenance"] - x["state"]["device"]["maintenance"]
    assert x["benefit"]["payback"] == pytest.approx((x["state"]["invest"] + x["state"]["device"]["paid"])/(x["benefit"]["running"] + care), abs=0.2)
    assert r["renew"] == HEATINGS["gas"]["invest"]
    assert {"device", "funding", "today_price"} <= {a["key"] for a in r["assumptions"]}
    for bad in ({"today_source": "holz"}, {"devices": {"holz": {}}}, {"today_source": "gas", "today_price": 0}):
        with pytest.raises(ValueError):
            heating_topology(b, **bad)


@lru_cache(maxsize=1)
def joint():
    b = from_dict(block_house())
    return heat_pump_design(b, household_price=0.32), heat_pump_design(b, household_price=0.32, topology={})


def test_joint_search_is_never_worse_and_replaces_the_block():
    alone, both = joint()
    pick = lambda r, tag: next(d for d in r["designs"] if tag in d["tags"])
    assert alone["topology"] is None and both["topology"]["ways"] > 0
    assert pick(both, "guenstig")["total"] <= pick(alone, "guenstig")["total"]
    assert pick(both, "klein")["invest"] <= pick(alone, "klein")["invest"]
    gain = both["topology"]["small"]
    assert gain["other"] and gain["invest"] == pytest.approx(pick(alone, "klein")["invest"] - pick(both, "klein")["invest"], abs=1)
    d = pick(both, "klein")
    assert "hahnblock" in [c["kind"] for c in d["topology"]["changes"]]
    for d in both["designs"]:
        assert d["invest"] == pytest.approx(sum(d["items"].values()), abs=4)
        if d["topology"]:
            assert d["items"]["rohrwege"] == pytest.approx(sum(c["cost"] for c in d["topology"]["changes"]), abs=3) == d["topology"]["cost"]


def test_joint_designs_can_be_carried_out():
    _, both = joint()
    text = json.dumps(block_house())
    for d in both["designs"]:
        if not d["topology"]:
            continue
        new = from_dict(yaml.safe_load(json.loads(design_file(text, json.dumps(d["change"])))["yaml"]))
        o = heat_pump_balance(new, spread=d["spread"], power=both["power"])
        assert o.theta_v == pytest.approx(d["theta_v"], abs=0.1) and not any(x.short for x in o.balance.rows)
        assert max(s["R"] for s in segments(o.balance)) <= PIPE_FRICTION_OLD*1.01


def test_new_pipes_of_a_way_are_wide_enough_and_paid_once():
    T = topologies()
    # a radiator whose piece of pipe is new from end to end
    topo = next(t for t in T.neighbours(T.start) if t.separator == T.start.separator and (p := T.route(t)) and T.estimate(t)
                and any(not d for c in p[0].values() for _, _, d in c) and T.best(t))
    way = Way(T, topo, T.best(topo))
    assert way.fresh and way.cost == pytest.approx(sum(w.cost + COSTS["abzweig"] for w in way.new))
    o, pipes, _ = hydraulics(way.building, 5.0, T.hl, T.power, fresh=way.fresh)
    assert max(s["R"] for s in segments(o.balance) if s["emitter"] in way.fresh) <= PIPE_FRICTION_MAX*1.01
    assert way.fresh.isdisjoint(p["emitter"] for p in pipes)


def test_good_pipework_needs_no_other_ways():
    r = json.loads(tool("heat_pump_design", (DATA/"stadthaus_1905.yaml").read_text(encoding="utf-8"), json.dumps({"topology": {"max_work": 3000}})))
    assert r["topology"]["ways"] == 0 and not any(d["topology"] for d in r["designs"])
    assert "error" in json.loads(tool("heat_pump_design", json.dumps(block_house()), json.dumps({"topology": {"costs": {"gold": 1}}})))
