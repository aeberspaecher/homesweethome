"""Heat pumps from files: the units shipped with the package and your own.

A unit is described by a short YAML (or JSON) file with values from its
datasheet or planning manual::

    name: Meine Wärmepumpe 10
    source: air                 # air (default) or ground
    reference:                  # where the numbers come from
      title: Planungsanleitung, 11/2024, S. 47
      url: https://...
    supply_max: 70              # degC, or by source temperature: {-20: 55, -10: 70}
    source_min: -20             # degC
    cop:                        # supply temperature: {source temperature: COP}
      35: {-7: 3.2, 2: 4.5, 7: 5.3}
      55: {-7: 2.1, 7: 3.0}
    capacity_kW:                # largest heating capacity, same layout
      35: {-7: 9.7, 2: 11.0, 7: 12.0}
    min_capacity_kW:            # smallest capacity, optional
      35: {-7: 2.3, 7: 2.6}

For a ground source heat pump the source temperature is that of the brine
(B0/W35: 0), and `theta_ground` is the brine temperature in operation. A few
rating points of DIN EN 14511 are enough; what is missing is assumed and
listed in `HeatPump.assumptions`. See `homesweethome.hvac.performance_map`
for the interpolation.

Values of products are single measured values quoted with their source; they do
not replace the documents of the manufacturer.
"""

from ..constants import HP_MIN_MODULATION
from .heat_pump import HeatPump
from .performance_map import TableMap, cop_carnot

KEYS = {"name", "source", "reference", "refrigerant", "note", "theta_ground", "supply_max", "source_min",
        "cop", "capacity_kW", "min_capacity_kW"}


def _table(data, key, low, high):
    """{supply: {source: value}} with numbers as keys, checked against a plausible range."""
    raw = data.get(key)
    if raw is None:
        return {}
    if not isinstance(raw, dict) or not all(isinstance(r, dict) for r in raw.values()):
        raise ValueError(f"{key}: erwartet wird je Vorlauftemperatur eine Zeile wie 35: {{-7: 3.2, 7: 5.3}}.")
    try:
        out = {float(tv): {float(t): float(v) for t, v in row.items() if v is not None} for tv, row in raw.items()}
    except (TypeError, ValueError):
        raise ValueError(f"{key}: Temperaturen und Werte müssen Zahlen sein (Dezimalpunkt statt Komma).") from None
    for tv, row in out.items():
        if not 20 <= tv <= 90:
            raise ValueError(f"{key}: {tv:g} °C ist keine Vorlauftemperatur. Außen steht der Vorlauf, innen die Quelle.")
        for t, v in row.items():
            if not -40 <= t <= 45:
                raise ValueError(f"{key}, Vorlauf {tv:g} °C: {t:g} °C ist keine Quellentemperatur.")
            if not low < v < high:
                raise ValueError(f"{key} bei {t:g} °C und Vorlauf {tv:g} °C: {v:g} ist nicht plausibel.")
    return {tv: row for tv, row in out.items() if row}


def from_dict(data):
    """A `HeatPump` from the description in the module docstring.

    Raises
    ------
    ValueError
        With a German message for the person who wrote the file.

    Examples
    --------
    >>> wp = from_dict({"name": "Test", "supply_max": 65, "cop": {35: {-7: 2.9, 7: 4.9}},
    ...                 "capacity_kW": {35: {-7: 7.0}}})
    >>> float(wp.capacity(-7.0)), len(wp.assumptions)
    (7000.0, 3)
    """
    if not isinstance(data, dict):
        raise ValueError("Die Datei beschreibt keine Wärmepumpe.")
    if unknown := set(data) - KEYS:
        raise ValueError(f"Unbekannte Angabe: {', '.join(sorted(map(str, unknown)))}.")
    source = data.get("source", "air")
    if source not in ("air", "ground"):
        raise ValueError("source muss air (Luft) oder ground (Sole) sein.")
    cop = _table(data, "cop", 1.0, 15.0)
    cap = _table(data, "capacity_kW", 0.0, 200.0)
    low = _table(data, "min_capacity_kW", 0.0, 200.0)
    if not cop or not cap:
        raise ValueError("Es fehlen Werte unter cop oder capacity_kW.")
    for tv, row in cop.items():
        for t, v in row.items():
            if v > 0.8*float(cop_carnot(tv, t)):
                raise ValueError(f"cop bei {t:g} °C und Vorlauf {tv:g} °C: {v:g} liegt zu nah an der Grenze von Carnot.")
    try:
        limit = data["supply_max"]
        limit = {float(k): float(v) for k, v in limit.items()} if isinstance(limit, dict) else float(limit)
        source_min = float(data.get("source_min", -20.0 if source == "air" else -10.0))
        ground = float(data.get("theta_ground", 0.0))
    except KeyError:
        raise ValueError("Es fehlt supply_max, die höchste Vorlauftemperatur.") from None
    except (TypeError, ValueError):
        raise ValueError("supply_max, source_min und theta_ground müssen Zahlen sein.") from None

    assumed = []
    if not low:
        assumed.append(f"kleinste Leistung: {100*HP_MIN_MODULATION:.0f} % der größten")
    if max(cop) < 55:
        assumed.append(f"COP über {max(cop):g} °C Vorlauf aus dem Gütegrad bei {max(cop):g} °C")
    if max(cap) < 55:
        assumed.append(f"Leistung über {max(cap):g} °C Vorlauf wie bei {max(cap):g} °C")
    watt = lambda table: {tv: {t: 1000.0*v for t, v in row.items()} for tv, row in table.items()}
    table = TableMap(cop, watt(cap), watt(low), limit, source_min)
    return HeatPump(name=str(data.get("name", "Wärmepumpe")), performance=table, source=source, theta_ground=ground,
                    theta_source_min=source_min, reference=data.get("reference") or {}, assumptions=tuple(assumed))


def load_heat_pump(path):
    """Read a heat pump from a YAML or JSON file (needs PyYAML)."""
    import yaml
    with open(path, encoding="utf-8") as f:
        return from_dict(yaml.safe_load(f))


def _folder():
    from importlib import resources
    return resources.files("homesweethome") / "data" / "heat_pumps"


def heat_pump_names():
    """Names of the units shipped with the package, for `example_heat_pump`."""
    return sorted(p.name[:-5] for p in _folder().iterdir() if p.name.endswith(".yaml"))


def example_heat_pump(name):
    """One of the units shipped with the package."""
    from importlib import resources
    if name not in heat_pump_names():
        raise ValueError(f"Unknown heat pump {name!r}; there are {', '.join(heat_pump_names())}.")
    with resources.as_file(_folder() / f"{name}.yaml") as p:
        return load_heat_pump(p)
