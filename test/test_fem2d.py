import numpy as np
import pytest

from homesweethome.assembly import Assembly, Layer
from homesweethome.fem2d import Boundary, Geometry, Rect, framed_geometry, psi, rect_mesh
from homesweethome.materials import default_db


def test_mesh_covers_union_only():
    # L-shape: 1 x 1 minus the upper right quarter
    rects = [Rect(0, 0, 1, 0.5, "a", 1.0), Rect(0, 0.5, 0.5, 1, "b", 1.0)]
    m = rect_mesh(rects, 0.1)
    assert np.isclose(m.areas().sum(), 0.75)
    # outline length of the L-shape is 4
    L = np.linalg.norm(m.nodes[m.boundary_edges[:, 0]] - m.nodes[m.boundary_edges[:, 1]], axis=1)
    assert np.isclose(L.sum(), 4.0)


def test_layered_wall_matches_iso_6946():
    db = default_db()
    a = Assembly([Layer(db["kalkputz"], 0.015), Layer(db["vollziegel"], 0.365), Layer(db["eps_035"], 0.14)])
    rects, y = [], 0.0
    for layer in a.layers:
        rects.append(Rect.of(layer.parts[0][0], y, 0, y + layer.d, 0.4))
        y += layer.d
    g = Geometry(rects, [Boundary("inside", (0, 0), (0, 0.4), 20, a.R_si),
                         Boundary("outside", (y, 0), (y, 0.4), -5, a.R_se)])
    f = g.solve(h=0.02)
    assert np.isclose(f.coupling()/0.4, a.U, rtol=1e-10)
    # energy balance: what enters inside leaves outside
    assert np.isclose(f.flow("inside"), -f.flow("outside"))


def test_laplace_on_square_converges_like_h2():
    # theta = sin(pi x) sinh(pi y)/sinh(pi) on the unit square
    def error(h):
        g = Geometry([Rect(0, 0, 1, 1, "q", 1.0)], [])
        m = g.mesh(h)
        x, y = m.nodes[:, 0], m.nodes[:, 1]
        exact = np.sin(np.pi*x)*np.sinh(np.pi*y)/np.sinh(np.pi)
        from homesweethome.fem2d import _solve_robin
        e = m.boundary_edges
        conds = []
        # Dirichlet with node values: impose each boundary node on its own
        for i in np.unique(e):
            conds.append((np.array([[i, i]]), exact[i], 0.0))
        u = _solve_robin(m, np.ones(len(m.triangles)), conds)
        return np.abs(u - exact).max()
    e1, e2 = error(0.1), error(0.05)
    assert e2 < 0.02
    assert 3.0 < e1/e2 < 5.0


def test_rafter_bay_between_iso_6946_bounds():
    db = default_db()
    roof = Assembly([Layer(db["gipskarton"], 0.0125),
                     Layer.framed(0.20, db["nadelholz"], db["mineralwolle_035"], 0.08, 0.70),
                     Layer(db["holzfaser_040"], 0.06)], heat_flow="up")
    g = framed_geometry(roof)
    U2d = g.solve(h=0.005).coupling()/0.70
    # the exact value lies between the upper and lower limit of ISO 6946
    assert 1/roof.R_upper <= U2d <= 1/roof.R_lower
    # and close to their mean (error estimate of ISO 6946 is a few %)
    assert abs(U2d - roof.U)/roof.U < 0.03


def test_outside_corner_psi_negative_and_f_rsi():
    # two walls 0.3 m thick meeting at an outside corner, legs 1.0 m outside
    lam, d, L = 0.5, 0.3, 1.0
    rects = [Rect(0, 0, L, d, "wall", lam), Rect(0, 0, d, L, "wall", lam)]
    Rsi, Rse = 0.13, 0.04
    b = [Boundary("inside_a", (d, d), (L, d), 20, Rsi),
         Boundary("inside_b", (d, d), (d, L), 20, Rsi),
         Boundary("out_a", (0, 0), (L, 0), 0, Rse),
         Boundary("out_b", (0, 0), (0, L), 0, Rse)]
    f = Geometry(rects, b).solve(h=0.01, refine=[(d, d, 0.002)])
    Phi = f.flow("inside_a") + f.flow("inside_b")
    U = 1/(Rsi + d/lam + Rse)
    # external dimensions: both legs L long
    p = psi(Phi/20, [(U, L), (U, L)])
    assert p < 0
    # the corner is the coldest point of the inside surface
    s, t = f.surface_temperatures("inside_a")
    assert np.argmin(t) == 0 and t[0] < t[-1]
    fr = (f.theta_si_min(("inside_a", "inside_b")) - 0)/20
    assert 0 < fr < 1 - U*Rsi


def test_vapour_field_reduces_to_linear_sd():
    # two layers, mu 10 and 1; p falls linearly in s_d
    rects = [Rect(0, 0, 0.1, 0.2, "a", 1.0, mu=10), Rect(0.1, 0, 0.3, 0.2, "b", 1.0, mu=1)]
    g = Geometry(rects, [Boundary("inside", (0, 0), (0, 0.2), 20, 0.13, p=1200),
                         Boundary("outside", (0.3, 0), (0.3, 0.2), 0, 0.04, p=400)])
    f = g.solve(h=0.02)
    p = f.vapour()
    x = f.mesh.nodes[:, 0]
    sd = np.where(x <= 0.1, 10*x, 1.0 + (x - 0.1))
    assert np.allclose(p, 1200 - 800*sd/1.2)


