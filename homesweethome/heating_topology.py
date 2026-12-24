"""Experimental: other ways to connect the radiators of a house, with as much of the old pipework as possible.

`homesweethome.heat_pump_design` leaves the strands as they are and changes radiators and pipe diameters
(unless it is told to look here as well, see `joint_search`). Here the *topology* changes: which radiator hangs on which strand and in which order,
whether a one-pipe valve block or a hydraulic separator is needed at all. The radiators stay, or are first chosen
for a wanted supply temperature (`heat_pump_design.choose_radiators`), the same ones for every topology.

**Search.** A topology is a set of chains of emitters that start at the generator. From the topology of today a
beam search applies moves: split a strand, swap the tails of two strands, move one emitter, feed a strand from its
other end, replace a one-pipe block by tees, cut a one-pipe ring in two, take the separator out or put one in.

**Routing** (`Topologies.route`). Every piece of a chain takes the cheapest way through a graph of the old pipes,
each usable once, and of new pipes (Dijkstra). A new pipe runs along the axes of the house, stays out of
rooms that are closed to it and changes the storey where pipes pass the ceiling already, unless a new hole is cheaper.
A strand with a Tichelmann return keeps its pipes only as a whole. The pipes of a one-pipe ring are single ones
and serve only rings.

**Rating.** First a quick estimate: without a block the water of an emitter does not depend on the strand it hangs on, so
the friction follows from sums. The best few are balanced with `hvac.placement.heat_pump_balance`. A topology
works if every emitter gets its water, the friction stays below `constants.PIPE_FRICTION_OLD` in old and
`constants.PIPE_FRICTION_MAX` in new pipes (narrow ones are replaced) and the pumps manage it. Cost of the work and
energy over the years decide: a heat pump as in `heat_pump_design` (`heat_pump_year`, hour by hour with its back-up heater), a boiler
with `hvac.pump_control.season_factor`.

**Benefit.** The proposal is compared with the system of today and with the same system merely balanced and set
right, so that the saving of the settings is not credited to the pipework. The heat that arrives is compared at the same
supply temperature. If the generator changes (`today_source`), today runs on the old one, the two others on the new one with its price, less
the subsidy (`heating_comparison.device_cost`). The change to a heat pump is what makes better pipework pay: cooler and more water.

**Together with the radiators** (`joint_search`). The search above keeps one set of radiators. For a heat pump the supply temperature,
radiators and pipes depend on each other: the few best topologies get a full `heat_pump_design.search` each, and all designs compete.

**What is not known** is asked for or assumed; `heating_topology` returns the list of all assumptions. The largest one:
the building file does not say where radiators and pipes are, `heating3d` sketches it. Branched pipes (a tee that
feeds two strands) and emitters behind a mixer are not searched. A proposal is an idea to be checked on site, not a design.

References
----------
VDI 2073-2, Hydraulischer Abgleich.
Dijkstra (1959), A note on two problems in connexion with graphs.
"""

import copy
import heapq
import itertools
from dataclasses import dataclass, replace

import numpy as np

from .constants import (BOILER_HEAD, BOILER_MAX_FLOW, ELECTRICITY_PRICE, GAS_PRICE, HP_ELECTRICITY_PRICE, HP_HEAD, HP_MIN_FLOW,
                        KFW458_SPF_MIN, ONEPIPE_SHARE, PIPE_FRICTION_MAX, PIPE_FRICTION_OLD, RHO_WATER, VALVE_DP_MIN)
from .heating_comparison import HEATINGS, device_cost
from .heat_pump_design import COSTS as DESIGN_COSTS
from .heat_pump_design import THETA_HP, _with_choice, choose_radiators, heat_pump_year
from .heatload import heat_load
from .heating3d import _Space, _within
from .heating_form import DIAMETERS
from .hvac.heating_curve import HeatingCurve
from .hvac.hydraulics import G, M3H, Pipe
from .hvac.placement import _with_emitters, floor_levels, generator_floor, heat_pump_balance, segments
from .hvac.pump_control import season_factor, separator_temperatures, system_pumps
from .hvac.system import Strand, Tap, _tichelmann_return, circuit_problems
from .model3d import _plans
from .planning import _circuit_rows, _r, _year, heat_pump_size
from .simulation import simulate

#: Rough costs in EUR with installation (assumptions): new pipes per m of way (supply and return), a passage for
#: pipes where others pass the ceiling already and a new one, replacing a one-pipe block by tees, connecting to an old pipe,
#: taking a separator out or putting one in with a pump, a differential pressure controller, the balancing.
COSTS = {"rohr": DESIGN_COSTS["rohr"], "durchbruch_alt": 100.0, "durchbruch_neu": 600.0, "hahnblock": 250.0, "abzweig": 80.0,
         "weiche_neu": DESIGN_COSTS["speicher"], "weiche_weg": 300.0, "druckregler": DESIGN_COSTS["druckregler"],
         "abgleich": DESIGN_COSTS["abgleich"]}
#: Cost of using an old pipe elsewhere (flushing, checking), EUR/m; it only steers the way.
REUSE = 2.0
#: Name of the generator among the places.
GENERATOR = "Gerät"
#: Spreads tried, K.
SPREADS = {"waermepumpe": (5.0, 6.0, 7.0, 8.0, 10.0, 12.0), "gas": (8.0, 10.0, 12.0, 15.0, 20.0)}
#: Moves in a row, topologies kept from step to step, and topologies balanced per step.
DEPTH, BEAM, BALANCED = 3, 8, 12
#: Largest number of topologies looked at.
MOST = 6000
#: Least share by which a dearer proposal has to lower the yearly cost to be listed.
WORTHWHILE = 0.003
#: Pipes offered, inner diameter in m.
CATALOGUE = [d for d in sorted(DIAMETERS) if d >= 0.013]
#: Head in m that a pump gives at least where the calculated one leaves nothing.
WEAKEST = 0.1
#: By how much the supply temperature may exceed the wanted one, K.
TOLERANCE = 1.0
SOURCES = ("waermepumpe", "gas")


@dataclass(frozen=True)
class Topology:
    """Chains of emitter names from the generator outwards, for each whether it is a one-pipe ring, the emitters
    on a one-pipe block of a two-pipe strand, and whether there is a separator."""

    chains: tuple
    rings: tuple
    blocks: frozenset
    separator: bool


@dataclass(frozen=True)
class OldPipe:
    """A pipe of today between two places: length (m), inner diameter (m), single pipe or supply and return."""

    a: str
    b: str
    length: float
    d: float
    single: bool = False


@dataclass(frozen=True)
class NewPipe:
    """A new pipe: way in m, cost in EUR, passages through ceilings beside old pipes and new ones."""

    a: str
    b: str
    length: float
    cost: float
    beside: int
    holes: int
    points: tuple          # (x, y, storey) of the way
    room: str = ""         # where it passes the ceiling


@dataclass
class Rating:
    """A topology that was balanced; energy in kWh/a, money in EUR (`running` per year)."""

    topo: Topology
    spread: float
    items: dict
    invest: float
    energy: float
    pumps: float
    running: float
    total: float
    supply: float          # at the generator, degC
    back: float
    year: dict             # of the generator, see `Topologies.season`
    new: list
    exchanged: dict        # emitter -> (length, old d, new d)
    unused: list
    result: object
    homes: dict


class _Raised:
    """Heating curve at the generator in front of a separator through which it sends only `ratio` of the water."""

    def __init__(self, curve, ratio):
        self.curve, self.ratio, self.theta_i = curve, ratio, curve.theta_i

    def supply(self, theta_e):
        return separator_temperatures(*self.curve.supply_return(theta_e), self.ratio, 1.0)[0]


