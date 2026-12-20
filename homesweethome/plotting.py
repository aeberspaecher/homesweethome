"""Plots of assemblies: layer sketch with temperatures, and the Glaser diagram.

Needs matplotlib (``pip install homesweethome[plot]``). Every function draws
into a given axes and returns it, so the plots can be combined freely.
"""

import numpy as np

from .glaser import glaser as _glaser
from .moisture import dew_point, vapour_pressure

# Colours by material category (light tones so that the curves stay readable).
CATEGORY_COLOURS = {
    "Putz und Mörtel": "#E8DCC8",
    "Estrich und Beton": "#C9C9C9",
    "Mauerwerk": "#E3A88A",
    "Holz und Holzwerkstoffe": "#D9B77E",
    "Platten": "#EDEDED",
    "Dämmstoffe": "#F6E58D",
    "Bahnen und Folien": "#5C7CA8",
    "Metalle und Glas": "#9DB4C0",
    "Luft": "#FFFFFF",
}


def _wrap(text, width):
    import textwrap
    return "\n   ".join(textwrap.wrap(text, width))


# Hatches by category, in the manner of construction drawings.
CATEGORY_HATCHES = {
    "Putz und Mörtel": "...",
    "Estrich und Beton": "..//",
    "Mauerwerk": "////",
    "Holz und Holzwerkstoffe": "||",
    "Platten": "",
    "Dämmstoffe": "xx",
    "Bahnen und Folien": "",
    "Metalle und Glas": "",
    "Luft": "",
}


def _colour(material):
    return CATEGORY_COLOURS.get(material.category, "#DDDDDD")


