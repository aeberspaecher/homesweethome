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
roof, the lowest floor on the ground or above an unheated cellar. An
extension (Anbau) with fewer storeys than the house can stand against one
side: where both touch, the outside walls become a partition between two
heated rooms, above it the wall of the house stays an outside wall, and the
extension gets a roof of its own. It is a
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

from .building import polygon_area
from .constants import B_U_GUIDE, R_SE, R_SI, WINDOW_G_BY_U, WINDOW_GLAZED_SHARE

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


#: The side opposite to each compass side.
_OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E"}
#: The ends of the walls on each side, in the direction of growing x (east) or y (north).
_ENDS = {"N": ("W", "E"), "S": ("W", "E"), "E": ("S", "N"), "W": ("S", "N")}
_ANNEX_KEYS = {"width", "depth", "storeys", "side", "position", "year", "wall", "window", "window_share",
               "roof", "roof_kind", "floor", "floor_kind", "U", "window_g"}


def annex_defaults(annex, year, wall, window, roof, roof_kind, floor, floor_kind):
    """Complete the description of an extension with the data of the house.

    Parameters
    ----------
    annex : dict
        See `quick_house`.
    year, wall, window, roof, roof_kind, floor, floor_kind
        Those of the house. Roof and floor type carry over only if the
        extension has the same kind of roof or floor.

    Returns
    -------
    dict
        A copy with year, storeys, side, position and all component types.
    """
    a = dict(annex)
    unknown = set(a) - _ANNEX_KEYS
    if unknown:
        raise ValueError(f"Unbekannte Angabe zum Anbau: {', '.join(sorted(unknown))}.")
    for k, v in (("year", year), ("storeys", 1), ("side", "N"), ("position", "mitte"),
                 ("roof_kind", "flachdach"), ("floor_kind", "erdreich"), ("wall", wall), ("window", window)):
        a.setdefault(k, v)
    a.setdefault("roof", roof if a["roof_kind"] == roof_kind else
                 {"flachdach": "dach_massiv"}.get(a["roof_kind"], "decke_holz"))
    a.setdefault("floor", floor if a["floor_kind"] == floor_kind else
                 {"keller": "kd_beton"}.get(a["floor_kind"], "boden_beton"))
    return a


def _check_annex(a, storeys, wall_length, wall_thickness):
    if a["side"] not in _OPPOSITE:
        raise ValueError("Die Seite des Anbaus muss N, E, S oder W sein.")
    if a["position"] not in ("mitte", *_ENDS[a["side"]]):
        raise ValueError(f"Die Lage des Anbaus auf dieser Seite muss mitte, {_ENDS[a['side']][0]} oder "
                         f"{_ENDS[a['side']][1]} sein.")
    if a["roof_kind"] not in ("flachdach", "dachboden") or a["floor_kind"] not in ("erdreich", "keller"):
        raise ValueError("Der Anbau braucht oben flachdach oder dachboden, unten erdreich oder keller.")
    for k in ("width", "depth"):
        if not float(a.get(k) or 0.0) > 2*wall_thickness:
            raise ValueError("Breite und Tiefe des Anbaus müssen größer sein als zwei Wanddicken.")
    if float(a["width"]) > wall_length + 1e-9:
        raise ValueError(f"Der Anbau ist breiter als die Hauswand ({wall_length:g} m).")
    if not 1 <= a["storeys"] <= storeys or a["storeys"] != int(a["storeys"]):
        raise ValueError("Der Anbau darf nicht mehr Geschosse haben als das Haupthaus.")


def _facade(lengths, height, window_share, names, door):
    """Outside walls, windows and, if asked for, the front door of one storey.

    `lengths` gives the length of outside wall per compass side, `names` the
    constructions of wall and window. The door of 2 m^2 goes to the north side,
    or to the next one with room for it.
    """
    room = {o: L*height*(1 - window_share) for o, L in lengths.items()}
    door_side = next((o for o in "NEWS" if room.get(o, 0.0) > 2.0), None) if door else None
    if door and door_side is None:
        raise ValueError("Neben Fenstern und Anbau bleibt keine Außenwand für die Haustür.")
    elements = []
    for orient, L in lengths.items():
        gross = L*height
        if gross < 0.005:
            continue
        win = window_share*gross
        door_area = 2.0 if orient == door_side else 0.0
        elements.append({"assembly": names[0], "area": round(gross - win - door_area, 2),
                         "to": "outside", "orientation": orient})
        elements.append({"assembly": names[1], "area": round(win, 2), "to": "outside",
                         "orientation": orient})
        if door_area:
            elements.append({"assembly": "tuer", "area": door_area, "to": "outside",
                             "orientation": orient})
    return elements


