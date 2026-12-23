"""Where the heat generator stands, and what a heat pump needs from the circuits.

**The storey of the indoor unit** (or of the boiler) matters in four ways, and in one
it does not:

* *Order and length of the strands.* A unit in the upper storey feeds the risers in
  the middle: every strand that passes this storey splits into a part upwards and a
  part downwards, and the emitters below are reached in reverse order. The old pipes
  stay, so the thin end of a strand may suddenly carry the most water
  (`move_generator`, `segments`).
* *Thermal buoyancy.* The return is denser than the supply, which drives the emitters
  above the unit and slows those below it, by g h (rho_R - rho_V)
  (`buoyancy`; about 100 Pa per storey at 45/35 degC).
* *Pressure of the system.* The expansion vessel has to carry the water column above
  it. Low in the house its pre-charge follows from the height of the system, under the
  roof from the least pressure at the pump (`fill_pressure`).
* *Line to the outdoor unit.* It gets longer with every storey, and the pump of a
  monobloc unit has to push the water through it.
* *Not* on the lift of the pump: the circuits are closed, what goes up comes down
  again. The pump only overcomes friction, whatever the height.

**What the heat pump needs.** It moves its heat with a small temperature difference, so it
wants much water, and for defrosting at least `flow_min`. A balanced radiator circuit
takes as little water as each emitter needs. `heat_pump_balance` balances the circuits at
the supply temperature of the heat pump and compares both; if the circuits take too little,
a hydraulic separator or a buffer in parallel lets the rest of the water pass
(`hydraulics.separator_mixing`). Where a separator stands already (``separator: true``), the generator has
to deliver at least what the circuits take, else return water mixes into their supply.

References
----------
DIN EN 12828:2014, Heating systems in buildings, design of water-based heating systems.
VDI 2073-2, Hydraulischer Abgleich.
Reflex, Planung, Berechnung, Ausrüstung: pre-charge p0 >= p_st + 0.2 bar, at least 1 bar.
"""

import copy
import re
from dataclasses import dataclass, replace

import numpy as np

from ..constants import (CP_WATER, FILL_RESERVE, HP_LINE, HP_MIN_FLOW, PIPE_FRICTION_MAX, PRECHARGE_MIN,
                         PRECHARGE_RESERVE, RHO_WATER, SAFETY_VALVE, VALVE_DP_MAX, VALVE_FLOW_MIN, VALVE_KV_MIN)
from .hydraulics import M3H, Pipe, G, separator_mixing
from .system import Tap, balance, ring_drops, split_by_circuit, supply_flows, supply_on_rings

#: Height of a cellar that is not described by rooms, m (floor to floor).
CELLAR_HEIGHT = 2.5
SLAB = 0.3
#: Pipe from the strand to a generator placed next to it, m (one way).
LEAD = 1.0
CELLAR = "KG"
_RANKS = ((r"(KG|UG|Keller|Unter)", -1), (r"(EG|Erd)", 0), (r"(DG|Dach)", 50), (r"(OG|Ober)", 1))


def _rank(name):
    m = re.match(r"(\d+)(\.?\s*OG.*)?$", name)          # "2. OG", or plain numbers from 0
    if m:
        return int(m.group(1))
    return next((k for pattern, k in _RANKS if re.match(pattern, name, re.IGNORECASE)), None)


def floor_levels(building):
    """Height of every storey above the lowest one that is not a cellar, in m, bottom to top.

    The storeys are sorted by the usual names (KG, EG, OG, 1. OG, DG), else taken in the
    order of the rooms; a storey is as high as its highest room plus 0.3 m of slab. A cellar
    without rooms is added as "KG" if no room of the house lies on the ground, or if the
    heat generator stands there (a house with a cellar under only a part of it).
    """
    names = list(dict.fromkeys(r.floor for r in building.rooms))
    ranks = [_rank(n) for n in names]
    if all(k is not None for k in ranks):
        names = [n for _, n in sorted(zip(ranks, names, strict=True), key=lambda t: t[0])]
    height = {n: max(r.height for r in building.rooms if r.floor == n) + SLAB for n in names}
    below = [n for n in names if _rank(n) == -1]
    z, out = -sum(height[n] for n in below), {}
    in_cellar = building.heating is not None and building.heating.generator == CELLAR
    if not below and (in_cellar or not any(e.to == "ground" for r in building.rooms for e in r.elements)):
        out[CELLAR] = -CELLAR_HEIGHT
    for n in names:
        out[n] = z
        z += height[n]
    return out


def generator_floor(building):
    """Storey of the heat generator: the one of the file (``generator``), else the lowest."""
    own = building.heating.generator if building.heating is not None else ""
    return own or next(iter(floor_levels(building)))


