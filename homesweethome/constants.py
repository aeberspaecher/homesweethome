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

# --- Air layers and air voids (DIN EN ISO 6946:2018, 6.9 and annex D) -----
#: Hemispherical emissivity of ordinary building surfaces (not low-e) and the
#: radiative coefficient of a black body at 10 degC, h_ro = 4 sigma T^3, in
#: W/(m^2 K). The emissivity factor of two such surfaces facing each other is
#: E = 1/(1/eps + 1/eps - 1) = 0.82.
EPS_SURFACE = 0.9
H_RO = 5.1

# --- Surface resistances for moisture checks, m^2 K/W ---------------------
#: Interior surface resistance for mould and Glaser checks (DIN 4108-2/-3).
R_SI_MOISTURE = 0.25
#: Exterior surface resistance for mould and Glaser checks.
R_SE_MOISTURE = 0.04

# --- Indoor humidity classes (DIN EN ISO 13788:2013, annex A) --------------
#: Excess of the indoor over the outdoor vapour concentration in kg/m^3 at
#: monthly mean outside temperatures of 0 degC and below, by humidity class:
#: 1 storage, 2 offices and dwellings with normal occupancy and ventilation,
#: 3 buildings with unknown occupancy, 4 sports halls, kitchens, canteens,
#: 5 special buildings (laundry, brewery, swimming pool). The excess falls
#: linearly to zero at 20 degC.
HUMIDITY_CLASS_DV = {1: 0.002, 2: 0.004, 3: 0.006, 4: 0.008, 5: 0.010}

# --- Comfort field of air temperature and relative humidity -----------------
#: Corners (air temperature in degC, relative humidity as a fraction) of the
#: fields "behaglich" and "noch behaglich" after F. v. Leusden and H. Freymark,
#: Darstellung der Raumbehaglichkeit für den praktischen Gebrauch,
#: Gesundheits-Ingenieur 72 (1951), 271-273. Not a standard: the corners are
#: read off the usual reproductions of the figure (as in the edar course
#: material of HSLU, comfortTempHum.Rmd) and are good to about half a kelvin
#: and a few percent.
COMFORT_FIELD = {
    "behaglich": ((19.0, 0.38), (17.5, 0.74), (22.5, 0.65), (24.0, 0.35)),
    "noch behaglich": ((20.0, 0.20), (17.0, 0.40), (16.0, 0.75), (17.0, 0.85), (21.5, 0.80),
                       (25.0, 0.60), (27.0, 0.30), (25.5, 0.20)),
}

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
#: Materials that do not take up water capillarily (W_w < 0.1 kg/(m^2 h^0.5)): DIN 4108-3:2018-10, 5.2.2, names metals,
#: foils and most insulation of plastic foam or mineral wool. By category and by the start of the key.
NONCAPILLARY = {
    "categories": ("Bahnen und Folien", "Metalle und Glas"),
    "keys": ("mineralwolle", "steinwolle", "mw_", "schlackenwolle", "eps_", "xps_", "pir_", "pur_", "pf_", "uf_schaum",
             "schaumglas", "vip_", "aerogel_matte"),
}
#: Material keys that count as solid wood for the moisture limits; all other wood based materials count as panels.
#: Cross-laminated timber is glued from boards of solid wood.
SOLID_WOOD = ("nadelholz", "laubholz", "brettsperrholz")
#: Largest admissible rise of the moisture content of wood by the condensate,
#: as a mass fraction (DIN 4108-3:2018-10, 5.2.2 d): 5 % for solid wood, 3 % for
#: wood-based panels (wood wool and multilayer boards are exempt).
WOOD_MOISTURE_RISE_MAX = {"solid": 0.05, "panel": 0.03}
#: Hot, humid outer side for reverse diffusion (not a norm climate): outer layers
#: of 40 degC at 60 % (4.4 kPa, as given off by damp wood or brick in the sun; example
#: climate of ubakus.de, "Tauwasser im Sommer") for 8 hours, room at 24 degC/50 %.
REVERSE_DIFFUSION_CLIMATE = {
    "theta_i": 24.0, "phi_i": 0.50,
    "theta_e": 40.0, "phi_e": 0.60,
    "days": 8.0/24.0,
}
#: s_d in m of moisture-variable vapour retarders in humid summer conditions, by
#: material key; the material itself holds the winter value (Isover Vario KM
#: Duplex UV: 0.3 to 5 m, manufacturer).
SD_SUMMER = {"dampfbremse_var": 0.3}
#: From this s_d (m) on a layer outside the insulation counts as tight, so that a timber roof dries
#: only to the room (assumption; bitumen and plastic membranes and sheet metal have 100 m and more).
SD_TIGHT = 10.0
#: Rules for flat timber roofs without a simulation (WTA-Merkblatt 6-8:2016, consensus paper Leipzig 2011):
#: least slope in %, largest air permeability q50 in m^3/(m^2 h), and the share of the insulation above the
#: membrane from which shade and covering no longer matter.
FLAT_ROOF_RULES = {"slope": 3.0, "q50": 1.5, "share_above": 2/3}
#: Annual mean temperatures in degC between which the "cold" limits hold; above it the "warm" ones.
WARM_REGION_THETA = (6.5, 9.0)
#: Pitch in degrees up to which a tight pitched roof with a moisture-variable vapour retarder of the second
#: generation dries, and whether the limit itself still does (Kehl, Künzel 2016, as quoted by ubakus.de).
PITCHED_ROOF_LIMITS = {
    "warm": {"S": (90, True), "SE": (90, True), "SW": (90, True), "E": (60, True), "W": (60, True),
             "NE": (40, True), "NW": (40, True), "N": (40, False)},
    "cold": {"S": (90, True), "SE": (60, False), "SW": (60, False), "E": (40, False), "W": (40, False),
             "NE": (20, True), "NW": (20, True), "N": (20, False)},
}
#: Interior insulation of exposed timber framing (WTA-Merkblatt 8-1 and 8-5, as quoted by K. Sedlbauer and M. Krus,
#: Möglichkeiten der Innendämmung beim Fachwerkbau, Fraunhofer IBP): largest added thermal
#: resistance in m^2 K/W, range of s_d in m from the room to the old wall, largest driving rain in
#: l/m^2 per year, largest s_d of paint on infill and on wood in m.
TIMBER_FRAME_RULES = {"delta_R": 0.8, "sd": (0.5, 2.0), "driving_rain": 150.0, "sd_infill": 0.1, "sd_wood": 0.5}
#: Cost of blowing insulation into the cavity of a two-leaf wall, EUR per m^2 of wall: low, high
#: (Deutsche Umwelthilfe, Factsheet Einblasdämmung, March 2022).
CAVITY_FILL_COSTS = (20.0, 45.0)
#: Largest share of the total thermal resistance that may lie on the room side
#: of a vapour barrier in a roof without a moisture proof (DIN 4108-3, roofs;
#: as cited by baunetzwissen.de, "Belüftetes Dach (III): Dampfsperre").
LINING_MAX_R_SHARE = 0.20
#: From this s_d (m) on a membrane counts as vapour retarding (DIN 4108-3:
#: up to 0.5 m a layer is "diffusionsoffen").
SD_RETARDING = 0.5
#: Least s_d (m) in the Glaser method for the outermost layer and layers outside the insulation (DIN 4108-3:2018-10, A.2.3).
SD_MIN_OUTER = 0.1
#: s_d (m) of a still air layer in the Glaser method, whatever its thickness (DIN 4108-3:2018-10, A.2.3).
SD_AIR = 0.01
GLASER_MAX_CONDENSATE_NONCAPILLARY = 0.5

