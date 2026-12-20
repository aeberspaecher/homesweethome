import numpy as np
import pytest

from homesweethome.network import ThermalNetwork


def rc():
    net = ThermalNetwork()
    net.add_node("m", C=3600.0)
    net.add_resistance("m", "out", 2.0)
    return net


def test_relaxation_matches_exponential():
    t = np.linspace(0, 4*7200, 2001)
    res = rc().simulate(t, {"out": 0.0}, T0={"m": 1.0})
    assert np.allclose(res["m"], np.exp(-t/7200), atol=2e-5)


def test_implicit_euler_first_order_and_no_overshoot():
    t = np.linspace(0, 7200, 51)
    res = rc().simulate(t, {"out": 0.0}, T0=1.0, theta=1.0)
    assert np.all(np.diff(res["m"]) < 0) and np.all(res["m"] > 0)


def test_steady_state_divider_and_input():
    net = ThermalNetwork()
    net.add_node("a")
    net.add_resistance("i", "a", 1.0)
    net.add_resistance("a", "e", 3.0)
    net.add_input("sun", "a")
    T = net.steady_state({"i": 20.0, "e": 0.0})
    assert T["a"] == pytest.approx(15.0)
    T = net.steady_state({"i": 0.0, "e": 0.0}, {"sun": 4.0})
    assert T["a"] == pytest.approx(4.0*0.75)


def test_frequency_response_first_order():
    net = rc()
    omega = 2*np.pi/86400
    T = net.frequency_response(omega, {"out": 1.0})["m"]
    assert T == pytest.approx(1/(1 + 1j*omega*7200))


def test_periodic_simulation_matches_frequency_response():
    net = rc()
    P = 86400.0
    t = np.arange(0, 5*P + 1, 300.0)
    res = net.simulate(t, {"out": np.cos(2*np.pi*t/P)}, T0=0.0)
    amp = net.frequency_response(2*np.pi/P, {"out": 1.0})["m"]
    expected = np.real(amp*np.exp(2j*np.pi*t/P))
    last = t > 4*P
    assert np.allclose(res["m"][last], expected[last], atol=2e-4)


def test_heat_flow_and_errors():
    net = rc()
    assert net.heat_flow({"m": 3.0, "out": 1.0}, "m", "out") == pytest.approx(1.0)
    with pytest.raises(ValueError):
        net.add_conductance("x", "y", 1.0)
    with pytest.raises(ValueError):
        net.steady_state({})
