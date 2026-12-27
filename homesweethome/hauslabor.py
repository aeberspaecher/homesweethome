"""Export a building for the Hauslabor page of the documentation.

The Hauslabor (``docs/_extra/hauslabor/``) is a simplified model that runs
in the browser: one heat transfer coefficient per component group (walls,
roof, windows, floor, door) and the ventilation from the heat load
calculation of `homesweethome.heatload` (DIN EN 12831-1, with b_u, ground
and thermal bridge surcharge), a daily balance over one of three synthetic
standard years (`homesweethome.climate.standard_year`: kalt, mittel, warm)
with the sun through the windows, and the heating energy of the hourly
simulation (`homesweethome.simulation`) in the same year as the reference it
is calibrated against. `year_results` condenses that simulation to days for
the page's year chart (heating per day, room temperatures, overheating). Partitions are left out: their heat stays in the house.

For the page's picture of the house, `house_data` also exports the
floor plans of `homesweethome.plotting.floor_geometry` (to scale where the
rooms have outlines, else schematic) with the heat load of
every room, and the layers of every envelope construction (material, thickness,
lambda and drawing colour of `homesweethome.plotting`), inside to outside.

`house_data` gives that description as a dict; `save_house` writes it as a
JSON file that the page loads with "Gebäudedatei öffnen". Nothing leaves the
user's computer: the page reads the file locally.

Examples
--------
>>> from homesweethome.building import example
>>> d = house_data(example(), simulate_reference=False)
>>> sorted(d["groups"])
['boden', 'dach', 'fenster', 'tuer', 'wand']
"""

import json

import numpy as np

from .climate import STANDARD_YEARS, standard_year
from .constants import B_U_EMPTY_NEIGHBOUR, DRYING_RESERVE_MIN, OVERHEATING_LIMIT, THETA_SUMMER
from .constants import RHO_CP_AIR
from .heatload import heat_load, unheated_temperatures
from .simulation import simulate
from .tight_roof import tight_layer

#: Component group of each construction name used in the example buildings.
GROUPS = {"aussenwand": "wand", "aussenwand_strasse": "wand", "aussenwand_hof": "wand", "aussenwand_dg": "wand", "kniestock": "wand", "giebelwand": "wand",
          "oberste_decke": "dach", "dachschraege": "dach", "kehlbalkendecke": "dach", "dach": "dach",
          "flachdach": "dach", "bodenplatte": "boden", "kellerdecke": "boden", "boden": "boden",
          "fenster": "fenster", "dachfenster": "fenster", "tuer": "tuer",
          "anbau_wand": "wand", "anbau_fenster": "fenster", "anbau_flachdach": "dach",
          "anbau_decke": "dach", "anbau_boden": "boden"}
#: Display names of the construction names used in the example buildings.
LABELS = {"aussenwand": "Außenwand", "aussenwand_strasse": "Straßenfassade", "aussenwand_hof": "Hofwand",
          "trennwand_nachbar": "Trennwand zum Nachbarhaus",
          "aussenwand_dg": "Außenwand im Dachgeschoss", "kniestock": "Kniestock",
          "giebelwand": "Giebelwand", "oberste_decke": "Oberste Geschossdecke", "dachschraege": "Dachschräge",
          "kehlbalkendecke": "Kehlbalkendecke", "dach": "Dach", "flachdach": "Flachdach",
          "bodenplatte": "Bodenplatte", "kellerdecke": "Kellerdecke", "geschossdecke": "Geschossdecke", "boden": "Boden", "fenster": "Fenster",
          "dachfenster": "Dachfenster", "tuer": "Haustür", "anbau_wand": "Außenwand Anbau",
          "anbau_fenster": "Fenster Anbau", "anbau_flachdach": "Dach Anbau",
          "anbau_decke": "Oberste Decke Anbau", "anbau_boden": "Boden Anbau"}
AZIMUTH = {"S": 180, "E": 90, "W": 270, "N": 0}


def _group(construction):
    return GROUPS.get(construction.base or construction.name, GROUPS.get(construction.name))


