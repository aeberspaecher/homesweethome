"""Hydraulic schematics of heating networks.

`draw_network` draws a `HydraulicNetwork` as a schematic in the style of
the usual installation diagrams: pipes as lines (coloured by the water
temperature when a solved `NetworkResult` is given, with arrows in the flow
direction), and symbols for the components of every branch:

* heat source (boiler, heat pump): a box with the source name,
* pump: a circle with a triangle pointing in the flow direction,
* valve: two triangles tip to tip (bow tie),
* radiator: a box with vertical fins; underfloor heating (n < 1.2): a meander,
* hydraulic separator: a branch whose name contains "Weiche": a vertical vessel,
* buffer for heating water: a branch whose name contains "Pufferspeicher": a vessel with its name,
* hot water tank: a branch whose name contains "Warmwasserspeicher": a vessel of drinking water (blue) with
  the coil of the heating water in it,
* three-way mixing valve: a bow tie with a third port at its outlet node.

The positions come from a *layout*: node coordinates and, optionally,
corner points for each branch, so that supply and return run in parallel
lines as in a real diagram. Symbols sit at the middle of the branch (or at
the fraction given in the layout).

Example
-------
>>> import matplotlib
>>> matplotlib.use("Agg")
>>> import matplotlib.pyplot as plt
>>> from homesweethome.hvac import Emitter, HydraulicNetwork, Pump, Source, Valve
>>> from homesweethome.hvac.schematic import draw_network
>>> net = HydraulicNetwork()
>>> _ = net.add_branch("Kessel", "R", "V", Pump(mode="flow", setting=0.3), source=Source(55.0))
>>> _ = net.add_branch("Heizkörper", "V", "R", Valve(0.5), emitter=Emitter.radiator(2000))
>>> layout = {"nodes": {"V": (2, 1), "R": (2, 0)},
...           "paths": {"Kessel": [(0, 0), (0, 1)], "Heizkörper": [(4, 1), (4, 0)]}}
>>> fig, ax = plt.subplots()
>>> artists = draw_network(ax, net, layout, net.solve())
"""

import numpy as np
from matplotlib import colors as mcolors
from matplotlib import patches
from matplotlib.collections import LineCollection
from matplotlib.transforms import Affine2D

from .hydraulics import Pipe, Valve

SUPPLY = "#C0392B"
RETURN = "#2E5C8A"


# --- geometry helpers -------------------------------------------------------------------
def _polyline(branch, layout):
    nodes = layout["nodes"]
    pts = [nodes[branch.a]] + list(layout.get("paths", {}).get(branch.name, [])) + [nodes[branch.b]]
    return np.array(pts, float)


def _point_at(pts, frac):
    """Point and direction (unit vector) at a fraction of the polyline length."""
    seg = np.diff(pts, axis=0)
    L = np.hypot(seg[:, 0], seg[:, 1])
    tot = L.sum()
    if tot == 0:
        return pts[0], np.array([1.0, 0.0])
    s = frac*tot
    k = int(np.searchsorted(np.cumsum(L), s))
    k = min(k, len(L) - 1)
    s0 = np.cumsum(L)[k] - L[k]
    t = (s - s0)/L[k] if L[k] > 0 else 0
    return pts[k] + t*seg[k], seg[k]/max(L[k], 1e-12)


def _default_frac(pts):
    """Fraction of the length at the middle of the middle segment (the drop between
    supply and return line for a branch drawn with two corner points)."""
    seg = np.diff(pts, axis=0)
    L = np.hypot(seg[:, 0], seg[:, 1])
    k = len(L)//2 if len(L) % 2 == 1 else len(L)//2 - 1 if len(L) > 1 else 0
    if len(L) == 2:
        k = int(np.argmax(L))
    tot = L.sum()
    return (L[:k].sum() + 0.5*L[k])/tot if tot > 0 else 0.5


def _frac_shift(pts, frac, dist):
    """Fraction moved by a distance (data units) along the polyline."""
    seg = np.diff(pts, axis=0)
    tot = np.hypot(seg[:, 0], seg[:, 1]).sum()
    return float(np.clip(frac + dist/tot, 0.02, 0.98)) if tot > 0 else frac


