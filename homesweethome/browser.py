"""Entry points for the Hauslabor page, which runs this library in the browser.

The Hauslabor (``docs/_extra/hauslabor/``) loads the library with Pyodide,
the CPython interpreter compiled to WebAssembly, when a user opens a building
file or the assembly workshop. The page calls the functions here with plain
strings and gets JSON back, so that the JavaScript side needs no knowledge of
Python objects:

* `analyse` reads a building in the YAML or JSON format of
  `homesweethome.building.from_dict` and returns the description of
  `homesweethome.hauslabor.house_data` (heat load per DIN EN 12831-1 room by
  room, hourly simulation as calibration, floor plans, layers, condensation
  and mould checks) together with the problems `Building.check` finds.
* `assembly_report` evaluates one construction spec as in the YAML file
  (layers, window or U): U-value per DIN EN ISO 6946 with its error estimate,
  temperature profile, Glaser method of DIN 4108-3 and the mould check of
  DIN 4108-2.
* `catalogue` lists what the page offers in its editors: materials, glazings,
  frames and spacers.

Everything runs on the user's device; nothing is sent anywhere.

Examples
--------
>>> import json
>>> r = json.loads(assembly_report(json.dumps(
...     {"layers": [["kalkputz", 0.015], ["vollziegel", 0.38], ["kalkzementputz", 0.02]]})))
>>> round(r["U"], 2)
1.48
"""

import json
import math

from .building import construction, from_dict
from .hauslabor import house_data, moisture_checks

#: Format tag of the JSON that `analyse` returns (the same as `save_house`).
FORMAT = "homesweethome-hauslabor-1"


def _parse(text):
    """A dict from JSON or YAML text (JSON first: it needs no PyYAML)."""
    try:
        return json.loads(text)
    except ValueError:
        pass
    try:
        import yaml
    except ImportError as err:      # pragma: no cover - PyYAML is an extra
        raise ValueError("YAML needs PyYAML; give the building as JSON") from err
    return yaml.safe_load(text)


def _clean(x):
    """JSON-safe copy: numpy scalars to floats, inf and nan to None."""
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if hasattr(x, "tolist"):
        return _clean(x.tolist())
    if isinstance(x, float) and not math.isfinite(x):
        return None
    return x


def analyse(text, label=None, simulate=True):
    """Evaluate a building file for the Hauslabor.

    Parameters
    ----------
    text : str
        The building as YAML or JSON (format of `building.from_dict`).
    label : str, optional
        Name shown on the page; default the building's name.
    simulate : bool
        Run the hourly simulation for the calibration (a few seconds in the
        browser).

    Returns
    -------
    str
        JSON of `house_data` with "format" and "warnings" (`Building.check`).
        If the file cannot be read, JSON with "error" only.
    """
    try:
        data = _parse(text)
        if not isinstance(data, dict) or "rooms" not in data:
            raise ValueError("Die Datei beschreibt kein Gebäude: es fehlt die Liste 'rooms'.")
        b = from_dict(data)
        d = house_data(b, label, simulate_reference=simulate)
    except KeyError as err:
        return json.dumps({"error": f"Unbekannter Name {err}: Bauteil, Material oder Raum fehlt."},
                          ensure_ascii=False)
    except (ValueError, TypeError) as err:
        return json.dumps({"error": str(err)}, ensure_ascii=False)
    d["format"] = FORMAT
    d["warnings"] = b.check()
    return json.dumps(_clean(d), ensure_ascii=False)


