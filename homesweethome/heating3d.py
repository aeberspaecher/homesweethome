"""The heating circuits in space, inside the house of `model3d.building_3d`.

`heating_3d` places the heat generator, the emitters and the pipes of the circuits in the
rooms, so that a viewer can show house and heating together, with every pipe coloured by its
water temperature on the design day (`hvac.system.balance`).

What the building file gives: the room and the size of every emitter, the storey of the
generator (``generator``) and the order of the emitters on every strand. It does not say
where things stand or how the pipes run. That is a *sketch*:

* Radiators hang below the windows of their room, larger ones below larger windows; without
  a (further) window they hang on the longest free outside wall, else on an inner one.
* Underfloor heating is a meander with a wide spacing over its share of the room.
* The generator stands in a room without heating of its storey, else in the hall, else in the
  room of the first emitter. If the file names no storey, it is the lowest one (``assumed``).
* Pipes run along the axes of the house. They pass the emitters in the order of the strand; a
  strand goes up or down where it leaves an emitter. Below the lowest storey with emitters
  they run under the ceiling. The lengths of the file are not used.

Every point has x, y, z in m, in the coordinates of `model3d.building_3d`, and the index of its
storey, so that the storeys can be pulled apart with the pipes still attached.

Examples
--------
>>> from homesweethome.building import example
>>> h = heating_3d(example("einfamilienhaus_1965"))
>>> h["generator"]["floor"], h["generator"]["room"], [s["layout"] for s in h["strands"]]
('EG', 'Flur', ['tichelmann', 'zweirohr'])
"""

import numpy as np

from .model3d import _OFF, WALL_THICKNESS, _box, _openings, _plans, _thickness

#: Distance between supply and return in the picture, m (much more than in reality).
PIPE_GAP = 0.17
#: Height of the pipes above the floor and of the main under the ceiling of the storey below, m.
PIPE_Z, MAIN_Z = 0.06, 0.45
#: Drawn spacing of an underfloor heating, m.
MEANDER = 0.55
#: Size of the generator: width, depth, height, m.
GENERATOR = (0.7, 0.6, 1.3)


def heating_3d(building, heat_load=None):
    """Generator, emitters and pipes of a building in space.

    Parameters
    ----------
    building : homesweethome.building.Building
    heat_load : homesweethome.heatload.HeatLoad, optional

    Returns
    -------
    dict or None
        None without heating circuits, or if `hvac.system.circuit_problems` finds any. Else

        * generator: p (middle of its foot), size, level, floor, room ("" in a storey without
          rooms), assumed (the file names no storey);
        * emitters: name, room, circuit, strand, kind, label, theta_v and theta_r (degC), phi (W on
          the design day), flow (l/h) and either box (8 corners, the lower four first) or, for
          an underfloor heating, none;
        * strands: circuit, name, layout;
        * pipes: strand (index), kind ("supply", "return" or "emitter"), theta (degC, at the start and
          at the end) and p, the points [x, y, z, level] in the direction of the flow.
    """
    from .hvac.placement import floor_levels, generator_floor
    from .hvac.system import balance, circuit_problems, supply_flows
    if building.heating is None or circuit_problems(building):
        return None
    levels = floor_levels(building)
    names = list(levels)
    plans, _, _ = _plans(building, names)
    space = _Space(building, plans, levels, names)
    res = balance(building, heat_load)
    rows = {r.emitter.name: r for r in res.rows}
    strands = [(c, s) for c in building.heating.circuits for s in c.strands if s.taps]
    if not strands:
        return None
    spots = {}
    for r in building.rooms:
        if r.emitters:
            spots.update(space.emitters(r))
    fl = generator_floor(building)
    first = next((t.emitter for _, s in strands for t in s.taps if spots[t.emitter].floor == fl), None)
    where, room = space.generator(fl, spots[first] if first else None)

    out = {"generator": {"p": _r([where])[0], "size": list(GENERATOR), "level": names.index(fl), "floor": fl,
                         "room": room, "assumed": not building.heating.generator},
           "emitters": [], "strands": [], "pipes": []}
    for i, (c, s) in enumerate(strands):
        out["strands"].append({"circuit": c.name, "name": s.name, "layout": s.layout})
        taps = [spots[t.emitter] for t in s.taps]
        rs = [rows[t.emitter] for t in s.taps]
        for spot, r in zip(taps, rs, strict=True):
            e = r.emitter
            out["emitters"].append({
                "name": e.name, "room": r.room, "circuit": c.name, "strand": s.name, "kind": e.kind,
                "label": e.description, "theta_v": round(float(r.theta_v), 1), "theta_r": round(float(r.theta_r), 1),
                "phi": round(float(r.phi_out)), "flow": round(1000*float(r.flow)), "box": spot.box})

        # supply: from the generator past every emitter
        start = where + np.array([-0.2 + 0.1*(i % 5), 0.0, GENERATOR[2]])
        there = [space.main(start, names.index(fl), taps[0], i)]
        there += [space.way(a, b) for a, b in zip(taps, taps[1:], strict=False)]
        flow = [0.0 if t.onepipe and not s.ring else float(r.flow) for t, r in zip(s.taps, rs, strict=True)]
        ring = res.rings[c.name, s.name] if s.ring else None
        behind = supply_flows(s, flow, ring.flow if ring else None)
        for k, p in enumerate(there):
            if behind[k] > 0:
                out["pipes"].append(_pipe(i, "supply", rs[k].theta_v, p))
        # the emitters with their connections
        for spot, r in zip(taps, rs, strict=True):
            if r.flow > 0:
                out["pipes"] += [_pipe(i, k, th, p) for k, th, p in spot.connection(r)]
        # return: the water of the emitters behind (two pipes) or before (Tichelmann) a place, mixed
        back = [_shift(p)[::-1] for p in there]
        mix = lambda ks: (sum(flow[k]*rs[k].theta_r for k in ks)/q if (q := sum(flow[k] for k in ks)) > 0 else None)
        n = len(taps)
        if s.ring:
            out["pipes"].append(_pipe(i, "return", ring.theta_r, _shift(
                space.main(start, names.index(fl), taps[-1], i, home=True))[::-1]))
        elif s.layout == "tichelmann":
            for k in range(1, n):
                th = mix(range(k))
                if th is not None:
                    out["pipes"].append(_pipe(i, "return", th, back[k][::-1]))
            if mix(range(n)) is not None:
                out["pipes"].append(_pipe(i, "return", mix(range(n)), _shift(
                    space.main(start, names.index(fl), taps[-1], i, home=True))[::-1]))
        else:
            for k in range(n - 1, -1, -1):
                th = mix(range(k, n))
                if th is not None:
                    out["pipes"].append(_pipe(i, "return", th, back[k]))
    return out


