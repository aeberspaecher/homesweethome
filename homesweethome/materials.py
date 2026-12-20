"""Building materials and the material database.

A `Material` carries the properties that the calculations need: thermal
conductivity lambda, density rho, specific heat capacity c and the water vapour
diffusion resistance factor mu as a range (dry and wet value, as the norms
give it). Membranes such as vapour barriers are described by a fixed
equivalent air layer thickness s_d instead, which does not scale with the
thickness of the layer.

The bundled table (`data/materials.csv`) holds typical design values in the
style of DIN 4108-4 and DIN EN ISO 10456. Own tables in the same CSV format
can be loaded with `load_csv` and merged with `MaterialDB.update`.

Examples
--------
>>> from homesweethome.materials import default_db
>>> db = default_db()
>>> db["mineralwolle_035"].lambda_
0.035
>>> db.search("holzfaser")  # doctest: +ELLIPSIS
[Material(key='holzfaser_040', ...), Material(key='holzfaser_038', ...)]
"""

import csv
import io
import math
import pathlib
from dataclasses import dataclass, replace

_DATA = pathlib.Path(__file__).resolve().parent / "data"


@dataclass(frozen=True)
class Material:
    """A homogeneous building material.

    Parameters
    ----------
    key : str
        Short identifier, unique within a database.
    name : str
        Human readable (German) name.
    lambda_ : float
        Thermal conductivity in W/(m K) (design value).
    rho : float
        Density in kg/m^3.
    c : float
        Specific heat capacity in J/(kg K).
    mu_min, mu_max : float
        Range of the water vapour diffusion resistance factor. ``inf`` for
        vapour tight materials (metals, glass).
    sd : float or None
        Fixed equivalent air layer thickness in m for membranes. If given, it
        replaces mu * d.
    category : str
        Group for listings ("Dämmstoffe", "Mauerwerk", ...).
    source : str
        Where the values come from.
    """

    key: str
    name: str
    lambda_: float
    rho: float = 0.0
    c: float = 0.0
    mu_min: float = math.inf
    mu_max: float = math.inf
    sd: float = None
    category: str = ""
    source: str = ""

    @property
    def mu(self):
        """Mean of the mu range (the value used unless a check asks for min or max)."""
        if math.isinf(self.mu_max):
            return math.inf
        return 0.5*(self.mu_min + self.mu_max)

    def mu_value(self, choice="mean"):
        """mu for the choice "min", "max" or "mean"."""
        if choice == "min":
            return self.mu_min
        if choice == "max":
            return self.mu_max
        if choice == "mean":
            return self.mu
        raise ValueError(f"unknown mu choice {choice!r}")

    @property
    def thermal_diffusivity(self):
        """Thermal diffusivity a = lambda/(rho c) in m^2/s."""
        return self.lambda_/(self.rho*self.c)

    @property
    def thermal_effusivity(self):
        """Thermal effusivity b = sqrt(lambda rho c) in J/(m^2 K s^0.5)."""
        return math.sqrt(self.lambda_*self.rho*self.c)

    def with_(self, **changes):
        """Copy of the material with some properties changed."""
        return replace(self, **changes)


def _float(text, default):
    text = text.strip()
    return float(text) if text else default


def load_csv(source):
    """Read materials from a CSV file (path, file object or string).

    Lines starting with ``#`` are comments. The columns are ``key, name,
    category, lambda, rho, c, mu_min, mu_max, sd, source``; empty mu means
    vapour tight, empty sd means no fixed s_d.
    """
    if isinstance(source, (str, pathlib.Path)) and pathlib.Path(source).exists():
        text = pathlib.Path(source).read_text(encoding="utf-8")
    elif hasattr(source, "read"):
        text = source.read()
    else:
        text = str(source)
    lines = [line for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    materials = []
    for row in csv.DictReader(io.StringIO("\n".join(lines))):
        materials.append(Material(
            key=row["key"].strip(),
            name=row["name"].strip(),
            category=row.get("category", "").strip(),
            lambda_=float(row["lambda"]),
            rho=_float(row.get("rho", ""), 0.0),
            c=_float(row.get("c", ""), 0.0),
            mu_min=_float(row.get("mu_min", ""), math.inf),
            mu_max=_float(row.get("mu_max", ""), math.inf),
            sd=_float(row.get("sd", ""), None),
            source=row.get("source", "").strip(),
        ))
    return materials


class MaterialDB:
    """A collection of materials, indexed by key.

    Supports ``db[key]``, ``key in db``, iteration, `search` by name and
    `by_category`.
    """

    def __init__(self, materials=()):
        self._materials = {}
        self.update(materials)

    def update(self, materials):
        """Add materials; a material with an existing key replaces the old one."""
        for material in materials:
            self._materials[material.key] = material

    def add(self, material):
        """Add one material and return it."""
        self._materials[material.key] = material
        return material

    def __getitem__(self, key):
        try:
            return self._materials[key]
        except KeyError:
            close = self.search(key)
            hint = f"; did you mean {', '.join(m.key for m in close[:5])}?" if close else ""
            raise KeyError(f"no material {key!r}{hint}") from None

    def __contains__(self, key):
        return key in self._materials

    def __iter__(self):
        return iter(self._materials.values())

    def __len__(self):
        return len(self._materials)

    def keys(self):
        """The keys of all materials."""
        return list(self._materials)

    def search(self, text):
        """Materials whose key, name or category contains text (case ignored)."""
        text = text.lower()
        return [m for m in self if text in m.key.lower() or text in m.name.lower()
                or text in m.category.lower()]

    def by_category(self):
        """Dictionary category -> list of materials."""
        groups = {}
        for m in self:
            groups.setdefault(m.category, []).append(m)
        return groups


def default_db():
    """The bundled material database (a new copy on every call)."""
    return MaterialDB(load_csv(_DATA / "materials.csv"))
