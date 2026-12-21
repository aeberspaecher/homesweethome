"""Export a building for the Hausregler page of the documentation.

The Hausregler (``docs/_extra/hausregler/``) is a simplified model that runs
in the browser: one heat transfer coefficient per component group (walls,
roof, windows, floor, door) and the ventilation from the heat load
calculation of `homesweethome.heatload` (DIN EN 12831-1, with b_u, ground
and thermal bridge surcharge), a daily balance over the synthetic test
reference year with the sun through the windows, and the heating energy of
the hourly simulation (`homesweethome.simulation`) as the reference it is
calibrated against. Partitions are left out: their heat stays in the house.

For the page's picture of the house, `house_data` also exports the schematic
floor plans of `homesweethome.plotting.floor_layout` with the heat load of
every room, and the layers of every envelope construction (material, thickness,
lambda and drawing colour of `homesweethome.plotting`), inside to outside.

`house_data` gives that description as a dict; `save_house` writes it as a
JSON file that the page loads with "Eigenes Haus laden". Nothing leaves the
user's computer: the page reads the file locally.

Examples
--------
>>> from homesweethome.building import example
>>> d = house_data(example(), simulate_reference=False)
>>> sorted(d["groups"])
['boden', 'dach', 'fenster', 'tuer', 'wand']
"""

import json

from .climate import synthetic_year
from .constants import RHO_CP_AIR
from .heatload import heat_load
from .simulation import simulate

#: Component group of each construction name used in the example buildings.
GROUPS = {"aussenwand": "wand", "aussenwand_dg": "wand", "kniestock": "wand", "giebelwand": "wand",
          "oberste_decke": "dach", "dachschraege": "dach", "kehlbalkendecke": "dach", "dach": "dach",
          "flachdach": "dach", "bodenplatte": "boden", "kellerdecke": "boden", "boden": "boden",
          "fenster": "fenster", "dachfenster": "fenster", "tuer": "tuer"}
#: Display names of the construction names used in the example buildings.
LABELS = {"aussenwand": "Außenwand", "aussenwand_dg": "Außenwand im Dachgeschoss", "kniestock": "Kniestock",
          "giebelwand": "Giebelwand", "oberste_decke": "Oberste Geschossdecke", "dachschraege": "Dachschräge",
          "kehlbalkendecke": "Kehlbalkendecke", "dach": "Dach", "flachdach": "Flachdach",
          "bodenplatte": "Bodenplatte", "kellerdecke": "Kellerdecke", "boden": "Boden", "fenster": "Fenster",
          "dachfenster": "Dachfenster", "tuer": "Haustür"}
AZIMUTH = {"S": 180, "E": 90, "W": 270, "N": 0}


def _group(construction):
    return GROUPS.get(construction.base or construction.name, GROUPS.get(construction.name))


def house_data(building, label=None, climate=None, simulate_reference=True):
    """Description of a building for the Hausregler page.

    Parameters
    ----------
    building : homesweethome.building.Building
    label : str, optional
        Name shown on the page; default the building's name.
    climate : homesweethome.climate.Climate, optional
        Climate of the reference simulation; default the synthetic test year
        for Mitteldeutschland, which the page uses too.
    simulate_reference : bool
        Run the hourly simulation for Q_ref (a few seconds). Without it,
        Q_ref is None and the page uses its own daily balance uncalibrated.

    Returns
    -------
    dict
        label, area, volume, theta_e, phi_HL, n50, groups (area, mean U and
        heat transfer coefficient H in W/K per group), windows (area per
        orientation), H_V (W/K), n (1/h), Q_ref (kWh/a), floors (schematic
        plan per floor, see `floor_plans`) and constructions (see
        `constructions`).
    """
    b = building
    hl = heat_load(b)
    dT = 20.0 - b.location.theta_e
    groups = {}
    for key, phi in hl.by_construction().items():
        g = GROUPS.get(key)
        if g is None:                     # partitions and unknown names: left out
            continue
        groups.setdefault(g, {"H": 0.0, "UA": 0.0, "area": 0.0})
        groups[g]["H"] += phi/dT
    windows = {k: 0.0 for k in AZIMUTH}
    for r in b.rooms:
        for e in r.elements:
            g = _group(e.construction)
            if g is None or g not in groups:
                continue
            groups[g]["UA"] += e.construction.U*e.area
            groups[g]["area"] += e.area
            if g == "fenster":
                windows[e.orientation[:1] if e.orientation else "S"] += e.area
    H_V = hl.phi_V/dT
    q_ref = None
    if simulate_reference:
        climate = climate or synthetic_year(latitude=51, longitude=10)
        q_ref = round(float(simulate(b, climate).Q_h))
    return {
        "label": label or getattr(b, "name", None) or "Eigenes Haus",
        "area": b.heated_area,
        "volume": b.heated_volume,
        "theta_e": b.location.theta_e,
        "phi_HL": hl.phi_HL,
        "n50": b.n50,
        "groups": {g: {"area": round(v["area"], 2), "U": round(v["UA"]/v["area"], 3) if v["area"] else 0.0,
                       "H": round(float(v["H"]), 2)} for g, v in groups.items()},
        "windows": {k: round(v, 2) for k, v in windows.items()},
        "H_V": round(H_V, 2),
        "n": round(H_V/(RHO_CP_AIR/3600*b.heated_volume), 3),
        "Q_ref": q_ref,
        "floors": floor_plans(b, hl),
        "constructions": constructions(b),
    }


