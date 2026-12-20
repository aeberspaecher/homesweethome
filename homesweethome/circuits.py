"""Circuit diagrams of the thermal models: resistor chains, RC elements, a room.

The electrical analogy behind `homesweethome.network` (temperature as
voltage, heat flow as current, thermal resistance as resistor, heat capacity
as capacitor to the reference) is easier to grasp as a picture. The
functions here draw these pictures with matplotlib, in the symbols of
DIN EN 60617 (resistor as a rectangle, capacitor as two plates, the
reference as a ground symbol); temperature boundaries are drawn as circles
(ideal voltage sources), heat inputs as arrows (current sources).

Every function draws into a given axes, switches its frame off and returns
it. The drawings are schematic: the size of a symbol says nothing about its
value.

References
----------
DIN EN 60617-4:1997, Graphical symbols for diagrams, passive components.
DIN EN ISO 6946:2018, resistances in series for the U-value.
DIN EN ISO 13786:2018, dynamic thermal characteristics.
"""

import numpy as np

# Geometry of the symbols, in the axes' data units.
_L = 1.25        # length of a resistor segment
_BOX_W = 0.55
_BOX_H = 0.2
_PLATE = 0.32    # capacitor plate width
_GAP = 0.08      # capacitor plate gap
_DROP = 0.75     # length of a capacitor branch from the node to the ground
_SRC_R = 0.17    # radius of a temperature source

WIRE = dict(color="0.15", lw=1.2, solid_capstyle="round", zorder=2)
WARM = "#B22222"
COLD = "#1F4E79"


def _wire(ax, xs, ys):
    ax.plot(xs, ys, **WIRE)


def _ground(ax, x, y):
    """Ground (reference) symbol hanging below (x, y)."""
    for k, w in enumerate((0.26, 0.17, 0.08)):
        ax.plot([x - w/2, x + w/2], [y - 0.06*k]*2, color="0.15", lw=1.2, zorder=2)


def _node(ax, x, y):
    ax.plot(x, y, "o", color="0.15", ms=4.5, zorder=4)


def resistor(ax, x0, x1, y, label=None, below=None, colour="white", fontsize=8):
    """Horizontal resistor from x0 to x1 at height y, value above, name below."""
    xm = 0.5*(x0 + x1)
    w = min(_BOX_W, 0.8*abs(x1 - x0))
    _wire(ax, [x0, xm - w/2], [y, y])
    _wire(ax, [xm + w/2, x1], [y, y])
    from matplotlib.patches import Rectangle
    ax.add_patch(Rectangle((xm - w/2, y - _BOX_H/2), w, _BOX_H, facecolor=colour,
                           edgecolor="0.15", lw=1.2, zorder=3))
    if label:
        ax.text(xm, y + _BOX_H/2 + 0.06, label, ha="center", va="bottom", fontsize=fontsize)
    if below:
        ax.text(xm, y - _BOX_H/2 - 0.06, below, ha="center", va="top", fontsize=fontsize - 1,
                color="0.3")


def capacitor(ax, x, y, label=None, drop=_DROP, fontsize=8):
    """Capacitor from the node (x, y) down to the reference."""
    ym = y - 0.5*drop
    _wire(ax, [x, x], [y, ym + _GAP/2])
    _wire(ax, [x, x], [ym - _GAP/2, y - drop])
    for yp in (ym + _GAP/2, ym - _GAP/2):
        ax.plot([x - _PLATE/2, x + _PLATE/2], [yp, yp], color="0.15", lw=2.2, zorder=3)
    _ground(ax, x, y - drop)
    if label:
        ax.text(x + _PLATE/2 + 0.06, ym, label, ha="left", va="center", fontsize=fontsize)


def source(ax, x, y, label=None, side="left", colour="0.15", drop=_DROP, fontsize=9):
    """Temperature boundary (ideal source) at (x, y), connected to the reference."""
    from matplotlib.patches import Circle
    ax.add_patch(Circle((x, y - 0.5*drop), _SRC_R, facecolor="white", edgecolor=colour,
                        lw=1.5, zorder=3))
    ax.plot([x - 0.07, x + 0.07], [y - 0.5*drop + 0.06]*2, color=colour, lw=1, zorder=4)
    ax.plot([x, x], [y - 0.5*drop + 0.06 - 0.07, y - 0.5*drop + 0.06 + 0.07], color=colour,
            lw=1, zorder=4)
    _wire(ax, [x, x], [y, y - 0.5*drop + _SRC_R])
    _wire(ax, [x, x], [y - 0.5*drop - _SRC_R, y - drop])
    _ground(ax, x, y - drop)
    if label:
        dx = -(_SRC_R + 0.08) if side == "left" else _SRC_R + 0.08
        ax.text(x + dx, y - 0.5*drop, label, ha="right" if side == "left" else "left",
                va="center", fontsize=fontsize, color=colour)