def _split(strand, z, z0, zf):
    """The parts of a strand seen from a generator at height zf instead of z0 (z: heights of the taps)."""
    taps = strand.taps
    if any(t.onepipe for t in taps):             # a one-pipe block works in one direction only
        home = None if strand.home is None else strand.home + abs(zf - z0)
        return [("", replace(strand, home=home,
                             taps=[replace(taps[0], length=taps[0].length + abs(zf - z0))] + taps[1:]))]
    before = [z0] + z[:-1]
    hit = next((k for k, (a, b) in enumerate(zip(before, z, strict=True))
                if min(a, b) <= zf <= max(a, b) and a != b), None)
    if hit is None:                              # the strand never passes this height
        near = min(range(len(z)), key=lambda k: abs(z[k] - zf))
        if abs(z0 - zf) <= abs(z[near] - zf):    # longer way to the old start
            first = replace(taps[0], length=taps[0].length + abs(zf - z0))
            return [("", replace(strand, taps=[first] + taps[1:]))]
        hit, extra, rest = near, abs(z[near] - zf), 0.0
        lead_up = LEAD + extra
        lead_down = LEAD + extra + taps[hit].length
    else:
        rest = (z[hit] - zf)/(z[hit] - before[hit])
        lead_up = LEAD + rest*taps[hit].length
        lead_down = LEAD + (1 - rest)*taps[hit].length
    on = [Tap(taps[hit].emitter, lead_up, taps[hit].d)] + taps[hit + 1:]
    back = [Tap(taps[k].emitter, lead_down if k == hit - 1 else taps[k + 1].length, taps[k + 1].d)
            for k in range(hit - 1, -1, -1)]
    # a ring return does not survive the cut
    kw = {"layout": "zweirohr"} if back else {}
    parts = [replace(strand, taps=on, **kw)] + ([replace(strand, taps=back, **kw)] if back else [])
    if len(parts) == 1:
        return [("", parts[0])]
    up = z[-1] >= z[0]
    return [(" aufwärts" if up else " abwärts", parts[0]), (" abwärts" if up else " aufwärts", parts[1])]


def move_generator(building, floor):
    """The building with its heat generator in another storey, fed into the same strands.

    The pipes stay where they are. A strand that passes the new storey is cut there: one part
    goes on in the old order, the other runs back, so its emitters come in reverse order and its
    diameters no longer shrink along the way. A strand that does not reach the storey is
    extended by the difference in height, and so is one with a one-pipe block, whose bypass has to
    feed the same emitters as before. The new connection is `LEAD` m long.

    Returns
    -------
    Building
        A copy; the strands are called "... aufwärts" and "... abwärts" where they were cut.
    """
    if building.heating is None:
        raise ValueError("the building has no heating circuits (key 'heating')")
    levels = floor_levels(building)
    if floor == CELLAR and floor not in levels:      # a cellar under a part of the house
        levels = {CELLAR: -CELLAR_HEIGHT, **levels}
    if floor not in levels:
        raise ValueError(f"no storey {floor!r}; known: {', '.join(levels)}")
    z0, zf = levels[generator_floor(building)], levels[floor]
    out = copy.copy(building)
    if zf == z0:
        out.heating = replace(building.heating, generator=floor)
        return out
    height = {e.name: levels[r.floor] for r in building.rooms for e in r.emitters}
    circuits = []
    for c in building.heating.circuits:
        strands = []
        for s in c.strands:
            strands += [replace(part, name=s.name + suffix)
                        for suffix, part in _split(s, [height[t.emitter] for t in s.taps], z0, zf)]
        circuits.append(replace(c, strands=strands))
    out.heating = replace(building.heating, circuits=circuits, generator=floor)
    return out


def segments(result):
    """The supply pipes of a `system.Balance`, one dict per segment.

    Keys: circuit, strand, emitter (the one at its end), length (m), d (m), flow (m^3/h),
    v (m/s), R (friction in Pa per m of pipe).
    """
    flow = {r.emitter.name: r.flow for r in result.rows}
    out = []
    for c in result.building.heating.circuits:
        for s in c.strands:
            ring = result.rings[c.name, s.name].flow if s.ring else None
            behind = supply_flows(s, [flow[t.emitter] for t in s.taps], ring)
            for t, q in zip(s.taps, behind, strict=True):
                out.append({"circuit": c.name, "strand": s.name, "emitter": t.emitter, "length": t.length, "d": t.d,
                            "flow": float(q), "v": float(q*M3H/(np.pi*t.d**2/4)),
                            "R": float(Pipe(1.0, t.d).dp(q*M3H))})
    return out


