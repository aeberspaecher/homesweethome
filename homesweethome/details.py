"""A small catalogue of parametric thermal bridge details (2D, DIN EN ISO 10211).

Each function builds the cross-section of a typical junction from the wall
assembly you pass, solves it with `homesweethome.fem2d` twice and returns a
`DetailResult`:

- with R_si = 0.13 m^2 K/W for the heat flow, the thermal coupling
  coefficient L_2D and the linear thermal transmittance psi in external
  dimensions (the German convention of DIN V 18599 and the GModG);
- with R_si = 0.25 m^2 K/W for the mould criterion, the lowest inner
  surface temperature and the temperature factor f_Rsi (DIN 4108-2,
  DIN EN ISO 13788).

Climate: 20 degC inside, -5 degC outside, R_se = 0.04.

Details
-------
outside_corner
    Two equal walls meeting at an outside corner, optionally with a strip
    of internal insulation in the corner.
slab_edge
    Intermediate floor slab (concrete) resting on the outside wall, with an
    optional insulation strip in front of the slab edge.
balcony_slab
    Cantilevering balcony slab running through the wall, optionally with a
    thermal break element (equivalent conductivity) in the insulation plane.
window_reveal
    Plan section of a window reveal: frame position in the wall depth and an
    optional insulation of the outer reveal.

Geometry conventions: the wall's layers run from the inside (x = 0) to the
outside (x = D) in the order of the assembly; y runs along the wall. Cut
planes lie at least 1 m from the junction and are adiabatic. Frames and
glazing are blocks of equivalent conductivity that reproduce the given U_f
and U_g in one dimension (the approach of DIN EN ISO 10077-2 for the
installation psi). Floor build-ups, wall ties and the like are left out:
these are teaching models that show the mechanisms and the order of
magnitude, not substitutes for a catalogue (DIN 4108 Beiblatt 2) or a
detailed calculation of a real junction.
"""

from dataclasses import dataclass

import numpy as np

from .fem2d import Boundary, Geometry, Rect


THETA_I, THETA_E = 20.0, -5.0
RSI_HEAT, RSI_MOULD, RSE = 0.13, 0.25, 0.04


@dataclass
class DetailResult:
    """Result of a thermal bridge detail.

    Attributes
    ----------
    name : str
    L2D : float
        Thermal coupling coefficient, W/(m K).
    psi : float
        Linear thermal transmittance in external dimensions, W/(m K).
    plain : list of (label, U, l)
        The plain components subtracted from L2D.
    theta_si_min : float
        Lowest inner surface temperature with R_si = 0.25, degC.
    f_rsi : float
        Temperature factor with R_si = 0.25.
    field, field_mould : Field2D
        Solutions with R_si = 0.13 and 0.25.
    """

    name: str
    L2D: float
    psi: float
    plain: list
    theta_si_min: float
    f_rsi: float
    field: object
    field_mould: object

    @property
    def mould_ok(self):
        """f_Rsi >= 0.70 (DIN 4108-2)."""
        return self.f_rsi >= 0.70

    def summary(self):
        return (f"{self.name}: ψ = {self.psi:+.3f} W/(mK), θ_si,min = {self.theta_si_min:.1f} °C, "
                f"f_Rsi = {self.f_rsi:.2f} ({'ok' if self.mould_ok else 'Schimmelgefahr'})")


def _layers(assembly):
    """(material, x0, x1) of the homogeneous layers of a wall."""
    out, x = [], 0.0
    for layer in assembly.layers:
        if not layer.homogeneous:
            raise ValueError("details need a wall of homogeneous layers")
        out.append((layer.parts[0][0], x, x + layer.d))
        x += layer.d
    return out


def _structural(assembly):
    """Index of the load-bearing layer: the thickest layer that is no insulation."""
    cand = [(layer.d, k) for k, layer in enumerate(assembly.layers)
            if layer.parts[0][0].category != "Dämmstoffe"]
    return max(cand)[1]