def heat_input(ax, x, y, label, length=0.55, fontsize=8, colour="#B5651D", side="top"):
    """Heat input (current source) as an arrow pointing down onto (x, y).

    The label sits above the arrow (``side="top"``) or right of it.
    """
    ax.annotate("", (x, y + 0.03), (x, y + length),
                arrowprops=dict(arrowstyle="-|>", color=colour, lw=1.5), zorder=5)
    if side == "top":
        ax.text(x, y + length + 0.05, label, ha="center", va="bottom", fontsize=fontsize,
                color=colour)
    else:
        ax.text(x + 0.1, y + length, label, ha="left", va="center", fontsize=fontsize,
                color=colour)


def _finish(ax, pad=0.3):
    ax.set_aspect("equal")
    ax.axis("off")
    ax.relim()
    ax.autoscale_view()
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    ax.set_xlim(x0 - pad, x1 + pad)
    ax.set_ylim(y0 - pad, y1 + pad)
    return ax


def plot_chain(ax, R, C=None, R_labels=None, C_labels=None, names=None, node_labels=None,
               left="θ_i", right="θ_e", y=0.0, colours=None):
    """Ladder of resistors with optional capacitors at the inner nodes.

    Draws ``left - R[0] - (C[0]) - R[1] - ... - R[n] - right``: the chain
    of a layered assembly (DIN EN ISO 6946, without C) or of an RC element
    (with C, one capacitor less than resistors).

    Parameters
    ----------
    R : sequence of float
        Resistances, only used for their number unless labels are missing.
    C : sequence of float, optional
        Capacities at the nodes between the resistors (len(R) - 1 of them).
    R_labels, C_labels, names, node_labels : sequence of str, optional
        Text above each resistor, beside each capacitor, below each
        resistor, and above each inner node.
    colours : sequence of colours, optional
        Fill of each resistor box (e.g. the material colours).
    left, right : str
        Labels of the two temperature boundaries; None for no source.
    """
    n = len(R)
    if C is not None and len(C) != n - 1:
        raise ValueError("need one capacity less than resistances")
    R_labels = R_labels or [f"{r:.3g}" for r in R]
    xs = np.arange(n + 1)*_L
    for k in range(n):
        resistor(ax, xs[k], xs[k + 1], y, R_labels[k], names[k] if names else None,
                 colour=colours[k] if colours else "white")
    for k in range(1, n):
        _node(ax, xs[k], y)
        if C is not None:
            capacitor(ax, xs[k], y, C_labels[k - 1] if C_labels else f"{C[k - 1]:.3g}")
        if node_labels:
            ax.text(xs[k], y + 0.42, node_labels[k - 1], ha="center", va="bottom", fontsize=8,
                    color=WARM)
    if left is not None:
        _node(ax, xs[0], y)
        source(ax, xs[0], y, left, side="left", colour=WARM)
    if right is not None:
        _node(ax, xs[-1], y)
        source(ax, xs[-1], y, right, side="right", colour=COLD)
    return _finish(ax)