# --- Heating load (DIN EN 12831-1, simplified method) ----------------------
#: Volumetric heat capacity of air used by the standard, rho*c_p = 0.34
#: Wh/(m^3 K), in J/(m^3 K).
RHO_CP_AIR = 0.34*3600.0
#: Minimum air change rates in 1/h by room use: 0.5 for living rooms, kitchens
#: and bathrooms with a window (DIN/TS 12831-1:2020, as quoted by K. Jagnow and
#: D. Wolff, Heizlastberechnung, 2019, delta-q.de). The older DIN EN 12831:2003
#: had 1.5 for kitchens and bathrooms. For side rooms nobody stays in, the source
#: gives 0; the default here stays at 0.5, on the safe side. Override per room
#: with n_min.
N_MIN = {"wohnen": 0.5, "schlafen": 0.5, "kind": 0.5, "arbeiten": 0.5, "kueche": 0.5,
         "bad": 0.5, "wc": 0.5, "flur": 0.5, "treppenhaus": 0.5, "abstell": 0.5, "keller": 0.5}
#: Design room temperatures in degC by use (DIN/TS 12831-1:2020, table 32, as
#: quoted in the literature, e.g. Markert, Praxis Heizlastberechnung): living
#: rooms, kitchens, WCs and halls inside the dwelling 20, bathrooms 24, heated
#: common stairwells outside the dwellings 15. "abstell" (heated store rooms)
#: 15 and "keller" (heated cellar) 10 are practical values, not lines of the
#: table. Defaults; override per room with theta.
THETA_INT = {"wohnen": 20.0, "schlafen": 20.0, "kind": 20.0, "arbeiten": 20.0,
             "kueche": 20.0, "bad": 24.0, "wc": 20.0, "flur": 20.0, "treppenhaus": 15.0,
             "abstell": 15.0, "keller": 10.0}
#: Shielding coefficient e of the infiltration formula V_inf = 2 V n50 e eps
#: (DIN EN 12831:2003, table D.8), by shielding class, for rooms with one
#: exposed opening and with more than one; rooms without openings: 0.
SHIELDING = {"none": (0.03, 0.05), "moderate": (0.02, 0.03), "good": (0.01, 0.02)}
#: Height correction factor eps of the infiltration formula by the height of
#: the room centre above ground level, m (DIN EN 12831:2003, table D.9):
#: up to 10 m 1.0, above 10 m up to 30 m 1.2, above 30 m 1.5. Pairs of
#: (upper limit, eps).
HEIGHT_FACTOR = ((10.0, 1.0), (30.0, 1.2), (float("inf"), 1.5))
#: Ground: correction factor f_g1 for the annual variation of the outside
#: temperature and G_w for groundwater less than 1 m below the slab
#: (DIN EN 12831:2003, 7.1.3).
F_G1 = 1.45
G_W = {False: 1.0, True: 1.15}
#: Thermal conductivity of the ground for DIN EN ISO 13370 (clay/silt),
#: W/(m K).
LAMBDA_GROUND = 2.0

# --- Summer heat protection and dynamic simulation (DIN 4108-2) -------------
#: Upper limit of the operative room temperature in degC by summer climate
#: region A (cool), B (moderate), C (hot) of DIN 4108-2:2013-02, table 9.
THETA_SUMMER = {"A": 25.0, "B": 26.0, "C": 27.0}
#: Admissible overheating degree-hours above THETA_SUMMER per year, K h/a
#: (DIN 4108-2:2013-02, 8.4): 1200 for residential, 500 for non-residential.
OVERHEATING_LIMIT = {"wohnen": 1200.0, "nichtwohnen": 500.0}
#: Boundary conditions of the simulation method of DIN 4108-2:2013-02,
#: 8.4 / table 10, for residential buildings (as summarized in the literature;
#: check against the norm for a formal proof): internal gains 100 Wh/(m^2 d)
#: constant over the day (in W/m^2), basic air change 0.5 1/h, increased
#: night ventilation 2 1/h (high: 5 1/h, cross ventilation) from 23 h to 6 h
#: while the room is warmer than 23 degC and warmer than outside, solar
#: protection active above 200 W/m^2 on the facade, heating set point 20 degC.
DIN4108_2_SIMULATION = {"internal_gains": 100.0/24.0, "air_change": 0.5,
                        "night_ventilation": 2.0, "night_ventilation_high": 5.0,
                        "night_hours": (23, 6), "night_threshold": 23.0,
                        "shading_threshold": 200.0, "theta_heat": 20.0}
#: Solar absorptance of opaque outer surfaces used for the sol-air temperature
#: (medium colour, DIN EN ISO 52016-1 default 0.6).
ALPHA_SOLAR = 0.6

# --- Heating systems (hydronics, emitters, heat pumps) ----------------------
#: Density (kg/m^3), specific heat (J/(kg K)) and kinematic viscosity (m^2/s)
#: of water at 40 degC (VDI-Wärmeatlas), used for all heating water.
RHO_WATER = 992.2
CP_WATER = 4179.0
NU_WATER = 0.658e-6
#: Standard rating conditions of radiators (DIN EN 442-2): supply 75 degC,
#: return 65 degC, room 20 degC, and typical radiator exponents n: about 1.3
#: for panel and sectional radiators, 1.4 for convectors (more convection), 1.1
#: for underfloor heating; towel radiators 1.21 to 1.34 in catalogues (Purmo,
#: Technischer Katalog Badheizkörper 1-2021). The rating test gives the exact n.
EN442_RATING = (75.0, 65.0, 20.0)
RADIATOR_EXPONENT = {"plattenheizkoerper": 1.30, "gliederheizkoerper": 1.30,
                     "badheizkoerper": 1.25, "konvektor": 1.40, "fussbodenheizung": 1.10,
                     "wandheizung": 1.0, "deckenheizung": 1.0}
#: Heat output of a warm floor, q = 8.92 (theta_F - theta_i)^1.1 in W/m^2, and the
#: largest mean excess of the floor surface in the occupied zone, 9 K (29 degC in
#: living rooms, 33 degC in a bathroom at 24 degC), DIN EN 1264-2.
FLOOR_OUTPUT = (8.92, 1.1)
FLOOR_EXCESS_MAX = 9.0
#: Heat transfer from a heated floor to the room, and its radiant part (also taken for people and other
#: surfaces near room temperature), W/(m^2 K): DIN EN 1264-5 and Olesen, Radiant floor heating in theory
#: and practice, ASHRAE Journal 7/2002 (11 in all at design conditions, about 5.5 of it radiation).
H_FLOOR_HEATED = 10.8
H_RADIANT = 5.5
#: The same for a heated wall and a heated ceiling (warm air stays below the ceiling, so little convection), W/(m^2 K), and the largest
#: excess of their surface over the room, K: wall 40 degC, ceiling 29 degC. DIN EN 1264-5 as quoted by BDH, Infoblatt 77, Wand- und
#: Deckenheizung, 2019, whose example gives 58.5 W/m^2 for 9 K (its limit for rooms 2.6 m high is 33 degC); 29 degC: Uponor, TI
#: Deckenheizung/-kuehlung. `comfort.warm_ceiling_excess` gives the limit for a room.
H_WALL_HEATED = 8.0
H_CEILING_HEATED = 6.5
WALL_EXCESS_MAX = 20.0
CEILING_EXCESS_MAX = 9.0
#: Coverings of a heated floor: thickness (m), conductivity (W/(m K)) and heat capacity (J/(m^3 K)); conductivities of DIN EN ISO
#: 10456 (data/materials.csv), laminate with its underlay and carpet near the limit 0.15 m^2 K/W of DIN EN 1264.
FLOOR_COVERINGS = {"ohne": (0.0, 1.0, 0.0), "fliesen": (0.010, 1.30, 1.9e6), "vinyl": (0.004, 0.17, 1.7e6),
                   "laminat": (0.010, 0.14, 1.1e6), "parkett": (0.015, 0.18, 1.1e6), "teppich": (0.009, 0.06, 0.26e6)}
