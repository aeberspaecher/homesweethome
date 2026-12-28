"""Radiators and strands of a building file as a form.

In the building file the emitters stand in the rooms and the strands list them by name (see
`homesweethome.hvac.system`). Whoever walks through a house with a notepad writes them down the
other way round: along the pipe, radiator by radiator. The form follows the pipe, so every
emitter is entered once, at its place on the strand:

    {"generator": "OG",
     "circuits": [{"name": "Heizkörper", "theta_v": 55, "theta_r": 45, "mixed": False,
                   "strands": [{"name": "nach oben", "layout": "zweirohr",
                                "rows": [{"room": "Bad", "name": "", "length": 3.0, "d": 0.016,
                                          "spec": {"type": 22, "height": 0.6, "length": 1.0}}]}]}]}

``spec`` is the entry of the emitter in the file without its name; an empty ``name`` stands for
the automatic one (the room, numbered if it has several). A row with ``onepipe`` (share of the water
through the radiator) and ``kvs`` hangs on a one-pipe valve block, whose bypass feeds the rest of the
strand; ``separator`` of the form stands for a hydraulic separator. `read_form` gives the form of a building
file, `suggest` a first draft for a house that describes no heating, `reroute` the form
with the generator in another storey, and `write_form` puts a form into the file.
"""

import copy
import math

import numpy as np

from .building import from_dict
from .constants import CP_WATER, FLOOR_COVERINGS, FLOOR_SYSTEMS, ONEPIPE_KVS, ONEPIPE_SHARE, PANEL_SYSTEMS, RHO_WATER
from .heatload import heat_load
from .hvac.emitters import KIND_LABELS, SURFACE_KINDS, Emitter, radiator_catalogue
from .hvac.hydraulics import Pipe
from .hvac.placement import CELLAR, floor_levels, generator_floor, move_generator
from .hvac.system import (HeatingCircuit, HeatingSystem, Strand, Tap, circuit_problems, emitter_from_dict,
                          emitters_from_list)

#: Design temperatures of a drafted radiator circuit and of a drafted underfloor circuit, degC.
DRAFT = (70.0, 55.0)
DRAFT_FLOOR = (40.0, 33.0)
#: Drafted panel radiators: type, height (m) and longest single radiator (m).
DRAFT_PANEL = (22, 0.6, 2.0)
#: Pipe between two radiators of one storey, m (one way), and usual inner diameters, m.
DRAFT_LENGTH = 4.0
DIAMETERS = (0.013, 0.016, 0.020, 0.026, 0.032, 0.039)
#: Friction for which the drafted pipes are chosen, Pa/m.
DRAFT_FRICTION = 100.0


def _specs(data):
    """Name -> (room, own name or "", spec without name) of all emitters in a building file."""
    out = {}
    for r in data["rooms"]:
        specs = list(r.get("emitters") or [])
        for e, s in zip(emitters_from_list(specs, r["name"]), specs, strict=True):
            out[e.name] = (r["name"], s.get("name", ""), {k: v for k, v in s.items() if k != "name"})
    return out


def _form(building, system, specs, drafted=False):
    hl = heat_load(building)
    phi = {r.name: float(r.phi_HL) for r in hl.rooms}
    on = {n for c in system.circuits for n in c.emitters()} if system else set()
    circuits = [{
        "name": c.name, "theta_v": c.theta_v, "theta_r": c.theta_r, "mixed": c.mixed,
        "strands": [{"name": s.name, "layout": s.layout, "branch_length": s.branch_length, "branch_d": s.branch_d,
                     "home": None if not s.ring else round(s.home if s.home is not None else s.taps[0].length, 2),
                     "rows": [{"room": specs[t.emitter][0], "name": specs[t.emitter][1], "spec": specs[t.emitter][2],
                               "length": round(t.length, 2), "d": t.d, "onepipe": t.onepipe, "kvs": t.kvs} for t in s.taps if t.emitter in specs]}
                    for s in c.strands]} for c in (system.circuits if system else [])]
    return {"rooms": [{"name": r.name, "floor": r.floor, "phi": round(phi[r.name])} for r in building.rooms if r.name in phi],
            "levels": floor_levels(building), "generator": system.generator if system else "",
            "separator": bool(system and system.separator),
            "circuits": circuits, "drafted": drafted,
            "loose": [{"room": v[0], "name": v[1], "spec": v[2]} for k, v in specs.items() if k not in on]}


