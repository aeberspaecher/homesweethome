"""Anisotropic sky: diffuse radiation on tilted planes by the Perez model.

The isotropic model of `homesweethome.climate` spreads the diffuse sky
radiation evenly over the dome. The real sky is brighter around the sun
(circumsolar region) and, under clear skies, along the horizon. The model of
Perez et al. (1990) splits the diffuse radiation D on the horizontal into
three parts and gives, on a plane with tilt beta,

    D_beta = D [ (1 - F1) (1 + cos beta)/2 + F1 a/b + F2 sin beta ],

with a = max(0, cos of the angle of incidence), b = max(cos 85 deg, cos of
the zenith angle), and the brightening coefficients F1 (circumsolar) and F2
(horizon). Both depend on the sky clearness

    epsilon = ((D + I_n)/D + kappa z^3) / (1 + kappa z^3),  kappa = 1.041,

(I_n beam normal irradiance, z zenith angle in radians) through eight
empirical bins, and on the sky brightness Delta = D m / I_0 with the
relative air mass m (Kasten and Young 1989) and the extraterrestrial normal
irradiance I_0. On a horizontal plane the circumsolar part counts fully and
the horizon band not at all, so D_0 = D: the model only redistributes.

Perez is the model behind most simulation programs (EnergyPlus, TRNSYS,
pvlib) and DIN EN ISO 52010-1 offers it as the anisotropic option. Over a year it
gives a south facade in Germany 5 to 15 % more global irradiance than the
isotropic model, a north facade about 10 % less (Notebook 500 (Klimadaten)).

References
----------
R. Perez, P. Ineichen, R. Seals, J. Michalsky, R. Stewart: Modeling daylight
availability and irradiance components from direct and global irradiance.
Solar Energy 44 (1990) 271-289.
F. Kasten, A. T. Young: Revised optical air mass tables and approximation
formula. Applied Optics 28 (1989) 4735-4738.
DIN EN ISO 52010-1:2018-04: Energetische Bewertung von Gebäuden, Umrechnung
der Klimadaten (Anhang: anisotropes Himmelsmodell).
J. A. Duffie, W. A. Beckman: Solar Engineering of Thermal Processes, 4th ed.,
Wiley 2013, section 2.16.

Examples
--------
>>> from homesweethome.sky import perez_diffuse
>>> d = perez_diffuse(100.0, 600.0, elevation=40.0, azimuth=180.0, tilt=0.0,
...                   surface_azimuth=180.0, extraterrestrial=1361.0)
>>> round(float(d), 6)
100.0
"""

import numpy as np

from .climate import extraterrestrial_normal, incidence_cosine
from .constants import PEREZ_1990, PEREZ_EPSILON_BINS

KAPPA = 1.041


def air_mass(elevation):
    """Relative optical air mass (Kasten and Young 1989); NaN below the horizon."""
    h = np.asarray(elevation, dtype=float)
    z = 90.0 - h
    with np.errstate(invalid="ignore", divide="ignore"):
        m = 1.0/(np.cos(np.radians(z)) + 0.50572*(96.07995 - z)**-1.6364)
    return np.where(h > 0, m, np.nan)


def clearness(diffuse_horizontal, beam_normal, elevation):
    """Sky clearness epsilon of Perez et al. (1 for overcast, about 6 and more for clear)."""
    D = np.asarray(diffuse_horizontal, dtype=float)
    I = np.asarray(beam_normal, dtype=float)
    z3 = np.radians(90.0 - np.asarray(elevation, dtype=float))**3
    with np.errstate(invalid="ignore", divide="ignore"):
        eps = ((D + I)/D + KAPPA*z3)/(1 + KAPPA*z3)
    return eps


