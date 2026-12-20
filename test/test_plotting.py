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
    assert len(fig.axes) == 5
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
    # 3 homogeneous layers + rafter + infill on both sides
    assert len(ax.patches) == 6
    right = max(p.get_x() + p.get_width() for p in ax.patches)
    assert abs(right - 1000*roof.thickness) < 1e-6
    plt.close(fig)
    plt.close(plotting.show_assembly(roof))
