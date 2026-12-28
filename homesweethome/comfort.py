"""Thermal comfort: operative temperature, PMV/PPD, radiant asymmetry, draught, adaptive model.

The functions follow DIN EN ISO 7730 for the heat balance of the human body
(Fanger's predicted mean vote PMV and the predicted percentage of
dissatisfied PPD) and the local discomfort (radiant asymmetry, draught,
floor temperature), and DIN EN 16798-1 for the adaptive comfort model of
buildings without mechanical cooling. `comfort_field` sorts states of air
temperature and relative humidity into the classic field of Leusden and
Freymark ("behaglich", "noch behaglich", "unbehaglich"); `indoor_humidity`
estimates the indoor humidity from the outside air with the humidity classes
of DIN EN ISO 13788. Cold downdraught at a cold vertical
surface uses the correlation of Heiselberg (1994).

The mean radiant temperature is taken as the area-weighted mean of the
surface temperatures (a good approximation in the middle of a room), the
plane radiant temperature in front of a window from exact view factors of
rectangles. Temperatures in degC, velocities in m/s, relative humidity as
a fraction, metabolic rate in met (1 met = 58.15 W/m^2), clothing in clo
(1 clo = 0.155 m^2 K/W).

References
----------
DIN EN ISO 7730:2006, Ergonomie der thermischen Umgebung -- PMV, PPD und
lokale thermische Behaglichkeit (annex D: computer program for PMV/PPD).
DIN EN ISO 7726:2002, Umgebungsklima -- Instrumente zur Messung physikalischer
Größen (mean and plane radiant temperature, annex B).
DIN EN 16798-1:2022, Energieeffizienz von Gebäuden -- Eingangsparameter
für das Innenraumklima (adaptive model, annex B).
DIN EN ISO 13788:2013, Wärme- und feuchtetechnisches Verhalten von Bauteilen
(indoor humidity classes, annex A; used by `indoor_humidity`).
F. v. Leusden, H. Freymark: Darstellung der Raumbehaglichkeit für den
praktischen Gebrauch, Gesundheits-Ingenieur 72 (1951), 271-273 (the comfort
field of air temperature and humidity, `comfort_field`).
P. O. Fanger: Thermal Comfort, Danish Technical Press 1970.
P. Heiselberg: Draught risk from cold vertical surfaces, Building and
Environment 29 (1994), 297-301.

Examples
--------
>>> round(pmv_ppd(22, 22, 0.1, 0.6, 1.2, 0.5)[0], 2)
-0.75
>>> operative_temperature(21.0, 17.0)
19.0
"""

import numpy as np

from .constants import (ADAPTIVE_CATEGORIES, ADAPTIVE_OFFSET, ADAPTIVE_SLOPE,
                        ASYMMETRY_COLD_WALL, ASYMMETRY_WARM_CEILING, CLO, COMFORT_CATEGORIES, MET,
                        PLANE_RADIANT_WEIGHTS)


def operative_temperature(theta_air, theta_r, v=0.1):
    """Operative temperature of DIN EN ISO 7730, annex C.

    theta_o = A theta_air + (1 - A) theta_r with A = 0.5 below 0.2 m/s,
    0.6 below 0.6 m/s and 0.7 up to 1 m/s.
    """
    A = np.where(np.asarray(v) < 0.2, 0.5, np.where(np.asarray(v) < 0.6, 0.6, 0.7))
    out = A*np.asarray(theta_air, dtype=float) + (1 - A)*np.asarray(theta_r, dtype=float)
    return float(out) if np.ndim(out) == 0 else out


def mean_radiant_temperature(surfaces):
    """Area-weighted mean of surface temperatures, from pairs (area m^2, theta degC).

    This is the usual approximation for a point in the middle of a room; near
    a single large cold surface the plane radiant temperature
    (`plane_radiant_temperature`) is the better measure.
    """
    a = np.array([s[0] for s in surfaces], dtype=float)
    t = np.array([s[1] for s in surfaces], dtype=float)
    return float(np.sum(a*t)/np.sum(a))


