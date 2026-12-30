"""Timber roofs over several years against hand calculations."""

import json
from pathlib import Path

import numpy as np
import pytest
import yaml

from homesweethome import building
from homesweethome.assembly import Assembly, Layer
from homesweethome.browser import tool
from homesweethome.climate import standard_year
from homesweethome.constants import BETA_E, R_VAPOUR, SD_HUMIDITY, SIGMA
from homesweethome.hygrothermal import H_V, load_hygric, simulate, wood_equilibrium, wood_hygric
from homesweethome.materials import default_db
from homesweethome.moisture import saturation_pressure
from homesweethome.planning import quick_building
from homesweethome.roof_moisture import (RoofCases, cold_layer, decay_limit, example_roof, leak_flow, main_section, outer_temperature,
                                         roof_hygric, roof_years, with_retarder)
from homesweethome.tight_roof import tight_layer

DB = default_db()


def flat_roof(retarder="dampfbremse_var", insulation="mineralwolle_035", deck="nadelholz"):
    inner = [Layer(DB["gipskarton"], 0.0125)] + ([Layer(DB[retarder], 0.0002)] if retarder else [])
    return Assembly([*inner, Layer(DB[insulation], 0.24), Layer(DB[deck], 0.024), Layer(DB["bitumenbahn"], 0.005)],
                    heat_flow="up")


def test_wood_isotherm_passes_the_table_of_the_wood_handbook():
    # Wood Handbook, Table 4-2 at 21.1 degC: 9.2 % at 50 %, 12.0 % at 65 %, 16.0 % at 80 % humidity
    assert 100*wood_equilibrium(np.array([0.5, 0.65, 0.8]), 21.1) == pytest.approx([9.2, 12.0, 16.0], abs=0.1)
    wood = wood_hygric(80.0)
    assert float(wood.w(0.8)) == pytest.approx(80.0)
    for phi in (0.1, 0.5, 0.95):
        assert float(wood.phi(wood.w(phi))) == pytest.approx(phi)


def test_sky_loss_and_outer_temperature():
    c = standard_year()
    clear = np.argmin(c.cloud_cover())
    # clear sky: emissivity 0.711 + 0.56 t_d/100 + 0.73 (t_d/100)^2 with the dew point t_d
    p = c.phi_e[clear]*saturation_pressure(c.theta_e[clear])
    dew = 243.12*np.log(p/611.2)/(17.62 - np.log(p/611.2))
    emissivity = 0.711 + 0.56*dew/100 + 0.73*(dew/100)**2
    loss = (1 - emissivity)*(1 - 0.8*c.cloud_cover()[clear])*SIGMA*(c.theta_e[clear] + 273.15)**4
    assert c.sky_loss()[clear] == pytest.approx(loss, rel=0.02)
    assert c.sky_loss(90) == pytest.approx(0.5*c.sky_loss())
    # at night the membrane is colder than the air, at noon in June warmer
    dT = outer_temperature(c, absorptance=0.8) - c.theta_e
    assert dT[c.global_horizontal == 0].max() < 0
    assert dT[24*171 + 12] == pytest.approx(0.04*(0.8*c.global_horizontal[24*171 + 12] - 0.9*c.sky_loss()[24*171 + 12]))
    assert outer_temperature(c, shade=1.0) == pytest.approx(c.theta_e)


def test_wet_surface_dries_through_the_air_film():
    # Saturated brick next to air of 50 %: capillary water keeps the surface wet, so that the film
    # alone sets the rate, beta (p_s - p_e). Diffusion through the dry pores would be far slower.
    wall = Assembly([Layer(DB["vollziegel"], 0.2)])
    r = simulate(wall, 10.0, 0.5, 10.0, 0.5, phi0=0.999, theta0=10.0, steps=12, sd_si=1e6)
    lost = r.total_water()[0] - r.total_water()[-1]
    pe = 0.5*saturation_pressure(10.0)
    # the latent heat cools the surface, at most to the wet bulb: h_v beta (p_s - p_e) = (10 - T)/R_se
    T = np.linspace(0.0, 10.0, 10001)
    T = T[np.argmin(np.abs(H_V*BETA_E*(saturation_pressure(T) - pe) - (10 - T)/0.04))]
    assert BETA_E*(saturation_pressure(T) - pe)*12*3600 < lost < BETA_E*(saturation_pressure(10.0) - pe)*12*3600


def test_water_balance_of_a_closed_roof_over_a_winter():
    # condensate in the mineral wool, whose pores hold next to nothing: no water may appear or vanish
    c = standard_year()
    n = 24*90
    r = simulate(flat_roof(), 20.0, 0.5, outer_temperature(c)[:n], 0.8, phi0=0.9, dx=[0.005, 0.005, 0.02, 0.0025, 0.005],
                 sd_si=1e7, sd_se=1e7)
    assert r.total_water() == pytest.approx(r.total_water()[0], abs=1e-3)


