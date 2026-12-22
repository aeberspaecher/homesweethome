"""Default U-values by age class and the quick building model."""

import pytest

from homesweethome.building import from_dict
from homesweethome.heatload import heat_load
from homesweethome.typology import AGE_CLASSES, age_class, components, default_u, default_window_g, quick_house


def test_age_class_boundaries():
    assert age_class(1900) == 0 and age_class(1918) == 0 and age_class(1919) == 1
    assert age_class(1968) == 3 and age_class(1969) == 4
    assert age_class(2001) == 7 and age_class(2002) == 8 and age_class(2030) == 8
    assert len(AGE_CLASSES) == 9


def test_values_from_the_table():
    # spot checks against Tabelle 2 and 3 of the 2020 rules
    assert default_u("aw_vollziegel_dick", 1910) == 1.5
    assert default_u("aw_hochlochziegel", 1965) == 1.4
    assert default_u("decke_holz", 1975) == 0.60
    assert default_u("kd_beton", 1955) == 2.3
    assert default_u("fenster_holz", 1970) == 2.7
    assert default_u("fenster_kunststoff", 1998) == 1.9
    assert default_u("tuer_metall", 1930) == 4.0
    with pytest.raises(ValueError):
        default_u("aw_vollziegel_dick", 1965)        # no value after 1957


def test_groups():
    walls = components("aussenwand")
    assert "aw_fachwerk_lehm" in walls and "dach_holz" not in walls


def test_quick_house_geometry_and_heat_load():
    L, W, h, storeys = 12.0, 9.0, 2.8, 2
    d = quick_house(1965, L, W, storeys=storeys, storey_height=h, window_share=0.2)
    b = from_dict(d)
    facade = sum(e.area for r in b.rooms for e in r.elements if e.to == "outside" and e.tilt != 0)
    assert facade == pytest.approx(storeys*2*(L + W)*h, abs=0.05)
    windows = sum(e.area for r in b.rooms for e in r.elements if e.construction.name == "fenster")
    assert windows == pytest.approx(0.2*storeys*2*(L + W)*h, abs=0.05)
    assert b.constructions["aussenwand"].U == 1.4
    assert heat_load(b).phi_HL > 0


def test_quick_house_overrides_and_cellar():
    d = quick_house(1930, 10, 10, wall="aw_vollziegel_dick", floor="kd_holz", floor_kind="keller",
                    U={"window": 1.3})
    assert d["assemblies"]["fenster"]["U"] == 1.3
    assert d["assemblies"]["aussenwand"]["U"] == 1.5
    assert "ground" not in d
    b = from_dict(d)
    assert any(e.to == "unheated" and e.b_u == 0.5 for e in b.rooms[0].elements)


def test_quick_house_windows_let_the_sun_in():
    # uncoated double glazing (U_w = 2.7): g = 0.7*0.76 = 0.532, rounded 0.53
    d = quick_house(1965, 10.0, 10.0)
    assert d["assemblies"]["fenster"]["g"] == 0.53
    # triple glazing: 0.7*0.5 = 0.35; an explicit g wins
    assert default_window_g(0.8) == 0.35
    assert quick_house(1965, 10.0, 10.0, window_g=0.2)["assemblies"]["fenster"]["g"] == 0.2


# --- extension (Anbau) that is lower than the house -------------------------------------------
def _areas(b, room, name):
    return {e.orientation or e.to: e.area for e in b.room(room).elements if e.construction.name == name}


def test_annex_areas_by_hand():
    # house 10 x 9 m, 2 storeys of 2.9 m; extension 4 m wide and 3 m deep, 1 storey, north side
    d = quick_house(1965, 10, 9, storeys=2, window_share=0.1, annex={"width": 4, "depth": 3, "side": "N"})
    b = from_dict(d)
    assert b.check() == []
    assert [r.name for r in b.rooms] == ["Geschoss 1", "Geschoss 2", "Anbau 1"]
    # ground floor north: (10 - 4) m left, less 10 % windows and the door of 2 m^2
    assert _areas(b, "Geschoss 1", "aussenwand")["N"] == pytest.approx(6*2.9*0.9 - 2.0, abs=0.01)
    # upper floor: the wall above the extension is an outside wall again
    assert _areas(b, "Geschoss 2", "aussenwand")["N"] == pytest.approx(10*2.9*0.9, abs=0.01)
    # the extension: N 4 m, E and W 3 m each, nothing to the south, own roof and floor of 12 m^2
    assert _areas(b, "Anbau 1", "anbau_wand") == pytest.approx({"N": 10.44, "E": 7.83, "W": 7.83})
    assert _areas(b, "Anbau 1", "anbau_flachdach") == {"outside": 12.0}
    assert _areas(b, "Anbau 1", "anbau_boden") == {"ground": 12.0}
    assert _areas(b, "Anbau 1", "trennwand") == {"Geschoss 1": pytest.approx(11.6)}
    assert _areas(b, "Geschoss 1", "trennwand") == {"Anbau 1": pytest.approx(11.6)}
    # exposed perimeter of the slab: 2 (10 + 9) + 2*3 m, area 90 + 12 m^2
    assert b.ground["area"] == 102.0 and b.ground["perimeter"] == 44.0
    # floor area: 85 % of the inside (4 - 0.7) x (3 - 0.35) m
    assert b.room("Anbau 1").area == pytest.approx(0.85*3.3*2.65, abs=0.01)
    # inner surface on both sides: 1/(1/1.4 + 0.13 - 0.04) = 1.243
    assert b.constructions["trennwand"].U == pytest.approx(1.243, abs=1e-3)


