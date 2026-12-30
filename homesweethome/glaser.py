"""Interstitial condensation by the Glaser method (DIN 4108-3, DIN EN ISO 13788).

The Glaser method is a steady balance of water vapour diffusion. Plotted over
the equivalent air layer thickness s_d (the diffusion resistance, in metres of
still air), the vapour pressure in a layer without condensation is a straight
line from the inside pressure p_i to the outside pressure p_e. It may nowhere
exceed the saturation pressure p_sat(theta(x)). Where the straight line would
cross the saturation curve, the real pressure is the *taut string* from p_i to
p_e that stays below the curve: the lower convex hull of the saturation curve
and the two end points. Where the string touches the curve, water condenses
at the rate

    g_c = delta_0 * (dp/ds_d before the zone - dp/ds_d after the zone)

with the permeability of still air delta_0. The climate of DIN 4108-3:2018 is
used by default: a condensation period of 90 days (inside 20 degC/50 %,
outside -5 degC/80 %) and an evaporation period of 90 days (1200 Pa on both
sides, 1700 Pa in the condensation zone of walls, 2000 Pa of roofs).

The diffusion resistance number mu of most materials lies in a range, from the
moist (low) to the dry value (high). DIN 4108-3 asks for the values that are
less favourable in the condensation period, and keeps them for the evaporation
period: the low mu on the warm side of the condensation, where the vapour comes
from, the high mu on its cold side. This is the default (``mu="unfavourable"``);
the plane that divides the layers is the one with the most condensate.

Wood has a limit of its own: the condensate may raise its moisture content by at
most 5 % by mass, that of wood-based panels by 3 % (`wood_moisture`). A light
panel therefore fails with far less water than the 1 kg/m^2 allowed otherwise.

In hot, humid weather the vapour moves inwards and can condense on the outer
side of a vapour barrier (**reverse diffusion**, `reverse_diffusion`).

DIN 4108-3:2018-10, 5.2.1, does not allow the method for unheated, cooled or very
damp rooms, components in the ground or towards cellars, green and gravel roofs,
interior insulation above 1.0 m^2 K/W on single-leaf walls of capillary active
masonry, and unventilated timber roofs with sheet metal or a waterproofing on
the boarding. Those need a transient simulation.

Limits of the method: it ignores capillary transport, sorption, the heat and
moisture stored in the layers, rain, solar radiation and convection through
leaks. It is a screening test for components it is meant for (DIN 4108-3
lists the components that need no proof at all), and it is too pessimistic
for capillary active interior insulation and too optimistic for others.
Transient hygrothermal simulation (DIN EN 15026, WUFI and the like) is the
tool beyond it.

Examples
--------
>>> from homesweethome.materials import default_db
>>> from homesweethome.assembly import Assembly, Layer
>>> from homesweethome.glaser import glaser
>>> db = default_db()
>>> wall = Assembly([Layer(db["gipskarton"], 0.0125), Layer(db["mineralwolle_035"], 0.12),
...                  Layer(db["osb"], 0.015)], name="ohne Dampfbremse")
>>> result = glaser(wall)
>>> result.condensation
True
"""

from dataclasses import dataclass, field, replace

import numpy as np

from .constants import (DAY, DELTA_AIR, DRYING_RESERVE_MIN, GLASER_MAX_CONDENSATE, GLASER_NORMS, GLASER_MAX_CONDENSATE_NONCAPILLARY,
                        INTERIOR_INSULATION_NO_PROOF, LINING_MAX_R_SHARE, MOULD_PHI_CRIT, NONCAPILLARY,
                        R_SE_MOISTURE, R_SI_MOISTURE, REVERSE_DIFFUSION_CLIMATE, SD_AIR, SD_MIN_OUTER, SD_RETARDING, SD_SUMMER,
                        SOLID_WOOD, WOOD_MOISTURE_RISE_MAX)
from .moisture import saturation_pressure, vapour_pressure


