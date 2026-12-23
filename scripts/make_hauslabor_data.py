"""Write the data of the Hauslabor page (docs/_extra/hauslabor/data.js).

The page is a simplified model of the example buildings that runs in the
browser: heat transfer coefficients per component group and ventilation from
`homesweethome.heatload`, daily climate means of the three standard years
(`homesweethome.climate.standard_year`: kalt, mittel, warm) with the solar
irradiance on vertical windows, and the hourly simulation of
`homesweethome.simulation` in each year as a reference to calibrate against
(`homesweethome.hauslabor`). Run after changing the example buildings::

    python scripts/make_hauslabor_data.py
"""
import json
from pathlib import Path

import numpy as np

from homesweethome.building import example
from homesweethome.climate import STANDARD_YEARS, standard_year
from homesweethome import moisture
from homesweethome.constants import (AIRTIGHTNESS_LIMIT_N50, ASBESTOS_LAST_YEAR, CO2_FACTOR, CO2_PRICE_BEHG, CO2_PRICE_FACTOR, CO2_PRICE_SCENARIOS,
                                     DELTA_AIR, DHW_DEMAND, DRYING_RESERVE, EFFICIENCY_CLASSES, ELECTRICITY_PRICE, F_RSI_MIN,
                                     GAS_HS_HI, GLASER_CONDENSATION, GLASER_EVAPORATION, GLASER_MAX_CONDENSATE,
                                     HP_APPROACH, HP_EXERGETIC_EFFICIENCY, HP_SUPPLY_ADVISED, MOULD_PHI_I, MOULD_THETA_E,
                                     MOULD_THETA_I, PREFAB_POLLUTANTS_YEAR, PRIMARY_ENERGY_FACTOR, R_MIN_TOP_CEILING, R_SE_MOISTURE,
                                     R_SI, R_SI_MOISTURE, U_MAX_BEG_EM, U_MAX_GMODG, VAT)
from homesweethome.browser import catalogue
from homesweethome.heating_comparison import PRICES
from homesweethome.hauslabor import AZIMUTH, corner_factors, house_data
from homesweethome.planning import _new_window

#: Pyodide release the page loads on demand (CPython for WebAssembly with NumPy,
#: SciPy and PyYAML); see https://pyodide.org.
PYODIDE = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/"
ROOT = Path(__file__).resolve().parent.parent
AZ = AZIMUTH
WINDOW = next(c for c in example("einfamilienhaus_1965").constructions.values() if c.window)


def house(name, label):
    return house_data(example(name), label)


days = 365


def daily(klima):
    """Daily means of the outside temperature and of the irradiance on vertical windows."""
    te = klima.theta_e[:24*days].reshape(days, 24).mean(axis=1)
    sol = {k: (klima.on_surface(90, az)[:24*days].reshape(days, 24).mean(axis=1)) for k, az in AZ.items()}
    return {"theta_e": np.round(te, 2).tolist(), "solar": {k: np.round(v, 1).tolist() for k, v in sol.items()}}


climates = {k: {"name": STANDARD_YEARS[k]["name"], "region": STANDARD_YEARS[k]["region"],
                "theta_mean": STANDARD_YEARS[k]["theta_mean"], **daily(standard_year(k))}
            for k in STANDARD_YEARS}
data = {
    "source": "homesweethome, scripts/make_hauslabor_data.py",
    "climates": climates,
    "heat_pump": {"eta": HP_EXERGETIC_EFFICIENCY, "approach": HP_APPROACH},
    "co2": CO2_FACTOR,
    "dhw": DHW_DEMAND,
    # ct/kWh; gas as on the bill (gross calorific value), hs_hi turns it into the price per kWh of net calorific value
    "prices": {"gas": round(100*PRICES["gas"], 2), "wp": round(100*PRICES["strom"], 2), "haus": round(100*ELECTRICITY_PRICE, 2),
               "hs_hi": GAS_HS_HI},
    # U-values of the new windows the renovation roadmap offers
    "glazings": {g: round(_new_window(WINDOW, g).U, 2) for g in ("zweifach", "dreifach", "dreifach_passiv")},
    "catalogue": json.loads(catalogue()),
    "moisture": {"P0": moisture._P0, "A_water": moisture._A_WATER, "B_water": moisture._B_WATER,
                 "A_ice": moisture._A_ICE, "B_ice": moisture._B_ICE, "delta_air": DELTA_AIR,
                 "condensation": GLASER_CONDENSATION, "evaporation": GLASER_EVAPORATION,
                 "max_condensate": GLASER_MAX_CONDENSATE, "R_si": R_SI_MOISTURE, "R_se": R_SE_MOISTURE,
                 "mould": {"theta_i": MOULD_THETA_I, "phi_i": MOULD_PHI_I, "theta_e": MOULD_THETA_E,
                           "f_rsi_min": F_RSI_MIN,
                           "theta_si_min": round(float(moisture.mould_surface_temperature(
                               MOULD_THETA_I, MOULD_PHI_I)), 2)}},
    # for the hints (hinweise.js); a ceiling below an attic has R_si on both sides
    "limits": {"u_law": U_MAX_GMODG, "u_grant": U_MAX_BEG_EM, "u_top_ceiling": round(1/(R_MIN_TOP_CEILING + 2*R_SI["up"]), 3),
               "drying_reserve": DRYING_RESERVE, "asbestos_year": ASBESTOS_LAST_YEAR, "prefab_year": PREFAB_POLLUTANTS_YEAR, "supply_heat_pump": HP_SUPPLY_ADVISED,
               "n50_ventilation": AIRTIGHTNESS_LIMIT_N50["mit"], "f_rsi_min": F_RSI_MIN,
               "theta_si_min": round(float(moisture.mould_surface_temperature(MOULD_THETA_I, MOULD_PHI_I)), 2), "corner": corner_factors()},
    "co2_price": {"behg": CO2_PRICE_BEHG, "scenarios": CO2_PRICE_SCENARIOS, "factor": CO2_PRICE_FACTOR,
                  "vat": VAT},
    "primary_energy": PRIMARY_ENERGY_FACTOR,
    "classes": EFFICIENCY_CLASSES,
    "pyodide": PYODIDE,
    "houses": {"einfamilienhaus_1965": house("einfamilienhaus_1965", "Einfamilienhaus 1965"),
               "siedlungshaus_1928": house("siedlungshaus_1928", "Siedlungshaus 1928"),
               "einfamilienhaus_1995": house("einfamilienhaus_1995", "Einfamilienhaus 1995 mit Anbau"),
               "stadthaus_1905": house("stadthaus_1905", "Stadthaus 1905 (Reihenhaus, Denkmal)"),
               "fertighaus_1975": house("fertighaus_1975", "Fertighaus 1975 (Holztafel, Einrohrheizung)")},
}
out = ROOT/"docs"/"_extra"/"hauslabor"/"data.js"
out.write_text("// Generated by scripts/make_hauslabor_data.py; do not edit.\nconst DATA = "
               + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
print("wrote", out)
for k, h in data["houses"].items():
    print(k, round(h["phi_HL"]), h["Q_ref"], h["H_V"], h["n"])
