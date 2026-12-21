"""Export a building for the Hausregler page of the documentation.

The Hausregler (``docs/_extra/hausregler/``) is a simplified model that runs
in the browser: one heat transfer coefficient per component group (walls,
roof, windows, floor, door) and the ventilation from the heat load
calculation of `homesweethome.heatload` (DIN EN 12831-1, with b_u, ground
and thermal bridge surcharge), a daily balance over the synthetic test
reference year with the sun through the windows, and the heating energy of
the hourly simulation (`homesweethome.simulation`) as the reference it is
calibrated against. Partitions are left out: their heat stays in the house.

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
        orientation), H_V (W/K), n (1/h) and Q_ref (kWh/a).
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
    }


def save_house(building, path, label=None, climate=None):
    """Write `house_data` as a JSON file for "Eigenes Haus laden" on the Hausregler page."""
    d = house_data(building, label, climate)
    d["format"] = "homesweethome-hausregler-1"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    return d
