"""One-pipe valve block and hydraulic separator in the building file, the balancing and the form."""

import json
from pathlib import Path

import pytest
import yaml

import homesweethome
from homesweethome.building import from_dict
from homesweethome.constants import CP_WATER, ONEPIPE_KVS, ONEPIPE_SHARE, RHO_WATER
from homesweethome.heatload import heat_load
from homesweethome.heating_form import read_form, reroute, to_yaml, write_form
from homesweethome.hvac.hydraulics import M3H, Pipe, separator_mixing
from homesweethome.hvac.placement import heat_pump_balance, move_generator, segments
from homesweethome.hvac.system import balance, room_supply, system_from_dict
from homesweethome.planning import heat_pump_circuits

W = RHO_WATER*CP_WATER*M3H
DATA = Path(homesweethome.__file__).parent/"data"/"buildings"/"siedlungshaus_1928.yaml"


def book_house(share=1/3, separator=True):
    """The 1928 house piped like the system of the book: unit in the upper storey, the radiator of the
    child's room on a one-pipe block whose bypass feeds the attic."""
    d = yaml.safe_load(DATA.read_text(encoding="utf-8"))
    floor = d["heating"]["circuits"][1]
    d["heating"] = {"generator": "OG", "separator": separator, "circuits": [
        {"name": "Heizkörper", "theta_v": 70, "theta_r": 55, "strands": [
            {"name": "OG", "emitters": [["Schlafen", 4, 0.02], ["Bad Heizkörper", 4], ["Flur OG Heizkörper", 4]]},
            {"name": "EG", "emitters": [["Wohnen 1", 5, 0.02], ["Wohnen 2", 4], ["Essen", 4], ["Küche", 4], ["Flur EG", 4]]},
            {"name": "DG", "emitters": [{"emitter": "Kind", "length": 6, "d": 0.02, "onepipe": share, "kvs": 1.8},
                                        ["Zimmer DG West 1", 5], ["Zimmer DG West 2", 4], ["Zimmer DG Ost 1", 4],
                                        ["Zimmer DG Ost 2", 4, 0.016]]}]}, floor]}
    return d


ATTIC = ["Zimmer DG West 1", "Zimmer DG West 2", "Zimmer DG Ost 1", "Zimmer DG Ost 2"]


def test_block_by_hand():
    """All water for the attic passes the block; behind it the supply is colder by Phi/(rho c Q)."""
    b = balance(from_dict(book_house()))
    kind, attic = b.row("Kind"), [b.row(n) for n in ATTIC]
    through = sum(r.flow for r in attic)
    assert kind.onepipe and kind.theta_v == 70
    assert kind.flow <= through/3*(1 + 1e-6)
    for r in attic:
        assert r.theta_v == pytest.approx(70 - kind.phi/(W*through), abs=1e-4)
        assert r.phi_out == pytest.approx(W*r.flow*(r.theta_v - r.theta_r), rel=1e-6)
    # its flow is not counted twice, and the pipe before it carries the water of the attic
    assert b.flow["Heizkörper"] == pytest.approx(sum(r.flow for r in b.rows if r.circuit == "Heizkörper") - kind.flow)
    seg = next(s for s in segments(b) if s["emitter"] == "Kind")
    assert seg["flow"] == pytest.approx(through)
    # pressure on the way to the first radiator behind: pipes there and back and the block (Q/kvs)^2
    pipes = 2*(Pipe(6, 0.02).dp(through*M3H) + Pipe(5, 0.02).dp(through*M3H)) + 1e5*(through/1.8)**2
    branch = Pipe(3.0, 0.013, zeta=6.0).dp(attic[0].flow*M3H)
    assert attic[0].dp_path == pytest.approx(pipes + branch, rel=1e-9)


@pytest.mark.parametrize("share", [0.1, 1/3, 0.6])
def test_network_confirms_the_balance(share):
    """The solved network gives every radiator the heat of the balancing, also with little water in the block."""
    b = balance(from_dict(book_house(share)))
    net = b.network().solve()
    for r in b.rows:
        assert -net.heat[r.emitter.name] == pytest.approx(r.phi_out, rel=0.01)


