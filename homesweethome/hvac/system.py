"""Heating system of a building: emitters per room, heating circuits, strands, balancing.

The building file says which emitters hang in which room, and optionally how the
water gets there::

    rooms:
      - name: Wohnen
        emitters:
          - {type: 22, height: 0.6, length: 1.4}                        # panel radiator
          - {kind: gliederheizkoerper, height: 0.6, depth: 0.16, sections: 20}
          - {kind: badheizkoerper, phi_n: 900}                          # from the data sheet
          - {kind: fussbodenheizung, area: 12, q: 60, theta_v: 40, theta_r: 33}
    heating:
      generator: KG                 # storey of the boiler or indoor unit (optional)
      circuits:
        - name: Heizkörper
          theta_v: 70
          theta_r: 55
          strands:
            - name: Strang West
              d: 0.016
              emitters: [[Wohnen 1, 6.0, 0.020], [Wohnen 2, 4.0], [Schlafen, 4.0]]
        - {name: Fußboden, theta_v: 40, theta_r: 33, mixed: true, strands: [...]}

**Emitters.** ``type`` gives a panel radiator, ``sections`` a sectional one, both
with catalogue values (`emitters.radiator_catalogue`); ``phi_n`` a data sheet value,
with optional ``n`` and ``rating: [90, 70, 20]``. An emitter is called like its room,
"Room 1", "Room 2" if there are several, or by its ``name``. ``installation`` (a
key of `constants.EMITTER_INSTALLATION` such as ``verkleidung_einreihig``, or a
factor) lowers the output of a covered or hidden radiator.

**Circuits.** Each circuit has its own pump and design temperatures; ``mixed: true``
puts a three-way valve in front that lowers the generator's supply temperature. The
generator runs at the highest supply temperature of all circuits. ``theta_v`` is the
supply at the design outside temperature; ``theta_r`` only sets how the heat load of
a room is shared by several emitters, the actual return follows from the balancing.

**Strands: the order matters.** A strand lists its emitters in the order in which
the supply pipe reaches them, each with the pipe length from the previous one (one
way, m) and optionally the inner diameter from there on. The first segment
carries the water of all emitters, the last only that of the last one, so the
pressure left for an emitter depends on its place. ``layout: zweirohr`` (default)
returns the water the same way; ``layout: tichelmann`` collects the return in the
same direction as the supply, so that all paths are about equally long (its
diameters mirror those of the supply).
``generator`` names the storey where the strands start; `placement.move_generator` puts the
generator elsewhere.

**One-pipe valve block** (Einrohr-Hahnblock). An entry
``{emitter: Flur, length: 6.0, d: 0.016, onepipe: 0.35, kvs: 1.6}`` puts a radiator into the supply
pipe: all water for the emitters behind it passes the block, the share ``onepipe`` (``true``: the
usual one, `constants.ONEPIPE_SHARE`) through the radiator, the rest through the bypass. The emitters behind
it get the mixture, which is cooler. The block needs an emitter behind it and a ``zweirohr``
strand.

**One-pipe ring** (Einrohrheizung). ``layout: einrohr`` puts every radiator of the strand on such a block; behind
the last one the pipe goes home to the return, over ``home`` metres (default: as long as the first
segment). The same water passes all blocks, so its flow is no sum of radiator flows: it is what carries
the heat of the ring at the spread of the circuit, theta_v - theta_r, or more if a radiator would stay
too cold with its share. A valve in the pipe home balances the rings against each other. With
the heat Phi_k of the radiators the supply at radiator k has fallen by the part of the spread that
the radiators before it have used up, spread sum_{j<k} Phi_j/sum Phi_j (`ring_drops`). So the spread, which
hardly matters for a two-pipe system, decides about the last rooms of a ring.

**Hydraulic separator.** ``separator: true`` in ``heating`` stands for a separator (Weiche) or a buffer in
parallel between the generator and the circuits. The balancing of the circuits does not change; the
generator's pump no longer pushes the water through them.

**Hydraulic balancing** (`balance`), room by room as in "Verfahren B":

1. the heat load of the room (DIN EN 12831-1) is shared by its emitters in
   proportion to their output at the design temperatures of their circuits;
2. the return temperature at which the emitter gives that heat (DIN EN 442)
   fixes its flow Q = Phi/(rho c_p (theta_V - theta_R));
3. the flows add up along the strand from the last emitter to the first and give
   the pressure loss of every path; the pump head covers the worst path plus
   `constants.VALVE_DP_MIN` at its valve;
4. every other valve takes up what is left of the head: that is its k_v value, from
   which the maker's table gives the presetting.

Behind a one-pipe block the supply is colder by Phi/(rho c_p Q), Q being the water through the block. If the
emitters behind it need so little water that the radiator at the block would stay too cold, their
flows are raised together: they then give more heat (``phi_out``) than their rooms need. Flows and
supply temperatures depend on each other and are iterated.

`Balance.network` builds the `HydraulicNetwork` with these valves, which solves
flows and temperatures without the assumptions of steps 1 to 4, and `Balance.layout`
its schematic.

References
----------
VDI 2073-2, Hydraulik in Anlagen der Technischen Gebäudeausrüstung, Hydraulischer Abgleich.
DIN EN 442-2:2015, Radiators and convectors, test methods and rating.
DIN EN 1264-2:2021, Water based surface embedded heating and cooling systems.
"""

import math
from dataclasses import dataclass, field, replace

import numpy as np
from scipy.optimize import brentq