def house_data(building, label=None, climate=None, simulate_reference=True):
    """Description of a building for the Hauslabor page.

    Parameters
    ----------
    building : homesweethome.building.Building
    label : str, optional
        Name shown on the page; default the building's name.
    climate : homesweethome.climate.ClimateData, optional
        Climate of the reference simulation Q_ref; default the standard year
        "mittel" (`climate.standard_year`), which the page uses too.
    simulate_reference : bool
        Run the hourly simulation in the three standard years "kalt",
        "mittel" and "warm" (`year_results`, a few seconds). Without it,
        Q_ref and years are None and the page uses its own daily balance
        uncalibrated.

    Returns
    -------
    dict
        label, area, volume, theta_e, phi_HL, n50, year (of construction, or None), groups (area, mean U and
        heat transfer coefficient H in W/K per group), windows (area per
        orientation), H_V (W/K), neighbour (party walls, see `_neighbour`), n (1/h), Q_ref (kWh/a), years (`year_results`
        per standard year), floors (plan per floor, see `floor_plans`),
        model3d (faces in space for the 3D view, see `model3d.building_3d`), heating3d (the heating
        circuits in it or None, see `heating3d.heating_3d`),
        constructions (see `constructions`), heatload (the room-by-room
        calculation, see `heat_load_details`), heating (see
        `heating_data`) and measures (renovation measures to offer, see
        `homesweethome.planning.default_measures`).
    """
    from .heating3d import heating_3d
    from .model3d import building_3d
    from .planning import default_measures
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
    q_ref = years = None
    if simulate_reference:
        years = {k: year_results(b, standard_year(k), STANDARD_YEARS[k]["region"]) for k in STANDARD_YEARS}
        q_ref = round(float(simulate(b, climate).Q_h)) if climate is not None else years["mittel"]["Q"]
    return {
        "label": label or getattr(b, "name", None) or "Eigenes Haus",
        "area": b.heated_area,
        "volume": b.heated_volume,
        "theta_e": b.location.theta_e,
        "phi_HL": hl.phi_HL,
        "n50": b.n50,
        "year": b.year,
        "groups": {g: {"area": round(v["area"], 2), "U": round(v["UA"]/v["area"], 3) if v["area"] else 0.0,
                       "H": round(float(v["H"]), 2)} for g, v in groups.items()},
        "windows": {k: round(v, 2) for k, v in windows.items()},
        "H_V": round(H_V, 2),
        "neighbour": _neighbour(b),
        "n": round(H_V/(RHO_CP_AIR/3600*b.heated_volume), 3),
        "Q_ref": q_ref,
        "years": years,
        "floors": floor_plans(b, hl),
        "model3d": building_3d(b),
        "heating3d": heating_3d(b, hl),
        "constructions": constructions(b),
        "heatload": heat_load_details(b, hl),
        "heating": heating_data(b, hl),
        "measures": default_measures(b),
    }


def _neighbour(building):
    """Party walls: sides (H = U A in W/K per compass side), b_u of the file (area mean) and b_empty
    (`constants.B_U_EMPTY_NEIGHBOUR`), or None. The page adds the loss to empty houses next door."""
    walls = [e for r in building.rooms if r.heated for e in r.elements if e.to == "neighbour"]
    if not walls:
        return None
    sides = {}
    for e in walls:
        sides[e.orientation or ""] = sides.get(e.orientation or "", 0.0) + e.U*e.area
    H = sum(sides.values())
    return {"sides": {k: round(v, 2) for k, v in sides.items()},
            "b_u": round(sum(e.U*e.area*e.b_u for e in walls)/H, 3), "b_empty": B_U_EMPTY_NEIGHBOUR}


