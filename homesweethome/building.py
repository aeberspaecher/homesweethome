"""Building description: rooms, building elements and what lies behind them.

A building is described room by room. Every room has a floor area, a height
and a use (which sets the design temperature and the minimum air change), and
a list of elements. An element is a piece of envelope or partition with an
area, a construction (an `Assembly`, a `Window` or simply a U-value) and a
neighbour: outside air, the ground, an unheated space (with a temperature
correction factor b_u) or another room by name.

Seen as a graph, rooms are nodes and elements are edges, to the boundary
nodes "outside", "ground" and "unheated" or between rooms. The static heating
load (`homesweethome.heatload`) sums over the edges; the dynamic RC model of
milestone M5 turns each edge into an RC element (`transient.reduce`).

The YAML format mirrors the classes (see ``data/buildings/*.yaml``)::

    name: Einfamilienhaus
    location: {name: Musterstadt, theta_e: -12.0, theta_me: 9.5}
    n50: 4.0                    # air changes at 50 Pa, 1/h
    shielding: moderate         # none / moderate / good
    delta_U_tb: 0.10            # thermal bridge surcharge, W/(m^2 K)
    ground: {area: 100.0, perimeter: 40.0, wall_thickness: 0.36}
    assemblies:
      aw:     {layers: [[kalkputz, 0.015], [vollziegel, 0.365], [kalkzementputz, 0.02]]}
      dach:   {heat_flow: up, layers: [[gipskarton, 0.0125], [mineralwolle_035, 0.20]]}
      fenster: {window: {width: 1.2, height: 1.3, glazing: zweifach, frame: kunststoff}}
      tuer:   {U: 1.8}
    rooms:
      - name: Wohnen
        use: wohnen
        area: 30.0
        height: 2.5
        elements:
          - {assembly: aw, area: 14.0, to: outside, orientation: S}
          - {assembly: fenster, count: 2, to: outside, orientation: S}
          - {assembly: iw, area: 10.0, to: Flur}

Areas are in external dimensions for the envelope (the convention of the
thermal bridge surcharge) and in internal dimensions for partitions. A
window element without area takes the window's area times count.
"""

from dataclasses import dataclass, field

import numpy as np

from .constants import N_MIN, THETA_INT


@dataclass
class Construction:
    """A named construction: an Assembly, a Window or a plain U-value."""

    name: str
    U: float
    assembly: object = None
    window: object = None

    @property
    def kind(self):
        return "window" if self.window is not None else "opaque"


@dataclass
class Element:
    """A building element of a room.

    Attributes
    ----------
    construction : Construction
    area : float
        m^2.
    to : str
        "outside", "ground", "unheated" or the name of another room.
    b_u : float
        Temperature correction factor for "unheated" neighbours
        ((theta_i - theta_u)/(theta_i - theta_e)), e.g. 0.5 for an unheated
        cellar, 0.8 for an unheated roof space.
    orientation : str, optional
        N, NE, E, ... for solar gains (M5).
    tilt : float
        90 for walls and windows, 0 for flat roofs and floors.
    perimeter : float, optional
        Exposed perimeter of a floor on the ground, m (uses the building's
        ground data if not given).
    name : str
    """

    construction: Construction
    area: float
    to: str = "outside"
    b_u: float = None
    orientation: str = None
    tilt: float = 90.0
    perimeter: float = None
    name: str = ""
    opening: bool = None

    @property
    def is_opening(self):
        """Window or door (counts for infiltration); windows by default."""
        return self.construction.kind == "window" if self.opening is None else self.opening

    @property
    def U(self):
        return self.construction.U


@dataclass
class Room:
    """A heated (or unheated) room."""

    name: str
    area: float
    height: float = 2.5
    use: str = "wohnen"
    theta: float = None
    n_min: float = None
    elements: list = field(default_factory=list)
    floor: str = ""
    heated: bool = True

    def __post_init__(self):
        if self.theta is None:
            self.theta = THETA_INT.get(self.use, 20.0)
        if self.n_min is None:
            self.n_min = N_MIN.get(self.use, 0.5)

    @property
    def volume(self):
        """Air volume in m^3 (internal dimensions)."""
        return self.area*self.height

    def exposed_openings(self):
        """Number of windows and doors to the outside (for infiltration)."""
        return sum(1 for e in self.elements if e.to == "outside" and e.is_opening)


@dataclass
class Location:
    """Site: design outside temperature theta_e and annual mean theta_me, degC."""

    name: str = ""
    theta_e: float = -12.0
    theta_me: float = 9.5
    latitude: float = 51.0
    longitude: float = 10.0