from ..constants import CP_WATER, ONEPIPE_KVS, ONEPIPE_SHARE, RHO_WATER, SPREAD_MIN, VALVE_DP_MIN
from .emitters import Emitter
from .floor import BUILDUPS
from .hydraulics import G, M3H, HydraulicNetwork, Pipe, Pump, Source, Valve

#: Smallest k_v (m^3/h) of a closed valve in the network: a leak keeps the equations well conditioned.
KV_CLOSED = 2e-3
#: Longest loop of an underfloor heating, m (longer ones are split; common practice).
LOOP_MAX = 100.0
LOOP_DIAMETER = 0.012
LAYOUTS = ("zweirohr", "tichelmann", "einrohr")


# --- description ----------------------------------------------------------------------
@dataclass
class Tap:
    """An emitter on a strand: pipe length (m, one way) from the previous one, inner diameter (m).

    `onepipe` is the share of the water that passes the radiator if it hangs on a one-pipe
    valve block (0: ordinary two-pipe connection), `kvs` the k_v value of that block in m^3/h.
    """

    emitter: str
    length: float
    d: float
    onepipe: float = 0.0
    kvs: float = ONEPIPE_KVS


@dataclass
class Strand:
    """A pair of pipes that passes the emitters `taps` in this order.

    The connection of a radiator to the strand has `branch_length` (m, supply and
    return together) and `branch_d`; underfloor heating uses its own loops instead. `home` is the pipe
    from the last radiator of a one-pipe ring (layout "einrohr") back to the generator, m.
    """

    taps: list
    name: str = ""
    layout: str = "zweirohr"
    branch_length: float = 3.0
    branch_d: float = 0.013
    home: float = None

    @property
    def ring(self):
        """True for a complete one-pipe ring."""
        return self.layout == "einrohr"

    @property
    def home_pipe(self):
        """Pipe from the last radiator of a ring back to the generator."""
        return Pipe(self.taps[0].length if self.home is None else self.home, self.taps[-1].d)


@dataclass
class HeatingCircuit:
    """A heating circuit with its own pump: design temperatures (degC), mixing valve, strands."""

    name: str
    theta_v: float
    theta_r: float
    strands: list = field(default_factory=list)
    mixed: bool = False

    def emitters(self):
        """Names of the emitters in the order of the strands."""
        return [t.emitter for s in self.strands for t in s.taps]


@dataclass
class HeatingSystem:
    """The circuits of a building's heating, the storey of the heat generator ("" if not given), separator."""

    circuits: list
    generator: str = ""
    separator: bool = False

    @property
    def theta_v(self):
        """Supply temperature of the heat generator at design, degC: the highest of all circuits."""
        return max(c.theta_v for c in self.circuits)

    def circuit_of(self, emitter):
        """The circuit an emitter (by name) hangs on, or None."""
        return next((c for c in self.circuits if emitter in c.emitters()), None)


def _known(d, allowed, what):
    extra = sorted(set(d) - set(allowed))
    if extra:
        raise ValueError(f"{what}: unknown key {', '.join(map(repr, extra))}")


def emitter_from_dict(spec, theta_i=20.0, name=""):
    """An `Emitter` from its entry in the building file (see the module docstring).

    The optional key "installation" (a key of `EMITTER_INSTALLATION` or a
    factor) reduces the output of a covered or hidden radiator.
    """
    s = dict(spec)
    name = s.pop("name", name)
    inst = s.pop("installation", None)
    e = _emitter(s, theta_i, name)
    return e if inst is None else e.installed(inst)


#: Keys of the build-up of a heated floor (`hvac.floor.FloorBuildup`) or wall and ceiling (`hvac.floor.WallBuildup`);
#: they stand instead of the output `q`.
FLOOR_KEYS = ("system", "covering", "screed", "insulation")
PANEL_KEYS = ("system", "covering", "plaster", "insulation")


def _surface(s, theta_i, name):
    """Heated floor, wall or ceiling: by its build-up or by its output at given water temperatures.

    A floor without either gets 50 W/m^2 at 35/28 degC, a wall or ceiling the build-up by default.
    """
    kind = s["kind"]
    floor = kind == "fussbodenheizung"
    keys, on = (FLOOR_KEYS, ()) if floor else (PANEL_KEYS, ("assembly",))
    area = float(_need(s, "area", name))
    if any(k in s for k in keys) or not (floor or "q" in s):
        _known(s, ("kind", "area", "spacing", *on, *keys), name)
        kw = {"screed" if k == "plaster" else k: s[k] for k in ("spacing", *keys) if k in s}
        return Emitter.heated_surface(area, BUILDUPS[kind](**kw), name, s.get("assembly", ""))
    _known(s, ("kind", "area", "q", "theta_v", "theta_r", "spacing", *on), name)
    e = Emitter.underfloor(area, s.get("q", 50.0), s.get("theta_v", 35.0), s.get("theta_r", 28.0), theta_i, name,
                           s.get("spacing", 0.15), kind)
    e.assembly = s.get("assembly", "")
    return e


def _emitter(s, theta_i, name):
    if "type" in s:
        _known(s, ("kind", "type", "height", "length"), name)
        if s.get("kind", "plattenheizkoerper") != "plattenheizkoerper":
            raise ValueError(f"{name}: type is for panel radiators")
        return Emitter.panel(s["type"], _need(s, "height", name), _need(s, "length", name), name)
    if "sections" in s:
        _known(s, ("kind", "height", "depth", "sections"), name)
        if s.get("kind", "gliederheizkoerper") != "gliederheizkoerper":
            raise ValueError(f"{name}: sections is for sectional radiators")
        return Emitter.sections(_need(s, "height", name), _need(s, "depth", name), s["sections"], name)
    if s.get("kind") in BUILDUPS:
        return _surface(s, theta_i, name)
    _known(s, ("kind", "phi_n", "n", "rating"), name)
    kw = {k: s[k] for k in ("n", "rating") if k in s}
    return Emitter.radiator(_need(s, "phi_n", name), s.get("kind", "plattenheizkoerper"), name, **kw)


