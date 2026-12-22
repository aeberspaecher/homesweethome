"""The building as a solid: faces in space for the 3D view of the Hauslabor.

`building_3d` turns the room list of a `homesweethome.building.Building` into
flat polygons (walls, windows, doors, roofs, floors), each with the room and the
element behind it, so that a viewer only has to draw and colour them. The heat
load does not use any of this; the picture serves to check the input and to see
where the heat goes.

What the building file gives, and what is simplified:

* **Plan.** The inner outlines of the rooms (``outline``) are widened by the wall
  thickness on outside walls and by half the gap towards a neighbour room (half the
  wall towards a neighbouring house), so that the
  outer faces have the external dimensions in which the envelope areas are given.
  A storey without outlines is the schematic plan of `plotting.floor_layout`,
  stretched to the length and width that follow from the facade areas.
* **Height.** Storeys stand on each other as in `hvac.placement.floor_levels`
  (highest room plus 0.3 m of slab).
* **Sloped roofs.** Roof elements with a pitch (``tilt`` between 10 and 80
  degrees) give one roof plane per compass side. It starts at the knee wall, whose
  height is the wall area on that side over its length, and ends at the
  ceiling of the room (``height``).
* **Cold roof space.** Above a top ceiling to an unheated space the file says
  nothing about the roof. Above sloped rooms their planes go on to the ridge;
  otherwise a gable roof of `ATTIC_PITCH` with the ridge along the longer side is
  *assumed* (``assumed_roof``).
* **Windows and doors.** Their area is right, their place is not known: they are
  spread evenly over the longest outside wall that faces their side.

Outside walls without a matching element, and windows, doors and walls without a
matching outside edge are listed under ``missing`` (only for storeys to scale):
usually a wrong orientation or a forgotten wall.

Examples
--------
>>> from homesweethome.building import example
>>> m = building_3d(example("einfamilienhaus_1995"))
>>> [lv["name"] for lv in m["levels"]], m["missing"]
(['KG', 'EG', 'OG'], [])
"""

import numpy as np

from .building import polygon_area

#: Pitch of the assumed gable roof over a cold roof space, degrees.
ATTIC_PITCH = 40.0
#: Wall thickness if neither the layers nor ``ground`` give one, m.
WALL_THICKNESS = 0.3
#: Two edges at most this far apart enclose a partition, m (as in `plotting.floor_geometry`).
PARTITION_GAP = 0.6
#: Shorter free stretches between two neighbours are wall ends, not outside walls, m.
MIN_FREE = 0.8
_OFF = 0.02          # openings lie this far in front of their wall, m

_COMPASS = {k: 22.5*i for i, k in enumerate(
    ("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"))}


