import math

import pytest

from homesweethome.assembly import Assembly, Layer
from homesweethome.materials import Material, MaterialDB, default_db, load_csv


def test_default_db_loads_and_is_consistent():
    db = default_db()
    assert len(db) > 40
    for m in db:
        assert m.lambda_ > 0
        assert m.mu_min <= m.mu_max
        assert m.sd is None or m.sd > 0
        assert m.source


def test_lookup_and_search():
    db = default_db()
    assert db["mineralwolle_035"].lambda_ == 0.035
    assert "holzfaser_040" in [m.key for m in db.search("Holzfaser")]
    with pytest.raises(KeyError, match="did you mean"):
        db["holzfaser"]


def test_membrane_and_vapour_tight():
    db = default_db()
    assert db["pe_folie"].sd == 100
    assert math.isinf(db["stahl"].mu)


def test_custom_csv_and_update():
    text = """# own table
key,name,category,lambda,rho,c,mu_min,mu_max,sd,source
strohballen,Strohballen,Dämmstoffe,0.052,100,2000,2,2,,FASBA
"""
    db = default_db()
    db.update(load_csv(text))
    assert db["strohballen"].lambda_ == 0.052
    assert db["strohballen"].mu == 2


def test_material_helpers():
    m = Material("x", "X", lambda_=1.0, rho=2000, c=1000, mu_min=10, mu_max=30)
    assert m.mu_value("min") == 10 and m.mu_value("max") == 30 and m.mu == 20
    assert m.thermal_diffusivity == pytest.approx(5e-7)
    assert m.with_(lambda_=2.0).lambda_ == 2.0
    assert len(MaterialDB([m])) == 1


def test_values_are_physically_plausible():
    for m in default_db():
        assert m.rho > 0 and m.c > 0, m.key
        assert (m.sd is not None) or m.mu_min >= 1, m.key
        if m.category == "Dämmstoffe":
            assert m.lambda_ <= 0.065, m.key


def test_conductivity_rises_with_the_density_within_a_family():
    db = default_db()
    for family in (["hlz_1200", "hlz_1400", "vollziegel_1600", "vollziegel", "vollziegel_2000"],
                   ["ks_1400", "ks_1800", "ks_2000"], ["porenbeton_350", "porenbeton_400", "porenbeton_500"],
                   ["leichtputz_700", "leichtputz_1000"], ["hbl_lb_800", "hbl_lb_1200"], ["tuffstein", "kalkstein", "granit"]):
        values = [(db[k].rho, db[k].lambda_) for k in family]
        assert values == sorted(values) and len({v[1] for v in values}) == len(values)


def test_brick_wall_of_the_post_war_years_by_hand():
    # R = 0.13 + 0.015/0.70 + 0.24/0.50 + 0.02/1.0 + 0.04 = 0.6914 m2 K/W
    db = default_db()
    wall = Assembly([Layer(db["gipskalkputz"], 0.015), Layer(db["hlz_1200"], 0.24), Layer(db["kalkzementputz"], 0.02)])
    assert wall.U == pytest.approx(1/0.69143, rel=1e-4)