def _need(s, key, name):
    if key not in s:
        raise ValueError(f"emitter {name}: needs {key}")
    return s[key]


def emitters_from_list(specs, room, theta_i=20.0):
    """The emitters of a room, named after it (numbered if there are several)."""
    specs = list(specs or [])
    return [emitter_from_dict(sp, theta_i, room if len(specs) == 1 else f"{room} {k}")
            for k, sp in enumerate(specs, start=1)]


def _tap(item, d, where):
    """A `Tap` from its entry: [name, length], [name, length, d] or a dict (d: diameter so far)."""
    if not isinstance(item, dict):
        if len(item) not in (2, 3):
            raise ValueError(f"{where}: emitters are [name, length] or [name, length, d]")
        if len(item) == 3 and not float(item[2]) > 0:       # [Bad, 5, 0] is what is left of a decimal comma
            raise ValueError(f"{where}, {item[0]}: the diameter {item[2]} m is not positive")
        return Tap(str(item[0]), float(item[1]), float(item[2]) if len(item) == 3 else d)
    _known(item, ("emitter", "length", "d", "onepipe", "kvs"), where)
    name = str(_need(item, "emitter", where))
    share = item.get("onepipe", 0.0)
    share = ONEPIPE_SHARE if share is True else float(share)
    kvs = float(item.get("kvs", ONEPIPE_KVS))
    if not 0.0 <= share < 1.0 or not kvs > 0:
        raise ValueError(f"{where}, {name}: onepipe is a share below 1, kvs is positive")
    return Tap(name, float(_need(item, "length", name)), float(item.get("d", d)), share, kvs)


def system_from_dict(data):
    """A `HeatingSystem` from the ``heating`` entry of the building file."""
    _known(data, ("circuits", "generator", "separator"), "heating")
    circuits = []
    for c in data.get("circuits") or []:
        c = dict(c)
        name = c.get("name", f"Heizkreis {len(circuits) + 1}")
        _known(c, ("name", "theta_v", "theta_r", "mixed", "strands"), name)
        strands = []
        for st in c.get("strands") or []:
            st = dict(st)
            label = st.get("name", f"Strang {len(strands) + 1}")
            _known(st, ("name", "d", "layout", "branch_length", "branch_d", "home", "emitters"), f"{name}, {label}")
            layout = st.get("layout", "zweirohr")
            if layout not in LAYOUTS:
                raise ValueError(f"{name}, {label}: layout {layout!r}; known: {', '.join(LAYOUTS)}")
            d, taps = float(st.get("d", 0.016)), []
            for item in st.get("emitters") or []:
                taps.append(_tap(item, d, f"{name}, {label}"))
                d = taps[-1].d
            if layout == "einrohr":
                taps = [t if t.onepipe else replace(t, onepipe=ONEPIPE_SHARE) for t in taps]
            elif "home" in st:
                raise ValueError(f"{name}, {label}: home belongs to the layout 'einrohr'")
            elif any(t.onepipe for t in taps):
                if layout != "zweirohr":
                    raise ValueError(f"{name}, {label}: a one-pipe block needs the layout 'zweirohr'")
                if taps[-1].onepipe:
                    raise ValueError(f"{name}, {label}: {taps[-1].emitter!r} on a one-pipe block needs an emitter behind it")
            strands.append(Strand(taps, label, layout, **{k: float(st[k]) for k in
                                                          ("branch_length", "branch_d", "home") if k in st}))
        tv, tr = float(_need(c, "theta_v", name)), float(_need(c, "theta_r", name))
        if tr >= tv:
            raise ValueError(f"{name}: theta_r must be below theta_v")
        circuits.append(HeatingCircuit(name, tv, tr, strands, bool(c.get("mixed", False))))
    if not circuits:
        raise ValueError("heating needs at least one circuit")
    if len({c.name for c in circuits}) < len(circuits):
        raise ValueError("heating: two circuits have the same name")
    return HeatingSystem(circuits, str(data.get("generator") or ""), bool(data.get("separator", False)))


def rooms_without_emitter(building):
    """Heated rooms without emitter, by name, in a building that lists emitters at all."""
    if not any(r.emitters for r in building.rooms):
        return []
    return [r.name for r in building.rooms if r.heated and not r.emitters]


def check_system(building):
    """Problems of the emitters and circuits of a building, as text (for `Building.check`)."""
    return [f"{n}: heated room without emitter" for n in rooms_without_emitter(building)] + circuit_problems(building)


def circuit_problems(building):
    """Problems that keep `balance` from working: names used twice, emitters on no strand or on two."""
    issues, names = [], []
    for r in building.rooms:
        names += [e.name for e in r.emitters]
    for n in sorted({n for n in names if names.count(n) > 1}):
        issues.append(f"emitter name {n!r} is used more than once")
    if building.heating is not None:
        listed = [n for c in building.heating.circuits for n in c.emitters()]
        for n in dict.fromkeys(listed):
            if n not in names:
                issues.append(f"heating: {n!r} is no emitter")
            if listed.count(n) > 1:
                issues.append(f"heating: {n!r} is on more than one place of the strands")
        issues += [f"heating: emitter {n!r} is on no strand" for n in dict.fromkeys(names) if n not in listed]
        if building.heating.generator:
            from .placement import floor_levels
            levels = floor_levels(building)
            if building.heating.generator not in levels:
                issues.append(f"heating: generator stands in {building.heating.generator!r}, storeys are "
                              + ", ".join(map(repr, levels)))
    return issues


