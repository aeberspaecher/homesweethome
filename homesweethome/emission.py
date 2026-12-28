"""Radiation and convection of heat emitters in the building model.

`homesweethome.simulation` by default gives the whole heating power to the air of a room, whatever
gives it off. `Emission` says where it really goes, and `RadiantOperator` what the surfaces and the
emitter together do to somebody in the room. `simulate(..., emission=...)` uses both.

**Radiation.** An emitter gives the share r of its heat (`constants.EMITTER_RADIANT`) off as radiation. That falls on the
surfaces of the room in proportion to their areas; the rest warms the air. A surface that absorbs Q lies between the
air (resistance R_si/A) and the conductances G to whatever is behind it. The network has no node there, and
it needs none: by Norton's theorem

    f = G R_si/A   of Q flows on into the element,   1 - f   back to the air,

exactly. So radiation on a cold wall or an old window is partly lost: a radiant heater
has to give a little more for the same air temperature. Surfaces the building file does not describe
belong to the internal mass, which takes its part whole.

**Heated floor.** The water is warmer than the room by R_up q, with q the output per m^2 and R_up the resistance from
the water to the room, which follows from the build-up (`homesweethome.hvac.floor`) or the temperatures and the output of the building file. Through every floor
element below, of resistance R_dn from the water down, the pipes therefore lose, on top of the heat an unheated floor lets through,

    q R_up/R_dn    per m^2.

This goes to the cellar, the ground or outside, and is lost, or to the heated room below, and
helps there. It is not part of the heating power of the room but has to be made all the same (`SimulationResult.Q_down`).
Intermediate floors that the file does not describe lose nothing.

**Heated wall or ceiling.** The same holds with what lies behind the pipes: an outer wall, a roof or a partition, by default the
outer walls or the ceiling of the room, else the elements with the assembly the emitter names. Before a cold wall this loss is large, so
such a wall wants insulation behind the pipes.

**Radiant temperature** in the middle of the room: the mean of the surfaces weighted by their area plus the direct
radiation of the emitter,

    theta_r = sum(A_k theta_k)/A + r P/(h_r A),   h_r = 5.5 W/(m^2 K).

For a heated floor of area A_h this is the same as counting it with its
own surface temperature, P/(A_h 10.8 W/(m^2 K)) above the room. Right beside a radiator one feels more.

What is left out: the emitter answers at once (the slowness of the screed is in `homesweethome.night_setback`),
the air is as warm at the ceiling as at the floor, and r does not depend on the water temperature.

References
----------
DIN EN 1264-4 and -5:2021 (insulation below a heated floor; 10.8 W/(m^2 K) at its surface).
B. W. Olesen, Radiant floor heating in theory and practice, ASHRAE Journal, July 2002 (about 5.5 W/(m^2 K) of it
are radiation).
DIN EN ISO 52016-1:2018 (convective and radiant share of the heating).
DIN EN ISO 7726:2002 (mean radiant temperature).

Examples
--------
A floor heating of 20 m^2 in a room of 20 m^2 and 2.5 m, 85 m^2 of surfaces in all, gives 50 W/m^2:

>>> round(emitter_radiant_rise(1000.0, "fussbodenheizung", 84.7), 1)
1.1
"""

import numpy as np

from .constants import (EMITTER_RADIANT, EMITTER_RADIANT_PANEL, FLOOR_INSULATION_MIN, H_CEILING_HEATED, H_FLOOR_HEATED, H_RADIANT,
                        H_WALL_HEATED, R_SI)
from .hvac.emitters import SURFACE_KINDS, Emitter

#: Temperatures (supply, return, degC) at which radiators share the load with others in the room if
#: the file names no heating circuits.
SHARE_AT = (55.0, 45.0)
#: Resistance from the room to the bottom of the screed, for floors known only by their U-value: that of the
#: surface and of 65 mm of screed, m^2 K/W.
R_SCREED = R_SI["down"] + 0.065/1.4
#: Transfer coefficient from a heated surface to the room, W/(m^2 K), DIN EN 1264-5.
H_SURFACE = {"fussbodenheizung": H_FLOOR_HEATED, "wandheizung": H_WALL_HEATED, "deckenheizung": H_CEILING_HEATED}
#: Largest resistance of an innermost layer taken for the plaster that holds the pipes of a heated wall or ceiling, m^2 K/W.
R_PLASTER_MAX = 0.10