def heating_data(building, hl=None):
    """Emitters and heating circuits of a building with the hydraulic balancing.

    Parameters
    ----------
    building : homesweethome.building.Building
    hl : homesweethome.heatload.HeatLoad, optional
        Heat load result; computed if not given.

    Returns
    -------
    dict or None
        None if no room has emitters. rooms: name, theta (degC), phi (heat load
        in W), fixed (output in W of its emitters on mixed circuits) and
        emitters (name, label, phi_n in W, n, mixed). circuits: name, theta_v,
        theta_r, mixed, head (m), flow (m^3/h) and rows in the order of the
        strands (emitter, strand, theta_r, flow in l/h, dp_valve in Pa, kv,
        short, onepipe, share of the water on a one-pipe ring, else 0); empty without circuits or if `system.circuit_problems` finds any. levels: the
        storeys from bottom to top; generator: the storey of the heat generator, "" if unknown.
    """
    from .hvac.placement import floor_levels
    from .hvac.system import balance, circuit_problems, split_by_circuit
    if not any(r.emitters for r in building.rooms):
        return None
    hl = hl or heat_load(building)
    phi = {r.name: float(r.phi_HL) for r in hl.rooms}
    rooms = []
    for r in building.rooms:
        if not (r.emitters and r.name in phi):
            continue
        direct, fixed = split_by_circuit(building, r)
        rooms.append({"name": r.name, "theta": r.theta, "phi": round(phi[r.name]), "fixed": round(fixed),
                      "emitters": [{"name": e.name, "label": e.description, "phi_n": round(e.phi_n),
                                    "n": round(e.n, 3), "mixed": all(e is not d for d in direct)}
                                   for e in r.emitters]})
    circuits = []
    if building.heating is not None and not circuit_problems(building):
        b = balance(building, hl)
        ring = {t.emitter: t.onepipe for c in building.heating.circuits for s in c.strands if s.ring for t in s.taps}
        for c in building.heating.circuits:
            circuits.append({
                "name": c.name, "theta_v": c.theta_v, "theta_r": c.theta_r, "mixed": c.mixed,
                "head": round(float(b.head[c.name]), 2), "flow": round(float(b.flow[c.name]), 3),
                "rows": [{"emitter": r.emitter.name, "strand": r.strand, "theta_r": round(float(r.theta_r), 1),
                          "flow": round(1000*float(r.flow)), "dp_valve": round(float(r.dp_valve)),
                          "kv": round(float(r.kv), 3), "short": bool(r.short), "onepipe": r.onepipe,
                          "share": ring.get(r.emitter.name, 0)}
                         for r in b.rows if r.circuit == c.name]})
    return {"rooms": rooms, "circuits": circuits, "levels": list(floor_levels(building)),
            "generator": building.heating.generator if building.heating is not None else ""}


def heat_load_details(building, hl=None):
    """The room-by-room heat load of DIN EN 12831-1 with everything the page
    needs to recompute it for other room temperatures.

    Every heat flow is linear in the room temperatures: an element carries
    H (theta_i - theta_ref) with theta_ref the design outside temperature
    ("e"), the annual mean outside temperature ("me", ground) or a
    neighbour room; the ventilation 0.34 Wh/(m^3 K) max(V_inf, V_min)
    (theta_i - theta_e); the building load counts half the infiltration.

    Parameters
    ----------
    building : homesweethome.building.Building
    hl : homesweethome.heatload.HeatLoad, optional

    Returns
    -------
    dict
        theta_e, theta_me, n50, delta_U_tb, rho_cp (0.34 Wh/(m^3 K)),
        phi_HL, phi_T, phi_V (building, W) and rooms: name, floor, use,
        heated, theta (design temperature, degC), theta_norm (the default
        for its use), area, volume, n_min, openings (windows and doors to the
        outside), e (shielding coefficient), V_inf, V_min (m^3/h), phi_RH, and
        elements (name, construction, to, A, U, H in W/K, ref). Unheated rooms
        are listed with their temperature (from the heat balance of
        `heatload.unheated_temperatures` unless the file gives it) and no elements.
    """
    from .constants import THETA_INT
    hl = hl or heat_load(building)
    loads = {r.name: r for r in hl.rooms}
    theta_u = unheated_temperatures(building)
    rooms = []
    for r in building.rooms:
        d = {"name": r.name, "floor": r.floor, "use": r.use, "heated": bool(r.heated),
             "theta": round(theta_u.get(r.name, r.theta), 2), "theta_norm": THETA_INT.get(r.use, 20.0),
             "area": round(r.area, 3), "volume": round(r.volume, 3), "n_min": r.n_min,
             "openings": r.exposed_openings()}
        L = loads.get(r.name)
        if L is not None:
            d.update(V_inf=round(L.V_inf, 3), V_min=round(L.V_min, 3), phi_RH=round(L.phi_RH, 2),
                     elements=[{"name": n, "construction": c, "to": to, "A": round(A, 3),
                                "U": round(U, 4), "H": round(H, 4), "ref": ref}
                               for n, c, to, A, U, H, ref in L.coefficients])
        rooms.append(d)
    return {"theta_e": hl.theta_e, "theta_me": building.location.theta_me, "n50": building.n50,
            "delta_U_tb": building.delta_U_tb, "rho_cp": RHO_CP_AIR/3600,
            "phi_HL": round(hl.phi_HL, 1), "phi_T": round(hl.phi_T, 1), "phi_V": round(hl.phi_V, 1),
            "rooms": rooms}