def water_density(theta):
    """Density of water in kg/m^3 between 0 and 100 degC (fit of Kell 1975, better than 0.02 %)."""
    t = np.asarray(theta, float)
    return (999.83952 + 16.945176*t - 7.9870401e-3*t**2 - 46.170461e-6*t**3 + 105.56302e-9*t**4
            - 280.54253e-12*t**5)/(1 + 16.879850e-3*t)


def buoyancy(theta_v, theta_r, height):
    """Pressure in Pa that drives an emitter `height` m above the generator (negative: below, it brakes)."""
    return float(G*height*(water_density(theta_r) - water_density(theta_v)))


def fill_pressure(height_above, height_below=0.0):
    """Pre-charge, fill and highest pressure of a system, bar (gauge).

    Parameters
    ----------
    height_above, height_below : float
        Heights in m from the expansion vessel (at the heat generator) to the highest and
        to the lowest point of the system.

    Returns
    -------
    dict
        precharge (p0 = height/10 + `constants.PRECHARGE_RESERVE`, at least
        `constants.PRECHARGE_MIN`), fill (cold, `constants.FILL_RESERVE` more), low (the highest
        pressure at the lowest point with the safety valve about to open), ok (the
        safety valve leaves 1.5 bar above the pre-charge, Reflex).
    """
    bar = RHO_WATER*G/1e5
    p0 = max(PRECHARGE_MIN, bar*max(height_above, 0.0) + PRECHARGE_RESERVE)
    return {"precharge": p0, "fill": p0 + FILL_RESERVE, "low": SAFETY_VALVE + bar*max(height_below, 0.0),
            "ok": bool(SAFETY_VALVE >= p0 + 1.5)}


@dataclass
class HeatPumpBalance:
    """Circuits balanced for a heat pump (see `heat_pump_balance`); flows in m^3/h, pressures in Pa."""

    building: object       # with the generator in its storey and the circuits at the new temperatures
    balance: object        # system.Balance
    floor: str
    theta_v: float
    room: str              # critical room
    flow_circuits: float   # water the balanced circuits take from the generator
    flow_design: float     # water that carries the heat load at the wanted spread
    flow_min: float
    flow_line: float       # water through the heat pump
    separator: bool        # one stands there, or the circuits take less than the least flow of the heat pump
    theta_r: float         # return of the circuits
    theta_r_hp: float      # return to the heat pump, warmed by the separator
    line_length: float     # one way, m
    line_d: float
    dp_line: float
    dp_needed: float       # what the heat pump's own pump has to give
    heights: dict          # emitter -> m above the generator

    @property
    def theta_mixed(self):
        """Supply behind the separator, degC, if the generator runs with its least flow only."""
        if not self.separator or self.flow_min <= 0:
            return self.theta_v
        return separator_mixing(self.theta_v, self.theta_r, self.flow_min, self.flow_circuits)

    @property
    def tight_valves(self):
        """Emitters whose valve cannot be set small enough."""
        return [r.emitter.name for r in self.balance.rows
                if r.flow > 0 and not r.onepipe and (r.kv < VALVE_KV_MIN or 1000*r.flow < VALVE_FLOW_MIN)]

    @property
    def loud_valves(self):
        """Emitters whose valve takes more than `constants.VALVE_DP_MAX`."""
        return [r.emitter.name for r in self.balance.rows if r.dp_valve > VALVE_DP_MAX and not r.onepipe]

    @property
    def narrow_pipes(self):
        """Segments with more friction than `constants.PIPE_FRICTION_MAX`."""
        return [s for s in segments(self.balance) if s["R"] > PIPE_FRICTION_MAX]

    def pressure(self):
        """`fill_pressure` for the storey of the generator."""
        z = list(self.heights.values())
        return fill_pressure(max(z), -min(z))


def _with_emitters(building, radiators):
    """The building with the emitters of `radiators` (room -> list of Emitter) in place of its own."""
    if not radiators:
        return building
    out = copy.copy(building)
    out.rooms = [replace(r, emitters=list(radiators[r.name])) if isinstance(radiators.get(r.name), (list, tuple))
                 else r for r in building.rooms]
    return out