# --- supply temperature of a room -----------------------------------------------------
def room_supply(phi, theta_i, emitters, spread=7.0):
    """Supply temperature in degC at which several emitters together give phi (W).

    All emitters get the same supply temperature and spread (K).
    """
    if phi <= 0:
        return theta_i
    if not emitters:
        raise ValueError("room without emitter")

    def f(tv):
        return sum(e.output(tv, tv - spread, theta_i) for e in emitters) - phi

    return brentq(f, theta_i + spread + 1e-9, 1000.0, xtol=1e-8)


def ring_drops(building, loads, spread=7.0):
    """What the radiators of the one-pipe rings get if a ring cools by `spread` (K) at the design point.

    Parameters
    ----------
    building : homesweethome.building.Building
    loads : dict
        Room -> heat load in W; several emitters of a room share it by their rated output.
    spread : float
        Supply minus return temperature of the ring, K.

    Returns
    -------
    dict
        Emitter -> (drop, own spread) in K: how much colder than the supply of the circuit the water arrives,
        and how much it cools in the radiator, which gets only its share of the water.
    """
    out, phi = {}, {}
    if building.heating is None:
        return out
    for r in building.rooms:
        rated = sum(e.phi_n for e in r.emitters)
        for e in r.emitters:
            phi[e.name] = max(loads.get(r.name, 0.0), 0.0)*e.phi_n/rated if rated > 0 else 0.0
    for c in building.heating.circuits:
        for s in c.strands:
            total = sum(phi.get(t.emitter, 0.0) for t in s.taps) if s.ring else 0.0
            before = 0.0
            for t in s.taps if total > 0 else ():
                mine = phi.get(t.emitter, 0.0)/total*spread
                out[t.emitter] = (before, mine/t.onepipe)
                before += mine
    return out


def ring_output(emitter, theta_v, theta_i, drops, spread=7.0):
    """Heat in W of an emitter if its circuit runs at theta_v (degC, number or array).

    Supply and spread are those of `drops` (`ring_drops`) if it hangs on a one-pipe ring; 0 where the
    water is too cold for them.
    """
    drop, own = drops.get(emitter.name, (0.0, spread))
    own = max(own, 1e-6)
    tv = np.asarray(theta_v, float) - drop
    warm = tv - own > theta_i
    safe = np.where(warm, tv, theta_i + own + 1.0)
    return np.where(warm, emitter.output(safe, safe - own, theta_i), 0.0)


def supply_on_rings(phi, room, emitters, drops, spread=7.0):
    """Supply temperature of the circuit in degC at which the emitters of a room give phi (W).

    As `room_supply`, but an emitter on a one-pipe ring gets the cooler water of `drops`
    (`ring_drops`). Emitters that do not bear a name of the room's own count as hanging at
    the place of the room's first one.
    """
    first = next((e.name for e in room.emitters if e.name in drops), None)
    if phi <= 0 or first is None:
        return room_supply(phi, room.theta, emitters, spread)
    own = {e.name for e in room.emitters}
    at = {e.name: drops.get(e.name, (0.0, spread)) if e.name in own else drops[first] for e in emitters}
    return brentq(lambda tv: sum(float(ring_output(e, tv, room.theta, at, spread)) for e in emitters) - phi,
                  room.theta, 1000.0, xtol=1e-8)


def split_by_circuit(building, room, emitters=None):
    """Emitters of a room on the generator's temperature, and the output of the others.

    Emitters on a mixed circuit get its fixed supply temperature, so a hotter
    generator does not help them: their output (W) at the circuit's design
    temperatures is returned as a number.
    """
    direct, fixed = [], 0.0
    for e in (room.emitters if emitters is None else emitters):
        c = building.heating.circuit_of(e.name) if building.heating is not None else None
        if c is not None and c.mixed:
            fixed += float(e.output(c.theta_v, c.theta_r, room.theta))
        else:
            direct.append(e)
    return direct, fixed


# --- balancing ------------------------------------------------------------------------
@dataclass
class ParallelPipes:
    """`count` equal pipes in parallel (the loops of an underfloor heating)."""

    pipe: Pipe
    count: int

    def dp(self, Q):
        return self.pipe.dp(Q/self.count)


@dataclass
class BalanceRow:
    """One emitter after the balancing (flow in m^3/h, temperatures in degC, pressure in Pa)."""

    emitter: Emitter
    room: str
    theta_i: float
    circuit: str
    strand: str
    phi: float           # W the emitter should give
    phi_max: float       # W it can give at the circuit's supply temperature
    theta_r: float
    flow: float
    dp_path: float       # loss in pipes from the circuit's pump to the emitter and back
    dp_valve: float
    kv: float
    theta_v: float       # supply at the emitter, below that of the circuit behind a one-pipe block
    phi_out: float       # W it gives with this flow
    onepipe: bool = False

    @property
    def short(self):
        """True if the emitter cannot give its share of the heat load."""
        return self.phi_max < self.phi - 1e-6


def _branch_pipe(strand, em):
    if em.area:
        length = em.area/em.spacing
        n = max(1, math.ceil(length/LOOP_MAX))
        return ParallelPipes(Pipe(length/n, LOOP_DIAMETER, roughness="kunststoff"), n)
    return Pipe(strand.branch_length, strand.branch_d, zeta=6.0)