def plot_resistance_chain(ax, assembly, theta_i=20.0, theta_e=-5.0, section=None, values=True):
    """The assembly as resistors in series, with the temperatures between them.

    One resistor per layer plus the surface resistances R_si and R_se; above
    the inner nodes the steady temperatures, so the picture is the circuit
    behind `homesweethome.plotting.plot_temperature`.
    """
    a = assembly if section is None else assembly.section(section)
    if not a.homogeneous:
        a = a.section(len(a.sections()) - 1)
    R = [a.R_si] + list(a.layer_resistances()) + [a.R_se]
    names = ["R_si"] + [_short(layer.name) for layer in a.layers] + ["R_se"]
    prof = a.temperature_profile(theta_i, theta_e)
    nodes = [f"{t:.1f} °C" for t in prof.theta] if values else None
    labels = [f"{r:.3f}" if r < 0.995 else f"{r:.2f}" for r in R]
    from .plotting import _colour
    colours = ["white"] + [_colour(layer.parts[0][0]) for layer in a.layers] + ["white"]
    plot_chain(ax, R, R_labels=labels, names=names, node_labels=nodes, colours=colours,
               left=f"θ_i = {theta_i:g} °C", right=f"θ_e = {theta_e:g} °C")
    ax.set_title(f"{a.name + ':  ' if a.name else ''}R_T = {a.R_T:.2f} m²K/W,  "
                 f"U = 1/R_T = {a.U:.3f} W/(m²K)", fontsize=10, pad=14)
    return ax


def plot_rc_element(ax, element, left="θ_i", right="θ_e", title=None):
    """A reduced RC element (`homesweethome.transient.ReducedElement`) as a ladder.

    Resistances are labelled in m²K/W, capacities in kJ/(m²K).
    """
    R = np.asarray(element.R)
    C = np.asarray(element.C)
    plot_chain(ax, R, C, R_labels=[f"{r:.3f}" for r in R], C_labels=[f"{c/1000:.0f}" for c in C],
               names=[f"R{k}" for k in range(len(R))], left=left, right=right)
    if title is None:
        title = f"{len(R)}R{len(C)}C:  R in m²K/W, C in kJ/(m²K)"
    ax.set_title(title, fontsize=10)
    return ax


def _short(text, n=20):
    text = text.split(" (")[0]
    return text if len(text) <= n else text[:n - 1] + "…"


#: Default labels of `plot_room_network`.
ROOM_LABELS = {
    "wall": ("Außenwand, Dach", "θ_sa"),
    "window": ("Fenster  1/(U_w A)", "θ_e"),
    "ventilation": ("Lüftung  1/(ρc n V)", "θ_e"),
    "bridges": ("Wärmebrücken  1/(ΔU_WB A)", "θ_e"),
    "partition": ("Innenwand", "θ_Nachbar"),
    "ceiling": ("oberste Decke", "θ_u"),
    "ground": ("Bodenplatte + Erdreich", "θ_me"),
    "mass": ("innere Speichermasse", None),
}


def plot_room_network(ax, labels=None, order=2):
    """The RC network of one room as `homesweethome.simulation.BuildingModel` builds it.

    The vertical line in the middle is the air node of the room (all its
    points have the same temperature). To the left the branches to the
    outside: opaque elements as reduced RC elements to the sol-air
    temperature, windows, ventilation and thermal bridges as conductances to
    the outside air. To the right the partitions to neighbouring rooms, the
    top floor ceiling to the unheated roof space, the floor to the ground and
    the internal mass. Arrows are the heat inputs.

    Parameters
    ----------
    labels : dict, optional
        Replaces entries of `ROOM_LABELS` (key -> (branch text, boundary)).
    order : int
        Number of capacities drawn in the RC elements.
    """
    lab = dict(ROOM_LABELS, **(labels or {}))
    ys = [3.0, 1.8, 0.6, -0.6]
    bus_top, bus_bot = ys[0] + 0.25, ys[-1] - 0.9
    _wire(ax, [0, 0], [bus_bot, bus_top])
    ax.plot([0, 0], [bus_bot, bus_top], color="#E3A88A", lw=6, alpha=0.5, zorder=1,
            solid_capstyle="round")
    ax.text(0.12, bus_bot - 0.05, "Raumluft θ_L", ha="left", va="top", fontsize=9,
            fontweight="bold")
    # capacity of the air at the bottom of the bus
    capacitor(ax, 0, bus_bot, "C_Luft", drop=0.7)

    def rc(direction, y, key, n_c):
        text, bound = lab[key]
        s = -1 if direction == "left" else 1
        n_r = n_c + 1
        span = max(3, n_r)*_L
        xs = [0.0] + [s*(0.35 + k*span/n_r) for k in range(n_r + 1)]
        _wire(ax, [0, xs[1]], [y, y])
        _node(ax, 0, y)
        for k in range(1, n_r + 1):
            x0, x1 = sorted((xs[k], xs[k + 1]))
            resistor(ax, x0, x1, y)
            if k < n_r:
                _node(ax, xs[k + 1], y)
                capacitor(ax, xs[k + 1], y, drop=0.55)
        ax.text(0.5*(xs[1] + xs[-1]), y + 0.25, text, ha="center", va="bottom", fontsize=8)
        if bound:
            source(ax, xs[-1], y, bound, side=direction, drop=0.6,
                   colour=COLD if direction == "left" else "0.3")
        return xs[-1]

    rc("left", ys[0], "wall", order)
    rc("left", ys[1], "window", 0)
    rc("left", ys[2], "ventilation", 0)
    rc("left", ys[3], "bridges", 0)
    rc("right", ys[0], "partition", order)
    rc("right", ys[1], "ceiling", order)
    rc("right", ys[2], "ground", order)
    # internal mass: one resistor to a capacity
    text, _ = lab["mass"]
    _node(ax, 0, ys[3])
    resistor(ax, 0, 1.6, ys[3], below="1/(h·2A)")
    _node(ax, 1.6, ys[3])
    capacitor(ax, 1.6, ys[3], "C_Masse", drop=0.6)
    ax.text(0.25, ys[3] + 0.25, text, ha="left", va="bottom", fontsize=8)
    heat_input(ax, 1.6, ys[3], "½ Φ_Sonne", length=0.4, side="right")
    # heat inputs at the top of the bus
    heat_input(ax, 0.0, bus_top, "Φ_Heizung\nΦ_innen\n½ Φ_Sonne")
    ax.text(-4.6, bus_bot - 1.0, "Randtemperaturen: θ_sa Sonnenlufttemperatur, θ_e Außenluft, "
            "θ_u Dachraum, θ_me Jahresmittel (Erdreich)", fontsize=7, color="0.35")
    return _finish(ax)