def building_3d(building):
    """Faces of a building in space.

    Parameters
    ----------
    building : homesweethome.building.Building

    Returns
    -------
    dict
        size (x, y extent of the plan, m), scaled (False if any storey is
        schematic), assumed_roof (True if the shape of a roof is assumed), missing (list of
        str, in German), levels (name, z of the floor in m, bottom to top), labels
        (room, level, p on top of the room and the clear width around it) and faces.
        Every face has p (corners x east, y north, z up in m, counter-clockwise
        seen from outside), kind ("wall", "partition", "window", "door", "roof",
        "slope", "floor", "attic" or "cellar"), room (None for unheated spaces
        that are not rooms), level (index into levels; -1 for a cellar and the next one up for
        a roof space, so that storeys can be pulled apart) and, if an element of the file belongs
        to it, c (its construction), U in W/(m^2 K), A (area in the file, m^2) and to.
    """
    from .hvac.placement import SLAB, floor_levels
    from .plotting import _label_point
    levels = floor_levels(building)
    names, missing, faces = list(levels), [], []
    plans, scaled, size = _plans(building, names)
    labels, cellar = [], []
    used = [fl for fl in names if fl in plans]
    assumed = False
    for k, fl in enumerate(used):
        z0, lev = levels[fl], names.index(fl)
        rooms = {r.name: r for r in building.rooms if r.floor == fl}
        storey_h = max(r.height for r in rooms.values()) + SLAB
        plan = plans[fl]
        upper = [p.poly for p in plans[used[k + 1]].values()] if k + 1 < len(used) else []
        box = _full_box(upper)
        slopes = _slopes(rooms, plan)
        attic = {}
        for name, p in plan.items():
            r = rooms[name]
            covered = _covered(p.poly, upper)
            ups, downs = _horizontal(r, covered)
            h = storey_h if covered > 0.5 else r.height + SLAB
            planes = [slopes[s] for s in slopes if any(_side(e) == s for e in _sloped(r))]
            if planes and covered <= 0.5:
                h = r.height
            top, bottom = _largest(ups), _largest(downs)
            base = {"room": name, "level": lev}
            (x, y), clear = _label_point(p.poly)
            labels.append({"room": name, "level": lev, "p": _r([(x, y, z0 + h)])[0], "clear": round(clear, 2)})

            # outside walls and partitions, up to the ceiling or the slope
            for w in p.walls:
                poly = _wall(w.a, w.b, z0, h, planes)
                if poly is not None:
                    faces.append({"p": poly, "kind": "wall" if w.outer else "partition", **base, **_info(w.element)})
            faces += _openings(r, p.walls, z0, h, planes, base, missing if scaled[fl] else None)

            # ceiling or flat roof, and the roof planes over the room
            for region, i in _regions(p.poly, planes, h):
                if i is not None:
                    e = _largest([e for e in _sloped(r) if _side(e) == planes[i].side
                                  and e.construction.kind != "window"])
                    face = [(x, y, z0 + planes[i].at(x, y)) for x, y in region]
                    faces.append({"p": _r(face), "kind": "slope", **base, **_info(e)})
                    faces += _roof_windows(r, planes[i].side, face, base)
                    continue
                parts = _split(region, box) if box and top and 0.03 < covered < 0.97 else [(region, False)]
                for q, inside in parts:
                    faces.append({"p": _r([(x, y, z0 + h) for x, y in q]), "kind": "roof", **base,
                                  **_info(None if inside else top)})
                if top is not None and top.to == "unheated" and covered < 0.97:
                    attic.setdefault(top.construction.name, []).append((p, planes, z0 + h, z0))

            # floor; a room may stand partly on a slab and partly over a cellar
            kinds = {e.to: e for e in sorted(downs, key=lambda e: e.area)}
            parts = [(p.poly, bottom)]
            if {"ground", "unheated"} <= set(kinds) and box:
                parts = [(q, kinds["unheated" if inside else "ground"]) for q, inside in _split(p.poly, box)]
            for q, e in parts:
                faces.append({"p": _r([(x, y, z0) for x, y in q[::-1]]), "kind": "floor", **base, **_info(e)})
                if e is not None and e.to == "unheated" and k == 0:
                    cellar.append(q)
        if k == 0:
            faces += _cellar(cellar, z0)
        for group in attic.values():
            new, guess = _attic(group, slopes)
            faces += [{**f, "room": None, "level": lev + 1} for f in new]
            assumed |= guess
    return {"size": [round(v, 3) for v in size], "scaled": all(scaled.values()), "assumed_roof": bool(assumed),
            "missing": missing, "levels": [{"name": n, "z": round(float(levels[n]), 3)} for n in names],
            "labels": labels, "faces": faces}


# --- plan ---------------------------------------------------------------------------------------

class _Wall:
    """One stretch of a room's outer polygon: corners a, b, outside wall or not, its element."""

    def __init__(self, a, b, outer, element):
        self.a, self.b, self.outer, self.element = a, b, outer, element

    @property
    def length(self):
        return float(np.hypot(*(self.b - self.a)))

    @property
    def azimuth(self):
        t = self.b - self.a
        return float(np.degrees(np.arctan2(t[1], -t[0])) % 360)      # of the outward normal (t_y, -t_x)