@dataclass
class CondensationZone:
    """A plane or region in which water condenses.

    Attributes
    ----------
    sd_in, sd_out : float
        Positions of the inner and outer edge of the zone, in s_d (m) from the
        inner surface. Equal for a condensation plane.
    x_in, x_out : float
        The same edges in geometric position (m from the inner surface).
    rate : float
        Condensation rate in kg/(m^2 s) during the condensation period.
    mass : float
        Condensate in kg/m^2 at the end of the condensation period.
    evaporation : float
        Water that can evaporate in the evaporation period, kg/m^2.
    layers : list of int
        Indices of the layers the zone touches.
    drying_seconds : float
        Time in the evaporation climate until the condensate is gone (may
        exceed the period; inf if it never dries).
    """

    sd_in: float
    sd_out: float
    x_in: float
    x_out: float
    rate: float
    mass: float
    evaporation: float = 0.0
    layers: list = field(default_factory=list)
    drying_seconds: float = np.inf

    @property
    def dries_out(self):
        """True if the evaporation period removes all condensate."""
        return self.evaporation >= self.mass*(1.0 - 1e-9)


@dataclass
class GlaserResult:
    """Result of the Glaser method for one homogeneous assembly.

    Attributes
    ----------
    x, sd : ndarray
        Geometric position (m) and cumulative s_d (m) of the sample points,
        from the inner surface to the outer surface.
    theta : ndarray
        Temperatures in degC at these points (with the moisture surface
        resistances).
    p_sat : ndarray
        Saturation vapour pressure in Pa.
    p : ndarray
        Vapour pressure in Pa (the taut string).
    zones : list of CondensationZone
    p_i, p_e : float
        Vapour pressures inside and outside, Pa.
    sd_layers : ndarray
        s_d of each layer, m.
    x_bounds : ndarray
        Positions of the layer boundaries, m.
    kind : str
        "wall" or "roof".
    norm : str
        Edition of DIN 4108-3 whose climate was used.
    p_zone : float
        Saturation pressure in a condensation zone during evaporation, Pa.
    evaporation_climate : dict
        Vapour pressures p_i, p_e (Pa) and days of the evaporation period.
    delta_air : float
        Vapour permeability of still air, kg/(m s Pa).
    wood : list of dict
        Rise of the moisture content of wood next to condensate, see
        `wood_moisture`.
    mu : tuple of str
        "min", "mean" or "max" for each layer: the mu used.
    """

    x: np.ndarray
    sd: np.ndarray
    theta: np.ndarray
    p_sat: np.ndarray
    p: np.ndarray
    zones: list
    p_i: float
    p_e: float
    sd_layers: np.ndarray
    x_bounds: np.ndarray = None
    kind: str = "wall"
    norm: str = "2018"
    p_zone: float = None
    evaporation_climate: dict = None
    delta_air: float = DELTA_AIR
    wood: list = field(default_factory=list)
    mu: tuple = ()
    noncapillary: bool = False

    @property
    def phi(self):
        """Relative humidity p/p_sat through the assembly (1 in a condensation zone)."""
        return np.minimum(self.p/self.p_sat, 1.0)

    def evaporation_potential(self, sd_plane):
        """Water that could evaporate from a wet plane at s_d = sd_plane, kg/m^2.

        The plane is held at the zone saturation pressure p_zone for the
        evaporation period and dries to both sides:
        delta_0*((p_zone - p_i)/s_d,i + (p_zone - p_e)/s_d,e)*t.
        """
        ev = self.evaporation_climate
        sd_in, sd_out = sd_plane, self.sd_total - sd_plane
        g = 0.0
        if sd_in > 0:
            g += self.delta_air*(self.p_zone - ev["p_i"])/sd_in
        if sd_out > 0:
            g += self.delta_air*(self.p_zone - ev["p_e"])/sd_out
        return max(g, 0.0)*ev["days"]*DAY

    @property
    def condensation(self):
        """True if water condenses anywhere."""
        return bool(self.zones)

    @property
    def mass(self):
        """Total condensate in kg/m^2 after the condensation period."""
        return sum(z.mass for z in self.zones)

    @property
    def evaporation(self):
        """Total water that can evaporate in the evaporation period, kg/m^2 (`_evaporate`)."""
        return sum(z.evaporation for z in self.zones)

    @property
    def drying_days(self):
        """Days of the evaporation climate until all condensate is gone.

        The slowest zone counts. May exceed the evaporation period (the
        component stays wet); 0 without condensate, inf if nothing can
        evaporate.
        """
        return max((z.drying_seconds/DAY for z in self.zones), default=0.0)

    @property
    def sd_total(self):
        """Total s_d of the assembly in m."""
        return float(self.sd_layers.sum())

    def check(self, max_condensate=None, noncapillary=None):
        """Verdict of DIN 4108-3 (condensate mass, wood moisture, drying), as a dict.

        Parameters
        ----------
        max_condensate : float, optional
            Admissible condensate in kg/m^2; by default 1.0, or 0.5 if a zone
            borders a layer that does not take up water capillarily
            (DIN 4108-3:2018-10, 5.2.2).
        noncapillary : bool, optional
            Whether there is such a layer. Default: from the materials
            (`takes_up_water`).
        """
        noncapillary = self.noncapillary if noncapillary is None else noncapillary
        if max_condensate is None:
            max_condensate = (GLASER_MAX_CONDENSATE_NONCAPILLARY if noncapillary
                              else GLASER_MAX_CONDENSATE)
        mass_ok = self.mass <= max_condensate
        dries = all(z.dries_out for z in self.zones)
        wood_ok = all(w["passed"] for w in self.wood)
        return {
            "condensation": self.condensation,
            "mass": self.mass,
            "max_condensate": max_condensate,
            "mass_ok": mass_ok,
            "evaporation": self.evaporation,
            "dries_out": dries,
            "drying_days": self.drying_days,
            "wood_ok": wood_ok,
            "passed": mass_ok and dries and wood_ok,
        }

    def summary(self):
        """Short German text verdict."""
        if not self.condensation:
            return f"Kein Tauwasser in der Tauperiode (s_d gesamt {self.sd_total:.2f} m)."
        c = self.check()
        verdict = "erfüllt" if c["passed"] else "NICHT erfüllt"
        lines = [f"Tauwasser: {1000*c['mass']:.0f} g/m² (zulässig {1000*c['max_condensate']:.0f} g/m²),"
                 f" Verdunstung: {1000*c['evaporation']:.0f} g/m²  ->  DIN 4108-3 {verdict}."]
        for z in self.zones:
            where = (f"bei x = {1000*z.x_in:.0f} mm" if z.x_out - z.x_in < 1e-6
                     else f"zwischen x = {1000*z.x_in:.0f} und {1000*z.x_out:.0f} mm")
            lines.append(f"  Tauwasserzone {where}: {1000*z.mass:.0f} g/m²")
        for w in self.wood:
            rise = f"{100*w['rise']:.1f}".replace(".", ",")
            lines.append(f"  Holzfeuchte {w['name']}: +{rise} Masse-% (zulässig {100*w['limit']:.0f})")
        return "\n".join(lines)


