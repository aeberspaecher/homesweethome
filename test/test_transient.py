import numpy as np
import pytest

from homesweethome import transient as tr
from homesweethome.assembly import Assembly, Layer
from homesweethome.materials import Material

DAY = 86400.0
BRICK = Material("b", "Ziegel", lambda_=0.8, rho=1800, c=1000, mu_min=5, mu_max=10)
INS = Material("i", "Dämmung", lambda_=0.035, rho=30, c=1030, mu_min=1, mu_max=1)
PLASTER = Material("p", "Putz", lambda_=0.7, rho=1400, c=1000, mu_min=10, mu_max=10)


def wall():
    return Assembly([Layer(PLASTER, 0.015), Layer(BRICK, 0.24), Layer(INS, 0.14), Layer(PLASTER, 0.01)])


def test_penetration_depth():
    # concrete-like: a = 0.8/(1800*1000), delta = sqrt(a P/pi)
    assert tr.penetration_depth(BRICK) == pytest.approx(np.sqrt(0.8*DAY/(np.pi*1.8e6)))


def test_layer_matrix_unimodular_and_static_limit():
    M = tr.layer_matrix(Layer(BRICK, 0.24))
    assert np.linalg.det(M) == pytest.approx(1.0)
    M = tr.layer_matrix(Layer(BRICK, 0.24), period=1e12)
    assert M[0, 1].real == pytest.approx(-0.24/0.8, rel=1e-6)
    assert M[0, 0] == pytest.approx(1.0, abs=1e-6)


def test_long_period_gives_u_value():
    d = tr.dynamic_characteristics(wall(), period=1e10)
    assert d.Y_ie.real == pytest.approx(wall().U, rel=1e-5)
    assert d.decrement == pytest.approx(1.0, abs=1e-4)


def test_semi_infinite_admittance():
    # a very thick layer without surface resistances has Y = lambda k = b sqrt(i omega)
    thick = Assembly([Layer(BRICK, 3.0)], rsi=0.0, rse=0.0)
    d = tr.dynamic_characteristics(thick)
    b = np.sqrt(0.8*1800*1000)
    assert d.Y_ii == pytest.approx(b*np.sqrt(2j*np.pi/DAY), rel=1e-6)


def test_thin_layer_effective_capacity_is_half():
    thin = Assembly([Layer(BRICK, 0.005)], rsi=0.0, rse=0.0)
    d = tr.dynamic_characteristics(thin)
    assert d.kappa_i == pytest.approx(0.5*1800*1000*0.005, rel=1e-3)


def test_matrix_method_agrees_with_finite_volumes():
    a = wall()
    net, x = tr.assembly_network(a, dx=0.002)
    assert x[0] == 0 and x[-1] == pytest.approx(a.thickness)
    for P in (DAY, 7*DAY):
        d = tr.dynamic_characteristics(a, P)
        T = net.frequency_response(2*np.pi/P, {"i": 0.0, "e": 1.0})
        assert (T["si"]/a.R_si) == pytest.approx(d.Y_ie, rel=2e-3)
        T = net.frequency_response(2*np.pi/P, {"i": 1.0, "e": 0.0})
        assert ((1 - T["si"])/a.R_si) == pytest.approx(d.Y_ii, rel=2e-3)


def test_network_steady_state_is_u_value():
    a = wall()
    net, _ = tr.assembly_network(a)
    T = net.steady_state({"i": 20.0, "e": -5.0})
    prof = a.temperature_profile(20.0, -5.0)
    assert T["si"] == pytest.approx(prof.theta_si)
    assert T["se"] == pytest.approx(prof.theta_se)


def test_inner_capacity_insulation_outside_vs_inside():
    # Insulation outside: the room sees the mass, the inner capacity is larger.
    outside = wall()
    inside = Assembly([Layer(PLASTER, 0.015), Layer(INS, 0.14), Layer(BRICK, 0.24), Layer(PLASTER, 0.01)])
    d_out, d_in = tr.dynamic_characteristics(outside), tr.dynamic_characteristics(inside)
    assert d_out.U == pytest.approx(d_in.U)
    assert d_out.kappa_i > 2*d_in.kappa_i
    assert d_in.kappa_e > 2*d_out.kappa_e


def test_tav_static_limit():
    a = wall()
    tav, lag = tr.temperature_amplitude_ratio(a, period=1e10)
    assert tav == pytest.approx(a.R_si/(a.R_si + a.R), rel=1e-5)
    tav_day, lag_day = tr.temperature_amplitude_ratio(a)
    assert tav_day < tav and 0 < lag_day < DAY


def test_reduction_converges_with_order():
    a = wall()
    target = tr.dynamic_characteristics(a)
    residuals = []
    for order in (1, 2, 3, 4):
        el = tr.reduce(a, order=order, periods=(DAY,))
        assert el.R.sum() == pytest.approx(a.R_T)
        residuals.append(el.residual)
    assert residuals[0] > residuals[1] > residuals[2]
    el = tr.reduce(a, order=4, periods=(DAY,))
    got = el.characteristics()
    assert got.Y_ie == pytest.approx(target.Y_ie, rel=1e-3)
    assert got.Y_ii == pytest.approx(target.Y_ii, rel=1e-3)


def test_reduction_tells_assemblies_apart():
    wall = lambda d, rho=1800.0: Assembly([Layer(Material("z", "Ziegel", 0.8, rho, 1000.0, 5.0, 10.0), d)])
    a = tr.reduce(wall(0.24))
    assert tr.reduce(wall(0.24)) is a
    assert tr.reduce(wall(0.36)).R.sum() > a.R.sum()
    assert tr.reduce(wall(0.24, 900.0)).C.sum() < a.C.sum()


def test_reduced_element_in_network():
    a = wall()
    el = tr.reduce(a, order=2)
    from homesweethome.network import ThermalNetwork
    net = ThermalNetwork()
    el.add_to(net, "i", "e", "w", area=10.0)
    T = net.frequency_response(2*np.pi/DAY, {"i": 0.0, "e": 1.0})
    # flux into the inside boundary per m^2 equals Y_ie of the element
    flux = (T["wc0"] - 0.0)/(el.R[0])
    assert flux == pytest.approx(el.characteristics().Y_ie, rel=1e-9)


def test_time_shift_unwrapped_for_heavy_wall():
    heavy = Assembly([Layer(PLASTER, 0.015), Layer(BRICK, 0.80), Layer(PLASTER, 0.02)])
    d = tr.dynamic_characteristics(heavy)
    assert d.time_shift > DAY/2
    # consistent with the wrapped value modulo one period
    assert (d.time_shift - d._lag(d.Y_ie)) % DAY == pytest.approx(0.0, abs=1.0)
