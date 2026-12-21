"""Default U-values by construction period and a quick building model.

Many owners do not know what is inside their walls. For that case the
rules for data collection in the existing housing stock that accompany the
Gebäudeenergiegesetz give *Pauschalwerte*: U-values of components that
have not been insulated since, by construction type and age class
(Bekanntmachung vom 8. Oktober 2020, Tabellen 2 und 3). They are the
starting point of every energy certificate for an old house whose plans
are lost, and they are deliberately on the safe side.

`default_u` looks such a value up; `quick_house` builds a complete building
description (the dict that `homesweethome.building.from_dict` reads, and
that can be saved as YAML) from a few numbers: footprint, storeys, year,
window share and the kind of wall, roof and floor. One room per storey
with the default design temperature, all four facades with windows in the
given share, the top floor ceiling towards an unheated attic or a heated
roof, the lowest floor on the ground or above an unheated cellar. It is a
first estimate that should then be refined component by component with
the actual build-ups (Notebook 100 (Schichtaufbau und U-Wert)) and checked
against the measured consumption (Notebook 001 (Mein Haus erfassen)).

References
----------
Bundesministerium für Wirtschaft und Energie, Bundesministerium des Innern,
für Bau und Heimat: Bekanntmachung der Regeln zur Datenaufnahme und
Datenverwendung im Wohngebäudebestand vom 8. Oktober 2020, BAnz AT
04.12.2020 B1, Tabellen 2 und 3.
DIN EN 12831:2003-08, Tabelle 5 (temperature correction factors b_u).
DIN V 4108-6:2003-06, Tabelle 6 (g of glazing), F_F = 0.7 (frame share).
"""

import csv
from pathlib import Path

from .constants import B_U_GUIDE, WINDOW_G_BY_U, WINDOW_GLAZED_SHARE

_DATA = Path(__file__).parent/"data"/"u_pauschal.csv"

#: Age classes of the 2020 rules: (label, first year, last year).
AGE_CLASSES = [("bis 1918", None, 1918), ("1919–1948", 1919, 1948), ("1949–1957", 1949, 1957),
               ("1958–1968", 1958, 1968), ("1969–1978", 1969, 1978), ("1979–1983", 1979, 1983),
               ("1984–1994", 1984, 1994), ("1995–2001", 1995, 2001), ("ab 2002", 2002, None)]


def age_class(year):
    """Index of the age class of a construction year (0 = up to 1918)."""
    for k, (_, first, last) in enumerate(AGE_CLASSES):
        if (first is None or year >= first) and (last is None or year <= last):
            return k
    raise ValueError(year)


def load_default_u(path=_DATA):
    """The table: key -> dict(group, name, values) with one value (or None) per age class."""
    out = {}
    with open(path, encoding="utf-8") as f:
        rows = csv.reader(line for line in f if not line.startswith("#"))
        next(rows)
        for row in rows:
            key, group, name, *vals = row
            out[key] = dict(group=group, name=name,
                            values=[float(v) if v.strip() else None for v in vals])
    return out


_TABLE = None


def _table():
    global _TABLE
    if _TABLE is None:
        _TABLE = load_default_u()
    return _TABLE


def components(group=None):
    """Keys and names of the components, optionally of one group (aussenwand, dach, ...)."""
    return {k: v["name"] for k, v in _table().items() if group is None or v["group"] == group}


def default_u(component, year):
    """Default U-value in W/(m^2 K) of a component built in a given year.

    Raises
    ------
    ValueError
        If the table gives no value for that age class (for example a solid
        brick wall built after 1957, which the rules do not expect).
    """
    row = _table()[component]
    u = row["values"][age_class(year)]
    if u is None:
        raise ValueError(f"no default value for {row['name']} in age class "
                         f"{AGE_CLASSES[age_class(year)][0]}")
    return u


def default_window_g(U_w):
    """Solar energy transmittance of a whole window of unknown make.

    The glazing is guessed from the U-value of the window (single, uncoated
    double, coated double or triple glazing, `constants.WINDOW_G_BY_U`) and
    its g taken times the glazed share 0.7.

    Parameters
    ----------
    U_w : float
        U-value of the window in W/(m2 K).

    Returns
    -------
    float
        g of the whole window, frame included.

    Examples
    --------
    >>> default_window_g(2.7)        # old double glazing: 0.7*0.76
    0.53
    """
    g = next(g for u, g in WINDOW_G_BY_U if U_w >= u)
    return round(WINDOW_GLAZED_SHARE*g, 2)