#: Systems of heated floors: pipe (outer diameter m, wall m, conductivity of PE-X W/(m K)), thickness above the pipe (m), conductivity
#: and heat capacity (J/(m^3 K)) of what surrounds or covers it, conduction along an aluminium sheet (0.4 mm at 200 W/(m K), W/K), old screed below
#: (m, W/(m K), J/(m^3 K)). Usual sizes; the thin layer as Uponor Minitec, dry: 25 mm of gypsum fibre board.
FLOOR_SYSTEMS = {
    "nass": {"pipe": (0.016, 0.002, 0.35), "cover": 0.045, "lambda": 1.4, "rho_c": 2.0e6, "sheet": 0.0, "old": None},
    "duennschicht": {"pipe": (0.0099, 0.0011, 0.35), "cover": 0.004, "lambda": 1.0, "rho_c": 1.9e6, "sheet": 0.0, "old": (0.045, 1.4, 2.0e6)},
    "gefraest": {"pipe": (0.014, 0.002, 0.35), "cover": 0.004, "lambda": 1.4, "rho_c": 2.0e6, "sheet": 0.0, "old": (0.030, 1.4, 2.0e6)},
    "trocken": {"pipe": (0.016, 0.002, 0.35), "cover": 0.025, "lambda": 0.32, "rho_c": 1.3e6, "sheet": 0.0004*200.0, "old": None}}
#: Systems of heated walls and ceilings, as `FLOOR_SYSTEMS`: pipes in gypsum lime or clay plaster on masonry or concrete, the same on interior
#: insulation, and gypsum fibre boards with pipes laid in at the works (as Uponor Renovis: 15 mm, 50 mm between the pipes). "old" is here
#: the masonry, which spreads the heat between the pipes; its heat capacity belongs to the building and is left out (0). "contact" is a
#: resistance around the pipe in K m/W, for the boards fitted to the 55 W/m^2 at 15 K that Uponor names for a ceiling.
PANEL_SYSTEMS = {
    "putz": {"pipe": (0.014, 0.002, 0.35), "cover": 0.010, "lambda": 0.8, "rho_c": 1.6e6, "sheet": 0.0, "old": (0.24, 0.8, 0.0)},
    "putz_daemmung": {"pipe": (0.014, 0.002, 0.35), "cover": 0.010, "lambda": 0.8, "rho_c": 1.6e6, "sheet": 0.0, "old": None},
    "platte": {"pipe": (0.0099, 0.0011, 0.35), "cover": 0.004, "lambda": 0.3, "rho_c": 1.2e6, "sheet": 0.0, "old": None, "contact": 0.9}}
#: Least thermal resistance of the insulation below a heated floor, m^2 K/W, DIN EN 1264-4: over a heated room, and
#: over an unheated one, the ground or outside air (down to 0 degC design temperature; colder up to 2.0).
FLOOR_INSULATION_MIN = {"room": 0.75, "unheated": 1.25}
#: Share of the heat an emitter gives off as radiation. Panel radiators by type and sectional radiators:
#: AixLib (RWTH Aachen), model Radiator, documentation; type 33 as type 32 there. Heated floor:
#: H_RADIANT/H_FLOOR_HEATED (the Recknagel of 2005 says about two thirds). Towel radiators (as sectional ones) and
#: convectors are assumptions. A panel radiator without a type counts as type 22.
EMITTER_RADIANT_PANEL = {"10": 0.50, "11": 0.35, "21": 0.20, "22": 0.15, "33": 0.10}
EMITTER_RADIANT = {"plattenheizkoerper": 0.15, "gliederheizkoerper": 0.30, "badheizkoerper": 0.30,
                   "konvektor": 0.05, "fussbodenheizung": H_RADIANT/H_FLOOR_HEATED, "wandheizung": H_RADIANT/H_WALL_HEATED,
                   "deckenheizung": H_RADIANT/H_CEILING_HEATED}
#: Hydraulic balancing: pressure loss a radiator valve in the least favourable
#: position should keep, Pa (planning value; valve makers name 5 to 20 kPa), and the
#: smallest spread worth designing for, K (below it more water adds hardly any heat).
VALVE_DP_MIN = 5000.0
SPREAD_MIN = 3.0
#: One-pipe valve block (Einrohr-Hahnblock): share of the water that passes the radiator and k_v of the
#: whole block in m^3/h. Factory setting 35 % (IMI Heimeier E-Z); 33 to 37 % go with k_v 1.56 to 1.70
#: (Resideo Verafix-VK V2461, product data GE0H-2207). Old blocks may let far less through the radiator.
ONEPIPE_SHARE = 0.35
ONEPIPE_KVS = 1.6
#: Limits of the balancing. Above 20 kPa an ordinary thermostatic valve may whistle, Pa
#: (planning value). The smallest settings: k_v = 0.025 m^3/h (presettable valve, IMI Heimeier
#: V-exact II, data sheet) and 10 l/h (valve with flow limiter, IMI Heimeier Eclipse, data sheet).
VALVE_DP_MAX = 20e3
VALVE_KV_MIN = 0.025
VALVE_FLOW_MIN = 10.0
#: Friction in the pipes that a design should not exceed, Pa/m (planning value, usual 50 to 150).
PIPE_FRICTION_MAX = 150.0
#: Friction up to which a pipe that is already in the house may stay, Pa/m (planning value: the water
#: then runs at 0.5 to 0.8 m/s in pipes of 13 to 26 mm, which is not yet loud).
PIPE_FRICTION_OLD = 300.0
#: Pre-charge of the expansion vessel: static height plus 0.2 bar, at least 1.0 bar (also for
#: units under the roof); filled 0.3 bar higher; safety valve of small systems 3 bar. All gauge
#: (Reflex, Planung, Berechnung, Ausrüstung, after DIN EN 12828).
PRECHARGE_RESERVE = 0.2
PRECHARGE_MIN = 1.0
FILL_RESERVE = 0.3
SAFETY_VALVE = 3.0
#: Absolute roughness of pipes in m (copper/plastic drawn tube, steel tube).
PIPE_ROUGHNESS = {"kupfer": 1.5e-6, "kunststoff": 7e-6, "stahl": 4.5e-5}
#: Water dew point of natural gas flue gas, degC: below a return temperature
#: of about 55 degC a condensing boiler condenses (DVGW/literature value).
CONDENSING_RETURN = 55.0
#: Second-law efficiency (Gütegrad) of electrically driven heat pumps,
#: COP / COP_Carnot, typical for air/water units at part load and with a
#: temperature approach of 5 K in each heat exchanger (literature range
#: 0.40 to 0.55).
HP_EXERGETIC_EFFICIENCY = 0.45
HP_APPROACH = 5.0
#: Least water flow of an air/water heat pump per kW of its size, m^3/h, for defrosting.
#: Data sheets: Vaillant aroTHERM plus 0.40 (size 5), 0.54 (7) and 0.995 m^3/h (12); Viessmann
#: Vitocal 250-A 1.0 m^3/h (sizes 10 and 13), so 0.077 to 0.10 per kW.
HP_MIN_FLOW = 0.08
#: Pressure the pump of a heat pump has left for the circuits, Pa (Vaillant aroTHERM plus: 44 to
#: 56 kPa at the highest flow), and the usual horizontal way from the outdoor to the indoor unit, m.
HP_HEAD = 45e3
HP_LINE = 5.0
#: Wall-hung condensing gas boilers: pressure the built-in pump has left for the circuits, Pa (Vaillant
#: ecoTEC plus 250 mbar at the nominal flow, newer data sheets 150 to 220 mbar at 21 and 26 kW), spread at
#: the nominal flow, K, and the largest flow without a hydraulic separator, m^3/h, by power in kW
#: (Viessmann Vitodens 200-W, planning guide). An overflow valve inside replaces a least flow.
BOILER_HEAD = 25e3
BOILER_SPREAD = 20.0
BOILER_MAX_FLOW = ((19.0, 1.2), (26.0, 1.4), (float("inf"), 1.6))
#: Heating circulators: head at zero flow (m) and flow at zero head (m^3/h) of the usual sizes (Grundfos ALPHA2
#: 25-40, 25-60, 25-80, data sheet), and the best efficiency of `hvac.Pump` with which the smallest one reaches an
#: energy efficiency index of 0.21 and the others up to 0.30 (new pumps: at most 0.23, Regulation (EC) 641/2009).
PUMP_SIZES = ((4.0, 2.4), (6.0, 3.0), (8.0, 3.6))
PUMP_EFFICIENCY = 0.40
#: Load profile of circulators: share of the full flow and share of the time (Regulation (EC) 641/2009, Annex II).
PUMP_PROFILE = ((1.0, 0.06), (0.75, 0.15), (0.50, 0.35), (0.25, 0.44))
#: A pump set this many times higher than needed counts as too strong (planning value).
PUMP_EXCESS = 1.3
#: Flue gas of a condensing boiler above its return, K, and highest usual supply temperature of radiators, degC.
BOILER_APPROACH = 5.0
BOILER_THETA_MAX = 75.0