def read_form(data):
    """The form of a building file (dict); a draft (`suggest`) if it names no circuits.

    Returns
    -------
    dict
        generator and circuits as in the module docstring, with rooms (name, floor, phi: heat load
        in W), levels (storey -> m), drafted (bool) and loose (emitters on no strand).
    """
    if not data.get("heating"):
        return suggest(data)
    b = from_dict(data)
    form = _form(b, b.heating, _specs(data))
    form["generator"] = generator_floor(b)
    return form


def _diameter(phi, spread):
    q = phi/(RHO_WATER*CP_WATER*spread)
    return next((d for d in DIAMETERS if Pipe(1.0, d).dp(q) <= DRAFT_FRICTION), DIAMETERS[-1])


def _draft_radiators(phi, theta_i):
    """Panel radiators for a heat load at the temperatures `DRAFT`, as specs."""
    kind, height, longest = DRAFT_PANEL
    metre = Emitter.panel(kind, height, 1.0)
    need = Emitter.from_design(max(phi, 1.0), *DRAFT, theta_i, n=metre.n).phi_n/metre.phi_n
    n = max(1, math.ceil(need/longest))
    return [{"type": kind, "height": height, "length": max(0.4, math.ceil(10*need/n - 1e-6)/10)} for _ in range(n)]


def suggest(data, generator=None):
    """A first draft: the emitters of the file, or panel radiators sized for the heat load, on strands.

    The strands climb from the lowest storey through the house, two if there are more than six
    radiators, and are cut at the storey of the generator (`placement.move_generator`). Underfloor
    heating gets a circuit with a mixer. Pipe lengths and diameters are assumptions to be corrected.
    """
    data = copy.deepcopy(data)
    data.pop("heating", None)
    b = from_dict(data)
    levels = floor_levels(b)
    hl = {r.name: r for r in heat_load(b).rooms}
    for r in data["rooms"]:
        if r["name"] in hl and not r.get("emitters"):
            r["emitters"] = _draft_radiators(hl[r["name"]].phi_HL, hl[r["name"]].theta)
    specs, b = _specs(data), from_dict(data)
    start = next(iter(levels))
    floor_of = {r.name: r.floor for r in b.rooms}
    radiators = {f: [] for f in levels}
    surfaces = []
    for n, (room, _, spec) in specs.items():
        if room not in hl:
            continue
        (surfaces if spec.get("kind") in SURFACE_KINDS else radiators[floor_of[room]]).append(n)
    phi = {}
    for n, (room, _, _) in specs.items():
        phi[n] = max(hl[room].phi_HL, 0.0)/sum(1 for v in specs.values() if v[0] == room) if room in hl else 0.0

    def strand(names, label, spread):
        taps, z = [], levels[start]
        for k, n in enumerate(names):
            up = abs(levels[floor_of[specs[n][0]]] - z)
            z = levels[floor_of[specs[n][0]]]
            taps.append(Tap(n, up + 1.0 if up else DRAFT_LENGTH, _diameter(sum(phi[m] for m in names[k:]), spread)))
        return Strand(taps, label)

    circuits = []
    count = sum(map(len, radiators.values()))
    if count:
        parts = [[], []]
        for names in radiators.values():
            half = math.ceil(len(names)/2) if count > 6 else len(names)
            parts[0] += names[:half]
            parts[1] += names[half:]
        circuits.append(HeatingCircuit("Heizkörper", *DRAFT, [strand(p, f"Strang {k}", DRAFT[0] - DRAFT[1])
                                                              for k, p in enumerate(filter(None, parts), start=1)]))
    if surfaces:
        surfaces.sort(key=lambda n: levels[floor_of[specs[n][0]]])
        floors = all(specs[n][2]["kind"] == "fussbodenheizung" for n in surfaces)
        circuits.append(HeatingCircuit("Fußbodenheizung" if floors else "Flächenheizung", *DRAFT_FLOOR,
                                       [strand(surfaces, "Verteiler", DRAFT_FLOOR[0] - DRAFT_FLOOR[1])], mixed=True))
    b.heating = HeatingSystem(circuits, start)
    if generator:
        b = move_generator(b, generator)
    return _form(b, b.heating, specs, drafted=True)


