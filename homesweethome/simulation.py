"""Dynamic building simulation with a thermal RC network.

The building description of `homesweethome.building` is turned into a
`homesweethome.network.ThermalNetwork`:

* one **air node** per room, with the heat capacity of the air times a
  factor for furniture (`air_capacity_factor`);
* one **internal mass node** per room for the parts of the building that
  are not in the description (intermediate floors, furniture), with
  ``internal_capacity`` J/(m^2 K) per m^2 of floor area, coupled to the air
  over twice the floor area with h = 1/R_si;
* every opaque element with a homogeneous layer assembly as a **reduced RC
  element** (`homesweethome.transient.reduce`, 3R2C by default) that keeps
  U exactly and matches the dynamic behaviour of DIN EN ISO 13786;
  elements with only a U-value are plain conductances, and so are those with
  framed layers (timber roofs) unless ``framed_storage`` is set;
* outside walls and roofs end at the **sol-air temperature**
  theta_sa = theta_e + alpha I R_se of their orientation and tilt; the
  thermal bridge surcharge Delta U_tb A is a conductance to the outside air;
* elements to an **unheated** space end at
  theta_u = theta_ref - b_u (theta_ref - theta_sa), with theta_ref the set
  point of the room: at the design point this is exactly the b_u approach of
  DIN EN 12831, in summer the roof space warms up with the sun;
* **party walls** to a heated neighbour (b_u = 0) store heat and let none
  through: half the wall, with both faces to the air of the room. A colder neighbour is an unheated
  space without sun;
* floors on the **ground** have the equivalent conductance A U_eq of
  DIN EN ISO 13370 to the annual mean outside temperature (without the
  design factor f_g1 = 1.45 of DIN EN 12831, which stands for the annual
  variation that the simulation resolves anyway);
* **windows** are conductances (U_w + Delta U_tb) A to the outside air and
  bring the solar gains g_w A I F_c into the room (half to the air, half to
  the internal mass);
* **ventilation** is a conductance rho c_p n V to the outside air, with an
  optional increased night ventilation per room (window ventilation);
* closed **shutters** at night add a resistance Delta R in series with
  every window, and a **night setback** lowers the heating set point for
  some hours of the day.

The network is integrated hour by hour with the implicit Euler method. An
**ideal heating and cooling** per room holds the air temperature at its set
point whenever it would leave the band between heating and cooling set
point; the powers follow from the influence matrix of the room nodes, so
the controlled step is exact and needs no iteration of the integrator.

By default the heating warms the air. With ``emission`` it goes where the emitters of the rooms send
it, part of it as radiation to the surfaces and, below a heated floor, into the cellar
(`homesweethome.emission`), and with ``control="operative"`` the set point is that of the
operative temperature, the mean of air and surfaces, which a person feels.

The simulation is a simplified model in the spirit of DIN EN ISO 52016-1
(hourly method) and of the simulation method of DIN 4108-2:2013-02, 8.4,
for summer heat protection; it is not a validated program in the sense of
those norms (no long-wave radiation to the sky, one air node per room,
no moisture).

References
----------
DIN 4108-2:2013-02, Mindestanforderungen an den Wärmeschutz, Abschnitt 8.
DIN EN ISO 52016-1:2018, Energy needs for heating and cooling, hourly method.
DIN EN ISO 13790:2008, simple hourly method (5R1C) as a cross check.
"""

from dataclasses import dataclass, field

import numpy as np

from .constants import (ALPHA_SOLAR, G_W, R_SI, RHO_CP_AIR, THETA_SUMMER,
                        OVERHEATING_LIMIT)
from .heatload import u_ground_slab
from .network import ThermalNetwork
from .transient import reduce

HOUR = 3600.0

#: Azimuth (degrees from north, clockwise) of the orientation labels.
AZIMUTH = {"N": 0.0, "NNE": 22.5, "NE": 45.0, "ENE": 67.5, "E": 90.0, "ESE": 112.5,
           "SE": 135.0, "SSE": 157.5, "S": 180.0, "SSW": 202.5, "SW": 225.0,
           "WSW": 247.5, "W": 270.0, "WNW": 292.5, "NW": 315.0, "NNW": 337.5}


def _azimuth(orientation):
    if orientation is None:
        return 180.0
    if isinstance(orientation, (int, float)):
        return float(orientation)
    return AZIMUTH[orientation.upper()]


@dataclass
class _Window:
    room: int
    area: float
    g: float
    surface: tuple