# --- Renovation planning: energy, primary energy, emissions -----------------
#: Non-renewable primary energy factors (GEG, now GModG, Anlage 4).
PRIMARY_ENERGY_FACTOR = {"gas": 1.1, "oel": 1.1, "strom": 1.8, "holz": 0.2}
#: Greenhouse gas emission factors in kg CO2-equivalent per kWh final
#: energy (GEG/GModG Anlage 9: gas 240, oil 310, grid electricity 560,
#: wood 20 g/kWh).
CO2_FACTOR = {"gas": 0.240, "oel": 0.310, "strom": 0.560, "holz": 0.020}
#: Assumed emission factors of coming years in kg/kWh, linear between (year, value) and constant
#: outside: electricity from today's factor to 0.05 in 2045; district heating from 0.20 (assumed mean
#: today) to 0.05 as the Wärmeplanungsgesetz asks for 30 % renewable heat from 2030, 80 % from 2040.
CO2_PATH = {"strom": [(2025, 0.560), (2045, 0.05)], "fernwaerme": [(2025, 0.20), (2045, 0.05)]}
#: Upper limits of the energy efficiency classes of residential buildings,
#: final energy in kWh/(m^2 a) (GEG/GModG Anlage 10); above the last: H.
EFFICIENCY_CLASSES = [("A+", 30.0), ("A", 50.0), ("B", 75.0), ("C", 100.0), ("D", 130.0),
                      ("E", 160.0), ("F", 200.0), ("G", 250.0)]
#: Useful heat for domestic hot water in kWh/(m^2 a) of living area, the
#: standard value of DIN V 4701-10 (12.5 kWh/(m^2 a)).
DHW_DEMAND = 12.5
#: Supply temperature for domestic hot water with a heat pump, degC.
DHW_TEMPERATURE = 55.0

# --- CO2 price on heating fuels (BEHG, EU ETS2) ------------------------------
#: CO2 price in EUR per tonne under the national fuel emissions trading act
#: (BEHG § 10): fixed prices 2021 to 2025, a corridor of 55 to 65 EUR/t in
#: 2026 and, by the third act amending the BEHG (2026), also in 2027
#: (midpoint used here). From 2028 heating and road fuels are in the EU ETS2,
#: whose price is set by the market.
CO2_PRICE_BEHG = {2021: 25.0, 2022: 30.0, 2023: 30.0, 2024: 45.0, 2025: 55.0,
                  2026: 60.0, 2027: 60.0}
#: Scenarios for the CO2 price from 2028 on, EUR/t, as (year, price) anchors,
#: linear in between and constant after the last one. These are assumptions,
#: not forecasts: "niedrig" keeps the BEHG level, which the price stability
#: measures of the ETS2 aim at in its first years; "mittel" and "hoch"
#: bracket the 100 to 300 EUR/t that studies find necessary for climate
#: neutrality in buildings and transport around 2030 (MCC, CO2-Bepreisung zur
#: Erreichung der Klimaneutralität im Verkehrs- und Gebäudesektor, 2023).
CO2_PRICE_SCENARIOS = {"niedrig": [(2028, 60.0), (2045, 60.0)],
                       "mittel": [(2028, 80.0), (2035, 150.0)],
                       "hoch": [(2028, 120.0), (2032, 300.0)]}
#: Fuel emission factors of the CO2 price in kg CO2 per kWh (net calorific
#: value): natural gas 56.1 t/TJ, heating oil 74.1 t/TJ (EBeV 2030, Anlage 1,
#: standard values), converted with 3.6 GJ/MWh.
CO2_PRICE_FACTOR = {"gas": 0.0561*3.6, "oel": 0.0741*3.6}
#: Minimum share of biogenic fuel (biomethane, bio-oil, hydrogen) of gas and
#: oil boilers installed after the GModG came into force (29.07.2026), as
#: (from year, share); GModG § 43 (BGBl. 2026 I Nr. 226). Boilers installed
#: before, and hybrid systems whose heat pump reaches 30 % (parallel) or
#: 40 % (alternative operation) of the boiler's power, are exempt.
GAS_BIO_SHARE = ((2029, 0.10), (2030, 0.15), (2035, 0.30), (2040, 0.60))
#: Date from which new boilers fall under `GAS_BIO_SHARE`.
GAS_BIO_SHARE_START = "2026-07-29"
#: Ratio of gross to net calorific value of natural gas: gas bills count gross
#: kWh, boiler efficiencies and emission factors here refer to the net value
#: (rounded; about 1.11 for H and L gas, DIN V 18599-1).
GAS_HS_HI = 1.11
#: Energy prices of households in EUR/kWh, end of 2026, the only place where they stand: gas as on the bill
#: (gross calorific value; BDEW-Gaspreisanalyse, August 2026: 11.9 ct on average), the same per kWh of net
#: calorific value, to which boiler efficiencies and final energy here refer, electricity in a heat pump tariff
#: (Bundesnetzagentur, Monitoringbericht 2025) and other household electricity (assumption; new contracts
#: cost about 31 to 37 ct, Check24, November 2026, and BDEW-Strompreisanalyse, October 2026).
GAS_PRICE_HS = 0.120
GAS_PRICE = GAS_PRICE_HS*GAS_HS_HI
HP_ELECTRICITY_PRICE = 0.274
ELECTRICITY_PRICE = 0.32
#: Value added tax on gas and heating oil for households.
VAT = 0.19

# --- Photovoltaics (DIN EN IEC 61724-1, DIN EN 50380) ----------------------
#: Performance ratio of a new residential PV system without the temperature
#: loss (inverter, wiring, soiling, mismatch); typical value, range 0.85-0.90.
PV_PERFORMANCE_RATIO = 0.86
#: Power temperature coefficient of crystalline silicon modules, 1/K, and
#: nominal operating cell temperature, degC (typical data sheet values as
#: declared under DIN EN 50380).
PV_GAMMA = -0.0037
PV_NOCT = 45.0

# --- Embodied greenhouse gas emissions (ÖKOBAUDAT) ------------------------
#: Global warming potential of building materials in kg CO2-equivalent per
#: tonne, modules A1-A3 (production) plus C1-C4 (end of life), and per
#: material key of materials.csv. Generic data sets of ÖKOBAUDAT 2023-I
#: (DIN EN 15804+A2) as tabulated by IÖR, Building material-induced
#: emissions (ioer-isbe.de): EPS 6461, mineral wool 1233, wood fibre
#: insulation board 518 kg/t (biogenic carbon stored in A1-A3 and released
#: in C3/C4). Wood fibre values belong to boards of about 160 kg/m^3.
GWP_PER_TONNE = {"eps_035": 6461.0, "mineralwolle_035": 1233.0, "holzfaser_040": 518.0}

