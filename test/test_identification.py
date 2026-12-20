import numpy as np

from homesweethome.identification import RC2, fit_rc2


def test_steady_state_and_time_constants():
    m = RC2(H_ie=100.0, H_im=1000.0, H_me=250.0, C_i=3.6e6, C_m=3.6e7, phi_0=300.0)
    # series and parallel paths: H = 100 + 1000*250/1250 = 300 W/K
    assert np.isclose(m.H, 300.0)
    assert np.isclose(m.steady_power(20.0, 0.0), 300*20 - 300)
    # constant inputs: simulation settles at theta_e + (phi_h + phi_0)/H
    ti, tm = m.simulate(np.zeros(24*60), np.full(24*60, 5700.0), theta0=0.0)
    assert np.isclose(ti[-1], 6000.0/300.0, atol=1e-3)
    # the time constants are the eigenvalues of the 2x2 system
    t1, t2 = m.time_constants
    assert t1 > t2 > 0


def test_fit_recovers_model_with_sun():
    t = np.arange(24*21)
    te = 3 + 4*np.sin(2*np.pi*(t - 9)/24) + 5*np.sin(2*np.pi*t/(24*8))
    sun = np.clip(500*np.sin(2*np.pi*(t % 24 - 6)/24), 0, None)*(1 + 0.5*np.sin(2*np.pi*t/(24*5)))
    ph = np.where((t % 24) < 17, 8000.0, 1000.0)
    true = RC2(H_ie=150, H_im=1800, H_me=300, C_i=5e6, C_m=8e7, A_sol=15.0, phi_0=350.0)
    ti, _ = true.simulate(te, ph, sun, theta0=19.0)
    m, rmse = fit_rc2(ti, te, ph, sun)
    assert rmse < 1e-6
    assert np.isclose(m.H, true.H, rtol=1e-4)
    assert np.isclose(m.A_sol, true.A_sol, rtol=1e-3)