class _Plan:
    def __init__(self, walls):
        self.walls = walls
        self.poly = np.array([w.a for w in walls])


def _plans(building, names):
    """Per storey the rooms in external dimensions, whether it is to scale, and the size of the whole."""
    t0 = (building.ground or {}).get("wall_thickness") or WALL_THICKNESS
    by = {fl: [r for r in building.rooms if r.floor == fl] for fl in names}
    by = {fl: rs for fl, rs in by.items() if rs}
    scaled = {fl: all(r.outline is not None for r in rs) for fl, rs in by.items()}
    t = max([_thickness(e, t0) for r in building.rooms for e in r.elements if _is_wall(e) and e.to == "outside"],
            default=t0)
    plans = {fl: _storey({r.name: np.array(r.outline, dtype=float) for r in rs}, rs, t0)
             for fl, rs in by.items() if scaled[fl]}
    if plans:
        pts = np.vstack([p.poly for pl in plans.values() for p in pl.values()])
        lo, hi = pts.min(axis=0), pts.max(axis=0)
    else:
        lo, hi = np.zeros(2), np.array(_footprint(by, t))
    for fl, rs in by.items():
        if scaled[fl]:
            continue
        from .plotting import floor_layout
        lay, side = floor_layout(rs)
        inner = (hi - lo - 2*t)/side
        polys = {}
        for r in rs:
            x0, y0, x1, y1 = lay[r.name]
            polys[r.name] = lo + t + inner*np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])
        plans[fl] = _storey(polys, rs, t, uniform=True)
    for pl in plans.values():
        for p in pl.values():
            p.poly = p.poly - lo
            for w in p.walls:
                w.a, w.b = w.a - lo, w.b - lo
    return plans, scaled, (hi - lo).tolist()


def _footprint(by, t):
    """External length and width of a house without outlines, from its facade areas.

    The area of a facade over the storey height is its length. Where a facade is
    missing (terraced house) or the result does not fit the floor area, the
    plan is a square of the largest storey.
    """
    from .hvac.placement import SLAB
    area = max(sum(r.area for r in rs) for rs in by.values())
    L = {"N": 0.0, "E": 0.0, "S": 0.0, "W": 0.0}
    for rs in by.values():
        if any(_sloped(r) for r in rs):
            continue
        h = max(r.height for r in rs) + SLAB
        for s in L:
            L[s] = max(L[s], sum(e.area for r in rs for e in r.elements
                                 if e.to == "outside" and e.tilt >= 80 and _side(e) == s)/h)
    x, y = max(L["N"], L["S"]), max(L["E"], L["W"])
    if x > 2*t + 1 and y > 2*t + 1 and 0.9*area < (x - 2*t)*(y - 2*t) < 1.8*area:
        return x, y
    side = float(np.sqrt(area)) + 2*t
    return side, side


def _storey(polys, rooms, t, uniform=False):
    """Widen the inner outlines of one storey to external dimensions."""
    polys = {k: p if polygon_area(p) > 0 else p[::-1] for k, p in polys.items()}
    out = {}
    for r in rooms:
        pieces = []                      # (a, b, outer, element, offset)
        for a, b in _edges(polys[r.name]):
            facing = [f for k, p in polys.items() if k != r.name for c, d in _edges(p)
                      if (f := _facing(a, b, c, d, k)) is not None]
            for s0, s1, near in _stretches(float(np.hypot(*(b - a))), facing):
                u = (b - a)/np.hypot(*(b - a))
                w = _Wall(a + s0*u, a + s1*u, near is None, None)
                w.element = _wall_element(r, w.azimuth) if near is None else \
                    _largest([e for e in r.elements if e.to == near[1]])
                off = near[0]/2 if near is not None else t if uniform else _thickness(w.element, t)*_share(w.element)
                pieces.append((w, off))
        out[r.name] = _Plan(_offset(pieces))
    return out