def plot_assembly(ax, assembly, orientation=None, periods=2, legend=True, min_width=0.012,
                  title=True, dimensions=True):
    """Cross-section of an assembly in the manner of a construction drawing.

    Layers are drawn to scale with symbols by material group: zigzag for
    insulation, crossed timber sections, hatched masonry, dotted plaster.
    Inhomogeneous layers show their frame members (rafters, studs) with their
    real width and spacing over `periods` bays (layers made with
    `Layer.framed` know both; for others a spacing of 625 mm is assumed).
    Membranes and other very thin layers get a minimum drawn thickness
    (min_width times the total) so that they stay visible; the dimension
    lines give the true thicknesses.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
    assembly : Assembly
    orientation : {"vertical", "horizontal"}, optional
        "vertical": layers stacked from the inside (bottom) to the outside
        (top), as for roofs and ceilings; "horizontal": inside on the left,
        as in the plan section of a wall. Default: vertical for heat flow up
        or down, horizontal for walls.
    periods : int
        Number of bays shown for framed layers.
    legend : bool
        List every layer with number, name and thickness next to the drawing.
    min_width : float
        Smallest drawn thickness as a fraction of the total thickness.
    title : bool
        Show name, thickness and U-value above the drawing.
    dimensions : bool
        Dimension lines for the layer thicknesses and the frame spacing.

    Returns
    -------
    matplotlib.axes.Axes
    """
    from matplotlib.patches import Rectangle, Circle

    if orientation is None:
        orientation = "horizontal" if assembly.heat_flow == "horizontal" else "vertical"
    vertical = orientation == "vertical"
    total = 1000*assembly.thickness
    drawn = [max(1000*layer.d, min_width*total) for layer in assembly.layers]
    scale = total/sum(drawn)
    drawn = [w*scale for w in drawn]
    framed = [layer for layer in assembly.layers if not layer.homogeneous]
    spacing = 1000*next((layer.spacing for layer in framed if layer.spacing), 0.625)
    if framed:
        span = periods*spacing
    else:
        span = max(1.6*total, 400.0) if vertical else max(0.7*total, 250.0)

    def to_xy(t, s):        # thickness coordinate t, lateral coordinate s (mm)
        return (s, t) if vertical else (t, s)

    def rect(t0, dt, s0, ds, **kw):
        x, y = to_xy(t0, s0)
        w, h = (ds, dt) if vertical else (dt, ds)
        ax.add_patch(Rectangle((x, y), w, h, **kw))

    def line(ts, ss, **kw):
        pts = [to_xy(t, s) for t, s in zip(ts, ss)]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], **kw)

    def symbol(m, t0, dt, s0, ds):
        cat = m.category
        if cat == "Dämmstoffe":                 # zigzag of insulation
            step = max(dt*0.55, 6.0)
            n = max(2, int(ds/step))
            ss = np.linspace(s0, s0 + ds, 2*n + 1)
            ts = np.where(np.arange(len(ss)) % 2 == 0, t0 + 0.08*dt, t0 + 0.92*dt)
            line(ts, ss, color="0.35", lw=0.6, solid_joinstyle="miter")
        elif cat == "Holz und Holzwerkstoffe" and ds < span*0.3:   # timber section: cross
            line([t0, t0 + dt], [s0, s0 + ds], color="0.35", lw=0.5)
            line([t0, t0 + dt], [s0 + ds, s0], color="0.35", lw=0.5)

    t = 0.0
    centres = []
    for k, (layer, dt) in enumerate(zip(assembly.layers, drawn)):
        pieces = []
        if layer.homogeneous:
            pieces.append((layer.parts[0][0], 0.0, span))
        else:
            (frame, f), rest = layer.parts[0], layer.parts[1:]
            sp = 1000*layer.spacing if layer.spacing else spacing
            w = 1000*layer.frame_width if layer.frame_width else f*sp
            infill = rest[0][0]
            pieces.append((infill, 0.0, span))
            for j in range(periods):
                if (j + 0.5)*sp < span:
                    pieces.append((frame, (j + 0.5)*sp - w/2, w))
        for j, (m, s0, ds) in enumerate(pieces):
            membrane = m.category == "Bahnen und Folien"
            is_frame = not layer.homogeneous and j > 0
            hatch = "" if (m.category == "Dämmstoffe" or is_frame) else CATEGORY_HATCHES.get(m.category, "")
            rect(t, dt, s0, ds, facecolor=_colour(m), lw=0.6,
                 edgecolor="0.25" if not membrane else "0.15", hatch=hatch)
            symbol(m, t, dt, s0, ds)
        centres.append((t + dt/2, layer))
        t += dt

    # numbers in circles; label list on the right
    r = 0.016*max(span, total)
    labels = []
    for k, (tc, layer) in enumerate(centres):
        if layer.homogeneous:
            text = f"{k + 1}  {layer.name} ({1000*layer.d:g} mm)"
        else:
            (frame, f), (infill, _) = layer.parts[0], layer.parts[1]
            sp = 1000*layer.spacing if layer.spacing else spacing
            w = 1000*layer.frame_width if layer.frame_width else f*sp
            text = (f"{k + 1}  {infill.name} ({1000*layer.d:g} mm)\n"
                    f"    zwischen {frame.name} {w:.0f}/{1000*layer.d:.0f}, e = {sp:.0f} mm")
        labels.append(text)

    def circle(x, y, k):
        ax.add_patch(Circle((x, y), r, facecolor="white", edgecolor="0.2", lw=0.6, zorder=5))
        ax.text(x, y, str(k + 1), ha="center", va="center", fontsize=7, zorder=6)

    n = len(centres)
    if vertical:
        # circles inside the layers (thin ones are named by the leader lines)
        for k, ((tc, layer), dt) in enumerate(zip(centres, drawn)):
            if dt < 2.4*r:
                continue
            sc = span*(0.30 if k % 2 else 0.18)
            if framed and not layer.homogeneous:
                sc = spacing     # in the middle of the first bay
            circle(sc, tc, k)
        if legend:
            for k, (tc, layer) in enumerate(centres):
                ty = total*(k + 0.5)/n
                ax.annotate(labels[k], xy=(span, tc), xytext=(span*1.08, ty), fontsize=8,
                            va="center",
                            arrowprops=dict(arrowstyle="-", color="0.4", lw=0.5,
                                            connectionstyle="angle,angleA=0,angleB=90,rad=0"))
    else:
        # plan section: circles above the drawing, fanned out where layers are thin
        xs = [tc for tc, _ in centres]
        for k in range(1, n):
            xs[k] = max(xs[k], xs[k - 1] + 2.3*r)
        shift = max(0.0, xs[-1] - centres[-1][0])/2
        xs = [x - shift for x in xs]
        y = span + 3.0*r
        for k, ((tc, layer), x) in enumerate(zip(centres, xs)):
            line([tc, tc, x], [span, span + 1.2*r, y - r], color="0.4", lw=0.5)
            circle(x, y, k)
        if legend:
            for k in range(n):
                ax.text(total*1.12, span*(0.95 - 0.9*k/max(n - 1, 1)), labels[k],
                        fontsize=8, va="center")

    # dimension lines
    if dimensions:
        off = -0.06*max(span, total)
        bounds = np.concatenate([[0.0], np.cumsum(drawn)])
        line([0, total], [off, off], color="0.3", lw=0.6)
        for b, layer_d in zip(bounds, [None] + [1000*l.d for l in assembly.layers]):
            line([b, b], [off - 0.012*span, off + 0.012*span], color="0.3", lw=0.6)
        for k, layer in enumerate(assembly.layers):
            if drawn[k] > 0.06*total:
                x, y = to_xy(0.5*(bounds[k] + bounds[k + 1]), off*1.6)
                ax.text(x, y, f"{1000*layer.d:g}", ha="center", va="center", fontsize=7,
                        rotation=90 if vertical else 0)
        x, y = to_xy(total/2, off*3.0)
        ax.text(x, y, f"{total:g} mm", ha="center", va="center", fontsize=8,
                rotation=90 if vertical else 0)
        if framed:
            layer = framed[0]
            sp = 1000*layer.spacing if layer.spacing else spacing
            toff = -0.07*total
            s1, s2 = 0.5*sp, 1.5*sp
            line([toff, toff], [s1, min(s2, span)], color="0.3", lw=0.6)
            for s_ in (s1, min(s2, span)):
                line([toff - 0.012*total, toff + 0.012*total], [s_, s_], color="0.3", lw=0.6)
            x, y = to_xy(toff*1.9, (s1 + min(s2, span))/2)
            ax.text(x, y, f"e = {sp:.0f}", ha="center", va="center", fontsize=7,
                    rotation=0 if vertical else 90)

    # sides
    if vertical:
        ax.text(0.92*span, -0.03*total, "innen", ha="center", va="top", fontsize=9)
        ax.text(0.92*span, 1.03*total, "außen", ha="center", va="bottom", fontsize=9)
    else:
        ax.text(-0.03*total, -0.03*span, "innen", ha="right", va="top", fontsize=9)
        ax.text(1.03*total, -0.03*span, "außen", ha="left", va="top", fontsize=9)
    ax.set_aspect("equal")
    ax.axis("off")
    pad = 0.2*max(span, total)
    if vertical:
        ax.set_xlim(-pad, span*(2.3 if legend else 1.05))
        ax.set_ylim(-0.12*total - pad*0.3, total*1.15)
    else:
        ax.set_xlim(-0.1*total, total*(2.6 if legend else 1.1))
        ax.set_ylim(-0.25*total, span + 5*r)
    if title:
        name = assembly.name or "Bauteil"
        ax.set_title(f"{name}:  d = {total:.0f} mm,  U = {assembly.U:.3f} W/(m²K)", fontsize=10)
    return ax


