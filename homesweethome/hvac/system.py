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
One-pipe systems (Einrohr) are not modelled here. ``generator`` names the storey
where the strands start; `placement.move_generator` puts the generator elsewhere.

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
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import brentq

from ..constants import CP_WATER, RHO_WATER, SPREAD_MIN, VALVE_DP_MIN
from .emitters import FLOOR_OUTPUT_MAX, Emitter
from .hydraulics import G, M3H, HydraulicNetwork, Pipe, Pump, Source, Valve

#: Smallest k_v (m^3/h) of a closed valve in the network: a leak keeps the equations well conditioned.
KV_CLOSED = 2e-3
#: Longest loop of an underfloor heating, m (longer ones are split; common practice).
LOOP_MAX = 100.0
LOOP_DIAMETER = 0.012
LAYOUTS = ("zweirohr", "tichelmann")


# --- description ----------------------------------------------------------------------
@dataclass
class Tap:
    """An emitter on a strand: pipe length (m, one way) from the previous one, inner diameter (m)."""

    emitter: str
    length: float
    d: float


@dataclass
class Strand:
    """A pair of pipes that passes the emitters `taps` in this order.

    The connection of a radiator to the strand has `branch_length` (m, supply and
    return together) and `branch_d`; underfloor heating uses its own loops instead.
    """

    taps: list
    name: str = ""
    layout: str = "zweirohr"
    branch_length: float = 3.0
    branch_d: float = 0.013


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
    """The circuits of a building's heating and the storey of the heat generator ("" if not given)."""

    circuits: list
    generator: str = ""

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
    if s.get("kind") == "fussbodenheizung":
        _known(s, ("kind", "area", "q", "theta_v", "theta_r", "spacing"), name)
        return Emitter.underfloor(_need(s, "area", name), s.get("q", 50.0), s.get("theta_v", 35.0),
                                  s.get("theta_r", 28.0), theta_i, name, s.get("spacing", 0.15))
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


def system_from_dict(data):
    """A `HeatingSystem` from the ``heating`` entry of the building file."""
    _known(data, ("circuits", "generator"), "heating")
    circuits = []
    for c in data.get("circuits") or []:
        c = dict(c)
        name = c.get("name", f"Heizkreis {len(circuits) + 1}")
        _known(c, ("name", "theta_v", "theta_r", "mixed", "strands"), name)
        strands = []
        for st in c.get("strands") or []:
            st = dict(st)
            label = st.get("name", f"Strang {len(strands) + 1}")
            _known(st, ("name", "d", "layout", "branch_length", "branch_d", "emitters"), f"{name}, {label}")
            layout = st.get("layout", "zweirohr")
            if layout not in LAYOUTS:
                raise ValueError(f"{name}, {label}: layout {layout!r}; known: {', '.join(LAYOUTS)}")
            d, taps = float(st.get("d", 0.016)), []
            for item in st.get("emitters") or []:
                if len(item) not in (2, 3):
                    raise ValueError(f"{name}, {label}: emitters are [name, length] or [name, length, d]")
                d = float(item[2]) if len(item) == 3 else d
                taps.append(Tap(str(item[0]), float(item[1]), d))
            strands.append(Strand(taps, label, layout, **{k: float(st[k]) for k in
                                                          ("branch_length", "branch_d") if k in st}))
        tv, tr = float(_need(c, "theta_v", name)), float(_need(c, "theta_r", name))
        if tr >= tv:
            raise ValueError(f"{name}: theta_r must be below theta_v")
        circuits.append(HeatingCircuit(name, tv, tr, strands, bool(c.get("mixed", False))))
    if not circuits:
        raise ValueError("heating needs at least one circuit")
    if len({c.name for c in circuits}) < len(circuits):
        raise ValueError("heating: two circuits have the same name")
    return HeatingSystem(circuits, str(data.get("generator") or ""))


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


