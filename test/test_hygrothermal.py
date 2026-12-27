"""Transient hygrothermal model against steady-state hand results."""

import numpy as np
import pytest

from homesweethome.assembly import Assembly, Layer
from homesweethome.constants import BETA_E, DELTA_AIR
from homesweethome.hygrothermal import Hygric, simulate
from homesweethome.materials import Material
from homesweethome.moisture import saturation_pressure

PLASTER = Material("kp", "Kalkputz", lambda_=0.7, rho=1600, c=1000, mu_min=10, mu_max=10)
INS = Material("mw", "Mineralwolle", lambda_=0.035, rho=30, c=1030, mu_min=1, mu_max=1)
BOARD = Material("hf", "Platte", lambda_=0.1, rho=300, c=1500, mu_min=50, mu_max=50)

#: Surface film as thin as 1e-4 m of air, for comparison with Glaser, who has none.
FILM = DELTA_AIR/1e-4


def test_isotherm_passes_w80_and_inverts():
    s = Hygric(w80=30.0, wf=250.0)
    assert float(s.w(0.8)) == pytest.approx(30.0)
    assert float(s.w(1.0)) == pytest.approx(250.0)
    for phi in (0.1, 0.5, 0.95):
        assert float(s.phi(s.w(phi))) == pytest.approx(phi)


def test_steady_state_is_glaser_profile():
    # 2 cm plaster (s_d 0.2 m) and 10 cm mineral wool (s_d 0.1 m), no condensation:
    # vapour pressure falls linearly with s_d, temperatures as in the U-value calculation.
    wall = Assembly([Layer(PLASTER, 0.02), Layer(INS, 0.10)])
    so = {0: Hygric(30.0, 250.0)}
    res = simulate(wall, 20.0, 0.5, 10.0, 0.6, hygric=so, dt=6*3600.0, dx=0.005,
                   phi0=0.55, theta0=15.0, rsi=0.13, rse=0.04, steps=4*365, beta_i=FILM, beta_e=FILM)
    theta = res.theta[-1]
    # heat: linear in resistance
    R = np.r_[0.13, 0.02/0.7, 0.10/0.035, 0.04]
    q = 10.0/R.sum()
    r_at = 0.13 + np.where(res.layer == 0, res.x/0.7, 0.02/0.7 + (res.x - 0.02)/0.035)
    assert theta == pytest.approx(20.0 - q*r_at, abs=1e-3)
    # vapour: linear in s_d (surface s_d 1e-4 m each side)
    pi = 0.5*saturation_pressure(20.0)
    pe = 0.6*saturation_pressure(10.0)
    sd_at = 1e-4 + np.where(res.layer == 0, 10*res.x, 0.2 + (res.x - 0.02))
    sd_tot = 1e-4 + 0.2 + 0.1 + 1e-4
    p_exact = pi - (pi - pe)*sd_at/sd_tot
    p = res.phi[-1]*saturation_pressure(theta)
    assert p == pytest.approx(p_exact, rel=1e-3)


def test_equilibrium_is_kept():
    # Same climate on both sides as in the wall: nothing may change.
    wall = Assembly([Layer(PLASTER, 0.015), Layer(INS, 0.12), Layer(BOARD, 0.02)])
    res = simulate(wall, 12.0, 0.7, 12.0, 0.7, hygric={0: Hygric(30, 250), 2: Hygric(20, 300)},
                   phi0=0.7, theta0=12.0, steps=500, store_every=100)
    assert res.w[-1] == pytest.approx(res.w[0], rel=1e-9)
    assert res.theta[-1] == pytest.approx(12.0)


def test_closed_wall_conserves_water():
    # Vapour-tight on both sides (s_d 1e6 m): the water only moves inside the wall.
    wall = Assembly([Layer(PLASTER, 0.015), Layer(INS, 0.12), Layer(BOARD, 0.02)])
    t = np.arange(24*30)
    res = simulate(wall, 20.0, 0.6, 5*np.sin(2*np.pi*t/24), 0.85,
                   hygric={0: Hygric(30, 250), 2: Hygric(20, 300)}, phi0=0.9,
                   sd_si=1e6, sd_se=1e6)
    W = res.total_water()
    assert np.abs(W - W[0]).max() < 1e-6*W[0]