# --- places in the house ------------------------------------------------------------------------

class _Spot:
    """Place of an emitter: foot (x, y) of its connection on the strand, storey, box or meander."""

    def __init__(self, xy, floor, level, z, box=None, ends=None, loop=None, top=None):
        self.xy, self.floor, self.level, self.z = np.array(xy, dtype=float), floor, level, z
        self.box, self.ends, self.loop, self.top = box, ends, loop, top

    @property
    def foot(self):
        return [*self.xy, self.z + PIPE_Z, self.level]

    def connection(self, row):
        """[(kind, theta, points)]: from the strand through the emitter and back."""
        a = self.foot
        b = _shift([a])[0]
        tv, tr = float(row.theta_v), float(row.theta_r)
        if self.loop is not None:
            z = self.z + PIPE_Z
            p = [[x, y, z, self.level] for x, y in self.loop]
            ends = p[0], p[-1]
            if self.top is not None:                             # below the ceiling
                p = [[x, y, self.z + self.top, self.level] for x, y in self.loop]
            return [("emitter", (tv, tr), _clean([a, *_corner(a, ends[0]), ends[0], *p, ends[1], *_corner(ends[1], b), b]))]
        (x0, y0), (x1, y1) = self.ends
        go, back = [x0, y0, a[2], self.level], [x1, y1, b[2], self.level]
        z = self.z + 0.2
        return [("emitter", (tv, tv), _clean([a, *_corner(a, go), go, [x0, y0, z, self.level]])),
                ("emitter", (tr, tr), _clean([[x1, y1, z, self.level], back, *_corner(back, b), b]))]