def surface_area(room):
    """Area of all surfaces around a room (m^2): floor, ceiling and the walls along its perimeter.

    The perimeter comes from the outline, else from a square of the same floor area.
    """
    if room.outline:
        p = np.asarray(room.outline, dtype=float)
        perimeter = float(np.hypot(*(np.roll(p, -1, axis=0) - p).T).sum())
    else:
        perimeter = 4.0*np.sqrt(room.area)
    return 2.0*room.area + perimeter*room.volume/room.area


def radiant_share(emitter):
    """Share of the heat an emitter (`hvac.emitters.Emitter` or a kind) gives off as radiation.

    >>> radiant_share(Emitter.panel(11, 0.6, 1.0)), radiant_share("konvektor")
    (0.35, 0.05)
    """
    if isinstance(emitter, str):
        return EMITTER_RADIANT[emitter]
    return EMITTER_RADIANT_PANEL.get(emitter.type, EMITTER_RADIANT[emitter.kind])


def emitter_radiant_rise(phi, emitter, area):
    """What the radiation of an emitter giving phi (W) adds to the radiant temperature in a room with `area` m^2 of surfaces, K."""
    return radiant_share(emitter)*phi/(H_RADIANT*area)


def _surface_resistance(e):
    a = e.construction.assembly
    return a.R_si if a is not None else R_SI["horizontal"]


class RadiantOperator:
    """Mean radiant temperature of every room as a linear function of the state of a `simulation.BuildingModel`.

    theta_r = R T + S U + D P for the temperatures T of the nodes and U of the boundaries and the heating powers P.

    Attributes
    ----------
    R : ndarray (rooms, nodes)
    S : ndarray (rooms, boundaries)
    D : ndarray (rooms,)
        K per W of heating power: direct radiation of the emitters and the surfaces it warms; 0 without `emission`.
    area : ndarray (rooms,)
        All surfaces, m^2.
    surfaces : list of list
        Per room: (element, area, share f of absorbed heat that flows on, [(other, conductance), ...]).
    """

    def __init__(self, model, emission=None):
        m = model
        found = [{} for _ in m.rooms]
        # an element may have several conductances (thermal bridges)
        for i, e, other, G in m.links:
            found[i].setdefault(id(e), (e, []))[1].append((other, G))
        nr = len(m.rooms)
        self.R, self.S = np.zeros((nr, m.n)), np.zeros((nr, len(m.boundaries)))
        self.area, self.rest, self.surfaces = np.zeros(nr), np.zeros(nr), []
        for i, r in enumerate(m.rooms):
            rows = []
            for e, links in found[i].values():
                R_si = _surface_resistance(e)
                rows.append((e, e.area, min(R_si*sum(G for _, G in links)/e.area, 1.0), links))
                self.R[i, m.ia[i]] += e.area - R_si*sum(G for _, G in links)
                for other, G in links:
                    if other in m.boundaries:
                        self.S[i, m.boundaries.index(other)] += R_si*G
                    else:
                        self.R[i, m.net.index(other)] += R_si*G
            described = sum(a for _, a, _, _ in rows)
            self.rest[i] = max(surface_area(r) - described, 0.0)
            self.R[i, m.im[i]] += self.rest[i]
            self.area[i] = described + self.rest[i]
            self.surfaces.append(rows)
        self.R /= self.area[:, None]
        self.S /= self.area[:, None]
        self.D = np.zeros(nr) if emission is None else (emission.radiant/H_RADIANT + emission.warmed)/self.area

    def __call__(self, states, U, P=0.0):
        """Radiant temperature (hours, rooms) for the states (hours, nodes), boundaries (boundaries, hours) and powers in W."""
        return states @ self.R.T + U.T @ self.S.T + P*self.D


def _levels(building):
    """Rank of every room's storey from the bottom, None if the file names none."""
    from .hvac.placement import floor_levels
    if not any(r.floor for r in building.rooms):
        return dict.fromkeys((r.name for r in building.rooms))
    z = floor_levels(building)
    return {r.name: z.get(r.floor) for r in building.rooms}


def floor_elements(model, i):
    """The floor of room i: list of (element, "" or the name of the heated room below)."""
    rooms, z = model.rooms, _levels(model.building)
    here, out, seen = z[rooms[i].name], [], set()
    known = [v for v in z.values() if v is not None]
    for j, e, _, _ in model.links:
        if j != i or id(e) in seen:
            continue
        seen.add(id(e))
        if e.tilt >= 45 or e.is_opening:
            continue
        if e.to == "ground":
            out.append((e, ""))
        elif e.to in ("unheated", "outside"):
            a = e.construction.assembly
            down = a.heat_flow == "down" if a is not None and a.heat_flow != "horizontal" else (
                here is not None and here == min(known) and e.to == "unheated")
            if down:
                out.append((e, ""))
        elif e.to in model.room_names:
            # a partition stands in the file of one of its two rooms
            other = e.to if e.to != rooms[i].name else next(r.name for r in rooms if any(x is e for x in r.elements))
            if None not in (here, z[other]) and z[other] < here:
                out.append((e, other))
    return out