def _analyse(name, build, inside, mould, plain, h, refine):
    f = build(RSI_HEAT).solve(h=h, refine=refine)
    L2D = sum(f.flow(n) for n in inside)/(THETA_I - THETA_E)
    psi = L2D - sum(U*l for _, U, l in plain)
    fm = build(RSI_MOULD).solve(h=h, refine=refine)
    t_min = fm.theta_si_min(tuple(mould))
    return DetailResult(name, L2D, psi, plain, t_min, (t_min - THETA_E)/(THETA_I - THETA_E), f, fm)


def outside_corner(wall, L=1.5, h=0.01, inner_insulation=None, name=None):
    """Outside corner of two equal walls; psi in external dimensions.

    Parameters
    ----------
    wall : Assembly
    L : float
        Length of each wall from the outer corner, m.
    h : float
        Mesh size, m.
    inner_insulation : (Material, d, width), optional
        A strip of internal insulation of thickness d on both inner faces,
        reaching `width` m from the inner corner (a local remedy for a cold
        corner, e.g. 2 to 3 cm of calcium silicate on 0.5 m). psi then
        includes the effect of the strip.
    """
    layers = _layers(wall)
    D = layers[-1][2]
    if inner_insulation:
        mi, di, wi = inner_insulation
        if not (0 < di < wi < L - D):
            raise ValueError("need 0 < d < width < L - wall thickness")

    def build(rsi):
        rects = []
        # outermost layer first: an L with the external dimensions
        for m, x0, x1 in reversed(layers):
            o0, o1 = D - x1, D - x0          # distance from the outer surface
            rects += [Rect.of(m, o0, o0, L, o1), Rect.of(m, o0, o0, o1, L)]
        if not inner_insulation:
            b = [Boundary("in_a", (D, D), (L, D), THETA_I, rsi),
                 Boundary("in_b", (D, D), (D, L), THETA_I, rsi)]
        else:
            e = D + wi
            rects += [Rect.of(mi, D, D, e, D + di, name="Innendämmung"),
                      Rect.of(mi, D, D + di, D + di, e, name="Innendämmung")]
            b = [Boundary("in_a", (e, D), (L, D), THETA_I, rsi),
                 Boundary("in_b", (D, e), (D, L), THETA_I, rsi),
                 Boundary("ins_a", (D + di, D + di), (e, D + di), THETA_I, rsi),
                 Boundary("ins_b", (D + di, D + di), (D + di, e), THETA_I, rsi),
                 Boundary("end_a", (e, D), (e, D + di), THETA_I, rsi),
                 Boundary("end_b", (D, e), (D + di, e), THETA_I, rsi)]
        b += [Boundary("out_a", (0, 0), (L, 0), THETA_E, RSE),
              Boundary("out_b", (0, 0), (0, L), THETA_E, RSE)]
        return Geometry(rects, b, name or "Außenecke")

    U = wall.U
    inside = ["in_a", "in_b"]
    refine = [(D, D, 0.002)]
    if inner_insulation:
        inside += ["ins_a", "ins_b", "end_a", "end_b"]
        refine += [(D + di, D + di, 0.002), (D + wi, D, 0.002), (D, D + wi, 0.002)]
    return _analyse(name or "Außenecke", build, inside, inside,
                    [("Wand a", U, L), ("Wand b", U, L)], h, refine)