def _lower_hull(xs, ys):
    """Indices of the lower convex hull of points sorted by x (monotone chain)."""
    hull = []
    for k in range(len(xs)):
        while len(hull) >= 2:
            i, j = hull[-2], hull[-1]
            cross = (xs[j] - xs[i])*(ys[k] - ys[i]) - (ys[j] - ys[i])*(xs[k] - xs[i])
            if cross <= 0:
                hull.pop()
            else:
                break
        hull.append(k)
    return hull


def _sample(assembly, theta_i, theta_e, rsi, rse, n_sub, mu, sd_min_outer=0.0):
    """Sample points through the assembly: x, s_d, theta, layer index."""
    layers = assembly.layers
    R = assembly.layer_resistances()
    sd_layers = np.array([layer.sd(mu=m) for layer, m in zip(layers, mu, strict=True)])
    for k, layer in enumerate(layers):
        if layer.is_air:
            sd_layers[k] = SD_AIR
    insulation = [k for k, layer in enumerate(layers) if layer.parts[0][0].category == "Dämmstoffe"]
    for k in range(min(max(insulation, default=len(layers)) + 1, len(layers) - 1), len(layers)):
        if layers[k].parts[0][0].category != "Luft":
            sd_layers[k] = max(sd_layers[k], sd_min_outer)
    R_T = rsi + R.sum() + rse
    q = (theta_i - theta_e)/R_T
    xs, sds, thetas, idx = [0.0], [0.0], [theta_i - q*rsi], [0]
    x0, sd0, r0 = 0.0, 0.0, rsi
    for k, layer in enumerate(layers):
        t = np.linspace(0, 1, n_sub + 1)[1:]
        xs.extend(x0 + t*layer.d)
        sds.extend(sd0 + t*sd_layers[k])
        thetas.extend(theta_i - q*(r0 + t*R[k]))
        idx.extend([k]*n_sub)
        x0 += layer.d
        sd0 += sd_layers[k]
        r0 += R[k]
    return np.array(xs), np.array(sds), np.array(thetas), np.array(idx), sd_layers