# --- Closed shutters (DIN EN ISO 10077-1) -----------------------------------
#: Additional thermal resistance Delta R = a R_sh + b in m^2 K/W of a closed
#: external shutter by air permeability class 1 (very high) to 5 (tight), with
#: the thermal resistance R_sh of the shutter itself (valid for R_sh < 0.3).
#: DIN EN ISO 10077-1 (annex on shutters), as reproduced in TR Wärmeschutz,
#: Bundesverband Rollladen + Sonnenschutz, April 2024, table 6.
SHUTTER_DELTA_R = {1: (0.0, 0.08), 2: (0.25, 0.09), 3: (0.55, 0.11), 4: (0.80, 0.14),
                   5: (0.95, 0.17)}
#: Recommended R_sh in m^2 K/W of shutter slats without manufacturer data
#: (same source, table 4): plastic standard and mini slats, foam-filled and
#: extruded aluminium.
SHUTTER_R_SH = {"kunststoff": 0.10, "kunststoff_mini": 0.05, "alu_geschaeumt": 0.03,
                "alu_stranggepresst": 0.01}

# --- Thermal comfort (DIN EN ISO 7730:2006, DIN EN 16798-1:2022) -------------
#: Metabolic rate of one met, W/m^2 body surface (DIN EN ISO 7730, 3.1).
MET = 58.15
#: Thermal resistance of clothing of one clo, m^2 K/W (DIN EN ISO 7730, 3.2).
CLO = 0.155
#: Categories A, B, C of DIN EN ISO 7730, table A.1: largest PPD in %, PMV
#: band, largest draught rating DR in %, largest percentage dissatisfied by
#: radiant asymmetry PD in %.
COMFORT_CATEGORIES = {"A": {"ppd": 6.0, "pmv": 0.2, "dr": 10.0, "pd_asym": 5.0},
                      "B": {"ppd": 10.0, "pmv": 0.5, "dr": 20.0, "pd_asym": 5.0},
                      "C": {"ppd": 15.0, "pmv": 0.7, "dr": 30.0, "pd_asym": 10.0}}
#: Largest radiant temperature asymmetry towards a cold wall (window), K,
#: categories A/B/C (DIN EN ISO 7730, table A.4).
ASYMMETRY_COLD_WALL = {"A": 10.0, "B": 10.0, "C": 13.0}
#: The same towards a warm ceiling, K.
ASYMMETRY_WARM_CEILING = {"A": 5.0, "B": 5.0, "C": 7.0}
#: Adaptive model of DIN EN 16798-1, annex B: theta_c = slope theta_rm + offset,
#: valid for 10 <= theta_rm <= 30 degC; limits (upper, lower) in K by category.
ADAPTIVE_SLOPE = 0.33
ADAPTIVE_OFFSET = 18.8
ADAPTIVE_CATEGORIES = {"I": (2.0, -3.0), "II": (3.0, -4.0), "III": (4.0, -5.0)}
#: Weights of the plane radiant temperatures (up/down, left/right, front/back)
#: in the mean radiant temperature of a person (DIN EN ISO 7726:2002, annex B).
PLANE_RADIANT_WEIGHTS = {"sitzend": (0.18, 0.22, 0.30), "stehend": (0.08, 0.23, 0.35)}

# --- Airtightness (GModG § 26, DIN EN ISO 9972, DIN V 18599-2) ---------------
#: Largest air flow at 50 Pa, measured with over- and underpressure
#: (GModG § 26 (2) and (3)): buildings up to 1500 m^3 as air change n50 in
#: 1/h, larger buildings per m^2 envelope area q50 in m^3/(h m^2); without
#: and with a mechanical ventilation system.
AIRTIGHTNESS_LIMIT_N50 = {"ohne": 3.0, "mit": 1.5}
AIRTIGHTNESS_LIMIT_Q50 = {"ohne": 4.5, "mit": 2.5}
#: Wind exposure coefficient e_wind of the infiltration air change
#: n_inf = n50 e_wind (DIN V 18599-2, standard value).
E_WIND = 0.07
#: Gravitational acceleration, m/s^2, and gas constant of dry air, J/(kg K).
GRAVITY = 9.81
R_AIR = 287.05
#: Dynamic viscosity of air at 10 degC, Pa s.
MU_AIR = 1.76e-5

# --- Domestic hot water (GModG Anlage 8, DVGW W 551, EU 812/2013) ------------
#: Heat capacity of water per litre, Wh/(l K).
WATER_HEAT_CAPACITY = 1.163
#: Minimum insulation thickness of hot water and heating pipes in m, by inner
#: diameter (upper bound in m), for lambda = 0.035 W/(m K) (GModG Anlage 8,
#: Nr. 1 a); above 35 mm the thickness equals the inner diameter, above 100 mm
#: it is 100 mm.
PIPE_INSULATION_GMODG = [(0.022, 0.020), (0.035, 0.030)]
PIPE_INSULATION_LAMBDA = 0.035
#: Temperature difference of the standing loss S of a hot water storage tank
#: (EU regulation 812/2013, EN 12897: 65 degC water, 20 degC room), K.
STANDING_LOSS_DELTA_T = 45.0
#: Hygiene temperatures for hot water (DVGW W 551): outlet of the storage
#: tank at least 60 degC, circulation return at least 55 degC; installations
#: are "large" with a storage tank over 400 l or more than 3 l of water in a
#: pipe between the heater and the furthest tap.
DHW_STORAGE_MIN = 60.0
DHW_RETURN_MIN = 55.0
DHW_LARGE_STORAGE = 400.0
DHW_PIPE_VOLUME_LIMIT = 3.0
#: Longest time per day the circulation pump of a hygienically sound installation
#: may stand still, h (DVGW W 551), and the largest temperature drop between the
#: outlet of the storage tank and the circulation return, K.
DHW_PUMP_OFF_MAX = 8.0
DHW_LOOP_DROP = 5.0
#: Lowest storage temperature of a small installation without circulation and with
#: at most 3 l in the pipe, degC (DVGW, Energiesparen bei der Warmwasserbereitung).
DHW_STORAGE_MIN_SMALL = 50.0
#: Range in which Legionella multiply in water, degC (Umweltbundesamt).
LEGIONELLA_RANGE = (25.0, 45.0)
#: Upper limit of the standing loss S (W) of a hot water storage tank by energy
#: class, S = a + b V^0.4 with V in litres (EU regulation 812/2013, Annex II,
#: Table 2). Class C is the worst that may be sold since 26.09.2017 (814/2013).
STORAGE_CLASS_LOSS = {"A+": (5.5, 3.16), "A": (8.5, 4.25), "B": (12.0, 5.93), "C": (16.66, 8.33),
                      "D": (21.0, 10.33), "E": (26.0, 13.66), "F": (31.0, 16.66)}

