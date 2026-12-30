import numpy as np
import pytest

from homesweethome.assembly import Assembly, Layer
from homesweethome.constants import DAY, DELTA_AIR
from homesweethome.glaser import drying_reserve, glaser, lining_check, mould_check, takes_up_water
from homesweethome.materials import Material, default_db
from homesweethome.moisture import saturation_pressure, vapour_pressure

BOARD = Material("gk", "Gipskarton", lambda_=0.25, rho=900, c=1000, mu_min=8, mu_max=8)
INS = Material("mw", "Mineralwolle", lambda_=0.035, rho=30, c=1030, mu_min=1, mu_max=1)
OSB = Material("osb", "OSB", lambda_=0.13, rho=650, c=1700, mu_min=200, mu_max=200)
FOIL = Material("pe", "PE-Folie", lambda_=0.4, rho=980, c=1800, sd=100.0)
BRICK = Material("vz", "Vollziegel", lambda_=0.81, rho=1800, c=1000, mu_min=10, mu_max=10)


def frame_wall(*inner):
    return Assembly([Layer(BOARD, 0.0125), *inner, Layer(INS, 0.12), Layer(OSB, 0.015)])


def test_condensation_plane_rate_by_hand():
    wall = frame_wall()
    res = glaser(wall)
    assert len(res.zones) == 1
    zone = res.zones[0]
    # condensation at the insulation/OSB interface
    sd_in = 0.0125*8 + 0.12
    sd_out = 0.015*200
    assert zone.sd_in == pytest.approx(sd_in)
    assert zone.x_in == pytest.approx(0.1325)
    R_T = 0.25 + 0.0125/0.25 + 0.12/0.035 + 0.015/0.13 + 0.04
    q = 25.0/R_T
    theta_c = -5.0 + q*(0.015/0.13 + 0.04)
    p_c = saturation_pressure(theta_c)
    p_i, p_e = vapour_pressure(20, 0.5), vapour_pressure(-5, 0.8)
    rate = DELTA_AIR*((p_i - p_c)/sd_in - (p_c - p_e)/sd_out)
    assert zone.rate == pytest.approx(rate, rel=1e-9)
    assert zone.mass == pytest.approx(rate*90*DAY, rel=1e-9)
    # evaporation: 1700 Pa in the plane, 1200 Pa on both sides
    evap = DELTA_AIR*(500/sd_in + 500/sd_out)*90*DAY
    assert zone.evaporation == pytest.approx(evap, rel=1e-9)
    assert not res.check()["passed"]


def test_unfavourable_mu_by_hand():
    # sheathing with mu 50 to 200 outside, board with mu 4 to 10 inside, water between insulation and sheathing:
    # DIN 4108-3 takes 4 on the warm side and 200 on the cold side
    board = Material("a", "Platte", lambda_=0.25, rho=900, c=1000, mu_min=4, mu_max=10)
    panel = Material("b", "Schalung", lambda_=0.13, rho=650, c=1700, mu_min=50, mu_max=200)
    wall = Assembly([Layer(board, 0.0125), Layer(INS, 0.12), Layer(panel, 0.015)])
    res = glaser(wall)
    assert res.mu[0] == "min" and res.mu[2] == "max"
    sd_in, sd_out = 0.0125*4 + 0.12, 0.015*200
    assert res.zones[0].sd_in == pytest.approx(sd_in) and res.sd_total == pytest.approx(sd_in + sd_out)
    q = 25.0/(0.25 + 0.0125/0.25 + 0.12/0.035 + 0.015/0.13 + 0.04)
    p_c = saturation_pressure(-5.0 + q*(0.015/0.13 + 0.04))
    rate = DELTA_AIR*((vapour_pressure(20, 0.5) - p_c)/sd_in - (p_c - vapour_pressure(-5, 0.8))/sd_out)
    assert res.mass == pytest.approx(rate*90*DAY, rel=1e-9)
    # never less water than with any single choice, or a choice for each layer
    assert all(glaser(wall, mu=m).mass < res.mass for m in ("mean", "min", "max"))
    assert glaser(wall, mu=("min", "min", "max")).mass == pytest.approx(res.mass)
    with pytest.raises(ValueError):
        glaser(wall, mu=("min", "max"))


def test_mu_range_can_decide():
    # filled cavity wall: dries within 90 days with mean mu, not with the unfavourable ones
    db = default_db()
    wall = Assembly([Layer(db["gipsputz"], 0.015), Layer(db["ks_1800"], 0.175),
                     Layer(db["mw_einblas_035"], 0.06), Layer(db["klinker_2000"], 0.115)])
    assert glaser(wall, mu="mean").check()["passed"] and not glaser(wall).check()["passed"]