def year_results(building, climate, region="B"):
    """Hourly simulation of a building over one year, condensed to days.

    Parameters
    ----------
    building : homesweethome.building.Building
    climate : homesweethome.climate.ClimateData
        One year of hourly data (8760 hours).
    region : {"A", "B", "C"}
        Summer climate region of DIN 4108-2 for the overheating degree-hours.

    Returns
    -------
    dict
        Q (heating energy, kWh/a), peak (largest hourly heating power, W),
        monthly (kWh per month), heat_day (kWh per day), theta_e_min_day and
        theta_e_max_day (outside, degC), theta_op_max_day (highest operative
        temperature of the heated rooms, degC), theta_op_mean_day (area
        weighted mean over the heated rooms, degC),
        and overheating: the room with the most degree-hours above the limit
        of the region, its degree-hours (K h/a) and hours, the limit
        temperature and the admissible degree-hours of DIN 4108-2. The
        simulation keeps the heating set points and has no night ventilation
        or solar protection, so the degree-hours indicate, they prove nothing.
        comfort: the hours in the comfort field of air temperature and
        humidity (`comfort_hours`, area mean of the heated rooms).
    """
    r = simulate(building, climate)
    n = 365*24
    heated = np.array([room.heated for room in r.model.rooms])
    day = lambda a, f: f(np.asarray(a)[:n].reshape(365, 24), axis=1)
    top = r.theta_op[:n, heated]
    area = r.area[heated]
    oh = r.overheating(region)[heated]
    names = [nm for nm, h in zip(r.room_names, heated, strict=True) if h]
    worst = int(np.argmax(oh))
    rd = lambda a, k=1: [round(float(v), k) for v in a]
    return {
        "Q": round(float(r.Q_h)), "peak": round(r.peak_heating),
        "monthly": rd(r.monthly(r.phi_heat.sum(axis=1))/1000.0, 0),
        "heat_day": rd(day(r.phi_heat.sum(axis=1), np.sum)/1000.0),
        "theta_e_min_day": rd(day(r.theta_e, np.min)), "theta_e_max_day": rd(day(r.theta_e, np.max)),
        "theta_op_max_day": rd(day(top.max(axis=1), np.max)),
        "theta_op_mean_day": rd(day(top @ (area/area.sum()), np.mean)),
        "overheating": {"room": names[worst], "Kh": round(float(oh[worst])),
                        "hours": int(r.overheating_hours(region)[heated][worst]),
                        "theta_limit": THETA_SUMMER[region], "region": region,
                        "limit": OVERHEATING_LIMIT["wohnen"]},
        "comfort": comfort_hours(r.theta_air[:n, heated] @ (area/area.sum()), r.theta_e[:n],
                                 np.asarray(climate.phi_e)[:n]),
    }


#: Bins of the comfort histogram: air temperature (degC) and relative humidity.
COMFORT_THETA_BINS = np.arange(14.0, 30.01, 0.5)
COMFORT_RH_BINS = np.arange(0.10, 0.9001, 0.05)