def reroute(data, form, generator):
    """The form with the generator in another storey, on the same pipes (`placement.move_generator`)."""
    data = write_form(data, form)
    b = move_generator(from_dict(data), generator)
    out = _form(b, b.heating, _specs(data))
    return {**out, "levels": {**(form.get("levels") or {}), **out["levels"]}}       # the way back stays open


# --- form to file ---------------------------------------------------------------------
def _number(value, what, low, high, unit, scale=1.0):
    ok = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    if not ok or not low <= value*scale <= high:
        raise ValueError(f"{what} muss zwischen {low:g} und {high:g} {unit} liegen.")
    return float(value)


def _check_spec(spec, where):
    """Raise ValueError with a German text if an emitter cannot be built from its spec."""
    if not isinstance(spec, dict):
        raise ValueError(f"{where}: Angaben zum Heizkörper fehlen.")
    panel, glied = "type" in spec, "sections" in spec
    if panel or glied:
        rows = [r for r in radiator_catalogue() if (r["type"] == str(spec["type"]) if panel else
                                                    r["kind"] == "gliederheizkoerper" and r["depth"] == spec.get("depth"))]
        if not rows:
            raise ValueError(f"{where}: Diese Bauart steht nicht im Katalog. Bitte die Leistung vom Typenschild eintragen.")
        h = [100*r["height"] for r in rows]
        _number(spec.get("height"), f"{where}: Die Höhe", min(h), max(h), "cm", 100)
        if panel:
            _number(spec.get("length"), f"{where}: Die Länge", 20, 400, "cm", 100)
        else:
            _number(spec["sections"], f"{where}: Die Zahl der Glieder", 1, 100, "")
    elif spec.get("kind") in SURFACE_KINDS:
        floor = spec["kind"] == "fussbodenheizung"
        _number(spec.get("area"), f"{where}: Die beheizte {'Bodenfläche' if floor else 'Fläche'}", 0.5, 500, "m²")
        _number(spec.get("spacing", 0.15), f"{where}: Der Rohrabstand", 5, 40, "cm", 100)
        _number(spec.get("q", 50.0), f"{where}: Die Leistung je m²", 5, 200, "W/m²")
        systems = FLOOR_SYSTEMS if floor else PANEL_SYSTEMS
        for key, options, what in (("system", systems, "Der Aufbau"), ("covering", FLOOR_COVERINGS, "Der Belag")):
            v = spec.get(key)
            if isinstance(v, str) and v not in options:
                raise ValueError(f"{where}: {what} „{v}“ ist unbekannt. Möglich: {', '.join(options)}.")
    else:
        _number(spec.get("phi_n"), f"{where}: Die Normleistung", 20, 20000, "W")
    try:
        emitter_from_dict(spec)
    except (ValueError, TypeError) as err:
        raise ValueError(f"{where}: {err}") from err