def quick_house(year, length, width, storeys=2, storey_height=2.9, clear_height=2.5,
                wall="aw_hochlochziegel", window="fenster_holz", window_share=0.15,
                roof="decke_holz", roof_kind="dachboden", floor="boden_beton",
                floor_kind="erdreich", door="tuer_holz", wall_thickness=0.35,
                theta_e=-12.0, theta_me=9.5, n50=6.0, delta_U_tb=0.10, name=None,
                latitude=51.0, longitude=10.0, U=None, living_share=0.85, window_g=None):
    """A building description of a simple rectangular house from default U-values.

    Parameters
    ----------
    year : int
        Year of construction (selects the age class).
    length, width : float
        Outside dimensions of the footprint, m; the long facades face south
        and north.
    storeys : int
        Heated full storeys.
    storey_height, clear_height : float
        Storey height (outside dimensions, for wall areas) and clear room
        height, m.
    wall, window, roof, floor, door : str
        Component keys of `components()`. `roof` is a top floor ceiling
        (group oberste_decke) when roof_kind is "dachboden" and a roof
        (group dach) when it is "flachdach"; `floor` is a slab on the ground
        (group boden) when floor_kind is "erdreich" and a cellar ceiling
        (group kellerdecke) when it is "keller".
    window_share : float
        Window area as a share of each facade.
    wall_thickness : float
        For the internal floor area and the ground perimeter, m.
    theta_e, theta_me : float
        Design outside temperature and annual mean, degC.
    n50 : float
        Air changes at 50 Pa, 1/h (6 is typical of an old house that has
        not been tightened; see Notebook 320 (Luftdichtheit)).
    delta_U_tb : float
        Thermal bridge surcharge, W/(m^2 K).
    living_share : float
        Share of the internal floor area that counts as heated room area
        (partitions and stairs take the rest).
    U : dict, optional
        U-values that replace the defaults, by role ("wall", "window",
        "roof", "floor", "door"), for example from a known build-up.
    window_g : float, optional
        Solar energy transmittance of the whole window, frame included (about
        0.5 for old double glazing, 0.35 for triple glazing). Default:
        `default_window_g` from the U-value of the window.

    Returns
    -------
    dict
        For `homesweethome.building.from_dict`; ``yaml.safe_dump`` writes it
        as a file to refine by hand.
    """
    U = dict(U or {})
    u = {role: U.get(role, default_u(key, year)) for role, key in
         (("wall", wall), ("window", window), ("roof", roof), ("floor", floor), ("door", door))}
    if window_g is None:
        window_g = default_window_g(u["window"])
    a_in = living_share*(length - 2*wall_thickness)*(width - 2*wall_thickness)
    rooms = []
    for s in range(storeys):
        elements = []
        for orient, L in (("S", length), ("N", length), ("E", width), ("W", width)):
            gross = L*storey_height
            win = window_share*gross
            door_area = 2.0 if (s == 0 and orient == "N") else 0.0
            elements.append({"assembly": "aussenwand", "area": round(gross - win - door_area, 2),
                             "to": "outside", "orientation": orient})
            elements.append({"assembly": "fenster", "area": round(win, 2), "to": "outside",
                             "orientation": orient})
            if door_area:
                elements.append({"assembly": "tuer", "area": door_area, "to": "outside",
                                 "orientation": orient})
        if s == storeys - 1:
            if roof_kind == "dachboden":
                elements.append({"assembly": "dach", "area": round(length*width, 2), "to": "unheated",
                                 "b_u": B_U_GUIDE["dachraum"], "tilt": 0})
            else:
                elements.append({"assembly": "dach", "area": round(length*width, 2), "to": "outside",
                                 "tilt": 0})
        if s == 0:
            if floor_kind == "keller":
                elements.append({"assembly": "boden", "area": round(length*width, 2), "to": "unheated",
                                 "b_u": B_U_GUIDE["keller"], "tilt": 0})
            else:
                elements.append({"assembly": "boden", "area": round(length*width, 2), "to": "ground",
                                 "tilt": 0})
        rooms.append({"name": f"Geschoss {s + 1}", "use": "wohnen", "floor": f"{s}",
                      "area": round(a_in, 2), "height": clear_height, "elements": elements})
    roof_heat = {"heat_flow": "up"}
    data = {
        "name": name or f"Haus Baujahr {year} (Pauschalwerte)",
        "location": {"theta_e": theta_e, "theta_me": theta_me, "latitude": latitude,
                     "longitude": longitude},
        "n50": n50, "shielding": "moderate", "delta_U_tb": delta_U_tb,
        "assemblies": {
            "aussenwand": {"U": u["wall"]},
            "fenster": {"U": u["window"], "g": window_g},
            "tuer": {"U": u["door"]},
            "dach": {"U": u["roof"], **roof_heat},
            "boden": {"U": u["floor"]},
        },
        "rooms": rooms,
    }
    if floor_kind != "keller":
        data["ground"] = {"area": round(length*width, 2), "perimeter": round(2*(length + width), 2),
                          "wall_thickness": wall_thickness}
    return data
