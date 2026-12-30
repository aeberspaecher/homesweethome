"""Ventilation of dwellings: air flows, humidity, CO2, heat recovery and fan energy.

DIN 1946-6 gives the total outside air flow of a dwelling for nominal
ventilation as a function of the floor area A (m^2),

    q_NL = -0.002 A^2 + 1.15 A + 11  (m^3/h),

and the levels moisture protection (FL, 0.3 or 0.4 q_NL), reduced (0.7),
nominal and intensive ventilation (1.3). Moisture protection must work
without the occupants (no window opening); if the infiltration through the
envelope is smaller, a ventilation measure is needed ("lüftungstechnische
Maßnahme"). The infiltration here uses the simple estimate n50 e_wind of
DIN V 18599-2, `ventilation_concept` the procedure of DIN 1946-6.

A well-mixed zone with a source G and an outside air flow V' reaches the
steady concentration c = c_e + G/V' (moisture in g/m^3, CO2 in ppm with G
in l/h converted). The yearly ventilation heat loss is 0.34 Wh/(m^3 K)
V' (1 - eta) G_t with the heating degree hours G_t, the fan electricity
SFP V' t with the specific fan power SFP in W/(m^3/h).

References
----------
DIN 1946-6:2019-12, Raumlufttechnik -- Teil 6: Lüftung von Wohnungen.
DIN EN 16798-1:2022-03, Eingangsparameter für das Innenraumklima.
DIN V 18599-2:2018-09 (infiltration).
Umweltbundesamt, Ad-hoc-Arbeitsgruppe Innenraumrichtwerte: Gesundheitliche
Bewertung von Kohlendioxid in der Innenraumluft, Bundesgesundheitsblatt 51
(2008), 1358-1369.

Examples
--------
>>> round(nominal_air_flow(100.0)["NL"], 1)
106.0
"""

import numpy as np

from .constants import (CO2_OUTDOOR, CO2_PER_PERSON, DIN1946_6_FACTORS, DIN1946_6_NL, DIN1946_6_RANGE,
                        DIN1946_6_SLOPE, E_WIND, RHO_CP_AIR)


def nominal_air_flow(area):
    """Outside air flows of a dwelling by DIN 1946-6 for its floor area (m^2), m^3/h.

    Returns a dict with the levels FL_hoch, FL_gering (both for a high occupancy), RL, NL and IL.
    The whole concept, room by room, is in `ventilation_concept`.
    """
    a, b, c = DIN1946_6_NL
    low, high = DIN1946_6_RANGE
    A = min(max(area, low), high)
    q = a*A**2 + b*A + c + DIN1946_6_SLOPE*max(area - high, 0.0)
    return {k: f*q for k, f in DIN1946_6_FACTORS.items()}


def infiltration_flow(n50, volume, e_wind=E_WIND):
    """Mean infiltration air flow n50 e_wind V (simple estimate, DIN V 18599-2), m^3/h."""
    return n50*e_wind*volume


def needs_ventilation_measure(area, volume, n50, high_insulation=True):
    """True if the infiltration is below the moisture protection flow (simplified check)."""
    key = "FL_hoch" if high_insulation else "FL_gering"
    return infiltration_flow(n50, volume) < nominal_air_flow(area)[key]


def steady_humidity(G, air_flow, c_e, recovery=0.0):
    """Steady absolute humidity of the room air, g/m^3.

    G in g/h, air_flow in m^3/h, c_e outside humidity in g/m^3. A moisture
    recovering (enthalpy) exchanger with the efficiency `recovery` returns
    that share of the humidity difference to the supply air.
    """
    return c_e + np.asarray(G, dtype=float)/(np.asarray(air_flow, dtype=float)*(1.0 - recovery))


def co2_concentration(persons, air_flow, outdoor=CO2_OUTDOOR, per_person=CO2_PER_PERSON):
    """Steady CO2 concentration, ppm, for `persons` emitting `per_person` l/h each."""
    return outdoor + 1000.0*persons*per_person/np.asarray(air_flow, dtype=float)


def heat_loss(air_flow, degree_hours, efficiency=0.0):
    """Yearly ventilation heat loss in kWh for degree hours in Kh/a."""
    return RHO_CP_AIR/3600.0*np.asarray(air_flow, dtype=float)*(1.0 - efficiency)*degree_hours/1000.0


def fan_energy(air_flow, sfp=0.35, hours=8760.0):
    """Fan electricity in kWh for a specific fan power sfp in W/(m^3/h)."""
    return sfp*np.asarray(air_flow, dtype=float)*hours/1000.0