def _top(name, area, kind):
    if kind == "dachboden":
        return {"assembly": name, "area": round(area, 2), "to": "unheated", "b_u": B_U_GUIDE["dachraum"], "tilt": 0}
    return {"assembly": name, "area": round(area, 2), "to": "outside", "tilt": 0}


def _bottom(name, area, kind):
    if kind == "keller":
        return {"assembly": name, "area": round(area, 2), "to": "unheated", "b_u": B_U_GUIDE["keller"], "tilt": 0}
    return {"assembly": name, "area": round(area, 2), "to": "ground", "tilt": 0}


def _outlines(length, width, t, annex=None):
    """Inner outlines of the house and of its extension, m, origin at the south-west
    outer corner of the house.

    The wall of the house towards the extension gets corners where the extension
    begins and ends, so that a plan can tell partition and outside wall apart.
    """
    house = [(t, t), (length - t, t), (length - t, width - t), (t, width - t)]
    if annex is None:
        return house, None
    side, w, d = annex["side"], float(annex["width"]), float(annex["depth"])
    along = length if side in "NS" else width
    u0 = {"mitte": 0.5*(along - w), _ENDS[side][0]: 0.0, _ENDS[side][1]: along - w}[annex["position"]]

    def point(u, v):                 # u along the wall, v outwards from its outer face
        return {"N": (u, width + v), "S": (u, -v), "E": (length + v, u), "W": (-v, u)}[side]

    u1, u2 = u0 + t, u0 + w - t
    split = [point(u, -t) for u in (u1, u2) if t + 0.05 < u < along - t - 0.05]
    first = {"S": 0, "E": 1, "N": 2, "W": 3}[side]       # edge of the house from corner `first`
    if side in "NW":                                     # these run towards smaller x or y
        split.reverse()
    house[first + 1:first + 1] = split
    return house, [point(u1, 0.0), point(u2, 0.0), point(u2, d - t), point(u1, d - t)]


