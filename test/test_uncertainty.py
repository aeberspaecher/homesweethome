import numpy as np

from homesweethome.building import example
from homesweethome.heatload import heat_load
from homesweethome.uncertainty import fixed, heat_load_samples, lognormal, sample, uniform


def test_sampler_moments():
    s = sample({"a": lognormal(6.0, 0.3), "b": uniform(1.0, 3.0), "c": fixed(2.0)}, n=20000, seed=1)
    assert abs(np.median(s["a"]) - 6.0) < 0.1
    assert abs(np.std(np.log(s["a"])) - 0.3) < 0.01
    assert abs(s["b"].mean() - 2.0) < 0.02 and s["b"].min() >= 1.0 and s["b"].max() <= 3.0
    assert np.all(s["c"] == 2.0)


def test_heat_load_is_linear_in_wall_u():
    # Phi_HL depends linearly on U_wall: two samples bracket the base value by
    # the transmission share of the wall, Delta Phi = Delta U * H_T,wall/U.
    haus = example("einfamilienhaus_1965")
    U = haus.constructions["aussenwand"].U
    phi = heat_load_samples(haus, {"aussenwand": np.array([U, 2*U, 0.5*U])})
    base = heat_load(haus).phi_HL
    assert np.isclose(phi[0], base)
    assert np.isclose(phi[1] - phi[0], 2*(phi[0] - phi[2]))


def test_samples_do_not_depend_on_each_other():
    haus = example("siedlungshaus_1928")
    name = next(iter(haus.constructions))
    s = {name: np.array([0.3, 1.2, 0.3]), "n50": np.array([2.0, 8.0, 2.0])}
    q = heat_load_samples(haus, s)
    assert q[0] == q[2] < q[1]
    assert heat_load(haus).phi_HL == heat_load(example("siedlungshaus_1928")).phi_HL      # the house stays as it is
