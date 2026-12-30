import numpy as np
import pytest

from homesweethome.building import construction, example, from_dict
from homesweethome.constants import N_MIN
from homesweethome.heatload import heat_load, u_ground_slab, unheated_temperatures


def one_room(**extra):
    d = {
        "name": "Test", "location": {"theta_e": -10.0, "theta_me": 10.0},
        "n50": 3.0, "shielding": "moderate", "delta_U_tb": 0.1,
        "assemblies": {"wand": {"U": 1.0}, "fenster": {"U": 2.0}},
        "rooms": [{"name": "R", "use": "wohnen", "area": 20.0, "height": 2.5, "elements": [
            {"assembly": "wand", "area": 10.0, "to": "outside"},
            {"assembly": "fenster", "area": 2.0, "to": "outside", "opening": True}]}],
    }
    d.update(extra)
    return from_dict(d)


def test_single_room_by_hand():
    r = heat_load(one_room()).rooms[0]
    # transmission (10*1.1 + 2*2.1) W/K * 30 K
    assert np.isclose(r.phi_T, (11.0 + 4.2)*30)
    # infiltration 2*50*3*0.02 = 6 m3/h < minimum 0.5*50 = 25 m3/h
    assert np.isclose(r.V_inf, 6.0) and np.isclose(r.V_min, 25.0)
    assert np.isclose(r.phi_V, 0.34*25*30)


def test_leaky_room_infiltration_wins():
    r = heat_load(one_room(n50=15.0)).rooms[0]
    assert np.isclose(r.V_inf, 2*50*15*0.02)
    assert np.isclose(r.phi_V, 0.34*30*30)


def test_neighbour_rooms_exchange_symmetrically():
    d = {
        "location": {"theta_e": -10.0, "theta_me": 10.0},
        "assemblies": {"iw": {"U": 2.0}},
        "rooms": [
            {"name": "A", "use": "wohnen", "area": 10.0, "elements": [{"assembly": "iw", "area": 10.0, "to": "B"}]},
            {"name": "B", "use": "bad", "area": 10.0, "elements": [{"assembly": "iw", "area": 10.0, "to": "A"}]}],
    }
    hl = heat_load(from_dict(d))
    a, b = hl.rooms
    assert np.isclose(a.phi_T, -80.0) and np.isclose(b.phi_T, 80.0)
    # heat between heated rooms does not count for the building
    assert hl.phi_T == 0.0


def test_hall_inside_dwelling_warm_stairwell_cool():
    # DIN/TS 12831-1, table 32: hall in the dwelling 20 degC, common stairwell 15 degC;
    # 10 m2 of U = 2 between them carry 2*10*(20 - 15) = 100 W
    d = {
        "location": {"theta_e": -10.0, "theta_me": 10.0},
        "assemblies": {"iw": {"U": 2.0}},
        "rooms": [
            {"name": "Flur", "use": "flur", "area": 10.0, "elements": [{"assembly": "iw", "area": 10.0, "to": "TH"}]},
            {"name": "TH", "use": "treppenhaus", "area": 10.0,
             "elements": [{"assembly": "iw", "area": 10.0, "to": "Flur"}]}],
    }
    flur, th = heat_load(from_dict(d)).rooms
    assert (flur.theta, th.theta) == (20.0, 15.0)
    assert np.isclose(flur.phi_T, 100.0) and np.isclose(th.phi_T, -100.0)


def test_ground_slab_iso_13370_by_hand():
    # B' = 5 m, R_f = 0: d_t = 0.3 + 2*(0.17 + 0.04) = 0.72 m < B'
    U = u_ground_slab(100.0, 40.0, 0.0, wall_thickness=0.3)
    assert np.isclose(U, 4/(5*np.pi + 0.72)*np.log(5*np.pi/0.72 + 1))
    # well insulated: d_t > B'
    U2 = u_ground_slab(100.0, 40.0, 5.0, wall_thickness=0.3)
    dt = 0.3 + 2*(0.17 + 5.0 + 0.04)
    assert np.isclose(U2, 2/(0.457*5 + dt))


def test_ground_loss_uses_annual_mean():
    d = {
        "location": {"theta_e": -10.0, "theta_me": 10.0},
        "ground": {"area": 100.0, "perimeter": 40.0, "wall_thickness": 0.3},
        "assemblies": {"boden": {"U": 1/0.17}},     # R_f = 0
        "rooms": [{"name": "R", "area": 100.0, "elements": [{"assembly": "boden", "area": 100.0, "to": "ground"}]}],
    }
    r = heat_load(from_dict(d)).rooms[0]
    U = u_ground_slab(100.0, 40.0, 0.0, 0.3)
    # f_g1 f_g2 A U (theta_i - theta_e) = 1.45 A U (theta_i - theta_me)
    assert np.isclose(r.phi_T, 1.45*100*U*(20 - 10))