def test_vapour_barrier_prevents_condensation():
    res = glaser(frame_wall(Layer(FOIL, 0.0002)))
    assert not res.condensation
    assert res.check()["passed"]
    assert res.sd_total == pytest.approx(100 + 0.1 + 0.12 + 3.0)


def test_string_stays_below_saturation_and_hits_ends():
    for wall in (frame_wall(), frame_wall(Layer(FOIL, 0.0002))):
        res = glaser(wall)
        assert np.all(res.p <= res.p_sat + 1e-9)
        assert res.p[0] == pytest.approx(res.p_i)
        assert res.p[-1] == pytest.approx(res.p_e)


def test_no_condensation_is_straight_line():
    wall = Assembly([Layer(BRICK, 0.365)])
    res = glaser(wall)
    assert not res.condensation
    expected = res.p_i + (res.p_e - res.p_i)*res.sd/res.sd[-1]
    assert np.allclose(res.p, expected)


def test_roof_evaporates_more_than_wall():
    wall = frame_wall()
    assert glaser(wall, kind="roof").evaporation > glaser(wall, kind="wall").evaporation


def test_inhomogeneous_raises():
    roof = Assembly([Layer.mixed(0.2, [(OSB, 0.1), (INS, 0.9)])])
    with pytest.raises(ValueError):
        glaser(roof)


def test_mould_check_old_brick_wall():
    # 36.5 cm solid brick, plastered: f_Rsi below 0.7 -> mould risk
    wall = Assembly([Layer(BRICK, 0.365)])
    res = mould_check(wall)
    R_T = 0.25 + 0.365/0.81 + 0.04
    assert res["f_rsi"] == pytest.approx(1 - 0.25/R_T)
    assert not res["passed"]
    insulated = Assembly([Layer(BRICK, 0.365), Layer(INS, 0.1)])
    assert mould_check(insulated)["passed"]


def test_relative_humidity_profile():
    db = default_db()
    wall = Assembly([Layer(db["gipskarton"], 0.0125), Layer(db["mineralwolle_035"], 0.12),
                     Layer(db["osb"], 0.015)])
    res = glaser(wall)
    # ends: room air 50 % at the inner surface temperature, 100 % in the zone
    assert np.all(res.phi <= 1.0) and np.isclose(res.phi.max(), 1.0)
    assert np.isclose(res.phi[0], res.p_i/res.p_sat[0])


def test_norm_2001_climate():
    db = default_db()
    wall = Assembly([Layer(db["gipskarton"], 0.0125), Layer(db["mineralwolle_035"], 0.12),
                     Layer(db["osb"], 0.015)])
    r18, r01 = glaser(wall), glaser(wall, norm="2001")
    # colder outside but only 60 days
    assert np.isclose(r01.p_e, 0.8*saturation_pressure(-10.0))
    assert r01.p_zone == 1403.0 and r18.p_zone == 1700.0
    with pytest.raises(ValueError):
        glaser(wall, kind="roof", norm="2001")
    with pytest.raises(ValueError):
        glaser(wall, norm="1981")


def test_drying_reserve_by_hand():
    # Roof without condensation: wet plane on the outer side of the insulation
    db = default_db()
    roof = Assembly([Layer(db["gipskarton"], 0.0125), Layer(db["dampfbremse_2"], 0.0002),
                     Layer(db["mineralwolle_035"], 0.2), Layer(db["holzfaser_040"], 0.06)],
                    heat_flow="up")
    res = glaser(roof, kind="roof")
    # low mu inside the wet plane, high mu outside it
    sd_in = sum(layer.sd(mu="min") for layer in roof.layers[:3])
    sd_out = roof.layers[3].sd(mu="max")
    t = 90*86400
    expected = 2e-10*((2000 - 1200)/sd_in + (2000 - 1200)/sd_out)*t - res.mass
    dr = drying_reserve(roof, kind="roof")
    assert dr["plane"] == 3
    assert np.isclose(dr["reserve"], expected)
    assert dr["minimum"] == 0.25 and dr["passed"]
    # a vapour-tight outer layer leaves only the way back inside
    tight = Assembly(roof.layers[:3] + [Layer(db["pe_folie"], 0.0002)], heat_flow="up")
    assert drying_reserve(tight, kind="roof", plane=3)["reserve"] < 0.1*dr["reserve"]