def plot_house_rc2(ax, model=None):
    """The 2R2C model of a whole house (`homesweethome.identification.RC2`).

    The outside air on the left feeds the room air directly through 1/H_ie
    (windows, ventilation) and through the building mass (1/H_me, C_m,
    1/H_im). Heating, gains and sun act on the air node, part of the sun on
    the mass. With a model the values are written on the symbols.
    """
    if model is not None:
        lab = dict(ie=f"1/H_ie\n{model.H_ie:.0f} W/K", me=f"1/H_me\n{model.H_me:.0f} W/K",
                   im=f"1/H_im\n{model.H_im:.0f} W/K", Cm=f"C_m\n{model.C_m/3.6e6:.0f} kWh/K",
                   Ci=f"C_i\n{model.C_i/3.6e6:.1f} kWh/K")
    else:
        lab = dict(ie="1/H_ie", me="1/H_me", im="1/H_im", Cm="C_m", Ci="C_i")
    y_top, y_bot = 1.4, 0.0
    x_e, x_m, x_i = 0.0, 1.5, 4.2
    _wire(ax, [x_e, x_e], [y_bot, y_top])
    _node(ax, x_e, y_bot)
    source(ax, x_e, y_bot, "θ_e", side="left", colour=COLD)
    resistor(ax, x_e, x_i, y_top, lab["ie"])
    resistor(ax, x_e, x_m, y_bot, None, lab["me"])
    _node(ax, x_m, y_bot)
    capacitor(ax, x_m, y_bot, lab["Cm"])
    resistor(ax, x_m, x_i, y_bot, None, lab["im"])
    _wire(ax, [x_i, x_i], [y_bot, y_top])
    ax.plot([x_i, x_i], [y_bot, y_top], color="#E3A88A", lw=6, alpha=0.5, zorder=1,
            solid_capstyle="round")
    _node(ax, x_i, y_bot)
    _node(ax, x_i, y_top)
    _wire(ax, [x_i, x_i + 0.6], [y_bot, y_bot])
    _node(ax, x_i + 0.6, y_bot)
    capacitor(ax, x_i + 0.6, y_bot, lab["Ci"])
    ax.text(x_i + 0.1, 0.5*(y_bot + y_top), "Raumluft θ_i", ha="left", va="center", fontsize=9,
            fontweight="bold")
    heat_input(ax, x_i, y_top, "Φ_Heizung + Φ_0 + f_i Φ_Sonne")
    heat_input(ax, x_m, y_bot, "(1 − f_i) Φ_Sonne", length=0.75)
    return _finish(ax)