def test_small_share_needs_more_water():
    """With 10 % through the radiator the attic has to take more water than its rooms need."""
    low, usual = (balance(from_dict(book_house(s))) for s in (0.1, 0.6))
    assert sum(low.row(n).flow for n in ATTIC) > 1.5*sum(usual.row(n).flow for n in ATTIC)
    assert low.row("Kind").phi_out == pytest.approx(low.row("Kind").phi)
    assert low.row(ATTIC[0]).phi_out > 1.02*low.row(ATTIC[0]).phi
    assert usual.row(ATTIC[0]).phi_out == pytest.approx(usual.row(ATTIC[0]).phi)


def test_heat_pump_supply_covers_the_rooms_behind():
    """The supply rises until the attic is warm too: need of the room plus the drop at the block."""
    b = from_dict(book_house())
    x = heat_pump_balance(b, spread=7.0)
    room = b.room("Zimmer DG West")
    phi = next(r.phi_HL for r in heat_load(b).rooms if r.name == room.name)
    need = room_supply(phi, room.theta, room.emitters, 7.0)
    kind = x.balance.row("Kind")
    drop = kind.phi_out/(W*sum(x.balance.row(n).flow for n in ATTIC))
    assert x.room.startswith("Zimmer DG") and drop > 1
    assert x.theta_v == pytest.approx(need + drop, abs=0.05)


def test_separator():
    """The unit's pump only pushes the water through its own line; too little of it cools the supply."""
    with_, without = (heat_pump_balance(from_dict(book_house(separator=s)), flow_min=0.5) for s in (True, False))
    assert with_.separator and not without.separator
    assert with_.dp_needed == pytest.approx(with_.dp_line) and without.dp_needed > with_.dp_needed
    assert with_.theta_mixed == pytest.approx(separator_mixing(with_.theta_v, with_.theta_r, 0.5, with_.flow_circuits))
    assert with_.theta_mixed < with_.theta_v - 3 and without.theta_mixed == without.theta_v
    r = heat_pump_circuits(from_dict(book_house()), power=15)
    assert r["separator_file"] and r["circuits"][0]["strands"][2]["rows"][0]["onepipe"] == 0.33
    assert "Hahnblock" in balance(from_dict(book_house())).table()


def test_block_keeps_its_direction():
    """A generator in another storey gets a longer feeder, the block still feeds the attic."""
    b = move_generator(from_dict(book_house()), "EG")
    s = next(s for s in b.heating.circuits[0].strands if s.name == "DG")
    assert [t.emitter for t in s.taps] == ["Kind"] + ATTIC and s.taps[0].length == pytest.approx(6 + 3.0)


def test_description():
    tap = lambda **k: {"circuits": [{"name": "H", "theta_v": 70, "theta_r": 55, "strands": [
        {"emitters": [{"emitter": "A", "length": 3, **k}, ["B", 2]]}]}]}
    a = system_from_dict(tap(onepipe=True)).circuits[0].strands[0].taps[0]
    assert (a.onepipe, a.kvs) == (ONEPIPE_SHARE, ONEPIPE_KVS)
    with pytest.raises(ValueError, match="below 1"):
        system_from_dict(tap(onepipe=1.2))
    last = tap()
    last["circuits"][0]["strands"][0]["emitters"][1] = {"emitter": "B", "length": 2, "onepipe": 0.3}
    with pytest.raises(ValueError, match="behind it"):
        system_from_dict(last)
    ring = tap(onepipe=0.3)
    ring["circuits"][0]["strands"][0]["layout"] = "tichelmann"
    with pytest.raises(ValueError, match="zweirohr"):
        system_from_dict(ring)


def test_form():
    """The form keeps block and separator, and its errors name the place."""
    d = book_house()
    form = json.loads(json.dumps(read_form(d)))
    assert form["separator"] and form["circuits"][0]["strands"][2]["rows"][0]["onepipe"] == pytest.approx(1/3)
    back = yaml.safe_load(to_yaml(write_form(d, form)))
    assert heat_pump_circuits(from_dict(back), power=15) == heat_pump_circuits(from_dict(d), power=15)
    assert reroute(d, form, "EG")["separator"]
    rows = form["circuits"][0]["strands"][2]["rows"]
    rows[-1]["onepipe"] = 0.35
    with pytest.raises(ValueError, match="DG, 5. Heizfläche .*Rest des Strangs"):
        write_form(d, form)
    rows[-1]["onepipe"] = 0
    form["circuits"][0]["strands"][2]["layout"] = "tichelmann"
    with pytest.raises(ValueError, match="Tichelmann"):
        write_form(d, form)