def panel_elements(model, i, emitter):
    """What lies behind a heated wall or ceiling of room i: list of (element, "" or the name of the heated room behind).

    The elements with the assembly `emitter.assembly`; without one the outer walls, else the other walls of the room, or its
    ceiling or roof. Raises ValueError if the room has no such element of the assembly.
    """
    ceiling = emitter.kind == "deckenheizung"
    floors = {id(e) for e, _ in floor_elements(model, i)}
    here, seen, found = model.rooms[i].name, set(), []
    for j, e, _, _ in model.links:
        if j != i or id(e) in seen or id(e) in floors or e.is_opening:
            continue
        seen.add(id(e))
        a = e.construction.assembly
        up = e.tilt < 45 or (a is not None and a.heat_flow == "up")
        if up == ceiling:
            behind = "" if e.to not in model.room_names else e.to if e.to != here else next(
                r.name for r in model.rooms if any(x is e for x in r.elements))
            found.append((e, behind))
    if emitter.assembly:
        named = [x for x in found if emitter.assembly in (x[0].construction.name, x[0].construction.base)]
        if not named:
            raise ValueError(f"emitter {emitter.name or here}: room {here!r} has no {'ceiling' if ceiling else 'wall'} "
                             f"of the assembly {emitter.assembly!r}")
        return named
    return found if ceiling else [x for x in found if x[0].to in ("outside", "ground")] or found


def _to_pipes(assembly):
    """Resistance from the room to the back of the plaster that holds the pipes of a heated wall or ceiling."""
    if assembly is None:
        return R_SI["horizontal"]
    first = assembly.layers[0]
    R = first.d/first.material.lambda_ if first.material is not None else 0.0
    return assembly.R_si + (R if R <= R_PLASTER_MAX else 0.0)


def _to_screed(assembly):
    """Resistance from the room to the bottom of the screed (what lies above and the screed itself)."""
    if assembly is None or not assembly.homogeneous:
        return R_SCREED
    R = assembly.R_si
    for layer, r in zip(assembly.layers, assembly.layer_resistances(), strict=True):
        R += float(r)
        if layer.material is not None and "estrich" in layer.material.name.lower():
            return R
    return R_SCREED