def _path_losses(strand, flows):
    """Pressure loss (Pa) in the pipes of the strand to every tap and back, flows in m^3/s."""
    taps = strand.taps
    behind = np.cumsum(flows[::-1])[::-1]           # flow in the supply segment before tap k
    supply = np.array([Pipe(t.length, t.d).dp(q) for t, q in zip(taps, behind, strict=True)])
    if strand.layout == "zweirohr":
        return 2*np.cumsum(supply)
    before = np.cumsum(flows)                       # return collected up to tap k
    back = np.array([p.dp(q) for p, q in zip(_tichelmann_return(taps), before[:-1], strict=True)] + [0.0])
    home = Pipe(sum(t.length for t in taps), taps[0].d).dp(before[-1])
    return np.cumsum(supply) + np.cumsum(back[::-1])[::-1] + home


@dataclass
class Balance:
    """Result of `balance`: one row per emitter, pump head (m) and flow (m^3/h) per circuit."""

    building: object
    rows: list
    head: dict
    flow: dict
    kvs: dict            # mixing valves

    def row(self, emitter):
        """The row of an emitter by name."""
        return next(r for r in self.rows if r.emitter.name == emitter)

    @property
    def theta_return(self):
        """Mixed return temperature at the heat generator, degC (all heat over all generator water)."""
        tv = self.building.heating.theta_v
        q = 0.0
        for c in self.building.heating.circuits:
            rows = [r for r in self.rows if r.circuit == c.name]
            if self.flow[c.name] <= 0:
                continue
            phi = sum(min(r.phi, r.phi_max) for r in rows)
            tr = c.theta_v - phi/(RHO_WATER*CP_WATER*self.flow[c.name]*M3H)
            q += self.flow[c.name]*(c.theta_v - tr)/(tv - tr)       # share of generator water
        if q <= 0:
            return tv
        return tv - sum(min(r.phi, r.phi_max) for r in self.rows)/(RHO_WATER*CP_WATER*q*M3H)

    def table(self):
        """The rows as text."""
        out = [f"{'Heizkörper':18s} {'Typ':28s} {'Φ [W]':>6s} {'θ_R [°C]':>8s} {'V [l/h]':>8s} "
               f"{'Rohr [kPa]':>10s} {'Ventil [kPa]':>12s} {'k_v':>6s}"]
        strand = None
        for r in self.rows:
            if (r.circuit, r.strand) != strand:
                strand = (r.circuit, r.strand)
                out.append(f"-- {r.circuit}, {r.strand} (Pumpe {self.head[r.circuit]:.2f} m, "
                           f"{1000*self.flow[r.circuit]:.0f} l/h)")
            out.append(f"{r.emitter.name:18s} {r.emitter.description:28s} {r.phi:6.0f} {r.theta_r:8.1f} "
                       f"{1000*r.flow:8.0f} {r.dp_path/1000:10.2f} {r.dp_valve/1000:12.2f} {r.kv:6.3f}"
                       + (f"  zu klein: höchstens {r.phi_max:.0f} W" if r.short else ""))
        return "\n".join(out)

    def network(self, kv=None, head=None, source="Kessel"):
        """The `HydraulicNetwork` of the whole system, to solve and to draw.

        Parameters
        ----------
        kv : float, optional
            The same k_v value (m^3/h) for all radiator valves instead of the
            balanced ones: the system before the balancing.
        head : float, optional
            Constant head in m for all pumps instead of the balanced ones.
        source : str
            Name of the heat generator in the schematic.
        """
        sys_ = self.building.heating
        net = HydraulicNetwork(self.building.name)
        net.add_branch("Erzeuger", "R", "V", Pipe(2.0, 0.026), source=Source(sys_.theta_v, name=source))
        for c in sys_.circuits:
            H = self.head[c.name] if head is None else head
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
                    net.add_branch(n, f"{n}:v", f"{n}:r", _branch_pipe(s, r.emitter),
                                   Valve(max(r.kv, KV_CLOSED) if kv is None else kv), emitter=r.emitter, theta_room=r.theta_i)
                    prev = last if k == 0 else f"{s.taps[k-1].emitter}:r"
                    if not tich:
                        net.add_branch(f"RL {n}", f"{n}:r", prev, Pipe(t.length, t.d))
                    elif k > 0:
                        net.add_branch(f"RL {n}", prev, f"{n}:r", _tichelmann_return(s.taps)[k - 1])
                    a = f"{n}:v"
                if tich:
                    net.add_branch(f"RL {s.name}", f"{s.taps[-1].emitter}:r", last,
                                   Pipe(sum(t.length for t in s.taps), s.taps[0].d))
        return net

    def layout(self, dx=3.5, dy=4.2):
        """Layout of `network` for `schematic.draw_network`: one line per strand, emitters in order."""
        sys_ = self.building.heating
        nodes = {"V": (1.6, 2.0), "R": (1.0, 0.0)}
        paths = {"Erzeuger": [(-0.6, 0.0), (-0.6, 2.0)]}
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
                    nodes[f"{t.emitter}:v"], nodes[f"{t.emitter}:r"] = (x, y + 2), (x, y)
                n0 = s.taps[0].emitter
                if j:
                    paths[f"VL {n0}"] = [(4.4, y + 2)]
                if s.layout == "tichelmann":
                    xe = 5.4 + dx*(len(s.taps) - 1) + 0.9
                    end = [(3.4, y - 0.6), (3.4, nodes[last][1])]
                    paths[f"RL {s.name}"] = [(xe, y), (xe, y - 0.6)] + end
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
    from dataclasses import replace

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
    W = RHO_WATER*CP_WATER
    rows, heads, flows, kvs = [], {}, {}, {}
    for c in system.circuits:
        found = []
        for s in c.strands:
            Q, info = [], []
            for t in s.taps:
                e, room = em_of[t.emitter], room_of[t.emitter]
                phi = share[t.emitter]
                tv = c.theta_v
                phi_max = float(e.output(tv, tv - SPREAD_MIN, room.theta))
                tr = e.required_return(min(phi, phi_max), tv, room.theta)
                if tr is None:
                    raise ValueError(f"{t.emitter}: circuit {c.name} at {tv:g} degC is no warmer than the room")
                Q.append(min(phi, phi_max)/(W*(tv - tr)))
                info.append((e, room, phi, phi_max, tr))
            Q = np.array(Q)
            dp = _path_losses(s, Q) + [_branch_pipe(s, i[0]).dp(q) for i, q in zip(info, Q, strict=True)]
            found += [(s, i, q, p) for i, q, p in zip(info, Q, dp, strict=True)]
        if not found:
            raise ValueError(f"circuit {c.name} has no emitters")
        total = sum(q for _, _, q, _ in found)
        available = max(p for *_, p in found) + dp_valve
        # the mixing valve takes as much as the worst radiator valve (valve authority)
        kvs[c.name] = total/M3H/math.sqrt(dp_valve/1e5) if c.mixed else None
        heads[c.name] = (available + (dp_valve if c.mixed else 0.0))/(RHO_WATER*G)
        flows[c.name] = total/M3H
        for s, (e, room, phi, phi_max, tr), q, p in found:
            dv = available - p
            rows.append(BalanceRow(e, room.name, room.theta, c.name, s.name, phi, phi_max, tr, q/M3H, p, dv,
                                   q/M3H/math.sqrt(dv/1e5)))
    return Balance(building, rows, heads, flows, kvs)


def floor_overload(building, heat_load=None):
    """Underfloor heating that would have to give more than DIN EN 1264-2 allows.

    Returns a list of (emitter name, W/m^2 at design) above
    `emitters.FLOOR_OUTPUT_MAX` (mean surface 9 K above the room).
    """
    b = balance(building, heat_load)
    return [(r.emitter.name, r.phi/r.emitter.area) for r in b.rows
            if r.emitter.area and r.phi/r.emitter.area > FLOOR_OUTPUT_MAX]