def _edges(p):
    return [(p[i], p[(i + 1) % len(p)]) for i in range(len(p))]


def _facing(a, b, c, d, name):
    """(s0, s1, gap, name): the stretch of edge a-b that edge c-d of a neighbour faces, or None."""
    L, M = np.hypot(*(b - a)), np.hypot(*(d - c))
    if L < 1e-9 or M < 1e-9:
        return None
    t = (b - a)/L
    if np.dot(t, d - c)/M > -0.99:
        return None
    gap = float(np.dot(c - a, [t[1], -t[0]]))
    s0, s1 = sorted((float(np.dot(c - a, t)), float(np.dot(d - a, t))))
    s0, s1 = max(s0, 0.0), min(s1, float(L))
    return (s0, s1, max(gap, 0.0), name) if -1e-3 <= gap <= PARTITION_GAP and s1 - s0 > 0.05 else None


def _stretches(L, facing):
    """Split 0..L into free stretches (s0, s1, None) and covered ones (s0, s1, (gap, neighbour))."""
    if not facing:
        return [(0.0, L, None)]
    cov = []
    for s0, s1, gap, name in sorted(facing):
        if cov and s0 - cov[-1][1] < MIN_FREE:
            cov[-1][1] = max(cov[-1][1], s1)
            cov[-1][2].append((s1 - s0, gap, name))
        else:
            cov.append([s0, s1, [(s1 - s0, gap, name)]])
    if cov[0][0] < MIN_FREE:
        cov[0][0] = 0.0
    if L - cov[-1][1] < MIN_FREE:
        cov[-1][1] = L
    out, s = [], 0.0
    for s0, s1, near in cov:
        if s0 > s:
            out.append((s, s0, None))
        out.append((s0, s1, max(near)[1:]))
        s = s1
    if s < L:
        out.append((s, L, None))
    return out


def _offset(pieces):
    """Move every stretch outwards by its offset and join them again at the corners."""
    lines = []
    for w, off in pieces:
        t = (w.b - w.a)/w.length
        lines.append((w.a + off*np.array([t[1], -t[0]]), t))
    corners = []                         # per piece i the corner(s) between i-1 and i
    for i, (q, t) in enumerate(lines):
        q0, t_0 = lines[i - 1]
        cross = t_0[0]*t[1] - t_0[1]*t[0]
        if abs(cross) > 1e-3:
            s = ((q - q0)[0]*t[1] - (q - q0)[1]*t[0])/cross
            corners.append([q0 + s*t_0])
        else:                            # straight on: a step if the offsets differ
            end = q0 + pieces[i - 1][0].length*t_0
            corners.append([end] if np.hypot(*(end - q)) < 1e-6 else [end, q])
    walls = []
    for i, (w, _) in enumerate(pieces):
        nxt = corners[(i + 1) % len(corners)]
        walls.append(_Wall(corners[i][-1], nxt[0], w.outer, w.element))
        if len(nxt) == 2:
            v = pieces[(i + 1) % len(pieces)][0]
            walls.append(_Wall(nxt[0], nxt[1], w.outer or v.outer, w.element if w.outer else v.element))
    return walls


# --- elements -----------------------------------------------------------------------------------

def _info(e):
    if e is None:
        return {}
    return {"c": e.construction.base or e.construction.name, "U": round(float(e.U), 4), "A": round(float(e.area), 2),
            "to": e.to}


def _azimuth(e):
    return _COMPASS.get(str(e.orientation).upper()) if e.orientation else None


