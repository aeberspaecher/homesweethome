"""Physical constants and normative boundary conditions.

All quantities are in SI units: metres, kelvin or degrees Celsius for
temperatures where the text says so, pascal, seconds, kilograms.

The surface resistances follow DIN EN ISO 6946 (heat transfer, U-values) and
DIN 4108-3 / DIN 4108-2 (moisture and mould checks, which use a larger
interior resistance to model furniture, corners and curtains). The climate of
the Glaser method follows DIN 4108-3:2018. The norms themselves are the
reference; the values here are collected for convenience and checked by the
tests only for consistency, so compare them with the current edition before a
formal proof (DIN 4108-3 was revised again in 2024, mostly for components
with waterproofing).

References
----------
DIN EN ISO 6946:2018, Building components and building elements - Thermal
resistance and thermal transmittance - Calculation methods.

DIN 4108-2:2013, Wärmeschutz und Energie-Einsparung in Gebäuden - Teil 2:
Mindestanforderungen an den Wärmeschutz.

DIN 4108-3:2018, Wärmeschutz und Energie-Einsparung in Gebäuden - Teil 3:
Klimabedingter Feuchteschutz.

DIN EN ISO 13788:2013, Hygrothermal performance of building components and
building elements - Internal surface temperature to avoid critical surface
humidity and interstitial condensation.
"""

#: Absolute zero in degrees Celsius.
T_ZERO_CELSIUS = 273.15

#: Specific gas constant of water vapour in J/(kg K).
R_VAPOUR = 461.5

#: Water vapour permeability of still air in kg/(m s Pa), DIN EN ISO 13788.
#: DIN 4108-3:2001 used 1/delta_0 = 1.5e6 m^2 h Pa/kg, that is 1.85e-10.
DELTA_AIR = 2.0e-10

#: Seconds per day.
DAY = 86400.0

# --- Surface resistances for U-values (DIN EN ISO 6946, Table 7), m^2 K/W --
#: Interior surface resistance by direction of heat flow.
R_SI = {"up": 0.10, "horizontal": 0.13, "down": 0.17}
#: Exterior surface resistance (in contact with outside air).
R_SE = 0.04

# --- Surface resistances for moisture checks, m^2 K/W ---------------------
#: Interior surface resistance for mould and Glaser checks (DIN 4108-2/-3).
R_SI_MOISTURE = 0.25
#: Exterior surface resistance for mould and Glaser checks.
R_SE_MOISTURE = 0.04

# --- Mould criterion of DIN 4108-2 ----------------------------------------
#: Minimum temperature factor f_Rsi at thermal bridges and on every surface.
F_RSI_MIN = 0.70
#: Interior climate of the mould check: 20 degC, 50 % relative humidity.
MOULD_THETA_I = 20.0
MOULD_PHI_I = 0.50
#: Exterior temperature of the mould check, degC.
MOULD_THETA_E = -5.0
#: Critical surface humidity for mould growth (80 % relative humidity).
MOULD_PHI_CRIT = 0.80

# --- Glaser method of DIN 4108-3:2018 --------------------------------------
#: Condensation period (December to February): 90 days, inside 20 degC/50 %,
#: outside -5 degC/80 %.
GLASER_CONDENSATION = {
    "theta_i": 20.0, "phi_i": 0.50,
    "theta_e": -5.0, "phi_e": 0.80,
    "days": 90.0,
}
#: Evaporation period (June to August): 90 days, vapour pressure 1200 Pa on
#: both sides and a saturation pressure in the condensation zone of 1700 Pa
#: for walls and ceilings, 2000 Pa for roofs.
GLASER_EVAPORATION = {
    "p_i": 1200.0, "p_e": 1200.0,
    "p_sat_zone": {"wall": 1700.0, "roof": 2000.0},
    "days": 90.0,
}
#: Climates of the Glaser method by edition of DIN 4108-3, as pairs
#: (condensation period, evaporation period). "2018" is the default. The
#: 2001 edition used outside -10 degC/80 % for 60 days and, in the
#: evaporation period, 12 degC/70 % on both sides (982 Pa) with 12 degC/100 %
#: in the condensation zone (1403 Pa); its special rule for roofs (warmer
#: roof surface) is not implemented, hence no "roof" entry. Sources:
#: DIN 4108-3:2001-07 and DIN 4108-3:2018-10. The 2024 edition keeps the
#: 2018 climate for ordinary components (its changes concern components
#: with waterproofing); check before relying on it.
GLASER_NORMS = {
    "2018": (GLASER_CONDENSATION, GLASER_EVAPORATION),
    "2001": (
        {"theta_i": 20.0, "phi_i": 0.50, "theta_e": -10.0, "phi_e": 0.80, "days": 60.0},
        {"p_i": 982.0, "p_e": 982.0, "p_sat_zone": {"wall": 1403.0}, "days": 90.0},
    ),
}
#: Minimum drying reserve of DIN 68800-2:2012 (and DIN 4108-3:2018) for
#: timber components, kg/(m^2 a): roofs 0.250, walls and ceilings 0.100.
DRYING_RESERVE_MIN = {"roof": 0.250, "wall": 0.100}
#: Largest admissible mass of condensate in kg/m^2, and the smaller limit for
#: condensation at the interface to a layer that does not take up water
#: capillarily.
GLASER_MAX_CONDENSATE = 1.0
GLASER_MAX_CONDENSATE_NONCAPILLARY = 0.5
