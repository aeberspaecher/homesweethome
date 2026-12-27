import numpy as np

from homesweethome.building import example, from_dict
from homesweethome.climate import ClimateData, synthetic_year
from homesweethome.constants import RHO_CP_AIR
from homesweethome.heatload import heat_load
from homesweethome.simulation import BuildingModel, _control, _SteadyControl, simulate, time_constant


def constant_climate(theta, days=30):
    n = 24*days
    z = np.zeros(n)
    return ClimateData(hour=np.arange(n) + 0.5, theta_e=np.full(n, theta), phi_e=z + 0.8,
                       beam=z, diffuse=z)


def one_room():
    return from_dict({
        "name": "Test", "location": {"theta_e": -10.0, "theta_me": 10.0},
        "n50": 3.0, "shielding": "moderate", "delta_U_tb": 0.0,
        "assemblies": {"wand": {"U": 1.0}},
        "rooms": [{"name": "R", "use": "wohnen", "area": 20.0, "height": 2.5, "elements": [
            {"assembly": "wand", "area": 40.0, "to": "outside"}]}],
    })


def design_air_change(b):
    hl = heat_load(b)
    return hl, {r.name: max(r.V_inf, r.V_min)/r.volume for r in hl.rooms}


def test_steady_state_equals_heat_load():
    """Without sun and gains the network reproduces DIN EN 12831 room by room,
    except the design factor f_g1 = 1.45 for the ground."""
    b = example()
    hl, n = design_air_change(b)
    m = BuildingModel(b, air_change=n)
    phi = m.steady_heat_loss(b.location.theta_e)
    for r, p in zip(hl.rooms, phi, strict=True):
        ground = sum(x[3] for x in r.elements if x[2] == "ground")
        expected = r.phi_T + r.phi_V - ground*(1 - 1/1.45)
        assert np.isclose(p, expected, rtol=1e-9), r.name


def test_simulation_reaches_steady_state():
    b = example()
    hl, n = design_air_change(b)
    m = BuildingModel(b, air_change=n)
    res = simulate(m, constant_climate(-12.0, days=60), internal_gains=0.0, warmup_days=30)
    assert np.allclose(res.phi_heat[-1], m.steady_heat_loss(-12.0), rtol=1e-4)
    assert np.allclose(res.theta_air[-1], [r.theta for r in b.rooms])


def test_free_floating_decay_by_hand():
    """One room, U-only wall, no internal mass: implicit Euler decay 1/(1 + dt/tau)."""
    m = BuildingModel(one_room(), internal_capacity=0.0, air_change=0.5)
    H = 40*1.0 + RHO_CP_AIR*0.5*50/3600
    C = RHO_CP_AIR*50*3.0
    assert np.isclose(time_constant(m), C/H/3600)
    res = simulate(m, constant_climate(0.0, days=2), heating=False, internal_gains=0.0,
                   warmup_days=0, theta0=20.0)
    k = np.arange(1, 49)
    assert np.allclose(res.theta_air[:, 0], 20.0/(1 + 3600*H/C)**k)


def test_energy_balance():
    """Heating and gains equal the heat flow to the boundaries plus the stored energy."""
    b = example()
    m = BuildingModel(b)
    clim = synthetic_year()
    res = simulate(m, clim, warmup_days=20, store_states=True)
    T = res.states
    U, _ = m.boundary_temperatures(clim)
    to_boundaries = (m.K @ T.T - m.BT @ U).sum()*3600       # J
    stored = (m.C*(T[-1] - T[0])).sum()                      # J, first hour not counted
    supplied = (res.phi_heat + res.phi_solar + res.phi_internal)[1:].sum()*3600
    loss_after_first = to_boundaries - ((m.K @ T[0] - m.BT @ U[:, 0]).sum()*3600)
    assert np.isclose(supplied, loss_after_first + stored, rtol=1e-8)
    assert 150 < res.q_h < 400
    res0 = simulate(m, clim, internal_gains=0.0, warmup_days=20)
    assert res0.Q_h > res.Q_h


def test_control_hits_setpoint_and_signs():
    Gaa = np.array([[1e-3, 2e-4], [2e-4, 1e-3]])
    Tf = np.array([18.0, 25.0])
    heated = np.array([True, True])
    th_h = np.array([20.0, 20.0])
    P = _control(Tf, Gaa, heated, th_h, np.array([False, False]), np.full(2, np.inf),
                 np.full(2, np.inf))
    T = Tf + Gaa @ P
    assert np.isclose(T[0], 20.0) and P[1] == 0.0 and T[1] > 20.0
    # power cap: the room stays below its set point
    P = _control(Tf, Gaa, heated, th_h, np.array([False, False]), np.full(2, np.inf),
                 np.array([500.0, np.inf]))
    assert np.isclose(P[0], 500.0) and (Tf + Gaa @ P)[0] < 20.0