def _tichelmann_return(taps):
    """Return pipes between the taps of a Tichelmann strand.

    The return grows along the strand as the supply shrinks, so each piece has the
    diameter of the supply segment that carries the water of as many emitters.
    """
    n = len(taps)
    return [Pipe(taps[k + 1].length, taps[n - 1 - k].d) for k in range(n - 1)]


def supply_flows(strand, flows, ring=None):
    """Flow in the supply segment before each tap.

    `flows` are those through the emitters; the water of a radiator on a one-pipe block goes on to the
    emitters behind it and is not counted twice. In a one-pipe ring the same water, `ring`, passes everywhere.
    """
    if strand.ring:
        return np.full(len(strand.taps), float(ring))
    q = np.array([0.0 if t.onepipe else f for t, f in zip(strand.taps, flows, strict=True)])
    return np.cumsum(q[::-1])[::-1]


def _strand_flows(strand, emitters, phi, theta_i, theta_v, spread):
    """Flows (m^3/s) that give every emitter of a strand its heat, with what follows from them.

    Returns a list of (flow, supply temperature, phi_max, return temperature, heat given) per tap, and the
    water of a one-pipe ring (None for other strands), which cools by `spread` (K) unless a radiator needs more.
    """
    W, n = RHO_WATER*CP_WATER, len(strand.taps)
    tv = np.full(n, float(theta_v))
    blocks = [k for k, t in enumerate(strand.taps) if t.onepipe]

    def demand():
        q, top, tr = np.zeros(n), np.zeros(n), np.zeros(n)
        for k, e in enumerate(emitters):
            top[k] = float(e.output(tv[k], tv[k] - SPREAD_MIN, theta_i[k]))
            back = e.required_return(min(phi[k], top[k]), tv[k], theta_i[k])
            if back is None:
                raise ValueError(f"{e.name}: supply of {tv[k]:.1f} degC is no warmer than the room")
            tr[k] = back
            q[k] = min(phi[k], top[k])/(W*(tv[k] - back))
        return q, top, tr

    ring = None
    for _ in range(200):
        q, top, tr = demand()
        out = np.minimum(phi, top)
        if not blocks:
            break
        if strand.ring:
            ring = max(out.sum()/(W*spread), max(q[b]/strand.taps[b].onepipe for b in blocks))
        for b in reversed(blocks) if ring is None else ():
            free = [k for k in range(b + 1, n) if k not in blocks]
            total, need = q[free].sum(), q[b]/strand.taps[b].onepipe
            if total < need:
                q[free] = q[free]*need/total if total > 0 else need/len(free)
        for k in range(n):
            if k not in blocks and q[k]*W*(tv[k] - tr[k]) > out[k]*(1 + 1e-9):       # more water than needed
                e, flow = emitters[k], q[k]
                low = min(tr[k], tv[k] - 1e-9) if phi[k] > 0 else theta_i[k] + 1e-9
                tr[k] = brentq(lambda t, e=e, f=flow, k=k: float(e.output(tv[k], t, theta_i[k])) - f*W*(tv[k] - t),
                               low, tv[k] - 1e-9)
                out[k] = flow*W*(tv[k] - tr[k])
        behind = supply_flows(strand, q, ring)
        new = np.full(n, float(theta_v))
        for b in blocks:
            new[b + 1:] -= out[b]/(W*behind[b]) if behind[b] > 0 else 0.0
        if np.max(np.abs(new - tv)) < 1e-7:
            break
        tv = 0.5*(tv + new)
    else:
        raise ValueError(f"{strand.name}: the flows behind the one-pipe block do not converge")
    return list(zip(q, tv, top, tr, out, strict=True)), ring


def _line_losses(strand, flows, ring=None):
    """Pressure loss (Pa) in the supply up to every tap and in the return from every tap, flows in m^3/s.

    The taps of a one-pipe ring have no return of their own, it counts as 0.
    """
    taps = strand.taps
    behind = supply_flows(strand, flows, ring)
    supply = np.cumsum([Pipe(t.length, t.d).dp(q) for t, q in zip(taps, behind, strict=True)])
    if strand.layout != "tichelmann":
        block = np.array([Valve(t.kvs).dp(q) if t.onepipe else 0.0 for t, q in zip(taps, behind, strict=True)])
        there = supply + np.cumsum(block) - block                    # a block burdens the taps behind it
        return there, np.zeros(len(taps)) if strand.ring else supply
    before = np.cumsum(flows)                       # return collected up to tap k
    back = np.array([p.dp(q) for p, q in zip(_tichelmann_return(taps), before[:-1], strict=True)] + [0.0])
    home = Pipe(sum(t.length for t in taps), taps[0].d).dp(before[-1])
    return supply, np.cumsum(back[::-1])[::-1] + home


def _path_losses(strand, flows, ring=None):
    """Pressure loss (Pa) in the pipes of the strand to every tap and back, flows in m^3/s."""
    return np.sum(_line_losses(strand, flows, ring), axis=0)


def _ring_loss(strand, ring):
    """Pressure loss (Pa) of a whole one-pipe ring with all blocks and the pipe home, flow in m^3/s."""
    there, _ = _line_losses(strand, None, ring)
    return float(there[-1] + Valve(strand.taps[-1].kvs).dp(ring) + strand.home_pipe.dp(ring))


@dataclass
class Ring:
    """A one-pipe ring after the balancing: flow (m^3/h), return (degC), pressure losses (Pa), k_v of its valve."""

    flow: float
    theta_r: float
    dp: float
    dp_valve: float
    kv: float