def is_wood(material):
    """True for solid wood and wood-based panels (not for wood fibre insulation)."""
    return material.category == "Holz und Holzwerkstoffe"


def takes_up_water(material):
    """True if a material takes up liquid water capillarily, W_w >= 0.1 kg/(m^2 h^0.5).

    DIN 4108-3:2018-10, 5.2.2, names metals, foils and most insulation of plastic
    foam or mineral wool as materials that do not. Told from the category and
    the key (`homesweethome.constants.NONCAPILLARY`).
    """
    return not (material.category in NONCAPILLARY["categories"] or material.key.startswith(NONCAPILLARY["keys"]))


def _touched(assembly, zone, eps=1e-9):
    """Layers in or next to a condensation zone."""
    b = assembly.boundaries()
    return [layer for k, layer in enumerate(assembly.layers) if zone.x_out >= b[k] - eps and zone.x_in <= b[k + 1] + eps]


def _evaporate(zones, sd_total, p_zone, evaporation, delta_air):
    """Fill in evaporation and drying time of the zones (DIN 4108-3:2018-10, A.2.6).

    All zones are at the same saturation pressure, so no vapour flows between
    them: the innermost dries to the room, the outermost to the outside. Once a
    zone is dry, its neighbour takes over its side. The last zone dries to both
    sides, and what it could give off until the end of the period counts too.
    """
    end, t, wet = evaporation["days"]*DAY, 0.0, list(zones)
    left = {id(z): z.mass for z in zones}
    while wet:
        g = {id(z): 0.0 for z in wet}
        if wet[0].sd_in > 0:
            g[id(wet[0])] += max(delta_air*(p_zone - evaporation["p_i"])/wet[0].sd_in, 0.0)
        if sd_total > wet[-1].sd_out:
            g[id(wet[-1])] += max(delta_air*(p_zone - evaporation["p_e"])/(sd_total - wet[-1].sd_out), 0.0)
        times = [left[id(z)]/g[id(z)] if g[id(z)] > 0 else np.inf for z in wet]
        dt = min(times)
        inside = max(min(t + dt, end) - t, 0.0)
        for z in wet:
            z.evaporation += float(g[id(z)]*(max(end - t, 0.0) if len(wet) == 1 else inside))
            left[id(z)] -= g[id(z)]*dt if np.isfinite(dt) else 0.0
        if not np.isfinite(dt):
            break
        t += dt
        for z, time in zip(list(wet), times, strict=True):
            if time <= dt*(1.0 + 1e-12):
                z.drying_seconds = float(t)
                wet.remove(z)


def wood_moisture(assembly, zones):
    """Rise of the moisture content of wooden layers by the condensate.

    DIN 4108-3 limits the rise of the mass fraction u = m_water/m_wood to 5 %
    for solid wood and 3 % for wood-based panels:

        delta_u = m_c/(rho d)

    with the mass m_c of the condensate next to or in the layer, its density
    rho and its thickness d. All the water of a zone is counted for each
    wooden layer it touches, spread over the whole thickness. That is on the
    safe side for the share of the insulation, but in a thick board the
    outermost millimetres become wetter than the mean.

    Parameters
    ----------
    assembly : Assembly
        A homogeneous assembly.
    zones : list of CondensationZone

    Returns
    -------
    list of dict
        One entry per wooden layer that touches condensate: layer (index),
        name, rise and limit (mass fractions), passed.
    """
    bounds, out, eps = assembly.boundaries(), [], 1e-9
    for k, layer in enumerate(assembly.layers):
        material = layer.parts[0][0]
        if not is_wood(material):
            continue
        water = sum(z.mass for z in zones if z.x_out >= bounds[k] - eps and z.x_in <= bounds[k + 1] + eps)
        if water <= 0:
            continue
        rise = water/(material.rho*layer.d)
        limit = WOOD_MOISTURE_RISE_MAX["solid" if material.key in SOLID_WOOD else "panel"]
        out.append({"layer": k, "name": layer.name or material.name, "rise": float(rise), "limit": limit,
                    "passed": bool(rise <= limit)})
    return out


