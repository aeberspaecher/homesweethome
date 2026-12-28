"""Ventilation room by room: fresh air, CO2 and humidity over a winter day, energy and cost.

`homesweethome.ventilation` treats the dwelling as one well-mixed zone. At night this is the
wrong picture: the people sit in the bedrooms behind closed doors while most of the air of the house is
elsewhere. Here every heated room is a zone of its own, joined by doors, and five ways to ventilate
are compared (`VARIANTS`).

**Zones.** For the concentration c_i of CO2 or water vapour in room i with the volume V_i

    V_i dc_i/dt = G_i + q_e,i c_e + sum_j q_ji c_j - (sum_j q_ij + q_a,i) c_i,

with the source G_i, outside air q_e,i, exhaust and exfiltration q_a,i and the air q_ij from room i to
room j. All flows are given for each step of five minutes, so the equations are linear and are
solved exactly (matrix exponential); the day repeats itself, and its periodic state
follows from one linear system. Plaster and furniture take up moisture as one store per room
(`laundry.BUFFER_CAPACITY`). The rooms keep their temperature.

**Doors.** The building file knows no doors. `door_graph` guesses them: every room opens to the hall of its storey, a
kitchen or dining room without a wall to the hall to the living room, and the halls are joined by open stairs. An
open door exchanges air in both directions because the rooms differ by a little in temperature (`door_exchange`);
a closed one lets through `CLOSED_DOOR`.

**Joints.** The yearly mean infiltration n50 e_wind V (DIN V 18599-2) enters through the envelope of each room, in proportion to
its area. An exhaust system puts the house under a small negative pressure at which joints and
outside air inlets together let in what the fans take out (`exhaust_inflow`). In a leaky house most of this air
comes through joints anywhere, not through the inlets. Infiltration and exhaust add up as
sqrt(q_inf^2 + q_ex^2), the usual rule for unbalanced fans (ASHRAE).

**Fans.** The total flow is that of DIN 1946-6. The balanced system blows it into living and bedrooms (`SUPPLY_SHARE`) and takes it
out of kitchen, bathroom and WC (`EXHAUST_SHARE`): the same air is used twice. Single units with
heat recovery bring the same total, but each room, dry or wet, gets only its own part of it.

**Windows.** Airing on one side after EN 15242 (`laundry.window_flow`), several times a day for some minutes, or tilted all
night in the bedrooms.

Left out: wind on a certain side, stack effect between storeys, draughts through two open windows, and
the cooling of the rooms while the window is open. The day is a working day with one adult at home. The profile and the
costs are assumptions to be replaced by one's own.

References
----------
DIN 1946-6:2019-12, Lüftung von Wohnungen (total flows; shares of the rooms as quoted in IKZ, Lüftungskonzept).
DIN V 18599-2:2018-09 (infiltration).
EN 15242:2007 (airing through windows on one side).
A. Persily, L. de Jonge: Carbon dioxide generation rates for building occupants. Indoor Air 27 (2017), 868-879.
ASHRAE Handbook of Fundamentals, chapter Ventilation and Infiltration (superposition).
P. Sharpe, B. Jones, R. Wilson, C. Iddon: What we think we know about the aerodynamic performance of windows.
Preprint, Energy and Buildings, 2020 (effective area of hinged windows).

Examples
--------
>>> from homesweethome.building import example
>>> r = simulate_day(example("einfamilienhaus_1965"), "fugen", n50=1.5)
>>> r.night_co2("Eltern") > 2000
True
"""

import math
from dataclasses import dataclass

import numpy as np
from scipy.linalg import expm
from scipy.optimize import brentq

from .airtightness import infiltration_air_change
from .constants import CO2_GUIDE, CO2_OUTDOOR, CO2_PER_PERSON, ELECTRICITY_PRICE, GAS_PRICE, HP_ELECTRICITY_PRICE, MOULD_PHI_CRIT, RHO_CP_AIR
from .economics import annuity_factor
from .laundry import BUFFER_CAPACITY, BUFFER_TIME, window_flow
from .moisture import absolute_humidity
from .ventilation import fan_energy, nominal_air_flow

#: The ways to ventilate that `compare_ventilation` sets side by side.
VARIANTS = {"fugen": "niemand lüftet", "stoss": "Stoßlüften", "kipp": "Stoßlüften, nachts gekippt",
            "abluft": "Abluftanlage", "einzel": "Einzelgeräte mit Wärmerückgewinnung",
            "zentral": "zentrale Anlage mit Wärmerückgewinnung"}