def _side(e):
    """Main compass side of an element, "" without orientation."""
    az = _azimuth(e)
    return "" if az is None else "NESW"[int(((az + 45) % 360)//90)]


def _is_wall(e):
    return e.tilt >= 80 and e.construction.kind != "window" and not e.is_opening


def _sloped(room):
    return [e for e in room.elements if e.to == "outside" and 10 < e.tilt < 80 and _side(e)]


def _largest(elements):
    return max(elements, key=lambda e: e.area, default=None)


def _thickness(e, default):
    a = e.construction.assembly if e is not None else None
    return float(a.thickness) if a is not None else default


def _share(e):
    """Share of a wall's thickness that belongs to this house: half of a party wall."""
    return 0.5 if e is not None and e.to == "neighbour" else 1.0


def _turn(a, b):
    return abs((a - b + 180) % 360 - 180)


def _wall_element(room, azimuth):
    """The outside wall of a room that faces `azimuth`; else a party wall, one to an unheated space or the ground."""
    walls = [e for e in room.elements if _is_wall(e)]
    best = [e for e in walls if e.to == "outside" and _azimuth(e) is not None and _turn(_azimuth(e), azimuth) <= 50]
    if best:
        near = min(_turn(_azimuth(e), azimuth) for e in best)
        return _largest([e for e in best if _turn(_azimuth(e), azimuth) <= near + 1])
    party = [e for e in walls if e.to == "neighbour" and (_azimuth(e) is None or _turn(_azimuth(e), azimuth) <= 50)]
    return _largest(party or [e for e in walls if e.to in ("unheated", "ground")])


def _horizontal(room, covered):
    """Envelope elements above and below a room (tilt up to 10 degrees)."""
    from .hauslabor import GROUPS
    ups, downs = [], []
    for e in room.elements:
        if e.tilt > 10 or e.construction.kind == "window" or e.to not in ("outside", "ground", "unheated"):
            continue
        a, c = e.construction.assembly, e.construction
        way = a.heat_flow if a is not None else {"dach": "up", "boden": "down"}.get(GROUPS.get(c.base or c.name))
        if e.to == "ground":
            way = "down"
        if way not in ("up", "down"):
            way = "down" if covered > 0.5 else "up"
        (ups if way == "up" else downs).append(e)
    return ups, downs


# --- roofs --------------------------------------------------------------------------------------

class _Plane:
    """Roof plane rising from one side: height knee + slope*distance above the storey's floor."""

    def __init__(self, side, box, knee, tilt):
        x0, y0, x1, y1 = box
        k = float(np.tan(np.radians(tilt)))
        self.side, self.k = side, k
        self.g = {"S": (0, k, knee - k*y0), "N": (0, -k, knee + k*y1),
                  "W": (k, 0, knee - k*x0), "E": (-k, 0, knee + k*x1)}[side]

    def at(self, x, y):
        a, b, c = self.g
        return a*x + b*y + c


def _box(polys):
    pts = np.vstack(polys)
    return (*pts.min(axis=0), *pts.max(axis=0))


def _full_box(polys):
    """Bounding box of a storey if the storey fills it, else None."""
    if not polys:
        return None
    x0, y0, x1, y1 = box = _box(polys)
    return box if sum(polygon_area(p) for p in polys) > 0.97*(x1 - x0)*(y1 - y0) else None


def _slopes(rooms, plan):
    """Roof planes of a storey by side, from its sloped elements and knee walls."""
    rs = [n for n, r in rooms.items() if _sloped(r)]
    if not rs:
        return {}
    box, out = _box([plan[n].poly for n in rs]), {}
    for side in "SENW":
        es = [(n, e) for n in rs for e in _sloped(rooms[n]) if _side(e) == side]
        if not es:
            continue
        tilt = sum(e.tilt*e.area for _, e in es)/sum(e.area for _, e in es)
        on = {n for n, _ in es}
        wall = sum(e.area for n in on for e in rooms[n].elements
                   if e.to == "outside" and e.tilt >= 80 and _side(e) == side)
        length = sum(w.length for n in on for w in plan[n].walls
                     if w.outer and _turn(w.azimuth, _COMPASS[side]) <= 45)
        knee = min(wall/length, max(rooms[n].height for n in on)) if length > 0 else 0.0
        out[side] = _Plane(side, box, knee, tilt)
    return out


def _cut(poly, a, b, c):
    """Part of a polygon where a*x + b*y + c >= 0 (Sutherland and Hodgman)."""
    out = []
    for p, q in _edges(poly):
        fp, fq = a*p[0] + b*p[1] + c, a*q[0] + b*q[1] + c
        if fp >= -1e-9:
            out.append(p)
        if (fp > 1e-9 and fq < -1e-9) or (fp < -1e-9 and fq > 1e-9):
            out.append(p + fp/(fp - fq)*(q - p))
    out = [p for i, p in enumerate(out) if np.hypot(*(p - out[i - 1])) > 1e-6]
    return np.array(out) if len(out) > 2 and abs(polygon_area(out)) > 1e-3 else None


def _regions(poly, planes, ceiling):
    """[(polygon, i)]: where roof plane i is the lowest, and (polygon, None) under the flat ceiling."""
    if not planes:
        return [(poly, None)]
    out, flat = [], poly
    for i, p in enumerate(planes):
        a, b, c = p.g
        if flat is not None:
            flat = _cut(flat, a, b, c - ceiling)
        q = _cut(poly, -a, -b, ceiling - c)
        for j, o in enumerate(planes):
            if j != i and q is not None:
                q = _cut(q, *(v - w for v, w in zip(o.g, p.g, strict=True)))
        if q is not None:
            out.append((q, i))
    return out + ([(flat, None)] if flat is not None else [])


def _split(poly, box):
    """[(polygon, inside)]: the parts of a polygon inside and outside a rectangle."""
    x0, y0, x1, y1 = box
    out, rest = [], poly
    for a, b, c in ((1, 0, -x0), (-1, 0, x1), (0, 1, -y0), (0, -1, y1)):
        q = _cut(rest, -a, -b, -c)
        if q is not None:
            out.append((q, False))
        rest = _cut(rest, a, b, c)
        if rest is None:
            return out
    return out + [(rest, True)]


def _profile(a, b, h, planes, base=0.0):
    """Corner points (s, height) of the top of a wall from a to b under roof planes and ceiling h.

    The stretch where the roof lies below `base` runs along `base`.
    """
    L = float(np.hypot(*(b - a)))
    at = lambda s: min([h] + [p.at(*(a + s/L*(b - a))) for p in planes])
    f = [(p.at(*a), (p.at(*b) - p.at(*a))/L) for p in planes] + [(h, 0.0), (base, 0.0)]
    s = {0.0, L}
    for i, (c0, m0) in enumerate(f):
        for c1, m1 in f[:i]:
            if abs(m0 - m1) > 1e-9 and 1e-6 < (x := (c1 - c0)/(m0 - m1)) < L - 1e-6:
                s.add(x)
    pts = [(x, max(at(x), base)) for x in sorted(s)]
    keep = [q for i, q in enumerate(pts) if i in (0, len(pts) - 1) or abs(
        (q[1] - pts[i - 1][1])*(pts[i + 1][0] - q[0]) - (pts[i + 1][1] - q[1])*(q[0] - pts[i - 1][0])) > 1e-6]
    return keep


def _wall(a, b, z0, h, planes, base=0.0):
    """Vertical face from a to b between base and the roof, or None if nothing is left."""
    L = float(np.hypot(*(b - a)))
    if L < 1e-3:
        return None
    top = _profile(a, b, h, planes, base)
    high = [i for i, (_, z) in enumerate(top) if z > base + 0.01]
    if not high:
        return None
    top = top[max(high[0] - 1, 0):high[-1] + 2]          # only where there is a wall
    pts = [(top[0][0], base), (top[-1][0], base)] + top[::-1]
    pts = [p for i, p in enumerate(pts) if abs(p[0] - pts[i - 1][0]) + abs(p[1] - pts[i - 1][1]) > 1e-6]
    if len(pts) < 3:
        return None
    return _r([(*(a + s/L*(b - a)), z0 + z) for s, z in pts])


def _attic(group, slopes):
    """Faces of the cold roof space over the rooms `group` and whether its shape is assumed."""
    polys = [p.poly for p, _, _, _ in group]
    ceiling, floor = group[0][2], group[0][3]
    planes = list(slopes.values())
    guess = not planes
    box = x0, y0, x1, y1 = _box(polys)
    if guess:
        pair, floor = ("SN" if x1 - x0 >= y1 - y0 else "WE"), ceiling
        planes = [_Plane(s, box, 0.0, ATTIC_PITCH) for s in pair]
    elif len(planes) == 1:               # a slope on one side only: the other one alike
        s = planes[0].side
        other = {"S": "N", "N": "S", "E": "W", "W": "E"}[s]
        q = _Plane(other, box, 0.0, np.degrees(np.arctan(planes[0].k)))
        edge = {"S": (x0, y0), "N": (x0, y1), "W": (x0, y0), "E": (x1, y0)}[s]
        q.g = (q.g[0], q.g[1], q.g[2] + planes[0].at(*edge))
        planes.append(q)
        guess = True
    base, out = ceiling - floor, []
    plans = [p for p, _, _, _ in group]
    if _full_box(polys):                 # a plain rectangle: one roof without the seams of the rooms
        q = np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
        plans = [_Plan([_Wall(a, b, True, None) for a, b in _edges(q)])]
    for p in plans:
        for region, i in _regions(p.poly, planes, 1e3):
            q = _cut(region, planes[i].g[0], planes[i].g[1], planes[i].g[2] - base)
            if q is not None:
                out.append({"p": _r([(x, y, floor + planes[i].at(x, y)) for x, y in q]), "kind": "attic"})
        for w in p.walls:
            face = _wall(w.a, w.b, floor, 1e3, planes, base) if w.outer else None
            if face is not None:
                out.append({"p": face, "kind": "attic"})
    return out, guess


def _cellar(polys, z0):
    """Unheated cellar under the floor polygons `polys`, without walls between them."""
    from .hvac.placement import CELLAR_HEIGHT
    z, out = z0 - CELLAR_HEIGHT, []
    for i, poly in enumerate(polys):
        out.append(_r([(x, y, z) for x, y in poly[::-1]]))
        for a, b in _edges(poly):
            facing = [f for j, q in enumerate(polys) if j != i for c, d in _edges(q)
                      if (f := _facing(a, b, c, d, str(j))) is not None]
            L = float(np.hypot(*(b - a)))
            for s0, s1, near in _stretches(L, facing):
                if near is None:
                    p, q = a + s0/L*(b - a), a + s1/L*(b - a)
                    out.append(_r([(*p, z), (*q, z), (*q, z0), (*p, z0)]))
    return [{"p": p, "kind": "cellar", "room": None, "level": -1} for p in out]


# --- windows and doors --------------------------------------------------------------------------

def _is_door(e):
    return e.construction.kind != "window" or any(k in e.name.lower() for k in ("tuer", "tür", "door"))


def _openings(room, walls, z0, h, planes, base, missing):
    """Windows and doors of a room on its outside walls; fills the list `missing`."""
    if missing is not None:
        for w in walls:
            if w.outer and w.element is None and w.length > MIN_FREE:
                missing.append(f"{room.name}: Zur Außenkante nach {_word(w.azimuth)} ({_de(w.length)} m) "
                               "fehlt ein Bauteil.")
        faced = [w.azimuth for w in walls if w.outer]
        for e in room.elements:
            if e.to == "outside" and _is_wall(e) and _azimuth(e) is not None \
                    and not any(_turn(_azimuth(e), az) <= 50 for az in faced):
                missing.append(f"{room.name}: {_de(e.area)} m² Wand nach {_word(_azimuth(e))}, "
                               "aber keine Außenkante dort.")
    by_wall, out = {}, []
    for e in room.elements:
        if e.to != "outside" or e.tilt < 80 or not e.is_opening and e.construction.kind != "window":
            continue
        az = _azimuth(e)
        fit = [w for w in walls if w.outer and az is not None and _turn(w.azimuth, az) <= 50]
        if fit:
            by_wall.setdefault(id(w := max(fit, key=lambda w: w.length)), (w, []))[1].append(e)
        elif missing is not None:
            what = "Tür" if e.construction.kind != "window" else "Fenster"
            missing.append(f"{room.name}: {what} mit {_de(e.area)} m² ohne Außenkante"
                           + (f" nach {_word(az)}." if az is not None else ", die Himmelsrichtung fehlt."))
    for w, es in by_wall.values():
        t = (w.b - w.a)/w.length
        n = _OFF*np.array([t[1], -t[0]])
        for k, e in enumerate(es):
            m = (k + 0.5)*w.length/len(es)
            top = min([h] + [p.at(*(w.a + m*t)) for p in planes]) - 0.15
            high = 2.1 if _is_door(e) else 1.3 if e.area >= 1.2 else float(np.sqrt(e.area))
            high = min(high, top - 0.05)
            wide = min(e.area/high, 0.9*w.length/len(es)) if high > 0.1 else 0
            if wide <= 0:
                continue
            high = min(e.area/wide, top - 0.05)
            sill = 0.05 if _is_door(e) else max(0.05, min(0.9, top - 0.1 - high))
            a, b = w.a + (m - wide/2)*t + n, w.a + (m + wide/2)*t + n
            out.append({"p": _r([(*a, z0 + sill), (*b, z0 + sill), (*b, z0 + sill + high), (*a, z0 + sill + high)]),
                        "kind": "window" if e.construction.kind == "window" else "door", **base, **_info(e)})
    return out


def _roof_windows(room, side, face, base):
    """Roof windows of a room in the middle of a roof face, side by side."""
    es = [e for e in _sloped(room) if e.construction.kind == "window" and _side(e) == side]
    if not es:
        return []
    f = np.array(face)
    n = np.sum([np.cross(p - f[0], q - f[0]) for p, q in _edges(f)], axis=0)
    n = n/np.linalg.norm(n)
    u = np.cross([0, 0, 1], n)
    u = u/np.linalg.norm(u)                  # along the eaves
    v = np.cross(n, u)                       # up the slope
    c0 = f.mean(axis=0)
    s, r = (f - c0) @ u, (f - c0) @ v
    out = []
    for k, e in enumerate(es):
        high = min(1.5*np.sqrt(e.area/1.5), 0.85*np.ptp(r))
        wide = min(e.area/high, 0.9*np.ptp(s)/len(es))
        c = c0 + (s.min() + (k + 0.5)*np.ptp(s)/len(es))*u + (r.min() + r.max())/2*v + _OFF*n
        out.append({"p": _r([c + x*wide/2*u + y*high/2*v for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]),
                    "kind": "window", **base, **_info(e)})
    return out


# --- small helpers ------------------------------------------------------------------------------

def _covered(poly, upper):
    """Share of a room that lies under rooms of the next storey."""
    from .plotting import _grid_inside, _inside
    pts = _grid_inside(poly, 24)
    if not upper or not len(pts):
        return 0.0
    return float(np.mean(np.any([_inside(pts, p) for p in upper], axis=0)))


def _word(azimuth):
    return ("Norden", "Nordosten", "Osten", "Südosten", "Süden", "Südwesten", "Westen",
            "Nordwesten")[int(((azimuth + 22.5) % 360)//45)]


def _de(x):
    return f"{x:.1f}".replace(".", ",")


def _r(points):
    return [[round(float(v), 3) for v in p] for p in points]
