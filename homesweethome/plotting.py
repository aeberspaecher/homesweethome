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


def plot_assembly(ax, assembly, legend=True, min_width=0.012, title=True):
    """Cross-section of an assembly: layers to scale, with hatches and a legend.

    Inside is on the left, outside on the right. Inhomogeneous layers show
    one period: the frame (rafter, stud) in the middle, the infill on both
    sides, with the area fractions of the layer. Membranes and other very
    thin layers are drawn with a minimum width (min_width times the total
    thickness) so that they stay visible; the axis keeps the true
    thicknesses in its labels.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
    assembly : Assembly
    legend : bool
        Number the layers and list name, thickness and conductivity beside the drawing.
    min_width : float
        Smallest drawn width as a fraction of the total thickness.
    title : bool
        Show name and U-value above the drawing.

    Returns
    -------
    matplotlib.axes.Axes
    """
    from matplotlib.patches import Rectangle

    total = assembly.thickness
    widths = [max(layer.d, min_width*total) for layer in assembly.layers]
    scale = 1000*total/sum(widths)        # drawn in mm, stretched to the true total
    x = 0.0
    lines = []
    for k, (layer, w) in enumerate(zip(assembly.layers, widths)):
        w = w*scale
        if layer.homogeneous:
            pieces = [(layer.parts[0][0], 0.0, 1.0)]
        else:
            (frame, f), rest = layer.parts[0], layer.parts[1:]
            pieces = [(frame, 0.5 - f/2, f)]
            lo, hi = 0.0, 0.5 + f/2
            for m, g in rest:          # infill: shared between both sides
                pieces += [(m, lo, (0.5 - f/2)*g/(1 - f)), (m, hi, (0.5 - f/2)*g/(1 - f))]
                lo += (0.5 - f/2)*g/(1 - f)
                hi += (0.5 - f/2)*g/(1 - f)
        for m, y0, h in pieces:
            thin = m.category == "Bahnen und Folien"
            ax.add_patch(Rectangle((x, y0), w, h, facecolor=_colour(m),
                                   hatch=CATEGORY_HATCHES.get(m.category, ""),
                                   edgecolor="0.35" if not thin else _colour(m), lw=0.6))
        ax.text(x + w/2, 1.03, str(k + 1), ha="center", va="bottom", fontsize=8)
        if layer.homogeneous:
            m = layer.parts[0][0]
            lam = "" if (layer.is_air or m.sd is not None) else f", λ = {m.lambda_:g}"
            sd = f", s_d = {m.sd:g} m" if m.sd is not None else ""
            lines.append(f"{k + 1}  {layer.name}: {1000*layer.d:g} mm{lam}{sd}")
        else:
            parts = " / ".join(f"{p.name} {100*g:.0f} %" for p, g in layer.parts)
            lines.append(f"{k + 1}  {1000*layer.d:g} mm: {parts}")
        x += w
    right = 2.05*x if legend else 1.12*x     # room for the legend on the right
    ax.set_xlim(-0.12*x, right)
    ax.set_ylim(-0.08, 1.12)
    ax.spines["bottom"].set_bounds(0, x)
    ax.set_xticks([t for t in ax.get_xticks() if 0 <= t <= x + 1e-9])
    ax.text(-0.06*x, 0.5, "innen", rotation=90, ha="center", va="center", fontsize=9)
    ax.text(1.06*x, 0.5, "außen", rotation=90, ha="center", va="center", fontsize=9)
    ax.set_yticks([])
    for side in ("left", "right", "top"):
        ax.spines[side].set_visible(False)
    ax.set_xlabel("Dicke [mm]")
    lo, hi = ax.get_xlim()
    ax.xaxis.set_label_coords((0.5*x - lo)/(hi - lo), -0.18)
    if title:
        name = assembly.name or "Bauteil"
        ax.set_title(f"{name}:  d = {1000*total:.0f} mm,  U = {assembly.U:.3f} W/(m²K)", fontsize=10)
    if legend:
        ax.text(1.16*x, 1.0, "\n".join(_wrap(line, 52) for line in lines), ha="left", va="top",
                fontsize=8, family="monospace")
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


def report(assembly, theta_i=20.0, theta_e=-5.0, phi_i=0.5, kind=None):
    """One-stop overview of an assembly, in the manner of online U-value calculators.

    Prints the layer table, U-value and moisture verdicts, and draws for
    every section the temperature profile and the Glaser diagram.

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
    fig = plt.figure(figsize=(12, 2.6 + 4.2*len(sections)))
    grid = fig.add_gridspec(len(sections) + 1, 2, height_ratios=[2.6] + [4.2]*len(sections))
    plot_assembly(fig.add_subplot(grid[0, :]), assembly)
    axes = np.array([[fig.add_subplot(grid[r + 1, c]) for c in range(2)] for r in range(len(sections))])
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
    fig.tight_layout()
    return fig


def show_assembly(assembly, figsize=(12, 2.8)):
    """New figure with the cross-section of an assembly; returns the figure."""
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=figsize)
    plot_assembly(ax, assembly)
    fig.tight_layout()
    return fig
