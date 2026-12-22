"""Room outlines: area by the shoelace formula, checks and floor plans to scale.

The test floor is an L-shaped living room of 5 x 4 m + 3 x 2 m = 26 m^2 with
a kitchen of 1.88 x 1.88 m in its notch, 0.12 m of wall in between (internal
dimensions)::

    y=6  +-----+  +--+
         |     |  |K |
    y=4  |     +--+--+
         | Wohnen     |
    y=0  +-----------+
        x=0   3      5
"""

import matplotlib
import pytest

matplotlib.use("Agg")

from homesweethome import plotting
from homesweethome.building import from_dict, polygon_area
from homesweethome.hauslabor import house_data
from homesweethome.heatload import heat_load

L_SHAPE = [[0, 0], [5, 0], [5, 4], [3, 4], [3, 6], [0, 6]]
KITCHEN = [[3.12, 4.12], [5, 4.12], [5, 6], [3.12, 6]]


def l_house(kitchen_outline=True, **wohnen):
    kitchen = {"name": "Kueche", "floor": "EG", "elements": [
        {"assembly": "aw", "area": 4.7, "to": "outside", "orientation": "E"},
        {"assembly": "aw", "area": 4.7, "to": "outside", "orientation": "N"},
        {"assembly": "iw", "area": 9.4, "to": "Wohnen"}]}
    if kitchen_outline:
        kitchen["outline"] = KITCHEN
    else:
        kitchen["area"] = 3.53
    room = {"name": "Wohnen", "floor": "EG", "height": 2.5, "outline": L_SHAPE, "elements": [
        {"assembly": "aw", "area": 10.25, "to": "outside", "orientation": "S"},
        {"assembly": "fenster", "to": "outside", "orientation": "S"},
        {"assembly": "aw", "area": 15.0, "to": "outside", "orientation": "W"},
        {"assembly": "aw", "area": 17.5, "to": "outside", "orientation": "N"},
        {"assembly": "iw", "area": 10.0, "to": "Kueche"},
        {"assembly": "boden", "area": 26.0, "to": "ground"}]}
    room.update(wohnen)
    return from_dict({
        "name": "L-Haus", "location": {"theta_e": -12.0, "theta_me": 9.5},
        "ground": {"area": 30.0, "perimeter": 22.0},
        "assemblies": {"aw": {"U": 1.0}, "iw": {"U": 2.0}, "fenster": {"window": {"width": 2.0, "height": 1.3, "glazing": "zweifach", "frame": "kunststoff"}}, "boden": {"U": 1.0}},
        "rooms": [room, kitchen]})


def test_shoelace_area_of_the_l():
    # 5*4 + 3*2 = 26 m^2, positive counter-clockwise, negative clockwise
    assert polygon_area(L_SHAPE) == pytest.approx(26.0)
    assert polygon_area(L_SHAPE[::-1]) == pytest.approx(-26.0)
    # a closed outline (first corner repeated) gives the same area
    b = l_house(outline=L_SHAPE + [[0, 0]])
    assert b.room("Wohnen").area == pytest.approx(26.0)


def test_area_from_outline_and_check():
    b = l_house()
    assert b.room("Wohnen").area == pytest.approx(26.0)
    assert b.room("Kueche").area == pytest.approx(1.88*1.88)
    assert b.check() == []
    # an area 10 % off the outline is reported, 2 % is not
    assert any("outline" in i for i in l_house(area=28.6).check())
    assert l_house(area=26.5).check() == []
    with pytest.raises(ValueError):
        l_house(outline=[[0, 0], [1, 1]])


def test_outline_changes_no_heat_load():
    # the calculation uses areas only: the same room given by its area loses the same heat
    with_outline = heat_load(l_house())
    room = dict(area=26.0, outline=None)
    without = heat_load(l_house(**room))
    assert with_outline.phi_HL == pytest.approx(without.phi_HL)