def test_condensation_rate_matches_glaser():
    # Inside 20 degC / 50 %, outside -5 degC / 80 %, no vapour retarder: vapour condenses
    # in front of the tight outer board. Glaser: g = delta_0 ((p_i - p_s)/s_d,i - (p_s - p_e)/s_d,e).
    wall = Assembly([Layer(PLASTER, 0.015), Layer(INS, 0.12), Layer(BOARD, 0.03)])
    so = {0: Hygric(30, 250), 2: Hygric(20, 300)}
    res = simulate(wall, 20.0, 0.5, -5.0, 0.8, hygric=so, dt=3600.0, dx=0.005, phi0=0.5,
                   rsi=0.25, rse=0.04, store_every=24, steps=24*60, beta_i=FILM, beta_e=FILM)
    # interface temperature (steady) and Glaser rate
    R = [0.25, 0.015/0.7, 0.12/0.035, 0.03/0.1, 0.04]
    theta_s = 20.0 - 25.0*sum(R[:3])/sum(R)
    ps = saturation_pressure(theta_s)
    pi, pe = 0.5*saturation_pressure(20.0), 0.8*saturation_pressure(-5.0)
    sdi, sde = 0.15 + 0.12, 1.5
    g = DELTA_AIR*((pi - ps)/sdi - (ps - pe)/sde)           # kg/(m^2 s)
    W = res.total_water()                                     # the board still takes up some
    rate = (W[-1] - W[-11])/(10*24*3600.0)                    # last ten days
    assert g > 0
    assert rate == pytest.approx(g, rel=0.03)


@pytest.mark.parametrize("key", ["ks_1800", "vollziegel", "calciumsilikat"])
def test_capillary_uptake_follows_A_sqrt_t(key):
    # Free water uptake (DIN EN ISO 15148): the suction coefficient of Künzel is built
    # so that a sample in contact with water takes up m = A sqrt(t).
    from homesweethome.hygrothermal import load_hygric
    from homesweethome.materials import default_db
    A = load_hygric()[key].A
    wall = Assembly([Layer(default_db()[key], 0.3)])
    res = simulate(wall, 20.0, 0.5, 20.0, 0.5, dt=30.0, dx=0.001, phi0=0.5, theta0=20.0,
                   contact=True, steps=4*120, store_every=120, sd_si=1e6)
    m = res.total_water()[1:] - res.total_water()[0]
    assert m == pytest.approx(A*np.sqrt(res.time[1:]), rel=0.08)


def test_rain_is_taken_up_until_the_surface_saturates():
    from homesweethome.materials import default_db
    wall = Assembly([Layer(default_db()["vollziegel"], 0.24)])
    r1 = simulate(wall, 20.0, 0.5, 10.0, 0.8, rain=0.5, steps=6, phi0=0.6)
    W = r1.total_water()
    # light rain on dry brick: everything absorbable goes in (0.7 x 0.5 kg/m^2 h), less what
    # the wet surface evaporates to the air at 80 %: 75e-9 x 0.2 x 1228 Pa x 6 h = 0.40 kg/m^2
    evaporated = BETA_E*0.2*saturation_pressure(10.0)*6*3600
    assert W[-1] - W[0] == pytest.approx(0.7*0.5*6 - evaporated, rel=0.03)
    r2 = simulate(wall, 20.0, 0.5, 10.0, 0.8, rain=50.0, steps=6, phi0=0.6)
    assert r2.total_water()[-1] - r2.total_water()[0] < 0.7*50*6/2


def test_rain_beyond_the_suction_of_a_plaster_runs_off():
    # A water repellent render (w = 0.5 kg/(m^2 h^0.5)) takes up what it can suck,
    # about A sqrt(t), however hard it rains; exposed brick takes all of the rain.
    from homesweethome.hygrothermal import Hygric, load_hygric
    from homesweethome.materials import default_db
    db = default_db()
    render = Hygric(w80=30.0, wf=240.0, A=0.5/60)
    wall = Assembly([Layer(db["vollziegel"], 0.24), Layer(db["kalkzementputz"], 0.02)])
    hygric = {**load_hygric(), "kalkzementputz": render}

    def uptake(assembly, rain, dx):
        r = simulate(assembly, 20.0, 0.5, 10.0, 0.8, hygric=hygric, rain=rain, steps=6, phi0=0.6, dx=dx)
        assert np.all(r.w[-1] < 1.01*340)
        return r.total_water()[-1] - r.total_water()[0]

    m5, m50 = uptake(wall, 5.0, [0.01, 0.0005]), uptake(wall, 50.0, [0.01, 0.0005])
    assert m5 == pytest.approx(render.A*np.sqrt(6*3600), rel=0.15)
    assert m50 == pytest.approx(m5, rel=0.02)
    brick = Assembly([Layer(db["vollziegel"], 0.24)])
    assert uptake(brick, 5.0, 0.0025) == pytest.approx(0.7*5*6 - BETA_E*0.2*saturation_pressure(10.0)*6*3600, rel=0.02)


def test_non_capillary_surface_takes_up_no_rain():
    from homesweethome.materials import default_db
    wall = Assembly([Layer(default_db()["eps_035"], 0.1)])
    wet, dry = (simulate(wall, 20.0, 0.5, 10.0, 0.8, rain=r, steps=24) for r in (2.0, 0.0))
    assert np.allclose(wet.total_water(), dry.total_water())