# --- Subsidies (BEG, Stand der Richtlinien vom 20.07.2026) -------------------
#: BEG Einzelmaßnahmen (BAFA), envelope, system technology and heating
#: optimisation: base rate, iSFP bonus (percentage points, only on the cost
#: above the cap without iSFP), eligible cost caps per dwelling (1st, 2nd-6th,
#: from the 7th) without and with iSFP, minimum investment in EUR.
#: Sources: BEG EM Förderrichtlinie vom 20.07.2026 (BAnz AT 27.08.2026 B1),
#: www.bafa.de, Einzelmaßnahmen an der Gebäudehülle (abgerufen 20.12.2026).
BEG_EM_RATE = 0.15
BEG_EM_ISFP_BONUS = 0.05
BEG_EM_CAPS = {False: (30000.0, 15000.0, 8000.0), True: (60000.0, 30000.0, 15000.0)}
BEG_EM_MIN_INVEST = 300.0
#: KfW 458, heating for private owners (KfW, Infografik "Neue Bedingungen der
#: Heizungsförderung", Stand 21.07.2026): base rate, climate speed bonus (owner
#: occupiers replacing an old fossil heating; minus 4 points every half year
#: from 01.02.2027, gone for applications from 01.08.2028), income bonus by
#: taxable household income (EUR; one child under 18 lowers the income by
#: 10000 EUR once), largest total rate (income up to the limit; everyone else) and
#: eligible cost of the first dwelling (minus 750 EUR every half year from 01.02.2027).
#: The two largest rates: KfW, Merkblatt 458, Stand 09/2026.
KFW458_BASE = 0.30
KFW458_CLIMATE_BONUS = 0.16
KFW458_INCOME_BONUS = [(30000.0, 0.40), (40000.0, 0.30), (50000.0, 0.10)]
KFW458_CHILD_INCOME_REDUCTION = 10000.0
KFW458_MAX_RATE = [(30000.0, 0.80), (float("inf"), 0.70)]
KFW458_COST_CAP = (28000.0, 15000.0, 8000.0)
KFW458_STEP_START = "2027-02-01"
KFW458_CLIMATE_BONUS_STEP = 0.04
KFW458_COST_CAP_STEP = 750.0
#: Least seasonal performance factor of a funded heat pump by its design calculation, with hot water (VDI 4650-1 or
#: the calculator of the Bundesverband Wärmepumpe; KfW, TFAQ BEG EM 8.0, 11/2026, no. 8.18, for the method).
#: The limit itself from secondary sources (nexvyra.de, BEG EM für Wärmepumpen, 04.12.2026).
KFW458_SPF_MIN = 3.0
#: Base rate for heat pumps not made in the EU or an associated country, from this date:
#: BEG EM vom 17.08.2026, Nr. 8.4.1 c and 8.4.6, halves the base rate of heat pumps in 2027 and
#: gives 15 points back for an EU origin. The date is that of the draft of 18.11.2026 and
#: not final (state of December 2026).
KFW458_BASE_HP_NON_EU = 0.15
KFW458_HP_ORIGIN_START = "2027-07-01"

# --- Requirements for renovated components ------------------------------------
#: Largest U-values in W/(m^2 K) of components that are renewed, by component
#: group: wall, roof and top ceiling, windows, cellar ceiling (from below) and
#: walls on the ground, outside doors (GModG Anlage 7 to § 36, residential buildings; it
#: applies if more than 10 % of the area of the group is changed).
U_MAX_GMODG = {"wand": 0.24, "dach": 0.24, "fenster": 1.3, "boden": 0.30, "tuer": 1.8}
#: The same for a grant: technical minimum requirements of BEG
#: Einzelmaßnahmen vom 20.07.2026 (BAnz AT 27.08.2026 B1), Anlage, 1.1.
U_MAX_BEG_EM = {"wand": 0.20, "dach": 0.14, "fenster": 0.95, "boden": 0.25, "tuer": 1.3}
#: Smallest thermal resistance of ceilings below an attic that is not in use, m^2 K/W
#: (DIN 4108-2:2013-02, Table 3). A worse one must be insulated (GModG § 35).
R_MIN_TOP_CEILING = 0.90
#: Last construction year in which asbestos has to be expected; it was banned on
#: 31.10.1993 (GefStoffV § 5a asks for the date of the start of construction from 1993 on).
ASBESTOS_LAST_YEAR = 1993
#: Timber panel houses built before this year: wood preservatives with PCP were usual until it was banned in
#: 1989 (Umweltbundesamt, Pentachlorphenol), and DIN 68800 asked for treated structural timber from 1956 to
#: 1989 (Verbraucherzentrale NRW, Fertighaus aus den 70er Jahren).
PREFAB_POLLUTANTS_YEAR = 1990
#: Guide value for formaldehyde in indoor air, mg/m^3 (Umweltbundesamt, Richtwert I).
FORMALDEHYDE_GUIDE = 0.1
#: Temperature coefficient B in K of the formaldehyde release of particle board, exp(-B/T): low, assumed, high. The ends
#: are those of Myers (1985) as quoted by Parthasarathy et al., J. Air & Waste Manage. Assoc. 61 (2011), 689-695.
FORMALDEHYDE_TEMPERATURE = (5620.0, 8400.0, 11120.0)
#: Exponent of the relative humidity (same paper, four materials: 1.17 to 1.55).
FORMALDEHYDE_HUMIDITY = 1.4
#: Release of a room after asbestos work: measured value and upper limit of the 95 % confidence interval, both
#: to stay below, in fibres/m^3 (TRGS 519, as quoted by DGUV/IFA).
ASBESTOS_CLEARANCE = (500.0, 1000.0)
#: Highest supply temperature on the coldest day that is advised for a heat pump in an existing
#: house, degC (rule of thumb, as in Notebook 410 (Wärmepumpe im Bestand)).
HP_SUPPLY_ADVISED = 55.0

# --- Ventilation of dwellings (DIN 1946-6:2019-12, UBA) -----------------------
#: Total outside air flow of a dwelling for nominal ventilation in m^3/h,
#: q_NL = a A^2 + b A + c with the floor area A in m^2 (DIN 1946-6).
DIN1946_6_NL = (-0.002, 1.15, 11.0)
#: Factors on q_NL for the ventilation levels of DIN 1946-6: ventilation for
#: moisture protection (FL; f_WS = 0.3 with high, 0.4 with low thermal
#: protection), reduced (RL) and intensive (IL) ventilation.
DIN1946_6_FACTORS = {"FL_hoch": 0.3, "FL_gering": 0.4, "RL": 0.7, "NL": 1.0, "IL": 1.3}
#: The curve q_NL holds from 20 m^2 (smaller dwellings count as 20 m^2) to 210 m^2; above, 4 m^3/h are added per
#: 10 m^2 (DIN 1946-6 as quoted by MAICO, Planungsleitfaden 2023, and SBZ).
DIN1946_6_RANGE = (20.0, 210.0)
DIN1946_6_SLOPE = 0.4
#: Factor f_WS for the moisture protection by thermal protection and occupancy (DIN 1946-6 as quoted by IKZ 10/2022 and
#: MAICO): high protection is the level of WSchV 1995 or better, low occupancy at least 40 m^2 per person.
DIN1946_6_MOISTURE = {("hoch", "gering"): 0.2, ("hoch", "hoch"): 0.3, ("gering", "gering"): 0.3, ("gering", "hoch"): 0.4}
DIN1946_6_LOW_OCCUPANCY = 40.0
#: Coefficient e_z of the infiltration q = e_z V n50 for the ventilation concept by wind and number of storeys of the
#: dwelling (one, more), buildings up to 15 m (DIN 1946-6 table 5 as quoted by IKZ 10/2022 and MAICO).
DIN1946_6_WIND = {"schwach": (0.04, 0.06), "stark": (0.08, 0.09)}
#: Yearly mean wind speed above which a place counts as windy ("windstark"), m/s (MAICO).
WINDY = 3.3
#: Exhaust air of the wet rooms at nominal ventilation, m^3/h, and the limit of their sum as a multiple of q_NL
#: (DIN 1946-6 table 16 as quoted by MAICO).
DIN1946_6_EXHAUST = {"kueche": 40.0, "bad": 40.0, "wc": 20.0}
DIN1946_6_EXHAUST_LIMIT = 1.2
#: Shares of the supply air by use of the room (DIN 1946-6: living room 3, bedrooms 2, study 1.5).
DIN1946_6_SUPPLY = {"wohnen": 3.0, "schlafen": 2.0, "kind": 2.0, "arbeiten": 1.5}
#: Largest factor of a bedroom: DIN 1946-6 allows 2.0 +- 1.0.
DIN1946_6_SUPPLY_BEDROOM_MAX = 3.0
#: n50 of the ventilation concept without a measurement, 1/h: new buildings and existing single-family houses with free
#: ventilation (DIN 1946-6 as quoted by MAICO, categories B and C).
DIN1946_6_N50 = {"neubau": 1.5, "bestand": 2.0}
#: Smallest outside air flow of a bedroom, m^3/h per person (DIN EN 15251 category III as quoted by MAICO).
BEDROOM_FLOW = 15.0
#: Guide values for CO2 in indoor air, ppm (Umweltbundesamt, Ad-hoc-AG
#: Innenraumrichtwerte 2008): below 1000 harmless, 1000 to 2000 elevated,
#: above 2000 unacceptable.
CO2_GUIDE = {"unbedenklich": 1000.0, "inakzeptabel": 2000.0}
#: CO2 emission of a sitting adult, l/h (typical value), and outdoor CO2, ppm.
CO2_PER_PERSON = 18.0
CO2_OUTDOOR = 420.0