def assembly_report(spec, kind=None, theta_i=20.0, theta_e=-5.0):
    """Evaluate one construction spec.

    Parameters
    ----------
    spec : str
        JSON of a construction as in the YAML file: {"layers": [...],
        "heat_flow": ..., "outside": ...}, {"window": {...}} or {"U": ...}.
    kind : {"wall", "roof"}, optional
        Kind for the evaporation period of the Glaser method; default roof
        for upward heat flow, wall otherwise.
    theta_i, theta_e : float
        Temperatures of the temperature profile, degC.

    Returns
    -------
    str
        JSON with U (W/(m^2 K)) and, for layered constructions, R_T, U_error,
        R_si, R_se, thickness, mass (kg/m^2), heat_capacity (kJ/(m^2 K)),
        sd (m), sections (fraction, label, U), layers (name, d, R or None,
        sd), profile (x, theta of the section with the largest area share)
        and moisture (`hauslabor.moisture_checks`). For windows U_w, U_g,
        U_f, g and the window area. On a bad spec, JSON with "error".
    """
    try:
        s = json.loads(spec) if isinstance(spec, str) else spec
        c = construction(s.get("name", "Aufbau"), s)
    except KeyError as err:
        return json.dumps({"error": f"Unbekannter Name {err}."}, ensure_ascii=False)
    except (ValueError, TypeError, ZeroDivisionError) as err:
        return json.dumps({"error": str(err)}, ensure_ascii=False)
    out = {"U": c.U}
    if c.window is not None:
        w = c.window
        out.update(U_g=w.glazing.U_g, U_f=w.frame.U_f, g=w.glazing.g, A_w=w.A_w,
                   glazing=w.glazing.name, frame=w.frame.name)
        return json.dumps(_clean(out), ensure_ascii=False)
    a = c.assembly
    if a is None:
        return json.dumps(_clean(out), ensure_ascii=False)
    kind = kind or ("roof" if a.heat_flow == "up" else "wall")
    secs = a.sections()
    main = max(range(len(secs)), key=lambda i: secs[i][0])
    hom = secs[main][2]
    R = hom.layer_resistances()
    sd = hom.sd_values()
    prof = a.temperature_profile(theta_i, theta_e, section=None if a.homogeneous else main)
    out.update(
        R_T=a.R_T, U_error=a.U_error, R_si=a.R_si, R_se=a.R_se, thickness=a.thickness,
        mass=a.mass, heat_capacity=a.heat_capacity/1000.0, sd=float(sum(sd)),
        sections=[{"fraction": f, "label": lab, "U": s_.U} for f, lab, s_ in secs],
        main_section=main,
        layers=[{"name": l.name, "d": l.d, "R": float(R[k]) if l.homogeneous or l.is_air else None,
                 "sd": float(sd[k])} for k, l in enumerate(a.layers)],
        profile={"x": prof.x, "theta": prof.theta, "theta_i": theta_i, "theta_e": theta_e},
        moisture=moisture_checks(a, kind, detail=True),
    )
    return json.dumps(_clean(out), ensure_ascii=False)


def catalogue():
    """Materials, glazings, frames and spacers for the editors of the page, as JSON."""
    from .assembly import AIR
    from .materials import default_db
    from .plotting import _colour
    from .windows import FRAMES, GLAZINGS, SPACERS
    mats = [{"key": m.key, "name": m.name, "category": m.category, "lambda": m.lambda_,
             "mu": m.mu, "sd": m.sd, "rho": m.rho, "colour": _colour(m), "source": m.source}
            for m in default_db()]
    # still air: as an infill between joists, or as [luft, d] an air layer
    mats.append({"key": AIR.key, "name": AIR.name, "category": AIR.category, "lambda": None,
                 "mu": 1.0, "sd": None, "rho": AIR.rho, "colour": _colour(AIR),
                 "source": "DIN EN ISO 6946 (Tabelle 8, Anhang D)"})
    return json.dumps(_clean({
        "materials": mats,
        "glazings": [{"key": k, "name": g.name, "U_g": g.U_g, "g": g.g} for k, g in GLAZINGS.items()],
        "frames": [{"key": k, "name": f.name, "U_f": f.U_f} for k, f in FRAMES.items()],
        "spacers": [{"key": k, "psi_g": v} for k, v in SPACERS.items()],
    }), ensure_ascii=False)