def plot_layers(ax, assembly, section=None, labels=True):
    """Draw the layers as coloured bands over the thickness (mm)."""
    a = assembly if section is None else assembly.section(section)
    if not a.homogeneous:
        a = a.section(len(a.sections()) - 1)
    xb = 1000*a.boundaries()
    for k, layer in enumerate(a.layers):
        m = layer.parts[0][0]
        ax.axvspan(xb[k], xb[k + 1], color=_colour(m), alpha=0.9, lw=0)
        ax.axvline(xb[k], color="0.5", lw=0.4)
        if labels and xb[k + 1] - xb[k] > 0.04*xb[-1]:
            ax.text(0.5*(xb[k] + xb[k + 1]), 0.98, layer.name, rotation=90, ha="center",
                    va="top", fontsize=8, transform=ax.get_xaxis_transform(), clip_on=True)
    ax.axvline(xb[-1], color="0.5", lw=0.4)
    ax.set_xlim(-0.08*xb[-1], 1.08*xb[-1])
    ax.set_xlabel("Position von innen [mm]")
    return ax


def plot_temperature(ax, assembly, theta_i=20.0, theta_e=-5.0, phi_i=0.5, section=None,
                     rsi=None, dew=True):
    """Layer sketch with the temperature profile and the dew point of the room air.

    Where the temperature falls below the dew point, room air that reaches
    that plane (by diffusion or through a leak) can condense; the Glaser
    method says how much really arrives.
    """
    a = assembly if section is None else assembly.section(section)
    if not a.homogeneous:
        raise ValueError("inhomogeneous assembly: choose a section")
    plot_layers(ax, a)
    prof = a.temperature_profile(theta_i, theta_e, rsi=rsi)
    x = 1000*prof.x
    span = x[-1]
    ax.plot(np.r_[x[0] - 0.08*span, x, x[-1] + 0.08*span],
            np.r_[theta_i, prof.theta, theta_e], color="#B22222", lw=1.8, label="Temperatur")
    if dew:
        td = dew_point(vapour_pressure(theta_i, phi_i))
        ax.axhline(td, color="#1F4E79", ls="--", lw=1.2,
                   label=f"Taupunkt Raumluft ({theta_i:.0f} °C, {100*phi_i:.0f} %): {td:.1f} °C")
    ax.set_ylabel("Temperatur [°C]")
    ax.legend(loc="lower left", fontsize=8)
    ax.set_title(f"{a.name}  U = {a.U:.3f} W/(m²K)" if a.name else f"U = {a.U:.3f} W/(m²K)")
    return ax