#: Efficiency of the heat recovery and electric power in W per m^3/h of air (typical values of
#: good units in operation; the power of the single units is an assumption).
SYSTEMS = {"abluft": (0.0, 0.20), "einzel": (0.75, 0.20), "zentral": (0.80, 0.35)}
#: Shares of the supply air by use of the room (DIN 1946-6: living room 3, bedrooms 2, study 1.5).
SUPPLY_SHARE = {"wohnen": 3.0, "schlafen": 2.0, "kind": 2.0, "arbeiten": 1.5}
#: Shares of the exhaust air: kitchen and bathroom twice as much as a WC (DIN 1946-6).
EXHAUST_SHARE = {"kueche": 2.0, "bad": 2.0, "wc": 1.0}
#: Pressure difference for which outside air inlets are sized, Pa (usual design value).
INLET_PRESSURE = 8.0
#: Flow exponent of the joints (typical, as in the blower door test).
JOINT_EXPONENT = 2.0/3.0
#: Air that a closed door with an undercut exchanges in both directions, m^3/h (assumption).
CLOSED_DOOR = 10.0
#: Temperature difference between two rooms joined by an open door, K (assumption).
DOOR_DT = 0.5
#: Free area of a tilted window as a share of the open one: the discharge coefficient of a square sash at 8 degrees is
#: 0.16 against 0.65 at 90 degrees (model SEAM in Sharpe et al.), rounded down for the reveal.
TILT_SHARE = 0.2
#: CO2 of a sleeping adult, l/h (Persily and de Jonge: about 0.0033 l/s at 1 met and 0 degC), and the share of a child.
CO2_ASLEEP = 12.0
CHILD_SHARE = 0.75
#: Water given off by a person asleep and awake, g/h.
VAPOUR_ASLEEP, VAPOUR_AWAKE = 40.0, 60.0
#: Water of a shower, of the wet towels after it, and of cooking, g per person and day (assumptions).
SHOWER, TOWELS, COOKING = 250.0, 100.0, 300.0
#: Clock times of airing by number of times a day.
AIRING_TIMES = {0: (), 1: (7.0,), 2: (7.0, 20.25), 3: (7.0, 13.0, 20.25), 4: (7.0, 13.0, 17.0, 20.25)}
#: Bedtime of adults and children, and when all get up.
BED_ADULTS, BED_CHILDREN, GET_UP = 22.5, 20.5, 6.5
#: Rough costs in EUR (assumptions; 2026: central system in an existing house 8000 to 15000, single unit 450 to 1000
#: installed): house, per dry room, per wet room, and per year for filters and service, house and per unit.
COSTS = {"fugen": (0, 0, 0, 0, 0), "stoss": (0, 0, 0, 0, 0), "kipp": (0, 0, 0, 0, 0), "abluft": (500, 250, 700, 20, 10),
         "einzel": (0, 800, 800, 0, 20), "zentral": (12000, 0, 0, 120, 0)}
#: Heat in the rooms per kWh of gas and of electricity for a heat pump (Notebook 420 (Lüftung und Wärmerückgewinnung)).
HEAT_FACTOR = {"gas": 0.9, "waermepumpe": 3.2}
#: Years and real interest rate over which the investment is spread.
LIFETIME, INTEREST = 20, 0.03

DT = 1/12                                             # h
STEPS = 288
HOURS = (np.arange(STEPS) + 0.5)*DT                   # middle of the steps
_HALLS = ("flur", "treppenhaus")
_WET = tuple(EXHAUST_SHARE)


def door_exchange(dT=DOOR_DT, width=0.9, height=2.0, cd=0.6):
    """Air exchanged through an open door by a temperature difference dT, m^3/h in each direction.

    Integrating the stack pressure over the upper half of the opening gives cd/3 w h^(3/2) sqrt(g dT/T).

    Examples
    --------
    >>> round(door_exchange())
    237
    """
    return 3600.0*cd/3.0*width*height**1.5*math.sqrt(9.81*dT/293.0)


