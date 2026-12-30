"""Plots of assemblies, windows, 2D details and buildings.

* assemblies: layer sketch with temperatures, Glaser diagram, relative
  humidity, the shares of R and s_d per layer (`plot_shares`);
* windows: front view with frame, panes and glass edge (`plot_window`,
  DIN EN ISO 10077-1);
* 2D details: materials and boundary conditions of a
  `homesweethome.fem2d.Geometry` (`plot_geometry`, DIN EN ISO 10211);
* buildings: a schematic plan per floor with the rooms coloured by a
  value, e.g. the heat load (`plot_floor_plans`).

Circuit diagrams of the thermal models are in `homesweethome.circuits`.

Needs matplotlib (``pip install homesweethome[plot]``). Every function draws
into a given axes and returns it, so the plots can be combined freely;
`report`, `show_assembly` and `plot_floor_plans` make their own figure.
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
    "Schüttungen": "#BDB7A8",
    "Beläge und Deckungen": "#B07A5A",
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
    "Schüttungen": "oo",
    "Beläge und Deckungen": "",
    "Bahnen und Folien": "",
    "Metalle und Glas": "",
    "Luft": "",
}


# Colours by material, so that two materials of the same category in one
# drawing (mineral wool and wood fibre, plasterboard and gypsum plaster)
# never share a colour. The tones follow the habits of construction
# drawings: masonry red, concrete grey, timber brown, mineral wool yellow,
# foams pink, natural fibres green, membranes blue. Materials not listed
# fall back to the colour of their category.
MATERIAL_COLOURS = {
    # plasters and mortars: warm off-whites, clay brown
    "kalkzementputz": "#E3D5BC", "kalkputz": "#F1E8D6", "gipsputz": "#FAF7F0",
    "lehmputz": "#C9A27A", "dämmputz": "#EDE3A6", "kunstharzputz": "#E8D0C4",
    # screeds and concrete: greys
    "zementestrich": "#D4D4D4", "anhydritestrich": "#E6D9A8", "beton": "#B9B9B9",
    "stahlbeton": "#9C9C9C", "leichtbeton": "#C9C4B5",
    # masonry: brick reds, sand-lime and aerated concrete light
    "vollziegel": "#C8694A", "hlz_1400": "#E3A88A", "hlz_daemm_010": "#EDC3A9",
    "ks_1800": "#CBC6D6", "porenbeton_350": "#D7E6F2", "porenbeton_500": "#BFD3E3",
    "bims_800": "#BFB39B", "naturstein": "#8F8A7E",
    # timber and boards: browns
    "nadelholz": "#C98B4B", "laubholz": "#A86B3C", "osb": "#E2BE7E",
    "spanplatte": "#D9C29A", "sperrholz": "#E8CFA0",
    # boards
    "gipskarton": "#ECECEC", "gipsfaser": "#D9CFC3", "lehmbauplatte": "#B8916A",
    # insulation: mineral wool yellow, foams pink and violet, natural fibres green
    "mw_einblas_035": "#EFD98C", "eps_einblas_033": "#CFCBE8",
    "mineralwolle_032": "#F7E37A", "mineralwolle_035": "#F6E58D", "steinwolle_040": "#E8CF5C",
    "eps_032": "#B9B6E3", "eps_035": "#E4E1F7", "eps_040": "#D2CEF0", "eps_t_045": "#C6B5E0",
    "xps_035": "#F3B7CF", "pir_024": "#F7C9A1",
    "holzfaser_040": "#B9CC7A", "holzfaser_038": "#A9BE66", "zellulose_040": "#D3DDB0",
    "hanf_040": "#9FB58C", "kork_045": "#A1795A", "calciumsilikat": "#DCEFD9",
    # loose fills and old materials
    "schlacke": "#6E6A66", "huettenbims": "#A39D8F", "sand_schuettung": "#E8D39B", "kies": "#9E968A",
    "ziegelsplitt": "#B5583D", "bimskies": "#C9C1AE", "spreu": "#E3CF8A", "holzspaene": "#E8C07A",
    "strohlehm_1200": "#B48A5E", "leichtlehm_800": "#D2B48C", "lehmstein_1600": "#9C6B45",
    "huettenstein": "#7D7A80", "holzwolle_hwl": "#CDB386", "faserzement": "#8E9AA3",
    "schilfrohr": "#C2B36E", "schlackenwolle": "#D8C26A", "torfoleum": "#6B4E3A",
    # floor and roof coverings
    "fliesen": "#D3DCE8", "parkett": "#8A5530", "linoleum": "#B7A77A", "pvc_belag": "#C7D1C0",
    "teppich": "#9E6E8C", "dachziegel": "#A9452D", "betondachstein": "#7E8187",
    "schiefer": "#3E4650", "gruendach_substrat": "#5F7A3A",
    # additions to screeds, fills, insulation, plasters, masonry
    "gussasphalt": "#4A4A4A", "schaumglasschotter": "#5A5F66", "blaehton": "#C25E36",
    "perlite": "#F4F1EA", "mw_t_035": "#F2D86B", "schaumglas_041": "#6F7378",
    "holzfaser_udp": "#8FA650", "pf_022": "#F0A8B0", "mineraldaemmplatte": "#E9F1F4",
    "schafwolle_040": "#EFE6D0", "strohballen": "#E6C95A", "vip_008": "#C0C6D9",
    "aerogel_matte": "#BFE0E8", "aerogel_putz": "#D8EEF0", "silikatputz": "#F5EFE3",
    "klinker_2000": "#8E3B2A", "plz_007": "#F1D0BC", "hbl_lb_800": "#A99E86",
    "epdm": "#151515", "alu_dampfsperre": "#9FB0C4", "zink": "#8C949C", "kupfer": "#B8733D",
    # additions of December 2026
    "gipskalkputz": "#F7F1E2", "leichtputz_700": "#EFE7C8", "leichtputz_1000": "#E9DDBF",
    "vollziegel_1600": "#D07A5C", "vollziegel_2000": "#B9583B", "hlz_1200": "#E8B499", "hlz_w_800": "#E6A07C",
    "hlz_daemm_014": "#F0B795", "ks_1400": "#DAD6E2", "ks_2000": "#B8B2C8", "porenbeton_400": "#CBDDEB",
    "porenbeton_alt_600": "#A9C0D2", "hbl_lb_1200": "#93886F", "kalkstein": "#D6CFB4", "granit": "#8B8F98",
    "tuffstein": "#B09A78", "hanfkalk": "#C5C79A", "brettsperrholz": "#D9A066", "dhf": "#B98F56",
    "zementbauplatte": "#A7ADB0", "zementspanplatte": "#B3AA95", "mineralwolle_040": "#EBD777",
    "steinwolle_035": "#DDC04A", "pur_030": "#F2B580", "uf_schaum_040": "#F6DDEB", "holzfaser_einblas_040": "#C6D690",
    "flachs_040": "#B3C69B", "seegras_045": "#7F9A6B", "perliteplatte_045": "#E3EBE0", "laminat": "#B07B4F",
    "kork_belag": "#B8885C", "gummi_belag": "#4F5557", "pvc_bahn": "#A9B9A6", "fpo_bahn": "#8FA9B8",
    "edelstahl": "#7C8A97", "blei": "#6A7078",
    # membranes: blues and black
    "pe_folie": "#7FA6D1", "dampfbremse_2": "#3D6FA8", "dampfbremse_var": "#1F4E79",
    "unterdeckbahn": "#4C8C6A", "bitumenbahn": "#2B2B2B",
    # metals and glass
    "stahl": "#5D6B79", "aluminium": "#A3B3C2", "glas": "#CBE6EF",
}


def _colour(material):
    """Fill colour of a material in drawings (see `MATERIAL_COLOURS`)."""
    key = getattr(material, "key", None)
    if key in MATERIAL_COLOURS:
        return MATERIAL_COLOURS[key]
    return CATEGORY_COLOURS.get(getattr(material, "category", None), "#DDDDDD")


def _lab(colour):
    """CIE L*a*b* of a colour (D65), for perceptual distances."""
    from matplotlib.colors import to_rgb
    c = np.array(to_rgb(colour))
    c = np.where(c > 0.04045, ((c + 0.055)/1.055)**2.4, c/12.92)
    xyz = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722],
                    [0.0193, 0.1192, 0.9505]]) @ c/np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787*xyz + 16/116)
    return np.array([116*f[1] - 16, 500*(f[0] - f[1]), 200*(f[1] - f[2])])


def _shade(colour, f):
    """The colour lightened (f > 0) or darkened (f < 0) by the fraction f."""
    from matplotlib.colors import to_rgb
    rgb = np.array(to_rgb(colour))
    rgb = rgb + f*(1 - rgb) if f > 0 else rgb*(1 + f)
    return "#" + "".join(f"{int(round(255*c)):02X}" for c in np.clip(rgb, 0, 1))


# Smallest CIE76 colour distance between two materials in one drawing; below
# about 10 neighbouring layers are hard to tell apart on screen and in print.
MIN_COLOUR_DISTANCE = 12.0


def distinct_colours(items, min_distance=MIN_COLOUR_DISTANCE):
    """Colours for named items so that different names are easy to tell apart.

    Parameters
    ----------
    items : iterable of (name, colour)
        In drawing order; a name may repeat.
    min_distance : float
        Smallest CIE76 distance between the colours of two names.

    Returns
    -------
    dict
        name -> colour. A name keeps its colour unless it is closer than
        `min_distance` to the colour of an earlier name; then it gets the
        darker or lighter shade of its colour that lies farthest from all
        earlier ones.
    """
    out, labs = {}, []
    for name, colour in items:
        if name in out:
            continue
        candidates = [colour] + [_shade(colour, f) for f in (-0.15, 0.4, -0.3, 0.7, -0.45)]
        best, best_d = colour, -1.0
        for c in candidates:
            d = min((np.linalg.norm(_lab(c) - lab) for lab in labs), default=np.inf)
            if d >= min_distance:
                best = c
                break
            if d > best_d:
                best, best_d = c, d
        out[name] = best
        labs.append(_lab(best))
    return out


def _assembly_colours(assembly):
    """Material name -> colour for one assembly, distinct within it."""
    return distinct_colours((m.name, _colour(m)) for layer in assembly.layers + assembly.cladding
                            for m, _ in layer.parts if hasattr(m, "category"))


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
    lines give the true thicknesses. Framed layers that cross the thickest
    framed layer (another ``grid``) are turned by 90 degrees into the plane of
    the drawing and labelled "quer". The covering outside a ventilated cavity
    (`Assembly.cladding`) is drawn pale behind a dashed line and marked as not
    counted in the U-value.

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
    layers, counted = assembly.layers + assembly.cladding, len(assembly.layers)
    total = 1000*sum(layer.d for layer in layers)
    drawn = [max(1000*layer.d, min_width*total) for layer in layers]
    scale = total/sum(drawn)
    drawn = [w*scale for w in drawn]
    edge = sum(drawn[:counted])         # outer face of the layers that count
    framed = [layer for layer in assembly.layers if not layer.homogeneous]
    framed = framed or [layer for layer in assembly.cladding if not layer.homogeneous]
    framed.sort(key=lambda layer: -layer.d)      # the rafters or studs set the bay
    main_grid = framed[0].grid if framed else None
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
        pts = [to_xy(t, s) for t, s in zip(ts, ss, strict=True)]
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

    colours = _assembly_colours(assembly)
    t = 0.0
    centres = []
    for n_layer, (layer, dt) in enumerate(zip(layers, drawn, strict=True)):
        pale = 0.45 if n_layer >= counted else 1.0
        pieces = []
        if layer.homogeneous:
            pieces.append((layer.parts[0][0], 0.0, span))
        else:
            (frame, f), rest = layer.parts[0], layer.parts[1:]
            sp = 1000*layer.spacing if layer.spacing else spacing
            w = 1000*layer.frame_width if layer.frame_width else f*sp
            infill = rest[0][0]
            pieces.append((infill, 0.0, span))
            for j in range(int(np.ceil(span/sp))):
                s0 = (j + 0.5)*sp - w/2
                if s0 < span:
                    pieces.append((frame, s0, min(w, span - s0)))
        for j, (m, s0, ds) in enumerate(pieces):
            membrane = m.category == "Bahnen und Folien"
            is_frame = not layer.homogeneous and j > 0
            hatch = "" if (m.category == "Dämmstoffe" or is_frame) else CATEGORY_HATCHES.get(m.category, "")
            rect(t, dt, s0, ds, facecolor=colours[m.name], lw=0.6, alpha=pale,
                 edgecolor="0.25" if not membrane else "0.15", hatch=hatch)
            symbol(m, t, dt, s0, ds)
        centres.append((t + dt/2, layer))
        t += dt

    if assembly.cladding:
        line([edge, edge], [-0.03*span, 1.03*span], color="#1F4E79", lw=1.2, ls="--", zorder=4)

    # numbers in circles; label list on the right
    r = 0.016*max(span, total)
    labels = []
    for k, (_tc, layer) in enumerate(centres):
        if layer.homogeneous:
            text = f"{k + 1}  {layer.name} ({round(1000*layer.d, 1):g} mm)"
        else:
            (frame, f), (infill, _) = layer.parts[0], layer.parts[1]
            sp = 1000*layer.spacing if layer.spacing else spacing
            w = 1000*layer.frame_width if layer.frame_width else f*sp
            text = (f"{k + 1}  {infill.name} ({round(1000*layer.d, 1):g} mm)\n"
                    f"    zwischen {frame.name} {w:.0f}/{1000*layer.d:.0f}, e = {sp:.0f} mm")
            if layer.grid != main_grid:
                text += " (quer, gedreht)"
        if k >= counted and k == len(layers) - 1:
            text += (f"\n    ({counted + 1} bis {k + 1} zählen nicht im U-Wert)" if k > counted
                     else "\n    (zählt nicht im U-Wert)")
        if k >= counted:
            text = text.replace("Luftschicht (ruhend)", "Luftschicht (belüftet)")
        labels.append(text)

    def circle(x, y, k):
        ax.add_patch(Circle((x, y), r, facecolor="white", edgecolor="0.2", lw=0.6, zorder=5))
        ax.text(x, y, str(k + 1), ha="center", va="center", fontsize=7, zorder=6)

    n = len(centres)
    if vertical:
        # circles inside the layers (thin ones are named by the leader lines)
        for k, ((tc, layer), dt) in enumerate(zip(centres, drawn, strict=True)):
            if dt < 2.4*r:
                continue
            sc = span*(0.30 if k % 2 else 0.18)
            if framed and not layer.homogeneous:
                sc = spacing     # in the middle of the first bay
            circle(sc, tc, k)
        if legend:
            # share the height by lines of text, and widen it when they would overlap
            lines = np.array([text.count("\n") + 1 for text in labels])
            width_in = ax.figure.get_figwidth()*ax.get_position().width
            need = 0.15*lines.sum()*(2.3*span + 0.2*max(span, total))/width_in
            spread = max(total, need)
            ends = np.concatenate([[0], np.cumsum(lines)])/lines.sum()
            for k, (tc, _layer) in enumerate(centres):
                ty = total/2 + spread*(0.5*(ends[k] + ends[k + 1]) - 0.5)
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
        for k, ((tc, _layer), x) in enumerate(zip(centres, xs, strict=True)):
            line([tc, tc, x], [span, span + 1.2*r, y - r], color="0.4", lw=0.5)
            circle(x, y, k)
        if legend:
            for k in range(n):
                ax.text(total*1.12, span*(0.95 - 0.9*k/max(n - 1, 1)), labels[k],
                        fontsize=8, va="center")

    # dimension lines
    if dimensions:
        off = -0.06*max(span, total)
        bounds = np.concatenate([[0.0], np.cumsum(drawn[:counted])])
        line([0, edge], [off, off], color="0.3", lw=0.6)
        for b, _layer_d in zip(bounds, [None] + [1000*l.d for l in assembly.layers], strict=True):
            line([b, b], [off - 0.012*span, off + 0.012*span], color="0.3", lw=0.6)
        for k, layer in enumerate(assembly.layers):
            if drawn[k] > 0.06*total:
                x, y = to_xy(0.5*(bounds[k] + bounds[k + 1]), off*1.6)
                ax.text(x, y, f"{round(1000*layer.d, 1):g}", ha="center", va="center", fontsize=7,
                        rotation=90 if vertical else 0)
        x, y = to_xy(edge/2, off*3.0)
        ax.text(x, y, f"{round(1000*assembly.thickness, 1):g} mm", ha="center", va="center", fontsize=8,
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
        extra = 0.5*(spread - total) if legend else 0.0
        ax.set_ylim(-max(0.12*total + pad*0.3, extra), total + max(0.15*total, extra))
    else:
        ax.set_xlim(-0.1*total, total*(2.6 if legend else 1.1))
        ax.set_ylim(-0.25*total, span + 5*r)
    if title:
        name = assembly.name or "Bauteil"
        ax.set_title(f"{name}:  d = {1000*assembly.thickness:.0f} mm,  U = {assembly.U:.3f} W/(m²K)", fontsize=10)
    return ax


def plot_layers(ax, assembly, section=None, labels=True):
    """Draw the layers as coloured bands over the thickness (mm)."""
    a = assembly if section is None else assembly.section(section)
    if not a.homogeneous:
        a = a.section(len(a.sections()) - 1)
    fills = _assembly_colours(assembly)
    xb = 1000*a.boundaries()
    for k, layer in enumerate(a.layers):
        m = layer.parts[0][0]
        ax.axvspan(xb[k], xb[k + 1], color=fills.get(m.name, _colour(m)), alpha=0.9, lw=0)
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


# --- where the resistance sits --------------------------------------------------------------

def plot_shares(ax, assembly, quantity="R", section=None, mu="mean"):
    """Horizontal bars: thermal resistance or s_d value of every layer.

    One bar per layer from inside (top) to outside (bottom), in the colour
    of its material, labelled with value and share of the total. For
    ``quantity="R"`` the surface resistances R_si and R_se are included, so
    the shares are those of R_T and also those of the temperature drop: a
    layer with 60 % of R_T takes 60 % of theta_i - theta_e. For
    ``quantity="sd"`` the bars show where the diffusion resistance sits; the
    rule "inside tighter than outside" can be read off directly.

    Parameters
    ----------
    quantity : {"R", "sd"}
    section : int, optional
        Section of an inhomogeneous assembly (default: the last one, the infill).
    mu : {"mean", "min", "max"}
        Which mu of the materials for s_d.
    """
    a = assembly if section is None else assembly.section(section)
    if not a.homogeneous:
        a = a.section(len(a.sections()) - 1)
    names = [layer.name for layer in a.layers]
    fills = _assembly_colours(assembly)
    colours = [fills.get(layer.parts[0][0].name, _colour(layer.parts[0][0])) for layer in a.layers]
    if quantity == "R":
        values = np.r_[a.R_si, a.layer_resistances(), a.R_se]
        names = ["R_si (innen)"] + names + ["R_se (außen)"]
        colours = ["#FFFFFF"] + colours + ["#FFFFFF"]
        unit, total = "m²K/W", f"R_T = {values.sum():.2f} m²K/W, U = {a.U:.3f} W/(m²K)"
        fmt = "{:.3f}"
    elif quantity == "sd":
        values = a.sd_values(mu=mu)
        unit, total = "m", f"Σ s_d = {values.sum():.2f} m"
        fmt = "{:.2f}"
    else:
        raise ValueError("quantity must be 'R' or 'sd'")
    y = np.arange(len(values))
    ax.barh(y, values, color=colours, edgecolor="0.3", lw=0.6, height=0.7)
    share = values/values.sum()
    vmax = values.max()
    for k, (v, s) in enumerate(zip(values, share, strict=True)):
        ax.text(v + 0.01*vmax, k, f"{fmt.format(v)}  ({100*s:.0f} %)", va="center", fontsize=8)
    ax.set_yticks(y)
    ax.set_yticklabels([n if len(n) <= 34 else n[:33] + "…" for n in names], fontsize=8)
    ax.invert_yaxis()
    ax.set_xlim(0, 1.3*vmax)
    ax.set_xlabel(("Wärmedurchlasswiderstand R" if quantity == "R" else
                   "diffusionsäquivalente Luftschichtdicke s_d") + f" [{unit}]")
    ax.grid(axis="x", alpha=0.3)
    ax.set_title(total, fontsize=10)
    return ax


# --- windows ----------------------------------------------------------------------------------

def _frame_colour(frame):
    name = frame.name.lower()
    if "holz" in name:
        return "#C8A06A"
    if "alu" in name:
        return "#9DB4C0"
    return "#F2F2F2"


def plot_window(ax, window, title=None, annotate=True):
    """Front view of a `homesweethome.windows.Window`, drawn to scale (m).

    Frame and mullions in the colour of the frame material, the panes in
    light blue, and the glass edge, where the spacer forms the linear
    thermal bridge psi_g, as a red line around each pane.
    """
    from matplotlib.patches import Rectangle
    w, h, f = window.width, window.height, window.frame_width
    ax.add_patch(Rectangle((0, 0), w, h, facecolor=_frame_colour(window.frame), edgecolor="0.2",
                           lw=1.2))
    pw, ph = window._pane_width, window._pane_height
    for k in range(window.mullions + 1):
        x0 = f + k*(pw + f)
        ax.add_patch(Rectangle((x0, f), pw, ph, facecolor="#D6EAF5", edgecolor="none"))
        # a reflection, so that the pane reads as glass
        ax.plot([x0 + 0.15*pw, x0 + 0.45*pw], [f + 0.55*ph, f + 0.85*ph], color="white", lw=2)
        ax.add_patch(Rectangle((x0, f), pw, ph, facecolor="none",
                               edgecolor="#B22222" if window.psi_g > 0 else "0.4",
                               lw=2.0 if window.psi_g > 0 else 0.8,
                               ls="-" if window.psi_g > 0 else ":"))
    ax.set_xlim(-0.05*w, 1.05*w)
    ax.set_ylim(-0.05*h, 1.05*h)
    ax.set_aspect("equal")
    ax.axis("off")
    if annotate:
        ax.text(0.5*w, -0.04*h,
                f"U_g = {window.glazing.U_g:.1f}, U_f = {window.frame.U_f:.1f}, ψ_g = {window.psi_g:.2f}\n"
                f"Rahmenanteil {100*window.frame_fraction:.0f} %,  U_w = {window.U_w:.2f} W/(m²K)",
                ha="center", va="top", fontsize=8)
    if title:
        ax.set_title(title, fontsize=10)
    return ax


# --- 2D details -------------------------------------------------------------------------------

def plot_geometry(ax, geometry, scale=1000.0, boundaries=True, legend=True):
    """Materials and boundary conditions of a `homesweethome.fem2d.Geometry`.

    The drawing that comes before the temperature field: every rectangle in
    the colour of its material (later rectangles cover earlier ones, as in
    the mesh), boundaries with a surface resistance as thick lines, red on
    the warm side and blue on the cold side, labelled with air temperature
    and R_s in the legend. Edges without a condition are adiabatic (symmetry or cut-off
    planes) and stay thin.
    """
    from matplotlib.patches import Patch, Rectangle
    seen = {}
    fills = distinct_colours((r.name, r.colour or "#DDDDDD") for r in geometry.rects)
    for r in geometry.rects:
        c = fills[r.name]
        ax.add_patch(Rectangle((scale*r.x0, scale*r.y0), scale*(r.x1 - r.x0), scale*(r.y1 - r.y0),
                               facecolor=c, edgecolor="0.35", lw=0.6))
        seen.setdefault(r.name, c)
    handles = []
    if boundaries and geometry.boundaries:
        from matplotlib.lines import Line2D
        thetas = [b.theta for b in geometry.boundaries]
        mid = 0.5*(min(thetas) + max(thetas))
        kinds = {}
        for b in geometry.boundaries:
            (x0, y0), (x1, y1) = b.start, b.end
            col = "#B22222" if b.theta > mid else "#1F4E79"
            ax.plot([scale*x0, scale*x1], [scale*y0, scale*y1], color=col, lw=3.5,
                    solid_capstyle="butt", zorder=5)
            kinds.setdefault((b.theta, b.R), col)
        for (theta, R), col in sorted(kinds.items(), key=lambda kv: -kv[0][0]):
            handles.append(Line2D([], [], color=col, lw=3.5,
                                  label=f"{theta:g} °C, R_s = {R:g} m²K/W"))
        handles.append(Line2D([], [], color="0.35", lw=0.6, label="ohne Linie: adiabat"))
    xs = [scale*v for r in geometry.rects for v in (r.x0, r.x1)]
    ys = [scale*v for r in geometry.rects for v in (r.y0, r.y1)]
    px, py = 0.03*(max(xs) - min(xs)), 0.03*(max(ys) - min(ys))
    ax.set_xlim(min(xs) - px, max(xs) + px)
    ax.set_ylim(min(ys) - py, max(ys) + py)
    ax.set_aspect("equal")
    unit = "mm" if scale == 1000 else "m"
    ax.set_xlabel(f"x [{unit}]")
    ax.set_ylabel(f"y [{unit}]")
    if legend:
        ax.legend(handles=[Patch(facecolor=c, edgecolor="0.35", label=n) for n, c in seen.items()]
                  + handles,
                  fontsize=7, loc="upper left", bbox_to_anchor=(1.01, 1.0), frameon=False)
    if geometry.name:
        ax.set_title(geometry.name, fontsize=10)
    return ax


def plot_mesh(ax, mesh, scale=1000.0, colours=True, lw=0.25, highlight=None):
    """The triangle mesh of a 2D model (`homesweethome.fem2d.Mesh`).

    Every triangle is filled with the colour of its material (the rectangle it
    belongs to) and outlined thinly, so one sees both what is computed where
    and how fine. `mesh` may also be a solved `Field2D`, whose mesh is drawn.
    `highlight` is an optional triangle index whose element is outlined thickly
    with its three nodes (the "one element" of the explanation of the method).
    """
    from matplotlib.collections import PolyCollection
    mesh = getattr(mesh, "mesh", mesh)
    p = scale*mesh.nodes[mesh.triangles]
    if colours:
        face = [(r.colour or "#DDDDDD") for r in mesh.regions]
        fc = [face[k] for k in mesh.region]
    else:
        fc = "none"
    ax.add_collection(PolyCollection(p, facecolors=fc, edgecolors="0.25", linewidths=lw))
    if highlight is not None:
        t = p[highlight]
        ax.add_collection(PolyCollection([t], facecolors="none", edgecolors="#B22222", linewidths=1.6))
        ax.plot(t[:, 0], t[:, 1], "o", color="#B22222", ms=3.5)
    x, y = scale*mesh.nodes[:, 0], scale*mesh.nodes[:, 1]
    px, py = 0.02*(x.max() - x.min()), 0.02*(y.max() - y.min())
    ax.set_xlim(x.min() - px, x.max() + px)
    ax.set_ylim(y.min() - py, y.max() + py)
    ax.set_aspect("equal")
    unit = "mm" if scale == 1000 else "m"
    ax.set_xlabel(f"x [{unit}]")
    ax.set_ylabel(f"y [{unit}]")
    return ax


# --- buildings --------------------------------------------------------------------------------

_ORIENT_PARTS = {"N": "N", "E": "E", "S": "S", "W": "W", "NE": "NE", "SE": "SE", "SW": "SW",
                 "NW": "NW", "NNE": "N", "ENE": "E", "ESE": "E", "SSE": "S", "SSW": "S",
                 "WSW": "W", "WNW": "W", "NNW": "N"}


def _sides(room):
    """Compass sides (subset of N, E, S, W) on which a room has outside walls."""
    out = set()
    for e in room.elements:
        if e.to == "outside" and e.orientation and e.tilt > 45:
            out.update(_ORIENT_PARTS.get(e.orientation, ""))
    return out


def floor_layout(rooms):
    """Schematic plan of one floor: a rectangle (x0, y0, x1, y1) per room.

    Rooms are sorted into three bands (north, middle, south) and, within a
    band, from west to east, by the sides on which they have outside walls.
    Band heights and room widths are proportional to the floor areas, so the
    plan fills a square of the total floor area. This is a picture of the
    topology, not a floor plan: the building description has no geometry.
    """
    rows = {0: [], 1: [], 2: []}
    for r in rooms:
        s = _sides(r)
        row = 0 if ("N" in s and "S" not in s) else 2 if ("S" in s and "N" not in s) else 1
        col = 0 if ("W" in s and "E" not in s) else 2 if ("E" in s and "W" not in s) else 1
        rows[row].append((col, r))
    total = sum(r.area for r in rooms)
    side = np.sqrt(total)
    out, y = {}, side
    for row in (0, 1, 2):
        if not rows[row]:
            continue
        band = sorted(rows[row], key=lambda cr: cr[0])
        A = sum(r.area for _, r in band)
        hgt = A/side
        x = 0.0
        for _, r in band:
            wid = r.area/hgt
            out[r.name] = (x, y - hgt, x + wid, y)
            x += wid
        y -= hgt
    return out, side


_DIRS = {"N": (0.0, 1.0), "E": (1.0, 0.0), "S": (0.0, -1.0), "W": (-1.0, 0.0)}


def plan_frame(rooms):
    """Common frame (x0, y0, x1, y1) of the floors that are drawn to scale, m.

    The bounding box of the outlines on all floors where every room has one;
    None if there is no such floor. With it `floor_geometry` puts all storeys
    at the same place, so that the plans lie on top of each other.
    """
    by_floor = {}
    for r in rooms:
        by_floor.setdefault(r.floor, []).append(r)
    pts = [p for rs in by_floor.values() if all(r.outline is not None for r in rs)
           for r in rs for p in r.outline]
    if not pts:
        return None
    a = np.array(pts, dtype=float)
    return (*a.min(axis=0).tolist(), *a.max(axis=0).tolist())


def rooms_below(building):
    """Rooms further down that a floor leaves uncovered, such as a lower extension.

    Seen from above: a room of a lower storey is listed when more than 15 % of
    its outline lies under no room of the storeys above it, up to this one.
    Floors without outlines in every room are left out.

    Returns
    -------
    dict
        Floor name -> list of dict(name, poly, label): corners in the frame of
        `plan_frame` and a point in the middle of the uncovered part.
    """
    from .hvac.placement import floor_levels
    frame = plan_frame(building.rooms)
    if frame is None:
        return {}
    lo = np.array(frame[:2])
    polys = {}
    for fl in floor_levels(building):
        rs = [r for r in building.rooms if r.floor == fl]
        if rs and all(r.outline is not None for r in rs):
            polys[fl] = [(r.name, np.array(r.outline, dtype=float) - lo) for r in rs]
    floors, out = list(polys), {}
    for k, fl in enumerate(floors):
        cover, found = [p for _, p in polys[fl]], []
        for lower in reversed(floors[:k]):
            for name, p in polys[lower]:
                pts = _grid_inside(p, 24)
                free = pts[~np.any([_inside(pts, c) for c in cover], axis=0)]
                if len(free) > 0.15*len(pts):
                    mid = free[np.argmin(np.hypot(*(free - free.mean(axis=0)).T))]
                    found.append({"name": name, "poly": p.round(4).tolist(), "label": mid.round(4).tolist()})
            cover += [p for _, p in polys[lower]]
        out[fl] = found
    return out


def floor_geometry(rooms, frame=None):
    """Plan of one floor: a polygon per room, outside edges and window marks.

    When every room has an ``outline``, the plan is drawn to scale from the
    outlines (shifted so that the lowest corner lies at x = 0, y = 0, or the
    lower left corner of `frame`);
    otherwise it is the schematic plan of `floor_layout`, one rectangle per
    room in a square of the floor area.

    Parameters
    ----------
    rooms : list of Room
        The rooms of one floor.
    frame : tuple, optional
        Common frame of all storeys from `plan_frame`; used when the plan is to scale.

    Returns
    -------
    dict
        ``width`` and ``height`` of the plan (m), ``scaled`` (True when drawn
        from the outlines) and ``rooms``: per room name a dict with ``poly``
        (corners counter-clockwise, m), ``outer`` (per edge, from corner i to
        i+1: True for an outside wall, i.e. no other room lies within 0.6 m
        across it), ``label`` (the point inside the room farthest from its
        walls), ``clear`` (twice that distance, m: the room's narrowest width
        around the label) and ``windows`` (one segment (x0, y0, x1, y1) per
        window element to the outside, on the longest outside edge that faces
        the window's compass side).
    """
    from .building import polygon_area
    scaled = bool(rooms) and all(r.outline is not None for r in rooms)
    polys = {}
    if scaled:
        for r in rooms:
            p = np.array(r.outline, dtype=float)
            polys[r.name] = p if polygon_area(p) > 0 else p[::-1]
        allp = np.vstack(list(polys.values()))
        lo, hi = (allp.min(axis=0), allp.max(axis=0)) if frame is None else \
            (np.array(frame[:2]), np.array(frame[2:]))
        polys = {k: p - lo for k, p in polys.items()}
        width, height = (hi - lo).tolist()
    else:
        lay, side = floor_layout(rooms)
        for r in rooms:
            x0, y0, x1, y1 = lay[r.name]
            polys[r.name] = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], dtype=float)
        width = height = float(side)
    gap = 0.6 if scaled else 1e-6*max(width, 1.0)
    edges = {k: [(p[i], p[(i + 1) % len(p)]) for i in range(len(p))] for k, p in polys.items()}
    out = {}
    for r in rooms:
        outer = []
        for a, b in edges[r.name]:
            outer.append(not any(_edges_face(a, b, c, d, gap)
                                 for k, es in edges.items() if k != r.name for c, d in es))
        label, clear = _label_point(polys[r.name])
        out[r.name] = {"poly": polys[r.name].round(4).tolist(), "outer": outer,
                       "label": [round(label[0], 4), round(label[1], 4)], "clear": round(clear, 4),
                       "windows": _window_marks(r, edges[r.name], outer)}
    return {"width": float(width), "height": float(height), "scaled": scaled, "rooms": out}


def _edges_face(a, b, c, d, gap):
    """Edge a-b and edge c-d run in opposite directions, parallel, at most `gap`
    apart and overlap along their length: a partition between two rooms."""
    u = b - a
    L = np.hypot(*u)
    v = d - c
    if L < 1e-9 or np.hypot(*v) < 1e-9:
        return False
    t = u/L
    if np.dot(t, v)/np.hypot(*v) > -0.99:          # not antiparallel
        return False
    n = np.array([t[1], -t[0]])                     # outward normal (corners counter-clockwise)
    dist = np.dot(c - a, n)
    if not -1e-6*max(L, 1.0) <= dist <= gap:
        return False
    s0, s1 = sorted((np.dot(c - a, t), np.dot(d - a, t)))
    return min(s1, L) - max(s0, 0.0) > 0.1*min(L, s1 - s0)


def _label_point(p, n=24):
    """Point inside polygon p farthest from its edges (on an n x n grid) and
    twice that distance."""
    pts = _grid_inside(p, n)
    if not len(pts):
        c = p.mean(axis=0)
        return (float(c[0]), float(c[1])), 0.0
    a, b = p, np.roll(p, -1, axis=0)
    ab = b - a
    t = np.clip(((pts[:, None, :] - a)*ab).sum(-1)/np.maximum((ab*ab).sum(-1), 1e-12), 0, 1)
    dist = np.hypot(*(pts[:, None, :] - (a + t[..., None]*ab)).transpose(2, 0, 1)).min(axis=1)
    best = np.flatnonzero(dist > (1 - 1e-6)*dist.max())      # in a long room many: the middle one
    k = int(best[np.argmin(np.hypot(*(pts[best] - 0.5*(p.min(axis=0) + p.max(axis=0))).T))])
    return (float(pts[k, 0]), float(pts[k, 1])), float(2*dist[k])


def _grid_inside(p, n):
    """Points of an n x n grid over the bounding box of polygon p that lie inside it."""
    lo, hi = p.min(axis=0), p.max(axis=0)
    gx, gy = np.meshgrid(np.linspace(lo[0], hi[0], n + 2)[1:-1], np.linspace(lo[1], hi[1], n + 2)[1:-1])
    pts = np.column_stack([gx.ravel(), gy.ravel()])
    return pts[_inside(pts, p)]


def _inside(pts, p):
    """Points inside polygon p (even-odd ray casting; numpy only, as the Hauslabor
    runs this in the browser without matplotlib)."""
    x, y = pts[:, 0][:, None], pts[:, 1][:, None]
    a, b = p, np.roll(p, -1, axis=0)
    cross = (a[:, 1] > y) != (b[:, 1] > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        xc = a[:, 0] + (y - a[:, 1])*(b[:, 0] - a[:, 0])/(b[:, 1] - a[:, 1])
    return (cross & (x < xc)).sum(axis=1) % 2 == 1


def _window_marks(room, edges, outer):
    by_side = {}
    for e in room.elements:
        if e.to == "outside" and e.construction.kind == "window" and e.orientation:
            by_side.setdefault(_ORIENT_PARTS.get(e.orientation, "")[:1], []).append(e)
    marks = []
    for s, els in by_side.items():
        if s not in _DIRS:
            continue
        best, L_best = None, 0.0
        for (a, b), o in zip(edges, outer, strict=True):
            u = b - a
            L = float(np.hypot(*u))
            if o and L > L_best and np.dot([u[1]/L, -u[0]/L], _DIRS[s]) > 0.7:
                best, L_best = (a, b), L
        if best is None:
            continue
        a, b = best
        t = (b - a)/L_best
        for k, e in enumerate(els):
            wid = min(e.area/1.3, 0.8*L_best/len(els))
            m = (k + 0.5)*L_best/len(els)
            p0, p1 = a + (m - wid/2)*t, a + (m + wid/2)*t
            marks.append([round(float(v), 4) for v in (*p0, *p1)])
    return marks


def plot_floor_plans(building, values=None, label="", fmt="{:.0f}", cmap="Reds", vmin=None,
                     vmax=None, figsize=None, floors=None, windows=True):
    """Schematic plans of all floors, rooms coloured by a value per room.

    Parameters
    ----------
    building : Building
    values : dict or sequence, optional
        Value per room (by name, or in the order of `building.rooms`), e.g.
        the specific heat load. Without values the rooms are drawn by use.
    label : str
        Colour bar label (unit included).
    fmt : str
        Format of the value written into the room.
    cmap : str
        A sequential colour map (one hue, light to dark).
    floors : list of str, optional
        Floors to draw, in this order (default: in order of appearance).
    windows : bool
        Mark windows on the outside walls.

    Returns
    -------
    matplotlib.figure.Figure

    Notes
    -----
    The layout comes from `floor_geometry`: to scale from the room
    outlines where a floor has them, else schematic; thick lines are outside walls,
    blue marks are windows (one per window element, its width from area
    over a height of 1.3 m), the arrow points north. Storeys to scale share
    one frame (`plan_frame`); dashed: rooms further down that the storey does
    not cover (`rooms_below`), such as a lower extension.
    """
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyArrow, Polygon

    from .heatload import unheated_temperatures
    rooms = list(building.rooms)
    if values is not None and not isinstance(values, dict):
        values = {r.name: v for r, v in zip(rooms, values, strict=True)}
    floors = floors or list(dict.fromkeys(r.floor for r in rooms))
    fig, axes = plt.subplots(1, len(floors), figsize=figsize or (5.2*len(floors) + 1.2, 5.0),
                             squeeze=False)
    axes = axes[0]
    norm = cm = None
    if values:
        norm, cm, sm = _room_scale(values.values(), cmap, vmin, vmax)
    any_scaled = False
    frame, below = plan_frame(rooms), rooms_below(building)
    theta_u = unheated_temperatures(building)
    for ax, fl in zip(axes, floors, strict=True):
        rs = [r for r in rooms if r.floor == fl]
        g = floor_geometry(rs, frame)
        any_scaled |= g["scaled"]
        W, H = g["width"], g["height"]
        size = max(W, H)
        for q in below.get(fl, []):
            cx, cy = q["label"]
            ax.add_patch(Polygon(np.array(q["poly"]), closed=True, facecolor="none", edgecolor="0.55", lw=1.0, ls="--",
                                 zorder=0.5))
            ax.text(cx, cy, f"darunter:\n{q['name']}", ha="center", va="center", fontsize=8, color="0.45",
                    zorder=0.5)
        for r in rs:
            gr = g["rooms"][r.name]
            poly = np.array(gr["poly"])
            if values and r.name in values:
                fc = cm(norm(values[r.name]))
                txt = fmt.format(values[r.name])
            else:
                fc, txt = ("#F4F1EA" if r.heated else "#DDDDDD"), ""
            ax.add_patch(Polygon(poly, closed=True, facecolor=fc, edgecolor="0.25", lw=1.0))
            for i, o in enumerate(gr["outer"]):
                if o:
                    q = poly[[i, (i + 1) % len(poly)]]
                    ax.plot(q[:, 0], q[:, 1], color="0.1", lw=3.5, solid_capstyle="projecting")
            dark = values and r.name in values and norm(values[r.name]) > 0.6
            col = "white" if dark else "0.1"
            cx, cy = gr["label"]
            room_w = np.ptp(poly[:, 0])
            narrow = gr["clear"] < 1.6 or room_w < 1.6
            info = f"{r.name}\n{r.area:.0f} m², {theta_u.get(r.name, r.theta):.0f} °C"
            if narrow:      # small rooms (WC): name and value only, turned upright
                info = r.name + (f": {txt}" if txt else "")
                ax.text(cx, cy, info, ha="center", va="center", fontsize=7, color=col,
                        rotation=90 if room_w < np.ptp(poly[:, 1]) else 0)
            else:
                h = min(gr["clear"], 3)
                ax.text(cx, cy + 0.12*h, info, ha="center", va="center", fontsize=8, color=col)
            if txt and not narrow:
                ax.text(cx, cy - 0.28*min(gr["clear"], 3), txt, ha="center", va="center",
                        fontsize=10, fontweight="bold", color=col)
            if windows:
                for x0, y0, x1, y1 in gr["windows"]:
                    ax.plot([x0, x1], [y0, y1], color="#5BA3D0", lw=5, solid_capstyle="butt", zorder=5)
                    ax.plot([x0, x1], [y0, y1], color="white", lw=1, solid_capstyle="butt", zorder=6)
        ax.add_patch(FancyArrow(W + 0.06*size, H - 0.22*size, 0, 0.14*size, width=0.012*size,
                                head_width=0.05*size, head_length=0.05*size, color="0.2"))
        ax.text(W + 0.06*size, H - 0.25*size, "N", ha="center", va="top", fontsize=9)
        ax.set_xlim(-0.04*size, W + 0.12*size)
        ax.set_ylim(-0.04*size, H + 0.04*size)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.set_title(fl or "Geschoss", fontsize=11)
    if values:
        fig.colorbar(sm, ax=list(axes), label=label, shrink=0.8, pad=0.02)
    if not all(floor_geometry([r for r in rooms if r.floor == fl])["scaled"] for fl in floors):
        fig.text(0.01, 0.01, "Schema, nicht maßstäblich: Raumgrößen nach Fläche, Lage nach den "
                 "Himmelsrichtungen der Außenwände" + (" (Geschosse mit Umriss maßstäblich)"
                                                      if any_scaled else ""),
                 fontsize=7, color="0.4")
    return fig


def _common_wall(a, b, gap=0.4):
    """Point on the longest wall between two rooms of a plan, near its end, and the direction from a to b; (None, None) without one."""
    a, b, best = np.array(a, dtype=float), np.array(b, dtype=float), (0.3, None, None)
    for p, p1 in zip(a, np.roll(a, -1, axis=0), strict=True):
        length = np.hypot(*(p1 - p))
        t = (p1 - p)/length
        n = np.array([-t[1], t[0]])
        for q, q1 in zip(b, np.roll(b, -1, axis=0), strict=True):
            u, v = np.dot(q - p, n), np.dot(q1 - p, n)
            if abs(u) > gap or abs(v) > gap:
                continue
            lo, hi = sorted((np.dot(q - p, t), np.dot(q1 - p, t)))
            lo, hi = max(lo, 0.0), min(hi, length)
            if hi - lo > best[0]:
                m = p + (lo + 0.25*(hi - lo))*t + 0.5*u*n
                inside = np.dot(b.mean(axis=0) - m, n)
                best = (hi - lo, m, n if inside > 0 else -n)
    return best[1:]


def plot_air_paths(building, day, label="CO₂ nachts [ppm]", values=None, cmap="Reds", vmin=420, vmax=2500):
    """Floor plans with the way of the air through the house for a `room_ventilation.RoomDay`.

    Rooms are coloured by the mean CO2 at night (between midnight and six) or by `values`. Blue arrows: outside air coming in through joints,
    inlets or fans; grey: air passing from room to room; red: air taken out by fans. Numbers in m^3/h, flows
    below 1 m^3/h are left out. Doors sit where the model assumes them (`room_ventilation.door_graph`), the arrows
    show only from where to where. Air that joints let in and out of the same room has no way through the house.

    Returns
    -------
    matplotlib.figure.Figure
    """
    f, names = day.flows, day.names
    if values is None:
        values = dict(zip(names, day.co2[:72].mean(axis=0), strict=True))
    fig = plot_floor_plans(building, values, label=label, cmap=cmap, vmin=vmin, vmax=vmax)
    rooms = {r.name: r for r in building.rooms}
    floors, frame = list(dict.fromkeys(r.floor for r in building.rooms)), plan_frame(building.rooms)
    geo = {fl: floor_geometry([r for r in building.rooms if r.floor == fl], frame) for fl in floors}
    blue, grey, red = "#1F6FB2", "#444444", "#B22222"

    def arrow(ax, a, b, q, color, at=0.5):
        ax.annotate("", b, a, arrowprops={"arrowstyle": "-|>", "color": color, "lw": 0.8 + min(q, 120)/30, "shrinkA": 0, "shrinkB": 0}, zorder=8)
        ax.text(a[0] + at*(b[0] - a[0]), a[1] + at*(b[1] - a[1]), f"{q:.0f}", color=color, fontsize=8, fontweight="bold", ha="center", va="center",
                bbox={"boxstyle": "round,pad=0.15", "fc": "white", "ec": "none", "alpha": 0.85}, zorder=9)

    for i, name in enumerate(names):
        fl = rooms[name].floor
        ax, g = fig.axes[floors.index(fl)], geo[fl]["rooms"][name]
        poly, size = np.array(g["poly"]), max(geo[fl]["width"], geo[fl]["height"])
        walls = [(poly[k], poly[(k + 1) % len(poly)]) for k, o in enumerate(g["outer"]) if o]
        if not walls:
            continue
        p0, p1 = max(walls, key=lambda w: np.hypot(*(w[1] - w[0])))
        t, n = (p1 - p0)/np.hypot(*(p1 - p0)), None
        n = np.array([-t[1], t[0]])
        if np.dot(np.asarray(g["label"]) - p0, n) < 0:
            n = -n                                   # into the room
        for q, color, side, place in ((f.outside[i], blue, 1, 0.22), (f.exhaust[i], red, -1, 0.78)):
            if q >= 1:
                m = p0 + place*(p1 - p0)
                a, b = m - 0.07*size*n, m + 0.05*size*n
                arrow(ax, *((a, b) if side > 0 else (b, a)), q, color, at=0.15 if side > 0 else 0.85)
    stairs = {}
    for (i, j), q in zip(f.doors, f.transfer, strict=True):
        if abs(q) < 1:
            continue
        i, j, q = (i, j, q) if q > 0 else (j, i, -q)
        a, b = rooms[names[i]], rooms[names[j]]
        if a.floor == b.floor:
            g, size = geo[a.floor]["rooms"], max(geo[a.floor]["width"], geo[a.floor]["height"])
            m, n = _common_wall(g[a.name]["poly"], g[b.name]["poly"])
            if m is None:                            # no common wall in the plan: along the lower part of the rooms
                pa, pb = (np.asarray(g[r.name]["label"], dtype=float) - (0.0, 0.33*np.ptp(np.array(g[r.name]["poly"])[:, 1])) for r in (a, b))
                pa, pb = pa + 0.15*(pb - pa), pa + 0.85*(pb - pa)
            else:
                pa, pb = m - 0.05*size*n, m + 0.07*size*n
            arrow(fig.axes[floors.index(a.floor)], pa, pb, q, grey, at=0.0 if m is not None else 0.1)
        else:
            stairs.setdefault(a.floor, []).append(f"{q:.0f} m³/h über die Treppe nach {b.floor}")
    for ax, fl in zip(fig.axes, floors, strict=False):
        size = max(geo[fl]["width"], geo[fl]["height"])
        ax.set_xlim(-0.10*size, geo[fl]["width"] + 0.14*size)
        ax.set_ylim(-0.12*size, geo[fl]["height"] + 0.10*size)
        if fl in stairs:
            ax.set_title(ax.get_title() + "\n" + ", ".join(stairs[fl]), fontsize=10)
    return fig


# --- the house in 3D ----------------------------------------------------------------------------

_GLASS, _DOOR, _NO_VALUE, _SHELL = "#5BA3D0", "#8A6A48", "#D5D0C8", "#A89E92"    # as in the Hauslabor
_U_MAX = 2.0                 # end of the U-value scale, W/(m^2 K), as in the Hauslabor


def plot_building_3d(building, values=None, label="", fmt="{:.0f}", cmap="Reds", vmin=None, vmax=None,
                     lift=4.5, azimuth=215.0, elevation=32.0, shell=True, names=True, fontsize=8, figsize=None,
                     ax=None, colorbar=True, dpi=200):
    """Exploded view of a house: the storeys pulled apart, as in the 3D view of the Hauslabor.

    Parameters
    ----------
    building : Building
    values : dict, sequence or "U", optional
        Value per room as in `plot_floor_plans`, e.g. the specific heat load;
        "U" colours every face by its U-value instead. Without values all rooms have one colour.
    label, fmt, cmap, vmin, vmax
        As in `plot_floor_plans`; the same values give the same colours in both pictures.
    lift : float
        Distance by which the storeys are pulled apart, m; 0 shows the closed house.
    azimuth, elevation : float
        Where the viewer stands, degrees: compass direction (215 is south-west) and height.
    shell : bool
        Draw the unheated roof space and cellar as transparent bodies.
    names : bool
        Write room names and values on top of the rooms, and the storeys beside them.
    fontsize : float
        Size of the room names, points.
    figsize : tuple, optional
        Size of a new figure, inches.
    ax : matplotlib.axes.Axes, optional
        Draw here instead of into a new figure.
    colorbar : bool
        Add the colour bar.
    dpi : float
        Resolution of the coloured faces; edges and lettering are vector graphics.

    Returns
    -------
    matplotlib.figure.Figure

    Notes
    -----
    The faces come from `model3d.building_3d`, which also says what is
    simplified: windows sit evenly spread on their wall, and the roof over a
    top ceiling is an assumed gable. Hidden faces are removed with a depth buffer.
    """
    import matplotlib.pyplot as plt
    from matplotlib import colors as mcolors
    from matplotlib.collections import LineCollection

    from .model3d import building_3d
    model = building_3d(building)
    by_u = isinstance(values, str)
    if by_u and values != "U":
        raise ValueError('values must be a dict, a sequence or "U"')
    if values is not None and not isinstance(values, (dict, str)):
        values = {r.name: v for r, v in zip(building.rooms, values, strict=True)}
    if by_u:
        norm, cm, sm = _room_scale([0.0, _U_MAX], cmap, vmin, vmax)
        label = label or "U-Wert [W/(m²K)]"
    elif values:
        norm, cm, sm = _room_scale(values.values(), cmap, vmin, vmax)
    heated = {r.name: r.heated for r in building.rooms}

    def colour(f):
        if by_u:
            return cm(min(norm(f["U"]), 1.0)) if "U" in f else _NO_VALUE
        if f["kind"] in ("window", "door"):
            return _GLASS if f["kind"] == "window" else _DOOR
        if values and f["room"] in values:
            return cm(norm(values[f["room"]]))
        return "#F4F1EA" if not values and heated.get(f["room"]) else _NO_VALUE

    # pull the storeys apart, away from the one on the ground
    ground = next((i for i, lv in enumerate(model["levels"]) if lv["z"] >= -1e-6), 0)

    def up(level):
        return lift*max(level - ground, 0)
    faces = [(f, np.array(f["p"]) + [0, 0, up(f["level"])]) for f in model["faces"]
             if shell or f["kind"] not in ("attic", "cellar")]
    lx, ly = model["size"]
    m = 0.14*max(lx, ly)
    lawn = np.array([[-m, -m, -0.03], [lx + m, -m, -0.03], [lx + m, ly + m, -0.03], [-m, ly + m, -0.03]])
    cam = _Camera(np.vstack([p for _, p in faces] + [lawn]), azimuth, elevation)

    if ax is None:
        fig, ax = plt.subplots(figsize=figsize or (8.5, 6.5))
    else:
        fig = ax.figure
    x0, x1, y0, y1 = cam.extent
    box = ax.get_window_extent().transformed(fig.dpi_scale_trans.inverted())
    pixel = max((x1 - x0)/box.width, (y1 - y0)/box.height)/dpi       # size of an image pixel in the picture plane
    solid, clear = [], [(lawn, mcolors.to_rgb("#9E8F75"), 0.45)]
    for f, p in faces:
        if f["kind"] in ("attic", "cellar"):
            clear.append((p, mcolors.to_rgb(_SHELL), 0.3))
        else:
            solid.append((p, mcolors.to_rgb(colour(f)), 1.0))
    image, depth, step = _render(cam, solid, clear, pixel)
    ax.imshow(image, extent=cam.extent, origin="lower", interpolation="antialiased", zorder=1)
    for see, c, lw in ((True, "0.45", 0.5), (False, "0.2", 0.7)):
        lines = _visible_edges(cam, [(f, p) for f, p in faces if (f["kind"] in ("attic", "cellar")) == see],
                               depth, step)
        ax.add_collection(LineCollection(lines, colors=c, linewidths=lw, capstyle="round", zorder=2))
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    ax.axis("off")

    if names:
        tops = {}                                        # flat ceilings per room, where its name can stand
        for f, p in faces:
            if f["kind"] == "roof":
                tops.setdefault(f["room"], []).append(p)
        _room_labels(ax, cam, model["labels"], tops, up, depth, step, fontsize,
                     lambda room: fmt.format(values[room]) if values and not by_u and room in values else "",
                     lambda room: bool(values) and not by_u and room in values and norm(values[room]) > 0.6)
        for i, lv in enumerate(model["levels"]):
            pts = [p for f, p in faces if f["level"] == i and f["room"]]
            if pts and (lift > 0 and i >= ground):
                q = cam.project(np.vstack(pts))
                x, y = q[np.argmin(q[:, 0]), :2][0], np.mean(q[q[:, 0] < q[:, 0].min() + 1e-6, 1])
                ax.annotate(lv["name"], (x, y), (-8, 0), textcoords="offset points", ha="right", va="center",
                            fontsize=1.2*fontsize, fontweight="bold", color="0.35")
    _compass(ax, cam, fontsize)
    if (values or by_u) and colorbar:
        fig.colorbar(sm, ax=ax, label=label, shrink=0.6, pad=0.02, extend="max" if by_u else "neither")
    note = [] if model["scaled"] else ["Lage der Räume: Schema."]
    if model["assumed_roof"] and shell:
        note.append("Dachform angenommen.")
    ax.text(0.0, 0.0, " ".join(note), transform=ax.transAxes, fontsize=0.85*fontsize, color="0.4", va="bottom")
    return fig


def _room_scale(values, cmap, vmin, vmax):
    """Norm, colour map and mappable for values per room (both house pictures use them)."""
    import matplotlib.pyplot as plt
    from matplotlib import colors as mcolors
    v = np.array(list(values), dtype=float)
    norm = mcolors.Normalize(min(0.0, v.min()) if vmin is None else vmin, v.max() if vmax is None else vmax)
    # the colours start at 12 % of the map, so that the lightest room still differs from the paper
    cm = mcolors.LinearSegmentedColormap.from_list("rooms", plt.get_cmap(cmap)(np.linspace(0.12, 1.0, 256)))
    return norm, cm, plt.cm.ScalarMappable(norm=norm, cmap=cm)


class _Camera:
    """Perspective view of the points `pts` from a compass direction and height (degrees)."""

    def __init__(self, pts, azimuth, elevation):
        a, e = np.radians(azimuth), np.radians(elevation)
        self.back = np.array([np.sin(a)*np.cos(e), np.cos(a)*np.cos(e), np.sin(e)])
        self.right = np.array([-np.cos(a), np.sin(a), 0.0])
        self.up = np.cross(self.back, self.right)
        lo, hi = pts.min(axis=0), pts.max(axis=0)
        self.eye = (lo + hi)/2 + 2.0*np.linalg.norm(hi - lo)*self.back
        q = self.project(pts)
        (x0, y0), (x1, y1) = q[:, :2].min(axis=0), q[:, :2].max(axis=0)
        m = 0.02*max(x1 - x0, y1 - y0)
        self.extent = (x0 - m, x1 + m, y0 - m, y1 + m)

    def project(self, p):
        """Picture coordinates x, y and the depth of points, shape (..., 3)."""
        d = np.asarray(p, dtype=float) - self.eye
        w = -d @ self.back
        return np.stack([d @ self.right/w, d @ self.up/w, w], axis=-1)

    def depth(self, x, y, p, n):
        """Depth of the plane through p with normal n, seen at x, y."""
        ray = x[..., None]*self.right + y[..., None]*self.up - self.back
        with np.errstate(divide="ignore"):
            return (p - self.eye) @ n/(ray @ n)


def _normal(p):
    n = np.sum(np.cross(p - p[0], np.roll(p, -1, axis=0) - p[0]), axis=0)
    return n/np.linalg.norm(n)


def _render(cam, solid, clear, pixel, fine=2):
    """RGBA image of the faces (corners, colour, opacity), its depth buffer and the step of that buffer.

    `solid` faces hide what is behind them, `clear` ones only tint it. The
    buffer is `fine` times finer than the image, which smooths the outlines.
    """
    x0, x1, y0, y1 = cam.extent
    nx, ny = (fine*int(np.ceil((b - a)/pixel)) for a, b in ((x0, x1), (y0, y1)))
    xs, ys = x0 + (np.arange(nx) + 0.5)*(x1 - x0)/nx, y0 + (np.arange(ny) + 0.5)*(y1 - y0)/ny
    rgba, buffer = np.zeros((ny, nx, 4)), np.full((ny, nx), np.inf)      # colours times opacity
    light = np.array([-0.45, -0.7, 1.1])/np.linalg.norm([-0.45, -0.7, 1.1])
    for faces, opaque in ((solid, True), (clear, False)):
        for p, colour, alpha in faces:
            n = _normal(p)
            if (cam.eye - p[0]) @ n <= 0:                # turned away from the viewer
                continue
            q = cam.project(p)[:, :2]
            i0, i1 = np.searchsorted(xs, [q[:, 0].min(), q[:, 0].max()])
            j0, j1 = np.searchsorted(ys, [q[:, 1].min(), q[:, 1].max()])
            if i0 == i1 or j0 == j1:
                continue
            x, y = np.meshgrid(xs[i0:i1], ys[j0:j1])
            inside = np.zeros(x.shape, dtype=bool)
            for (ax, ay), (bx, by) in zip(q, np.roll(q, -1, axis=0), strict=True):
                if ay != by:
                    inside ^= ((ay > y) != (by > y)) & (x < ax + (y - ay)*(bx - ax)/(by - ay))
            w = cam.depth(x, y, p[0], n)
            see = inside & (w < buffer[j0:j1, i0:i1])
            paint = np.array([*np.array(colour)*(0.8 + 0.2*max(n @ light, 0.0)), 1.0])*alpha
            part = rgba[j0:j1, i0:i1]
            part[see] = paint + (1 - alpha)*part[see]
            if opaque:
                buffer[j0:j1, i0:i1][see] = w[see]
    image = rgba.reshape(ny//fine, fine, nx//fine, fine, 4).mean(axis=(1, 3))
    image[..., :3] /= np.maximum(image[..., 3:], 1e-9)
    return np.clip(image, 0, 1), buffer, ((x1 - x0)/nx, (y1 - y0)/ny)


def _nearest(cam, q, buffer, step):
    """Depth of what is seen at the projected points q; next to an outline that of the farther face."""
    ny, nx = buffer.shape
    i = np.floor((q[:, 0] - cam.extent[0])/step[0]).astype(int)
    j = np.floor((q[:, 1] - cam.extent[2])/step[1]).astype(int)
    return np.max([buffer[np.clip(j + dj, 0, ny - 1), np.clip(i + di, 0, nx - 1)]
                   for di in (-1, 0, 1) for dj in (-1, 0, 1)], axis=0)


def _hidden(cam, q, buffer, step, slack=0.06):
    """Whether something stands before the projected points q; `slack` in m."""
    return q[:, 2] > _nearest(cam, q, buffer, step) + slack


def _visible_edges(cam, faces, buffer, step):
    """Visible pieces of the edges of `faces` as lines in the picture plane."""
    edges = {}
    for f, p in faces:
        n = _normal(p)
        for a, b in zip(p, np.roll(p, -1, axis=0), strict=True):
            key = (frozenset((tuple(np.round(a, 2)), tuple(np.round(b, 2)))), f["kind"], f["room"])
            if key in edges and edges[key][2] @ n > 0.999:
                edges[key] = (a, b, n, False)            # between two level parts of one room
            else:
                edges.setdefault(key, (a, b, n, True))
    out = []
    for a, b, _, draw in edges.values():
        if not draw:
            continue
        ends = cam.project(np.array([a, b]))
        k = max(int(np.hypot(*(ends[1] - ends[0])[:2])/step[0]), 2)
        q = cam.project(a + np.linspace(0, 1, k + 1)[:, None]*(b - a))
        seen = np.concatenate([[False], ~_hidden(cam, q, buffer, step), [False]])
        start, stop = np.flatnonzero(seen[1:] & ~seen[:-1]), np.flatnonzero(seen[:-1] & ~seen[1:])
        out += [q[[s, e - 1], :2] for s, e in zip(start, stop, strict=True) if e - s > 2]
    return out


def _room_labels(ax, cam, labels, tops, up, buffer, step, fontsize, text, dark):
    """Names and values on top of the rooms, the widest rooms first.

    A name moves within its ceiling until nothing covers it, neither the storey
    above nor another name, and until it lies on the house as a whole; if it is too
    long for that it is broken or, at last, sticks out with a light rim. A room
    without any free place stays without a name.
    """
    from matplotlib import patheffects
    ax.figure.canvas.draw()                              # fixes the scale of the axes
    point = np.diff(ax.transData.inverted().transform([[0, 0], [1, 1]]), axis=0)[0]*ax.figure.dpi/72
    used = []

    def place(spots, lines, on_house):
        w, h = 0.56*fontsize*max(map(len, lines))*point[0], 1.2*fontsize*len(lines)*point[1]
        grid = np.array([(i*w/6, j*h/4) for i in range(-3, 4) for j in range(-2, 3)])
        for spot in spots:
            x, y, _ = cam.project(spot)
            if any(abs(x - u) < (w + a)/2 and abs(y - v) < (h + b)/2 for u, v, a, b in used):
                continue
            q = np.array([x, y]) + grid
            depth = cam.depth(q[:, 0], q[:, 1], spot, np.array([0.0, 0.0, 1.0]))
            if _hidden(cam, np.column_stack([q, depth]), buffer, step).any():
                continue
            if on_house and np.isinf(_nearest(cam, q, buffer, step)).any():
                continue
            used.append((x, y, w, h))
            return x, y
        return None

    for lb in sorted(labels, key=lambda lb: -lb["clear"]):
        home = np.array(lb["p"]) + [0, 0, up(lb["level"])]
        spots = [home[None]]
        for p in tops.get(lb["room"], []):
            g = _grid_inside(p[:, :2], 24)
            spots.append(np.column_stack([g, np.full(len(g), p[0, 2])]))
        spots = np.vstack(spots)
        spots = spots[np.argsort(np.hypot(*(spots - home)[:, :2].T), kind="stable")]
        value = [v] if (v := text(lb["room"])) else []
        whole, broken = [lb["room"], *value], [*lb["room"].rsplit(" ", 1), *value]
        for lines, on_house in ((whole, True), (broken, True), (whole, False)):
            at = place(spots, lines, on_house)
            if at is not None:
                light = on_house and dark(lb["room"])
                rim = [] if on_house else [patheffects.withStroke(linewidth=2, foreground="white")]
                ax.text(*at, "\n".join(lines), ha="center", va="center", fontsize=fontsize, linespacing=1.1,
                        color="white" if light else "0.1", path_effects=rim, zorder=5)
                break


def _compass(ax, cam, fontsize):
    """North arrow in the upper right corner, as it lies on the ground."""
    d = np.array([cam.right[1], cam.up[1]])
    size = 2.6*fontsize
    ax.annotate("", (0.95, 0.93), -size*d, xycoords="axes fraction", textcoords="offset points",
                arrowprops={"arrowstyle": "-|>", "color": "0.2", "lw": 1.2, "shrinkA": 0, "shrinkB": 0})
    ax.annotate("N", (0.95, 0.93), 0.75*fontsize*d/np.hypot(*d), xycoords="axes fraction",
                textcoords="offset points", ha="center", va="center", fontsize=1.1*fontsize, color="0.2")


def plot_comfort_field(ax=None, theta=None, rh=None, hist=None, label=None):
    """The comfort field of air temperature and relative humidity
    (Leusden and Freymark 1951, `comfort.comfort_field`) with states in it.

    Parameters
    ----------
    ax : matplotlib.axes.Axes, optional
        Axes to draw into (a new figure if None).
    theta, rh : array_like, optional
        Air temperatures (degC) and relative humidities (fraction), drawn as
        points (e.g. the hours of a simulation).
    hist : dict, optional
        Instead of points, a histogram as from `hauslabor.comfort_hours`
        (theta_bins, rh_bins, hist): cells shaded by their hours.
    label : str, optional
        Legend label of the points.

    Returns
    -------
    matplotlib.axes.Axes
    """
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon
    from .constants import COMFORT_FIELD
    if ax is None:
        _, ax = plt.subplots(figsize=(6.4, 4.6))
    ax.add_patch(Polygon([(t, 100*f) for t, f in COMFORT_FIELD["noch behaglich"]], closed=True,
                         facecolor="#F6D9A8", edgecolor="#C08A2E", lw=1.2, zorder=1))
    ax.add_patch(Polygon([(t, 100*f) for t, f in COMFORT_FIELD["behaglich"]], closed=True,
                         facecolor="#BFE0B6", edgecolor="#3E7D3A", lw=1.4, zorder=2))
    ax.text(21.3, 41, "behaglich", ha="center", va="center", fontsize=10, color="#2B5A28", zorder=5)
    ax.text(25.6, 26, "noch\nbehaglich", ha="center", va="center", fontsize=9, color="#8A5F17", zorder=5)
    if hist is not None:
        h = np.asarray(hist["hist"], dtype=float)
        tb, rb = np.asarray(hist["theta_bins"]), 100*np.asarray(hist["rh_bins"])
        from matplotlib.colors import LogNorm
        h = np.ma.masked_where(h <= 0, h)
        m = ax.pcolormesh(tb, rb, h.T, cmap="Blues", norm=LogNorm(1, max(h.max(), 10)), zorder=3)
        plt.colorbar(m, ax=ax, label="Stunden je Feld (log.)", pad=0.02)
        for key, col in (("noch behaglich", "#C08A2E"), ("behaglich", "#3E7D3A")):
            ax.add_patch(Polygon([(t, 100*f) for t, f in COMFORT_FIELD[key]], closed=True,
                                 facecolor="none", edgecolor=col, lw=1.6, zorder=4))
    elif theta is not None:
        ax.scatter(theta, 100*np.asarray(rh), s=4, color="#1F4E79", alpha=0.25, lw=0, zorder=3,
                   label=label)
        if label:
            ax.legend(loc="upper right", fontsize=8)
    ax.set_xlim(14, 30)
    ax.set_ylim(10, 90)
    ax.set_xlabel("Raumlufttemperatur [°C]")
    ax.set_ylabel("relative Luftfeuchte [%]")
    ax.set_title("Behaglichkeitsfeld nach Leusden und Freymark (1951)", fontsize=10)
    return ax
