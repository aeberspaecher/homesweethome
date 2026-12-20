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


def _colour(material):
    return CATEGORY_COLOURS.get(material.category, "#DDDDDD")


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
    fig, axes = plt.subplots(len(sections), 2, figsize=(12, 4.2*len(sections)), squeeze=False)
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