def door_graph(rooms):
    """Doors between the heated rooms as pairs of indices; the result is a tree (see module docstring)."""
    rooms = list(rooms)
    floors = list(dict.fromkeys(r.floor for r in rooms))
    hall = {}
    for k, r in enumerate(rooms):
        if r.use in _HALLS and r.floor not in hall:
            hall[r.floor] = k
    if not hall:                                      # no hall at all: the largest living room takes its part
        k = max(range(len(rooms)), key=lambda i: (rooms[i].use == "wohnen", rooms[i].area))
        hall[rooms[k].floor] = k
    known = [f for f in floors if f in hall]
    doors = [(hall[a], hall[b]) for a, b in zip(known, known[1:], strict=False)]     # stairs
    for k, r in enumerate(rooms):
        if k in hall.values():
            continue
        h = hall.get(r.floor)
        if h is None:                                 # a storey without hall: stairs from the next one
            h = hall[min(known, key=lambda f: abs(floors.index(f) - floors.index(r.floor)))]
        next_to = {e.to for e in r.elements} | {q.name for q in rooms if any(e.to == r.name for e in q.elements)}
        if r.use in ("kueche", "wohnen") and rooms[h].name not in next_to:
            living = [j for j, q in enumerate(rooms) if j != k and q.floor == r.floor and q.use == "wohnen"
                      and q.name in next_to and rooms[h].name in {e.to for e in q.elements}]
            h = living[0] if living else h
        doors.append((k, h))
    return doors


def exhaust_inflow(flow, joints, inlets):
    """Outside air per room through joints and inlets under the negative pressure of an exhaust system.

    Solves sum(joints (dp/50)^(2/3) + inlets (dp/8)^(1/2)) = flow for the pressure dp in Pa.

    Parameters
    ----------
    flow : float
        Exhaust air, m^3/h.
    joints : ndarray
        Flow through the joints of each room at 50 Pa, m^3/h.
    inlets : ndarray
        Flow through the inlets of each room at `INLET_PRESSURE`, m^3/h.

    Returns
    -------
    inflow : ndarray
    dp : float

    Examples
    --------
    >>> q, dp = exhaust_inflow(100.0, np.array([0.0, 0.0]), np.array([40.0, 60.0]))
    >>> q.round(3).tolist(), round(dp, 3)
    ([40.0, 60.0], 8.0)
    """
    joints, inlets = np.asarray(joints, dtype=float), np.asarray(inlets, dtype=float)

    def inflow(dp):
        return joints*(dp/50.0)**JOINT_EXPONENT + inlets*math.sqrt(dp/INLET_PRESSURE)

    dp = brentq(lambda p: inflow(p).sum() - flow, 0.0, 1e4)
    return inflow(dp), float(dp)


def transfer_flows(net, doors):
    """Net air through each door that balances a surplus per room, m^3/h, positive from the first room of the pair.

    Examples
    --------
    >>> transfer_flows([30.0, 0.0, -30.0], [(0, 1), (2, 1)]).round(6).tolist()
    [30.0, -30.0]
    """
    B = np.zeros((len(net), len(doors)))
    for d, (a, b) in enumerate(doors):
        B[a, d], B[b, d] = 1.0, -1.0
    q, *_ = np.linalg.lstsq(B, np.asarray(net, dtype=float), rcond=None)
    if not np.allclose(B@q, net, atol=1e-6):
        raise ValueError("supply and exhaust air do not balance over the doors")
    return q


@dataclass
class Household:
    """Who is where, and what is released: arrays (steps, rooms), one day in steps of five minutes.

    Attributes
    ----------
    people : ndarray
        Number of people in a room.
    co2 : ndarray
        l/h.
    vapour : ndarray
        g/h.
    beds : dict
        Room index -> number of people who sleep there.
    asleep : ndarray (steps, rooms)
        True while somebody sleeps in the room.
    """

    people: np.ndarray
    co2: np.ndarray
    vapour: np.ndarray
    beds: dict
    asleep: np.ndarray