def reverse_diffusion(assembly, climate=None, sd_summer=None, **kwargs):
    """Condensation from outside on a hot, humid day (Umkehrdiffusion).

    When the sun heats damp outer layers, their vapour pressure exceeds that
    of the room and the vapour moves inwards. A tight membrane behind the
    lining stops it, and water condenses on its outer side. Same steady
    balance as `glaser`, but with the climate of a hot day and with the summer
    s_d of moisture-variable membranes.

    Parameters
    ----------
    assembly : Assembly
        A homogeneous assembly or one section.
    climate : dict, optional
        Entries that override `constants.REVERSE_DIFFUSION_CLIMATE` (theta_i,
        phi_i, theta_e, phi_e, days).
    sd_summer : dict, optional
        s_d in m in humid conditions by material key; default
        `constants.SD_SUMMER`.
    kwargs
        Passed to `glaser` (mu, n_sub, ...). The default here is ``mu="mean"``: the
        climate is an assumption on the safe side already, not that of a norm.

    Returns
    -------
    GlaserResult
        `mass` is the condensate of one hot day in kg/m^2. Its evaporation
        and verdict mean nothing here.

    Notes
    -----
    There is no norm limit for this case. The steady balance overestimates
    the water: it leaves out the hours the layers need to warm up and the
    drying at night. Use it to compare vapour retarders.

    Examples
    --------
    >>> from homesweethome.materials import default_db
    >>> from homesweethome.assembly import Assembly, Layer
    >>> db = default_db()
    >>> def roof(foil):
    ...     return Assembly([Layer(db["gipskarton"], 0.0125), Layer(db[foil], 0.0002),
    ...                      Layer(db["mineralwolle_035"], 0.2), Layer(db["holzfaser_udp"], 0.035)])
    >>> reverse_diffusion(roof("pe_folie")).condensation, reverse_diffusion(roof("dampfbremse_var")).condensation
    (True, False)
    """
    sd_summer = SD_SUMMER if sd_summer is None else sd_summer
    layers = []
    for layer in assembly.layers:
        m = layer.parts[0][0]
        if m.key in sd_summer:
            layer = replace(layer, material=replace(m, sd=sd_summer[m.key]), parts=None)
        layers.append(layer)
    return glaser(assembly._like(layers), climate={**REVERSE_DIFFUSION_CLIMATE, **(climate or {})}, **{"mu": "mean", **kwargs})


def _divided(n, k, inwards=False):
    """Less favourable end of the mu range of n layers for condensation at boundary k."""
    warm, cold = ("max", "min") if inwards else ("min", "max")
    return (warm,)*k + (cold,)*(n - k)


def _unfavourable(assembly, inwards, solve):
    """The Glaser result with the least favourable mu of each layer.

    All positions of the plane between low and high mu are tried. The one with
    the most condensate counts; without condensate the one whose plane comes
    closest to saturation.
    """
    n, best = len(assembly.layers), None
    for k in range(n + 1):
        res = solve(_divided(n, k, inwards))
        at = np.isclose(res.x, res.x_bounds[k])
        rank = (res.mass, float(np.max(res.p[at]/res.p_sat[at])) if 0 < k < n else 0.0)
        if best is None or rank > best[0]:
            best = rank, res
    return best[1]