class _Space:
    """The rooms of a building with what is needed to put things into them."""

    def __init__(self, building, plans, levels, names):
        self.building, self.plans, self.levels, self.names = building, plans, levels, names
        self.default = (building.ground or {}).get("wall_thickness") or WALL_THICKNESS

    def _inner(self, wall):
        """Thickness between the drawn face of a wall and the room."""
        return (_thickness(wall.element, self.default) if wall.outer else 0.06) + 0.08

    def emitters(self, room):
        """Emitter name -> _Spot for one room."""
        plan, z, level = self.plans[room.floor][room.name], self.levels[room.floor], self.names.index(room.floor)
        make = lambda xy, **kw: _Spot(xy, room.floor, level, z, **kw)
        out, panels = {}, []
        for e in room.emitters:
            if e.area and e.kind != "wandheizung":
                loop = _meander(plan.poly, min(1.0, e.area/room.area) if room.area > 0 else 1.0)
                out[e.name] = make(loop[0], loop=loop, top=room.height - 0.1 if e.kind == "deckenheizung" else None)
            else:
                panels.append(e)
        places = self._places(room, plan, z)
        towel = [e for e in panels if e.kind == "badheizkoerper"]
        for e in sorted((e for e in panels if e not in towel), key=lambda e: -e.phi_n) + towel:
            high, long = (1.4, 0.55) if e in towel else (2.0, 0.5*e.area) if e.area else (e.height or 0.6, e.length or np.clip(e.phi_n/1200, 0.5, 1.8))
            wall, mid = self._take(places, long, under=e not in towel and not e.area)
            t = (wall.b - wall.a)/wall.length
            n = np.array([-t[1], t[0]])                      # into the room
            long = min(long, 0.8*wall.length)
            c = wall.a + np.clip(mid, 0.55*long, wall.length - 0.55*long)*t + self._inner(wall)*n
            half, deep = 0.5*long*t, 0.12*n
            base = [c - half, c + half, c + half + deep, c - half + deep]
            box = [[*p, z + h] for h in (0.12, 0.12 + min(high, room.height - 0.4)) for p in base]
            out[e.name] = make(c + 2.2*deep, box=_r(box), ends=[c - 0.8*half + 0.5*deep, c + 0.8*half + 0.5*deep])
        return {e.name: out[e.name] for e in room.emitters}

    def _places(self, room, plan, z):
        """Free places [score, wall, position along it, window or not], the best one first."""
        places = []
        faces = _openings(room, plan.walls, z, room.height, [], {}, None)
        taken = {}
        for f in faces:
            mid = np.mean(f["p"], axis=0)[:2]
            for w in plan.walls:
                t = (w.b - w.a)/w.length
                s, d = float((mid - w.a) @ t), abs(float((mid - w.a) @ [t[1], -t[0]]))
                if w.outer and d < 2*_OFF and 0 < s < w.length:
                    taken.setdefault(id(w), []).append(s)
                    if f["kind"] == "window":
                        places.append([100 + f["A"], w, s, True])
                    break
        for w in plan.walls:
            if w.length < 0.7:
                continue
            for share in (0.5, 0.25, 0.75):
                s = share*w.length
                near = min((abs(s - q) for q in taken.get(id(w), [])), default=9.0)
                if near > 0.8:
                    places.append([(50 if w.outer else 0) + w.length - (10 if share != 0.5 else 0), w, s, False])
        if not places:
            w = max(plan.walls, key=lambda w: w.length)
            places = [[0, w, 0.5*w.length, False]]
        return sorted(places, key=lambda p: -p[0])

    @staticmethod
    def _take(places, long, under):
        """The best place that is left; a towel radiator (not `under`) prefers a wall without window."""
        pick = next((p for p in places if under or not p[3]), places[0])
        if len(places) > 1:
            places[:] = [p for p in places if p is not pick and (p[1] is not pick[1] or abs(p[2] - pick[2]) > long)] or [pick]
        return pick[1], pick[2]

    def generator(self, floor, first):
        """(foot of the generator, name of its room)."""
        from .plotting import _label_point
        z = self.levels[floor]
        rooms = [r for r in self.building.rooms if r.floor == floor]
        if not rooms:                                 # a cellar without rooms, below the lowest storey
            low = self.names[self.names.index(floor) + 1]
            polys = {r.name: self.plans[low][r.name].poly for r in self.building.rooms if r.floor == low}
            over = [r.name for r in self.building.rooms if r.floor == low and any(
                e.to == "unheated" and e.tilt < 10 for e in r.elements)] or list(polys)
            x0, y0, x1, y1 = _box([polys[n] for n in over])
            mid = np.array([(x0 + x1)/2, (y0 + y1)/2])
            spots = [_label_point(polys[n])[0] for n in over]
            return np.array([*min(spots, key=lambda p: np.hypot(*(mid - p))), z]), ""
        cold = [r for r in rooms if not r.heated]
        halls = [r for r in rooms if r.use == "flur"]
        name = max(cold or halls, key=lambda r: r.area).name if cold or halls else None
        if name is None:
            name = next((r.name for r in rooms if first is not None and _within(first.xy, self.plans[floor][r.name].poly)),
                        rooms[0].name)
        return np.array([*_label_point(self.plans[floor][name].poly)[0], z]), name

    def _inside(self, level, xy):
        plan = self.plans.get(self.names[level])
        return plan is None or any(_within(xy, p.poly) for p in plan.values())

    def _level_run(self, a, b):
        """The corner between two points of one storey: inside the house and close to its outside walls."""
        corners = _corner(a, b, both=True)
        if not corners:
            return []
        plan = self.plans.get(self.names[a[3]])
        x0, y0, x1, y1 = _box([p.poly for p in (plan or next(iter(self.plans.values()))).values()])
        edge = lambda p: min(p[0] - x0, x1 - p[0], p[1] - y0, y1 - p[1])
        return [min(corners, key=lambda p: (not self._inside(p[3], p[:2]), edge(p)))]

    def way(self, a, b):
        """Pipe from one emitter to the next one on the strand."""
        p, q = a.foot, b.foot
        if a.level == b.level:
            return _clean([p, *self._level_run(p, q), q])
        if self._inside(b.level, a.xy):               # up or down where the strand is, then along the new floor
            r = [*a.xy, q[2], b.level]
            return _clean([p, r, *self._level_run(r, q), q])
        r = [*b.xy, p[2], a.level]
        return _clean([p, *self._level_run(p, r), r, q])

    def main(self, start, level, tap, i, home=False):
        """Pipe from the generator to a place on the strand; every strand has a height of its own."""
        q, s = tap.foot, [*start, level]
        step = 0.09*(i % 5) + (0.05 if home else 0.0)
        if tap.level > level:                         # under the ceiling of the generator's storey
            z = self.levels[self.names[level + 1]] - MAIN_Z + step
        elif tap.level < level:
            z = self.levels[self.names[level]] + PIPE_Z + step
        else:
            z = q[2] + step
        a, b = [s[0], s[1], z, level], [q[0], q[1], z, level]
        return _clean([s, a, *self._level_run(a, b), b, q])