def brightening(diffuse_horizontal, beam_normal, elevation, extraterrestrial):
    """Circumsolar and horizon brightening coefficients F1 and F2.

    Parameters
    ----------
    diffuse_horizontal, beam_normal : array
        Diffuse horizontal and beam normal irradiance, W/m^2.
    elevation : array
        Sun elevation, degrees.
    extraterrestrial : array
        Extraterrestrial normal irradiance, W/m^2.

    Returns
    -------
    F1, F2 : array
        Zero where the sun is down or there is no diffuse radiation.
    """
    D = np.asarray(diffuse_horizontal, dtype=float)
    up = (np.asarray(elevation) > 0) & (D > 0)
    eps = np.where(up, clearness(np.where(up, D, 1.0), beam_normal, elevation), 1.0)
    delta = np.where(up, D*np.nan_to_num(air_mass(elevation))/extraterrestrial, 0.0)
    k = np.digitize(eps, PEREZ_EPSILON_BINS)
    c = np.asarray(PEREZ_1990)[k]
    z = np.radians(90.0 - np.asarray(elevation, dtype=float))
    F1 = np.maximum(c[..., 0] + c[..., 1]*delta + c[..., 2]*z, 0.0)
    F2 = c[..., 3] + c[..., 4]*delta + c[..., 5]*z
    return np.where(up, F1, 0.0), np.where(up, F2, 0.0)


def perez_diffuse(diffuse_horizontal, beam_normal, elevation, azimuth, tilt, surface_azimuth,
                  extraterrestrial):
    """Diffuse sky irradiance on a tilted plane by the Perez model, W/m^2.

    Parameters
    ----------
    diffuse_horizontal, beam_normal : array
        Diffuse horizontal and beam normal irradiance, W/m^2.
    elevation, azimuth : array
        Sun position, degrees (azimuth from north, clockwise).
    tilt, surface_azimuth : float
        Orientation of the plane, degrees.
    extraterrestrial : array
        Extraterrestrial normal irradiance, W/m^2.

    Returns
    -------
    array
        Sky diffuse irradiance on the plane (without ground reflection).
    """
    D = np.asarray(diffuse_horizontal, dtype=float)
    F1, F2 = brightening(D, beam_normal, elevation, extraterrestrial)
    a = incidence_cosine(elevation, azimuth, tilt, surface_azimuth)
    b = np.maximum(np.sin(np.radians(elevation)), np.cos(np.radians(85.0)))
    beta = np.radians(tilt)
    out = D*((1 - F1)*(1 + np.cos(beta))/2 + F1*a/b + F2*np.sin(beta))
    return np.maximum(out, 0.0)


def irradiance_perez(beam_horizontal, diffuse_horizontal, hour, elevation, azimuth, tilt,
                     surface_azimuth, albedo=0.2, min_elevation=2.0):
    """Global irradiance on a tilted plane with the Perez sky.

    Same arguments and result as `homesweethome.climate.irradiance_on_surface`,
    plus the hour of the year for the extraterrestrial irradiance; only the
    diffuse part differs.
    """
    B = np.asarray(beam_horizontal, dtype=float)
    D = np.asarray(diffuse_horizontal, dtype=float)
    h = np.asarray(elevation, dtype=float)
    ok = h > min_elevation
    sin_h = np.sin(np.radians(h))
    beam_normal = np.where(ok, B/np.where(ok, sin_h, 1.0), 0.0)
    cos_i = incidence_cosine(h, azimuth, tilt, surface_azimuth)
    beam = beam_normal*cos_i
    diffuse = perez_diffuse(D, beam_normal, h, azimuth, tilt, surface_azimuth,
                            extraterrestrial_normal(hour))
    reflected = albedo*(B + D)*(1 - np.cos(np.radians(tilt)))/2
    return {"beam": beam, "diffuse": diffuse, "reflected": reflected,
            "total": beam + diffuse + reflected}


def climate_on_surface(climate, tilt, azimuth, albedo=0.2):
    """Hourly global irradiance on a plane for a `ClimateData` year, Perez sky."""
    h, a = climate.sun()
    return irradiance_perez(climate.beam, climate.diffuse, climate.hour + 0.5, h, a, tilt,
                            azimuth, albedo)