def comfort_hours(theta_i, theta_e, rh_e, humidity_class=2):
    """Hours of a year in the comfort field of temperature and humidity.

    The indoor humidity follows from the outside air with the humidity
    class of DIN EN ISO 13788 (`comfort.indoor_humidity`, daily mean outside
    temperature), the class from `comfort.comfort_field`.

    Parameters
    ----------
    theta_i : array_like
        Room air temperature per hour (e.g. the area mean of the heated
        rooms), degC.
    theta_e, rh_e : array_like
        Outside temperature (degC) and relative humidity (fraction) per hour.
    humidity_class : int
        Humidity class of DIN EN ISO 13788 (2: dwellings, normal occupancy).

    Returns
    -------
    dict
        theta_bins, rh_bins (bin edges), hist (hours per bin, list of rows
        by temperature), share and share_heating (fraction of all hours and
        of the hours with a daily mean outside temperature below 15 degC in
        "behaglich", "noch behaglich", "unbehaglich"), rh_mean_heating
        (mean indoor humidity in those hours), humidity_class and field
        (the corners of `constants.COMFORT_FIELD`, for drawing).
    """
    from .comfort import comfort_field, indoor_humidity
    from .constants import COMFORT_FIELD
    theta_i, theta_e, rh_e = (np.asarray(a, dtype=float) for a in (theta_i, theta_e, rh_e))
    n = len(theta_i)//24*24
    te_day = np.repeat(theta_e[:n].reshape(-1, 24).mean(axis=1), 24)
    ti, rhe, te = theta_i[:n], rh_e[:n], theta_e[:n]
    rh = indoor_humidity(ti, te, rhe, humidity_class, theta_e_mean=te_day)
    zone = comfort_field(ti, rh)
    heating = te_day < 15.0
    share = lambda m: {z: round(float(np.mean(zone[m] == z)) if m.any() else 0.0, 4)
                       for z in ("behaglich", "noch behaglich", "unbehaglich")}
    hist, _, _ = np.histogram2d(np.clip(ti, COMFORT_THETA_BINS[0], COMFORT_THETA_BINS[-1] - 1e-9),
                                np.clip(rh, COMFORT_RH_BINS[0], COMFORT_RH_BINS[-1] - 1e-9),
                                bins=[COMFORT_THETA_BINS, COMFORT_RH_BINS])
    return {"theta_bins": [round(float(v), 2) for v in COMFORT_THETA_BINS],
            "rh_bins": [round(float(v), 3) for v in COMFORT_RH_BINS],
            "hist": hist.astype(int).tolist(),
            "share": share(np.ones(n, bool)), "share_heating": share(heating),
            "rh_mean_heating": round(float(rh[heating].mean()), 3) if heating.any() else None,
            "humidity_class": humidity_class,
            "field": {k: [list(c) for c in v] for k, v in COMFORT_FIELD.items()}}


def floor_plans(building, hl=None):
    """Floor plans with the heat load of every room.

    Parameters
    ----------
    building : homesweethome.building.Building
    hl : homesweethome.heatload.HeatLoad, optional
        Heat load result; computed if not given.

    Returns
    -------
    list of dict
        One entry per floor in order of appearance: name, width and height of
        the plan (m), scaled (True when drawn to scale from the room outlines,
        else schematic, see `plotting.floor_geometry`), side (the larger of
        width and height; for older pages), below (name, poly and label point of the rooms
        further down that this floor leaves uncovered, such as a lower
        extension) and rooms, each with name, area
        (m^2), theta (degC), heated, phi (heat load in W), poly (corners, m,
        y to the north), outer (per edge: outside wall), label (point for the
        text) and clear (free width there, m), marks (one segment x0, y0, x1,
        y1 per window), rect (bounding box x0, y0, x1, y1) and windows (side
        N/E/S/W and area in m^2 of every window to the outside).
    """
    from .plotting import _ORIENT_PARTS, floor_geometry, plan_frame, rooms_below
    hl = hl or heat_load(building)
    phi = {r.name: float(r.phi_T + r.phi_V + r.phi_RH) for r in hl.rooms}
    out = []
    theta_u = unheated_temperatures(building)
    frame, below = plan_frame(building.rooms), rooms_below(building)
    for fl in dict.fromkeys(r.floor for r in building.rooms):
        rooms = [r for r in building.rooms if r.floor == fl]
        g = floor_geometry(rooms, frame)
        entries = []
        for r in rooms:
            gr = g["rooms"][r.name]
            xs, ys = [p[0] for p in gr["poly"]], [p[1] for p in gr["poly"]]
            entries.append({
                "name": r.name, "area": r.area, "theta": round(theta_u.get(r.name, r.theta), 1), "heated": r.heated,
                "phi": round(phi.get(r.name, 0.0)),
                "poly": gr["poly"], "outer": gr["outer"], "label": gr["label"], "clear": gr["clear"],
                "marks": gr["windows"],
                "rect": [round(float(v), 3) for v in (min(xs), min(ys), max(xs), max(ys))],
                "windows": [{"side": _ORIENT_PARTS.get(e.orientation, "S")[:1], "area": round(e.area, 2)}
                            for e in r.elements
                            if e.to == "outside" and e.construction.kind == "window" and e.orientation],
            })
        out.append({"name": fl or "Geschoss", "width": round(g["width"], 3), "height": round(g["height"], 3),
                    "side": round(max(g["width"], g["height"]), 3), "scaled": g["scaled"],
                    "below": below.get(fl, []), "rooms": entries})
    return out