def household(rooms, persons=3, moisture=None):
    """A working day of a household with one adult at home (`Household`).

    Two adults share the first bedroom, everybody else gets the rooms for children in turn. What people, showers and
    cooking give off is filled up with plants, laundry and cleaning, spread over the floor area, to
    `moisture` in kg per day (default 2 kg per person); if they give off more, all is scaled down.
    """
    rooms, n = list(rooms), int(persons)
    if n < 1:
        raise ValueError("Es muss mindestens eine Person im Haus wohnen.")
    total = 1000.0*(2.0*n if moisture is None else float(moisture))
    if total < 0:
        raise ValueError("Die Feuchte am Tag darf nicht negativ sein.")

    def use(*names):
        return [k for k, r in enumerate(rooms) if r.use in names]

    parents = use("schlafen") or use("kind") or use("arbeiten")
    if not parents:
        raise ValueError("Für die Lüftung je Raum braucht die Gebäudedatei einzelne Räume mit Nutzung, darunter ein Schlafzimmer.")
    others = [k for k in use("schlafen", "kind") if k != parents[0]] or parents
    living = max(use("wohnen") or parents, key=lambda k: rooms[k].area)
    kitchen, bath, study = (use("kueche") or [living])[0], (use("bad") or [parents[0]])[0], (use("arbeiten") or [living])[0]
    adults = min(n, 2)
    home = [parents[0]]*adults + [others[i % len(others)] for i in range(n - adults)]
    shape = (STEPS, len(rooms))
    people, co2, vapour, asleep = np.zeros(shape), np.zeros(shape), np.zeros(shape), np.zeros(shape, dtype=bool)
    t = HOURS
    for i, bed in enumerate(home):
        child = i >= adults
        sleep = (t < GET_UP) | (t > (BED_CHILDREN if child else BED_ADULTS))
        place = np.full(STEPS, -1)
        place[sleep] = bed
        place[(t > GET_UP) & (t < 7.5)] = kitchen
        if i == 0:
            place[(t > 7.5) & (t < 17.5)] = study
        if child:
            place[(t > 14.0) & (t < 17.5)] = bed
        place[(t > 17.5) & (t < 18.5)] = kitchen if i == 0 else living
        place[(t > 18.5) & ~sleep] = living
        k = np.flatnonzero(place >= 0)
        share = CHILD_SHARE if child else 1.0
        people[k, place[k]] += 1
        co2[k, place[k]] += share*np.where(sleep[k], CO2_ASLEEP, CO2_PER_PERSON)
        vapour[k, place[k]] += share*np.where(sleep[k], VAPOUR_ASLEEP, VAPOUR_AWAKE)
        asleep[sleep, bed] = True
        # adults shower in the morning, children in the evening, ten minutes each, one after the other
        first = int(round((19.0 if child else 6.5)/DT)) + 2*(i - adults if child else i)
        vapour[np.arange(first, first + 2) % STEPS, bath] += SHOWER/(2*DT)
        vapour[np.arange(first + 2, first + 38) % STEPS, bath] += TOWELS/(36*DT)
    cook = (t > 17.5) & (t < 18.5)
    vapour[cook, kitchen] += COOKING*n
    released = vapour.sum()*DT
    if released > total:
        vapour *= total/released
    else:
        area = np.array([r.area for r in rooms])
        vapour += (total - released)/24.0*area/area.sum()
    return Household(people, co2, vapour, {k: home.count(k) for k in dict.fromkeys(home)}, asleep)


@dataclass
class AirFlows:
    """Flows that do not change over the day, m^3/h per room or door.

    Attributes
    ----------
    joints : ndarray
        Outside air through the envelope (and the same amount out again, except for what the fans take).
    inlets : ndarray
        Outside air through outside air inlets.
    supply, exhaust : ndarray
        Air of the fans into and out of each room.
    transfer : ndarray
        Net air through each door of `doors`, positive from the first room of the pair.
    recovery : float
        Efficiency of the heat recovery on the supply air.
    pressure : float
        Negative pressure of an exhaust system, Pa.
    """

    joints: np.ndarray
    inlets: np.ndarray
    supply: np.ndarray
    exhaust: np.ndarray
    transfer: np.ndarray
    doors: list
    recovery: float = 0.0
    pressure: float = 0.0

    @property
    def outside(self):
        """Outside air per room without open windows."""
        return self.joints + self.inlets + self.supply


def _shares(rooms, table):
    w = np.array([table.get(r.use, 0.0) for r in rooms])
    return w/w.sum() if w.sum() > 0 else w