def floor_plans(building, hl=None):
    """Schematic floor plans with the heat load of every room.

    Parameters
    ----------
    building : homesweethome.building.Building
    hl : homesweethome.heatload.HeatLoad, optional
        Heat load result; computed if not given.

    Returns
    -------
    list of dict
        One entry per floor in order of appearance: name, side (edge of the
        square in m whose area is the floor area) and rooms, each with name,
        area (m^2), theta (degC), heated, phi (heat load in W), rect
        (x0, y0, x1, y1 in m, y to the north, from `plotting.floor_layout`)
        and windows (side N/E/S/W and area in m^2 of every window to the outside).
    """
    from .plotting import _ORIENT_PARTS, floor_layout
    hl = hl or heat_load(building)
    phi = {r.name: float(r.phi_T + r.phi_V + r.phi_RH) for r in hl.rooms}
    out = []
    for fl in dict.fromkeys(r.floor for r in building.rooms):
        rooms = [r for r in building.rooms if r.floor == fl]
        lay, side = floor_layout(rooms)
        out.append({"name": fl or "Geschoss", "side": round(float(side), 3), "rooms": [{
            "name": r.name, "area": r.area, "theta": r.theta, "heated": r.heated,
            "phi": round(phi.get(r.name, 0.0)),
            "rect": [round(float(v), 3) for v in lay[r.name]],
            "windows": [{"side": _ORIENT_PARTS.get(e.orientation, "S")[:1], "area": round(e.area, 2)}
                        for e in r.elements
                        if e.to == "outside" and e.construction.kind == "window" and e.orientation],
        } for r in rooms]})
    return out


def _layer(layer):
    from .plotting import _colour
    parts = [] if layer.is_air else [
        {"key": m.key, "name": m.name, "share": round(f, 3), "lambda": m.lambda_, "colour": _colour(m)}
        for m, f in layer.parts]
    return {"name": layer.name, "d": round(layer.d, 4), "air": bool(layer.is_air), "parts": parts}


def constructions(building):
    """The envelope constructions of a building, by component group.

    Returns
    -------
    list of dict
        One entry per construction that borders outside, ground or an
        unheated space (partitions are left out): name, group (wand, dach,
        fenster, boden, tuer), label (display name), U (W/(m^2 K)), area (m^2) and either layers
        (inside to outside, each with name, thickness d in m, air and parts
        with material key, name, area share, lambda and drawing colour) or,
        for windows, glazing, frame, U_g, U_f and g. Plain U-values have
        neither.
    """
    out = {}
    for r in building.rooms:
        for e in r.elements:
            c = e.construction
            g = _group(c)
            if g is None:
                continue
            key = c.base or c.name
            if key not in out:
                d = {"name": key, "label": LABELS.get(key, key.replace("_", " ").capitalize()), "group": g, "U": round(c.U, 3), "area": 0.0}
                if c.assembly is not None:
                    d["layers"] = [_layer(l) for l in c.assembly.layers]
                elif c.window is not None:
                    w = c.window
                    d.update(glazing=w.glazing.name, frame=w.frame.name, U_g=w.glazing.U_g,
                             U_f=w.frame.U_f, g=w.glazing.g)
                out[key] = d
            out[key]["area"] += e.area
    order = ["wand", "dach", "boden", "fenster", "tuer"]
    res = sorted(out.values(), key=lambda d: (order.index(d["group"]), -d["area"]))
    for d in res:
        d["area"] = round(d["area"], 2)
    return res


def save_house(building, path, label=None, climate=None):
    """Write `house_data` as a JSON file for "Eigenes Haus laden" on the Hausregler page."""
    d = house_data(building, label, climate)
    d["format"] = "homesweethome-hausregler-1"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    return d