def test_interior_insulation_no_proof_stages():
    from homesweethome.glaser import interior_insulation_no_proof
    # 6 cm mineral wool 035: Delta R = 0.06 / 0.035 = 1.71 m^2K/W, beyond both stages
    assert not interior_insulation_no_proof(0.06 / 0.035, 100.0)
    # 3 cm calcium silicate 0.06: Delta R = 0.5 exactly, first stage
    assert interior_insulation_no_proof(0.03 / 0.06, 0.0)
    # stage boundaries are inclusive
    assert interior_insulation_no_proof(1.0, 0.5)
    assert not interior_insulation_no_proof(1.0, 0.49)


# --- plasterboard on battens ----------------------------------------------------------------

def test_lining_check_of_a_barrier_by_hand():
    foil = Layer(FOIL, 0.0002)
    # 6 cm insulation inside, 14 cm outside of the barrier
    a = Assembly([Layer(BOARD, 0.0125), Layer(INS, 0.06), foil, Layer(INS, 0.14)], heat_flow="up",
                 outside="ventilated")
    r_in = 0.0125/0.25 + 0.06/0.035
    r = r_in + 0.0002/0.4 + 0.14/0.035
    theta = 20 - 25*(0.25 + r_in)/(0.25 + r + 0.04)
    c = lining_check(a)
    assert c["plane"] == "barrier"
    assert c["theta"] == pytest.approx(theta)
    assert c["phi"] == pytest.approx(vapour_pressure(20, 0.5)/saturation_pressure(theta))
    assert c["R_share"] == pytest.approx((0.10 + r_in)/(r + 0.20))
    assert c["R_share"] > c["R_share_max"] and not c["passed"]
    # the same barrier behind the bare board stays warm
    assert lining_check(Assembly([Layer(BOARD, 0.0125), foil, Layer(INS, 0.14)]))["passed"]


def test_lining_check_of_the_air_space_on_a_cold_wall():
    a = Assembly([Layer(BOARD, 0.0125), Layer.air(0.03), Layer(BRICK, 0.365)])
    c = lining_check(a)
    theta = 20 - 25*(0.25 + 0.05 + 0.18)/(0.25 + 0.05 + 0.18 + 0.365/0.81 + 0.04)
    assert c["plane"] == "cavity" and c["theta"] == pytest.approx(theta)
    assert c["phi"] > 1 and not c["passed"] and c["R_share_max"] is None
    # no lining, no check
    assert lining_check(Assembly([Layer(BRICK, 0.365)])) is None
    # a roofing membrane outside the insulation is not a vapour barrier of the lining
    assert lining_check(Assembly([Layer(BOARD, 0.0125), Layer(INS, 0.14), Layer(FOIL, 0.0002)])) is None


# --- wood, drying time, reverse diffusion -----------------------------------------------------

def flat_roof(foil):
    db = default_db()
    return Assembly([Layer(db["gipskarton"], 0.0125), Layer(db[foil], 0.0002), Layer(db["mineralwolle_035"], 0.2),
                     Layer(db["osb"], 0.022), Layer(db["bitumenbahn"], 0.005)], heat_flow="up")


def test_wood_limit_fails_a_roof_that_passes_the_kilogram():
    res = glaser(flat_roof("dampfbremse_2"), kind="roof")
    assert res.check(noncapillary=False)["mass_ok"]
    check = res.check()
    assert check["max_condensate"] == 0.5 and check["dries_out"]          # mineral wool takes up no water
    # all condensate in 22 mm OSB of 650 kg/m^3
    (wood,) = res.wood
    assert wood["rise"] == pytest.approx(res.mass/(650*0.022)) and wood["limit"] == 0.03
    assert wood["rise"] > 0.03 and not check["wood_ok"] and not check["passed"]
    assert "Holzfeuchte OSB-Platte: +3,5 Masse-% (zulässig 3)" in res.summary() and "NICHT" in res.summary()
    assert glaser(flat_roof("dampfbremse_var"), kind="roof").check()["passed"]


def test_solid_wood_has_the_larger_limit_and_dry_wood_no_entry():
    db = default_db()
    boards = Assembly([Layer(BOARD, 0.0125), Layer(INS, 0.12), Layer(db["nadelholz"], 0.024)])
    (wood,) = glaser(boards).wood
    assert wood["layer"] == 2 and wood["limit"] == 0.05
    # wood on the warm side stays dry, wood fibre insulation does not count as wood
    inside = Assembly([Layer(db["osb"], 0.015), Layer(INS, 0.12), Layer(BRICK, 0.24)])
    fibre = Assembly([Layer(BOARD, 0.0125), Layer(INS, 0.12), Layer(db["holzfaser_udp"], 0.035)])
    assert glaser(inside).wood == []
    assert glaser(fibre).condensation and glaser(fibre).wood == []