class BuildingModel:
    """RC network of a building (see the module docstring).

    Parameters
    ----------
    building : Building
    order : int
        Number of capacities of the reduced elements (2: 3R2C).
    air_capacity_factor : float
        Heat capacity of a room node as a multiple of that of its air.
    internal_capacity : float
        Internal heat capacity per m^2 floor area, J/(m^2 K); 0 for none.
    air_change : float or dict, optional
        Air change rate in 1/h, for all rooms or by room name. Default:
        max(0.5, n50/20) (the rule of thumb n_inf ~ n50/20 for the
        infiltration plus the hygienic minimum of 0.5 1/h).
    alpha : float
        Solar absorptance of opaque outer surfaces.
    delta_U_tb : float, optional
        Thermal bridge surcharge, W/(m^2 K) (default: the building's).
    framed_storage : bool
        Give elements with framed layers their heat storage too (rafters and
        bays by area, `transient.mean_matrix`). It hardly changes the heating
        demand, but delays and damps the heat of the sun on a timber roof.

    Attributes
    ----------
    links : list of (int, Element, str, float)
        Every conductance between the air of a room and one of its elements: room,
        element, the node or boundary at its other end, and G in W/K. The sum of
        G (T_other - T_air) is the heat the element gives to the room.
    """

    def __init__(self, building, order=2, air_capacity_factor=3.0, internal_capacity=60e3,
                 air_change=None, alpha=ALPHA_SOLAR, delta_U_tb=None, framed_storage=False):
        self.building = building
        self.framed_storage = framed_storage
        self.links = []
        self.order = order
        self.alpha = alpha
        self.delta_U_tb = building.delta_U_tb if delta_U_tb is None else delta_U_tb
        self.rooms = list(building.rooms)
        self.room_names = [r.name for r in self.rooms]
        default_n = max(0.5, building.n50/20.0)
        if air_change is None:
            air_change = default_n
        self.air_change = np.array([air_change.get(r.name, default_n) if isinstance(air_change, dict)
                                    else float(air_change) for r in self.rooms])
        self.net = net = ThermalNetwork()
        self.surfaces = {}           # boundary name -> ("sa", tilt, az, R_se) / ("u", ...)
        self.windows = []
        self.window_parts = []       # (room, area, U incl. thermal bridges) of outside windows
        self._reduced = {}
        self.ground_U = {}           # id of an element on the ground -> U with the soil, W/(m^2 K)
        self.air = []
        self.mass = []
        for i, r in enumerate(self.rooms):
            self.air.append(net.add_node(f"{r.name}|air", RHO_CP_AIR*r.volume*air_capacity_factor))
            if internal_capacity > 0:
                m = net.add_node(f"{r.name}|mass", internal_capacity*r.area)
                net.add_conductance(self.air[-1], m, 2*r.area/R_SI["horizontal"])
                self.mass.append(m)
            else:
                self.mass.append(None)
            net.add_conductance(self.air[-1], "outside_air",
                                RHO_CP_AIR*self.air_change[i]*r.volume/HOUR)
        net.add_input("dummy", self.air[0], 0.0)     # keeps B_Q non-empty
        seen = set()
        g = building.ground or {}
        for i, r in enumerate(self.rooms):
            for k, e in enumerate(r.elements):
                prefix = f"{r.name}|{k}|"
                c = e.construction
                if c.kind == "window" or (e.is_opening and c.assembly is None):
                    G = e.area*(e.U + (self.delta_U_tb if e.to in ("outside", "unheated") else 0.0))
                    if e.to in ("outside", "unheated"):
                        if e.to == "unheated":
                            G *= e.b_u or 1.0
                        self._link(i, e, "outside_air", G)
                        if e.to == "outside" and c.kind == "window":
                            self.window_parts.append((i, e.area, G/e.area))
                            gw = c.g_w
                            self.windows.append(_Window(i, e.area, gw, (e.tilt, _azimuth(e.orientation))))
                        elif e.to == "outside" and c.kind != "window":
                            pass   # opaque door: no solar gain
                    else:
                        self._partition(i, e, prefix, seen)
                    continue
                if e.to == "outside":
                    b = self._surface("sa", e.tilt, _azimuth(e.orientation), c)
                    self._element(i, e, b, prefix)
                    if self.delta_U_tb > 0:
                        self._link(i, e, "outside_air", self.delta_U_tb*e.area)
                elif e.to == "unheated":
                    if e.b_u is None:
                        raise ValueError(f"{r.name}: element to 'unheated' needs b_u")
                    b = self._surface("u", e.tilt, _azimuth(e.orientation), c, b_u=e.b_u,
                                      theta_ref=r.theta)
                    self._element(i, e, b, prefix, extra_U=self.delta_U_tb)
                elif e.to == "neighbour":
                    if e.b_u > 0:
                        b = self._surface("n", 90.0, 0.0, c, b_u=e.b_u, theta_ref=r.theta)
                        self._element(i, e, b, prefix)
                    elif self.reduced(c) is not None:
                        self._element(i, e, self.air[i], prefix, share=0.5)      # half the wall is this house's
                elif e.to == "ground":
                    A_g = g.get("area", e.area)
                    P_g = e.perimeter or g.get("perimeter")
                    if P_g is None:
                        raise ValueError("ground floor needs a perimeter")
                    R_f = (max(1.0/e.U - R_SI["down"], 0.0) if c.assembly is None
                           else float(sum(c.assembly.layer_resistances())))
                    U_eq = u_ground_slab(A_g, P_g, R_f, g.get("wall_thickness", 0.3))
                    U_eq *= G_W[bool(building.groundwater_shallow)]
                    self.ground_U[id(e)] = U_eq
                    self._element(i, e, "ground", prefix, U_total=U_eq)
                else:
                    self._partition(i, e, prefix, seen)
        self.C, K, BT, BQ = net.matrices()
        self.K = K.toarray()
        self.BT = BT.toarray()
        self.boundaries = net.boundaries
        self.n = len(self.C)
        self.ia = np.array([net.index(a) for a in self.air])
        self.im = np.array([net.index(m) if m else net.index(a)
                            for m, a in zip(self.mass, self.air, strict=True)])
        self.has_mass = np.array([m is not None for m in self.mass])
        self.H_vent = RHO_CP_AIR*self.air_change*np.array([r.volume for r in self.rooms])/HOUR

    # --- construction helpers ---------------------------------------------------------------
    def _surface(self, kind, tilt, az, c, b_u=None, theta_ref=None):
        R_se = c.assembly.R_se if c.assembly is not None else 0.04
        if kind in ("u", "n"):
            R_se = 0.04 if kind == "u" else 0.0      # the roof above the unheated space; no sun next door
            key = (kind, round(tilt, 3), round(az, 3), b_u, theta_ref)
        else:
            key = (kind, round(tilt, 3), round(az, 3), round(R_se, 4))
        name = "|".join(map(str, key))
        self.surfaces[name] = dict(kind=kind, tilt=tilt, azimuth=az, R_se=R_se, b_u=b_u,
                                   theta_ref=theta_ref)
        return name

    def reduced(self, construction):
        """Reduced RC element of a construction (cached), or None for a plain conductance."""
        a = construction.assembly
        if a is None or not (a.homogeneous or self.framed_storage):
            return None
        if construction.name not in self._reduced:
            self._reduced[construction.name] = reduce(a, order=self.order)
        return self._reduced[construction.name]

    def _link(self, i, e, other, G):
        """Conductance between the air of room i and `other`, noted for element e (`links`)."""
        self.net.add_conductance(self.air[i], other, G)
        self.links.append((i, e, other, G))
        if other in self.air:           # a partition: the neighbour sees it from the other side
            self.links.append((self.air.index(other), e, self.air[i], G))

    def _element(self, i, e, outside, prefix, extra_U=0.0, U_total=None, share=1.0):
        c, area, inside = e.construction, share*e.area, self.air[i]
        el = self.reduced(c)
        if el is None:
            U = c.U if U_total is None else U_total
            self._link(i, e, outside, area*(U + extra_U))
            return
        if U_total is not None:
            # ground: the remaining resistance of the soil in series
            R_rest = 1.0/U_total - el.R.sum()
            if R_rest > 1e-9:
                mid = self.net.add_node(prefix + "soil", 0.0)
                names = el.add_to(self.net, inside, mid, prefix, area)
                self.net.add_resistance(mid, outside, R_rest/area)
            else:
                self._link(i, e, outside, area*U_total)
                return
        else:
            if extra_U > 0:
                # thermal bridges in parallel to the element
                self._link(i, e, outside, area*extra_U)
            names = el.add_to(self.net, inside, outside, prefix, area)
        self.links.append((i, e, names[0], area/el.R[0]))
        if outside in self.air:
            # a partition: its other face belongs to the neighbour
            self.links.append((self.air.index(outside), e, names[-1], area/el.R[-1]))

    def _partition(self, i, e, prefix, seen):
        r = self.rooms[i]
        if e.to not in self.room_names:
            raise ValueError(f"{r.name}: unknown neighbour {e.to!r}")
        key = tuple(sorted((r.name, e.to))) + (e.construction.name, round(e.area, 6))
        if key in seen:
            return
        seen.add(key)
        j = self.room_names.index(e.to)
        self._element(i, e, self.air[j], prefix)

    # --- boundary conditions -------------------------------------------------------------
    def boundary_temperatures(self, climate):
        """Hourly temperatures of all boundaries, array (n_boundaries, n_hours)."""
        cache = {}

        def irr(tilt, az):
            key = (round(tilt, 3), round(az, 3))
            if key not in cache:
                cache[key] = np.asarray(climate.on_surface(tilt, az))
            return cache[key]

        th_e = np.asarray(climate.theta_e, dtype=float)
        theta_me = self.building.location.theta_me
        rows = []
        for b in self.boundaries:
            if b == "outside_air":
                rows.append(th_e)
            elif b == "ground":
                rows.append(np.full_like(th_e, theta_me))
            else:
                s = self.surfaces[b]
                sa = th_e + self.alpha*irr(s["tilt"], s["azimuth"])*s["R_se"]
                if s["kind"] != "sa":
                    sa = s["theta_ref"] - s["b_u"]*(s["theta_ref"] - sa)
                rows.append(sa)
        return np.array(rows), irr

    def window_irradiance(self, irr):
        """Hourly irradiance on every window, array (n_windows, n_hours)."""
        return np.array([irr(*w.surface) for w in self.windows]) if self.windows else None

    def steady_heat_loss(self, theta_e, theta_room=None):
        """Heat flow into every room (W) that holds it at theta_room for constant theta_e.

        No sun and no gains; the ground stays at the annual mean.
        """
        theta_room = np.array([r.theta for r in self.rooms] if theta_room is None
                              else theta_room, dtype=float)
        u = []
        for b in self.boundaries:
            if b in ("outside_air",):
                u.append(theta_e)
            elif b == "ground":
                u.append(self.building.location.theta_me)
            else:
                s = self.surfaces[b]
                u.append(theta_e if s["kind"] == "sa" else
                         s["theta_ref"] - s["b_u"]*(s["theta_ref"] - theta_e))
        rhs = self.BT @ np.array(u)
        free = np.setdiff1d(np.arange(self.n), self.ia)
        # K T = rhs + E P with T_air prescribed
        T = np.zeros(self.n)
        T[self.ia] = theta_room
        Kff = self.K[np.ix_(free, free)]
        T[free] = np.linalg.solve(Kff, rhs[free] - self.K[np.ix_(free, self.ia)] @ theta_room)
        return (self.K @ T - rhs)[self.ia]


