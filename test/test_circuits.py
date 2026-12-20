import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, Rectangle  # noqa: E402

from homesweethome import circuits  # noqa: E402
from homesweethome.assembly import Assembly, Layer  # noqa: E402
from homesweethome.materials import default_db  # noqa: E402
from homesweethome import transient as tr  # noqa: E402


def _wall():
    db = default_db()
    return Assembly([Layer(db["gipsputz"], 0.015), Layer(db["ks_1800"], 0.175),
                     Layer(db["eps_035"], 0.16), Layer(db["kunstharzputz"], 0.005)])


def test_resistance_chain_has_one_resistor_per_layer_and_the_temperatures():
    wall = _wall()
    fig, ax = plt.subplots()
    circuits.plot_resistance_chain(ax, wall, theta_i=20, theta_e=-5)
    boxes = [p for p in ax.patches if isinstance(p, Rectangle)]
    assert len(boxes) == len(wall.layers) + 2          # R_si, layers, R_se
    assert len([p for p in ax.patches if isinstance(p, Circle)]) == 2   # theta_i and theta_e
    texts = {t.get_text() for t in ax.texts}
    for theta in wall.temperature_profile(20, -5).theta:
        assert f"{theta:.1f} °C" in texts
    plt.close(fig)


def test_rc_element_draws_its_capacities():
    el = tr.reduce(_wall(), order=3)
    fig, ax = plt.subplots()
    circuits.plot_rc_element(ax, el)
    boxes = [p for p in ax.patches if isinstance(p, Rectangle)]
    assert len(boxes) == 4
    texts = {t.get_text() for t in ax.texts}
    for C in el.C:
        assert f"{C/1000:.0f}" in texts
    plt.close(fig)


def test_chain_needs_one_capacity_less():
    fig, ax = plt.subplots()
    try:
        circuits.plot_chain(ax, [1, 2], [1, 2])
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")
    plt.close(fig)


def test_room_network_runs():
    fig, ax = plt.subplots()
    circuits.plot_room_network(ax)
    assert not ax.axison
    plt.close(fig)