@dataclass
class Balance:
    """Result of `balance`: one row per emitter, pump head (m) and flow (m^3/h) per circuit."""

    building: object
    rows: list
    head: dict
    flow: dict
    kvs: dict            # mixing valves
    rings: dict = field(default_factory=dict)       # (circuit, strand) -> Ring

    def row(self, emitter):
        """The row of an emitter by name."""
        return next(r for r in self.rows if r.emitter.name == emitter)

    def pressure_profile(self, strand):
        """Pressure along a strand at the design flows.

        Parameters
        ----------
        strand : str
            Name of the strand.

        Returns
        -------
        x : ndarray
            Way along the supply from the start of the strand to every tap, m, with 0 in front.
        supply, back : ndarray
            Pressure in supply and return at these places, Pa, above the return at the start of the
            strand. Their difference is what the emitter with its valve has to use up. The return of a
            Tichelmann strand begins at the first tap, so its value at x = 0 is nan. A one-pipe ring has
            only the one pipe, `back` is nan.
        """
        c, s = next(((c, s) for c in self.building.heating.circuits for s in c.strands if s.name == strand),
                    (None, None))
        if s is None:
            raise KeyError(f"no strand {strand!r}")
        if s.ring:
            g = self.rings[c.name, s.name]
            there, _ = _line_losses(s, None, g.flow*M3H)
            x = np.concatenate([[0.0], np.cumsum([t.length for t in s.taps])])
            return x, g.dp + g.dp_valve - np.concatenate([[0.0], there]), np.full(len(x), np.nan)
        rows = [self.row(t.emitter) for t in s.taps]
        there, home = _line_losses(s, np.array([r.flow*M3H for r in rows]))
        start = next(r.dp_path + r.dp_valve for r in rows if not r.onepipe)
        x = np.concatenate([[0.0], np.cumsum([t.length for t in s.taps])])
        return (x, start - np.concatenate([[0.0], there]),
                np.concatenate([[0.0 if s.layout == "zweirohr" else np.nan], home]))

    @property
    def theta_return(self):
        """Mixed return temperature at the heat generator, degC (all heat over all generator water)."""
        tv = self.building.heating.theta_v
        q = 0.0
        for c in self.building.heating.circuits:
            rows = [r for r in self.rows if r.circuit == c.name]
            if self.flow[c.name] <= 0:
                continue
            phi = sum(r.phi_out for r in rows)
            tr = c.theta_v - phi/(RHO_WATER*CP_WATER*self.flow[c.name]*M3H)
            q += self.flow[c.name]*(c.theta_v - tr)/(tv - tr)       # share of generator water
        if q <= 0:
            return tv
        return tv - sum(r.phi_out for r in self.rows)/(RHO_WATER*CP_WATER*q*M3H)

    def table(self):
        """The rows as text."""
        w = max([28] + [len(r.emitter.description) for r in self.rows])
        out = [f"{'Heizkörper':18s} {'Typ':{w}s} {'Φ [W]':>6s} {'θ_R [°C]':>8s} {'V [l/h]':>8s} "
               f"{'Rohr [kPa]':>10s} {'Ventil [kPa]':>12s} {'k_v':>6s}"]
        strand = None
        for r in self.rows:
            if (r.circuit, r.strand) != strand:
                strand = (r.circuit, r.strand)
                out.append(f"-- {r.circuit}, {r.strand} (Pumpe {self.head[r.circuit]:.2f} m, "
                           f"{1000*self.flow[r.circuit]:.0f} l/h)")
                if strand in self.rings:
                    g = self.rings[strand]
                    out.append(f"   Einrohrring: {1000*g.flow:.0f} l/h, Rücklauf {g.theta_r:.1f} °C, "
                               f"{g.dp/1000:.1f} kPa, Strangventil k_v {g.kv:.2f}")
            out.append(f"{r.emitter.name:18s} {r.emitter.description:{w}s} {r.phi:6.0f} {r.theta_r:8.1f} "
                       f"{1000*r.flow:8.0f} {r.dp_path/1000:10.2f} {r.dp_valve/1000:12.2f} {r.kv:6.3f}"
                       + (f"  Hahnblock, Vorlauf {r.theta_v:.1f} °C" if r.onepipe else "")
                       + (f"  gibt {r.phi_out:.0f} W" if r.phi_out > 1.02*r.phi + 1 else "")
                       + (f"  zu klein: höchstens {r.phi_max:.0f} W" if r.short else ""))
        return "\n".join(out)

    def network(self, kv=None, head=None, source="Kessel", flow=None):
        """The `HydraulicNetwork` of the whole system, to solve and to draw.

        Parameters
        ----------
        kv : float, optional
            The same k_v value (m^3/h) for all radiator valves instead of the
            balanced ones: the system before the balancing.
        head : float or dict, optional
            Constant head in m for all pumps, or by name of the circuit, instead of the balanced ones.
        source : str
            Name of the heat generator in the schematic.
        flow : float, optional
            Flow of the generator's own pump in m^3/h if there is a hydraulic separator; default
            what the circuits take.
        """
        sys_ = self.building.heating
        net = HydraulicNetwork(self.building.name)
        if sys_.separator:
            q = sum(self.flow.values()) if flow is None else float(flow)
            net.add_branch("Erzeuger", "WR", "WV", Pipe(2.0, 0.026),
                           Pump(H0=max(6.0, 4*q), Q0=max(4.0, 4*q), mode="flow", setting=q, name="Erzeugerpumpe"),
                           source=Source(sys_.theta_v, name=source))
            net.add_branch("Weiche", "WV", "WR", Valve(40.0))
            net.add_branch("Vorlauf Sammler", "WV", "V", Pipe(1.0, 0.032))
            net.add_branch("Rücklauf Sammler", "R", "WR", Pipe(1.0, 0.032))
        else:
            net.add_branch("Erzeuger", "R", "V", Pipe(2.0, 0.026), source=Source(sys_.theta_v, name=source))
        for c in sys_.circuits:
            given = head.get(c.name) if isinstance(head, dict) else head
            H = self.head[c.name] if given is None else given
            pump = Pump(H0=max(6.0, 1.5*H), Q0=max(4.0, 4*self.flow[c.name]), mode="constant", setting=H, name=c.name)
            first, last = f"{c.name}:V", f"{c.name}:R"
            if c.mixed:
                net.add_mixer(f"{c.name} Mischer", "V", last, f"{c.name}:M", max(self.kvs[c.name], KV_CLOSED), c.theta_v)
                net.add_branch(f"{c.name} Pumpe", f"{c.name}:M", first, pump)
            else:
                net.add_branch(f"{c.name} Pumpe", "V", first, pump)
            net.add_branch(f"{c.name} Rücklauf", last, "R", Pipe(0.5, 0.026))
            for s in c.strands:
                a, tich = first, s.layout == "tichelmann"
                for k, t in enumerate(s.taps):
                    r = self.row(t.emitter)
                    n = t.emitter
                    net.add_branch(f"VL {n}", a, f"{n}:v", Pipe(t.length, t.d))
                    if t.onepipe:                   # radiator and bypass side by side in the supply
                        share = r.kv/t.kvs if kv is None else t.onepipe
                        net.add_branch(n, f"{n}:v", f"{n}:o", Valve(max(share*t.kvs, KV_CLOSED)), emitter=r.emitter,
                                       theta_room=r.theta_i)
                        net.add_branch(f"{n} Bypass", f"{n}:v", f"{n}:o", Valve((1 - share)*t.kvs))
                    else:
                        net.add_branch(n, f"{n}:v", f"{n}:r", _branch_pipe(s, r.emitter),
                                       Valve(max(r.kv, KV_CLOSED) if kv is None else kv), emitter=r.emitter,
                                       theta_room=r.theta_i)
                    prev = last if k == 0 else f"{s.taps[k-1].emitter}:r"
                    if not (tich or s.ring):
                        net.add_branch(f"RL {n}", f"{n}:r", prev, Pipe(t.length, t.d))
                    elif tich and k > 0:
                        net.add_branch(f"RL {n}", prev, f"{n}:r", _tichelmann_return(s.taps)[k - 1])
                    a = f"{n}:o" if t.onepipe else f"{n}:v"
                if s.ring:
                    net.add_branch(f"RL {s.name}", a, last, s.home_pipe, Valve(self.rings[c.name, s.name].kv))
                if tich:
                    net.add_branch(f"RL {s.name}", f"{s.taps[-1].emitter}:r", last,
                                   Pipe(sum(t.length for t in s.taps), s.taps[0].d))
        return net

    def layout(self, dx=3.5, dy=4.2):
        """Layout of `network` for `schematic.draw_network`: one line per strand, emitters in order."""
        sys_ = self.building.heating
        nodes = {"V": (1.6, 2.0), "R": (1.0, 0.0)}
        paths = {"Erzeuger": [(-0.6, 0.0), (-0.6, 2.0)]}
        if sys_.separator:
            nodes |= {"WV": (-0.6, 2.0), "WR": (-0.6, 0.0)}
            paths = {"Erzeuger": [(-3.0, 0.0), (-3.0, 2.0)]}
        row = 0
        for c in sys_.circuits:
            y = -dy*row
            first, last = f"{c.name}:V", f"{c.name}:R"
            nodes[first], nodes[last] = (4.4, y + 2), (2.6, y)
            feed = [(1.6, y + 2)] if row else []
            if c.mixed:
                nodes[f"{c.name}:M"] = (2.6, y + 2)
                paths[f"{c.name} Mischer:vorlauf"] = feed
            else:
                paths[f"{c.name} Pumpe"] = feed
            paths[f"{c.name} Rücklauf"] = [(1.0, y)] if row else []
            for j, s in enumerate(c.strands):
                y = -dy*row
                for k, t in enumerate(s.taps):
                    x = 5.4 + dx*k
                    nodes[f"{t.emitter}:v"] = (x, y + 2)
                    if not s.ring:
                        nodes[f"{t.emitter}:r"] = (x, y)
                    if t.onepipe:
                        nodes[f"{t.emitter}:o"] = (x + 1.6, y + 2)
                        paths[t.emitter] = [(x, y + 0.9), (x + 1.6, y + 0.9)]
                n0 = s.taps[0].emitter
                if j:
                    paths[f"VL {n0}"] = [(4.4, y + 2)]
                if s.layout == "tichelmann":
                    xe = 5.4 + dx*(len(s.taps) - 1) + 0.9
                    end = [(3.4, y - 0.6), (3.4, nodes[last][1])]
                    paths[f"RL {s.name}"] = [(xe, y), (xe, y - 0.6)] + end
                elif s.ring:
                    xe = 5.4 + dx*(len(s.taps) - 1) + 2.4
                    paths[f"RL {s.name}"] = [(xe, y + 2), (xe, y)] + ([(3.4, y), (3.4, nodes[last][1])] if j else [])
                elif j:
                    paths[f"RL {n0}"] = [(3.4, y), (3.4, nodes[last][1])]
                row += 1
        return {"nodes": nodes, "paths": paths}