def plot_glaser(ax, assembly_or_result, coordinate="sd", **kwargs):
    """Glaser diagram: saturation and actual vapour pressure.

    Parameters
    ----------
    coordinate : {"sd", "x"}
        Abscissa: equivalent air layer thickness (the classic diagram, where
        the vapour pressure is a straight line) or geometric position.
    kwargs
        Passed to `homesweethome.glaser.glaser` if an assembly is given.
    """
    res = (assembly_or_result if hasattr(assembly_or_result, "p_sat")
           else _glaser(assembly_or_result, **kwargs))
    xs = res.sd if coordinate == "sd" else 1000*res.x
    ax.plot(xs, res.p_sat, color="#B22222", label="Sättigungsdampfdruck $p_\\mathrm{sat}$")
    ax.plot(xs, res.p, color="#1F4E79", label="Dampfdruck $p$")
    bounds = (np.concatenate([[0.0], np.cumsum(res.sd_layers)]) if coordinate == "sd"
              else 1000*res.x_bounds)
    for b in bounds:
        ax.axvline(b, color="0.7", lw=0.5)
    for z in res.zones:
        lo = z.sd_in if coordinate == "sd" else 1000*z.x_in
        hi = z.sd_out if coordinate == "sd" else 1000*z.x_out
        if hi - lo < 1e-9:
            ax.axvline(lo, color="#009E73", lw=2.0, label="Tauwasserebene")
        else:
            ax.axvspan(lo, hi, color="#009E73", alpha=0.3, label="Tauwasserzone")
    ax.set_xlabel("$s_d$ von innen [m]" if coordinate == "sd" else "Position von innen [mm]")
    ax.set_ylabel("Dampfdruck [Pa]")
    ax.legend(fontsize=8)
    return ax


def plot_humidity(ax, assembly_or_result, **kwargs):
    """Relative humidity through the assembly in the condensation period.

    The humidity p/p_sat follows from the Glaser method; 100 % marks a
    condensation zone. Drawn over the geometric position with the layers
    in the background, as online calculators do.

    Parameters
    ----------
    kwargs
        Passed to `homesweethome.glaser.glaser` if an assembly is given.
    """
    res = (assembly_or_result if hasattr(assembly_or_result, "p_sat")
           else _glaser(assembly_or_result, **kwargs))
    if not hasattr(assembly_or_result, "p_sat"):
        plot_layers(ax, assembly_or_result, labels=False)
    else:
        for b in 1000*res.x_bounds:
            ax.axvline(b, color="0.7", lw=0.5)
    x = 1000*res.x
    ax.plot(x, 100*res.phi, color="#1F4E79", lw=1.8, label="relative Feuchte")
    ax.axhline(100, color="#B22222", ls="--", lw=1.0, label="Sättigung (Tauwasser)")
    for z in res.zones:
        lo, hi = 1000*z.x_in, 1000*z.x_out
        if hi - lo < 1e-6:
            ax.axvline(lo, color="#009E73", lw=2.0, label="Tauwasserebene")
        else:
            ax.axvspan(lo, hi, color="#009E73", alpha=0.3, label="Tauwasserzone")
    ax.set_ylim(0, 110)
    ax.set_xlabel("Position von innen [mm]")
    ax.set_ylabel("relative Feuchte [%]")
    ax.legend(fontsize=8, loc="lower left")
    return ax


