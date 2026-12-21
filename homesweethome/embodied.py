"""Embodied greenhouse gas emissions of insulation and their payback.

Insulating causes emissions once, when the material is made and later
disposed of (grey energy, modules A1-A3 and C1-C4 of DIN EN 15804), and
saves emissions every year it is in use. The embodied emission of a layer
of thickness d and density rho is

    E = GWP rho d A / 1000    (kg CO2-eq),

with the GWP per tonne of material from ÖKOBAUDAT
(`homesweethome.constants.GWP_PER_TONNE`). The yearly saving of the layer
on a component is Delta U G_t A / eta times the emission factor of the
fuel, and the **carbon payback time** is the ratio of the two.

References
----------
DIN EN 15804:2022-03, Nachhaltigkeit von Bauwerken -- Umweltproduktdeklarationen.
ÖKOBAUDAT, Datenbank des BMWSB, Version 2023-I (generic data sets).

Examples
--------
>>> from homesweethome.materials import default_db
>>> round(layer_emission(default_db()["eps_035"], 0.10), 1)    # 10 cm EPS, 1 m^2
12.9
"""

from .constants import CO2_FACTOR, GWP_PER_TONNE


def layer_emission(material, thickness, area=1.0, gwp=None):
    """Embodied emission of a layer in kg CO2-eq.

    Parameters
    ----------
    material : homesweethome.materials.Material
    thickness : float
        m.
    area : float
        m^2.
    gwp : float, optional
        kg CO2-eq per tonne; default from `GWP_PER_TONNE` by the material key.
    """
    g = GWP_PER_TONNE[material.key] if gwp is None else gwp
    return g*material.rho*thickness*area/1000.0


def carbon_payback(embodied, U_before, U_after, area=1.0, degree_hours=95.0, efficiency=0.9,
                   carrier="gas"):
    """Years until the emissions saved by a lower U-value repay the embodied emission.

    Parameters
    ----------
    embodied : float
        kg CO2-eq.
    U_before, U_after : float
        W/(m^2 K).
    degree_hours : float
        Heating degree hours G_t in kKh (Chapter 5: about 95 in central Germany).
    efficiency : float
        Annual efficiency of the heat generator (a heat pump: its seasonal performance factor).
    carrier : str
        Key of `CO2_FACTOR`.

    Examples
    --------
    >>> round(carbon_payback(100.0, 1.0, 0.5), 3)   # 47.5 kWh/a heat, 52.8 kWh gas, 12.7 kg/a
    7.895
    """
    saved = (U_before - U_after)*area*degree_hours/efficiency*CO2_FACTOR[carrier]
    return embodied/saved if saved > 0 else float("inf")