def heat_pump_balance(building, floor=None, spread=7.0, theta_v=None, flow_min=None, power=None,
                      radiators=None, line_length=None, line_d=None, heat_load=None):
    """Balance the circuits of a building for a heat pump and check water, pump, valves and pipes.

    Parameters
    ----------
    building : homesweethome.building.Building
        With emitters and heating circuits.
    floor : str, optional
        Storey of the indoor unit; default the one of the file.
    spread : float
        Supply minus return temperature of the critical room and of the heat pump, K.
    theta_v : float, optional
        Supply temperature of the circuits without mixer, degC; default what the critical room needs.
    flow_min : float, optional
        Least flow of the heat pump in m^3/h (data sheet); default
        `constants.HP_MIN_FLOW` times its power.
    power : float, optional
        Heating capacity in kW, for `flow_min`; default the heat load.
    radiators : dict, optional
        Room -> list of emitters, in place of those of the file (same names).
    line_length, line_d : float, optional
        Line between outdoor and indoor unit: length one way and inner diameter in m. Default
        5 m plus the height of the indoor unit above the ground, and 26 mm up to 8 kW, else 32 mm;
        length 0 for a generator without such a line, as a gas boiler.
    heat_load : homesweethome.heatload.HeatLoad, optional

    Returns
    -------
    HeatPumpBalance
    """
    from ..heatload import heat_load as _heat_load
    if not spread > 0:
        raise ValueError("the spread must be positive")
    b = _with_emitters(building, radiators)
    if b.heating is None:
        raise ValueError("the building has no heating circuits (key 'heating')")
    hl = heat_load or _heat_load(b)
    b = move_generator(b, floor or generator_floor(b))
    need, drops = {}, ring_drops(b, {r.name: r.phi_HL for r in hl.rooms}, spread)
    for r in hl.rooms:
        direct, fixed = split_by_circuit(b, b.room(r.name))
        if direct:
            need[r.name] = supply_on_rings(r.phi_HL - fixed, b.room(r.name), direct, drops, spread)
    room = max(need, key=need.get) if need else ""
    mixed = [c.theta_v for c in b.heating.circuits if c.mixed]
    given = theta_v is not None
    tv = float(theta_v if given else max([need[room]] if need else mixed))

    def run(tv):
        circuits = []
        for c in b.heating.circuits:
            t = min(c.theta_v, tv) if c.mixed else tv
            # theta_r only shares the load of a room between its emitters (see `system`); a wide spread
            # wanted for the radiators would leave an underfloor heating without output
            ds = min(spread, c.theta_v - c.theta_r) if c.mixed else spread
            circuits.append(replace(c, theta_v=t, theta_r=t - ds))
        x = copy.copy(b)
        x.heating = replace(b.heating, circuits=circuits)
        return x, balance(x, hl)

    warm = {c.name for c in b.heating.circuits if c.mixed}
    out, res = run(tv)
    # the rooms behind a one-pipe block get cooler water; for whole rings `need` has that already
    ring = {t.emitter for c in b.heating.circuits for s in c.strands if s.ring for t in s.taps}
    if not given and any(r.onepipe and r.emitter.name not in ring for r in res.rows):
        for _ in range(100):
            miss = {r.room: need[r.room] - r.theta_v for r in res.rows
                    if r.circuit not in warm and r.phi > 0 and r.emitter.name not in ring}
            worst = max(miss, key=miss.get)
            if miss[worst] < 0.02:
                break
            room, tv = worst, tv + miss[worst]
            out, res = run(tv)
    b = out
    W = RHO_WATER*CP_WATER*M3H                    # W/K per m^3/h
    phi = sum(r.phi_out for r in res.rows)
    tr = res.theta_return
    q = phi/(W*(tv - tr)) if tv > tr else 0.0
    kw = hl.phi_HL/1000 if power is None else float(power)
    q_min = HP_MIN_FLOW*kw if flow_min is None else float(flow_min)
    separator = q < q_min or b.heating.separator
    q_line = max(q, q_min)
    levels = floor_levels(b)
    z = levels[b.heating.generator]
    if line_length is None:
        line_length = HP_LINE + abs(z)
    if line_d is None:
        line_d = 0.026 if kw <= 8 else 0.032
    dp_line = float(Pipe(2*line_length, line_d, zeta=10.0).dp(q_line*M3H)) if line_length > 0 else 0.0
    # behind a separator and behind a mixer the circuits have their own pumps
    own = [h for (n, h), c in zip(res.head.items(), b.heating.circuits, strict=True) if not c.mixed]
    dp = dp_line + (0.0 if separator or not own else max(own)*RHO_WATER*G)
    heights = {e.name: levels[r.floor] - z for r in b.rooms for e in r.emitters}
    return HeatPumpBalance(b, res, b.heating.generator, tv, room, q, phi/(W*spread), q_min, q_line, separator, tr,
                           tv - phi/(W*q_line) if q_line > 0 else tv, float(line_length), float(line_d), dp_line,
                           float(dp), heights)