def _split(pts, frac):
    """Split a polyline at a fraction of its length."""
    p, _ = _point_at(pts, frac)
    seg = np.diff(pts, axis=0)
    L = np.cumsum(np.hypot(seg[:, 0], seg[:, 1]))
    s = frac*L[-1]
    k = int(np.searchsorted(L, s))
    k = min(k, len(seg) - 1)
    return np.vstack([pts[:k + 1], p]), np.vstack([p, pts[k + 1:]])


def _place(ax, angle_deg, xy):
    return Affine2D().rotate_deg(angle_deg).translate(*xy) + ax.transData


# --- symbols ------------------------------------------------------------------------------
def _pump(ax, xy, d, s, color="k"):
    ang = np.degrees(np.arctan2(d[1], d[0]))
    tr = _place(ax, ang, xy)
    ax.add_patch(patches.Circle((0, 0), 0.5*s, fc="white", ec=color, lw=1.4, transform=tr, zorder=5))
    ax.add_patch(patches.Polygon([(-0.32*s, 0.36*s), (-0.32*s, -0.36*s), (0.45*s, 0)], closed=True,
                                 fc=color, ec=color, transform=tr, zorder=6))


def _valve(ax, xy, d, s, color="k", third=None):
    ang = np.degrees(np.arctan2(d[1], d[0]))
    tr = _place(ax, ang, xy)
    w, h = 0.4*s, 0.3*s
    for sgn in (-1, 1):
        ax.add_patch(patches.Polygon([(0, 0), (sgn*w, h), (sgn*w, -h)], closed=True, fc="white",
                                     ec=color, lw=1.2, transform=tr, zorder=5))
    if third is not None:
        ax.add_patch(patches.Polygon([(0, 0), (-h, -w), (h, -w)], closed=True, fc=color, ec=color,
                                     lw=1.2, transform=tr, zorder=5))


def _radiator(ax, xy, d, s, color="k"):
    tr = _place(ax, 0.0, xy)
    w, h = 1.1*s, 0.7*s
    ax.add_patch(patches.Rectangle((-w/2, -h/2), w, h, fc="white", ec=color, lw=1.3, transform=tr,
                                   zorder=5))
    for x in np.linspace(-w/2, w/2, 7)[1:-1]:
        ax.plot([x, x], [-h/2, h/2], color=color, lw=0.8, transform=tr, zorder=6)


def _underfloor(ax, xy, d, s, color="k"):
    tr = _place(ax, 0.0, xy)
    w, h = 1.2*s, 0.7*s
    ax.add_patch(patches.Rectangle((-w/2, -h/2), w, h, fc="white", ec=color, lw=1.0, ls="--",
                                   transform=tr, zorder=5))
    xs = np.linspace(-0.45*w, 0.45*w, 7)
    path = []
    for k, x in enumerate(xs):
        y0, y1 = (-0.35*h, 0.35*h) if k % 2 == 0 else (0.35*h, -0.35*h)
        path += [(x, y0), (x, y1)]
    path = np.array(path)
    ax.plot(path[:, 0], path[:, 1], color=SUPPLY, lw=1.0, transform=tr, zorder=6)


def _source(ax, xy, s, name, color="k"):
    w, h = 2.4*s, 1.4*s
    ax.add_patch(patches.FancyBboxPatch((xy[0] - w/2, xy[1] - h/2), w, h,
                                        boxstyle=f"round,pad=0,rounding_size={0.12*s}",
                                        fc="#FBEEE6", ec=color, lw=1.4, zorder=5))
    ax.add_patch(patches.Polygon([(xy[0] - 0.22*s, xy[1] - 0.35*s), (xy[0] + 0.22*s, xy[1] - 0.35*s),
                                  (xy[0], xy[1] + 0.15*s)], closed=True, fc="#E67E22", ec="none",
                                 zorder=6))
    ax.text(xy[0], xy[1] + 0.38*s, name, ha="center", va="center", fontsize=7, zorder=7)


