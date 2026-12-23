"""Warnings about a building file: entries that are read over or give a wrong result in silence.

`homesweethome.building.from_dict` stops at entries it cannot use, such as an unknown material. Other
mistakes go unnoticed: an unknown key (``n_50`` for ``n50``) leaves the default in place, a pipe
diameter in millimetres is a pipe without friction. `check_file` finds these. Its messages are German, for the
person who wrote the file; `Building.check` lists them and `building.load` issues them as
Python warnings.

The limits of the values are no normative ones. They only catch wrong units and decimal commas.
"""

import difflib

from .constants import N_MIN

TOP = ("name", "year", "location", "n50", "shielding", "delta_U_tb", "ground", "groundwater_shallow",
       "assemblies", "rooms", "heating")
GROUND = ("area", "perimeter", "wall_thickness")
ASSEMBLY = ("name", "layers", "heat_flow", "outside", "cladding", "window", "U", "g",
            "protected", "joist_ends", "light_frame")
FRAMED = ("d", "frame", "infill", "frame_width", "spacing", "grid")
PLAIN = ("d", "material", "air")
#: Largest plausible thickness of a layer and inner diameter of a pipe, m.
LAYER_MAX = 2.0
PIPE_MAX = 0.2
#: Difference between the two sides of a partition that passes as inaccuracy of measuring, share of the area.
PARTITION_TOL = 0.1
#: Ways to write a compass direction in German, and what the file calls it.
GERMAN = {"O": "E", "NO": "NE", "SO": "SE", "ONO": "ENE", "OSO": "ESE", "NNO": "NNE", "SSO": "SSE"}


def suggestion(word, known):
    """" Gemeint ist wohl ..." with the known word closest to `word`, or ""."""
    lower = {k.lower().replace("_", ""): k for k in known}
    close = difflib.get_close_matches(str(word).lower().replace("_", ""), lower, n=1, cutoff=0.7)
    return f" Gemeint ist wohl {lower[close[0]]!r}." if close else ""


def _unknown(entry, known, where):
    if not isinstance(entry, dict):
        return []
    return [f"{where}: Die Angabe {k!r} ist unbekannt und wird nicht gelesen.{suggestion(k, known)}"
            for k in entry if k not in known]


def _number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _layers(items, where):
    out = []
    for i in items or []:
        if isinstance(i, dict):
            out += _unknown(i, FRAMED if "frame" in i else PLAIN, where)
        d = i.get("d") if isinstance(i, dict) else i[1]
        if _number(d) and d > LAYER_MAX:
            out.append(f"{where}: Eine Schicht ist {d:g} m dick. Dicken stehen in m, 2 cm sind 0.02.")
    return out


def _assemblies(assemblies):
    out = []
    for name, spec in assemblies.items():
        where = f"Aufbau {name}"
        out += _unknown(spec, ASSEMBLY, where)
        ways = [k for k in ("U", "window", "layers") if k in spec]      # the order in which they are read
        if len(ways) > 1:
            out.append(f"{where}: Es gilt nur {ways[0]!r}, {' und '.join(map(repr, ways[1:]))} wird nicht gelesen.")
        if _number(spec.get("g")) and not 0 <= spec["g"] <= 1:
            out.append(f"{where}: g = {spec['g']:g} ist kein Bruch zwischen 0 und 1. 60 % sind 0.60.")
        out += _layers(spec.get("layers"), where) + _layers(spec.get("cladding"), where)
    return out


def _direction(value, where):
    from .simulation import AZIMUTH
    if value is None or _number(value) or str(value).upper() in AZIMUTH:
        return []
    if value is False:                       # YAML reads a bare NO as "no"
        return [f"{where}: YAML liest NO als „nein“. Nordosten heißt 'NE'."]
    hint = GERMAN.get(str(value).upper())
    return [f"{where}: Die Himmelsrichtung {value!r} ist unbekannt." + (f" Gemeint ist wohl {hint!r}." if hint else "")]


