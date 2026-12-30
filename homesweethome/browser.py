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
  temperature profile, Glaser method of DIN 4108-3, the mould check of
  DIN 4108-2 and time shift and damping of DIN EN ISO 13786.
* `catalogue` lists what the page offers in its editors: materials, glazings,
  frames and spacers, and the component types with default U-values.
* `quick_house` turns a dozen numbers into a building file.
* `tool` answers one of the planning questions of `homesweethome.planning`
  (renovation roadmap, summer, thermal bridges, spread of the heat load,
  consumption, heat pump, ventilation), of `homesweethome.thermal_response`
  (heat wave, cooling down and heating up), of `homesweethome.dhw` (hot water)
  of `homesweethome.heating_comparison`
  (gas, heat pump, hybrid, pellets, district heating) or of `homesweethome.heat_pump_design`
  (a heat pump with little work) for a building file,
  other ways to connect the radiators with `homesweethome.heating_topology` (experimental),
  a night setback of every heating circuit with `homesweethome.night_setback`,
  or evaluates the user's own measurements with `homesweethome.field_data`.
* `design_file` writes a design of the heat pump tool into the building file.
* `logger_columns` lists the columns of logger files with a guess of what they measure.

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
from functools import lru_cache

from .building import construction, from_dict
from .file_check import unknown_to_hauslabor
from .hauslabor import house_data, moisture_checks
from .tight_roof import tight_layer, tight_roof_check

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
        JSON of `house_data` with "format", "warnings" (`Building.check`, `unknown_to_hauslabor`) and
        "source" (the building file as JSON, for `tool`).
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
    d["warnings"] = b.check() + unknown_to_hauslabor(b)
    d["source"] = data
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
        sd), profile (x, theta of the section with the largest area share),
        moisture (`hauslabor.moisture_checks`) and dynamic
        (`thermal_response.component_day` with 15 to 65 degC on the outside of a roof, 15 to 45 degC
        otherwise; None for floors and components on the ground), and for roofs tight_roof (bool: tight
        outside of insulation and wood, see `tight_roof`). For windows U_w, U_g,
        U_f, g and the window area. On a bad spec, JSON with "error".
    """
    try:
        s = json.loads(spec) if isinstance(spec, str) else spec
        c = construction(s.get("name", "Aufbau"), s)
    except KeyError as err:
        return json.dumps({"error": f"Unbekannter Name {err}."}, ensure_ascii=False)
    except (ValueError, TypeError, ZeroDivisionError) as err:
        text = str(err)
        if "have different fractions" in text:
            text = ("Längs zueinander können nur Hölzer mit gleichem Holzanteil liegen."
                    " Bei anderer Breite oder anderem Abstand bitte „quer“ ankreuzen.")
        return json.dumps({"error": text}, ensure_ascii=False)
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
        dynamic=None,
    )
    if a.heat_flow == "up" and a.outside in ("air", "ventilated"):
        out["tight_roof"] = tight_layer(a) is not None
    if a.heat_flow != "down" and a.outside != "ground":
        from .thermal_response import component_day
        hot_roof = a.heat_flow == "up" and a.outside != "unheated"
        out["dynamic"] = component_day(a, outside=(15.0, 65.0 if hot_roof else 45.0))
    return json.dumps(_clean(out), ensure_ascii=False)


def tight_roof(spec, params="{}"):
    """The rules for a timber roof with a tight outer side (`tight_roof.tight_roof_check`).

    Parameters
    ----------
    spec : str
        JSON of a construction, as in `assembly_report`.
    params : str
        JSON of the keyword arguments of `tight_roof_check`; null for unknown answers.

    Returns
    -------
    str
        JSON of its result (null if the roof is not tight outside), or with "error".
    """
    try:
        a = construction("Dach", json.loads(spec)).assembly
        return json.dumps(_clean(tight_roof_check(a, **json.loads(params))), ensure_ascii=False)
    except (KeyError, ValueError, TypeError, AttributeError) as err:
        return json.dumps({"error": str(err)}, ensure_ascii=False)


def quick_house(params):
    """A building file (YAML) from a few numbers (JSON of `planning.quick_building`).

    Returns
    -------
    str
        JSON with "yaml", or with "error".
    """
    import yaml

    from .planning import quick_building
    try:
        d = quick_building(json.loads(params))
    except (KeyError, ValueError, TypeError) as err:
        text = str(err)
        if text.startswith("no default value for"):
            text = "Für diese Bauart nennt die Tabelle in diesem Baujahr keinen U-Wert. Bitte eine andere wählen."
        return json.dumps({"error": text}, ensure_ascii=False)
    return json.dumps({"yaml": yaml.safe_dump(d, allow_unicode=True, sort_keys=False)}, ensure_ascii=False)


def heating_form(text, form="null", generator="", action="read"):
    """The form for radiators and strands (`homesweethome.heating_form`).

    Parameters
    ----------
    text : str
        The building as YAML or JSON.
    form : str
        JSON of the filled form, for "write" and "reroute".
    generator : str
        Storey of the heat generator, for "suggest" and "reroute".
    action : {"read", "suggest", "reroute", "write"}

    Returns
    -------
    str
        JSON of the form, for "write" JSON with "yaml" (the new building file), or with "error".
    """
    from . import heating_form as hf
    try:
        data, f = _parse(text), json.loads(form)
        if not isinstance(data, dict) or "rooms" not in data:
            raise ValueError("Die Datei beschreibt kein Gebäude: es fehlt die Liste 'rooms'.")
        if action == "write":
            return json.dumps({"yaml": hf.to_yaml(hf.write_form(data, f))}, ensure_ascii=False)
        out = {"read": lambda: hf.read_form(data), "suggest": lambda: hf.suggest(data, generator or None),
               "reroute": lambda: hf.reroute(data, f, generator)}[action]()
        return json.dumps(_clean(out), ensure_ascii=False)
    except KeyError as err:
        return json.dumps({"error": f"Unbekannter Name {err}."}, ensure_ascii=False)
    except (ValueError, TypeError) as err:
        return json.dumps({"error": str(err)}, ensure_ascii=False)


@lru_cache(maxsize=4)
def _building(text):
    data = _parse(text)
    if not isinstance(data, dict) or "rooms" not in data:
        raise ValueError("Die Datei beschreibt kein Gebäude: es fehlt die Liste 'rooms'.")
    return from_dict(data)


@lru_cache(maxsize=2)
def _planner(text, params):
    from .planning import make_planner
    p = json.loads(params)
    return make_planner(_building(text), p.pop("measures"), **p)


@lru_cache(maxsize=2)
def _interior(text, params):
    """An interior insulation run; it keeps the years computed so far."""
    from .planning import interior_run
    p = json.loads(params)
    renovated = p.pop("renovated", None)
    return interior_run(_renovated(text, renovated)[0] if renovated else _building(text), **p)


@lru_cache(maxsize=2)
def _roof(text, params):
    """A tight roof over the years; it keeps the years computed so far."""
    from .planning import roof_run
    p = json.loads(params)
    renovated = p.pop("renovated", None)
    return roof_run(_renovated(text, renovated)[0] if renovated else _building(text), **p)


def _renovated(text, specs):
    """Building and radiators after the measures of `planning.make_measures`."""
    planner, _ = _planner(text, json.dumps({"measures": specs}, sort_keys=True))
    return planner.state_building(list(planner.measures))[:2]


def tool(name, text, params="{}"):
    """Answer a planning question for a building file.

    Parameters
    ----------
    name : str
        "summer", "cold_corners", "heat_load_range", "consumption_check",
        "heat_pump_check", "heat_pump_circuits", "heating_schematic" (needs
        matplotlib), "ventilation_check" or "small_levers" (functions of `homesweethome.planning`), "heat_week" or
        "cooling_down" (`homesweethome.thermal_response`), "comfort_year"
        (`homesweethome.comfort_map`), "cellar_year" (`homesweethome.cellar`),
        "compare_ventilation" (`homesweethome.room_ventilation`), "hot_water" (`homesweethome.dhw`), "compare_heating"
        (`homesweethome.heating_comparison`), "heat_pump_design"
        (`homesweethome.heat_pump_design`), "heating_topology" (`homesweethome.heating_topology`), "heat_pump_units"
        (`homesweethome.heat_pump_comparison`), "night_setback"
        (`homesweethome.night_setback`), "wall_from_data", "house_from_data" or
        "example_files" (`homesweethome.field_data`), or for the roadmap "plan_state" (evaluates one
        state, so that the page can show the progress), "plan" and "orders". For interior
        insulation "interior_year" (computes a "case" up to a "year") and then "interior", both
        with "run", the keywords of `planning.interior_run`. For a tight timber roof "roof_year"
        (computes one more year of a "case", tells the years so far, whether it is done and then its state) and then "roof", both
        with "run", the keywords of `planning.roof_run`.
    text : str
        The building as YAML or JSON.
    params : str
        JSON of the keywords of the function. For the questions
        "renovated" may give the specs of measures done before
        (`planning.make_measures`). For the roadmap: "planner" (keywords of
        `planning.make_planner`), "done" (names, for "plan_state"), "order"
        (for "plan") and "horizon" (years_between, horizon, scenario).

    Returns
    -------
    str
        JSON of the result, or with "error".
    """
    from . import cellar, comfort_map, dhw, field_data, heat_pump_comparison, heat_pump_design, heating_comparison, heating_topology, night_setback, planning, room_ventilation, thermal_response
    try:
        p = json.loads(params)
        if name in ("plan_state", "plan", "orders"):
            planner, notes = _planner(text, json.dumps(p["planner"], sort_keys=True))
            if name == "plan_state":
                planner.evaluate(p["done"])
                r = {"done": p["done"]}
            elif name == "plan":
                r = planning.plan_result(planner, p["order"], notes, **p.get("horizon", {}))
            else:
                r = planning.order_result(planner, **p.get("horizon", {}))
            return json.dumps(_clean(r), ensure_ascii=False)
        if name in ("interior_year", "interior"):
            run = _interior(text, json.dumps(p["run"], sort_keys=True))
            if name == "interior":
                return json.dumps(_clean(planning.interior_result(run)), ensure_ascii=False)
            while run.years[p["case"]] < p["year"]:
                run.advance(p["case"])
            return json.dumps({"years": run.years, "settled": bool(run.settled)})
        if name in ("roof_year", "roof"):
            run = _roof(text, json.dumps(p["run"], sort_keys=True))
            if name == "roof":
                return json.dumps(_clean(planning.roof_result(run)), ensure_ascii=False)
            case = run.runs[p["case"]]
            if not case.done:
                case.advance()
            return json.dumps({"years": case.years, "done": bool(case.done),
                               "state": run.state(p["case"]) if case.done else None})
        module = {**dict.fromkeys(("heat_week", "cooling_down"), thermal_response), "cellar_year": cellar,
                  "comfort_year": comfort_map, "compare_ventilation": room_ventilation, "hot_water": dhw,
                  "compare_heating": heating_comparison, "heat_pump_design": heat_pump_design,
                  "heating_topology": heating_topology,
                  "heat_pump_units": heat_pump_comparison, "night_setback": night_setback,
                  **dict.fromkeys(("wall_from_data", "house_from_data", "example_files"), field_data),
                  **dict.fromkeys(("summer", "cold_corners", "heat_load_range", "consumption_check", "heat_pump_check",
                                   "heat_pump_circuits", "heating_schematic", "ventilation_check", "small_levers"), planning)}.get(name)
        if module is None:
            raise ValueError(f"unknown tool {name!r}")
        b, renovated = _building(text), p.pop("renovated", None)
        if renovated and (name == "heat_pump_design" or name == "heating_topology" and p.get("theta")):   # they choose the radiators
            renovated = [m for m in renovated if m["key"] != "heizkoerper"]
        if renovated:
            b, radiators = _renovated(text, renovated)
            if name in ("heat_pump_check", "heat_pump_circuits", "heating_schematic", "heat_pump_units", "cooling_down", "compare_heating",
                        "night_setback", "heating_topology"):
                p["radiators"] = radiators
        return json.dumps(_clean(getattr(module, name)(b, **p)), ensure_ascii=False)
    except KeyError as err:
        return json.dumps({"error": f"Unbekannter Name {err}."}, ensure_ascii=False)
    except (ValueError, TypeError) as err:
        return json.dumps({"error": str(err)}, ensure_ascii=False)


def heat_pump_file(text):
    """Check the YAML file of an own heat pump (`homesweethome.hvac.devices`).

    Returns
    -------
    str
        JSON with name, power (kW at A2/W35), cold (kW at A-7/W55), supply_max (degC at 7 degC outside)
        and assumptions, or with "error".
    """
    from .hvac.devices import from_text
    try:
        hp = from_text(text)
        return json.dumps(_clean({"name": hp.name, "power": round(float(hp.capacity(2.0, 35.0))/1000, 1),
                                  "cold": round(float(hp.capacity(-7.0, 55.0))/1000, 1),
                                  "supply_max": float(hp.map.supply_max(hp.source_temperature(7.0))),
                                  "assumptions": list(hp.assumptions)}), ensure_ascii=False)
    except (ValueError, TypeError) as err:
        return json.dumps({"error": str(err)}, ensure_ascii=False)


def design_file(text, change):
    """The building file with a design of "heat_pump_design" or a proposal of "heating_topology" carried out
    (`heat_pump_design.apply_design`, `heating_topology.apply_topology`).

    Parameters
    ----------
    text : str
        The building as YAML or JSON.
    change : str
        JSON of the entry "change" of the design or proposal.

    Returns
    -------
    str
        JSON with "yaml", or with "error".
    """
    from .heat_pump_design import apply_design
    from .heating_form import to_yaml
    from .heating_topology import apply_topology
    try:
        change = json.loads(change)
        apply = apply_topology if "strands" in change else apply_design
        return json.dumps({"yaml": to_yaml(apply(_parse(text), change))}, ensure_ascii=False)
    except KeyError as err:
        return json.dumps({"error": f"Unbekannter Name {err}."}, ensure_ascii=False)
    except (ValueError, TypeError) as err:
        return json.dumps({"error": str(err)}, ensure_ascii=False)


def logger_columns(files):
    """Columns of logger files and what they probably measure (`field_data.describe_files`).

    Parameters
    ----------
    files : str
        JSON list of {"name", "text"}.

    Returns
    -------
    str
        JSON of the description, or with "error".
    """
    from .field_data import describe_files
    try:
        return json.dumps(_clean(describe_files(json.loads(files))), ensure_ascii=False)
    except ValueError as err:
        return json.dumps({"error": str(err)}, ensure_ascii=False)


def catalogue():
    """Materials, glazings, frames, spacers and component types for the editors of the page, as JSON."""
    from .assembly import AIR
    from .materials import default_db
    from .plotting import _colour
    from .typology import AGE_CLASSES, load_default_u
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
        "age_classes": [last for _, _, last in AGE_CLASSES],
        "components": [{"key": k, **v} for k, v in load_default_u().items()],
    }), ensure_ascii=False)