def _separator(ax, pts, s, color="k"):
    x = pts[:, 0].mean()
    y0, y1 = pts[:, 1].min(), pts[:, 1].max()
    w = 0.6*s
    ax.add_patch(patches.FancyBboxPatch((x - w/2, y0 - 0.2*s), w, (y1 - y0) + 0.4*s,
                                        boxstyle=f"round,pad=0,rounding_size={0.25*s}",
                                        fc="#ECECEC", ec=color, lw=1.4, zorder=4))
    ax.text(x, y0 - 0.45*s, "Weiche", ha="center", va="top", fontsize=7.5)


def _tank(ax, xy, s, name, drinking=False, color="k"):
    w, h = 2.2*s, 3.2*s
    ax.add_patch(patches.FancyBboxPatch((xy[0] - w/2, xy[1] - h/2), w, h,
                                        boxstyle=f"round,pad=0,rounding_size={0.5*s}",
                                        fc="#D6EAF5" if drinking else "#F3E3DC", ec=color, lw=1.4, zorder=4))
    if drinking:
        t = np.linspace(0, 1, 200)
        ax.plot(xy[0] + 0.55*s*np.sin(8*np.pi*t), xy[1] + (t - 0.5)*2.2*s, color=SUPPLY, lw=1.2, zorder=5)
    ax.text(xy[0], xy[1] - 0.62*h, f"{name}\n({'Trinkwasser' if drinking else 'Heizwasser'})", ha="center", va="top",
            fontsize=7.5, zorder=7, bbox=dict(fc="white", ec="none", alpha=0.85, pad=0.5))


def _arrow(ax, pts, color, s):
    p, d = _point_at(pts, 0.25)
    ax.annotate("", xy=p + 0.3*s*d, xytext=p - 0.3*s*d,
                arrowprops=dict(arrowstyle="-|>", color=color, lw=0, mutation_scale=9), zorder=4)