def write_form(data, form):
    """The building file (dict) with the emitters and circuits of the form in place of its own.

    Raises ValueError with a German text that names the strand and the radiator. Emitters of
    unheated rooms and the rest of the file stay as they are.
    """
    data = copy.deepcopy(data)
    data.pop("heating", None)
    heated = {r.name for r in from_dict(data).rooms if r.heated}
    rooms = {r["name"]: r for r in data["rooms"]}
    levels = floor_levels(from_dict(data))
    for n in heated:
        rooms[n].pop("emitters", None)
    circuits, placed = [], []
    for c in form.get("circuits") or []:
        name = str(c.get("name") or "").strip() or f"Heizkreis {len(circuits) + 1}"
        tv = _number(c.get("theta_v"), f"{name}: Der Vorlauf", 25, 95, "°C")
        tr = _number(c.get("theta_r"), f"{name}: Der Rücklauf", 20, 90, "°C")
        if tr >= tv:
            raise ValueError(f"{name}: Der Rücklauf muss kälter sein als der Vorlauf.")
        strands = []
        for s in c.get("strands") or []:
            if not s.get("rows"):
                continue
            label = str(s.get("name") or "").strip() or f"Strang {len(strands) + 1}"
            taps = []
            for k, row in enumerate(s["rows"], start=1):
                room = row.get("room")
                where = f"{label}, {k}. Heizfläche ({room})"
                if room not in heated:
                    raise ValueError(f"{label}, {k}. Heizfläche: Bitte einen beheizten Raum wählen.")
                spec = {a: v for a, v in dict(row.get("spec") or {}).items() if a != "name"}
                _check_spec(spec, where)
                tap = [None, _number(row.get("length"), f"{where}: Die Rohrlänge", 0, 200, "m"),
                       _number(row.get("d"), f"{where}: Der Innendurchmesser", 6, 100, "mm", 1000)]
                taps.append(tap)
                placed.append((tap, room, str(row.get("name") or "").strip(), spec))
                if s.get("layout") == "einrohr" and not row.get("onepipe"):
                    row = {**row, "onepipe": ONEPIPE_SHARE}
                if row.get("onepipe"):
                    if spec.get("kind") in SURFACE_KINDS:
                        raise ValueError(f"{where}: Am Hahnblock hängt nur ein Heizkörper, keine {KIND_LABELS[spec['kind']]}.")
                    if k == len(s["rows"]) and s.get("layout") != "einrohr":
                        raise ValueError(f"{where}: Hinter dem Hahnblock fehlt der Rest des Strangs. "
                                         "Sein Bypass muss mindestens einen weiteren Heizkörper speisen.")
                    if s.get("layout") == "tichelmann":
                        raise ValueError(f"{where}: Ein Hahnblock geht nicht zusammen mit einem Tichelmann-Rücklauf.")
                    taps[-1] += [_number(row["onepipe"], f"{where}: Der Heizkörperanteil", 5, 90, "%", 100),
                                 _number(row.get("kvs", ONEPIPE_KVS), f"{where}: Der kvs-Wert des Hahnblocks", 0.2, 10, "m³/h")]
            strand = {"name": label}
            if s.get("layout", "zweirohr") != "zweirohr":
                strand["layout"] = s["layout"]
            for key, default in (("branch_length", 3.0), ("branch_d", 0.013)):
                if s.get(key, default) != default:
                    strand[key] = float(s[key])
            if s.get("layout") == "einrohr" and s.get("home") not in (None, ""):
                strand["home"] = _number(s["home"], f"{label}: Das Rohr zurück", 0, 200, "m")
            strands.append({**strand, "emitters": taps})
        if strands:
            circuits.append({"name": name, "theta_v": tv, "theta_r": tr, **({"mixed": True} if c.get("mixed") else {}),
                             "strands": strands})
    if not circuits:
        raise ValueError("Bitte mindestens einen Heizkörper eintragen.")
    if len({c["name"] for c in circuits}) < len(circuits):
        raise ValueError("Zwei Heizkreise heißen gleich.")
    for _, room, name, spec in placed:
        rooms[room].setdefault("emitters", []).append({"name": name, **spec} if name else spec)
    names = {n: [e.name for e in emitters_from_list(rooms[n].get("emitters"), n)] for n in heated}
    for tap, room, _, _ in placed:
        tap[0] = names[room].pop(0)
    for c in circuits:
        for s in c["strands"]:
            s["emitters"] = [t if len(t) == 3 else dict(zip(("emitter", "length", "d", "onepipe", "kvs"), t, strict=True))
                             for t in s["emitters"]]
    floor = form.get("generator") or next(iter(levels))
    if floor not in levels and floor != CELLAR:      # a cellar under a part of the house has no rooms here
        raise ValueError(f"Das Geschoss {floor!r} gibt es im Haus nicht.")
    data["heating"] = {"generator": floor, **({"separator": True} if form.get("separator") else {}), "circuits": circuits}
    problems = circuit_problems(from_dict(data))
    if problems:
        raise ValueError("Zwei Heizkörper heißen gleich: " + "; ".join(problems))
    return data


def to_yaml(data):
    """The building file as YAML, small lists and dicts on one line."""
    import yaml
    plain = lambda x: ({k: plain(v) for k, v in x.items()} if isinstance(x, dict) else [plain(v) for v in x]
                       if isinstance(x, (list, tuple)) else x.item() if isinstance(x, np.generic) else x)
    return yaml.safe_dump(plain(data), allow_unicode=True, sort_keys=False, default_flow_style=None, width=150)