def glaser(assembly, climate=None, evaporation=None, kind="wall", mu="unfavourable",
           rsi=R_SI_MOISTURE, rse=R_SE_MOISTURE, n_sub=40, delta_air=DELTA_AIR, norm="2018",
           sd_min_outer=SD_MIN_OUTER):
    """Glaser method for a homogeneous assembly.

    Parameters
    ----------
    assembly : Assembly
        A homogeneous assembly; for rafters and bays pass each section
        (``assembly.section(i)``) separately.
    climate : dict, optional
        Condensation period with keys theta_i, phi_i, theta_e, phi_e, days.
        Entries override those of `norm`.
    evaporation : dict, optional
        Evaporation period with keys p_i, p_e, p_sat_zone (number or dict
        by kind), days. Entries override those of `norm`.
    kind : {"wall", "roof"}
        Selects the saturation pressure in the zone during evaporation. Take
        "wall" also for roofs that are mostly shaded or very light (solar
        absorptance below 0.6; DIN 4108-3:2018-10, 5.2.1).
    mu : {"unfavourable", "mean", "min", "max"} or sequence of str
        Which value of the mu range to use. "unfavourable" as DIN 4108-3 asks: the
        low value on the warm side of the condensation, the high one on its cold
        side. One name for all layers, or one of the others for each layer.
    rsi, rse : float
        Surface resistances for the temperature profile, m^2 K/W.
    n_sub : int
        Sample points per layer (the saturation curve is not straight in s_d).
    delta_air : float
        Vapour permeability of still air, kg/(m s Pa).
    norm : {"2018", "2001"}
        Edition of DIN 4108-3 for the default climates (see
        `homesweethome.constants.GLASER_NORMS`).
    sd_min_outer : float
        Least s_d in m of the outermost layer and of layers outside the
        insulation; smaller values cannot be measured well enough
        (DIN 4108-3:2018-10, A.2.3).

    Returns
    -------
    GlaserResult
    """
    if norm not in GLASER_NORMS:
        raise ValueError(f"unknown norm {norm!r}; choose from {sorted(GLASER_NORMS)}")
    base_cond, base_evap = GLASER_NORMS[norm]
    if not assembly.homogeneous:
        raise ValueError("inhomogeneous assembly: call glaser() for each assembly.section(i)")
    n = len(assembly.layers)
    if isinstance(mu, str):
        if mu == "unfavourable":
            c = {**base_cond, **(climate or {})}
            inwards = vapour_pressure(c["theta_e"], c["phi_e"]) > vapour_pressure(c["theta_i"], c["phi_i"])
            return _unfavourable(assembly, inwards, lambda choice: glaser(
                assembly, climate, evaporation, kind, choice, rsi, rse, n_sub, delta_air, norm, sd_min_outer))
        mu = (mu,)*n
    if len(mu) != n:
        raise ValueError("mu needs one name for each layer")
    climate = {**base_cond, **(climate or {})}
    evaporation = {**base_evap, **(evaporation or {})}
    p_i = vapour_pressure(climate["theta_i"], climate["phi_i"])
    p_e = vapour_pressure(climate["theta_e"], climate["phi_e"])

    x, sd, theta, idx, sd_layers = _sample(assembly, climate["theta_i"], climate["theta_e"],
                                           rsi, rse, n_sub, mu, sd_min_outer)
    p_sat = saturation_pressure(theta)
    # Points on the s_d axis with the end pressures; layers with s_d = 0
    # collapse onto one abscissa, where the lowest saturation pressure counts.
    ys = p_sat.copy()
    ys[0], ys[-1] = min(p_i, p_sat[0]), min(p_e, p_sat[-1])
    order = np.lexsort((ys, sd))
    hull = [int(order[k]) for k in _lower_hull(sd[order], ys[order])]
    p = np.interp(sd, sd[hull], ys[hull])

    # Condensation zones: interior hull vertices, grouped into runs of
    # neighbouring sample points (or points at the same s_d).
    contact = list(hull[1:-1])
    zones = []
    seconds = climate["days"]*DAY
    p_zone = evaporation["p_sat_zone"]
    if isinstance(p_zone, dict):
        if kind not in p_zone:
            raise ValueError(f"DIN 4108-3:{norm} climate has no evaporation rule for kind={kind!r}")
        p_zone = p_zone[kind]
    hull_pos = {k: n for n, k in enumerate(hull)}
    runs = []
    for k in contact:
        if runs and (k - runs[-1][-1] == 1 or np.isclose(sd[k], sd[runs[-1][-1]])):
            runs[-1].append(k)
        else:
            runs.append([k])
    for run in runs:
        a, b = run[0], run[-1]
        prev_k = hull[hull_pos[a] - 1]
        next_k = hull[hull_pos[b] + 1]
        slope_in = (ys[a] - ys[prev_k])/(sd[a] - sd[prev_k]) if sd[a] > sd[prev_k] else np.inf
        slope_out = (ys[next_k] - ys[b])/(sd[next_k] - sd[b]) if sd[next_k] > sd[b] else -np.inf
        # flux density g = -delta_air*dp/dsd (positive outwards);
        # condensation rate = flux into the zone - flux out of it
        g_in = -delta_air*slope_in
        g_out = -delta_air*slope_out
        rate = g_in - g_out
        if rate <= 0:
            continue
        sd_i, sd_o = sd[a], sd[b]
        zones.append(CondensationZone(
            sd_in=float(sd_i), sd_out=float(sd_o), x_in=float(x[a]), x_out=float(x[b]),
            rate=float(rate), mass=float(rate*seconds),
            layers=sorted(set(int(i) for i in idx[a:b + 1])),
        ))
    _evaporate(zones, float(sd[-1]), p_zone, evaporation, delta_air)
    noncapillary = any(not takes_up_water(layer.parts[0][0]) for z in zones for layer in _touched(assembly, z))
    return GlaserResult(x=x, sd=sd, theta=theta, p_sat=p_sat, p=p, zones=zones,
                        p_i=float(p_i), p_e=float(p_e), sd_layers=sd_layers,
                        x_bounds=assembly.boundaries(), kind=kind, norm=norm,
                        p_zone=float(p_zone), delta_air=delta_air, wood=wood_moisture(assembly, zones), mu=tuple(mu),
                        noncapillary=noncapillary,
                        evaporation_climate={k: evaporation[k] for k in ("p_i", "p_e", "days")})