def pmv_ppd(theta_air, theta_r, v, rh, met=1.2, clo=1.0, work=0.0):
    """Predicted mean vote and predicted percentage dissatisfied (DIN EN ISO 7730).

    Parameters
    ----------
    theta_air, theta_r : float or array_like
        Air and mean radiant temperature, degC.
    v : float or array_like
        Relative air velocity, m/s.
    rh : float or array_like
        Relative humidity, fraction.
    met, clo : float or array_like
        Metabolic rate in met and clothing insulation in clo (1.2 met:
        sedentary; 1.0 clo: winter indoor clothing, 0.5 clo: summer).
    work : float or array_like
        External work in met (usually 0).

    Returns
    -------
    pmv, ppd : float or ndarray
        PMV on the seven-point scale (-3 cold ... +3 hot) and PPD in percent;
        arrays if any argument is an array (the arguments are broadcast).
    """
    ta, tr, v, rh, met, clo, work = np.broadcast_arrays(
        *(np.asarray(x, dtype=float) for x in (theta_air, theta_r, v, rh, met, clo, work)))
    pa = rh*1000.0*np.exp(16.6536 - 4030.183/(ta + 235.0))        # Pa
    icl = CLO*clo
    m = met*MET
    mw = m - work*MET
    fcl = np.where(icl <= 0.078, 1.0 + 1.29*icl, 1.05 + 0.645*icl)
    hcf = 12.1*np.sqrt(v)
    taa, tra = ta + 273.0, tr + 273.0
    tcla = taa + (35.5 - ta)/(3.5*icl + 0.1)
    p1 = icl*fcl
    p2 = p1*3.96
    p3 = p1*100.0
    p4 = p1*taa
    p5 = 308.7 - 0.028*mw + p2*(tra/100.0)**4
    xn = tcla/100.0
    xf = tcla/50.0
    hc = hcf
    for _ in range(200):
        xf = (xf + xn)/2.0
        hcn = 2.38*np.abs(100.0*xf - taa)**0.25
        hc = np.maximum(hcf, hcn)
        xn = (p5 + p4*hc - p2*xf**4)/(100.0 + p3*hc)
        if np.all(np.abs(xn - xf) < 1.5e-4):
            break
    tcl = 100.0*xn - 273.0
    hl1 = 3.05e-3*(5733.0 - 6.99*mw - pa)
    hl2 = 0.42*np.maximum(mw - MET, 0.0)
    hl3 = 1.7e-5*m*(5867.0 - pa)
    hl4 = 0.0014*m*(34.0 - ta)
    hl5 = 3.96*fcl*(xn**4 - (tra/100.0)**4)
    hl6 = fcl*hc*(tcl - ta)
    ts = 0.303*np.exp(-0.036*m) + 0.028
    pmv = ts*(mw - hl1 - hl2 - hl3 - hl4 - hl5 - hl6)
    ppd = 100.0 - 95.0*np.exp(-0.03353*pmv**4 - 0.2179*pmv**2)
    return (float(pmv), float(ppd)) if np.ndim(pmv) == 0 else (pmv, ppd)


def required_air_temperature(theta_op, theta_r, v=0.1):
    """Air temperature that gives the operative temperature theta_op with radiant temperature theta_r."""
    A = 0.5 if v < 0.2 else (0.6 if v < 0.6 else 0.7)
    return (theta_op - (1 - A)*theta_r)/A


def _f_corner(a, b, c):
    """View factor from a small surface element to a rectangle a x b in a parallel plane
    at distance c, with the normal of the element through one corner of the rectangle."""
    A, B = a/c, b/c
    return (A/np.sqrt(1 + A*A)*np.arctan(B/np.sqrt(1 + A*A))
            + B/np.sqrt(1 + B*B)*np.arctan(A/np.sqrt(1 + B*B)))/(2*np.pi)


def view_factor_rectangle(x0, x1, y0, y1, c):
    """View factor from a small plane element to the rectangle [x0, x1] x [y0, y1]
    in a parallel plane at distance c (coordinates relative to the foot of the
    element's normal on that plane)."""
    def corner(x, y):
        return np.sign(x)*np.sign(y)*_f_corner(abs(x), abs(y), c)
    return float(corner(x1, y1) - corner(x0, y1) - corner(x1, y0) + corner(x0, y0))


def mean_radiant_from_planes(up, down, left, right, front, back, posture="sitzend"):
    """Mean radiant temperature of a person from six plane radiant temperatures (DIN EN ISO 7726, B.3).

    theta_r = sum of w_k (theta_pr,k + theta_pr,-k) / (2 sum w_k), with the
    weights (up/down, left/right, front/back) = (0.18, 0.22, 0.30) for a seated
    and (0.08, 0.23, 0.35) for a standing person.
    """
    wu, ws, wf = PLANE_RADIANT_WEIGHTS[posture]
    return (wu*(up + down) + ws*(left + right) + wf*(front + back))/(2.0*(wu + ws + wf))


def plane_radiant_temperature(distance, window, theta_window, theta_wall, height=1.1):
    """Plane radiant temperature in front of a wall with a window (DIN EN ISO 7730).

    Parameters
    ----------
    distance : float
        Distance of the point from the wall, m.
    window : tuple (x0, x1, y0, y1)
        Window rectangle in wall coordinates, m (x along the wall, measured
        from the foot of the point's normal on the wall; y height above floor).
    theta_window, theta_wall : float
        Inner surface temperatures of the glazing and of the wall, degC. The
        wall is taken as infinitely large around the window.
    height : float
        Height of the point above the floor (1.1 m: head of a seated person).
    """
    x0, x1, y0, y1 = window
    F = view_factor_rectangle(x0, x1, y0 - height, y1 - height, distance)
    # The infinite plane in front of a plane element fills its whole hemisphere
    # (view factor 1), so the window takes the share F and the wall 1 - F.
    return F*theta_window + (1.0 - F)*theta_wall