class Emission:
    """Where the heat of the emitters goes, for the rooms of a `simulation.BuildingModel`.

    Parameters
    ----------
    model : BuildingModel
    emitters : dict, str or None
        Emitters by room name (list of `Emitter`), for all rooms instead of those of the building
        file, or the kind of all of them, a key of `constants.EMITTER_RADIANT` ("fussbodenheizung": the whole floor
        at 35/28 degC, new, with at least the insulation of DIN EN 1264-4 below). None: those of the file. Heated rooms without any get panel radiators type 22.

    Several emitters in a room share its load like their outputs at the design temperatures of their circuits, or at
    `SHARE_AT` if there are none.

    Attributes
    ----------
    E : ndarray (nodes, rooms)
        Heat that reaches every node per W of heating power of a room.
    lost : ndarray (rooms,)
        Share of the radiation of the emitters that leaves through surfaces without storage (windows) at once.
    down : ndarray (rooms,)
        Heat the pipes of a heated floor (wall, ceiling) give off to what lies behind, per W of heating power of the room.
    down_lost : ndarray (rooms,)
        The part of it that leaves the heated rooms.
    radiant : ndarray (rooms,)
        Share of radiation.
    warmed : ndarray (rooms,)
        Area times rise of the temperature of the surfaces that absorb the radiation, m^2 K per W.
    floor_share : ndarray (rooms,)
        Share of the heat that comes from heated floors, walls or ceilings.
    surfaces : list of list
        Per room (emitter, share of the heat of the room) of every heated floor, wall or ceiling.
    """

    def __init__(self, model, emitters=None):
        m, nr = model, len(model.rooms)
        self.model = m
        self.new_floors = isinstance(emitters, str)
        if isinstance(emitters, str):
            if emitters not in EMITTER_RADIANT:
                raise ValueError(f"unknown emitter kind {emitters!r}; known: {sorted(EMITTER_RADIANT)}")
            emitters = {r.name: [Emitter.underfloor(r.area, kind=emitters) if emitters in SURFACE_KINDS
                                 else Emitter.radiator(1000.0, emitters)] for r in m.rooms if r.heated}
        elif emitters is None:
            emitters = {r.name: r.emitters for r in m.rooms}
        unknown = set(emitters) - set(m.room_names)
        if unknown:
            raise ValueError(f"unknown room {sorted(unknown)[0]!r}")
        self.emitters = {r.name: list(emitters.get(r.name) or [Emitter.radiator(1000.0)]) for r in m.rooms}
        self.radiant, self.floor_share = np.zeros(nr), np.zeros(nr)
        self.warmed = np.zeros(nr)
        self.down, self.down_lost, self.lost = np.zeros(nr), np.zeros(nr), np.zeros(nr)
        self.surfaces = [[] for _ in range(nr)]
        E = np.zeros((m.n, nr))
        surfaces = RadiantOperator(m).surfaces
        for i, r in enumerate(m.rooms):
            own = self.emitters[r.name]
            weight = np.array([self._at_design(e, r.theta) for e in own])
            weight = weight/weight.sum()
            for e, w in zip(own, weight, strict=True):
                s = radiant_share(e)
                self.radiant[i] += w*s
                E[m.ia[i], i] += w*(1.0 - s)
                # a heated surface radiates at everything but itself
                behind = [] if not e.area else floor_elements(m, i) if e.kind == "fussbodenheizung" else panel_elements(m, i, e)
                whole = sum(x.area for x, _ in behind)
                free = 1.0 if not behind else 0.0 if e.kind == "fussbodenheizung" else max(1.0 - e.area/whole, 0.0)
                covered = {id(x) for x, _ in behind}
                targets = [(x[0], x[1]*(free if id(x[0]) in covered else 1.0), *x[2:]) for x in surfaces[i]]
                rest = max(surface_area(r) - sum(x[1] for x in surfaces[i]), 0.0)
                total = sum(x[1] for x in targets) + rest
                E[m.im[i], i] += w*s*rest/total
                for x, a, f, links in targets:
                    Q, G_all = w*s*a/total, sum(G for _, G in links)
                    self.warmed[i] += Q*(1.0 - f)*_surface_resistance(x)
                    E[m.ia[i], i] += Q*(1.0 - f)
                    for other, G in links:
                        if other in m.boundaries:
                            self.lost[i] += Q*f*G/G_all
                        else:
                            E[m.net.index(other), i] += Q*f*G/G_all
                if e.area:
                    self.floor_share[i] += w
                    self.surfaces[i].append((e, w))
                    # a floor may lie on several elements, some of them not described; a wall lies on its elements in proportion
                    base = r.area if e.kind == "fussbodenheizung" else whole
                    for x, room_behind in behind:
                        q = w*self._down(e, x, base, room_behind)
                        self.down[i] += q
                        if room_behind and m.rooms[m.room_names.index(room_behind)].heated:
                            E[m.ia[m.room_names.index(room_behind)], i] += q
                        else:
                            self.down_lost[i] += q
        self.E = E

    def _at_design(self, e, theta_i):
        heating = self.model.building.heating
        for c in heating.circuits if heating else ():
            if e.name in c.emitters():
                return max(e.output(c.theta_v, c.theta_r, theta_i), 1e-9)
        return max(e.output(*((35.0, 28.0) if e.area else SHARE_AT), theta_i), 1e-9)

    def _down(self, emitter, element, area, room_below):
        """Heat through an element behind the pipes, per W the heated surface gives to the room; the elements have `area` m^2 in all."""
        dT = 10.0                            # the exponent 1.1 makes the resistance almost independent of the output
        if emitter.buildup is not None:      # the plane of the pipes, cooler than the water
            R_up = emitter.buildup.R_up
        else:
            R_up = dT*emitter.area/(emitter.phi_n*(dT/emitter.dt_n)**emitter.n)
        U = self.model.ground_U.get(id(element), element.U)
        R_down = max(1.0/U - (_to_screed if emitter.kind == "fussbodenheizung" else _to_pipes)(element.construction.assembly), 0.05)
        if self.new_floors:
            R_down = max(R_down, FLOOR_INSULATION_MIN["room" if room_below else "unheated"])
        return min(element.area/area, 1.0)*R_up/R_down

    def surface_excess(self, i, phi):
        """How much warmer than the room the heated floor, wall or ceiling of room i is (K) when all its emitters give phi (W).

        0 without one, the warmest if there are several."""
        return max((w/(e.area*H_SURFACE[e.kind]) for e, w in self.surfaces[i]), default=0.0)*np.asarray(phi)