# --- main --------------------------------------------------------------------------------
def draw_network(ax, network, layout, result=None, labels="auto", cmap="coolwarm", tlim=None,
                 size=0.5, lw=2.2, title=None, node_labels=False, fontsize=7,
                 by_diameter=False):
    """Draw a hydraulic network as a schematic.

    Parameters
    ----------
    ax : matplotlib Axes
    network : HydraulicNetwork
    layout : dict
        "nodes": node -> (x, y); optional "paths": branch -> list of corner
        points; optional "symbol_at": branch -> fraction of the length (0.5);
        optional "hide": branches not to draw; optional "labels": branch ->
        (dx, dy) offset of its label.
    result : NetworkResult, optional
        Colours the pipes by temperature, adds flow arrows and labels.
    labels : "auto", bool
        Labels with volume flow and temperatures ("auto": emitters, sources
        and pumps when a result is given).
    cmap : str
        Colour map for the water temperature.
    tlim : (float, float), optional
        Temperature range of the colour map (default: from the result).
    size : float
        Symbol size in data units.
    lw : float
        Line width of the pipes in points.
    by_diameter : bool
        Draw every pipe as wide as its inner diameter asks for: `lw` is the width of the widest
        pipe, branches without pipe get it too.
    fontsize : float
        Size of the labels in points (smaller for crowded schematics).

    Returns
    -------
    matplotlib.cm.ScalarMappable or None
        For a colour bar, when a result is given.
    """
    hide = set(layout.get("hide", ()))
    at = layout.get("symbol_at", {})
    offsets = layout.get("labels", {})
    if result is not None:
        temps = list(result.theta.values()) + list(result.theta_out.values())
        lo, hi = tlim or (np.floor(min(temps)), np.ceil(max(temps)))
        norm = mcolors.Normalize(lo, hi)
        cm = matplotlib_cmap(cmap)
        col = lambda t: cm(norm(t))
    bore = {br.name: max((e.diameter for e in br.elements if isinstance(e, Pipe)), default=None)
            for br in network.branches} if by_diameter else {}
    widest = max((d for d in bore.values() if d), default=1.0)
    mixers = {m.name: m for m in network.mixers}
    mixer_drawn = set()
    for br in network.branches:
        if br.name in hide:
            continue
        pts = _polyline(br, layout)
        q = result.flow[br.name] if result is not None else 1.0
        forward = q >= 0
        if result is not None:
            a = br.a if forward else br.b
            t_in, t_out = result.theta[a], result.theta_out[br.name]
            if abs(q) < 1e-6:
                c_in = c_out = "#BBBBBB"
            else:
                c_in, c_out = col(t_in), col(t_out)
        else:
            c_in = c_out = "#555555"
        width = lw*(bore.get(br.name) or widest)/widest
        frac = at.get(br.name, _default_frac(pts))
        first, second = _split(pts, frac)
        if not forward:
            first, second = second, first
        ax.add_collection(LineCollection([first], colors=[c_in if forward else c_out], lw=width, zorder=2,
                                         capstyle="round"))
        ax.add_collection(LineCollection([second], colors=[c_out if forward else c_in], lw=width, zorder=2,
                                         capstyle="round"))
        p, d = _point_at(pts, frac)
        if not forward:
            d = -d
        if result is not None and abs(q) > 1e-6:
            _arrow(ax, pts if forward else pts[::-1], "k", size)
        # symbols
        mixer = next((m for m in mixers.values() if br.name.startswith(m.name + ":")), None)
        if "weiche" in br.name.lower():
            _separator(ax, pts, size)
        elif "pufferspeicher" in br.name.lower():
            _tank(ax, p, size, "Pufferspeicher")
        elif "warmwasserspeicher" in br.name.lower():
            _tank(ax, p, size, "Warmwasserspeicher", drinking=True)
        elif mixer is not None:
            if mixer.name not in mixer_drawn:
                xy = np.array(layout["nodes"][mixer.out], float)
                sup = _polyline(network.branch(mixer.name + ":vorlauf"), layout)
                dd = sup[-1] - sup[-2]
                _valve(ax, xy - 0.0*dd, dd/np.hypot(*dd), size, third=True)
                mixer_drawn.add(mixer.name)
        else:
            if br.source is not None:
                _source(ax, p, size, br.source.name or br.name)
            elif br.emitter is not None:
                if br.emitter.n < 1.2:
                    _underfloor(ax, p, d, size)
                else:
                    _radiator(ax, p, d, size)
            pump = br.pump
            if pump is not None:
                pp, pd = _point_at(pts, _frac_shift(pts, frac, 1.25*size) if br.source is not None else frac)
                _pump(ax, pp, pd if forward else -pd, 0.8*size)
            if br.emitter is not None and any(isinstance(e, Valve) for e in br.elements):
                vp, vd = _point_at(pts, _frac_shift(pts, frac, -1.1*size))
                _valve(ax, vp, vd, 0.6*size)
            elif br.source is None and br.emitter is None and pump is None and \
                    any(isinstance(e, Valve) for e in br.elements):
                _valve(ax, p, d, 0.7*size)
        # labels
        show = labels is True or (labels == "auto" and result is not None and
                                  (br.emitter is not None or br.source is not None or br.pump is not None))
        if show and result is not None:
            if br.emitter is not None:
                default, ha = (0.75*size, 0.45*size), "left"
            elif br.source is not None:
                default, ha = (-1.5*size, 0.45*size), "right"
            else:
                default, ha = (0.0, -0.75*size), "center"
            dx, dy = offsets.get(br.name, default)
            if br.name in offsets:
                ha = "center"
            # make room for the label (approximate text extent in data units)
            wtxt = 3.4*size*fontsize/7
            x0 = p[0] + dx - (wtxt if ha == "right" else wtxt/2 if ha == "center" else 0.0)
            ax.update_datalim([(x0, p[1] + dy - 1.2*size), (x0 + wtxt, p[1] + dy)])
            txt = f"{abs(q)*1000:.0f} l/h"
            if br.emitter is not None and br.emitter.name:
                txt = f"{br.emitter.name}\n" + txt
            if br.emitter is not None or br.source is not None:
                txt += f"\n{t_in:.1f} → {t_out:.1f} °C"
                if br.emitter is not None:
                    txt += f"\n{-result.heat[br.name]:.0f} W"
                else:
                    txt += f"\n{result.heat[br.name]/1000:.1f} kW"
            elif br.name in result.head:
                txt += f"\n{result.head[br.name]:.1f} m"
            ax.text(p[0] + dx, p[1] + dy, txt, ha=ha, va="top", fontsize=fontsize, zorder=8,
                    bbox=dict(fc="white", ec="none", alpha=0.75, pad=0.5))
    if node_labels:
        for n, xy in layout["nodes"].items():
            ax.text(xy[0], xy[1], n, fontsize=6, color="grey", ha="left", va="bottom")
    ax.set_aspect("equal")
    ax.autoscale_view()
    ax.margins(0.06)
    ax.axis("off")
    if title:
        ax.set_title(title, fontsize=10)
    if result is not None:
        import matplotlib.cm as mcm
        sm = mcm.ScalarMappable(norm=norm, cmap=cm)
        sm.set_array([])
        return sm
    return None