def warm_ceiling_excess(length, width, height, category="B", person=0.6):
    """Largest excess of a heated ceiling over the other surfaces of the room, K, for the radiant asymmetry of DIN EN ISO 7730, table A.4.

    The whole ceiling of `length` x `width` (m) is heated; the person sits below its middle, `person` m above the
    floor. The ceiling fills the share F of what a plane element there sees upwards, so its excess may be the limit over F.

    >>> round(warm_ceiling_excess(5.0, 4.0, 2.5), 1), round(warm_ceiling_excess(5.0, 4.0, 3.2), 1)
    (8.0, 10.5)
    """
    a, b = 0.5*length, 0.5*width
    return ASYMMETRY_WARM_CEILING[category]/view_factor_rectangle(-a, a, -b, b, height - person)


def radiant_asymmetry_dissatisfied(delta, kind="cold_wall"):
    """Percentage dissatisfied by radiant temperature asymmetry delta (K), DIN EN ISO 7730, fig. 5.

    kind: "cold_wall", "warm_ceiling", "cool_ceiling" or "warm_wall".
    """
    d = np.asarray(delta, dtype=float)
    if kind == "cold_wall":
        pd = 100.0/(1.0 + np.exp(6.61 - 0.345*d))
    elif kind == "warm_ceiling":
        pd = 100.0/(1.0 + np.exp(2.84 - 0.174*d)) - 5.5
    elif kind == "cool_ceiling":
        pd = 100.0/(1.0 + np.exp(9.93 - 0.50*d))
    elif kind == "warm_wall":
        pd = 100.0/(1.0 + np.exp(3.72 - 0.052*d)) - 3.5
    else:
        raise ValueError("unknown kind")
    pd = np.maximum(pd, 0.0)
    return float(pd) if pd.ndim == 0 else pd


def comfort_category(pmv=None, dr=None, pd_asymmetry=None, asymmetry_cold_wall=None):
    """Best category A, B or C of DIN EN ISO 7730 (tables A.1 and A.4) met by all given values.

    Returns "A", "B", "C" or "-" (outside C). Arguments left as None are not checked.
    """
    for cat in ("A", "B", "C"):
        lim = COMFORT_CATEGORIES[cat]
        ok = ((pmv is None or abs(pmv) <= lim["pmv"])
              and (dr is None or dr <= lim["dr"])
              and (pd_asymmetry is None or pd_asymmetry <= lim["pd_asym"])
              and (asymmetry_cold_wall is None
                   or asymmetry_cold_wall <= ASYMMETRY_COLD_WALL[cat]))
        if ok:
            return cat
    return "-"


def downdraught_velocity(delta_theta, height, x):
    """Largest velocity of cold downdraught at floor level (Heiselberg 1994), m/s.

    Parameters
    ----------
    delta_theta : float
        Air temperature minus surface temperature of the cold vertical
        surface (window), K.
    height : float
        Height of the cold surface, m.
    x : float or array_like
        Distance from the surface, m.
    """
    x = np.asarray(x, dtype=float)
    s = np.sqrt(np.maximum(delta_theta, 0.0)*height)
    v = np.where(x < 0.4, 0.055*s, np.where(x <= 2.0, 0.095*s/(x + 1.32), 0.028*s))
    return float(v) if v.ndim == 0 else v


def draught_rating(theta_air, v, turbulence=40.0):
    """Draught rating DR in percent (DIN EN ISO 7730, eq. 6); turbulence intensity in %."""
    v = np.maximum(np.asarray(v, dtype=float), 0.05)
    dr = (34.0 - theta_air)*(v - 0.05)**0.62*(0.37*v*turbulence + 3.14)
    dr = np.minimum(dr, 100.0)
    return float(dr) if dr.ndim == 0 else dr


def running_mean_temperature(theta_daily, alpha=0.8):
    """Running mean outdoor temperature of DIN EN 16798-1 from daily means (degC).

    theta_rm(n) = (1 - alpha) theta_ed(n-1) + alpha theta_rm(n-1); the first
    value starts at the first daily mean.
    """
    t = np.asarray(theta_daily, dtype=float)
    out = np.empty_like(t)
    out[0] = t[0]
    for n in range(1, len(t)):
        out[n] = (1 - alpha)*t[n - 1] + alpha*out[n - 1]
    return out