def quick_house(year, length, width, storeys=2, storey_height=2.9, clear_height=2.5,
                wall="aw_hochlochziegel", window="fenster_holz", window_share=0.15,
                roof="decke_holz", roof_kind="dachboden", floor="boden_beton",
                floor_kind="erdreich", door="tuer_holz", wall_thickness=0.35,
                theta_e=-12.0, theta_me=9.5, n50=6.0, delta_U_tb=0.10, name=None,
                latitude=51.0, longitude=10.0, U=None, living_share=0.85, window_g=None,
                annex=None):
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
        "roof", "floor", "door"), for example from a known build-up. "partition"
        is the wall between house and extension; without it the default of `wall`
        with an inner surface on both sides, as insulation added later sits only on
        the outside walls.
    window_g : float, optional
        Solar energy transmittance of the whole window, frame included (about
        0.5 for old double glazing, 0.35 for triple glazing). Default:
        `default_window_g` from the U-value of the window.
    annex : dict, optional
        An extension (Anbau) against one side of the house, heated like the
        house and with the same storey height:

        * width (along the wall of the house) and depth (away from it), outside
          dimensions in m;
        * storeys (default 1), at most those of the house;
        * side "N" (default), "E", "S" or "W" and position on that side: "mitte"
          (default) or the compass direction of the corner it is flush with;
        * roof_kind "flachdach" (default; also a sloped roof right above the
          room) or "dachboden", floor_kind "erdreich" (default) or "keller";
        * year, wall, window, roof, floor, window_share, window_g and U (by role)
          if they differ from the house.

        The wall of the house above the extension counts as an outside wall over
        its full height, also where an attic of the extension leans against it.

    Returns
    -------
    dict
        For `homesweethome.building.from_dict`; ``yaml.safe_dump`` writes it
        as a file to refine by hand.
    """
    U = dict(U or {})
    t = wall_thickness
    u = {role: U.get(role, default_u(key, year)) for role, key in
         (("wall", wall), ("window", window), ("roof", roof), ("floor", floor), ("door", door))}
    if window_g is None:
        window_g = default_window_g(u["window"])
    assemblies = {
        "aussenwand": {"U": u["wall"]},
        "fenster": {"U": u["window"], "g": window_g},
        "tuer": {"U": u["door"]},
        "dach": {"U": u["roof"], "heat_flow": "up"},
        "boden": {"U": u["floor"]},
    }
    a = None
    contact = 0.0
    if annex:
        a = annex_defaults(annex, year, wall, window, roof, roof_kind, floor, floor_kind)
        _check_annex(a, storeys, length if a["side"] in "NS" else width, t)
        contact, depth = float(a["width"]), float(a["depth"])
        a_u = {role: (a.get("U") or {}).get(role, default_u(a[role], int(a["year"])))
               for role in ("wall", "window", "roof", "floor")}
        a_share = a.get("window_share", window_share)
        a_roof = "anbau_flachdach" if a["roof_kind"] == "flachdach" else "anbau_decke"
        a_g = a.get("window_g")
        partition = U.get("partition", 1.0/(1.0/default_u(wall, year) + R_SI["horizontal"] - R_SE))
        assemblies.update({
            "anbau_wand": {"U": a_u["wall"]},
            "anbau_fenster": {"U": a_u["window"], "g": default_window_g(a_u["window"]) if a_g is None else a_g},
            a_roof: {"U": a_u["roof"], "heat_flow": "up"},
            "anbau_boden": {"U": a_u["floor"]},
            "trennwand": {"U": round(partition, 3)},
        })
    sides = {"S": length, "N": length, "E": width, "W": width}
    house_rooms, annex_rooms = [], []
    for s in range(storeys):
        joined = a is not None and s < a["storeys"]
        lengths = {o: L - (contact if joined and o == a["side"] else 0.0) for o, L in sides.items()}
        elements = _facade(lengths, storey_height, window_share, ("aussenwand", "fenster"), door=s == 0)
        if s == storeys - 1:
            elements.append(_top("dach", length*width, roof_kind))
        if s == 0:
            elements.append(_bottom("boden", length*width, floor_kind))
        outline, a_outline = _outlines(length, width, t, a if joined else None)
        h_name, a_name = f"Geschoss {s + 1}", f"Anbau {s + 1}"
        house_rooms.append(_storey(h_name, s, living_share, clear_height, outline, elements))
        if not joined:
            continue
        wall_area = round(contact*storey_height, 2)
        elements.append({"assembly": "trennwand", "area": wall_area, "to": a_name})
        lengths = {o: contact if o == a["side"] else depth for o in sides if o != _OPPOSITE[a["side"]]}
        elements = _facade(lengths, storey_height, a_share, ("anbau_wand", "anbau_fenster"), door=False)
        elements.append({"assembly": "trennwand", "area": wall_area, "to": h_name})
        if s == a["storeys"] - 1:
            elements.append(_top(a_roof, contact*depth, a["roof_kind"]))
        if s == 0:
            elements.append(_bottom("anbau_boden", contact*depth, a["floor_kind"]))
        annex_rooms.append(_storey(a_name, s, living_share, clear_height, a_outline, elements))
    data = {
        "name": name or f"Haus Baujahr {year} (Pauschalwerte)",
        "year": int(year),
        "location": {"theta_e": theta_e, "theta_me": theta_me, "latitude": latitude,
                     "longitude": longitude},
        "n50": n50, "shielding": "moderate", "delta_U_tb": delta_U_tb,
        "assemblies": assemblies,
        "rooms": house_rooms + annex_rooms,
    }
    # slab on the ground: the edge between house and extension is not exposed
    slabs = []
    if floor_kind != "keller":
        slabs.append((length*width, 2*(length + width) - contact))
    if a is not None and a["floor_kind"] != "keller":
        slabs.append((contact*depth, contact + 2*depth))
    if slabs:
        data["ground"] = {"area": round(sum(A for A, _ in slabs), 2),
                          "perimeter": round(sum(P for _, P in slabs), 2), "wall_thickness": wall_thickness}
    return data


def _storey(name, level, living_share, height, outline, elements):
    """One room that stands for a whole storey of the house or of its extension."""
    outline = [[round(x, 3), round(y, 3)] for x, y in outline]
    return {"name": name, "use": "wohnen", "floor": f"{level}",
            "area": round(living_share*abs(polygon_area(outline)), 2), "height": height,
            "outline": outline, "outline_share": living_share, "elements": elements}
