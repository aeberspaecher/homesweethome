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
    assert len(fig.axes) == 4
    plt.close(fig)
    fig, ax = plt.subplots()
    plotting.plot_glaser(ax, roof.section(1), coordinate="x")
    plt.close(fig)