def _elements(room, assemblies):
    from .hauslabor import GROUPS
    out = []
    for e in room.get("elements") or []:
        name = e["assembly"]
        spec, where = assemblies[name], f"{room.get('name')}, {name}"
        out += _direction(e.get("orientation"), where)
        b_u = e.get("b_u")
        if _number(b_u) and not 0 <= b_u <= 1:
            out.append(f"{where}: b_u = {b_u:g} liegt nicht zwischen 0 (wie im Raum) und 1 (wie draußen).")
        if e.get("to", "outside") != "outside":
            continue
        if "tilt" not in e and (spec.get("heat_flow") == "up" or GROUPS.get(name) == "dach"):
            out.append(f"{where}: Die Neigung 'tilt' fehlt. Die Fläche bekommt die Sonne einer senkrechten Wand. "
                       "Ein Flachdach hat tilt: 0.")
        if "orientation" not in e and e.get("tilt", 90) and ("window" in spec or "g" in spec):
            out.append(f"{where}: Die Himmelsrichtung 'orientation' fehlt. Gerechnet wird mit Süden.")
    return out


def _partitions(rooms):
    """Walls between two heated rooms that do not stand in both of them with (nearly) the same area."""
    heated = {r.get("name") for r in rooms if r.get("heated", True)}
    area = {}
    for r in rooms:
        for e in r.get("elements") or []:
            if r.get("name") in heated and e.get("to") in heated and _number(e.get("area")):
                key = (r["name"], e["to"], e["assembly"])
                area[key] = area.get(key, 0.0) + e["area"]*e.get("count", 1)
    out = []
    for (a, b, c), A in area.items():
        B = area.get((b, a, c))
        if B is None:
            out.append(f"{a}, {c}: Die Wand zu {b} fehlt im Raum {b}. Sie gehört mit gleicher Fläche in beide Räume.")
        elif a < b and abs(A - B) > PARTITION_TOL*max(A, B):
            out.append(f"{a}, {c}: Die Wand zu {b} hat hier {A:g} m², im Raum {b} aber {B:g} m².")
    return out


def _pipes(heating):
    out = []
    for c in heating.get("circuits") or []:
        for s in c.get("strands") or []:
            taps = [t.get("d") if isinstance(t, dict) else t[2] if len(t) > 2 else None for t in s.get("emitters") or []]
            big = [d for d in [s.get("d"), s.get("branch_d"), *taps] if _number(d) and d > PIPE_MAX]
            if big:
                out.append(f"{s.get('name') or c.get('name') or 'Heizung'}: Ein Rohr hat {big[0]:g} m Durchmesser. "
                           "Durchmesser stehen in m, 16 mm sind 0.016.")
    return out


def check_file(data):
    """Problems of a building file that its reading does not report.

    Parameters
    ----------
    data : dict
        The parsed file, which `homesweethome.building.from_dict` can read.

    Returns
    -------
    list of str
        German messages, empty if nothing was found.

    Examples
    --------
    >>> check_file({"n_50": 3.0, "rooms": []})
    ["Gebäudedatei: Die Angabe 'n_50' ist unbekannt und wird nicht gelesen. Gemeint ist wohl 'n50'."]
    """
    rooms, assemblies = data["rooms"], data.get("assemblies") or {}
    out = _unknown(data, TOP, "Gebäudedatei") + _unknown(data.get("ground"), GROUND, "ground")
    out += _assemblies(assemblies)
    names = [r.get("name") for r in rooms]
    out += [f"Der Raumname {n!r} kommt mehrfach vor." for n in dict.fromkeys(names) if names.count(n) > 1]
    for r in rooms:
        use = r.get("use", "wohnen")
        if use not in N_MIN:
            out.append(f"{r.get('name')}: Die Nutzung {use!r} ist unbekannt. Gerechnet wird mit 20 °C und 0,5 /h."
                       + suggestion(use, N_MIN))
        out += _elements(r, assemblies)
    return out + _partitions(rooms) + _pipes(data.get("heating") or {})


def unknown_to_hauslabor(building):
    """Constructions of the envelope whose names the Hauslabor cannot assign to a group, as German messages.

    `heatload.heat_load` counts them, but the page's own heat load, sliders, measures and moisture checks do not
    (`homesweethome.hauslabor.GROUPS`). In Python the names are free, so `Building.check` does not ask for them.
    """
    from .hauslabor import GROUPS, _group
    names = [e.construction.base or e.construction.name for r, e in building.envelope()
             if r.heated and _group(e.construction) is None]
    return [f"Aufbau {n}: Diesen Namen kennt das Hauslabor nicht. Die Fläche fehlt dort in der Heizlast unter dem "
            f"Hausbild, bei Reglern, Maßnahmen und Feuchteprüfung.{suggestion(n, GROUPS)} Bekannt sind zum Beispiel 'aussenwand', "
            "'dach', 'bodenplatte', 'kellerdecke', 'fenster' und 'tuer'." for n in dict.fromkeys(names)]