def test_example_house_and_retrofit():
    b = example()
    assert b.check() == []
    hl = heat_load(b)
    assert 90 < hl.specific < 160            # unrenovated 1960s house
    assert hl.sum_rooms >= hl.phi_HL - 1e-6
    wall = construction("aussenwand", {"layers": [["kalkputz", 0.015], ["hlz_1400", 0.30],
                                                  ["eps_035", 0.14], ["kunstharzputz", 0.005]]})
    better = b.with_constructions({"aussenwand": wall}, n50=3.0)
    assert heat_load(better).phi_HL < 0.8*hl.phi_HL
    # the original is untouched
    assert np.isclose(heat_load(b).phi_HL, hl.phi_HL)
    # partitions appear once in the graph
    edges = b.graph()
    pairs = [tuple(sorted(e[:2])) for e in edges if e[1] not in ("outside", "ground", "unheated")]
    assert len(pairs) == len(set(pairs))


def test_unheated_needs_b_u():
    d = {"location": {}, "assemblies": {"d": {"U": 1.0}},
         "rooms": [{"name": "R", "area": 10.0, "elements": [{"assembly": "d", "area": 10.0, "to": "unheated"}]}]}
    b = from_dict(d)
    assert b.check()
    with pytest.raises(ValueError):
        heat_load(b)


def test_height_factor_raises_infiltration_of_high_rooms():
    # hand calculation: V = 50 m3, n50 = 4, e = 0.02 (moderate, one opening):
    # V_inf = 2*50*4*0.02 = 8 m3/h; at 12 m above ground eps = 1.2 -> 9.6 m3/h
    def house(elevation):
        d = {
            "location": {"theta_e": -10.0, "theta_me": 10.0},
            "n50": 4.0, "shielding": "moderate",
            "assemblies": {"aw": {"U": 1.0}, "fe": {"U": 1.3}},
            "rooms": [{"name": "A", "use": "wohnen", "area": 20.0, "height": 2.5, "n_min": 0.1,
                       "elements": [{"assembly": "aw", "area": 10.0, "to": "outside"},
                                    {"assembly": "fe", "area": 2.0, "to": "outside", "opening": True}]}],
        }
        if elevation is not None:
            d["rooms"][0]["elevation"] = elevation
        return from_dict(d)
    assert heat_load(house(None)).rooms[0].V_inf == pytest.approx(8.0)
    assert heat_load(house(4.0)).rooms[0].V_inf == pytest.approx(8.0)
    assert heat_load(house(12.0)).rooms[0].V_inf == pytest.approx(9.6)


def test_unheated_room_settles_between_its_neighbours():
    # store room K (unheated, no theta of its own) between living room A (20 degC)
    # and outside (-10 degC): partition 10 m2 x 2.0 = 20 W/K, outer wall 5 m2 x 1.0
    # = 5 W/K, air 0.34*0.5*12.5 = 2.125 W/K.
    # theta_K = (20*20 + 7.125*(-10))/27.125 = 12.12 degC; heat through the
    # partition 20*(20 - 12.12) = 157.6 W.
    d = {
        "location": {"theta_e": -10.0, "theta_me": 10.0},
        "assemblies": {"iw": {"U": 2.0}, "aw": {"U": 1.0}},
        "rooms": [
            {"name": "A", "use": "wohnen", "area": 10.0, "n_min": 0.0,
             "elements": [{"assembly": "iw", "area": 10.0, "to": "K"}]},
            {"name": "K", "use": "abstell", "heated": False, "area": 5.0, "n_min": 0.5,
             "elements": [{"assembly": "aw", "area": 5.0, "to": "outside"}]}],
    }
    b = from_dict(d)
    th = unheated_temperatures(b)
    assert th["K"] == pytest.approx((400 - 71.25)/27.125)
    hl = heat_load(b)
    assert hl.rooms[0].phi_T == pytest.approx(20*(20 - th["K"]))
    assert b.check() == []
    # a theta given in the file wins
    d["rooms"][1]["theta"] = 5.0
    assert unheated_temperatures(from_dict(d)) == {}
    assert heat_load(from_dict(d)).rooms[0].phi_T == pytest.approx(20*15.0)


def test_kitchen_and_bathroom_have_the_air_change_of_the_other_rooms():
    # DIN/TS 12831-1:2020; the 2003 edition had 1.5
    assert {N_MIN[u] for u in ("wohnen", "kueche", "bad", "wc")} == {0.5}