def test_floor_geometry_to_scale():
    b = l_house()
    g = plotting.floor_geometry(b.rooms)
    assert g["scaled"] and g["width"] == pytest.approx(5.0) and g["height"] == pytest.approx(6.0)
    w = g["rooms"]["Wohnen"]
    assert polygon_area(w["poly"]) == pytest.approx(26.0)        # counter-clockwise
    # edges S, E, the two of the notch (towards the kitchen), N, W
    assert w["outer"] == [True, True, False, False, True, True]
    assert g["rooms"]["Kueche"]["outer"] == [False, True, True, False]
    # the label sits in the wide part, about 2 m from the nearest walls
    from matplotlib.path import Path
    assert Path(w["poly"]).contains_point(w["label"])
    assert w["clear"] == pytest.approx(4.0, abs=0.5)
    # the south window (2.6 m^2, 1.3 m high: 2 m wide) in the middle of the 5 m south wall
    (x0, y0, x1, y1), = w["windows"]
    assert (y0, y1) == (0.0, 0.0)
    assert (x0, x1) == pytest.approx((1.5, 3.5))


def test_schematic_when_a_room_has_no_outline():
    b = l_house(kitchen_outline=False)
    g = plotting.floor_geometry(b.rooms)
    assert not g["scaled"]
    assert g["width"]**2 == pytest.approx(sum(r.area for r in b.rooms))
    for r in b.rooms:
        assert abs(polygon_area(g["rooms"][r.name]["poly"])) == pytest.approx(r.area, rel=1e-4)


def test_house_data_and_plot():
    import matplotlib.pyplot as plt
    b = l_house()
    fl, = house_data(b, simulate_reference=False)["floors"]
    assert fl["scaled"] and fl["width"] == 5.0 and fl["height"] == 6.0
    w = next(r for r in fl["rooms"] if r["name"] == "Wohnen")
    assert w["rect"] == [0.0, 0.0, 5.0, 6.0] and len(w["poly"]) == 6 and len(w["marks"]) == 1
    fig = plotting.plot_floor_plans(b, {"Wohnen": 1.0, "Kueche": 2.0}, label="x")
    assert len(fig.axes[0].patches) >= 2
    plt.close(fig)


def test_storeys_share_one_frame_and_show_the_lower_extension():
    import matplotlib.pyplot as plt
    from homesweethome.typology import quick_house
    for side in "NSEW":
        b = from_dict(quick_house(1965, 10, 9, annex={"width": 4, "depth": 3, "side": side}))
        low, high = house_data(b, simulate_reference=False)["floors"]
        rect = {r["name"]: r["rect"] for f in (low, high) for r in f["rooms"]}
        assert (low["width"], low["height"]) == (high["width"], high["height"])
        assert rect["Geschoss 1"] == rect["Geschoss 2"]          # one above the other
        assert low["below"] == [] and [q["name"] for q in high["below"]] == ["Anbau 1"]
        # lower left inner corner of the extension relative to that of the house, by hand
        dx, dy = (rect["Anbau 1"][i] - rect["Geschoss 1"][i] for i in (0, 1))
        x0, y0 = {"N": (3.35, 9.0), "S": (3.35, -2.65), "E": (10.0, 2.85), "W": (-2.65, 2.85)}[side]
        assert (dx, dy) == pytest.approx((x0 - 0.35, y0 - 0.35)), side
        # the wall of the house between the two is a partition, beside it an outside wall
        g = next(r for r in low["rooms"] if r["name"] == "Geschoss 1")
        assert len(g["outer"]) == 6 and g["outer"].count(False) == 1
        a = next(r for r in low["rooms"] if r["name"] == "Anbau 1")
        assert a["outer"].count(False) == 1 and len(g["marks"]) == 4 and len(a["marks"]) == 3
    fig = plotting.plot_floor_plans(b)
    assert any("darunter" in t.get_text() for t in fig.axes[1].texts)
    plt.close(fig)


def test_outline_share_is_part_of_the_area():
    assert l_house(outline_share=0.8).room("Wohnen").area == pytest.approx(0.8*26.0)
    assert l_house(area=0.8*26.0, outline_share=0.8).check() == []
    assert any("outline" in i for i in l_house(area=26.0, outline_share=0.8).check())