# --- Interior insulation without proof (DIN 4108-3:2018-10, 5.3.2.2) ---------
#: Interior insulation on masonry or concrete walls needs no moisture
#: calculation if the wall is protected against driving rain and no room air
#: can flow behind the insulation, and if the added thermal resistance
#: Delta R (m^2K/W) and the s_d value of the layers on the room side of the
#: insulation (m) stay within one of these stages: (largest Delta R, smallest
#: s_d,i). Beyond them DIN 4108-3 asks for a hygrothermal simulation to
#: DIN EN 15026 or a proof by WTA-Merkblatt 6-4/6-5.
INTERIOR_INSULATION_NO_PROOF = [(0.5, 0.0), (1.0, 0.5)]

# --- Heat pumps: part load and sound ------------------------------------------
#: Degradation coefficient for on/off cycling below the lowest modulation
#: step, default of DIN EN 14825:2022 for water based heat pumps when no test
#: value is given: COP_cycling = COP CR/(C_dh CR + 1 - C_dh) with the capacity
#: ratio CR = demand/lowest power.
HP_CDH = 0.9
#: Water in a heating system in l per kW of rated output: panel radiators, cast iron and steel section radiators,
#: underfloor heating (rough values for sizing expansion vessels, SBZ, Druckhaltung von Heizungsanlagen).
HEATING_WATER = {"platte": 8.7, "guss": 12.0, "stahl": 15.0, "fussboden": 18.5}
#: Share of the heating water that circulates even if thermostatic valves close (assumption).
HEATING_WATER_OPEN = 0.5
#: Time constant in h with which the output of an emitter follows its water (heat capacity over the slope of the
#: output). Radiators: water of `HEATING_WATER` and 20 to 60 kg of metal per kW hold 45 to 90 kJ/K, 26 W/K at the
#: rated point. Floor: 65 mm of screed (130 kJ/(m^2 K)), 9 W/(m^2 K) from the screed to the room through tiles. Heated wall and ceiling: 24 mm of plaster (`hvac.floor`).
EMITTER_LAG = {"plattenheizkoerper": 0.5, "gliederheizkoerper": 1.0, "badheizkoerper": 0.5, "konvektor": 0.2,
               "fussbodenheizung": 4.0, "wandheizung": 1.6, "deckenheizung": 1.9}
#: Lowest room temperature a night setback may reach, degC (Umweltbundesamt, FAQ on lowering room
#: temperatures: the risk of mould rises below 16 to 18 degC).
SETBACK_ROOM_MIN = 16.0
#: Rise of the water temperature between start and stop of a cycling heat pump, K (assumption).
HP_HYSTERESIS = 5.0
#: Runs of a heat pump should last at least 6 minutes, better 10 to 15 (EA Technology for DECC, The effects of
#: cycling on heat pump performance, 2012, p. 25): shorter ones cost much of the COP.
HP_RUN_SHORT, HP_RUN_GOOD = 6.0, 10.0
#: Share of the heat of a hot water tank above cold water that is drawn before it is charged again (assumption).
DHW_TANK_DRAWN = 0.3
#: Smallest capacity of an inverter unit as a fraction of the largest, if the datasheet does not
#: give it (assumption; the Viessmann Vitocal 250-A, type 251.A10, has 0.18 to 0.36, planning manual 11/2024).
HP_MIN_MODULATION = 0.3
#: Relative loss of capacity per K below the coldest point of a datasheet, air/water (assumption;
#: 0.025 between -7 and -15 degC for the same unit).
HP_COLD_SLOPE = 0.025
#: Part-load gain g of an inverter unit: at the load fraction r its COP is larger than at full load by the
#: factor 1 + g (1 - r). Derived from LG, product data MFL66101130, 03/2024, p. 18 and 21: the 9 kW and the
#: 16 kW unit share the compressor; COP 3.44 against 3.09 at A-7/W35 and 4.90 against 4.30 at A7/W35.
HP_PART_LOAD_GAIN = 0.3
#: Immission guide values of the TA Lärm (6.1), dB(A), day (6 to 22 h) and
#: night (22 to 6 h), at the most affected window of a neighbour.
TA_LAERM = {"reines Wohngebiet": (50.0, 35.0), "allgemeines Wohngebiet": (55.0, 40.0),
            "Mischgebiet": (60.0, 45.0)}
#: Directivity factor Q of a point source at its place of installation
#: (free on the ground 2, in front of a wall 4, in a corner 8); the LAI
#: guide adds 0/3/6 dB for one or two reflecting surfaces, the same steps.
SOUND_DIRECTIVITY = {"frei": 2.0, "Wand": 4.0, "Ecke": 8.0}

# --- Anisotropic sky (Perez et al. 1990) ---------------------------------------
#: Upper bounds of the sky clearness bins epsilon (the last bin is open).
PEREZ_EPSILON_BINS = (1.065, 1.23, 1.5, 1.95, 2.8, 4.5, 6.2)
#: Coefficients f11, f12, f13, f21, f22, f23 of the circumsolar (F1) and
#: horizon (F2) brightening for each clearness bin, "all sites composite" set
#: of R. Perez et al., Solar Energy 44 (1990) 271-289, Table 6.
PEREZ_1990 = (
    (-0.008, 0.588, -0.062, -0.060, 0.072, -0.022),
    (0.130, 0.683, -0.151, -0.019, 0.066, -0.029),
    (0.330, 0.487, -0.221, 0.055, -0.064, -0.026),
    (0.568, 0.187, -0.295, 0.109, -0.152, -0.014),
    (0.873, -0.392, -0.362, 0.226, -0.462, 0.001),
    (1.132, -1.237, -0.412, 0.288, -0.823, 0.056),
    (1.060, -1.600, -0.359, 0.264, -1.127, 0.131),
    (0.678, -0.327, -0.250, 0.156, -1.377, 0.251),
)

# --- Indoor climate for hygrothermal simulation (DIN EN 15026:2007, Anhang C) ---
#: Inside temperature from the daily mean outside temperature: 20 degC up to
#: 10 degC outside, 25 degC from 20 degC outside, linear between.
EN15026_THETA_I = ((10.0, 20.0), (20.0, 25.0))
#: Inside relative humidity, normal moisture load: 30 % up to -10 degC outside,
#: 60 % from 20 degC, linear between; high moisture load adds 0.05.
EN15026_PHI_I = ((-10.0, 0.30), (20.0, 0.60))
EN15026_PHI_HIGH_LOAD = 0.05

# --- Transient heat and moisture (`homesweethome.hygrothermal`) --------------------
#: Vapour transfer coefficients of inner and outer surfaces, kg/(m^2 s Pa)
#: (H. M. Künzel, Dissertation, Stuttgart 1994, Table 5).
BETA_I = 25.0e-9
BETA_E = 75.0e-9
#: Relative humidities at which vapour permeabilities are given: mean humidity of the dry and
#: wet cup test, and very humid air; linear between, constant outside.
VAPOUR_PHI = (0.25, 0.72, 0.90)
#: s_d in m of moisture-variable vapour retarders at `VAPOUR_PHI`, by material key: aged values of
#: Vario KM Duplex UV in the approval DIBt Z-9.1-871, Table 1 (new: 4.0, 0.53, 0.20 m).
SD_HUMIDITY = {"dampfbremse_var": (5.4, 0.85, 0.39)}

