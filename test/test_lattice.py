"""RC lattice of a framed assembly against DIN EN ISO 6946 limits and the 2D FEM."""

import pytest

from homesweethome.assembly import Assembly, Layer
from homesweethome.fem2d import framed_geometry
from homesweethome.lattice import lattice
from homesweethome.materials import default_db

db = default_db()
ROOF = Assembly([Layer(db["gipskarton"], 0.0125),
                 Layer.framed(0.20, frame=db["nadelholz"], infill=db["mineralwolle_035"],
                              frame_width=0.08, spacing=0.70),
                 Layer(db["holzfaser_040"], 0.06)], heat_flow="up", outside="ventilated")


def test_switching_lateral_links_gives_the_iso_limits():
    lat = lattice(ROOF)
    assert lat.solve(lateral="none")["U"] == pytest.approx(1/ROOF.R_upper, rel=1e-10)
    assert lat.solve(lateral="isothermal")["U"] == pytest.approx(1/ROOF.R_lower, rel=1e-10)
    full = lat.solve(lateral="full")["U"]
    assert 1/ROOF.R_upper < full < 1/ROOF.R_lower


def test_homogeneous_wall_is_a_chain():
    wall = Assembly([Layer(db["kalkputz"], 0.015), Layer(db["vollziegel"], 0.365)])
    for mode in ("none", "full", "isothermal"):
        assert lattice(wall).solve(lateral=mode)["U"] == pytest.approx(wall.U, rel=1e-10)


def test_fine_lattice_converges_to_fem():
    u_fem = framed_geometry(ROOF).solve(h=0.005).coupling()/0.70
    u = lattice(ROOF, cells_per_layer=8, frame_cells=16, infill_cells=32).solve()["U"]
    assert u == pytest.approx(u_fem, rel=3e-3)


def test_energy_balance():
    r = lattice(ROOF).solve(20.0, -5.0)
    assert r["qx"][:, 0].sum() == pytest.approx(r["qx"][:, -1].sum(), rel=1e-9)