def matplotlib_cmap(name):
    import matplotlib
    return matplotlib.colormaps[name]


def etagenanlage_layout():
    """Layout of `homesweethome.hvac.examples.etagenanlage` (supply above, return below)."""
    nodes = {
        "WR": (2.0, 0.0), "WV": (2.0, 2.0), "V": (4.0, 2.0), "R": (4.0, 0.0),
        # HK1 (1st floor) and the riser to the 2nd floor
        "V1": (6.5, 4.0), "R1": (6.5, 3.0), "H1": (16.0, 4.0), "H2": (17.5, 4.0),
        "V2": (17.5, 7.0), "R2": (6.5, 6.0),
        # HK2 (ground floor, mixed)
        "M": (6.0, -2.0), "F": (8.0, -2.0), "FR": (8.0, -3.0),
    }
    paths = {
        "Kessel": [(0.0, 0.0), (0.0, 2.0)],
        "HK1 Pumpe": [(4.0, 4.0)],
        "HK1 Rücklauf": [(4.6, 3.0), (4.6, 0.0)],
        "1.OG HK1": [(8.0, 4.0), (8.0, 3.0)],
        "1.OG HK2": [(10.8, 4.0), (10.8, 3.0)],
        "1.OG HK3": [(13.6, 4.0), (13.6, 3.0)],
        "Hahnblock Heizkörper": [(16.0, 2.6), (17.5, 2.6)],
        "Hahnblock Bypass": [],
        "2.OG HK1": [(8.5, 7.0), (8.5, 6.0)],
        "2.OG HK2": [(11.5, 7.0), (11.5, 6.0)],
        "2.OG HK3": [(14.5, 7.0), (14.5, 6.0)],
        "Rücklauf 2.OG": [(5.6, 6.0), (5.6, 3.0)],
        "Mischer HK2:vorlauf": [(5.2, 2.0), (5.2, -2.0)],
        "Mischer HK2:bypass": [(6.0, -3.0)],
        "HK2 Rücklauf": [(4.6, -3.0), (4.6, 0.0)],
        "FBH Kreis 1": [(9.5, -2.0), (9.5, -3.0)],
        "FBH Kreis 2": [(12.3, -2.0), (12.3, -3.0)],
        "EG HK1": [(15.1, -2.0), (15.1, -3.0)],
        "EG HK2": [(17.9, -2.0), (17.9, -3.0)],
    }
    return {"nodes": nodes, "paths": paths,
            "symbol_at": {"Kessel": 0.5, "HK1 Pumpe": 0.75, "HK2 Pumpe": 0.5,
                          "Steigleitung 2.OG": 0.5, "Hahnblock Bypass": 0.5},
            "labels": {"HK1 Pumpe": (-0.9, 0.3), "HK2 Pumpe": (0.0, 0.9),
                       "Hahnblock Heizkörper": (0.0, -0.45)},
            "hide": ()}
