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