def mould_check(assembly, theta_i=20.0, phi_i=0.5, theta_e=-5.0, rsi=R_SI_MOISTURE,
                section=None):
    """Surface temperature and temperature factor against mould (DIN 4108-2).

    Returns a dict with the inner surface temperature theta_si, the
    temperature factor f_Rsi, the minimum surface temperature for 80 %
    surface humidity and whether f_Rsi >= 0.70 and theta_si is above it.
    For an inhomogeneous assembly give the section (1D, no lateral flow).
    """
    from .moisture import mould_surface_temperature
    from .constants import F_RSI_MIN
    profile = assembly.temperature_profile(theta_i, theta_e, rsi=rsi, section=section)
    theta_min = float(mould_surface_temperature(theta_i, phi_i))
    return {
        "theta_si": profile.theta_si,
        "f_rsi": profile.f_rsi,
        "theta_si_min": theta_min,
        "f_rsi_min": F_RSI_MIN,
        "passed": profile.f_rsi >= F_RSI_MIN and profile.theta_si >= theta_min,
    }


def lining_check(assembly, theta_i=20.0, phi_i=0.5, theta_e=-5.0):
    """Is the inner lining (plasterboard on battens) harmless for moisture?

    Insulated battens on the room side of a vapour barrier cool the barrier,
    and an air space behind plasterboard on a cold wall lets room air reach
    a cold surface. Both come down to one question: how humid does room air
    get at that plane? The check takes the section with the largest area
    share, its steady temperature with the moisture surface resistances, and
    the vapour pressure of the room.

    The plane is the room side of the first vapour retarding membrane
    (s_d >= 0.5 m) that has insulation outside it; without one, the cold side
    of the first still air space of at most 10 cm.

    Returns
    -------
    dict or None
        None if there is neither a barrier behind a lining nor such an air
        space. Otherwise plane ("barrier" or "cavity"), x (m from the inner
        surface), theta (degC), phi (room air at this temperature, may exceed
        1), R_share (part of R_T on the room side of the plane, with the
        surface resistances of the U-value), R_share_max (0.20 for a barrier,
        the rule of DIN 4108-3 for roofs without proof; None for a cavity)
        and passed (phi <= 0.8, the mould limit).

    Notes
    -----
    The battens themselves and air that flows around the lining are not
    covered. The rule for the share and the humidity are two separate
    criteria; `passed` uses the humidity.
    """
    sections = assembly.sections()
    hom = max(sections, key=lambda s: s[0])[2]
    layers, R = hom.layers, hom.layer_resistances()
    plane = kind = None
    for k, layer in enumerate(layers):
        if layer.parts[0][0].sd is not None and layer.sd() >= SD_RETARDING and R[k + 1:].sum() >= 0.5:
            plane, kind = k, "barrier"
            break
    if plane is None:
        for k, layer in enumerate(layers[:-1]):
            if layer.is_air and layer.d <= 0.10 and k > 0:
                plane, kind = k + 1, "cavity"
                break
    if not plane:
        return None
    prof = hom.temperature_profile(theta_i, theta_e, rsi=R_SI_MOISTURE,
                                   rse=0.0 if hom.outside == "ground" else R_SE_MOISTURE)
    theta = float(prof.theta[plane])
    phi = float(vapour_pressure(theta_i, phi_i)/saturation_pressure(theta))
    return {"plane": kind, "x": float(prof.x[plane]), "theta": theta, "phi": phi,
            "R_share": float((hom.R_si + R[:plane].sum())/hom.R_T),
            "R_share_max": LINING_MAX_R_SHARE if kind == "barrier" else None,
            "passed": bool(phi <= MOULD_PHI_CRIT)}