def test_leaking_air_leaves_its_water_on_the_sheathing():
    # 20 degC/50 % inside, 0 degC outside, 0.01 m^3/(m^2 h): c_i - c_s(T of the sheathing), all kept in a closed roof
    n = 24*20
    r = simulate(flat_roof(), 20.0, 0.5, 0.0, 0.8, phi0=0.5, theta0=0.0, dx=[0.005, 0.005, 0.02, 0.0025, 0.005], steps=n,
                 leak=0.01, leak_layer=3, sd_si=1e7, sd_se=1e7)
    T = r.theta[1:, r.layer == 3][:, 0]
    c_i = 0.5*saturation_pressure(20.0)/(R_VAPOUR*293.15)
    c_s = saturation_pressure(T)/(R_VAPOUR*(T + 273.15))
    assert r.total_water()[-1] - r.total_water()[0] == pytest.approx((0.01*(c_i - c_s)).sum(), rel=1e-3)
    with pytest.raises(ValueError):
        simulate(flat_roof(), 20.0, 0.5, 0.0, 0.8, steps=1, leak=0.01)


def test_variable_retarder_opens_in_humid_air():
    # Steady vapour flow at 20 degC through a board of s_d = 1 m and the retarder: the humidity between
    # them follows from the s_d the retarder has at its own mean humidity.
    board = Layer(DB["eps_035"].with_(key="platte", mu_min=100.0, mu_max=100.0), 0.01)
    points = SD_HUMIDITY["dampfbremse_var"]
    between = np.linspace(0.0, 1.0, 100001)
    seen = []
    for inside, outside in ((0.95, 0.75), (0.45, 0.15)):
        r = simulate(Assembly([board, Layer(DB["dampfbremse_var"], 0.0002)]), 20.0, inside, 20.0, outside, phi0=inside,
                     theta0=20.0, dx=0.001, steps=500, beta_i=1e-5, beta_e=1e-5)
        sd = np.interp((between + outside)/2, (0.25, 0.72, 0.90), points)
        exact = between[np.argmin(np.abs((inside - between)/1.0 - (between - outside)/sd))]
        middle = r.phi[-1, -1]                    # centre of the retarder
        assert middle == pytest.approx((exact + outside)/2, abs=0.003)
        seen.append((middle - outside)/(inside - middle))
    assert seen[1] > 2*seen[0]                    # dry, it takes most of the pressure drop


def test_moist_brick_conducts_better():
    # design value at 80 % humidity; b = 8 % per mass per cent
    h = load_hygric()["vollziegel"]
    wall = Assembly([Layer(DB["vollziegel"], 0.3)])
    wet = simulate(wall, 20.0, 0.5, 0.0, 0.8, w0=np.full(60, 180.0), theta0=10.0, steps=100, sd_si=1e7, sd_se=1e7,
                   liquid="none")
    lam = DB["vollziegel"].lambda_*(1 + 0.08*100*180/1800)/(1 + 0.08*100*h.w80/1800)
    R = 0.25 + 0.3/lam + 0.04
    assert wet.theta[-1, 0] == pytest.approx(20 - 20/R*(0.25 + 0.0025/lam), abs=0.15)


def test_helpers():
    assert decay_limit(0.0) == pytest.approx(0.95)
    assert decay_limit(30.0) == pytest.approx(0.86)
    assert leak_flow(0.2, 6.0, 20.0, 25.0) == 0.0
    assert cold_layer(flat_roof()) == 3
    rafters = Layer.mixed(0.24, [(DB["nadelholz"], 0.12), (DB["mineralwolle_035"], 0.88)])
    roof = Assembly([Layer(DB["gipskarton"], 0.0125), rafters, Layer(DB["nadelholz"], 0.024)], heat_flow="up")
    assert main_section(roof).layers[1].parts[0][0].key == "mineralwolle_035"
    with pytest.raises(ValueError):
        cold_layer(Assembly([Layer(DB["nadelholz"], 0.1)]))
    with pytest.raises(ValueError):
        roof_years(Assembly(flat_roof().layers, outside="ventilated"))


@pytest.mark.slow
def test_dark_roof_with_variable_retarder_dries_and_others_do_not():
    dark = roof_years(flat_roof(), absorptance=0.8, years=3)
    bright = roof_years(flat_roof(), absorptance=0.3, years=3)
    bare = roof_years(flat_roof(retarder=None), absorptance=0.8, years=3)
    u = [r.summary()["wood"][0]["u_max"] for r in (dark, bright, bare)]
    assert u[0] < u[1] < 0.20 < u[2]
    assert dark.summary()["decay_days"] == 0
    assert bare.summary()["decay_days"] > 30 and not bare.summary()["passed"]
    # closed by a vapour barrier on both sides, the leak alone wets the sheathing year by year
    tight = roof_years(flat_roof("alu_dampfsperre"), absorptance=0.8, years=3).wood_moisture(3).reshape(3, 365).max(axis=1)
    assert np.all(np.diff(tight) > 0.002)