def test_annex_partition_loses_no_heat_and_the_envelope_adds_up():
    a = {"width": 4, "depth": 3, "side": "E", "position": "S"}
    with_annex = heat_load(from_dict(quick_house(1965, 10, 9, window_share=0.1, annex=a)))
    room = next(r for r in with_annex.rooms if r.name == "Anbau 1")
    assert room.H_ij == pytest.approx(0.0)
    # transmission of the extension by hand to outside: facade 29 m^2 (10 % windows), roof 12 m^2, 32 K
    facade = (4 + 2*3)*2.9
    H = 0.9*facade*(1.4 + 0.1) + 0.1*facade*(2.7 + 0.1) + 12*(1.3 + 0.1)
    assert room.H_ie == pytest.approx(H, rel=1e-3)


def test_annex_attic_cellar_and_own_year():
    a = {"width": 5, "depth": 4, "storeys": 2, "side": "W", "year": 1998, "roof_kind": "dachboden",
         "floor_kind": "keller", "wall": "aw_hochlochziegel"}
    b = from_dict(quick_house(1930, 10, 9, storeys=3, wall="aw_vollziegel_dick", annex=a))
    assert b.constructions["aussenwand"].U == 1.5 and b.constructions["anbau_wand"].U == 0.5
    assert b.constructions["anbau_decke"].U == 0.30 and b.constructions["anbau_boden"].U == 0.60
    assert [e.b_u for e in b.room("Anbau 2").elements if e.construction.name == "anbau_decke"] == [0.9]
    assert not any(e.construction.name == "anbau_decke" for e in b.room("Anbau 1").elements)
    assert b.ground["area"] == 90.0 and b.ground["perimeter"] == 38.0 - 5.0      # the house alone
    with pytest.raises(ValueError):      # no solid brick after 1957 in the table
        quick_house(1930, 10, 9, wall="aw_vollziegel_dick", annex={"width": 5, "depth": 4, "year": 1998})


@pytest.mark.parametrize("wrong", [{"storeys": 3}, {"width": 10.5}, {"side": "NW"}, {"position": "N"},
                                   {"depth": 0.5}, {"roof_kind": "reet"}, {"hoehe": 3}])
def test_annex_that_does_not_fit(wrong):
    with pytest.raises(ValueError):
        quick_house(1965, 10, 9, storeys=2, annex={"width": 4, "depth": 3, **wrong})


def test_door_moves_when_the_annex_covers_the_north_wall():
    b = from_dict(quick_house(1965, 10, 9, annex={"width": 10, "depth": 3, "side": "N"}))
    assert _areas(b, "Geschoss 1", "tuer") == {"E": 2.0}
    assert "N" not in _areas(b, "Geschoss 1", "aussenwand")


def test_annex_takes_later_improvements_from_the_house():
    from homesweethome.planning import quick_building
    p = {"year": 1965, "length": 10, "width": 9, "wall_insulation": 0.14, "window_year": 2005}
    a = {"width": 4, "depth": 3}
    U = lambda annex: {k: v["U"] for k, v in quick_building({**p, "annex": annex})["assemblies"].items()}
    same, own = U(a), U({**a, "year": 1985})
    assert same["anbau_wand"] == same["aussenwand"] == pytest.approx(1/(1/1.4 + 0.14/0.035), abs=1e-3)
    assert same["anbau_fenster"] == 1.5
    assert same["trennwand"] == pytest.approx(1.243, abs=1e-3)      # not insulated: it lies inside
    assert own["anbau_wand"] == 0.60 and own["anbau_fenster"] == 2.7
    assert U({**a, "year": 1985, "wall_insulation": 0.07})["anbau_wand"] == pytest.approx(1/(1/0.6 + 2), abs=1e-3)