def _layer(layer, heat_flow="horizontal"):
    from .plotting import _colour
    parts = [] if layer.is_air else [
        {"key": m.key, "name": m.name, "share": round(f, 4),
         "lambda": round(layer.part_lambda(k, heat_flow), 4), "colour": _colour(m)}
        for k, (m, f) in enumerate(layer.parts)]
    d = {"name": layer.name, "d": round(layer.d, 4), "air": bool(layer.is_air), "parts": parts,
         "grid": layer.grid}
    if layer.is_air:
        d["R"] = round(float(layer.resistance(heat_flow)), 4)
    return d


def _cladding_name(layer):
    if layer.is_air:
        return "Lüftungsebene"
    if len(layer.parts) == 2 and layer.is_air_part(1):
        return f"Lattung {100*layer.frame_width:g}/{100*layer.d:g}, e = {100*layer.spacing:g} cm".replace(".", ",")
    return layer.name


def _spec_layers(layers, grids=False):
    """Layers as in the YAML file; grid is written when asked for or with two framed layers."""
    several = grids or sum(1 for l in layers if len(l.parts) == 2) > 1
    out = []
    for l in layers:
        if l.is_air:
            out.append({"d": l.d, "air": True})
        elif l.homogeneous:
            out.append([l.parts[0][0].key, l.d])
        elif len(l.parts) == 2 and l.frame_width and l.spacing:
            out.append({"d": l.d, "frame": l.parts[0][0].key, "infill": l.parts[1][0].key,
                        "frame_width": l.frame_width, "spacing": l.spacing,
                        **({"grid": l.grid} if several else {})})
        else:                         # other mixed layers: area-weighted as the main part
            out.append([max(l.parts, key=lambda p: p[1])[0].key, l.d])
    return out


def _spec(c):
    """The YAML spec of a construction (layers, window or U), for the page's editor."""
    if c.window is not None:
        from .windows import FRAMES, GLAZINGS
        w = c.window
        gl = next((k for k, v in GLAZINGS.items() if v == w.glazing), None)
        fr = next((k for k, v in FRAMES.items() if v == w.frame), None)
        spec = {"width": w.width, "height": w.height, "frame_width": w.frame_width,
                "psi_g": w.psi_g, "mullions": w.mullions}
        if gl and fr:
            spec.update(glazing=gl, frame=fr)
            return {"window": spec}
        return {"U": round(c.U, 3)}
    a = c.assembly
    if a is None:
        return {"U": round(c.U, 3), **({} if c.g is None else {"g": c.g})}
    spec = {"name": a.name, "heat_flow": a.heat_flow, "outside": a.outside, "layers": _spec_layers(a.layers)}
    if a.cladding:
        spec["cladding"] = _spec_layers(a.cladding, grids=True)
    return spec