@dataclass
class SimulationResult:
    """Hourly results of `simulate`.

    Arrays have the shape (n_hours, n_rooms); powers in W, temperatures
    in degC.
    """

    model: BuildingModel
    hour: np.ndarray
    theta_e: np.ndarray
    theta_air: np.ndarray
    theta_mass: np.ndarray
    phi_heat: np.ndarray
    phi_cool: np.ndarray
    phi_solar: np.ndarray
    phi_internal: np.ndarray
    night_ventilation: np.ndarray = field(default=None)
    states: np.ndarray = field(default=None, repr=False)
    #: Mean radiant temperature, degC (with ``emission`` or ``control="operative"``).
    theta_radiant: np.ndarray = field(default=None, repr=False)
    #: Heat given off downwards by heated floors, not in `phi_heat`, W (with ``emission``), and its part that leaves the house.
    phi_down: np.ndarray = field(default=None, repr=False)
    phi_down_lost: np.ndarray = field(default=None, repr=False)

    @property
    def room_names(self):
        return self.model.room_names

    @property
    def theta_op(self):
        """Operative temperature: mean of air and radiant temperature, or of air and internal mass node if that is not known."""
        if self.theta_radiant is not None:
            return 0.5*(self.theta_air + self.theta_radiant)
        has = self.model.has_mass
        return np.where(has, 0.5*(self.theta_air + self.theta_mass), self.theta_air)

    @property
    def area(self):
        return np.array([r.area for r in self.model.rooms])

    def heating_demand(self):
        """Annual heating energy per room in kWh."""
        return self.phi_heat.sum(axis=0)/1000.0

    def cooling_demand(self):
        """Annual cooling energy per room in kWh (positive)."""
        return -self.phi_cool.sum(axis=0)/1000.0

    @property
    def Q_h(self):
        """Annual heating demand of the building in kWh."""
        return float(self.heating_demand().sum())

    @property
    def Q_down(self):
        """Annual heat that heated floors lose downwards out of the house, kWh; the generator makes it on top of `Q_h`."""
        return 0.0 if self.phi_down_lost is None else float(self.phi_down_lost.sum()/1000.0)

    @property
    def Q_heat(self):
        """Annual heat all emitters take from the water, kWh: `Q_h` and all heat given off downwards."""
        return self.Q_h + (0.0 if self.phi_down is None else float(self.phi_down.sum()/1000.0))

    @property
    def q_h(self):
        """Specific annual heating demand in kWh/(m^2 a), per heated floor area."""
        heated = np.array([r.heated for r in self.model.rooms])
        return self.Q_h/float(self.area[heated].sum())

    @property
    def peak_heating(self):
        """Largest hourly heating power of the building in W."""
        return float(self.phi_heat.sum(axis=1).max())

    def overheating(self, region="B", theta_limit=None):
        """Overheating degree-hours per room in K h/a (DIN 4108-2: operative temperature).

        Parameters
        ----------
        region : {"A", "B", "C"}
            Summer climate region (limit 25, 26, 27 degC).
        theta_limit : float, optional
            Explicit limit in degC.
        """
        lim = THETA_SUMMER[region] if theta_limit is None else theta_limit
        return np.clip(self.theta_op - lim, 0.0, None).sum(axis=0)

    def overheating_hours(self, region="B", theta_limit=None):
        """Number of hours above the limit per room."""
        lim = THETA_SUMMER[region] if theta_limit is None else theta_limit
        return (self.theta_op > lim).sum(axis=0)

    def monthly(self, values):
        """Monthly sums of an hourly series (n_hours,) or (n_hours, k)."""
        v = np.asarray(values)
        m = np.minimum((self.hour % 8760)//24, 364).astype(int)
        lengths = np.array([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])
        month = np.searchsorted(np.cumsum(lengths), m, side="right")
        return np.array([v[month == k].sum(axis=0) for k in range(12)])

    def table(self, region="B"):
        """Per-room summary as text: area, heating demand, peak power, max. operative
        temperature and overheating degree-hours."""
        lines = [f"{'Raum':10s} {'A [m²]':>7s} {'Q_h [kWh/a]':>12s} {'[kWh/m²a]':>10s} "
                 f"{'P_max [W]':>10s} {'θ_op,max':>9s} {'Kh/a':>6s}"]
        Q, A = self.heating_demand(), self.area
        for k, name in enumerate(self.room_names):
            lines.append(f"{name:10s} {A[k]:7.1f} {Q[k]:12.0f} {Q[k]/A[k]:10.0f} "
                         f"{self.phi_heat[:, k].max():10.0f} {self.theta_op[:, k].max():9.1f} "
                         f"{self.overheating(region)[k]:6.0f}")
        return "\n".join(lines)

    def summary(self, region="B"):
        """Short text summary."""
        oh = self.overheating(region)
        worst = int(np.argmax(oh))
        Q = f"{self.Q_h:,.0f}".replace(",", ".")
        return (f"Heizwärmebedarf {Q} kWh/a ({self.q_h:.0f} kWh/m²a), "
                f"Spitzenlast {self.peak_heating/1000:.1f} kW; "
                f"Übertemperaturgradstunden max. {oh[worst]:.0f} Kh/a ({self.room_names[worst]}, "
                f"Grenze {OVERHEATING_LIMIT['wohnen']:.0f})")


def simulate(building, climate, theta_heat=None, theta_cool=None, heating=True,
             internal_gains=3.0, radiant_fraction=0.5, shading=None, shading_threshold=200.0,
             night_ventilation=None, night_hours=(23, 6), night_threshold=23.0,
             setback=None, shutters=None, shutter_hours=(19, 7), schedule=None,
             max_power=None, warmup_days=14, model=None, store_states=False, theta0=None,
             emission=None, control="air", **model_options):
    """Hourly simulation of a building over the climate data.

    Parameters
    ----------
    building : Building or BuildingModel
    climate : ClimateData
        Hourly climate (`homesweethome.climate`), usually one year.
    theta_heat : float or dict, optional
        Heating set point in degC (default: the room's design temperature).
    theta_cool : float or dict, optional
        Cooling set point in degC (default: no cooling).
    heating : bool
        False for a free-floating building (summer check without heating).
    internal_gains : float
        Internal gains in W/m^2 floor area (persons, appliances), constant.
    radiant_fraction : float
        Share of the solar and internal gains that goes to the internal mass.
    shading : float, optional
        Reduction factor F_c of a movable solar protection, active while the
        irradiance on the window exceeds `shading_threshold` (W/m^2).
    night_ventilation : float, optional
        Increased air change in 1/h during `night_hours` (start, end) in
        every room whose air is warmer than `night_threshold` (one value, or
        an array with one per room) and than the outside air (window
        ventilation, DIN 4108-2).
    setback : (float, (int, int)), optional
        Night setback: the heating set point is lowered by the first value
        in K during the hours (start, end) of the second, e.g. (4.0, (22, 6)).
    shutters : float, optional
        Additional thermal resistance Delta R in m^2 K/W of closed external
        shutters (`homesweethome.windows.shutter_delta_R`). They are closed
        on all windows during `shutter_hours` (start, end) while it is
        colder outside than in the room, and not in rooms with open windows
        for night ventilation.
    schedule : array_like, optional
        Change of the heating set point in K per step, for all rooms (shape
        (n,)) or per room (shape (n, rooms)), added to the set point and to
        a setback, e.g. +1 K at noon while photovoltaics deliver.
    max_power : float, dict or array_like, optional
        Largest heating power per room in W (default: unlimited): one value, by room name, or per
        step and room (shape (n, rooms)).
    warmup_days : int
        The last days of the climate are run first to start from a
        realistic state.
    theta0 : float, optional
        Start with all nodes at this temperature instead of the steady state
        of the first hour (before the warm-up).
    store_states : bool
        Keep the temperatures of all nodes (`SimulationResult.states`).
    emission : "file", str, dict or homesweethome.emission.Emission, optional
        Where the heat of the emitters goes: those of the building file ("file"), or other ones as in
        `homesweethome.emission.Emission`. Default: all to the air.
    control : {"air", "operative"}
        Temperature the set points hold for.
    **model_options
        Passed to `BuildingModel`.

    Returns
    -------
    SimulationResult
    """
    m = building if isinstance(building, BuildingModel) else (model or BuildingModel(building, **model_options))
    nr = len(m.rooms)

    def per_room(value, default):
        if value is None:
            return np.array([default(r) for r in m.rooms], dtype=float)
        if isinstance(value, dict):
            return np.array([value.get(r.name, default(r)) for r in m.rooms], dtype=float)
        return np.full(nr, float(value))

    heated = np.array([r.heated for r in m.rooms]) & bool(heating)
    th_h = per_room(theta_heat, lambda r: r.theta)
    th_c = per_room(theta_cool, lambda r: np.inf)
    p_series = np.ndim(max_power) == 2
    p_max = np.asarray(max_power, dtype=float) if p_series else per_room(max_power, lambda r: np.inf)
    cooled = np.isfinite(th_c)

    U, irr = m.boundary_temperatures(climate)
    nt = U.shape[1]
    if p_series and p_max.shape != (nt, nr):
        raise ValueError(f"max_power needs the shape ({nt}, {nr}), one row per step")
    hour = np.asarray(climate.hour, dtype=float)
    th_e = U[m.boundaries.index("outside_air")] if "outside_air" in m.boundaries else \
        np.asarray(climate.theta_e)
    # gains
    area = np.array([r.area for r in m.rooms])
    q_sol = np.zeros((nt, nr))
    I_w = m.window_irradiance(irr)
    for w, I in zip(m.windows, I_w if I_w is not None else [], strict=True):
        F = np.ones(nt) if shading is None else np.where(I > shading_threshold, shading, 1.0)
        q_sol[:, w.room] += w.g*w.area*I*F
    q_int = np.outer(np.ones(nt), internal_gains*area)
    gains = q_sol + q_int
    rf = np.where(m.has_mass, radiant_fraction, 0.0)
    Fq = np.zeros((m.n, nt))
    np.add.at(Fq, m.ia, ((1 - rf)*gains).T)
    np.add.at(Fq, m.im, (rf*gains).T)
    F_base = m.BT @ U + Fq

    # what the heating reaches and what the set points hold for
    if control not in ("air", "operative"):
        raise ValueError(f"control must be 'air' or 'operative', not {control!r}")
    radiant = None
    if emission is not None or control == "operative":
        from .emission import Emission, RadiantOperator
        if cooled.any():
            raise ValueError("cooling works on the air only: no emission and no operative control with theta_cool")
        if emission is not None and not isinstance(emission, Emission):
            emission = Emission(m, None if isinstance(emission, str) and emission == "file" else emission)
        elif emission is not None and emission.model is not m:
            raise ValueError("the emission belongs to another model")
        radiant = RadiantOperator(m, emission)
    operative = control == "operative"
    if operative:
        sense = 0.5*radiant.R
        sense[np.arange(nr), m.ia] += 0.5
        sense_U, direct = 0.5*(U.T @ radiant.S.T), np.diag(0.5*radiant.D)

    # system matrix: A T_new = C/dt T_old + F + E P
    dt = HOUR
    A = np.diag(m.C/dt) + m.K
    Ainv = np.linalg.inv(A)
    GA = Ainv[:, m.ia]                  # nodes warmed by 1 W to the air of each room
    G0 = GA if emission is None else Ainv @ emission.E       # and by 1 W of heating
    felt = (lambda G: sense @ G + direct) if operative else (lambda G: G[m.ia])
    volume = np.array([r.volume for r in m.rooms])
    dH_night = (RHO_CP_AIR*np.maximum((night_ventilation or 0.0) - m.air_change, 0.0)
                *volume/HOUR)

    hod = hour % 24

    def in_hours(span):
        start, end = span
        return (hod >= start) | (hod < end) if start > end else (hod >= start) & (hod < end)

    in_night = in_hours(night_hours)
    th_h_k = np.outer(np.ones(nt), th_h)
    if setback is not None:
        dK, span = setback
        th_h_k[in_hours(span)] -= float(dK)
    if schedule is not None:
        sch = np.asarray(schedule, dtype=float)
        if sch.shape[0] != nt:
            raise ValueError(f"schedule needs {nt} values, one per step")
        th_h_k = th_h_k + (sch[:, None] if sch.ndim == 1 else sch)
    in_shut = in_hours(shutter_hours) if shutters else np.zeros(nt, dtype=bool)
    # change of the window conductance with closed shutters (negative), per room
    dG_shut = np.zeros(nr)
    for i, A, Uw in (m.window_parts if shutters else []):
        dG_shut[i] += A*(1.0/(1.0/Uw + shutters) - Uw)

    n_warm = min(warmup_days*24, nt)
    order = np.r_[np.arange(nt - n_warm, nt), np.arange(nt)]
    # All matrix products that do not depend on the state are done once: what is left per step
    # are a few small products, because every call of NumPy is dear in the browser.
    AC, AF = Ainv*(m.C/dt), (Ainv @ F_base).T
    regulate = _SteadyControl(heated, cooled, th_c)
    unchanged = (0.0,)*nr
    lossy = {unchanged: (None, G0, felt(G0))}        # changed conductances per room -> terms of the Woodbury identity
    in_night, in_shut = (in_night & bool(night_ventilation)).tolist(), in_shut.tolist()
    none = np.zeros(nr)
    T = None
    states, power = np.zeros((nt, m.n)), np.zeros((nt, nr))
    out_night = np.zeros((nt, nr), dtype=bool)
    for step, k in enumerate(order.tolist()):
        if T is None and theta0 is not None:
            T = np.full(m.n, float(theta0))
        elif T is None:
            T = np.linalg.solve(m.K, F_base[:, k])
            T[m.ia] = np.clip(T[m.ia], np.where(heated, th_h_k[k], -np.inf), th_c)
        T_free = AC.dot(T) + AF[k]
        dG = none
        if in_night[k]:
            # per room: window open while the room is warm and the air outside cooler
            air = T[m.ia]
            night = (air > night_threshold) & (air > th_e[k]) & (dH_night > 0)
            dG = np.where(night, dH_night, 0.0)
            if step >= n_warm:
                out_night[k] = night
        if in_shut[k]:
            shut = (dG == 0.0) & (th_e[k] < T[m.ia])
            dG = dG + np.where(shut, dG_shut, 0.0)
        key = tuple(dG.tolist()) if dG is not none else unchanged
        if key not in lossy:
            if len(lossy) > 500:                         # many rooms, each with windows of its own
                lossy = {unchanged: lossy[unchanged]}
                regulate.known.clear()
            # extra (or, for shutters, removed) conductances D from the air nodes N
            # to the outside air, by the Woodbury identity:
            # (A + E_N D E_N^T)^-1 = A^-1 - G_N (D^-1 + G_NN)^-1 G_N^T
            N = np.flatnonzero(dG != 0.0)
            D, at, GN = dG[N], m.ia[N], GA[:, N]
            X = GN @ np.linalg.inv(np.diag(1.0/D) + GN[at])
            G = G0 - X @ G0[at]
            lossy[key] = (GN @ D, at, X), G, felt(G)
        change, G, Gaa = lossy[key]
        if change is not None:
            gain, at, X = change
            y = T_free + gain*th_e[k]
            T_free = y - X @ y[at]
        P = regulate(sense @ T_free + sense_U[k] if operative else T_free[m.ia], Gaa, key, th_h_k[k], p_max[k] if p_series else p_max)
        T = T_free if P is None else T_free + G.dot(P)
        if step >= n_warm:
            states[k] = T
            if P is not None:
                power[k] = P
    heat = np.clip(power, 0, None)
    return SimulationResult(m, hour, th_e, states[:, m.ia], states[:, m.im], heat,
                            np.clip(power, None, 0), q_sol, q_int, out_night, states if store_states else None,
                            None if radiant is None else radiant(states, U, heat),
                            None if emission is None else heat*emission.down,
                            None if emission is None else heat*emission.down_lost)


class _SteadyControl:
    """`_control` that first tries the state of the hour before.

    From hour to hour mostly the same rooms are held at their set point and the same rooms get their
    largest power. The powers then come from one product with a stored inverse matrix. They are right,
    and the only solution, if none has the wrong sign or exceeds the largest one, all other rooms stay
    within their band and no room at its largest power gets too warm. If not, `_control` searches anew.
    """

    def __init__(self, heated, cooled, th_c):
        self.heated, self.cooled, self.th_c = heated, cooled, th_c
        self.none = np.zeros(len(heated))
        self.state = self.none                          # 1 heated, -1 cooled, 2 at the largest power, 0 left alone
        self.known = {}

    def __call__(self, Tf, Gaa, key, th_h, p_max):
        """Powers in W, None if no room needs any; `key` stands for the matrix Gaa."""
        lower, state = np.where(self.heated, th_h - 1e-6, -np.inf), self.state
        if state is self.none:
            if (Tf >= lower).all() and (Tf <= self.th_c + 1e-6).all():
                return None
        else:
            at = (key, state.tobytes())
            if at not in self.known:
                S, R = np.flatnonzero(np.abs(state) == 1), np.zeros_like(Gaa)
                R[np.ix_(S, S)] = np.linalg.inv(Gaa[np.ix_(S, S)])
                self.known[at] = R, state == 2, (state == 2).any(), state > 0, state < 0
            R, full, any_full, warm, cold = self.known[at]
            given = np.where(full, p_max, 0.0) if any_full else self.none
            base = Tf + Gaa.dot(given) if any_full else Tf
            P = R.dot(np.where(warm, th_h, np.where(cold, self.th_c, base)) - base) + given
            T = Tf + Gaa.dot(P)
            if ((P*state >= 0).all() and (P <= p_max).all() and (T <= self.th_c + 1e-6).all()
                    and ((T >= lower) | full).all() and not (any_full and (T[full] > (lower + 2e-6)[full]).any())):
                return P
        P = _control(Tf, Gaa, self.heated, th_h, self.cooled, self.th_c, p_max)
        state = np.where((P > 0) & (P >= p_max), 2.0, np.sign(P))
        self.state = state if state.any() else self.none
        return P


def simulate_emitters(model, climate, emitters, runs, internal_gains=3.0, radiant_fraction=0.5, warmup_days=14):
    """Simulate a building whose heat emitters cannot give any power at any time, for several controls at once.

    The house, the weather and the gains are the same in all runs, so one loop over the hours with arrays serves them
    all. That is many times faster than one `simulate` after the other, above all in the browser, where every call of
    NumPy is dear.

    Parameters
    ----------
    model : BuildingModel
    climate : ClimateData
    emitters : object
        For example `homesweethome.night_setback.CircuitEmitters`. ``emitters.bounds(k, theta_air)`` returns the least
        and the largest power of every room in step k in W, ``emitters.give(k, power)`` takes note of what the rooms
        got. All arrays have the shape (runs, rooms).
    runs : int
    internal_gains, radiant_fraction, warmup_days
        As in `simulate`.

    Returns
    -------
    ndarray, shape (hours, runs, rooms)
        Air temperature, degC.
    """
    m, dt = model, HOUR
    U, irr = m.boundary_temperatures(climate)
    nt = U.shape[1]
    gains = np.outer(np.ones(nt), internal_gains*np.array([r.area for r in m.rooms]))
    I_w = m.window_irradiance(irr)
    for w, I in zip(m.windows, I_w if I_w is not None else [], strict=True):
        gains[:, w.room] += w.g*w.area*I
    rf = np.where(m.has_mass, radiant_fraction, 0.0)
    F = np.zeros((m.n, nt))
    np.add.at(F, m.ia, ((1 - rf)*gains).T)
    np.add.at(F, m.im, (rf*gains).T)
    F = (F + m.BT @ U).T
    AinvT = np.linalg.inv(np.diag(m.C/dt) + m.K).T
    storage, GT = m.C/dt, AinvT[m.ia]                   # GT: nodes warmed by 1 W to each room
    control = _BoundedControl(AinvT[np.ix_(m.ia, m.ia)].T, [r.theta for r in m.rooms], [r.heated for r in m.rooms], runs)

    n_warm = min(warmup_days*24, nt)
    T = np.linalg.solve(m.K, F[nt - n_warm])
    T[m.ia] = np.maximum(T[m.ia], np.where([r.heated for r in m.rooms], [r.theta for r in m.rooms], -np.inf))
    T = np.tile(T, (runs, 1))
    out = np.zeros((nt, runs, len(m.rooms)))
    for step, k in enumerate(np.r_[np.arange(nt - n_warm, nt), np.arange(nt)]):
        T_free = (storage*T + F[k]) @ AinvT
        least, most = emitters.bounds(k, T[:, m.ia])
        P = control(T_free[:, m.ia], least, most)
        emitters.give(k, P)
        T = T_free + P @ GT
        if step >= n_warm:
            out[k] = T[:, m.ia]
    return out


class _BoundedControl:
    """Powers between bounds that bring the rooms to their set points, for several runs at once.

    Wanted is least <= P <= most with T = T_free + G P at the set point where P lies between its bounds, not below it
    where P is least (thermostat shut) and not above it where P is most (valve open). Which rooms are where is guessed
    from the hour before and corrected until it fits (primal-dual active set method). The inverse matrices of the sets that occur are
    kept, there are few of them.
    """

    def __init__(self, G, set_point, heated, runs):
        self.G, self.set, self.heated = np.asarray(G), np.asarray(set_point, float), np.asarray(heated, bool)
        self.free = np.zeros((runs, len(self.set)), dtype=bool)         # at the set point
        self.high = np.zeros_like(self.free)                            # valve open; neither: shut
        self._known, self._inverse = {}, None

    def _inverses(self):
        out = []
        for f in self.free:
            key = f.tobytes()
            if key not in self._known:
                M = np.eye(len(f))
                M[np.ix_(f, f)] = self.G[np.ix_(f, f)]
                self._known[key] = np.linalg.inv(M)
            out.append(self._known[key])
        return np.array(out)

    def __call__(self, T_free, least, most):
        G, goal = self.G, self.set
        most = np.where(self.heated, most, least)
        for _ in range(4*len(goal) + 4):
            if self._inverse is None:
                self._inverse = self._inverses()
            free, high = self.free, self.high
            P = np.where(high, most, least)
            P[free] = 0.0
            rest = np.where(free, goal - T_free - P @ G.T, P)
            P = np.matmul(self._inverse, rest[..., None])[..., 0]
            T = T_free + P @ G.T
            up = free & (P > most + 1e-6)
            leave = up | free & (P < least - 1e-6)
            enter = ~free & np.where(high, T > goal + 1e-6, (T < goal - 1e-6) & (most > least))
            if not (leave | enter).any():
                return np.maximum(P, 0.0)
            self.free, self.high = (free & ~leave) | enter, (high & ~enter) | up
            self._inverse = None
        # going round in circles: one run after the other, room by room
        everywhere = np.zeros(len(goal), dtype=bool)
        return np.maximum([a + _control(t + G @ a, G, self.heated, goal, everywhere, goal, b - a)
                           for t, a, b in zip(T_free, least, most, strict=True)], 0.0)


def _control(Tf, Gaa, heated, th_h, cooled, th_c, p_max, tol=1e-9):
    """Ideal heating/cooling powers that bring the room air into the band [th_h, th_c]."""
    nr = len(Tf)
    P = np.zeros(nr)
    want_h = heated & (Tf < th_h - tol)
    want_c = cooled & (Tf > th_c + tol)
    if not (want_h.any() or want_c.any()):
        return P
    capped = np.zeros(nr, dtype=bool)
    for _ in range(4*nr + 4):
        S = (want_h | want_c) & ~capped
        target = np.where(want_h, th_h, th_c)
        base = Tf + Gaa[:, capped] @ P[capped]
        P_S = np.linalg.solve(Gaa[np.ix_(S, S)], (target - base)[S]) if S.any() else np.zeros(0)
        P[S] = P_S
        P[~S & ~capped] = 0.0
        T = Tf + Gaa @ P
        changed = False
        bad = S & ((want_h & (P < 0)) | (want_c & (P > 0)))
        if bad.any():
            want_h &= ~bad
            want_c &= ~bad
            P[bad] = 0.0
            changed = True
        over = S & want_h & (P > p_max)
        if over.any():
            capped |= over
            P[over] = p_max[over]
            changed = True
        new_h = heated & ~want_h & ~want_c & (T < th_h - 1e-6)
        new_c = cooled & ~want_h & ~want_c & (T > th_c + 1e-6)
        if new_h.any() or new_c.any():
            want_h |= new_h
            want_c |= new_c
            changed = True
        if not changed:
            break
    return P


def time_constant(model):
    """Time constant tau = C_eff/H of the building in hours.

    C_eff is the total heat capacity of all nodes, H the steady heat loss
    coefficient (W/K) with ventilation, ground and thermal bridges.
    """
    dT = 1.0
    loss = model.steady_heat_loss(0.0, theta_room=np.full(len(model.rooms), dT))
    # the ground stays at theta_me: remove its offset by a second solve
    loss0 = model.steady_heat_loss(0.0, theta_room=np.zeros(len(model.rooms)))
    H = float((loss - loss0).sum())/dT
    return float(model.C.sum())/H/HOUR