def system_flows(rooms, variant, n50, level="NL"):
    """The constant flows of a variant (`AirFlows`) for heated rooms; `level` is a stage of DIN 1946-6."""
    if variant not in VARIANTS:
        raise ValueError(f"Unbekannte Art zu lüften: {variant!r}; bekannt sind {', '.join(VARIANTS)}.")
    rooms, n, doors = list(rooms), len(rooms), door_graph(rooms)
    volume, area = sum(r.volume for r in rooms), sum(r.area for r in rooms)
    envelope = np.array([sum(e.area for e in r.elements if e.to in ("outside", "unheated")) for r in rooms])
    if envelope.sum() == 0:
        envelope = np.array([r.volume for r in rooms])
    envelope = envelope/envelope.sum()
    q_inf, zero = float(infiltration_air_change(n50))*volume, np.zeros(n)
    joints = q_inf*envelope
    if variant in ("fugen", "stoss", "kipp"):
        return AirFlows(joints, zero, zero, zero, np.zeros(len(doors)), doors)
    q = nominal_air_flow(area)[level]
    dry, wet, eta = _shares(rooms, SUPPLY_SHARE), _shares(rooms, EXHAUST_SHARE), SYSTEMS[variant][0]
    if not (dry.any() and wet.any()):
        raise ValueError("Eine Lüftungsanlage braucht Wohn- oder Schlafräume für die Zuluft und Küche, Bad oder WC für die Abluft.")
    if variant == "einzel":
        own = q*(dry + wet)/2.0
        return AirFlows(joints, zero, own, own, np.zeros(len(doors)), doors, eta)
    if variant == "zentral":
        return AirFlows(joints, zero, q*dry, q*wet, transfer_flows(q*(dry - wet), doors), doors, eta)
    leak, inlet = n50*volume*envelope, q*dry
    inflow, dp = exhaust_inflow(q, leak, inlet)
    through = inlet*math.sqrt(dp/INLET_PRESSURE)
    extra = math.sqrt(q_inf**2 + q**2) - q            # what wind and stack effect still exchange
    return AirFlows(inflow - through + extra*envelope, through, zero, q*wet, transfer_flows(inflow - q*wet, doors), doors, pressure=dp)


def _window(room):
    """Clear area (m^2) and height (m) of the largest window of a room, at most one sash; (0, 0) without window."""
    areas = [e.area for e in room.elements if e.construction.kind == "window" and e.to == "outside"]
    if not areas:
        return 0.0, 0.0
    a = min(0.7*max(areas), 1.2)
    return a, min(math.sqrt(a), 1.2)


@dataclass
class RoomDay:
    """A repeating day in every heated room.

    Attributes
    ----------
    variant : str
    names : list of str
    co2, rh : ndarray (steps, rooms)
        ppm, and relative humidity as a fraction (at most 1), at the end of each step.
    corner : ndarray (steps, rooms)
        Relative humidity at the coldest corner.
    window : ndarray (steps, rooms)
        Outside air through open windows, m^3/h.
    flows : AirFlows
    home : Household
    """

    variant: str
    names: list
    co2: np.ndarray
    rh: np.ndarray
    corner: np.ndarray
    window: np.ndarray
    flows: AirFlows
    home: Household

    def _index(self, room):
        return self.names.index(room) if isinstance(room, str) else room

    def night_co2(self, room):
        """Mean CO2 while somebody sleeps in the room, ppm (nan if nobody does)."""
        k = self._index(room)
        on = self.home.asleep[:, k]
        return float(self.co2[on, k].mean()) if on.any() else math.nan

    def mould_hours(self, room):
        """Hours a day with at least 80 % relative humidity at the coldest corner."""
        return float(np.sum(self.corner[:, self._index(room)] >= MOULD_PHI_CRIT)*DT)

    def person_hours(self, limit=CO2_GUIDE["unbedenklich"]):
        """Hours a day that one person spends at more than `limit` ppm of CO2, mean over all people at home."""
        n = sum(self.home.beds.values())
        return float(np.sum(self.home.people*(self.co2 > limit))*DT/n)

    @property
    def outside_air(self):
        """Outside air of the house, mean over the day, m^3/h."""
        return float(self.flows.outside.sum() + self.window.sum(axis=1).mean())