#: The same new, and aged with the tolerances of the approval used up.
SD_HUMIDITY_NEW = {"dampfbremse_var": (4.0, 0.53, 0.20)}
SD_HUMIDITY_WORST = {"dampfbremse_var": (6.48, 1.02, 0.55)}
#: Stefan-Boltzmann constant, W/(m^2 K^4) (CODATA 2018).
SIGMA = 5.670374e-8
#: Share of the gap between clear sky and black body that a closed cloud cover fills (assumption,
#: between low clouds, close to 1, and high ones, about 0.2).
CLOUD_EMISSIVITY = 0.8
#: Air permeability q50 of a component in m^3/(m^2 h) by how it was built (Holzforschung Austria,
#: Handlungsleitfaden hygrothermische Simulation 2024, Table 6, after WTA 6-2).
Q50_COMPONENT = {"dicht": 0.0, "vorgefertigt": 0.07, "neubau": 0.2, "unbekannt": 0.33}
#: Largest moisture content of wood as a mass fraction, mean of the layer (same guide, chapter 4).
WOOD_MOISTURE_MAX = {"solid": 0.20, "panel": 0.18}
#: Limit line of wood decay for the daily mean of the relative humidity in the 10 mm at risk:
#: (degC, humidity), linear between (WTA 6-8, as quoted in the same guide).
WOOD_DECAY_LINE = ((0.0, 0.95), (30.0, 0.86))

# --- Rain (`homesweethome.climate`) -----------------------------------------------
#: Mean annual precipitation of Germany in mm, rounded; 791.5 mm in the
#: reference period 1991-2020 (KIT, WGF-Report on the new DWD reference period).
RAIN_ANNUAL_DE = 790.0
#: Mean precipitation (mm) and rain days per month, January to December, at
#: Göttingen 1991-2020 (wetterkontor.de, "Das Klima in Göttingen"; 624 mm and
#: 181 days a year; the source does not state the threshold of a rain day).
#: Used for the course over the year.
RAIN_MONTHLY = (48.3, 37.5, 42.9, 35.3, 63.3, 65.3, 72.2, 63.4, 48.4, 48.3, 49.2, 47.3)
RAIN_DAYS_MONTHLY = (17.0, 15.4, 15.2, 12.6, 14.2, 14.2, 15.2, 13.9, 13.2, 15.4, 16.4, 18.4)
#: Driving rain on a facade per rain on the ground and wind speed, s/m: value
#: for the middle of a low building, a third of the free field value 0.22 s/m.
#: Coefficients at buildings range from 0.02 to 0.26 s/m (Blocken, Carmeliet
#: 2004, J. Wind Eng. Ind. Aerodyn. 92, 1079-1130).
DRIVING_RAIN_COEFFICIENT = 0.07

# --- Solar transmittance of windows of unknown make (DIN V 4108-6:2003-06, Tabelle 6) ---
#: Total solar energy transmittance g of the glazing, by the U-value of the
#: whole window: (smallest U_w of the class, g). Single glazing, uncoated
#: double glazing, coated double glazing, triple glazing; table values rounded.
WINDOW_G_BY_U = ((4.5, 0.85), (2.3, 0.76), (1.1, 0.60), (0.0, 0.50))
#: Glazed share of a window when the frame is unknown (frame share 30 %, the
#: factor F_F = 0.7 of DIN V 4108-6).
WINDOW_GLAZED_SHARE = 0.7

# --- Temperature correction factors for unheated spaces (DIN EN 12831:2003, Tabelle 5) ---
#: Guide values b_u for the quick building model (`homesweethome.typology`):
#: unheated attic under an uninsulated roof, cellar without windows or outside
#: doors, cellar with windows or outside doors.
B_U_GUIDE = {"dachraum": 0.9, "keller": 0.5, "keller_fenster": 0.8}
#: The same factor for an empty, unheated terraced house beyond a party wall: the
#: heat balance of the example ``stadthaus_1905`` for a neighbour of the same build
#: that is heated from one side only (rounded; see test/test_stadthaus.py).
B_U_EMPTY_NEIGHBOUR = 0.7

#: In-situ measurement of the U-value (ISO 9869-1:2014, 6.3 and 7.2): shortest
#: test duration in s, and the tolerance of the convergence checks of the
#: average method (final value vs. 24 h earlier, first vs. last part).
ISO9869_MIN_DURATION = 72*3600.0
ISO9869_TOLERANCE = 0.05
#: Total error of the heat flow meter method (ISO 9869-1:2014, 9): calibration 5 %, contact
#: 5 %, isotherms 3 %, changing temperatures and heat flow 10 %, temperature
#: difference 5 %, as root of the sum of squares.
ISO9869_UNCERTAINTY = 0.14

# --- Second round of the small levers ------------------------------------------
#: Sum of the minor loss coefficients of a crack, entry 0.5 and exit 1.0, in
#: the quadratic crack law dp = a Q + b Q^2 (P. H. Baker, S. Sharples,
#: I. C. Ward: Air flow through cracks, Building and Environment 22 (1987)
#: 293-304; loss coefficients as in I. E. Idelchik, Handbook of Hydraulic
#: Resistance).
CRACK_ZETA = 1.5
#: Factor on the output of a radiator by its installation, guide values of
#: Buderus, Planungsunterlage Flachheizkörper (6720808990), section 4.6.4,
#: p. 46, middle of the stated ranges for a cover built with 30 mm in front,
#: 70 mm to the floor and 100 mm to the sill: open sectional radiators 0 to
#: 3 %, closed sectional radiators 4 to 8 %, single panel radiators without
#: convector 5 to 10 %, with convector 4 to 8 %, multi-row panel radiators 3
#: to 5 %; furniture in front of a niche up to 15 %, armchairs up to 5 %, thin
#: curtains up to 3 % (upper bounds taken). A radiator that touches the top
#: of its niche loses up to 50 % (D. Schlapmann: Verkleidung, Anschlussart
#: und Einbausituation bei Flachheizkörpern, sbz 24/2002, 42-43). Thick
#: curtains are not quantified by either source.
EMITTER_INSTALLATION = {"frei": 1.0, "verkleidung_glieder_offen": 0.985, "verkleidung_glieder": 0.94,
                        "verkleidung_einreihig": 0.925, "verkleidung_einreihig_konvektor": 0.94,
                        "verkleidung_mehrreihig": 0.96, "moebel_vor_nische": 0.85, "sessel": 0.95,
                        "gardine_duenn": 0.97, "nische_anstossend": 0.50}
#: Length of one section of a steel sectional radiator, m (DIN 4703; HG-TEC, technische Daten Stahlradiatoren).
SECTION_LENGTH = 0.05
#: Combustion of methane (the main part of natural gas H): heat of
#: combustion at 25 degC, upper (H_s, water condensed) and lower (H_i), J/mol,
#: and the enthalpy of evaporation of water at 25 degC, J/mol (NIST Chemistry
#: WebBook, SRD 69: Delta_c H of methane -890.6 kJ/mol, Delta_vap H of water
#: 44.0 kJ/mol; H_i = H_s - 2 Delta_vap H).
METHANE_HS = 890.6e3
WATER_EVAPORATION = 44.0e3
METHANE_HI = METHANE_HS - 2*WATER_EVAPORATION
#: Mean molar heat capacities of the flue gas components between 20 and
#: 100 degC, J/(mol K) (NIST Chemistry WebBook, Shomate equations).
FLUE_GAS_CP = {"CO2": 38.0, "H2O": 33.7, "O2": 29.6, "N2": 29.2}
#: Moles of nitrogen per mole of oxygen in dry air (79/21).
AIR_N2_PER_O2 = 3.76