def balance(building, heat_load=None, theta_v=None, dp_valve=VALVE_DP_MIN):
    """Hydraulic balancing of the heating system of a building (see the module docstring).

    Parameters
    ----------
    building : homesweethome.building.Building
        With emitters in the rooms and a ``heating`` entry. Rooms without emitter are left
        out: their heat has to come from the neighbours.
    heat_load : homesweethome.heatload.HeatLoad, optional
        Computed if not given; pass the one of a renovated state to balance
        the old radiators for the new load.
    theta_v : dict, optional
        Circuit name -> supply temperature (degC) in place of the circuit's own;
        its return is lowered by the same amount.
    dp_valve : float
        Pressure loss at the valve of the worst path, Pa.

    Returns
    -------
    Balance
    """
    import copy

    from ..heatload import heat_load as _heat_load
    if building.heating is None:
        raise ValueError("the building has no heating circuits (key 'heating')")
    issues = circuit_problems(building)
    if issues:
        raise ValueError("; ".join(issues))
    if theta_v:
        unknown = set(theta_v) - {c.name for c in building.heating.circuits}
        if unknown:
            raise KeyError(f"no circuit {sorted(unknown)}")
        building = copy.copy(building)
        building.heating = replace(building.heating, circuits=[
            replace(c, theta_v=theta_v[c.name], theta_r=c.theta_r + theta_v[c.name] - c.theta_v)
            if c.name in theta_v else c for c in building.heating.circuits])
    system = building.heating
    hl = heat_load or _heat_load(building)
    load = {r.name: float(r.phi_HL) for r in hl.rooms}
    share, room_of, em_of = {}, {}, {}
    for r in building.rooms:
        out = {}
        for e in r.emitters:
            c = system.circuit_of(e.name)
            out[e.name] = max(float(e.output(c.theta_v, c.theta_r, r.theta)), 1e-9)
            room_of[e.name], em_of[e.name] = r, e
        for n, o in out.items():
            share[n] = max(load.get(r.name, 0.0), 0.0)*o/sum(out.values())    # warm neighbours: no heat needed
    rows, heads, flows, kvs, rings = [], {}, {}, {}, {}
    for c in system.circuits:
        found, water = [], {}
        for s in c.strands:
            taps = [(em_of[t.emitter], room_of[t.emitter], share[t.emitter]) for t in s.taps]
            if any(r.theta >= c.theta_v for _, r, _ in taps):
                cold = next(e.name for e, r, _ in taps if r.theta >= c.theta_v)
                raise ValueError(f"{cold}: circuit {c.name} at {c.theta_v:g} degC is no warmer than the room")
            state, ring = _strand_flows(s, [e for e, _, _ in taps], np.array([p for *_, p in taps]),
                                        [r.theta for _, r, _ in taps], c.theta_v, c.theta_v - c.theta_r)
            if ring is not None:
                water[s.name] = (s, ring, sum(x[4] for x in state))
            Q = np.array([x[0] for x in state])
            behind = supply_flows(s, Q, ring)
            dp = _path_losses(s, Q, ring) + [0.0 if t.onepipe else _branch_pipe(s, e).dp(q)
                                       for t, (e, *_), q in zip(s.taps, taps, Q, strict=True)]
            found += list(zip([s]*len(taps), s.taps, taps, state, behind, dp, strict=True))
        if not found:
            raise ValueError(f"circuit {c.name} has no emitters")
        total = sum(x[0] for _, t, _, x, *_ in found if not t.onepipe) + sum(q for _, q, _ in water.values())
        loss = {n: _ring_loss(s, q) for n, (s, q, _) in water.items()}
        available = max([p for _, t, *_, p in found if not t.onepipe] + list(loss.values())) + dp_valve
        for n, (_, q, heat) in water.items():
            dv = available - loss[n]
            rings[c.name, n] = Ring(q/M3H, c.theta_v - (heat/(RHO_WATER*CP_WATER*q) if q > 0 else 0.0), loss[n], dv,
                                    q/M3H/math.sqrt(dv/1e5))
        # the mixing valve takes as much as the worst radiator valve (valve authority)
        kvs[c.name] = total/M3H/math.sqrt(dp_valve/1e5) if c.mixed else None
        heads[c.name] = (available + (dp_valve if c.mixed else 0.0))/(RHO_WATER*G)
        flows[c.name] = total/M3H
        for s, t, (e, room, phi), (q, tv, phi_max, tr, out), through, p in found:
            if t.onepipe:
                dv = Valve(t.kvs).dp(through)
                kv = t.kvs*q/through if through > 0 else 0.0
            else:
                dv = available - p
                kv = q/M3H/math.sqrt(dv/1e5)
            rows.append(BalanceRow(e, room.name, room.theta, c.name, s.name, phi, phi_max, tr, q/M3H, p, dv, kv,
                                   tv, out, bool(t.onepipe)))
    return Balance(building, rows, heads, flows, kvs, rings)


def floor_overload(building, heat_load=None):
    """Heated floors, walls and ceilings that would have to give more than their surface temperature allows.

    Returns a list of (emitter name, W/m^2 at design) above `emitters.SURFACE_OUTPUT_MAX`
    (floor: mean surface 9 K above the room, DIN EN 1264-2).
    """
    b = balance(building, heat_load)
    return [(r.emitter.name, r.phi/r.emitter.area) for r in b.rows
            if r.emitter.area and r.phi/r.emitter.area > r.emitter.output_max]
