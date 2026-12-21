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