def slab_edge(wall, slab=None, thickness=0.18, edge_insulation=None, L=1.2, depth=1.5,
              h=0.01, name=None):
    """Floor slab resting on the outside wall between two heated storeys.

    Parameters
    ----------
    wall : Assembly
        Outside wall, homogeneous layers from inside to outside.
    slab : Material
        Slab material (default: reinforced concrete from the database).
    thickness : float
        Slab thickness, m.
    edge_insulation : (Material, d), optional
        Insulation strip in front of the slab edge inside the structural
        layer (typical in new masonry: 6 to 10 cm).
    L : float
        Wall height modelled above and below the slab centre, m.
    depth : float
        Slab depth into the building that is modelled, m.
    """
    from .materials import default_db
    slab = slab or default_db()["stahlbeton"]
    layers = _layers(wall)
    D = layers[-1][2]
    k = _structural(wall)
    x_end = layers[k][2]
    t = thickness / 2

    def build(rsi):
        rects = [Rect.of(m, x0, -L, x1, L) for m, x0, x1 in layers]
        xs = x_end
        if edge_insulation:
            mi, di = edge_insulation
            xs = x_end - di
            rects.append(Rect.of(mi, xs, -t, x_end, t))
        rects.append(Rect.of(slab, -depth, -t, xs, t, name="Decke"))
        b = [Boundary("wall_above", (0, t), (0, L), THETA_I, rsi),
             Boundary("wall_below", (0, -L), (0, -t), THETA_I, rsi),
             Boundary("floor_top", (-depth, t), (0, t), THETA_I, rsi),
             Boundary("floor_bottom", (-depth, -t), (0, -t), THETA_I, rsi),
             Boundary("out", (D, -L), (D, L), THETA_E, RSE)]
        return Geometry(rects, b, name or "Deckenauflager")

    inside = ["wall_above", "wall_below", "floor_top", "floor_bottom"]
    return _analyse(name or "Deckenauflager", build, inside, inside,
                    [("Wand (Außenmaß)", wall.U, 2*L)], h, [(0, t, 0.002), (0, -t, 0.002)])


def balcony_slab(wall, slab=None, thickness=0.18, cantilever=1.5, thermal_break=None,
                 L=1.2, depth=1.5, h=0.01, name=None):
    """Balcony slab running through the outside wall and cantilevering outside.

    Parameters
    ----------
    thermal_break : float, optional
        Equivalent thermal conductivity in W/(m K) of a thermal break element
        that replaces the slab over the thickness of the wall's insulation
        layers (manufacturers give lambda_eq of roughly 0.1 to 0.3).
    """
    from .materials import default_db
    slab = slab or default_db()["stahlbeton"]
    layers = _layers(wall)
    D = layers[-1][2]
    t = thickness / 2
    ins = [(x0, x1) for m, x0, x1 in layers if m.category == "Dämmstoffe"]
    if thermal_break is not None and not ins:
        raise ValueError("a thermal break needs an insulation layer in the wall")

    def build(rsi):
        rects = [Rect.of(m, x0, -L, x1, L) for m, x0, x1 in layers]
        rects.append(Rect.of(slab, -depth, -t, D + cantilever, t, name="Decke/Balkon"))
        if thermal_break is not None:
            x0, x1 = min(a for a, _ in ins), max(b for _, b in ins)
            rects.append(Rect(x0, -t, x1, t, "Wärmedämmelement", thermal_break, 50.0, "#8E5BA8"))
        b = [Boundary("wall_above", (0, t), (0, L), THETA_I, rsi),
             Boundary("wall_below", (0, -L), (0, -t), THETA_I, rsi),
             Boundary("floor_top", (-depth, t), (0, t), THETA_I, rsi),
             Boundary("floor_bottom", (-depth, -t), (0, -t), THETA_I, rsi),
             Boundary("out_above", (D, t), (D, L), THETA_E, RSE),
             Boundary("out_below", (D, -L), (D, -t), THETA_E, RSE),
             Boundary("balcony_top", (D, t), (D + cantilever, t), THETA_E, RSE),
             Boundary("balcony_bottom", (D, -t), (D + cantilever, -t), THETA_E, RSE),
             Boundary("balcony_end", (D + cantilever, -t), (D + cantilever, t), THETA_E, RSE)]
        return Geometry(rects, b, name or "Balkonplatte")

    inside = ["wall_above", "wall_below", "floor_top", "floor_bottom"]
    return _analyse(name or "Balkonplatte", build, inside, inside,
                    [("Wand (Außenmaß)", wall.U, 2*L)], h, [(0, t, 0.002), (0, -t, 0.002)])