def moisture_checks(assembly, kind="wall", detail=False):
    """Glaser method (DIN 4108-3) and mould check (DIN 4108-2) of an assembly.

    For an inhomogeneous assembly every section is checked (bay and rafter or
    stud), each as if it were alone; the result is that of the section with the
    largest area share, or of one that fails if that one passes. Assemblies on the
    ground and assemblies with a vapour-tight layer of infinite mu are left
    out (None): the Glaser climate does not apply to them.

    Parameters
    ----------
    assembly : homesweethome.assembly.Assembly
    kind : {"wall", "roof"}
    detail : bool
        Also return the curves of the Glaser diagram (x, s_d, theta, p,
        p_sat) and the layer boundaries.

    Returns
    -------
    dict or None
        glaser (condensation, mass and evaporation in kg/m^2, drying_days
        (None if it cannot dry), wood (`glaser.wood_moisture`), passed,
        summary, zones), reserve (drying reserve of a component with wood:
        reserve and minimum in kg/(m^2 a), passed; None without wood), with
        `detail` summer (`glaser.reverse_diffusion`: mass of one hot day in
        kg/m^2, zones and curves; left out for floors and next to unheated
        rooms) and mould (theta_si, f_rsi, theta_si_min, passed), section
        (label of the checked section), lining (`glaser.lining_check`, or
        None).
    """
    import math
    from .glaser import drying_reserve, glaser, is_wood, lining_check, mould_check, reverse_diffusion
    if assembly.outside == "ground":
        return None
    secs = assembly.sections()
    main = max(range(len(secs)), key=lambda i: secs[i][0])
    if any(math.isinf(v) for v in secs[main][2].sd_values()):
        return None
    n_sub = 12 if detail else 4
    results = {i: glaser(sec, kind=kind, n_sub=n_sub) for i, (_, _, sec) in enumerate(secs)
               if not any(math.isinf(v) for v in sec.sd_values())}
    failed = [i for i, res in results.items() if not res.check()["passed"]]
    worst = max(failed, key=lambda i: results[i].mass) if failed and main not in failed else main
    hom, g = secs[worst][2], results[worst]
    chk = g.check()
    reserve = None
    if len(hom.layers) > 1 and any(is_wood(mat) for l in assembly.layers for mat, _ in l.parts):
        # a ceiling below a cold attic is no roof
        low = DRYING_RESERVE_MIN["wall"] if assembly.outside == "unheated" else None
        d = drying_reserve(secs[main][2], kind=kind, minimum=low)
        reserve = {"reserve": round(d["reserve"], 4), "minimum": d["minimum"], "passed": d["passed"]}
    m = mould_check(assembly, section=None if assembly.homogeneous else main)
    out = {
        "section": secs[worst][1],
        "glaser": {"condensation": chk["condensation"], "mass": round(chk["mass"], 4),
                   "evaporation": round(chk["evaporation"], 4), "passed": bool(chk["passed"]),
                   "max_condensate": chk["max_condensate"],
                   "drying_days": round(chk["drying_days"], 1) if math.isfinite(chk["drying_days"]) else None,
                   "wood": [{**w, "rise": round(w["rise"], 4)} for w in g.wood], "summary": g.summary(),
                   "zones": [{"x_in": z.x_in, "x_out": z.x_out, "mass": z.mass} for z in g.zones]},
        "mould": {k: (bool(v) if k == "passed" else round(float(v), 3)) for k, v in m.items()},
        "lining": lining_check(assembly),
        "reserve": reserve,
    }
    if detail:
        out["glaser"].update(x=g.x, sd=g.sd, theta=g.theta, p=g.p, p_sat=g.p_sat, p_i=g.p_i, p_e=g.p_e,
                             x_bounds=g.x_bounds, sd_layers=g.sd_layers)
        if assembly.outside == "unheated" or assembly.heat_flow == "down":
            return out                    # no sun on it
        r = reverse_diffusion(hom, n_sub=12)
        out["summer"] = {"mass": r.mass, "zones": [{"x_in": z.x_in, "x_out": z.x_out, "mass": z.mass} for z in r.zones],
                         "x": r.x, "sd": r.sd, "p": r.p, "p_sat": r.p_sat, "p_i": r.p_i, "p_e": r.p_e,
                         "sd_layers": r.sd_layers, "x_bounds": r.x_bounds}
    return out


