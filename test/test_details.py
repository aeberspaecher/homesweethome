import numpy as np
import pytest

from homesweethome import details as dt
from homesweethome.assembly import Assembly, Layer
from homesweethome.materials import default_db

db = default_db()
OLD = Assembly([Layer(db["kalkputz"], 0.015), Layer(db["vollziegel"], 0.365),
                Layer(db["kalkzementputz"], 0.02)])
NEW = Assembly([Layer(db["kalkputz"], 0.015), Layer(db["vollziegel"], 0.365),
                Layer(db["eps_035"], 0.14), Layer(db["kunstharzputz"], 0.005)])


def test_corner_dimension_systems():
    r = dt.outside_corner(NEW, h=0.02)
    D, L = NEW.thickness, 1.5
    psi_i = r.L2D - 2*NEW.U*(L - D)
    assert np.isclose(r.psi, psi_i - 2*NEW.U*D)
    assert r.psi < 0 < psi_i


def test_corner_far_field_is_the_plain_wall():
    # far from the corner the surface temperature is the 1D value
    r = dt.outside_corner(OLD, h=0.02)
    s, t = r.field_mould.surface_temperatures("in_a")
    U25 = 1/(0.25 + sum(OLD.layer_resistances()) + 0.04)
    assert abs(t[-1] - (20 - 25*U25*0.25)) < 0.05


def test_balcony_thermal_break_helps():
    bare = dt.balcony_slab(NEW, h=0.02)
    brk = dt.balcony_slab(NEW, thermal_break=0.15, h=0.02)
    assert bare.psi > 0.4 and brk.psi < 0.5*bare.psi
    assert brk.f_rsi > bare.f_rsi
    with pytest.raises(ValueError):
        dt.balcony_slab(OLD, thermal_break=0.15, h=0.05)


def test_slab_edge_behind_etics_is_harmless():
    r = dt.slab_edge(NEW, h=0.02)
    assert abs(r.psi) < 0.03 and r.mould_ok


def test_window_in_insulation_plane_with_reveal_insulation_is_best():
    middle = dt.window_reveal(NEW, h=0.01)
    good = dt.window_reveal(NEW, position=0.30, reveal_insulation=(db["eps_035"], 0.03), h=0.01)
    assert good.psi < middle.psi
    assert good.f_rsi > middle.f_rsi
    assert not middle.mould_ok and good.mould_ok


def test_delta_u_wb_by_hand():
    assert np.isclose(dt.delta_u_wb([(0.1, 20.0), (-0.05, 40.0)], 200.0), 0.0)
    assert np.isclose(dt.delta_u_wb([(0.2, 50.0)], 400.0), 0.025)


def test_outside_corner_inner_insulation_warms_the_corner():
    ins = db["calciumsilikat"]
    bare = dt.outside_corner(OLD, h=0.02)
    strip = dt.outside_corner(OLD, h=0.02, inner_insulation=(ins, 0.02, 0.5))
    # the strip raises the coldest surface temperature and lowers the heat flow
    assert strip.theta_si_min > bare.theta_si_min + 1.0
    assert strip.L2D < bare.L2D
    with pytest.raises(ValueError):
        dt.outside_corner(OLD, inner_insulation=(ins, 0.6, 0.5))