def test_control_from_the_hour_before_gives_the_same_powers():
    rng = np.random.default_rng(1)
    G = np.full((4, 4), 1e-4) + np.diag([1e-3, 2e-3, 1.5e-3, 1e-3])
    heated, cooled = np.array([True, True, True, False]), np.array([False, True, False, False])
    th_h, th_c = np.full(4, 20.0), np.where(cooled, 24.0, np.inf)
    control, reused = _SteadyControl(heated, cooled, th_c), 0
    Tf = np.full(4, 20.0)
    for _ in range(400):
        Tf = 20.0 + 0.9*(Tf - 20.0) + rng.normal(size=4)
        p_max = np.array([1500.0, np.inf, 800.0, np.inf])
        before = control.state
        P = control(Tf, G, "G", th_h, p_max)
        reused += control.state is before
        assert np.allclose(0.0 if P is None else P, _control(Tf, G, heated, th_h, cooled, th_c, p_max), atol=1e-6)
    assert reused > 100


def test_summer_measures_reduce_overheating():
    b = example()
    m = BuildingModel(b)
    clim = synthetic_year()
    base = simulate(m, clim, heating=True, internal_gains=100/24)
    shaded = simulate(m, clim, internal_gains=100/24, shading=0.25)
    vent = simulate(m, clim, internal_gains=100/24, night_ventilation=2.0)
    assert shaded.overheating().sum() < base.overheating().sum()
    assert vent.overheating().sum() < base.overheating().sum()
    assert vent.night_ventilation.any()


def test_cooling_holds_upper_limit():
    b = example()
    res = simulate(BuildingModel(b), synthetic_year(), theta_cool=26.0, internal_gains=4.0)
    assert res.theta_air.max() <= 26.0 + 1e-6
    assert res.cooling_demand().sum() > 0


def test_night_ventilation_equals_higher_air_change():
    """Window ventilation applied every hour (Woodbury update) = a model with that air change."""
    b = example()
    clim = synthetic_year()
    clim.theta_e[:] = 10.0
    kw = dict(heating=False, internal_gains=0.0, warmup_days=0, theta0=30.0)
    a = simulate(BuildingModel(b, air_change=2.0), clim, **kw)
    n = simulate(BuildingModel(b, air_change=0.5), clim, night_ventilation=2.0,
                 night_hours=(0, 24), night_threshold=-100.0, **kw)
    assert n.night_ventilation[:48].all()
    assert np.allclose(a.theta_air[:48], n.theta_air[:48])


OLD_WINDOW = {"window": {"width": 1.2, "height": 1.3, "glazing": "zweifach_luft",
                         "frame": "holz_alt", "spacer": "aluminium"}}


def window_room(fenster=OLD_WINDOW):
    return from_dict({
        "name": "Fenster", "location": {"theta_e": -10.0, "theta_me": 10.0},
        "n50": 3.0, "shielding": "moderate", "delta_U_tb": 0.0,
        "assemblies": {"wand": {"U": 1.0}, "fenster": fenster},
        "rooms": [{"name": "R", "use": "wohnen", "area": 20.0, "height": 2.5, "elements": [
            {"assembly": "wand", "area": 36.0, "to": "outside"},
            {"assembly": "fenster", "area": 4.0, "to": "outside", "opening": True}]}],
    })


def test_shutters_closed_all_day_equal_a_better_window():
    """Shutters closed every hour (Woodbury update) = window with 1/(1/U_w + Delta R)."""
    dR = 0.165
    clim = constant_climate(0.0, days=10)
    kw = dict(internal_gains=0.0, warmup_days=2)
    b = window_room()
    U_w = b.constructions["fenster"].U
    m = BuildingModel(b, air_change=0.5)
    with_s = simulate(m, clim, shutters=dR, shutter_hours=(0, 24), **kw)
    better = simulate(BuildingModel(window_room({"U": 1/(1/U_w + dR)}), air_change=0.5), clim, **kw)
    assert np.allclose(with_s.phi_heat[-24:], better.phi_heat[-24:], rtol=1e-9)
    assert with_s.Q_h < simulate(m, clim, **kw).Q_h


def test_setback_lowers_set_point_in_its_hours():
    m = BuildingModel(one_room(), air_change=0.5)
    clim = constant_climate(0.0, days=5)
    res = simulate(m, clim, internal_gains=0.0, warmup_days=1, setback=(4.0, (22, 6)))
    hod = (np.asarray(clim.hour) % 24).astype(int)
    # the room never drops below the lowered set point and is at 20 degC by day
    assert np.all(res.theta_air[:, 0] >= 16.0 - 1e-9)
    assert np.allclose(res.theta_air[(hod >= 8) & (hod < 22), 0], 20.0)
    assert res.Q_h < simulate(m, clim, internal_gains=0.0, warmup_days=1).Q_h
    # zero setback changes nothing
    same = simulate(m, clim, internal_gains=0.0, warmup_days=1, setback=(0.0, (22, 6)))
    assert np.isclose(same.Q_h, simulate(m, clim, internal_gains=0.0, warmup_days=1).Q_h)