def constructions(building):
    """The envelope constructions of a building, by component group.

    Returns
    -------
    list of dict
        One entry per construction that borders outside, ground or an
        unheated space (partitions are left out): name, group (wand, dach,
        fenster, boden, tuer), label (display name), U (W/(m^2 K)), area (m^2), orientations
        (area to the outside per orientation, m^2) and either layers
        (inside to outside, each with name, thickness d in m, air, R of an
        air layer, grid and parts with material key, name, area share,
        lambda and drawing colour) with heat_flow, R_si, R_se and the Glaser
        kind (wall or roof), moisture (`moisture_checks`), for roofs tight (bool, `tight_roof.tight_layer`) and, if given,
        cladding (name and d of the layers outside the ventilated cavity,
        which do not count), or,
        for windows, glazing, frame, U_g, U_f and g. Plain U-values have
        neither. Every entry has protected, joist_ends and light_frame (as in the building file) and spec, the
        construction as in the YAML file.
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
                d = {"name": key, "label": LABELS.get(key, key.replace("_", " ").capitalize()), "group": g, "U": round(c.U, 3), "area": 0.0, "orientations": {},
                     "protected": c.protected, "joist_ends": c.joist_ends, "light_frame": c.light_frame}
                if c.assembly is not None:
                    a = c.assembly
                    d["layers"] = [_layer(l, a.heat_flow) for l in a.layers]
                    if a.cladding:
                        d["cladding"] = [{"name": _cladding_name(l), "d": round(l.d, 4)} for l in a.cladding]
                    d.update(heat_flow=a.heat_flow, R_si=a.R_si, R_se=a.R_se,
                             kind="roof" if g == "dach" else "wall")
                    d["moisture"] = moisture_checks(a, d["kind"])
                    if g == "dach":
                        d["tight"] = a.outside == "air" and tight_layer(a) is not None
                elif c.window is not None:
                    w = c.window
                    d.update(glazing=w.glazing.name, frame=w.frame.name, U_g=w.glazing.U_g,
                             U_f=w.frame.U_f, g=w.glazing.g)
                d["spec"] = _spec(c)
                out[key] = d
            out[key]["area"] += e.area
            if e.orientation and e.to == "outside":
                o = out[key]["orientations"]
                o[e.orientation] = round(o.get(e.orientation, 0.0) + e.area, 2)
    order = ["wand", "dach", "boden", "fenster", "tuer"]
    res = sorted(out.values(), key=lambda d: (order.index(d["group"]), -d["area"]))
    for d in res:
        d["area"] = round(d["area"], 2)
    return res


def corner_factors():
    """Temperature factor f_Rsi of an outside corner over the U-value of the wall.

    Brick walls, thin ones plastered and thicker ones insulated outside, with the 2D heat
    conduction of `details.outside_corner` (R_si = 0.25 m^2 K/W, DIN 4108-2). For
    solid walls the factor depends on little but U, so that the page can tell the
    corner temperature for every position of its slider.

    Returns
    -------
    list of [U, f_Rsi], rising U
    """
    from .assembly import Assembly, Layer
    from .building import Construction
    from .details import outside_corner
    from .materials import default_db
    from .planning import insulate
    db = default_db()
    out = []
    for d, U in ((0.365, 0.15), (0.365, 0.24), (0.365, 0.35), (0.365, 0.5), (0.365, 0.7), (0.365, 0.9), (0.365, 1.2),
                 (0.365, 9.0), (0.24, 9.0), (0.115, 9.0)):
        wall = Assembly([Layer(db["kalkputz"], 0.015), Layer(db["vollziegel"], d), Layer(db["kalkzementputz"], 0.02)])
        a = insulate(Construction("Wand", wall.U, assembly=wall), U).assembly
        out.append([round(float(a.U), 3), round(float(outside_corner(a, L=max(1.5, a.thickness + 1.0)).f_rsi), 3)])
    return out


def save_house(building, path, label=None, climate=None):
    """Write `house_data` as a JSON file for "Gebäudedatei öffnen" on the Hauslabor page."""
    d = house_data(building, label, climate)
    d["format"] = "homesweethome-hauslabor-1"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    return d
