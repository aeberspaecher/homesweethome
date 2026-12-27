import pytest

from homesweethome.assembly import Assembly, Layer
from homesweethome.materials import default_db
from homesweethome.old_walls import cavity, fill_cavity, timber_frame_check

DB = default_db()


def test_timber_frame_rules_by_hand():
    # 2.5 cm wood fibre 0.040 and 1.5 cm loam plaster 0.80, vapour retarder s_d 1 m would be needed
    thin = [Layer(DB["lehmputz"], 0.015), Layer(DB["holzfaser_040"], 0.025)]
    r = timber_frame_check(thin, driving_rain=100)
    assert r["delta_R"] == pytest.approx(0.015/0.80 + 0.025/0.040)
    assert r["sd"] == pytest.approx(0.015*7.5 + 0.025*4)
    assert r["R_ok"] and not r["sd_ok"] and r["rain_ok"] and not r["passed"]
    thick = [Layer(DB["gipskarton"], 0.0125), Layer(DB["pe_folie"], 0.0002), Layer(DB["mineralwolle_035"], 0.08)]
    assert not timber_frame_check(thick)["R_ok"] and not timber_frame_check(thick)["sd_ok"]
    good = [Layer(DB["gipskarton"], 0.0125), Layer(DB["osb"], 0.015), Layer(DB["mineralwolle_035"], 0.02)]
    assert timber_frame_check(good)["passed"] and timber_frame_check(good)["rain_ok"] is None
    assert not timber_frame_check(good, driving_rain=200)["passed"]


def test_filled_cavity_by_hand():
    wall = Assembly([Layer(DB["gipsputz"], 0.015), Layer(DB["ks_1800"], 0.175), Layer.air(0.06), Layer(DB["klinker_2000"], 0.115)])
    assert cavity(wall) == 2
    new = fill_cavity(wall, "eps_einblas_033")
    assert 1/new.U - 1/wall.U == pytest.approx(0.06/0.033 - 0.18)
    assert new.thickness == pytest.approx(wall.thickness)
    # an air space behind plasterboard is no cavity between leaves
    lined = Assembly([Layer(DB["gipskarton"], 0.0125), Layer.air(0.03), Layer(DB["vollziegel"], 0.24)])
    assert cavity(lined) is None
    with pytest.raises(ValueError):
        fill_cavity(lined)