def adaptive_comfort(theta_rm, category="II"):
    """Comfort temperature and its band of the adaptive model (DIN EN 16798-1).

    theta_c = 0.33 theta_rm + 18.8, valid for 10 <= theta_rm <= 30 degC (outside
    this range the values are returned as NaN).

    Returns
    -------
    theta_c, upper, lower : ndarray
    """
    trm = np.asarray(theta_rm, dtype=float)
    tc = ADAPTIVE_SLOPE*trm + ADAPTIVE_OFFSET
    up, lo = ADAPTIVE_CATEGORIES[category]
    valid = (trm >= 10.0) & (trm <= 30.0)
    nan = np.where(valid, 1.0, np.nan)
    return tc*nan, (tc + up)*nan, (tc + lo)*nan


def _inside_polygon(x, y, poly):
    """Points (x, y) inside polygon poly (even-odd ray casting)."""
    p = np.asarray(poly, dtype=float)
    x = np.asarray(x, dtype=float)[..., None]
    y = np.asarray(y, dtype=float)[..., None]
    a, b = p, np.roll(p, -1, axis=0)
    cross = (a[:, 1] > y) != (b[:, 1] > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        xc = a[:, 0] + (y - a[:, 1])*(b[:, 0] - a[:, 0])/(b[:, 1] - a[:, 1])
    return (cross & (x < xc)).sum(axis=-1) % 2 == 1


def comfort_field(theta, rh):
    """Classify air temperature and relative humidity in the comfort field
    of Leusden and Freymark (1951).

    Parameters
    ----------
    theta : float or array_like
        Room air temperature, degC.
    rh : float or array_like
        Relative humidity, fraction.

    Returns
    -------
    str or ndarray of str
        "behaglich", "noch behaglich" or "unbehaglich".

    Notes
    -----
    The field is a rule of thumb for still air, light clothing and seated
    activity, not a standard; its corners are in
    `constants.COMFORT_FIELD`. Surface temperatures, air speed and clothing
    are covered by `pmv_ppd`.

    Examples
    --------
    >>> comfort_field(21.0, 0.50), comfort_field(20.0, 0.30), comfort_field(28.0, 0.50)
    ('behaglich', 'noch behaglich', 'unbehaglich')
    """
    from .constants import COMFORT_FIELD
    good = _inside_polygon(theta, rh, COMFORT_FIELD["behaglich"])
    fair = _inside_polygon(theta, rh, COMFORT_FIELD["noch behaglich"])
    out = np.where(good, "behaglich", np.where(fair, "noch behaglich", "unbehaglich"))
    return str(out) if out.ndim == 0 else out


def indoor_humidity(theta_i, theta_e, rh_e, humidity_class=2, theta_e_mean=None):
    """Indoor relative humidity from the outside air (DIN EN ISO 13788, annex A).

    The indoor vapour concentration exceeds the outdoor one by
    Delta v = Delta v_max (20 - theta_e)/20, limited to 0 ... Delta v_max,
    with Delta v_max of the humidity class (`constants.HUMIDITY_CLASS_DV`;
    class 2: dwellings with normal occupancy and ventilation). The standard
    uses monthly means of the outside temperature; give them (or daily
    means) as `theta_e_mean`, else theta_e is used.

    Parameters
    ----------
    theta_i : float or array_like
        Room air temperature, degC.
    theta_e, rh_e : float or array_like
        Outside air temperature (degC) and relative humidity (fraction).
    humidity_class : int
        1 to 5.
    theta_e_mean : float or array_like, optional
        Mean outside temperature that sets the excess, degC.

    Returns
    -------
    float or ndarray
        Indoor relative humidity, fraction (at most 1).

    Examples
    --------
    At 0 degC and 80 % outside and 20 degC inside, class 2 adds 4 g/m^3 to
    the 3.9 g/m^3 of the outside air: 7.9 g/m^3, at 20 degC 1065 Pa of
    2337 Pa, about 46 %.

    >>> round(float(indoor_humidity(20.0, 0.0, 0.8)), 2)
    0.46
    """
    from .constants import HUMIDITY_CLASS_DV, R_VAPOUR
    from .moisture import saturation_pressure, vapour_pressure
    te = np.asarray(theta_e if theta_e_mean is None else theta_e_mean, dtype=float)
    dv = HUMIDITY_CLASS_DV[humidity_class]*np.clip((20.0 - te)/20.0, 0.0, 1.0)
    v_e = vapour_pressure(theta_e, rh_e)/(R_VAPOUR*(np.asarray(theta_e, dtype=float) + 273.15))
    p_i = (v_e + dv)*R_VAPOUR*(np.asarray(theta_i, dtype=float) + 273.15)
    rh = np.minimum(p_i/saturation_pressure(theta_i), 1.0)
    return rh[()] if np.ndim(rh) == 0 else rh