def window_reveal(wall, position=None, U_f=1.3, U_g=0.7, frame_depth=0.08, frame_width=0.10,
                  glass_length=0.30, reveal_insulation=None, L=1.0, h=0.005, name=None):
    """Plan section of a window reveal (installation psi, DIN EN ISO 10077-2 style).

    Parameters
    ----------
    wall : Assembly
    position : float, optional
        Depth of the frame's inner face, m from the inner wall surface.
        Default: in the middle of the structural layer. Placing the frame in
        the insulation plane (position near the outer face of the masonry)
        is the classic remedy.
    U_f, U_g : float
        U-values of frame and glazing, W/(m^2 K).
    frame_depth, frame_width : float
        Frame depth (along x) and visible width (along y), m.
    glass_length : float
        Length of glazing modelled, m (cut adiabatically).
    reveal_insulation : (Material, d), optional
        Insulation of the outer reveal of thickness d (< frame_width),
        covering the reveal from the frame to the outer surface.
    """
    layers = _layers(wall)
    D = layers[-1][2]
    k = _structural(wall)
    if position is None:
        position = 0.5*(layers[k][1] + layers[k][2]) - frame_depth/2
    xf, df, bf = position, frame_depth, frame_width
    if not (0 < xf and xf + df < D):
        raise ValueError("frame must lie within the wall depth")
    tg = 0.03
    xg0 = xf + df/2 - tg/2
    xg1 = xg0 + tg
    lam_f = df/(1/U_f - RSI_HEAT - RSE)
    lam_g = tg/(1/U_g - RSI_HEAT - RSE)
    dri = 0.0
    if reveal_insulation:
        mri, dri = reveal_insulation
        if dri >= bf:
            raise ValueError("reveal insulation must be thinner than the frame width")

    def build(rsi):
        rects = [Rect.of(m, x0, -L, x1, 0.0) for m, x0, x1 in layers]
        rects.append(Rect(xf, 0.0, xf + df, bf, "Rahmen", lam_f, 1e4, "#F2F2F2"))
        rects.append(Rect(xg0, bf, xg1, bf + glass_length, "Verglasung", lam_g, 1e6, "#BFD8E6"))
        if dri:
            rects.append(Rect.of(mri, xf + df, 0.0, D, dri, name="Laibungsdämmung"))
        b = [Boundary("in_wall", (0, -L), (0, 0), THETA_I, rsi),
             Boundary("in_reveal", (0, 0), (xf, 0), THETA_I, rsi),
             Boundary("in_frame", (xf, 0), (xf, bf), THETA_I, rsi),
             Boundary("in_frame2", (xf, bf), (xg0, bf), THETA_I, rsi),
             Boundary("in_glass", (xg0, bf), (xg0, bf + glass_length), THETA_I, rsi),
             Boundary("out_wall", (D, -L), (D, dri), THETA_E, RSE),
             Boundary("out_reveal", (xf + df, dri), (D, dri), THETA_E, RSE),
             Boundary("out_frame", (xf + df, dri), (xf + df, bf), THETA_E, RSE),
             Boundary("out_frame2", (xg1, bf), (xf + df, bf), THETA_E, RSE),
             Boundary("out_glass", (xg1, bf), (xg1, bf + glass_length), THETA_E, RSE)]
        return Geometry(rects, b, name or "Fensterlaibung")

    inside = ["in_wall", "in_reveal", "in_frame", "in_frame2", "in_glass"]
    mould = ["in_wall", "in_reveal", "in_frame"]
    plain = [("Wand bis Laibung", wall.U, L), ("Rahmen", U_f, bf), ("Verglasung", U_g, glass_length)]
    return _analyse(name or "Fensterlaibung", build, inside, mould, plain, h,
                    [(0, 0, 0.002), (xf, 0, 0.002)])


def delta_u_wb(details, area):
    """Thermal bridge surcharge Delta U_WB = sum(psi l)/A in W/(m^2 K).

    Parameters
    ----------
    details : iterable of (psi, length)
    area : float
        Envelope area in external dimensions, m^2.
    """
    return float(sum(p*l for p, l in details)/area)