def test_leaks_condense_on_the_sheathing_not_on_foil_or_air():
    # insulated service cavity, retarder, rafters, air, sheathing: the sheathing is meant
    roof = Assembly([Layer(DB["gipskarton"], 0.0125), Layer(DB["mineralwolle_035"], 0.04), Layer(DB["dampfbremse_var"], 0.0002),
                     Layer(DB["mineralwolle_035"], 0.2), Layer.air(0.03), Layer(DB["nadelholz"], 0.024),
                     Layer(DB["bitumenbahn"], 0.005)], heat_flow="up")
    assert cold_layer(roof) == 5


def test_with_retarder_swaps_only_the_foil_inside():
    roof = flat_roof("pe_folie")
    keys = [la.parts[0][0].key for la in with_retarder(roof, "variabel").layers]
    assert keys == ["gipskarton", "dampfbremse_var", "mineralwolle_035", "nadelholz", "bitumenbahn"]
    assert len(with_retarder(roof, "keine").layers) == 4
    assert [la.parts[0][0].key for la in with_retarder(flat_roof(None), "alu").layers][1] == "alu_dampfsperre"


def test_wood_without_data_borrows_them_by_density():
    hygric, notes = roof_hygric(flat_roof(deck="brettsperrholz"))
    assert hygric["brettsperrholz"].w80/DB["brettsperrholz"].rho == pytest.approx(hygric["nadelholz"].w80/DB["nadelholz"].rho)
    assert len(notes) == 1 and "Brettsperrholz" in notes[0]


def test_every_wooden_material_can_be_calculated():
    for m in DB:
        if m.category == "Holz und Holzwerkstoffe":
            hygric, _ = roof_hygric(flat_roof(deck=m.key))
            assert 0.10 < hygric[m.key].w80/m.rho < 0.20            # 10 to 20 mass-% at 80 % humidity


def test_cases_are_the_ends_of_the_range_and_refuse_open_roofs():
    run = RoofCases(flat_roof(), absorptance=0.3)
    run.runs["mittel"].advance()
    one = roof_years(flat_roof(), years=1, absorptance=0.3)
    assert run.runs["mittel"].result().w == pytest.approx(one.w)
    assert run.wood == 3 and not run.runs["mittel"].done
    with pytest.raises(ValueError, match="nicht dicht"):
        RoofCases(Assembly(flat_roof().layers[:-1], heat_flow="up"))


def test_page_computes_the_flat_roof_of_1995_year_by_year():
    text = json.dumps(quick_building({"year": 1930, "length": 10.0, "width": 9.0}))
    assert "Holzdach" in json.loads(tool("roof", text, json.dumps({"run": {}})))["error"]
    house = json.dumps(yaml.safe_load((Path(building.__file__).parent/"data"/"buildings"/"einfamilienhaus_1995.yaml").read_text("utf-8")))
    p = {"run": {"retarder": "variabel", "absorptance": 0.8}, "case": "mittel"}
    r = json.loads(tool("roof_year", house, json.dumps(p)))
    assert r == {"years": 1, "done": False, "state": None}
    tool("roof_year", house, json.dumps({**p, "case": "unguenstig"}))
    r = json.loads(tool("roof", house, json.dumps(p)))
    assert r["label"] == "Flachdach" and r["tilt"] == 0 and r["variable"] and r["limit"] == 0.18
    assert list(r["cases"]) == ["mittel", "unguenstig"] and len(r["cases"]["mittel"]["u"]) == 52
    assert [la["name"] for la in r["layers"]][1].startswith("Feuchtevariable")
    # an assembly of the workshop
    spec = {"heat_flow": "up", "outside": "air", "layers": [["gipskarton", 0.0125], ["mineralwolle_035", 0.2], ["nadelholz", 0.024], ["bitumenbahn", 0.005]]}
    r = json.loads(tool("roof_year", house, json.dumps({"run": {"spec": spec, "tilt": 30, "orientation": "N"}, "case": "mittel"})))
    assert r["years"] == 1


def test_example_roofs_are_tight_and_insulation_on_top_warms_the_sheathing():
    warm, cold = example_roof("beispiel_aufdach"), example_roof("beispiel_flach")
    for roof in (warm, cold):
        assert tight_layer(roof) is not None and main_section(roof).layers[cold_layer(main_section(roof))].parts[0][0].key == "nadelholz"
    # 10 cm of 0.035 below, 16 cm above: the sheathing keeps about 60 % of the temperature difference
    s = main_section(warm).layer_resistances()
    assert s[5]/sum(s) == pytest.approx(0.16/0.26, abs=0.04)