def report(assembly, theta_i=20.0, theta_e=-5.0, phi_i=0.5, kind=None):
    """One-stop overview of an assembly, in the manner of online U-value calculators.

    Prints the layer table, U-value and moisture verdicts, and draws for
    every section the temperature profile, the Glaser diagram and the
    relative humidity in the component.

    Parameters
    ----------
    assembly : Assembly
    theta_i, theta_e : float
        Air temperatures for the temperature plot, degC.
    phi_i : float
        Relative humidity of the room air for the dew point line.
    kind : {"wall", "roof"}, optional
        For the evaporation period of the Glaser method; guessed from the
        direction of heat flow if not given.

    Returns
    -------
    matplotlib.figure.Figure
    """
    import matplotlib.pyplot as plt

    from .glaser import mould_check

    kind = kind or ("roof" if assembly.heat_flow == "up" else "wall")
    sections = assembly.sections()
    print(assembly.summary())
    fig = plt.figure(figsize=(15, 3.2 + 4.0*len(sections)))
    grid = fig.add_gridspec(len(sections) + 1, 3, height_ratios=[3.2] + [4.0]*len(sections))
    plot_assembly(fig.add_subplot(grid[0, :]), assembly)
    axes = np.array([[fig.add_subplot(grid[r + 1, c]) for c in range(3)] for r in range(len(sections))])
    for row, (fraction, label, sec) in enumerate(sections):
        head = f"Schnitt '{label}' ({100*fraction:.0f} % der Fläche)" if len(sections) > 1 else ""
        print()
        if head:
            print(head)
        print(f"  {'Schicht':38s} {'d [mm]':>7s} {'λ':>7s} {'R':>7s} {'s_d [m]':>8s}")
        for name, d, lam, R, sd in sec.table():
            lam_txt = f"{lam:7.3f}" if lam != "" else "       "
            print(f"  {name[:38]:38s} {d:7.1f} {lam_txt} {R:7.3f} {sd:8.2f}")
        mould = mould_check(sec, theta_i=20.0, phi_i=0.5, theta_e=-5.0)
        res = _glaser(sec, kind=kind)
        print(f"  Schimmel (DIN 4108-2): θ_si = {mould['theta_si']:.1f} °C, f_Rsi = {mould['f_rsi']:.2f}"
              f" -> {'ok' if mould['passed'] else 'KRITISCH'}")
        print("  " + res.summary().replace("\n", "\n  "))
        plot_temperature(axes[row, 0], sec, theta_i, theta_e, phi_i)
        if head:
            axes[row, 0].set_title(head, fontsize=10)
        plot_glaser(axes[row, 1], res)
        axes[row, 1].set_title("Glaser-Diagramm (DIN 4108-3, Tauperiode)", fontsize=10)
        plot_layers(axes[row, 2], sec, labels=False)
        plot_humidity(axes[row, 2], res)
        axes[row, 2].set_title("Relative Feuchte im Bauteil (Tauperiode)", fontsize=10)
    fig.tight_layout()
    return fig


def show_assembly(assembly, figsize=None, **kwargs):
    """New figure with the cross-section of an assembly; returns the figure."""
    import matplotlib.pyplot as plt
    if figsize is None:
        vertical = kwargs.get("orientation") == "vertical" or (
            kwargs.get("orientation") is None and assembly.heat_flow != "horizontal")
        figsize = (11, 3.6) if vertical else (11, 4.2)
    fig, ax = plt.subplots(figsize=figsize)
    plot_assembly(ax, assembly, **kwargs)
    fig.tight_layout()
    return fig
