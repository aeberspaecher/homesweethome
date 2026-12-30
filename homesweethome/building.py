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

The YAML format mirrors the classes (see ``data/buildings/*.yaml``; the German user
guide with all keys is ``docs/gebaeudedatei.md``)::

    name: Einfamilienhaus
    location: {name: Musterstadt, theta_e: -12.0, theta_me: 9.5}
    n50: 4.0                    # air changes at 50 Pa, 1/h
    shielding: moderate         # none / moderate / good
    delta_U_tb: 0.10            # thermal bridge surcharge, W/(m^2 K); 0.15 if solid floors pierce interior insulation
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

**Sloped roofs.** A room under a sloped roof lists the roof as an element
with its area along the slope, its pitch as ``tilt`` (degrees from the
horizontal) and its ``orientation``; the simulation uses both for the sun on
the roof and on roof windows. Two keys help with such rooms::

    rooms:
      - name: Kind DG
        area: 14.0              # floor area (counted fully here)
        height: 2.5             # clear height under the flat part
        volume: 28.0            # air volume, if less than area*height
        elements:
          - {assembly: schraege, area: 9.5, to: outside, orientation: S, tilt: 45}
          - {assembly: aussenwand, area: 4.0, to: outside, orientation: S}   # knee wall
          - {assembly: dachfenster, to: outside, orientation: S, tilt: 45}
          - {assembly: kehlbalkendecke, area: 5.0, to: unheated, b_u: 0.9, tilt: 0}

**Air between joists.** A framed layer without ``infill`` (or with ``infill:
luft``) has still air between the members, as in an open joist floor or under
a covering of fibre cement slates on rafters without insulation::

    - {d: 0.18, frame: nadelholz, frame_width: 0.08, spacing: 0.70}

The air counts as a small air void of DIN EN ISO 6946, annex D (see
`assembly.air_void_resistance`). A cavity that is open to the outside air
(roof slates or tiles on battens) is not still air: there the layers end at
the cavity and the assembly gets ``outside: ventilated``. The covering may be
listed under ``cladding``; the drawings show it, the calculation leaves it out.

**Battens under plasterboard.** Framed layers with the same frame width and
spacing are aligned, others cross. ``grid`` says so explicitly (same letter:
aligned, different letters: crossing; without it the first size is A), for example battens across rafters::

    dach:
      heat_flow: up
      outside: ventilated
      layers:
        - [gipskarton, 0.0125]
        - {d: 0.03, frame: nadelholz, frame_width: 0.05, spacing: 0.40, grid: B}
        - [dampfbremse_2, 0.0002]
        - {d: 0.20, frame: nadelholz, infill: mineralwolle_035, frame_width: 0.08, spacing: 0.70}
        - [holzfaser_040, 0.06]
      cladding:                   # drawn, not counted
        - {d: 0.03, frame: nadelholz, frame_width: 0.05, spacing: 0.70}
        - {d: 0.03, frame: nadelholz, frame_width: 0.05, spacing: 0.34, grid: B}
        - [dachziegel, 0.015]

``elevation`` is the height of the room centre above ground level in metres;
above 10 m (a flat in the fourth storey or higher) it raises the infiltration
of the heat load by the height factor of DIN EN 12831 (`heat_load`). Without
it the room counts as less than 10 m above ground.

**Terraced houses.** A party wall borders ``to: neighbour``. A heated neighbour (the
default) takes no heat; the wall still stores it in the simulation. ``b_u`` between 0
and 1 makes the neighbour colder, as for unheated spaces (`constants.B_U_EMPTY_NEIGHBOUR`
for an empty house)::

    - {assembly: trennwand_nachbar, area: 42.0, to: neighbour, orientation: S}

**Listed facades and timber joists.** An assembly may say ``protected: true`` (the outside must stay as it
is, so `planning.insulate` puts the insulation inside) and ``joist_ends: true`` (the ends of
timber joists lie in this wall). ``light_frame: true`` marks a timber panel wall (Holztafelbau): insulation
goes outside in place of the old cladding, and the Hauslabor warns of moisture and pollutants. The heat load uses none of them.

``volume`` replaces area times height in the ventilation loss and the air
capacity; `sloped_room_volume` computes it from knee wall height, pitch and
ceiling height. ``heat_flow`` on an element sets the direction of heat flow
for this element alone ("up", "down", "horizontal"), which fixes the surface
resistances by DIN EN ISO 6946. Without it, an assembly declared ``up`` or
``down`` counts as ``horizontal`` on elements tilted 60 degrees or more, as the
standard says (heat flow within 30 degrees of the horizontal), so one roof
build-up serves both the slope and a steep dormer cheek.

**Room outlines.** The calculation needs no geometry, so a room of any shape
(an L, a bay, slanted walls) is one room with its floor area and the areas of
its wall pieces. ``outline`` optionally gives the shape of the floor as a
polygon in m (internal dimensions, x to the east, y to the north, corners in
order, either sense)::

    rooms:
      - name: Wohnen
        outline: [[0, 0], [5, 0], [5, 4], [3, 4], [3, 6], [0, 6]]   # an L of 26 m^2
        elements: [...]

Without ``area`` the room takes the area of the outline (shoelace formula);
with both, `Building.check` reports a difference of more than 5 %. When every
room of a floor has an outline, the floor plans (`plotting.plot_floor_plans`,
the Hauslabor) are drawn to scale from them; otherwise schematically. All storeys
share one origin, so an extension that is lower than the house lies at the same place
on every plan. ``outline_share`` is the share of the outline that counts as floor
area (default 1), for a room that stands for a whole storey with its partitions
and stairs (`typology.quick_house` uses 0.85).

**Heating.** ``emitters`` in a room lists its radiators by type and size (or its
underfloor heating), and ``heating`` at the top level the heating circuits, each
with its strands and the order of the emitters along them::

    rooms:
      - name: Wohnen
        emitters: [{type: 22, height: 0.6, length: 1.4}]
    heating:
      circuits:
        - name: Heizkörper
          theta_v: 70
          theta_r: 55
          strands: [{emitters: [[Wohnen, 6.0], [Bad, 4.0]]}]      # name, pipe length in m

Both are optional and do not change the heat load; `homesweethome.hvac.system`
describes the keys and balances the system hydraulically.
"""

from dataclasses import dataclass, field

import numpy as np

from .constants import N_MIN, THETA_INT


@dataclass
class Construction:
    """A named construction: an Assembly, a Window or a plain U-value.

    `g` is the solar energy transmittance of the whole window (frame included)
    of a window given only by its U-value; it makes the construction a window.
    `protected` marks a facade that must not change outside (listed building),
    `joist_ends` a wall that holds the ends of timber joists, `light_frame` a timber panel wall.
    """

    name: str
    U: float
    assembly: object = None
    window: object = None
    base: str = None
    g: float = None
    protected: bool = False
    joist_ends: bool = False
    light_frame: bool = False

    @property
    def g_w(self):
        """Solar energy transmittance of the whole window, 0 for opaque constructions."""
        return self.window.g_w if self.window is not None else (self.g or 0.0)

    def oriented(self, heat_flow):
        """This construction with another direction of heat flow (layered ones only).

        The copy is named "name (heat_flow)" and remembers the original name in
        `base`, so that `Building.with_constructions` replaces both.
        """
        a = self.assembly
        if a is None or a.heat_flow == heat_flow:
            return self
        from dataclasses import replace
        b = replace(a, heat_flow=heat_flow)
        return replace(self, name=f"{self.base or self.name} ({heat_flow})", U=b.U, assembly=b,
                       base=self.base or self.name)

    @property
    def kind(self):
        """"window" for a transparent construction (window data or g), else "opaque"."""
        return "window" if self.window is not None or self.g is not None else "opaque"


@dataclass
class Element:
    """A building element of a room.

    Attributes
    ----------
    construction : Construction
    area : float
        m^2.
    to : str
        "outside", "ground", "unheated", "neighbour" (the house beyond a party wall) or the
        name of another room.
    b_u : float
        Temperature correction factor for "unheated" neighbours
        ((theta_i - theta_u)/(theta_i - theta_e)), e.g. 0.5 for an unheated
        cellar, 0.8 for an unheated roof space. For "neighbour" 0 (default) means heated
        like this house.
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

    def __post_init__(self):
        if self.to == "neighbour" and self.b_u is None:
            self.b_u = 0.0

    @property
    def is_opening(self):
        """Window or door (counts for infiltration); windows by default."""
        return self.construction.kind == "window" if self.opening is None else self.opening

    @property
    def U(self):
        """U-value of the element's construction, W/(m^2 K)."""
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
    air_volume: float = None
    outline: tuple = None
    emitters: list = field(default_factory=list)
    elevation: float = None
    outline_share: float = 1.0

    def __post_init__(self):
        #: True if the file gives theta; an unheated room without it gets its
        #: temperature from a heat balance in the heat load
        self.theta_given = self.theta is not None
        if self.theta is None:
            self.theta = THETA_INT.get(self.use, 20.0)
        if self.n_min is None:
            self.n_min = N_MIN.get(self.use, 0.5)

    @property
    def volume(self):
        """Air volume in m^3 (internal dimensions): `air_volume` if given (rooms
        under a sloped roof), else area times height."""
        return self.air_volume if self.air_volume is not None else self.area*self.height

    @property
    def outline_area(self):
        """Floor area in m^2 by `outline` and `outline_share` (None without outline)."""
        return None if self.outline is None else self.outline_share*abs(polygon_area(self.outline))

    def exposed_openings(self):
        """Number of windows and doors to the outside (for infiltration)."""
        return sum(1 for e in self.elements if e.to == "outside" and e.is_opening)


def polygon_area(points):
    """Signed area of a polygon by the shoelace formula, m^2 (positive when
    the corners run counter-clockwise).

    >>> polygon_area([(0, 0), (5, 0), (5, 4), (3, 4), (3, 6), (0, 6)])
    26.0
    """
    p = np.asarray(points, dtype=float)
    x, y = p[:, 0], p[:, 1]
    return float(0.5*(np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y)))


def _outline(name, points):
    try:
        pts = tuple((float(x), float(y)) for x, y in points)
    except (TypeError, ValueError):
        raise ValueError(f"room {name}: outline must be a list of [x, y] corners") from None
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]                       # closed by repeating the first corner
    if len(pts) < 3 or abs(polygon_area(pts)) < 1e-9:
        raise ValueError(f"room {name}: outline needs at least three corners and an area")
    return pts


def sloped_room_volume(length, depth, knee_height, pitch, ceiling_height=None):
    """Air volume of a room under a roof slope, m^3.

    The room runs `length` along the eaves and `depth` from the knee wall
    inwards; the ceiling rises from `knee_height` at the knee wall with the
    roof `pitch` (degrees) until it meets a flat ceiling at `ceiling_height`
    (none: the slope runs over the whole depth). Section area:
    depth*h_k + depth^2 tan(pitch)/2 without a flat part, else
    h*depth - (h - h_k)^2/(2 tan(pitch)).

    Examples
    --------
    >>> round(sloped_room_volume(4.0, 3.5, 1.0, 45.0, 2.5), 2)
    30.5
    """
    t = np.tan(np.radians(pitch))
    rise = knee_height + depth*t
    if ceiling_height is None or rise <= ceiling_height:
        section = depth*knee_height + depth*depth*t/2
    else:
        h = ceiling_height
        section = h*depth - (h - knee_height)**2/(2*t)
    return float(length*section)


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
    """A building: location, airtightness and rooms; `year` is the year of construction, if known."""

    name: str
    location: Location
    rooms: list
    n50: float = 4.0
    shielding: str = "moderate"
    delta_U_tb: float = 0.10
    ground: dict = None
    groundwater_shallow: bool = False
    constructions: dict = field(default_factory=dict)
    heating: object = None
    year: int = None
    file_issues: list = field(default_factory=list)     # `file_check.check_file`, if read from a file

    def room(self, name):
        """The room of that name; KeyError lists the rooms there are."""
        for r in self.rooms:
            if r.name == name:
                return r
        raise KeyError(f"no room {name!r}; rooms: {[r.name for r in self.rooms]}")

    @property
    def heated_area(self):
        """Floor area of the heated rooms, m^2."""
        return sum(r.area for r in self.rooms if r.heated)

    @property
    def heated_volume(self):
        """Air volume of the heated rooms, m^3."""
        return sum(r.volume for r in self.rooms if r.heated)

    def envelope(self):
        """Elements of the thermal envelope as (room, element) pairs, without party walls."""
        return [(r, e) for r in self.rooms for e in r.elements
                if e.to in ("outside", "ground", "unheated")]

    def envelope_area(self):
        """Area of the thermal envelope (outside, ground, unheated), m^2."""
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
                if e.to not in ("outside", "ground", "unheated", "neighbour"):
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
        new.swap_constructions(replace or {})
        return dc_replace(new, **changes)

    def swap_constructions(self, replace):
        """Swap constructions of this building in place, {name: Construction}."""
        for name, c in replace.items():
            if name not in self.constructions:
                raise KeyError(f"no construction {name!r}; known: {sorted(self.constructions)}")
            self.constructions[name] = c
            for r in self.rooms:
                for e in r.elements:
                    if e.construction.name == name:
                        e.construction = c
                    elif e.construction.base == name:
                        e.construction = c.oriented(e.construction.assembly.heat_flow)

    def check(self):
        """List of problems: neighbours that are no room, elements to "unheated"
        without b_u, areas that differ from the room's outline by more than 5 %,
        heated rooms without emitter (if others have some), emitters missing on the
        strands of the heating circuits or listed twice. For a building from a file also
        entries that were not read or look wrong (`homesweethome.file_check`)."""
        from .hvac.system import check_system
        names = {r.name for r in self.rooms}
        issues = []
        for r in self.rooms:
            for e in r.elements:
                if e.to not in ("outside", "ground", "unheated", "neighbour") and e.to not in names:
                    issues.append(f"{r.name}: neighbour {e.to!r} is no room")
                if e.to == "unheated" and e.b_u is None:
                    issues.append(f"{r.name}: element to 'unheated' without b_u")
            A_o = r.outline_area
            if A_o is not None and abs(A_o - r.area) > 0.05*r.area:
                issues.append(f"{r.name}: area {r.area:g} m^2 differs from its outline "
                              f"({A_o:.1f} m^2)")
        return self.file_issues + issues + check_system(self)


def construction(name, spec, db=None):
    """A Construction from a spec as in the YAML file ({U: ...}, {U: ..., g: ...} for a
    window, {window: ...} or {layers: ...})."""
    from .materials import default_db
    return _construction(name, spec, db or default_db())


def _layers(items, db):
    """Layers of a list as in the YAML file.

    Framed layers without ``grid`` are aligned when frame width and spacing
    agree and cross otherwise: the first size gets grid A, every further
    size the next letter that is not in use.
    """
    from .assembly import Layer
    used = {str(i["grid"]) for i in items if isinstance(i, dict) and i.get("grid")}
    free = iter(["A"] + [k for k in "BCDEFGHIJKLMNOPQRSTUVWXYZ" if k not in used])
    grids = {}
    layers = []
    for item in items:
        if isinstance(item, dict):
            if "frame" in item:
                infill = item.get("infill") or "luft"
                fw, sp = float(item["frame_width"]), float(item["spacing"])
                grid = item.get("grid")
                if not grid:
                    if (fw, sp) not in grids:
                        grids[fw, sp] = next(free)
                    grid = grids[fw, sp]
                layers.append(Layer.framed(item["d"], db[item["frame"]],
                                           None if infill in ("luft", "air") else db[infill],
                                           fw, sp, grid=str(grid)))
            elif item.get("air") or item.get("material") in ("luft", "air"):
                layers.append(Layer.air(item["d"]))
            else:
                layers.append(Layer(db[item["material"]], item["d"]))
        else:
            key, d = item
            layers.append(Layer.air(float(d)) if key in ("luft", "air") else Layer(db[key], float(d)))
    return layers


def _construction(name, spec, db):
    c = _plain_construction(name, spec, db)
    c.protected, c.joist_ends = bool(spec.get("protected")), bool(spec.get("joist_ends"))
    c.light_frame = bool(spec.get("light_frame"))
    return c


def _plain_construction(name, spec, db):
    from .assembly import Assembly
    from .windows import FRAMES, GLAZINGS, SPACERS, Window
    if "U" in spec:
        return Construction(name, float(spec["U"]), g=float(spec["g"]) if "g" in spec else None)
    if "window" in spec:
        w = dict(spec["window"])
        glazing = GLAZINGS[w.pop("glazing", "zweifach")]
        frame = FRAMES[w.pop("frame", "kunststoff")]
        if "spacer" in w:
            w["psi_g"] = SPACERS[w.pop("spacer")]
        win = Window(glazing=glazing, frame=frame, **w)
        return Construction(name, win.U_w, window=win)
    if "layers" in spec:
        a = Assembly(_layers(spec["layers"], db), heat_flow=spec.get("heat_flow", "horizontal"),
                     outside=spec.get("outside", "air"), name=spec.get("name", name),
                     cladding=_layers(spec.get("cladding") or [], db))
        return Construction(name, a.U, assembly=a)
    raise ValueError(f"construction {name!r} needs U, window or layers")


def from_dict(data, db=None):
    """Build a `Building` from a dict (the parsed YAML)."""
    from .file_check import check_file
    from .hvac.system import emitters_from_list, system_from_dict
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
            heat_flow = ed.pop("heat_flow", None)
            if heat_flow is None and c.assembly is not None and c.assembly.heat_flow != "horizontal" \
                    and float(ed.get("tilt", 90.0)) >= 60.0:
                heat_flow = "horizontal"
            if heat_flow is not None:
                c = c.oriented(heat_flow)
            elements.append(Element(c, float(area)*count, **ed))
        if rd.get("floor") is not None:
            rd["floor"] = str(rd["floor"])          # YAML reads 0 and 1 as numbers
        if "volume" in rd:
            rd["air_volume"] = float(rd.pop("volume"))
        if rd.get("outline") is not None:
            rd["outline"] = _outline(rd.get("name", "?"), rd["outline"])
            if rd.get("area") is None:
                rd["area"] = round(rd.get("outline_share", 1.0)*abs(polygon_area(rd["outline"])), 4)
        emitters = rd.pop("emitters", None)
        room = Room(elements=elements, **rd)
        if emitters:
            room.emitters = emitters_from_list(emitters, room.name, room.theta)
        rooms.append(room)
    keys = ("n50", "shielding", "delta_U_tb", "ground", "groundwater_shallow", "year")
    heating = system_from_dict(data["heating"]) if data.get("heating") else None
    return Building(data.get("name", ""), loc, rooms, constructions=cons, heating=heating,
                    file_issues=check_file(data),
                    **{k: data[k] for k in keys if k in data})


def load(path, db=None):
    """Read a building from a YAML file (needs PyYAML).

    Entries that are not read or look wrong (`homesweethome.file_check`) are issued as Python warnings.
    """
    import warnings

    import yaml
    with open(path, encoding="utf-8") as f:
        building = from_dict(yaml.safe_load(f), db)
    for issue in building.file_issues:
        warnings.warn(issue, stacklevel=2)
    return building


def example(name="einfamilienhaus_1965"):
    """Load one of the example buildings shipped with the package."""
    from importlib import resources
    path = resources.files("homesweethome") / "data" / "buildings" / f"{name}.yaml"
    with resources.as_file(path) as p:
        return load(p)