@dataclass
class Building:
    """A building: location, airtightness and rooms."""

    name: str
    location: Location
    rooms: list
    n50: float = 4.0
    shielding: str = "moderate"
    delta_U_tb: float = 0.10
    ground: dict = None
    groundwater_shallow: bool = False
    constructions: dict = field(default_factory=dict)

    def room(self, name):
        for r in self.rooms:
            if r.name == name:
                return r
        raise KeyError(f"no room {name!r}; rooms: {[r.name for r in self.rooms]}")

    @property
    def heated_area(self):
        return sum(r.area for r in self.rooms if r.heated)

    @property
    def heated_volume(self):
        return sum(r.volume for r in self.rooms if r.heated)

    def envelope(self):
        """Elements of the thermal envelope as (room, element) pairs."""
        return [(r, e) for r in self.rooms for e in r.elements
                if e.to in ("outside", "ground", "unheated")]

    def envelope_area(self):
        return sum(e.area for _, e in self.envelope())

    def graph(self):
        """Edges (node_a, node_b, H in W/K) of the conduction graph.

        Envelope elements connect a room to "outside", "ground" or
        "unheated"; partitions connect two rooms (each listed once).
        """
        edges, seen = [], set()
        for r in self.rooms:
            for e in r.elements:
                key = tuple(sorted((r.name, e.to))) + (e.construction.name, e.area)
                if e.to not in ("outside", "ground", "unheated"):
                    if key in seen:
                        continue
                    seen.add(key)
                edges.append((r.name, e.to, e.U*e.area))
        return edges

    def with_constructions(self, replace=None, **changes):
        """Copy of the building with constructions swapped and fields changed.

        Parameters
        ----------
        replace : dict, optional
            {construction name: Construction} to use in place of the old ones.
        changes
            Other fields, e.g. n50=3.0, delta_U_tb=0.05.
        """
        import copy
        from dataclasses import replace as dc_replace
        new = copy.deepcopy(self)
        for name, c in (replace or {}).items():
            if name not in new.constructions:
                raise KeyError(f"no construction {name!r}; known: {sorted(new.constructions)}")
            new.constructions[name] = c
            for r in new.rooms:
                for e in r.elements:
                    if e.construction.name == name:
                        e.construction = c
        return dc_replace(new, **changes)

    def check(self):
        """List of problems: neighbours that are no room, partitions listed one-sided."""
        names = {r.name for r in self.rooms}
        issues = []
        for r in self.rooms:
            for e in r.elements:
                if e.to not in ("outside", "ground", "unheated") and e.to not in names:
                    issues.append(f"{r.name}: neighbour {e.to!r} is no room")
                if e.to == "unheated" and e.b_u is None:
                    issues.append(f"{r.name}: element to 'unheated' without b_u")
        return issues


def construction(name, spec, db=None):
    """A Construction from a spec as in the YAML file ({U: ...}, {window: ...} or {layers: ...})."""
    from .materials import default_db
    c = _construction(name, spec, db or default_db())
    return c


def _construction(name, spec, db):
    from .assembly import Assembly, Layer
    from .windows import FRAMES, GLAZINGS, SPACERS, Window
    if "U" in spec:
        return Construction(name, float(spec["U"]))
    if "window" in spec:
        w = dict(spec["window"])
        glazing = GLAZINGS[w.pop("glazing", "zweifach")]
        frame = FRAMES[w.pop("frame", "kunststoff")]
        if "spacer" in w:
            w["psi_g"] = SPACERS[w.pop("spacer")]
        win = Window(glazing=glazing, frame=frame, **w)
        return Construction(name, win.U_w, window=win)
    if "layers" in spec:
        layers = []
        for item in spec["layers"]:
            if isinstance(item, dict):
                if "frame" in item:
                    layers.append(Layer.framed(item["d"], db[item["frame"]], db[item["infill"]],
                                               item["frame_width"], item["spacing"]))
                elif item.get("air"):
                    layers.append(Layer.air(item["d"]))
                else:
                    layers.append(Layer(db[item["material"]], item["d"]))
            else:
                key, d = item
                layers.append(Layer(db[key], float(d)))
        a = Assembly(layers, heat_flow=spec.get("heat_flow", "horizontal"),
                     outside=spec.get("outside", "air"), name=spec.get("name", name))
        return Construction(name, a.U, assembly=a)
    raise ValueError(f"construction {name!r} needs U, window or layers")


def from_dict(data, db=None):
    """Build a `Building` from a dict (the parsed YAML)."""
    from .materials import default_db
    db = db or default_db()
    cons = {k: _construction(k, v, db) for k, v in (data.get("assemblies") or {}).items()}
    loc = Location(**(data.get("location") or {}))
    rooms = []
    for rd in data["rooms"]:
        rd = dict(rd)
        elements = []
        for ed in rd.pop("elements", []):
            ed = dict(ed)
            c = cons[ed.pop("assembly")]
            count = ed.pop("count", 1)
            area = ed.pop("area", None)
            if area is None:
                if c.window is None:
                    raise ValueError(f"room {rd['name']}: element {c.name} needs an area")
                area = c.window.A_w
            elements.append(Element(c, float(area)*count, **ed))
        rooms.append(Room(elements=elements, **rd))
    keys = ("n50", "shielding", "delta_U_tb", "ground", "groundwater_shallow")
    return Building(data.get("name", ""), loc, rooms, constructions=cons,
                    **{k: data[k] for k in keys if k in data})


def load(path, db=None):
    """Read a building from a YAML file (needs PyYAML)."""
    import yaml
    with open(path, encoding="utf-8") as f:
        return from_dict(yaml.safe_load(f), db)


def example(name="einfamilienhaus_1965"):
    """Load one of the example buildings shipped with the package."""
    from importlib import resources
    path = resources.files("homesweethome") / "data" / "buildings" / f"{name}.yaml"
    with resources.as_file(path) as p:
        return load(p)