# --- small helpers ------------------------------------------------------------------------------

def _within(xy, poly):
    from .plotting import _inside
    return bool(_inside(np.array([xy], dtype=float), poly)[0])


def _corner(a, b, both=False):
    """Corner(s) of a way along the axes between two points at one height."""
    if abs(a[0] - b[0]) < 1e-6 or abs(a[1] - b[1]) < 1e-6:
        return []
    out = [[b[0], a[1], *a[2:]], [a[0], b[1], *a[2:]]]
    return out if both else out[:1]


def _meander(poly, share):
    """Points (x, y) of a double meander over `share` of a room, starting and ending on the same side."""
    x0, y0, x1, y1 = _box([poly])
    swap = y1 - y0 > x1 - x0                         # the lines run along the shorter side
    p = poly[:, ::-1] if swap else poly
    x0, y0, x1, y1 = _box([p])
    lines, wanted = [], share*(x1 - x0)
    m = max(2, int(wanted/MEANDER))
    m += m % 2
    for x in x0 + 0.5 + (max(wanted, 1.4) - 1.0)*np.arange(m)/(m - 1):
        x = min(x, x1 - 0.4)
        ys = sorted(a[1] + (x - a[0])/(b[0] - a[0])*(b[1] - a[1]) for a, b in zip(p, np.roll(p, -1, axis=0), strict=True)
                    if min(a[0], b[0]) <= x < max(a[0], b[0]))
        spans = [(lo + 0.45, hi - 0.45) for lo, hi in zip(ys[::2], ys[1::2], strict=True) if hi - lo > 1.1]
        if spans:
            lines.append((x, *max(spans, key=lambda s: s[1] - s[0])))
    if len(lines) < 2:
        c = p.mean(axis=0)
        lines = [(c[0] - 0.2, c[1] - 0.2, c[1] + 0.2), (c[0] + 0.2, c[1] - 0.2, c[1] + 0.2)]
    pts = []
    for k, (x, lo, hi) in enumerate(lines):
        new = [(x, lo), (x, hi)] if k % 2 == 0 else [(x, hi), (x, lo)]
        if pts and abs(pts[-1][1] - new[0][1]) > 1e-6:           # an L: stay in the shorter one
            y = max(lines[k - 1][1], lo) if k % 2 == 0 else min(lines[k - 1][2], hi)
            pts[-1], new[0] = (pts[-1][0], y), (x, y)
        pts += new
    return [np.array(q[::-1] if swap else q) for q in pts]


def _shift(points):
    """The return pipe beside a supply pipe."""
    return [[p[0] + PIPE_GAP, p[1] - PIPE_GAP, *p[2:]] for p in points]


def _clean(points):
    """Points without repetitions."""
    out = [points[0]]
    for p in points[1:]:
        if np.abs(np.subtract(p[:3], out[-1][:3])).max() > 1e-6 or p[3] != out[-1][3]:
            out.append(p)
    return out


def _pipe(strand, kind, theta, points):
    a, b = theta if isinstance(theta, tuple) else (theta, theta)
    return {"strand": strand, "kind": kind, "theta": [round(float(a), 1), round(float(b), 1)],
            "p": [[*(round(float(v), 3) for v in p[:3]), int(p[3])] for p in points]}


def _r(points):
    return [[round(float(v), 3) for v in p] for p in points]