class Topologies:
    """A house with all that stays the same for every topology: load, year, places and old pipes.

    Parameters
    ----------
    building : homesweethome.building.Building
    source : {"waermepumpe", "gas"}
    costs : dict, optional
        Replaces entries of `COSTS`.
    prices : tuple of float
        Energy of the generator and electricity of the pumps, EUR/kWh.
    years : int
    pump_flow, pump_head : float, optional
        What the pump of the generator can give: m^3/h and Pa.
    flow_min : float, optional
        Least flow of the generator, m^3/h.
    room : str, optional
        Room of the generator.
    risers : dict, optional
        Storey -> room in which the pipes come up through its floor.
    closed : iterable of str
        Rooms that get no new pipes except to their own radiators.
    max_work : float
        Largest cost of the pipework.
    climate : str
    theta : float, optional
        Wanted supply temperature, degC, for which radiators are replaced.
    power, theta_hp : float, optional
        Size of the heat pump at A2/W35 in kW and its highest supply temperature, degC.
    unit : homesweethome.hvac.heat_pump.HeatPump, optional
        A product in place of the average heat pump.
    like : Topologies, optional
        Of the same house and climate, whose heat load and simulated year are used again.
    """

    def __init__(self, building, source="waermepumpe", costs=None, prices=(HP_ELECTRICITY_PRICE, ELECTRICITY_PRICE), years=20,
                 pump_flow=None, pump_head=None, flow_min=None, room=None, risers=None, closed=(), max_work=5000.0,
                 climate="mittel", theta=None, power=None, theta_hp=THETA_HP, unit=None, like=None):
        self.b, self.gas, self.costs = building, source == "gas", {**COSTS, **(costs or {})}
        self.before = building
        self.prices, self.years, self.max_work, self.closed = prices, years, max_work, set(closed)
        self.hl = like.hl if like else heat_load(building)
        self.te = building.location.theta_e
        self._year(climate, like)
        self.theta_hp, self.unit = theta_hp, unit
        self.power = power if power is not None else self.hl.phi_HL/1000 if self.gas else heat_pump_size(self.sim, self.hl.phi_HL, self.te)
        self.head = pump_head if pump_head is not None else BOILER_HEAD if self.gas else HP_HEAD
        self.flow_max = pump_flow if pump_flow is not None else \
            next(q for p, q in BOILER_MAX_FLOW if self.power <= p) if self.gas else None
        self.flow_min = flow_min if flow_min is not None else 0.0 if self.gas else HP_MIN_FLOW*self.power
        self.spreads = SPREADS[source]
        self.theta, self.choice = theta, {} if theta is None else self._radiators(theta)
        if self.choice:
            self.b = _with_choice(building, self.choice)
            rises = [(s, self.balance(self.b, s).theta_v) for s in self.spreads]
            low = min(t for _, t in rises)               # a one-pipe block of today may make every spread too warm
            self.spreads = tuple(s for s, t in rises if t <= max(theta + TOLERANCE, low + TOLERANCE))
        self._circuits()
        self._places(room, risers or {})
        self._old_pipes()
        self.tried, self._ways, self._ratings, self._flow, self._factors = 0, {}, {}, {}, {}

    # --- what stays the same ----------------------------------------------------------------------------
    def _year(self, climate, like=None):
        self.sim = like.sim if like else simulate(self.b, _year(climate))
        te = np.asarray(self.sim.theta_e)
        on = te < HeatingCurve(50, 40, self.te, 20.0).heating_limit
        self.cold, self.hours = te[on], int(on.sum())
        self.heat = float(self.sim.phi_heat.sum()/1000)
        self.demand = HeatingCurve(50, 40, self.te, 20.0).load(self.cold)

    def _radiators(self, theta):
        """Emitter -> `heat_pump_design.Option` for a supply temperature, on plain two-pipe strands."""
        plain = copy.copy(self.before)
        plain.heating = replace(plain.heating, circuits=[replace(c, strands=[replace(
            s, layout="zweirohr" if s.ring else s.layout, home=None, taps=[replace(t, onepipe=0.0) for t in s.taps])
            for s in c.strands]) for c in plain.heating.circuits])
        # the radiators are chosen for a small spread: go on cooler until the wanted supply fits this generator
        steps, choice = theta - np.arange(0.0, 11.0), None
        for c in choose_radiators(plain, steps, load=self.hl):
            if isinstance(c, str):
                choice = choice or c
                break
            choice = c
            if self.balance(_with_choice(plain, choice), 15.0 if self.gas else 7.0).theta_v <= theta + 0.5*TOLERANCE:
                break
        if isinstance(choice, str):
            raise ValueError(f"{theta:.0f} °C Vorlauf sind mit größeren Heizkörpern am selben Platz nicht zu schaffen, es scheitert am "
                             f"Raum {choice}. Bitte einen wärmeren Vorlauf wählen.")
        return choice

    def _circuits(self):
        direct = [c for c in self.b.heating.circuits if not c.mixed]
        if not direct:
            raise ValueError("Alle Heizflächen hängen hinter einem Mischer. Die Suche ordnet nur Heizkörper ohne Mischer neu.")
        self.main = max(direct, key=lambda c: len(c.emitters()))
        self.fixed = [c for c in self.b.heating.circuits if c is not self.main]
        self.tap = {t.emitter: (t, s) for s in self.main.strands for t in s.taps}
        if len(self.tap) < 2:
            raise ValueError("Mit nur einem Heizkörper gibt es nichts umzuordnen.")
        S = [s for s in self.main.strands if s.taps]
        self.names = {tuple(t.emitter for t in s.taps): s.name for s in S}
        self.start = _sorted([tuple(t.emitter for t in s.taps) for s in S], [s.ring for s in S],
                             frozenset(t.emitter for s in S if not s.ring for t in s.taps if t.onepipe), self.b.heating.separator)
        self.whole = {tuple(t.emitter for t in s.taps) for s in S if s.layout == "tichelmann"}

    def _places(self, room, risers):
        b = self.b
        self.levels = floor_levels(b)
        names = list(self.levels)
        self.plans, _, _ = _plans(b, names)
        space = _Space(b, self.plans, self.levels, names)
        spots = {}
        for r in b.rooms:
            if r.emitters:
                spots.update(space.emitters(r))
        self.room_of = {e.name: r.name for r in b.rooms for e in r.emitters}
        self.floor = generator_floor(b)
        rooms = {r.name: r for r in b.rooms}
        for name in [room, *risers.values(), *self.closed]:
            if name and name not in rooms:
                raise ValueError(f"Den Raum {name!r} gibt es im Haus nicht.")
        if room and rooms[room].floor == self.floor:
            xy, self.generator_room = self._middle(room), room
        else:
            if room:
                raise ValueError(f"Das Gerät steht im Geschoss {self.floor}, der Raum {room} liegt im Geschoss {rooms[room].floor}.")
            first = next((spots[n] for n in self.tap if spots[n].floor == self.floor), None)
            xy, self.generator_room = space.generator(self.floor, first)
        self.at = {n: (float(s.xy[0]), float(s.xy[1]), s.floor) for n, s in spots.items()}
        self.at[GENERATOR] = (float(xy[0]), float(xy[1]), self.floor)
        self.given_risers = {}
        for floor, name in risers.items():
            if not name:
                continue
            if rooms[name].floor != floor:
                raise ValueError(f"Der Raum {name} liegt nicht im Geschoss {floor}.")
            self.given_risers[floor] = tuple(self._middle(name))

    def _middle(self, room):
        from .plotting import _label_point
        plan = next(p[room] for p in self.plans.values() if room in p)
        return [float(v) for v in _label_point(plan.poly)[0]]

    def _ceilings(self, a, b):
        """The storeys whose floor lies between two storeys."""
        names = list(self.levels)
        i, k = sorted((names.index(a), names.index(b)))
        return names[i + 1:k + 1]

    def _old_pipes(self):
        self.old, self.kept_whole, self.risers = [], {}, {f: [xy] for f, xy in self.given_risers.items()}
        for s in self.main.strands:
            prev, back = GENERATOR, _tichelmann_return(s.taps) if s.layout == "tichelmann" else None
            whole = []
            for k, t in enumerate(s.taps):
                a, b = self.at[prev], self.at[t.emitter]
                for f in self._ceilings(a[2], b[2]):
                    if f not in self.given_risers:
                        xy = b[:2] if prev == GENERATOR else a[:2]
                        self.risers.setdefault(f, [])
                        if all(np.hypot(xy[0] - q[0], xy[1] - q[1]) > 0.5 for q in self.risers[f]):
                            self.risers[f].append(xy)
                if back is None:
                    self.old.append(OldPipe(prev, t.emitter, t.length, t.d, s.ring))
                else:
                    whole.append(OldPipe(prev, t.emitter, t.length, t.d))
                    if k:                        # a pair of pipes only between the radiators
                        self.old.append(OldPipe(prev, t.emitter, t.length, min(t.d, back[k - 1].diameter)))
                prev = t.emitter
            if s.ring:
                self.old.append(OldPipe(prev, GENERATOR, s.home_pipe.length, s.home_pipe.diameter, True))
            if back is not None:
                self.kept_whole[tuple(t.emitter for t in s.taps)] = whole
        self.old_length = sum(t.length for s in self.main.strands for t in s.taps) + \
            sum(s.home_pipe.length for s in self.main.strands if s.ring)

    # --- ways ---------------------------------------------------------------------------------------------
    def _closed(self, a, b, own):
        """Does the straight line between two points of one storey pass a closed room that is not `own`?"""
        polys = [p.poly for n, p in self.plans.get(a[2], {}).items() if n in self.closed and n not in own]
        if not polys:
            return False
        n = max(2, int(np.hypot(b[0] - a[0], b[1] - a[1])/0.2))
        return any(_within((a[0] + (b[0] - a[0])*k/n, a[1] + (b[1] - a[1])*k/n), poly) for poly in polys for k in range(n + 1))

    def _run(self, a, b, own):
        """Points of a way along the axes on one storey that stays out of closed rooms, or None."""
        for corner in ((b[0], a[1], a[2]), (a[0], b[1], a[2])):
            if not self._closed(a, corner, own) and not self._closed(corner, b, own):
                return [p for k, p in enumerate((a, corner, b)) if not k or p != (a, corner, b)[k - 1]]
        return None

    def new_pipe(self, a, b):
        """The cheapest new pair of pipes between two places (`NewPipe`), or None if closed rooms are in the way."""
        key = (a, b) if a < b else (b, a)
        if key not in self._ways:
            self._ways[key] = self._new_pipe(*key)
        return self._ways[key]

    def _new_pipe(self, a, b):
        p, q = self.at[a], self.at[b]
        own = {self.room_of.get(a), self.room_of.get(b)}
        man = lambda pts: sum(abs(x[0] - y[0]) + abs(x[1] - y[1]) for x, y in itertools.pairwise(pts))
        cost = self.costs
        if p[2] == q[2]:
            way = self._run(p, q, own)
            if way is None:
                return None
            n = max(man(way), 1.0)
            return NewPipe(a, b, n, n*cost["rohr"], 0, 0, tuple(way))
        ceilings, dz = self._ceilings(p[2], q[2]), abs(self.levels[p[2]] - self.levels[q[2]])
        found = []
        places = {tuple(xy) for f in ceilings for xy in self.risers.get(f, [])} | {p[:2], q[:2]}
        for x, y in places:
            beside = sum(any(np.hypot(x - r[0], y - r[1]) <= 0.5 for r in self.risers.get(f, [])) for f in ceilings)
            room = {f: next((n for n, plan in self.plans.get(f, {}).items() if _within((x, y), plan.poly)), "") for f in self.levels}
            if beside < len(ceilings) and any(room[f] in self.closed - own for f in ceilings):
                continue
            one, two = self._run(p, (x, y, p[2]), own), self._run((x, y, q[2]), q, own)
            if one is None or two is None:
                continue
            n = man(one) + man(two) + dz
            price = n*cost["rohr"] + beside*cost["durchbruch_alt"] + (len(ceilings) - beside)*cost["durchbruch_neu"]
            found.append(NewPipe(a, b, n, price, beside, len(ceilings) - beside, tuple(one + two),
                                 room[max(p[2], q[2], key=self.levels.get)]))
        return min(found, key=lambda w: w.cost, default=None)

    def route(self, topo):
        """Pipes of a topology.

        Returns
        -------
        pipes : dict
            Chain -> [(emitter, length, d or None for a new pipe)].
        homes : dict
            Ring -> (length, d or None) of the pipe back.
        new : list of NewPipe
        unused : list of OldPipe
        single : set of int
            Indices of `new` that are single pipes of a ring.
        None if closed rooms leave no way.
        """
        free, found, need, new, single, taken = list(self.old), {}, [], [], set(), set()
        for c, (chain, ring) in enumerate(zip(topo.chains, topo.rings, strict=True)):
            if chain in self.kept_whole:
                for k, e in enumerate(self.kept_whole[chain]):
                    found[c, k] = (e.length, e.d)
                    free = [f for f in free if {f.a, f.b} != {e.a, e.b}]
                taken.add(chain)
                continue
            need += [(c, k, a, b, ring) for k, (a, b) in enumerate(itertools.pairwise((GENERATOR, *chain)))]
            if ring:
                need.append((c, len(chain), chain[-1], GENERATOR, True))
        for item in list(need):                               # what lies there already
            hit = next((e for e in free if {e.a, e.b} == {item[2], item[3]} and e.single == item[4]), None)
            if hit:
                free.remove(hit)
                found[item[:2]] = (hit.length, hit.d)
                need.remove(item)
        price = lambda n: w.cost if (w := self.new_pipe(n[2], n[3])) else 1e9
        for c, k, a, b, ring in sorted(need, key=lambda n: -price(n)):
            way = self._way(a, b, [e for e in free if e.single == ring])
            if way is None:
                return None
            used, laid = way
            for e in used:
                free.remove(e)
            found[c, k] = (sum(e.length for e in used) + sum(p.length for p in laid), min((e.d for e in used), default=None))
            single |= {len(new) + i for i in range(len(laid))} if ring else set()
            new += laid
        pipes = {c: [(e, *found[c, k]) for k, e in enumerate(chain)] for c, chain in enumerate(topo.chains)}
        homes = {c: found[c, len(topo.chains[c])] for c, ring in enumerate(topo.rings) if ring}
        for chain, pieces in self.kept_whole.items():         # the pipes of a broken Tichelmann strand without a partner
            if chain not in taken:
                free.append(pieces[0])
        return pipes, homes, new, free, single

    def _way(self, a, b, free):
        """Cheapest way from a to b over unused old pipes and new ones: (old, new), or None."""
        nodes = {a, b} | {x for e in free for x in (e.a, e.b)}
        best, heap, tick = {a: 0.0}, [(0.0, 0, a, (), ())], itertools.count(1)
        while heap:
            cost, _, x, used, laid = heapq.heappop(heap)
            if x == b:
                return used, laid
            if cost > best[x] + 1e-9:
                continue
            steps = [(REUSE*e.length, e.b if e.a == x else e.a, (e,), ()) for e in free if x in (e.a, e.b) and e not in used]
            steps += [(w.cost + self.costs["abzweig"], y, (), (w,)) for y in nodes - {x} if (w := self.new_pipe(x, y))]
            for add, y, e, w in steps:
                if cost + add < best.get(y, 1e18) - 1e-9:
                    best[y] = cost + add
                    heapq.heappush(heap, (cost + add, next(tick), y, used + e, laid + w))
        return None

    # --- rating ---------------------------------------------------------------------------------------------
    def building(self, topo, pipes, homes, widths=None):
        """The house with the strands of a topology."""
        widths, strands, free = widths or {}, [], dict(self.names)
        labels = {c: free.pop(c) for c in topo.chains if c in free}
        for c in sorted((c for c in topo.chains if c not in labels), key=lambda c: -len(c)):    # a changed strand keeps its name
            old = max(free, key=lambda o: len(set(o) & set(c)), default=())
            if set(old) & set(c):
                labels[c] = free.pop(old)
        n = itertools.count(1)
        for i, chain in enumerate(topo.chains):
            old, ring = self.tap[chain[0]][1], topo.rings[i]
            if chain not in labels:
                labels[chain] = next(x for k in n if (x := f"Neuer Strang {k}".removesuffix(" 1")) not in self.names.values())
            taps = [Tap(e, length, widths.get(e, d or CATALOGUE[0]),
                        (self.tap[e][0].onepipe or ONEPIPE_SHARE) if ring else self.tap[e][0].onepipe if e in topo.blocks else 0.0,
                        self.tap[e][0].kvs) for e, length, d in pipes[i]]
            strands.append(Strand(taps, labels[chain], "einrohr" if ring else "tichelmann" if chain in self.whole else "zweirohr",
                                  old.branch_length, old.branch_d, homes[i][0] if ring else None))
        out = copy.copy(self.b)
        out.heating = replace(self.b.heating, separator=topo.separator, circuits=[
            replace(self.main, strands=strands) if c is self.main else c for c in self.b.heating.circuits])
        return out

    def balance(self, building, spread, theta_v=None):
        """`heat_pump_balance` with the values of this generator."""
        return heat_pump_balance(building, spread=spread, theta_v=theta_v, heat_load=self.hl, power=self.power,
                                 flow_min=self.flow_min, line_length=0.0 if self.gas else None)

    def season(self, o, spread=None):
        """Supply and return at the generator (degC) on the coldest day and its year: a dict with W (kWh/a), spf
        (or efficiency), spf_total (with hot water, None for a boiler) and backup_share."""
        ratio = None
        if o.separator:
            ratio = 1.0 if not self.flow_max else min(1.0, self.flow_max/o.flow_circuits)
        tv, tr = o.theta_v, o.theta_r if o.separator else o.theta_r_hp
        key = (round(tv, 2), round(tr, 2), spread, ratio)
        if key not in self._factors:
            curve = HeatingCurve(tv, tr if self.gas or spread is None else tv - spread, self.te, 20.0)
            if self.gas:
                f = season_factor(curve, self.cold, self.demand, True, ratio)
                self._factors[key] = {"W": self.heat/f, "spf": f, "spf_total": None, "backup_share": 0.0}
            else:
                self._factors[key] = heat_pump_year(self.sim, curve if ratio is None else _Raised(curve, ratio), self.b.heated_area,
                                                    self.power, self.theta_hp, self.unit)
        if ratio is not None:
            tv, tr = separator_temperatures(tv, tr, ratio, 1.0)
        return float(tv), float(tr), self._factors[key]

    def flows(self, spread):
        """Water of every emitter (m^3/s) on plain two-pipe strands, for the quick estimate."""
        if spread not in self._flow:
            plain = replace(self.start, blocks=frozenset(), rings=(False,)*len(self.start.chains))
            b = self.building(plain, {c: [(e, 5.0, 0.02) for e in ch] for c, ch in enumerate(plain.chains)}, {})
            o = self.balance(b, spread)
            self._flow[spread] = {r.emitter.name: r.flow*M3H for r in o.balance.rows}
        return self._flow[spread]

    def estimate(self, topo):
        """Quick (score in EUR, spread) of a topology, or None if it cannot work; the smaller the better."""
        routed = self.route(topo)
        if routed is None:
            return None
        pipes, _, new, _, single = routed
        base = self._work(topo, new, single, {})
        if self._effort(base) > self.max_work:
            return None
        best = None
        for spread in self.spreads:
            flow = self.flows(spread)
            total, exchange, worst = sum(flow[e] for ch in topo.chains for e in ch), 0.0, 0.0
            for c, chain in enumerate(topo.chains):
                q = np.array([flow[e] for e in chain])
                behind = np.full(len(chain), q.sum()) if topo.rings[c] else np.cumsum(q[::-1])[::-1]
                loss = 0.0
                for (_, length, d), x in zip(pipes[c], behind, strict=True):
                    R = Pipe(1.0, d).dp(x) if d else 1e9
                    if R > (PIPE_FRICTION_OLD if d else PIPE_FRICTION_MAX):
                        R = min(PIPE_FRICTION_MAX, max(R, 0.0)) if d else 0.7*PIPE_FRICTION_MAX
                        exchange += length*self.costs["rohr"] if d else 0.0
                    loss += (1 if topo.rings[c] else 2)*R*length
                worst = max(worst, loss)
            dp = worst + VALVE_DP_MIN
            if not topo.separator and (dp > 1.2*self.head or total/M3H < 0.95*self.flow_min or
                                       self.flow_max and total/M3H > 1.05*self.flow_max):
                continue
            pump = self.hours*0.5*total*dp/0.25/1000*self.prices[1]*self.years
            score = sum(base.values()) + exchange + pump
            if best is None or score < best[0]:
                best = (score, spread)
        return best

    def _work(self, topo, new, single, exchanged):
        """Cost of the work by kind, EUR."""
        cost, lost = self.costs, len(self.start.blocks - topo.blocks)
        out = {"neue_rohre": sum(w.cost*(0.5 if k in single else 1.0) + cost["abzweig"] for k, w in enumerate(new)),
               "rohrtausch": cost["rohr"]*sum(x[0] for x in exchanged.values()), "hahnblock": cost["hahnblock"]*lost,
               "weiche": cost["weiche_neu"] if topo.separator and not self.start.separator else
               cost["weiche_weg"] if self.start.separator and not topo.separator else 0.0, "abgleich": cost["abgleich"],
               "heizkoerper": sum(o.cost for o in self.choice.values())}
        return out

    @staticmethod
    def _effort(items):
        """The part of the cost that the topology decides."""
        return sum(v for k, v in items.items() if k not in ("abgleich", "druckregler", "heizkoerper"))

    def rate(self, topo, spread):
        """Balance a topology; a `Rating`, or None if it does not work."""
        key = (topo, spread)
        if key not in self._ratings:
            try:
                self._ratings[key] = self._rate(topo, spread)
            except ValueError:                                  # a one-pipe block without a solution
                self._ratings[key] = None
        return self._ratings[key]

    def _rate(self, topo, spread):
        routed = self.route(topo)
        if routed is None:
            return None
        pipes, homes, new, unused, single = routed
        before = {e: d for c in pipes for e, _, d in pipes[c]}
        widths, exchanged = {}, {}
        for _ in range(14):
            o = self.balance(self.building(topo, pipes, homes, widths), spread)
            bad = [s for s in segments(o.balance) if s["emitter"] in before and
                   s["R"] > (PIPE_FRICTION_OLD if before[s["emitter"]] else PIPE_FRICTION_MAX)]
            if not bad:
                break
            for s in bad:
                wide = next((d for d in CATALOGUE if d > s["d"] + 1e-9 and Pipe(1.0, d).dp(s["flow"]*M3H) <= PIPE_FRICTION_MAX), None)
                if wide is None:
                    return None
                widths[s["emitter"]] = wide
                if before[s["emitter"]]:
                    exchanged[s["emitter"]] = (s["length"], before[s["emitter"]], wide)
        else:
            return None
        if any(r.short for r in o.balance.rows) or self.problems(o, topo.separator) or \
                topo != self.start and self.theta is not None and o.theta_v > self.theta + TOLERANCE:
            return None
        items = self._work(topo, new, single, exchanged)
        loud = set(o.loud_valves)
        items["druckregler"] = self.costs["druckregler"]*len({(r.circuit, r.strand) for r in o.balance.rows if r.emitter.name in loud})
        invest = sum(items.values())
        if topo != self.start and self._effort(items) > self.max_work:
            return None
        supply, back, year = self.season(o, spread)
        pumps = sum(p.energy(self.hours) for p in system_pumps(o, self.gas))
        energy = year["W"]
        running = energy*self.prices[0] + pumps*self.prices[1]
        return Rating(topo, spread, items, invest, energy, pumps, running, invest + self.years*running, supply, back, year, new,
                      exchanged, unused, o, homes)

    def problems(self, o, separator):
        """Why the pumps do not manage a balanced system: list of "druck", "menge", "zu_viel", "pumpe"."""
        out = []
        if not separator:
            out += ["druck"]*(o.dp_needed > self.head) + ["menge"]*bool(o.separator)
            out += ["zu_viel"]*bool(self.flow_max and o.flow_circuits > self.flow_max)
        return out + ["pumpe"]*(not all(p.ok for p in system_pumps(o, self.gas)))

    # --- search ---------------------------------------------------------------------------------------------
    def neighbours(self, topo):
        """All topologies one move away."""
        ch, ri = list(topo.chains), list(topo.rings)
        make = lambda chains, rings: _sorted(chains, rings, topo.blocks, topo.separator)
        for e in topo.blocks:
            yield replace(topo, blocks=topo.blocks - {e})
        yield replace(topo, separator=not topo.separator)
        for i, c in enumerate(ch):
            rest, rr = ch[:i] + ch[i + 1:], ri[:i] + ri[i + 1:]
            if len(c) > 1:
                yield make(rest + [c[::-1]], rr + [ri[i]])
            for k in range(1, len(c)):
                yield make(rest + [c[:k], c[k:]], rr + [ri[i]]*2)
                if ri[i]:
                    yield make(rest + [c[:k], c[k:][::-1]], rr + [True]*2)
                    continue
                for m in range(k):                              # one emitter to another place on its strand
                    yield make(rest + [c[:m] + (c[k],) + c[m:k] + c[k + 1:]], rr + [False])
            for j, d in enumerate(ch):
                if j == i or ri[i] or ri[j]:
                    continue
                others = [x for m, x in enumerate(ch) if m not in (i, j)]
                flags = [x for m, x in enumerate(ri) if m not in (i, j)] + [False, False]
                for k in range(len(c)):
                    for m in range(1, len(d) + 1):
                        if m == len(d) or (k > 0 and i < j):
                            yield make(others + [c[:k] + d[m:], d[:m] + c[k:]], flags)
                    for m in range(len(d) + 1):
                        yield make(others + [c[:k] + c[k + 1:], d[:m] + (c[k],) + d[m:]], flags)

    def search(self, depth=DEPTH, beam=BEAM, balanced=BALANCED):
        """Beam search; returns the `Rating`s of all topologies that were balanced and work, that of today first if it does."""
        front, seen, found = [self.start], {self.start}, []
        first = self.best(self.start)
        for _ in range(depth):
            layer = {}
            for t in front:
                for n in self.neighbours(t):
                    if n in seen or len(seen) >= MOST:
                        continue
                    seen.add(n)
                    quick = self.estimate(n)
                    if quick:
                        # the estimate does not see what a block or a separator costs: compare like with like
                        layer.setdefault((bool(n.blocks), n.separator), []).append((quick[0], len(seen), n, quick[1]))
            rated = []
            for group in layer.values():
                for _, _, n, spread in sorted(group)[:max(2, balanced//len(layer))]:
                    r = self.rate(n, spread)
                    if r:
                        rated.append(r)
            found += rated
            front = [r.topo for r in sorted(rated, key=lambda r: r.total)[:beam]]
            if not front:
                break
        self.tried = len(seen)
        top = list(dict.fromkeys(r.topo for r in sorted(found, key=lambda r: r.total)))[:4] + \
            list(dict.fromkeys(r.topo for r in sorted(found, key=lambda r: r.invest)))[:2]
        found = [r for t in dict.fromkeys(top) if (r := self.best(t))]
        return ([first] if first else []) + [r for r in found if r.topo != self.start]

    def best(self, topo):
        """The `Rating` of a topology with the cheapest spread."""
        rated = [r for s in self.spreads if (r := self.rate(topo, s))]
        return min(rated, key=lambda r: r.total, default=None)

    # --- heat that arrives ----------------------------------------------------------------------------------
    def arriving(self, o, separator):
        """Heat in W that every emitter gives on the coldest day, with less water if a pump is too weak."""
        pumps = {n: p for p in system_pumps(o, self.gas) for n in p.circuits}
        weak = {n: float(p.pump.head_max(p.flow*M3H)) for n, p in pumps.items() if not p.ok}
        if not separator and o.dp_needed > self.head:
            left = (self.head - o.dp_line)/(RHO_WATER*G)
            weak |= {c.name: min(left, weak.get(c.name, left)) for c in o.building.heating.circuits if not c.mixed}
        if not weak:
            return {r.emitter.name: float(r.phi_out) for r in o.balance.rows}
        heads = {n: min(max(h, WEAKEST), o.balance.head[n]) for n, h in weak.items()}
        part = copy.copy(o.building)                              # only what the weak pumps feed: without mixers it is solved at once
        part.heating = replace(part.heating, circuits=[c for c in part.heating.circuits if c.name in heads])
        rows = [r for r in o.balance.rows if r.circuit in heads]
        net = replace(o.balance, building=part, rows=rows, flow={n: o.balance.flow[n] for n in heads}).network(head=heads).solve()
        return {r.emitter.name: min(abs(float(net.heat[r.emitter.name])), float(r.phi_out)) if r.circuit in heads else float(r.phi_out)
                for r in o.balance.rows}


def _sorted(chains, rings, blocks, separator):
    """A `Topology` without empty chains, in a fixed order; a block needs something behind it."""
    keep = sorted(((tuple(c), bool(r)) for c, r in zip(chains, rings, strict=True) if c), key=lambda t: t[0])
    ends = {c[-1] for c, r in keep if not r}
    return Topology(tuple(c for c, _ in keep), tuple(r for _, r in keep), frozenset(blocks) - ends, separator)


# --- for the page ---------------------------------------------------------------------------------------------
def _list(names):
    names = list(names)
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " und " + names[-1]


def _m(x):
    return f"{x:.1f}".replace(".", ",") + " m"


def _changes(T, r):
    """What a rating changes against today, as a list of {kind, title, text, cost}."""
    out, topo, rows = [], r.topo, r.result.building.heating.circuits
    strands = next(c for c in rows if c.name == T.main.name).strands
    say = lambda kind, title, text, cost=0.0: out.append({"kind": kind, "title": title, "text": text, "cost": _r(cost, 0)})
    place = lambda n: ("Gerät" if n == GENERATOR else n)
    for e in sorted(T.start.blocks - topo.blocks):
        say("hahnblock", f"Hahnblock bei {e} ausbauen", "Zwei T-Stücke ersetzen ihn. Der Heizkörper hängt dann an zwei Rohren, und dahinter "
            "kommt wieder so warmes Wasser an wie davor.", T.costs["hahnblock"])
    if T.start.separator != topo.separator:
        if topo.separator:
            say("weiche", "Weiche mit eigener Heizkreispumpe einbauen", "Sie trennt die Wassermenge des Geräts von der der Heizkreise.", r.items["weiche"])
        else:
            say("weiche", "Weiche ausbauen", "Die Pumpe im Gerät schafft diese Verrohrung allein. Rücklauf kann sich dann nicht mehr in den Vorlauf mischen.",
                r.items["weiche"])
    single = T.route(topo)[4]
    for k, w in enumerate(r.new):
        a, b = (w.a, w.b) if w.a == GENERATOR or w.b != GENERATOR else (w.b, w.a)
        how = "auf demselben Geschoss" if not w.beside + w.holes else \
            ("durch die Decke, wo schon Rohre durchgehen" if not w.holes else "mit einem neuen Durchbruch durch die Decke") + \
            (f" (Raum {w.room})" if w.room else "")
        say("neu", f"Neues Rohr: {place(a)} bis {place(b)}", f"{_m(w.length)} {'als einzelnes Rohr' if k in single else 'Vor- und Rücklauf'}, {how}.",
            w.cost*(0.5 if k in single else 1.0) + T.costs["abzweig"])
    for e, (length, old, new) in r.exchanged.items():
        say("tausch", f"Dickeres Rohr vor {e}", f"{_m(length)} mit {1000*new:.0f} statt {1000*old:.0f} mm innen, sonst rauscht es.", length*T.costs["rohr"])
    for e in r.unused:
        say("still", f"Rohr stilllegen: {place(e.a)} bis {place(e.b)}", f"{_m(e.length)}, an beiden Enden abtrennen und entleeren.")
    if r.items.get("druckregler"):
        say("regler", "Differenzdruckregler", f"An {_list(sorted({x.strand for x in r.result.balance.rows if x.emitter.name in r.result.loud_valves}))}, "
            "sonst können Ventile pfeifen.", r.items["druckregler"])
    swap = {k: x for k, x in T.choice.items() if x.action != "bleibt"}
    if swap:
        say("heizkoerper", "Heizkörper tauschen", "; ".join(f"{k}: {x.emitter.description}" for k, x in swap.items()) + ".", r.items["heizkoerper"])
    say("abgleich", "Hydraulischer Abgleich", "Alle Ventile und die Pumpen neu einstellen.", r.items["abgleich"])
    order = []
    for s in strands:
        chain = tuple(t.emitter for t in s.taps)
        same = chain in T.names and all((t.emitter in topo.blocks) == (t.emitter in T.start.blocks) for t in s.taps)
        order.append({"name": s.name, "emitters": list(chain), "same": bool(same), "ring": s.ring})
    return out, order


def _state(T, o, separator, spread, pumps, invest, supply, back, year, heat, device=None):
    """One column of the comparison before and after; `device` as from `heating_comparison.device_cost`, if the generator changes."""
    energy = year["W"]
    care = device["maintenance"] if device else 0.0
    net = device["net"] - device["work"] if device else 0.0              # price of the device less the subsidy for it and the work
    running = energy*T.prices[0] + (pumps or 0.0)*T.prices[1]
    return {"supply": _r(supply), "back": _r(back), "theta_v": _r(o.theta_v), "spread": _r(spread), "flow": _r(1000*o.flow_circuits, 0),
            "heat": _r(sum(heat.values()), 0), "factor": _r(year["spf"], 3), "spf_total": None if year["spf_total"] is None else _r(year["spf_total"], 2), "backup_share": _r(year["backup_share"], 3), "source": "gas" if T.gas else "waermepumpe", "energy": _r(energy, 0), "pumps": None if pumps is None else _r(pumps, 0),
            "energy_cost": _r(energy*T.prices[0], 0), "pumps_cost": _r((pumps or 0.0)*T.prices[1], 0),
            "running": _r(running, 0), "invest": _r(invest, 0), "device": None if device is None else {k: _r(v, 2 if k == "rate" else 0) if k != "label" else v for k, v in device.items()} | {"paid": _r(net, 0)},
            "total": _r(invest + net + T.years*(running + care), 0), "problems": T.problems(o, separator)}


def _today(T, spread, theta_today, pump_power, device=None):
    """The system as it is: balanced, nothing replaced, with the supply and pump power that were read off, if given."""
    o = T.balance(T.before, spread)
    need = o.theta_v
    if theta_today is not None:
        o = T.balance(T.before, spread, theta_today)
    supply, back, year = T.season(o, spread)
    own = system_pumps(o, T.gas)
    pumps = pump_power*T.hours/1000 if pump_power is not None else sum(p.energy(T.hours) for p in own) if all(p.ok for p in own) else None
    return o, need, _state(T, o, T.start.separator, spread, pumps, 0.0, supply, back, year, T.arriving(o, T.start.separator), device)


def _drawing(T, r=None):
    """Pipes of today (`r` None) or of a rating for the floor plans: a, b, points, state."""
    out = []
    def old(e, state):
        w = T._run(T.at[e.a], T.at[e.b], set(T.room_of.values())) if T.at[e.a][2] == T.at[e.b][2] else None
        if w is None:                                         # over the storeys: at the emitter, as in `heating3d`
            a, b = (T.at[e.a], T.at[e.b]) if e.a != GENERATOR else (T.at[e.b], T.at[e.a])
            f = max(a[2], b[2], key=T.levels.get)
            x, y = T.given_risers.get(f, a[:2])
            every = set(T.room_of.values()) | T.closed
            w = T._run(a, (x, y, a[2]), every) + T._run((x, y, b[2]), b, every)
        out.append({"a": e.a, "b": e.b, "state": state, "points": [[_r(x, 2), _r(y, 2), f] for x, y, f in w]})
    unused = [] if r is None else r.unused
    for e in {(p.a, p.b): p for p in [*T.old, *itertools.chain(*T.kept_whole.values())]}.values():
        gone = any({u.a, u.b} == {e.a, e.b} for u in unused)
        old(e, "still" if gone else "tausch" if r and e.b in r.exchanged and not gone else "bleibt")
    for w in [] if r is None else r.new:
        out.append({"a": w.a, "b": w.b, "state": "neu", "points": [[_r(x, 2), _r(y, 2), f] for x, y, f in w.points]})
    return out


def _change(T, o, spread, choice):
    """What `apply_topology` needs: balance, spread and the options of the radiators."""
    name = T.main.name
    main = next(c for c in o.building.heating.circuits if c.name == name)
    return {"circuit": name, "theta_v": _r(o.theta_v), "theta_r": _r(o.theta_v - spread), "separator": bool(o.building.heating.separator),
            "emitters": {k: {"free": True} if x.action == "frei" else x.spec for k, x in choice.items() if x.action != "bleibt"},
            "strands": [{"name": s.name, "layout": s.layout, "home": None if s.home is None else _r(s.home, 2), "branch_length": s.branch_length, "branch_d": s.branch_d,
                         "taps": [{"emitter": t.emitter, "length": _r(t.length, 2), "d": t.d, "onepipe": t.onepipe, "kvs": t.kvs} for t in s.taps]}
                        for s in main.strands]}


# --- together with the radiators of a heat pump ------------------------------------------------------------------
class Way:
    """Another way to connect the radiators as `heat_pump_design.search` needs it: building, cost (EUR) and fresh (emitters behind new pipes)."""

    def __init__(self, T, topo, rated):
        self.T, self.topo = T, topo
        pipes, self.homes, self.new, self.unused, single = T.route(topo)
        self.fresh = frozenset(e for p in pipes.values() for e, _, d in p if not d)
        found = {t.emitter: t.d for c in rated.result.building.heating.circuits if c.name == T.main.name for s in c.strands for t in s.taps}
        self.building = T.building(topo, pipes, self.homes, {e: found[e] for e in self.fresh})
        self.items = T._work(topo, self.new, single, {})
        self.cost = T._effort(self.items)

    def rating(self, d):
        """The `Rating` of a design, for the words and the drawing."""
        swapped = {p["emitter"]: (p["length"], p["old"], p["new"]) for p in d.pipes}
        return Rating(self.topo, d.spread, self.items, d.invest, d.electricity, d.pumps, d.running, d.total, d.theta_v, d.result.theta_r, {},
                      self.new, swapped, self.unused, d.result, self.homes)

    def as_dict(self, d):
        """cost, changes (without radiators, exchanged pipes and balancing, which the design names), strands, new_length, kept, drawing."""
        r = self.rating(d)
        changes, strands = _changes(self.T, r)
        free = sum(e.length for e in self.unused) + sum(x[0] for x in r.exchanged.values())
        return {"cost": _r(self.cost, 0), "changes": [c for c in changes if c["kind"] in ("hahnblock", "weiche", "neu", "still")], "strands": strands,
                "new_length": _r(sum(w.length for w in self.new)), "kept": _r(max(0.0, 1.0 - free/self.T.old_length), 2), "drawing": _drawing(self.T, r),
                "touched": sorted({w.b if w.a == GENERATOR else w.a for w in self.new} | (self.T.start.blocks - self.topo.blocks))}

    def change(self, d):
        return _change(self.T, d.result, d.spread, d.choice)


def ways(building, first, theta_max, power, head, flow_min, theta_hp, unit, prices, years, costs=None, most=3, **options):
    """Topologies worth a search of their own for radiators: (`Topologies`, list of `Way`, number looked at).

    Two searches as in `heating_topology`, with the radiators of today and with those for `theta_max`. Of each the best two that
    beat the topology of today over the years are taken, so a house with good pipework costs no more time.
    """
    keys = dict(costs=costs, prices=prices, years=years, pump_head=head, flow_min=flow_min, power=power, theta_hp=theta_hp, unit=unit, **options)
    T = Topologies(building, like=first, **keys)
    topos, tried = {}, 0
    for theta in (None, theta_max):
        try:
            S = T if theta is None else Topologies(building, like=first, theta=theta, **keys)
        except ValueError:                                                     # no radiators for this supply
            continue
        found = S.search()
        tried += S.tried
        keep = next((r for r in found if r.topo == S.start), None)
        good = sorted((r for r in found if r.topo != S.start and (keep is None or r.total < keep.total - 1.0)), key=lambda r: r.total)
        for r in list({r.topo: r for r in reversed(good)}.values())[::-1][:2]:
            topos.setdefault(r.topo, r)
    return T, [Way(T, t, r) for t, r in list(topos.items())[:most]], tried


def joint_search(building, keys, room=None, risers=None, closed=(), max_work=5000.0, costs=None):
    """Supply temperature, radiators and pipes of a heat pump together (experimental).

    `heat_pump_design.search` runs for the strands of today and for each of the `ways`; all designs compete.

    Parameters
    ----------
    building : Building
    keys : dict
        Keywords of `heat_pump_design.search`.
    room, risers, closed, max_work
        As in `heating_topology`.
    costs : dict, optional
        Replaces entries of `COSTS`.

    Returns
    -------
    (heat_pump_design.Search, dict)
        The search with the common Pareto front, and tried, ways, small, cheap, plans, places and today as `heat_pump_design` returns them.
    """
    from .heat_pump_design import _front, search
    if set(costs or {}) - set(COSTS) or any(not float(v) >= 0 for v in (costs or {}).values()) or not float(max_work) >= 0:
        raise ValueError("Kosten dürfen nicht negativ oder unbekannt sein.")
    s = search(building, **keys)
    c = {**DESIGN_COSTS, **(keys.get("costs") or {})}
    own = {"rohr": c["rohr"], "weiche_neu": c["speicher"], "druckregler": c["druckregler"], "abgleich": c["abgleich"], **(costs or {})}
    pump_price = keys["household_price"] if keys.get("household_price") is not None else keys["price"]
    T, found, tried = ways(building, s, keys["theta_max"], s.power, keys["head"], keys["flow_min"], keys["theta_hp"], keys["unit"],
                           (keys["price"], pump_price), keys["years"], own, room=room or None, risers={k: v for k, v in (risers or {}).items() if v},
                           closed=closed or (), max_work=float(max_work))
    old, every, limit = s, list(s.every), s.limit
    for w in found:
        try:
            x = search(w.building, **{**keys, "power": None if keys["unit"] else s.power}, like=s, way=w)
        except ValueError:
            continue
        every += x.every
        limit = min(limit, x.limit, key=lambda t: 1e3 if t[0] is None else t[0])
    was = (old.small, old.cheap)
    front, small, cheap = _front(every, keys["theta_max"], keys["theta_hp"])
    gain = lambda a, b: None if a is None or b is None else {"total": _r(a.total - b.total, 0), "invest": _r(a.invest - b.invest, 0),
                                                            "running": _r(a.running - b.running, 0), "other": b.way is not None}
    return replace(s, designs=front, small=small, cheap=cheap, limit=limit, every=every), {
        "tried": tried, "ways": len(found), "small": gain(was[0], small), "cheap": gain(was[1], cheap), **_places(T), "today": {"drawing": _drawing(T)}}


def _places(T):
    """Floor plans (storey -> rooms with their outline) and places of the radiators for the page."""
    return {"plans": {f: [{"name": n, "poly": [[_r(x, 2), _r(y, 2)] for x, y in p.poly]} for n, p in plan.items()] for f, plan in T.plans.items()},
            "places": {n: [_r(x, 2), _r(y, 2), f] for n, (x, y, f) in T.at.items() if n in T.tap or n == GENERATOR}}


def _assumptions(T, given):
    """Every value the search rests on: {what, value, origin ("angegeben", "Gebäudedatei" or "angenommen"), why}."""
    out = []
    def add(key, what, value, why, origin=None):
        origin = origin or ("angegeben" if given.get(key) else "angenommen")
        out.append({"key": key, "what": what, "value": value, "origin": origin, "why": "Von Ihnen eingetragen." if origin == "angegeben" else why})
    f = lambda x, unit, k=0: (f"{x:,.{k}f}".replace(",", " ").replace(".", ",").replace(" ", ".") + " " + unit).strip()
    add("room", "Platz des Geräts", f"{T.generator_room or 'Keller'} ({T.floor})", "Aus dem Geschoss in der Gebäudedatei, bevorzugt ein unbeheizter Raum oder der Flur.")
    for floor in list(T.levels)[1:]:
        if T.risers.get(floor):
            known = floor in T.given_risers
            rooms = dict.fromkeys(next((n for n, p in T.plans.get(floor, {}).items() if _within(xy, p.poly)), "") for xy in T.risers[floor])
            add("risers", f"Rohre kommen ins {floor}", _list([r for r in rooms if r] or ["unbekannt"]),
                "Geschätzt: Der Strang wechselt das Geschoss bei dem Heizkörper, der vor ihm liegt.",
                "angegeben" if known else "angenommen")
    add("spots", "Platz der Heizkörper", "unter den Fenstern", "Die Gebäudedatei nennt nur den Raum. Jeder Meter neues Rohr hängt daran.", "angenommen")
    add("pipes", "Länge und Durchmesser der alten Rohre", f(T.old_length, "m Weg"), "Vor dem Umbau nachmessen, in alten Häusern sind Zeichnungen selten.", "Gebäudedatei")
    add("closed", "Räume ohne neue Rohre", _list(sorted(T.closed)) if T.closed else "keine", "Ohne Angabe darf jeder Raum neue Rohre bekommen.")
    if T.gas:
        add("pump_flow", "Größte Wassermenge der Gerätepumpe", f(1000*T.flow_max, "l/h"), "Üblich für Gas-Brennwertgeräte dieser Leistung.")
    else:
        add("pump_flow", "Größte Wassermenge der Gerätepumpe", "reicht" if T.flow_max is None else f(1000*T.flow_max, "l/h"), "Bei der Auslegung wird die Pumpe passend gewählt.")
    add("pump_head", "Restförderhöhe der Gerätepumpe", f(T.head/(RHO_WATER*G), "m", 1), "Üblicher Wert, steht im Datenblatt.")
    if not T.gas:
        add("flow_min", "Mindestwassermenge der Wärmepumpe", f(1000*T.flow_min, "l/h"), "80 l/h je kW Leistung.")
    add("theta", "Vorlauf nach dem Umbau", f(given["theta"], "°C") if given.get("theta") else "Heizkörper bleiben, der Vorlauf ergibt sich",
        "Mit gewünschtem Vorlauf werden zu kleine Heizkörper getauscht.")
    add("theta_today", "Vorlauf heute am kältesten Tag", f(given["theta_today"], "°C") if given.get("theta_today") else "so warm wie nötig",
        "Ohne Angabe zählt nur, was die Heizkörper mindestens brauchen. Ist die Heizung heute heißer eingestellt, ist die Ersparnis größer.")
    add("pump_power", "Strom der Heizungspumpen heute", f(given["pump_power"], "W") if given.get("pump_power") else "moderne, richtig eingestellte Pumpen",
        "Eine alte Pumpe braucht mehr. Auch dann ist die Ersparnis größer.")
    add("abgleich", "Abgleich heute", "abgeglichen", "Damit der Nutzen des Umbaus nicht mit dem des Abgleichs vermischt wird.", "angenommen")
    add("costs", "Neue Rohre", f(T.costs["rohr"], "€ je m Weg"), "Vor- und Rücklauf auf der Wand, grober Richtwert.")
    add("holes", "Deckendurchbruch", f"{f(T.costs['durchbruch_neu'], '€')} neu, {f(T.costs['durchbruch_alt'], '€')} neben alten Rohren", "Grober Richtwert, ohne Statik.")
    add("other", "Weitere Arbeiten", f"Hahnblock {f(T.costs['hahnblock'], '€')}, Weiche ausbauen {f(T.costs['weiche_weg'], '€')}, neu {f(T.costs['weiche_neu'], '€')}, Abgleich {f(T.costs['abgleich'], '€')}",
        "Grobe Richtwerte, bitte Angebote einholen.", "angenommen")
    return out


def _device_assumptions(new, old, source, devices, today_price, before):
    euro = lambda x: f"{x:,.0f}".replace(",", ".") + " €"
    row = lambda key, what, value, why, given=False: {"key": key, "what": what, "value": value, "origin": "angegeben" if given else "angenommen", "why": why}
    out = [row("device", f"Neues Gerät ({new['label']})", f"{euro(new['invest'])}, Wartung {euro(new['maintenance'])} im Jahr", "Mit Einbau, grober Richtwert.",
               HEATINGS[source]["invest"] != new["invest"]),
           row("old_device", f"Altes Gerät ({old['label']})", f"Wartung {euro(old['maintenance'])} im Jahr", "Läuft im Vergleich ohne Reparatur weiter.")]
    if new["rate"]:
        out.append(row("funding", "Förderung (KfW 458)", f"{100*new['rate']:.0f} %".replace(".", ","), "Wie im Werkzeug „Heizungen im Vergleich“ eingestellt."))
    out.append(row("today_price", "Energiepreise", "bleiben gleich", "Der CO₂-Preis dürfte Gas verteuern. „Heizungen im Vergleich“ rechnet das mit."))
    return out + [row("old_pump", "Pumpe des alten Geräts", "übliche Werte", "Wassermenge und Förderhöhe oben gelten für das neue Gerät.")]


def heating_topology(building, source="waermepumpe", radiators=None, climate="mittel", price=None, household_price=ELECTRICITY_PRICE,
                     years=20, costs=None, pump_flow=None, pump_head=None, flow_min=None, room=None, risers=None, closed=(),
                     theta=None, theta_today=None, pump_power=None, max_work=5000.0, most=4,
                     today_source=None, today_price=None, devices=None, funding=None):
    """Experimental search for a better topology, as a dict for the Hauslabor page.

    Everything that is None is assumed; the assumptions are part of the result.

    Parameters
    ----------
    building : Building
        With emitters and heating circuits.
    source : {"waermepumpe", "gas"}
    radiators : dict, optional
        Room -> emitters in place of those of the file (`renovation`).
    climate : str
    price, household_price : float
        Energy of the generator (EUR/kWh, gas per H_i) and electricity of the pumps.
    years : int
    costs : dict, optional
        Replaces entries of `COSTS`.
    pump_flow, flow_min : float, optional
        Largest and least flow of the generator, l/h.
    pump_head : float, optional
        Lift its pump has left, m of water.
    room : str, optional
        Room of the generator.
    risers : dict, optional
        Storey -> room in which the pipes come up through its floor.
    closed : list of str
        Rooms without new pipes.
    theta : float, optional
        Wanted supply temperature on the coldest day, degC: radiators that are too small are replaced. Default: all stay.
    theta_today, pump_power : float, optional
        Supply temperature on the coldest day (degC) and power of all heating pumps (W), as read off today.
    max_work : float
        Largest cost of the pipework without balancing, EUR.
    most : int
        Largest number of proposals.
    today_source : {"waermepumpe", "gas"}, optional
        Generator of today, if `source` replaces it; default the same one, which stays. pump_flow, pump_head and flow_min then belong to
        the new one, theta_today and pump_power to that of today.
    today_price : float, optional
        Its energy, EUR/kWh.
    devices : dict, optional
        Source -> {"invest", "maintenance"} in place of `heating_comparison.HEATINGS`.
    funding : dict, optional
        Further keywords of `heating_comparison.device_cost`: subsidy, date, owner_occupier, ...

    Returns
    -------
    dict
        tried (topologies looked at), source, phi_HL (W), years, floor, levels, rooms_heat, separator_file, prices, hours;
        today: state, circuits, theta_need, narrow (pipes with too much friction), strands and drawing;
        keep (the topology of today with only what is necessary, or None if it cannot be made to work); why: what its pumps do not manage then;
        radiators (name, old, new, cost of those replaced for `theta`);
        proposals, the best over the years first; if none beats `keep`, only the best one with worth False: tags ("guenstig", "klein"), state, items (EUR), changes, strands, new_length,
        kept (share of the old pipes in use), beside and holes (passages through ceilings), circuits, drawing, change (for
        `apply_topology`) and benefit: heat (W more at the same supply), heat_topology (the part that the pipes bring, not new radiators), supply (K), running, energy_cost, pumps_cost (EUR/a saved
        against today), settings (part of `running` that balancing alone brings), invest_extra and avoided (EUR against `keep`), payback (years or None), total
        (EUR over the years against today) and rooms (heat before and after). A state has supply, back (generator), theta_v, flow,
        heat, source, factor, spf_total (with hot water), backup_share, energy, pumps, energy_cost, pumps_cost, running, invest, total, problems and
        device (`heating_comparison.device_cost` with paid, the price less the subsidy for device and work; None if the generator stays);
        switched (does the generator change), renew (EUR for a new device of the old kind, None if it stays), spf_min (for the subsidy);
        plans (storey -> rooms with their outline), places, risers, mixers (names of mixing circuits that are no longer
        needed) and assumptions.
    """
    if source not in SOURCES:
        raise ValueError(f"Unbekannter Wärmeerzeuger {source!r}.")
    if building.heating is None:
        raise ValueError("Das Haus nennt noch keine Heizkreise.")
    issues = circuit_problems(building)
    if issues:
        raise ValueError("Die Heizkreise passen nicht zu den Räumen: " + "; ".join(issues))
    given = lambda v: None if v in (None, "") else float(v)
    pump_flow, pump_head, flow_min, theta, theta_today, pump_power = map(given, (pump_flow, pump_head, flow_min, theta, theta_today, pump_power))
    before = today_source or source
    if before not in SOURCES:
        raise ValueError(f"Unbekannter Wärmeerzeuger {before!r}.")
    switched, tariff = before != source, {"gas": GAS_PRICE, "waermepumpe": HP_ELECTRICITY_PRICE}
    price = tariff[source] if price is None else float(price)
    today_price = price if not switched else tariff[before] if today_price is None else float(today_price)
    if set(devices or {}) - set(SOURCES):
        raise ValueError("Unbekannter Wärmeerzeuger in den Gerätekosten.")
    cost_of = lambda key, work=0.0: device_cost(key, work, **(devices or {}).get(key, {}), **(funding or {}))
    if any(v is not None and not v > 0 for v in (pump_flow, pump_head, flow_min, pump_power, price, today_price, float(household_price))):
        raise ValueError("Wassermenge, Förderhöhe, Leistung und Preise müssen größer als null sein.")
    if theta_today is not None and not 30 <= theta_today <= 90:
        raise ValueError("Der Vorlauf heute muss zwischen 30 und 90 °C liegen.")
    if theta is not None and not 35 <= theta <= 75:
        raise ValueError("Der gewünschte Vorlauf muss zwischen 35 und 75 °C liegen.")
    if not 1 <= int(years) <= 40:
        raise ValueError("Bitte 1 bis 40 Jahre betrachten.")
    unknown = set(costs or {}) - set(COSTS)
    if unknown or any(not float(v) >= 0 for v in (costs or {}).values()) or not float(max_work) >= 0:
        raise ValueError("Kosten dürfen nicht negativ sein." if not unknown else f"Unbekannte Kosten: {', '.join(sorted(unknown))}.")
    lph = lambda q: None if q is None else q/1000
    T = Topologies(_with_emitters(building, radiators), source, costs, (price, float(household_price)), int(years), lph(pump_flow),
                   None if pump_head is None else pump_head*RHO_WATER*G, lph(flow_min), room or None,
                   {k: v for k, v in (risers or {}).items() if v}, closed or (), float(max_work), climate, theta)
    found = T.search()
    keep = found[0] if found and found[0].topo == T.start else None
    others = sorted((r for r in found if r.topo != T.start), key=lambda r: r.total)
    why = [] if keep else sorted({x for q in T.spreads for x in T.problems(T.balance(T.b, q), T.start.separator)})
    others = [r for r in others if keep is None or abs(r.total - keep.total) > 1.0 or r.new or r.unused]     # no ring run backwards
    better = [r for r in others if keep is None or r.total < keep.total - 1.0]
    front = []
    for r in better or others[:1]:                                          # each cheaper to build than all that are better in the long run
        if not front or r.invest < min(x.invest for x in front) - 1.0:
            front.append(r)
    front = front[:most]
    old = T if not switched else Topologies(T.before, before, costs, (today_price, float(household_price)), int(years), room=room or None,
                                            climate=climate, like=T)
    usual = keep if not switched else old.best(old.start)               # today is set as well as it can be
    spread = usual.spread if usual else 15.0 if old.gas else 7.0
    o, need, today = _today(old, spread, theta_today, pump_power, {**cost_of(before), "invest": 0.0, "net": 0.0, "work": 0.0, "subsidy": 0.0, "rate": 0.0} if switched else None)
    names = {r.name: r for r in T.hl.rooms}

    def as_dict(r):
        supply_heat = T.arriving(r.result, r.topo.separator)
        state = _state(T, r.result, r.topo.separator, r.spread, r.pumps, r.invest, r.supply, r.back, r.year, supply_heat,
                       cost_of(source, r.invest) if switched else None)
        care = state["device"]["maintenance"] - today["device"]["maintenance"] if switched else 0.0
        spent = state["invest"] + (state["device"]["paid"] if switched else 0.0)
        same = T.balance(T.before, r.spread, r.result.theta_v)                    # today with the supply of the proposal
        cooler = T.arriving(same, T.start.separator)
        swapped = cooler if not T.choice else T.arriving(T.balance(T.b, r.spread, r.result.theta_v), T.start.separator)
        rooms = {}
        for n, q in supply_heat.items():
            x = rooms.setdefault(T.room_of[n], [0.0, 0.0])
            x[0] += cooler[n]
            x[1] += q
        saved = today["running"] - state["running"]
        only = today["running"] - keep.running if keep else None
        extra = state["invest"] - (keep.invest if keep else 0.0)
        gain = (keep.running if keep else today["running"]) - r.running
        changes, strands = _changes(T, r)
        free = sum(e.length for e in r.unused) + sum(x[0] for x in r.exchanged.values())
        return {"tags": [], "worth": r in better, "state": state, "items": {k: _r(v, 0) for k, v in r.items.items()}, "changes": changes, "strands": strands,
                "new_length": _r(sum(w.length for w in r.new)), "exchanged": _r(sum(x[0] for x in r.exchanged.values())),
                "kept": _r(max(0.0, 1.0 - free/T.old_length), 2), "beside": sum(w.beside for w in r.new), "holes": sum(w.holes for w in r.new),
                "circuits": _circuit_rows(r.result), "drawing": _drawing(T, r), "change": _change(T, r.result, r.spread, T.choice),
                "touched": sorted({w.b if w.a == GENERATOR else w.a for w in r.new} | set(r.exchanged) | (T.start.blocks - r.topo.blocks)),
                "mixers": [c.name for c in r.result.building.heating.circuits if c.mixed and r.result.theta_v <= c.theta_v + 2.0],
                "benefit": {"heat": _r(sum(supply_heat.values()) - sum(cooler.values()), 0),
                            "heat_topology": _r(sum(supply_heat.values()) - sum(swapped.values()), 0), "supply": _r(today["supply"] - state["supply"]),
                            "running": _r(saved, 0), "energy_cost": _r(today["energy_cost"] - state["energy_cost"], 0),
                            "pumps_cost": _r(today["pumps_cost"] - state["pumps_cost"], 0) if today["pumps"] is not None else None,
                            "settings": None if only is None else _r(only, 0), "topology": _r(gain, 0),
                            "invest_extra": None if keep is None else _r(extra, 0),
                            "payback": _r(spent/(saved - care)) if saved - care > 0.5 and spent/(saved - care) <= 100 else None,
                            "total": _r(today["total"] - state["total"], 0), "against_keep": None if keep is None else _r(keep.total - r.total, 0),
                            "rooms": [{"room": k, "need": _r(names[k].phi_HL, 0) if k in names else None, "before": _r(a, 0), "after": _r(b, 0)}
                                      for k, (a, b) in rooms.items()]}}

    proposals = [as_dict(r) for r in front]
    if better:
        proposals[0]["tags"].append("guenstig")
        min(proposals, key=lambda p: p["state"]["invest"])["tags"].append("klein")
    asked = {"room": room, "pump_flow": pump_flow, "pump_head": pump_head, "flow_min": flow_min, "theta": theta, "theta_today": theta_today,
             "pump_power": pump_power, "closed": closed, "costs": "rohr" in (costs or {}), "holes": "durchbruch_neu" in (costs or {})}
    old_strands = [{"name": s.name, "emitters": [t.emitter for t in s.taps], "ring": s.ring, "same": True} for s in T.main.strands]
    names_old = {e.name: e.description for x in building.rooms for e in x.emitters}
    return {"radiators": [{"name": k, "old": names_old.get(k, ""), "new": x.emitter.description, "cost": _r(x.cost, 0)} for k, x in T.choice.items() if x.action != "bleibt"],
            "tried": T.tried, "source": source, "switched": switched, "renew": _r(cost_of(before)["net"], 0) if switched else None, "spf_min": KFW458_SPF_MIN, "phi_HL": _r(T.hl.phi_HL, 0), "power": _r(T.power), "years": int(years), "hours": T.hours,
            "floor": T.floor, "levels": {k: _r(v) for k, v in T.levels.items()}, "separator_file": bool(T.start.separator),
            "prices": {"energy": price, "today": today_price, "electricity": float(household_price)}, "circuit": T.main.name, "fixed": [c.name for c in T.fixed],
            "blocks": sorted(T.start.blocks), "old_length": _r(T.old_length),
            "today": {"state": today, "theta_need": _r(need), "room": o.room, "circuits": _circuit_rows(o), "strands": old_strands, "drawing": _drawing(T),
                      "narrow": [{"emitter": s["emitter"], "R": _r(s["R"], 0)} for s in segments(o.balance) if s["R"] > PIPE_FRICTION_OLD and s["emitter"] in T.tap]},
            "keep": None if keep is None else as_dict(keep), "why": why, "proposals": proposals,
            **_places(T), "assumptions": _assumptions(T, asked) + (_device_assumptions(cost_of(source), cost_of(before), source, devices, today_price, before) if switched else [])}


def apply_topology(data, change):
    """The building file (dict) with a proposal carried out: strands, pipes, separator and temperatures.

    `change` is the entry of that name of a proposal of `heating_topology`.
    """
    from .heating_form import _specs, read_form, write_form
    from .building import from_dict
    form, specs, b = read_form(data), _specs(data), from_dict(data)
    form["separator"] = bool(change["separator"])

    def spec(name):
        old, new = specs[name][2], change.get("emitters", {}).get(name)
        return dict(old) if not new else {k: v for k, v in old.items() if k != "installation"} if new.get("free") else dict(new)

    # names given by the program depend on the order in the room: write them down before the order changes
    for c, old in zip(form["circuits"], b.heating.circuits, strict=True):
        for s, strand in zip(c["strands"], old.strands, strict=True):
            for row, tap in zip(s["rows"], strand.taps, strict=True):
                row["name"] = "" if tap.emitter == row["room"] else tap.emitter
        if not c["mixed"]:
            c["theta_v"], c["theta_r"] = change["theta_v"], change["theta_r"]
        if c["name"] == change["circuit"]:
            c["strands"] = [{**{k: s[k] for k in ("name", "layout", "home", "branch_length", "branch_d")}, "rows": [
                {"room": specs[t["emitter"]][0], "name": "" if t["emitter"] == specs[t["emitter"]][0] else t["emitter"],
                 "spec": spec(t["emitter"]), "length": t["length"], "d": t["d"], "onepipe": t["onepipe"], "kvs": t["kvs"]}
                for t in s["taps"]]} for s in change["strands"]]
    return write_form(data, form)
