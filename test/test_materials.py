import math

import pytest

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