def test_boundary_off_outline_raises():
    g = Geometry([Rect(0, 0, 1, 1, "q", 1.0)], [Boundary("x", (0.5, 0), (0.5, 1), 0, 0.1)])
    with pytest.raises(ValueError):
        g.solve(h=0.25)


def test_plot_field_draws_material_edges():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from homesweethome.fem2d import material_edges, plot_field
    rects = [Rect(0, 0, 0.2, 0.1, "a", 1.0), Rect(0.2, 0, 0.3, 0.1, "b", 0.1)]
    g = Geometry(rects, [Boundary("inside", (0, 0), (0, 0.1), 20, 0.13),
                         Boundary("outside", (0.3, 0), (0.3, 0.1), 0, 0.04)])
    f = g.solve(h=0.05)
    segs = material_edges(f.mesh, rects)
    L = np.linalg.norm(segs[:, 0] - segs[:, 1], axis=1).sum()
    assert np.isclose(L, 2*(0.3 + 0.1) + 0.1)     # outline + interface
    fig, ax = plt.subplots()
    plot_field(ax, f)
    plt.close(fig)


# DIN EN ISO 10211, Anhang A, Fall 1: half of a square column (side 0.8 m), top
# at 20 degC, the other two outer sides at 0 degC, symmetry plane adiabatic.
# Reference temperatures at 28 points (degC, rounded to 0.1 K); a method must
# reproduce them within 0.1 K.
ISO_10211_CASE_1 = [0.3, 0.6, 0.8, 0.9, 0.7, 1.4, 1.8, 1.9, 1.3, 2.3, 3.0, 3.2,
                    2.0, 3.6, 4.7, 5.0, 3.2, 5.6, 7.0, 7.5, 5.3, 8.6, 10.3, 10.8,
                    9.7, 13.4, 14.7, 15.1]


def _square_column_series(x, y, a=0.8, b=0.8, T=20.0, terms=200):
    n = np.arange(1, 2*terms, 2)
    k = n*np.pi/a
    return T*np.sum(4/(n*np.pi)*np.sin(k*x)*np.exp(k*(y - b))*(1 - np.exp(-2*k*y))
                    /(1 - np.exp(-2*k*b)))


def test_iso_10211_case_1():
    g = Geometry([Rect(0, 0, 0.4, 0.8, "Säule", 1.0)],
                 [Boundary("links", (0, 0), (0, 0.8), 0.0, 0.0),
                  Boundary("unten", (0, 0), (0.4, 0), 0.0, 0.0),
                  Boundary("oben", (0, 0.8), (0.4, 0.8), 20.0, 0.0)])
    f = g.solve(h=0.02)
    pts = [(x, y) for y in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7) for x in (0.1, 0.2, 0.3, 0.4)]
    fem = np.array([f.at(x, y) for x, y in pts])
    exact = np.array([_square_column_series(x, y) for x, y in pts])
    assert np.abs(exact - ISO_10211_CASE_1).max() <= 0.05 + 1e-9   # table is the rounded series
    assert np.abs(fem - ISO_10211_CASE_1).max() < 0.1
    assert np.abs(fem - exact).max() < 0.02


def test_iso_10211_case_2():
    # DIN EN ISO 10211, Anhang A, Fall 2: composite structure (concrete,
    # insulation, wood, aluminium), inside below (20 degC, R = 0.11), outside
    # above (0 degC, R = 0.06). Reference temperatures in degC at nine points
    # (mm) and the heat flow 9.5 W/m.
    mm = 1e-3
    rects = [Rect(0, 0, 500*mm, 41.5*mm, "Dämmung", 0.029),
             Rect(0, 41.5*mm, 500*mm, 47.5*mm, "Beton", 1.15),
             Rect(0, 0, 500*mm, 1.5*mm, "Aluminium", 230.0),
             Rect(0, 0, 1.5*mm, 36.5*mm, "Aluminium", 230.0),
             Rect(0, 35*mm, 15*mm, 36.5*mm, "Aluminium", 230.0),
             Rect(0, 36.5*mm, 15*mm, 41.5*mm, "Holz", 0.12)]
    g = Geometry(rects, [Boundary("innen", (0, 0), (0.5, 0), 20.0, 0.11),
                         Boundary("aussen", (0, 47.5*mm), (0.5, 47.5*mm), 0.0, 0.06)])
    ref = {(0, 47.5): 7.1, (0, 41.5): 7.9, (0, 36.5): 16.4, (0, 0): 16.8, (500, 0): 18.3,
           (15, 41.5): 6.3, (15, 36.5): 16.3, (500, 47.5): 0.8, (500, 41.5): 0.8}
    f = g.solve(h=0.0025)
    for (x, y), theta in ref.items():
        assert abs(f.at(x*mm, y*mm) - theta) < 0.1
    assert abs(f.flow("innen") - 9.5) < 0.05
    assert abs(f.flow("innen") + f.flow("aussen")) < 1e-6
