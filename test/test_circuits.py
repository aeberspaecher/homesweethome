import matplotlib
import pytest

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


def _roof():
    db = default_db()
    return Assembly([Layer(db["gipskarton"], 0.0125),
                     Layer.framed(0.20, frame=db["nadelholz"], infill=db["mineralwolle_035"],
                                  frame_width=0.08, spacing=0.70),
                     Layer(db["holzfaser_040"], 0.06)], heat_flow="up", outside="ventilated")


def test_resistance_chain_of_a_framed_assembly_shows_the_infill_section():
    roof = _roof()
    fig, ax = plt.subplots()
    circuits.plot_resistance_chain(ax, roof)
    boxes = [p for p in ax.patches if isinstance(p, Rectangle)]
    assert len(boxes) == len(roof.layers) + 2
    plt.close(fig)


def test_house_rc2_writes_the_model_values():
    from homesweethome.identification import RC2
    m = RC2(H_ie=120, H_im=1500, H_me=280, C_i=3.6e6, C_m=7.2e7, A_sol=2.0, phi_0=400.0)
    fig, (a0, a1) = plt.subplots(1, 2)
    circuits.plot_house_rc2(a0)
    circuits.plot_house_rc2(a1, m)
    resistors = [p for p in a1.patches if isinstance(p, Rectangle)]
    assert len(resistors) == 3                     # 1/H_ie, 1/H_me, 1/H_im
    texts = " ".join(t.get_text() for t in a1.texts)
    for s in ("120 W/K", "1500 W/K", "280 W/K", "20 kWh/K", "1.0 kWh/K"):
        assert s in texts
    assert "1/H_ie" in " ".join(t.get_text() for t in a0.texts)
    plt.close(fig)


def test_lattice_draws_every_cell_and_conductance():
    from homesweethome.lattice import lattice
    lat = lattice(_roof())
    ny, nx = lat.lam.shape
    for lateral, dashed in (("full", 0), ("none", (ny - 1)*nx)):
        fig, ax = plt.subplots()
        res = circuits.plot_lattice(ax, lat, lateral=lateral, colorbar=False)
        boxes = [p for p in ax.patches if isinstance(p, Rectangle)]
        # cell backgrounds, links along x (inside, between, outside), links across
        assert len(boxes) == nx*ny + ny*(nx + 1) + (ny - 1)*nx
        assert sum(1 for l in ax.lines if l.get_linestyle() == "--") == dashed
        assert res["U"] == pytest.approx(lat.solve(lateral=lateral)["U"])
        plt.close(fig)