def test_drying_days_by_hand():
    res = glaser(frame_wall())
    evap = DELTA_AIR*(500/(0.1 + 0.12) + 500/3.0)*DAY        # kg/m^2 per day
    assert res.drying_days == pytest.approx(res.mass/evap)
    assert res.check()["dries_out"] == (res.drying_days <= 90)
    assert glaser(frame_wall(Layer(FOIL, 0.0002))).drying_days == 0


def test_reverse_diffusion_by_hand():
    from homesweethome.glaser import reverse_diffusion
    db = default_db()

    def roof(foil):
        return Assembly([Layer(BOARD, 0.0125), Layer(db[foil], 0.0002), Layer(INS, 0.2),
                         Layer(db["holzfaser_udp"], 0.035)], heat_flow="up")
    a = roof("pe_folie")
    res = reverse_diffusion(a)
    (zone,) = res.zones
    # water on the outer side of the foil, which is almost as warm as the room
    sd_in, sd_out = 0.1 + 100, 0.2 + 4*0.035
    assert zone.x_in == pytest.approx(0.0127)
    R = a.layer_resistances()
    theta = 24 + 16*(0.25 + R[0] + R[1])/(0.25 + R.sum() + 0.04)
    p = saturation_pressure(theta)
    rate = DELTA_AIR*((vapour_pressure(40, 0.6) - p)/sd_out - (p - vapour_pressure(24, 0.5))/sd_in)
    assert res.mass == pytest.approx(rate*8*3600, rel=1e-6)
    # the variable membrane lets the vapour through in summer; with its winter value it would not
    assert not reverse_diffusion(roof("dampfbremse_var")).condensation
    assert reverse_diffusion(roof("dampfbremse_var"), sd_summer={}).condensation
    # a tight roofing membrane keeps the damp outside
    assert reverse_diffusion(flat_roof("pe_folie")).mass < 1e-5


# --- worked example of DIN 4108-3:2018-10, annex B ---------------------------------------------

def norm_wall():
    def layer(key, lambda_, mu, d, category):
        return Layer(Material(key, key, lambda_, 1000.0, 1000.0, mu, mu, category=category), d)
    return Assembly([layer("gipskarton", 0.21, 8, 0.0125, "Platten"), layer("mineralwolle", 0.04, 2, 0.08, "Dämmstoffe"),
                     layer("vollziegel", 0.79, 10, 0.30, "Mauerwerk"), layer("eps_alt", 0.035, 25, 0.06, "Dämmstoffe"),
                     layer("kunstharzputz", 1.0, 150, 0.008, "Putz und Mörtel")])


def test_worked_example_of_the_standard():
    # tables B.2 to B.4: two planes; the outer one is dry first, then the inner one dries to both sides
    res = glaser(norm_wall())
    inner, outer = res.zones
    assert res.sd_total == pytest.approx(5.96) and (inner.sd_in, outer.sd_in) == pytest.approx((0.26, 4.76))
    assert (inner.mass, outer.mass) == pytest.approx((0.783, 0.089), abs=6e-4)
    assert (inner.evaporation, outer.evaporation) == pytest.approx((3.108, 0.089), abs=6e-4)
    assert outer.drying_seconds == pytest.approx(1068e3, rel=0.005)       # the standard rounds the pressures
    check = res.check()
    assert check["max_condensate"] == 0.5 and check["dries_out"] and not check["passed"]


def test_two_planes_that_do_not_dry_in_time():
    # inner plane: only to the room while the outer one is wet
    ev = {"days": 5.0}
    inner, outer = glaser(norm_wall(), evaporation=ev).zones
    t, d0 = 5*86400.0, 2e-10
    assert inner.evaporation == pytest.approx(d0*500/0.26*t) and outer.evaporation == pytest.approx(d0*500/1.2*t)
    assert not inner.dries_out and not outer.dries_out


def test_least_sd_outside_and_of_air_layers():
    db = default_db()
    roof = Assembly([Layer(db["gipskarton"], 0.0125), Layer.air(0.04), Layer(db["mineralwolle_035"], 0.2),
                     Layer(db["unterdeckbahn"], 0.0005)], heat_flow="up")
    sd = glaser(roof).sd_layers
    assert sd[-1] == 0.1 and sd[1] == 0.01 and glaser(roof, sd_min_outer=0.0).sd_layers[-1] == pytest.approx(0.02)


def test_materials_without_capillary_uptake():
    db = default_db()
    assert not any(takes_up_water(db[k]) for k in ("mineralwolle_035", "eps_035", "pe_folie", "stahl", "mw_einblas_035"))
    assert all(takes_up_water(db[k]) for k in ("vollziegel", "osb", "calciumsilikat", "holzfaser_040", "kalkputz"))