def _airing(rooms, home, variant, airings, minutes, theta, theta_e, wind):
    """Outside air through the windows, m^3/h (steps, rooms)."""
    out = np.zeros((STEPS, len(rooms)))
    if variant not in ("stoss", "kipp"):
        return out
    openings = [_window(r) for r in rooms]
    flow = np.array([window_flow(a, h, t, theta_e, wind) if a else 0.0 for (a, h), t in zip(openings, theta, strict=True)])
    if airings not in AIRING_TIMES:
        raise ValueError(f"Stoßlüften geht hier 0- bis {max(AIRING_TIMES)}-mal am Tag.")
    if not 0 <= minutes <= 60:
        raise ValueError("Stoßlüften dauert hier höchstens 60 Minuten.")
    for clock in AIRING_TIMES[airings]:
        # share of each step in which the windows are open
        start = HOURS - DT/2
        out += np.clip(np.minimum(start + DT, clock + minutes/60.0) - np.maximum(start, clock), 0.0, None)[:, None]/DT*flow
    if variant == "kipp":
        tilt = np.array([window_flow(TILT_SHARE*a, h, t, theta_e, wind) if a else 0.0
                         for (a, h), t in zip(openings, theta, strict=True)])
        out = np.maximum(out, home.asleep*tilt)
    return out


def _periodic(systems, index, forcing):
    """Periodic solution of x' = A x + f with A = systems[index[k]] and f constant in step k; x at the end of each step."""
    n = forcing.shape[1]
    pairs = []
    for A in systems:
        big = np.zeros((2*n, 2*n))
        big[:n, :n], big[:n, n:] = A, np.eye(n)
        e = expm(big*DT)
        pairs.append((e[:n, :n], e[:n, n:]))
    P, b = np.eye(n), np.zeros(n)
    for k, i in enumerate(index):
        E, F = pairs[i]
        P, b = E@P, E@b + F@forcing[k]
    x = np.linalg.solve(np.eye(n) - P, b)
    out = np.empty_like(forcing)
    for k, i in enumerate(index):
        E, F = pairs[i]
        x = E@x + F@forcing[k]
        out[k] = x
    return out


def simulate_day(building, variant="stoss", persons=3, moisture=None, n50=None, level="NL", airings=2, minutes=10,
                 doors_closed=True, theta_e=0.0, phi_e=0.85, wind=2.0, f_rsi=0.70, closed_door=CLOSED_DOOR):
    """CO2 and humidity in every heated room over a day that repeats itself.

    Parameters
    ----------
    building : Building
    variant : str
        Key of `VARIANTS`.
    persons, moisture
        See `household`.
    n50 : float, optional
        Airtightness, 1/h; default the building's.
    level : str
        Stage of DIN 1946-6 at which the fans run: "RL", "NL" or "IL".
    airings, minutes : int, float
        How often and how long all windows are opened a day ("stoss", "kipp").
    doors_closed : bool
        Whether the doors of the bedrooms are shut at night. Bathroom and WC are always shut.
    theta_e, phi_e : float
        Outside air.
    f_rsi : float
        Temperature factor of the coldest corner.
    closed_door : float
        Air a closed door lets through in each direction, m^3/h.

    Returns
    -------
    RoomDay
    """
    rooms = [r for r in building.rooms if r.heated]
    n50 = building.n50 if n50 is None else float(n50)
    if not n50 >= 0:
        raise ValueError("n50 darf nicht negativ sein.")
    n = len(rooms)
    home = household(rooms, persons, moisture)
    fl = system_flows(rooms, variant, n50, level)
    theta = np.array([r.theta for r in rooms])
    V = np.array([r.volume for r in rooms])
    win = _airing(rooms, home, variant, airings, minutes, theta, theta_e, wind)
    shut = home.asleep if doors_closed else np.zeros_like(home.asleep)
    shut = shut | np.array([r.use in ("bad", "wc") for r in rooms])
    # steps with the same doors and windows share their matrices
    keys, index = np.unique(np.hstack([shut, win]).round(6), axis=0, return_inverse=True)
    index = np.ravel(index)
    open_door, outside = door_exchange(), fl.outside
    air = []
    for row in keys:
        closed, w = row[:n] > 0, row[n:]
        q = np.zeros((n, n))                          # q[i, j]: from room i to room j
        for (a, b), net in zip(fl.doors, fl.transfer, strict=True):
            both = closed_door if closed[a] or closed[b] else open_door
            q[a, b] += both + max(net, 0.0)
            q[b, a] += both + max(-net, 0.0)
        # what comes in goes out: to other rooms, through joints, windows and fans
        air.append((q.T - np.diag(q.sum(axis=0) + outside + w))/V[:, None])
    fresh = (outside + win)/V
    co2 = _periodic(air, index, 1000.0*home.co2/V + fresh*CO2_OUTDOOR)
    # water: air in g/m^3, and the store as the air it is in balance with
    c_sat = 1000.0*absolute_humidity(theta, 1.0)
    c_e = 1000.0*float(absolute_humidity(theta_e, phi_e))
    give, take = np.diag(1000.0*BUFFER_CAPACITY/(c_sat*BUFFER_TIME)), np.eye(n)/BUFFER_TIME
    wet = [np.block([[A - give, give], [take, -take]]) for A in air]
    c = _periodic(wet, index, np.hstack([home.vapour/V + fresh*c_e, np.zeros((STEPS, n))]))[:, :n]
    cold = theta_e + f_rsi*(theta - theta_e)
    return RoomDay(variant, [r.name for r in rooms], co2, np.minimum(c/c_sat, 1.0),
                   np.minimum(c/(1000.0*absolute_humidity(cold, 1.0)), 1.0), win, fl, home)