def drying_reserve(assembly, kind="roof", plane=None, minimum=None, **kwargs):
    """Drying reserve of a timber component in the sense of DIN 68800-2.

    DIN 68800-2 (and DIN 4108-3:2018 for timber components) asks for a reserve
    against moisture that gets in unplanned (leaks, built-in moisture): at
    least 250 g/(m^2 a) for roofs and 100 g/(m^2 a) for walls and ceilings.
    Here it is computed as the water that could evaporate in the evaporation
    period of the Glaser method from a wet plane, minus the condensate the
    Glaser method finds:

        reserve = delta_0*((p_zone - p_i)/s_d,i + (p_zone - p_e)/s_d,e)*t_ev - m_c

    Parameters
    ----------
    assembly : Assembly
        A homogeneous assembly or one section of it.
    kind : {"roof", "wall"}
        Selects the evaporation climate and the minimum.
    plane : int, optional
        Index of the layer boundary taken as the wet plane (0 = inner
        surface). Default: the condensation zone of the Glaser method if
        there is one, otherwise the outer side of the outermost insulation
        layer (where unplanned moisture would collect in a timber roof or
        wall), otherwise the boundary in front of the outermost layer.
    minimum : float, optional
        Required reserve in kg/(m^2 a); by default the value of DIN 68800-2.
    kwargs
        Passed to `glaser` (climate, norm, mu, ...).

    Returns
    -------
    dict
        plane (boundary index), x (m), sd_in, sd_out (m), potential,
        condensate, reserve and minimum (kg/(m^2 a)), passed (bool).

    Notes
    -----
    This is an approximation of the method of the standards; tools such as
    Ubakus may arrive at other numbers for the same assembly (choice of the
    plane, sections, climate edition). Use it to compare variants.
    """
    res = glaser(assembly, kind=kind, **kwargs)
    mass = res.mass
    given = plane is not None
    if plane is None:
        if res.zones:
            z = res.zones[0]
            plane = int(np.argmin(np.abs(res.x_bounds - z.x_in)))
        else:
            R = assembly.layer_resistances()
            insul = [k for k, layer in enumerate(assembly.layers)
                     if layer.parts[0][0].category == "Dämmstoffe"]
            main = max(insul, key=lambda k: R[k]) if insul else len(assembly.layers) - 2
            plane = min(main + 1, len(assembly.layers) - 1)
    if not 0 < plane < len(assembly.layers):
        raise ValueError("plane must be an interior layer boundary")
    if kwargs.get("mu", "unfavourable") == "unfavourable" and (given or not res.zones):
        res = glaser(assembly, kind=kind, **{**kwargs, "mu": _divided(len(assembly.layers), plane)})
    sd_plane = np.concatenate([[0.0], np.cumsum(res.sd_layers)])[plane]
    potential = res.evaporation_potential(sd_plane)
    minimum = DRYING_RESERVE_MIN[kind] if minimum is None else minimum
    reserve = potential - mass
    return {"plane": plane, "x": float(res.x_bounds[plane]), "sd_in": float(sd_plane),
            "sd_out": float(res.sd_total - sd_plane), "potential": float(potential),
            "condensate": float(mass), "reserve": float(reserve),
            "minimum": float(minimum), "passed": bool(reserve >= minimum)}


def interior_insulation_no_proof(delta_R, sd_inner):
    """Check interior insulation against the no-proof stages of DIN 4108-3.

    DIN 4108-3:2018-10 (5.3.2.2) waives the moisture proof for interior
    insulation on masonry or concrete walls with added thermal resistance
    ``Delta R <= 0.5 m^2K/W``, and for ``Delta R <= 1.0 m^2K/W`` if the layers
    on the room side of the insulation have ``s_d,i >= 0.5 m``. Both stages
    assume protection against driving rain and that no room air reaches the
    back of the insulation; this function checks only the two numbers.

    Parameters
    ----------
    delta_R : float
        Thermal resistance added by the interior insulation, m^2K/W.
    sd_inner : float
        s_d value of all layers on the room side of the insulation layer
        (lining, vapour retarder, plaster), m.

    Returns
    -------
    bool
        True if a stage of DIN 4108-3 covers the combination.

    Examples
    --------
    >>> interior_insulation_no_proof(0.4, 0.05)
    True
    >>> interior_insulation_no_proof(0.9, 0.05), interior_insulation_no_proof(0.9, 0.6)
    (False, True)
    >>> interior_insulation_no_proof(1.7, 5.0)
    False
    """
    return any(delta_R <= r_max and sd_inner >= sd_min
               for r_max, sd_min in INTERIOR_INSULATION_NO_PROOF)
