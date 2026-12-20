import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from homesweethome.assembly import Assembly, Layer  # noqa: E402
from homesweethome.materials import default_db  # noqa: E402
from homesweethome import plotting  # noqa: E402


def test_report_and_plots_run():
    db = default_db()
    roof = Assembly([Layer(db["gipskarton"], 0.0125),
                     Layer.framed(0.2, db["nadelholz"], db["mineralwolle_035"], 0.08, 0.7),
                     Layer(db["holzfaser_040"], 0.06)], heat_flow="up", outside="ventilated")
    fig = plotting.report(roof)
    assert len(fig.axes) == 7   # drawing + 2 sections x (temperature, Glaser, humidity)
    plt.close(fig)
    fig, ax = plt.subplots()
    plotting.plot_glaser(ax, roof.section(1), coordinate="x")
    plt.close(fig)


def test_plot_assembly_draws_every_piece():
    db = default_db()
    roof = Assembly([Layer(db["gipskarton"], 0.0125), Layer(db["dampfbremse_var"], 0.0002),
                     Layer.framed(0.2, db["nadelholz"], db["mineralwolle_035"], 0.08, 0.7),
                     Layer(db["holzfaser_040"], 0.06)], heat_flow="up", outside="ventilated")
    fig, ax = plt.subplots()
    plotting.plot_assembly(ax, roof)
    from matplotlib.patches import Rectangle
    rects = [p for p in ax.patches if isinstance(p, Rectangle)]
    # 3 homogeneous layers + infill + 2 rafters (periods=2)
    assert len(rects) == 6
    # drawn to scale: inside at the bottom, the stack ends at the total thickness
    top = max(p.get_y() + p.get_height() for p in rects)
    assert abs(top - 1000*roof.thickness) < 1e-6
    # rafters 80 mm wide on 700 mm centres
    rafters = sorted(p.get_x() for p in rects if abs(p.get_width() - 80) < 1e-9)
    assert len(rafters) == 2 and abs(rafters[1] - rafters[0] - 700) < 1e-9
    plt.close(fig)
    plt.close(plotting.show_assembly(roof))


def test_plot_shares_bars_are_the_resistances():
    db = default_db()
    wall = Assembly([Layer(db["kalkputz"], 0.015), Layer(db["vollziegel"], 0.365),
                     Layer(db["eps_035"], 0.14)])
    fig, ax = plt.subplots()
    plotting.plot_shares(ax, wall)
    widths = [p.get_width() for p in ax.patches]
    # R_si + three layers + R_se, and together R_T = 1/U
    assert len(widths) == 5
    assert abs(sum(widths) - 1/wall.U) < 1e-12
    assert abs(widths[3] - 0.14/0.035) < 1e-12
    ax.clear()
    plotting.plot_shares(ax, wall, quantity="sd")
    assert abs(sum(p.get_width() for p in ax.patches) - wall.sd_values().sum()) < 1e-12
    plt.close(fig)


def test_plot_window_panes_have_the_glass_area():
    from homesweethome.windows import Window, GLAZINGS, FRAMES
    w = Window(1.0, 1.3, GLAZINGS["dreifach"], FRAMES["holz"], frame_width=0.12, mullions=1)
    fig, ax = plt.subplots()
    plotting.plot_window(ax, w)
    panes = [p for p in ax.patches if p.get_facecolor()[:3] != (0, 0, 0) and p.get_width() < 0.9
             and p.get_fill()]
    assert len(panes) == 2
    assert abs(sum(p.get_width()*p.get_height() for p in panes) - w.A_g) < 1e-12
    plt.close(fig)


def test_plot_geometry_draws_rects_and_boundaries():
    from homesweethome import details
    db = default_db()
    wall = Assembly([Layer(db["kalkputz"], 0.015), Layer(db["vollziegel"], 0.365)])
    r = details.outside_corner(wall, h=0.05)
    fig, ax = plt.subplots()
    plotting.plot_geometry(ax, r.field.geometry)
    assert len(ax.patches) == len(r.field.geometry.rects)
    assert len(ax.lines) == len(r.field.geometry.boundaries)
    plt.close(fig)


def test_floor_layout_keeps_areas_and_compass_sides():
    from homesweethome.building import example
    house = example()
    for floor in ("EG", "OG"):
        rooms = [r for r in house.rooms if r.floor == floor]
        lay, side = plotting.floor_layout(rooms)
        # every room gets its floor area, together they fill the square
        for r in rooms:
            x0, y0, x1, y1 = lay[r.name]
            assert abs((x1 - x0)*(y1 - y0) - r.area) < 1e-9
        assert abs(side**2 - sum(r.area for r in rooms)) < 1e-9
    lay, side = plotting.floor_layout([r for r in house.rooms if r.floor == "EG"])
    # Wohnen has outside walls to the south and west: bottom left corner
    assert lay["Wohnen"][0] == 0.0 and lay["Wohnen"][1] == 0.0
    fig = plotting.plot_floor_plans(house, [r.area for r in house.rooms], label="m²")
    assert len(fig.axes) == 3        # two floors and the colour bar
    plt.close(fig)


def test_plot_mesh_draws_every_triangle():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from homesweethome.fem2d import Geometry, Rect
    from homesweethome.materials import default_db
    from homesweethome import plotting
    db = default_db()
    g = Geometry([Rect.of(db["vollziegel"], 0, 0, 0.3, 0.2)], [])
    mesh = g.mesh(h=0.1)
    fig, ax = plt.subplots()
    plotting.plot_mesh(ax, mesh, highlight=0)
    assert len(ax.collections[0].get_paths()) == len(mesh.triangles) == 2*3*2
    plt.close(fig)
