"""The heating circuits in space: places against the rooms, pipes against the strands and the balancing."""

import json

import numpy as np
import pytest

from homesweethome.building import example, from_dict
from homesweethome.hauslabor import house_data
from homesweethome.heating3d import PIPE_GAP, heating_3d
from homesweethome.hvac.placement import floor_levels
from homesweethome.hvac.system import balance
from homesweethome.model3d import building_3d
from homesweethome.plotting import _inside
from homesweethome.typology import quick_house

HOUSES = ("einfamilienhaus_1965", "siedlungshaus_1928", "einfamilienhaus_1995", "stadthaus_1905", "fertighaus_1975")


@pytest.fixture(scope="module", params=HOUSES)
def house(request):
    b = example(request.param)
    return b, building_3d(b), heating_3d(b)


def _floors(m, room):
    return [np.array(f["p"])[:, :2] for f in m["faces"] if f["kind"] == "floor" and f["room"] == room]


def test_every_emitter_stands_in_its_room(house):
    b, m, h = house
    assert {e["name"] for e in h["emitters"]} == {e.name for r in b.rooms for e in r.emitters}
    levels = floor_levels(b)
    for e in h["emitters"]:
        room = b.room(e["room"])
        if e["box"] is None:
            assert e["kind"] == "fussbodenheizung"
            continue
        box = np.array(e["box"])
        assert all(any(_inside(q[None, :2], p)[0] for p in _floors(m, e["room"])) for q in box), e["name"]
        z = box[:, 2] - levels[room.floor]
        assert 0 < z.min() < z.max() < room.height


def test_radiators_of_a_room_do_not_overlap(house):
    _, _, h = house
    boxes = [(e["room"], np.array(e["box"])) for e in h["emitters"] if e["box"]]
    for i, (r, p) in enumerate(boxes):
        for q_room, q in boxes[:i]:
            if q_room == r:
                assert (p.max(axis=0) < q.min(axis=0)).any() or (q.max(axis=0) < p.min(axis=0)).any(), r


def test_pipes_run_along_the_axes_and_hang_together(house):
    _, _, h = house
    for p in h["pipes"]:
        d = np.abs(np.diff(np.array(p["p"])[:, :3], axis=0))
        assert ((d > 2e-3).sum(axis=1) <= 1).all(), p       # one direction at a time
    for i, _ in enumerate(h["strands"]):
        supply = [p["p"] for p in h["pipes"] if p["strand"] == i and p["kind"] == "supply"]
        for a, b in zip(supply, supply[1:], strict=False):
            assert a[-1] == b[0]
        gx, gy, gz = h["generator"]["p"]
        assert np.hypot(supply[0][0][0] - gx, supply[0][0][1] - gy) < 0.3
        # all the water comes back to the generator
        ends = [p["p"][-1] for p in h["pipes"] if p["strand"] == i and p["kind"] == "return"]
        start = supply[0][0]
        assert [round(start[0] + PIPE_GAP, 3), round(start[1] - PIPE_GAP, 3), *start[2:]] in ends


def test_temperatures_are_those_of_the_balancing(house):
    b, _, h = house
    res = balance(b)
    for e in h["emitters"]:
        r = res.row(e["name"])
        assert e["theta_v"] == pytest.approx(r.theta_v, abs=0.06)
        assert e["theta_r"] == pytest.approx(r.theta_r, abs=0.06)
    # the return that reaches the generator is the mixture of its strand
    for i, s in enumerate(h["strands"]):
        rs = [r for r in res.rows if r.strand == s["name"] and r.circuit == s["circuit"]]
        back = [p["theta"][0] for p in h["pipes"] if p["strand"] == i and p["kind"] == "return"]
        want = res.rings[s["circuit"], s["name"]].theta_r if s["layout"] == "einrohr" else \
            sum(r.flow*r.theta_r for r in rs)/sum(r.flow for r in rs)
        assert back[-1] == pytest.approx(want, abs=0.06)


def test_storey_of_the_generator():
    b = example("einfamilienhaus_1995")
    h = heating_3d(b)
    assert h["generator"]["floor"] == "KG" and h["generator"]["p"][2] == -2.5 and not h["generator"]["assumed"]
    b.heating.generator = "OG"
    g = heating_3d(b)["generator"]
    assert g["room"] == "Flur OG" and g["p"][2] == pytest.approx(2.8)
    b.heating.generator = ""
    g = heating_3d(b)["generator"]
    assert g["assumed"] and g["floor"] == "EG"      # the file lists no rooms in the cellar


def test_no_circuits_no_pipes():
    b = example("einfamilienhaus_1965")
    b.heating = None
    assert heating_3d(b) is None
    assert heating_3d(from_dict(quick_house(1965, 10, 9))) is None


def test_house_data_carries_the_circuits():
    d = house_data(example("siedlungshaus_1928"), simulate_reference=False)
    assert json.loads(json.dumps(d["heating3d"])) == d["heating3d"]