def yearly_heat(building, variant, months, n50=None, level="NL", airings=2, minutes=10, persons=3, wind=2.0):
    """Heat for the outside air over the heating season, kWh.

    `months` holds (mean outside temperature in degC, degree hours below the room temperature on
    heating days in Kh) for each month. In every month the windows let through what the mean temperature drives.
    """
    rooms = [r for r in building.rooms if r.heated]
    n50 = building.n50 if n50 is None else float(n50)
    fl, home = system_flows(rooms, variant, n50, level), household(rooms, persons)
    theta = np.array([r.theta for r in rooms])
    steady = float(np.sum(fl.joints + fl.inlets + fl.supply*(1.0 - fl.recovery)))
    out = 0.0
    for theta_e, degree_hours in months:
        if degree_hours > 0:
            q = steady + float(_airing(rooms, home, variant, airings, minutes, theta, theta_e, wind).sum(axis=1).mean())
            out += RHO_CP_AIR/3600.0*q*degree_hours/1000.0
    return out


def investment(rooms, variant):
    """Investment in EUR and yearly cost of filters and service in EUR/a after `COSTS`."""
    dry, wet = sum(r.use in SUPPLY_SHARE for r in rooms), sum(r.use in _WET for r in rooms)
    house, per_dry, per_wet, service, per_unit = COSTS[variant]
    return float(house + per_dry*dry + per_wet*wet), float(service + per_unit*(dry + wet))


def compare_ventilation(building, persons=3, moisture=None, n50=None, level="NL", airings=2, minutes=10,
                        doors_closed=True, climate="mittel", heating="gas", energy_price=None, electricity=ELECTRICITY_PRICE, f_rsi=None):
    """The ways to ventilate side by side: a day in January in every room, and energy and cost of a year.

    Parameters
    ----------
    building : Building
    persons, moisture, n50, level, airings, minutes, doors_closed
        See `simulate_day`.
    climate : str
        Standard year ("kalt", "mittel", "mild"); the day has the mean outside air of its January.
    heating : str
        "gas" or "waermepumpe"; how much heat a kWh gives is in `HEAT_FACTOR`.
    energy_price, electricity : float
        EUR per kWh of gas (net calorific value) or of electricity for the heat pump, and of household electricity for the fans.
    f_rsi : float, optional
        Temperature factor of the coldest corner; default that of the outside corner of the largest wall.

    Returns
    -------
    dict
        rooms (name, use, floor, beds), hour, theta_e, phi_e, n50, f_rsi, level, persons, flow (m^3/h of the fans), infiltration
        (m^3/h), guide (ppm), doors_closed, and variants: key, label, co2 and rh (lists by room over the day), rooms (night: mean
        CO2 while people sleep, peak: highest CO2, rh: mean humidity, mould: hours a day at 80 % in the corner),
        over (hours a person spends above the guide value), worst (name and night CO2 of the worst bedroom),
        outside_air (m^3/h), heat and fan (kWh/a), invest (EUR), service, energy_cost and cost (EUR/a, cost with
        the investment as annuity), pressure (Pa), inlet_share (exhaust system: share of the air that comes through the inlets),
        and the constant flows outside, exhaust (by room) and transfer (by door, m^3/h). doors are pairs of room indices.
    """
    from .planning import _corner_factor, _r, _year
    rooms = [r for r in building.rooms if r.heated]
    n50 = building.n50 if n50 in (None, "") else float(n50)
    moisture = None if moisture in (None, "") else float(moisture)
    if level not in ("RL", "NL", "IL"):
        raise ValueError(f"Unbekannte Lüftungsstufe {level!r}.")
    if heating not in HEAT_FACTOR:
        raise ValueError(f"Unbekannte Heizung {heating!r}.")
    if energy_price is None:
        energy_price = GAS_PRICE if heating == "gas" else HP_ELECTRICITY_PRICE
    heat_price = energy_price/HEAT_FACTOR[heating]
    f_rsi = _corner_factor(building) if f_rsi is None else float(f_rsi)
    c = _year(climate)
    te, pe = np.asarray(c.theta_e), np.asarray(c.phi_e)
    monthly, c_e = c.monthly_mean(), c.monthly_mean(absolute_humidity(te, pe))
    theta_e = float(monthly[0])
    phi_e = float(min(c_e[0]/absolute_humidity(theta_e, 1.0), 1.0))
    on = np.repeat(c.daily_mean_temperature() < 15.0, 24)
    # monthly_mean of a series times the hours of the month is its sum
    days = np.array([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])
    G = c.monthly_mean(np.maximum(20.0 - te, 0.0)*on)*24*days
    months = list(zip(monthly, G, strict=True))
    out, home = [], None
    for key, label in VARIANTS.items():
        try:
            d = simulate_day(building, key, persons, moisture, n50, level, airings, minutes, doors_closed, theta_e, phi_e, f_rsi=f_rsi)
        except ValueError:
            if key in ("fugen", "stoss", "kipp"):
                raise
            continue                                  # a house without kitchen, bathroom and WC gets no fans
        home = d.home
        heat = yearly_heat(building, key, months, n50, level, airings, minutes, persons)
        q = float(d.flows.exhaust.sum())
        fan = float(fan_energy(q, SYSTEMS[key][1])) if key in SYSTEMS else 0.0
        invest, service = investment(rooms, key)
        running = heat*heat_price + fan*electricity + service
        night = {k: d.night_co2(k) for k in home.beds}
        worst = max(night, key=night.get)
        fl = d.flows
        out.append({"key": key, "label": label, "co2": [_r(d.co2[::2, k], 0) for k in range(len(rooms))],
                    "rh": [_r(d.rh[::2, k], 3) for k in range(len(rooms))],
                    "rooms": [{"night": _r(night[k], 0) if k in night else None, "peak": _r(d.co2[:, k].max(), 0),
                               "rh": _r(d.rh[:, k].mean(), 3), "mould": _r(d.mould_hours(k), 1),
                               "air": _r(float(fl.outside[k] + d.window[:, k].mean()), 0)} for k in range(len(rooms))],
                    "over": _r(d.person_hours(), 1), "worst": {"name": d.names[worst], "co2": _r(night[worst], 0)},
                    "outside_air": _r(d.outside_air, 0), "heat": _r(heat, 0), "fan": _r(fan, 0), "invest": invest, "service": service,
                    "energy_cost": _r(heat*heat_price + fan*electricity, 0),
                    "cost": _r(running + invest*annuity_factor(INTEREST, LIFETIME), 0), "pressure": _r(fl.pressure, 1),
                    "transfer": [_r(v, 0) for v in fl.transfer], "outside": _r(fl.outside, 0), "exhaust": _r(fl.exhaust, 0),
                    "inlet_share": _r(float(fl.inlets.sum()/(fl.inlets.sum() + fl.joints.sum())), 2) if key == "abluft" else None})
    return {"rooms": [{"name": r.name, "use": r.use, "floor": r.floor, "beds": home.beds.get(k, 0)} for k, r in enumerate(rooms)],
            "doors": [list(d) for d in door_graph(rooms)], "hour": _r((np.arange(0, STEPS, 2) + 1)*DT, 3), "theta_e": _r(theta_e), "phi_e": _r(phi_e, 2), "n50": n50, "f_rsi": _r(f_rsi, 2),
            "level": level, "persons": int(persons), "flow": _r(nominal_air_flow(sum(r.area for r in rooms))[level], 0),
            "infiltration": _r(float(infiltration_air_change(n50))*sum(r.volume for r in rooms), 0),
            "guide": CO2_GUIDE["unbedenklich"], "doors_closed": bool(doors_closed), "variants": out}
