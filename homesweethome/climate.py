"""Climate data: sun position, radiation on tilted surfaces, DWD test reference years.

Hourly climate data drive every dynamic calculation: outside air temperature
and humidity for the heat and moisture balance, solar radiation for the gains
through windows and on opaque surfaces. In Germany the standard source is the
*Testreferenzjahr* (TRY) of the Deutscher Wetterdienst: one synthetic but
representative year of hourly values for any 1 km grid cell, as a mean year,
an extreme summer and an extreme winter, for the present and for 2045
(DWD/BBSR, TRY 2017). The data are free after registration at the DWD
climate portal; `read_try` reads the text files.

Sun position follows the usual low-accuracy formulas (Spencer 1971 for the
declination and the equation of time; accuracy about 0.5 degrees, enough
for building simulation). Radiation on a tilted plane uses the isotropic sky
model of Liu and Jordan (1963): beam radiation by geometry, diffuse sky
radiation weighted with the view factor (1 + cos beta)/2 and ground
reflection with (1 - cos beta)/2 and the albedo. Anisotropic models (Hay
and Davies, Perez) give 5 to 15 % more on south facades in clear weather.

Conventions: azimuth in degrees from north, clockwise (east 90, south 180,
west 270); tilt 0 = horizontal, 90 = vertical; irradiance in W/m^2;
times are hours of the year counted from 1 January 00:00 local standard time
(CET for German data), so hour k covers the interval [k, k + 1).

For measured consumption, `energy_signature` fits the heating power over the
outside temperature (a change-point regression) and gives the effective heat
loss coefficient, the heating limit and an estimate of the heat load;
`period_means` averages hourly series over weeks or other periods.

References
----------
DWD/BBSR: Ortsgenaue Testreferenzjahre von Deutschland für mittlere,
extreme und zukünftige Witterungsverhältnisse. Handbuch, 2017.
J. A. Duffie, W. A. Beckman: Solar Engineering of Thermal Processes, 4th ed.,
Wiley 2013, chapters 1 and 2.
VDI 3807-1:2013: Verbrauchskennwerte für Gebäude (degree days).
ASHRAE Guideline 14-2014 (change-point regression, `energy_signature`).

Examples
--------
>>> from homesweethome.climate import solar_position
>>> elevation, azimuth = solar_position(24*171 + 12.03, latitude=50.0, longitude=15.0)
>>> round(float(elevation)), round(float(azimuth))
(63, 180)
"""

from dataclasses import dataclass, field

import numpy as np

#: Solar constant in W/m^2 (Kopp and Lean 2011).
SOLAR_CONSTANT = 1361.0
HOURS_PER_YEAR = 8760


def _day_angle(hour):
    """Day angle Gamma in radians for an hour of the year (day 1 = 1 January)."""
    day = np.floor(np.asarray(hour, dtype=float)/24.0) + 1.0
    return 2*np.pi*(day - 1)/365.0


def declination(hour):
    """Solar declination in degrees (Spencer 1971)."""
    g = _day_angle(hour)
    d = (0.006918 - 0.399912*np.cos(g) + 0.070257*np.sin(g) - 0.006758*np.cos(2*g)
         + 0.000907*np.sin(2*g) - 0.002697*np.cos(3*g) + 0.00148*np.sin(3*g))
    return np.degrees(d)


def equation_of_time(hour):
    """Equation of time in minutes (Spencer 1971): true minus mean solar time."""
    g = _day_angle(hour)
    return 229.18*(0.000075 + 0.001868*np.cos(g) - 0.032077*np.sin(g)
                   - 0.014615*np.cos(2*g) - 0.04089*np.sin(2*g))


def extraterrestrial_normal(hour):
    """Irradiance outside the atmosphere on a plane normal to the sun, W/m^2."""
    g = _day_angle(hour)
    return SOLAR_CONSTANT*(1.000110 + 0.034221*np.cos(g) + 0.001280*np.sin(g)
                           + 0.000719*np.cos(2*g) + 0.000077*np.sin(2*g))


def solar_position(hour, latitude, longitude, timezone=1.0):
    """Sun elevation and azimuth in degrees.

    Parameters
    ----------
    hour : float or array
        Hour of the year in local standard time; 12.5 is half past noon on
        1 January. For hourly mean values pass the middle of the hour.
    latitude, longitude : float
        Degrees north and east.
    timezone : float
        Offset of local standard time from UTC in hours (CET = 1).

    Returns
    -------
    elevation, azimuth : ndarray
        Elevation above the horizon (negative at night) and azimuth from
        north, clockwise.
    """
    hour = np.asarray(hour, dtype=float)
    clock = np.mod(hour, 24.0)
    solar_time = clock + (equation_of_time(hour) + 4*(longitude - 15*timezone))/60.0
    omega = np.radians(15*(solar_time - 12))        # hour angle, afternoon positive
    phi = np.radians(latitude)
    delta = np.radians(declination(hour))
    sin_h = np.sin(phi)*np.sin(delta) + np.cos(phi)*np.cos(delta)*np.cos(omega)
    h = np.arcsin(np.clip(sin_h, -1, 1))
    # azimuth from south (positive to the west), then from north
    cos_a = (sin_h*np.sin(phi) - np.sin(delta))/np.maximum(np.cos(h)*np.cos(phi), 1e-12)
    a = np.arccos(np.clip(cos_a, -1, 1))*np.sign(omega)
    return np.degrees(h), np.mod(np.degrees(a) + 180.0, 360.0)


def incidence_cosine(elevation, azimuth, tilt, surface_azimuth):
    """Cosine of the angle between the sun and the surface normal (0 if behind)."""
    h, a = np.radians(elevation), np.radians(azimuth)
    b, g = np.radians(tilt), np.radians(surface_azimuth)
    c = np.sin(h)*np.cos(b) + np.cos(h)*np.sin(b)*np.cos(a - g)
    return np.where(np.asarray(elevation) > 0, np.maximum(c, 0.0), 0.0)


def irradiance_on_surface(beam_horizontal, diffuse_horizontal, elevation, azimuth, tilt,
                          surface_azimuth, albedo=0.2, min_elevation=2.0):
    """Global irradiance on a tilted plane by the isotropic sky model.

    Parameters
    ----------
    beam_horizontal, diffuse_horizontal : array
        Direct and diffuse irradiance on the horizontal plane, W/m^2 (the
        columns B and D of the DWD test reference year).
    elevation, azimuth : array
        Sun position, degrees (see `solar_position`).
    tilt, surface_azimuth : float
        Orientation of the plane: tilt from the horizontal, azimuth of the
        outward normal from north (a south facade: 90, 180).
    albedo : float
        Ground reflectance (grass 0.2, fresh snow 0.8).
    min_elevation : float
        Below this sun elevation the beam part is set to zero (the
        conversion from horizontal to normal blows up near the horizon).

    Returns
    -------
    dict
        beam, diffuse, reflected and total irradiance on the plane, W/m^2.
    """
    B = np.asarray(beam_horizontal, dtype=float)
    D = np.asarray(diffuse_horizontal, dtype=float)
    sin_h = np.sin(np.radians(elevation))
    cos_i = incidence_cosine(elevation, azimuth, tilt, surface_azimuth)
    ok = np.asarray(elevation) > min_elevation
    beam = np.where(ok, B*cos_i/np.where(ok, sin_h, 1.0), 0.0)
    b = np.radians(tilt)
    diffuse = D*(1 + np.cos(b))/2
    reflected = albedo*(B + D)*(1 - np.cos(b))/2
    return {"beam": beam, "diffuse": diffuse, "reflected": reflected,
            "total": beam + diffuse + reflected}


@dataclass
class ClimateData:
    """Hourly climate of one year.

    Attributes
    ----------
    hour : ndarray
        Start of each hour of the year in local standard time (0 ... 8759).
    theta_e : ndarray
        Outside air temperature, degC.
    phi_e : ndarray
        Relative humidity of the outside air, fraction.
    beam, diffuse : ndarray
        Direct and diffuse irradiance on the horizontal plane, W/m^2.
    wind : ndarray, optional
        Wind speed at 10 m height, m/s.
    latitude, longitude : float
        Location in degrees north and east.
    name : str
    """

    hour: np.ndarray
    theta_e: np.ndarray
    phi_e: np.ndarray
    beam: np.ndarray
    diffuse: np.ndarray
    wind: np.ndarray = None
    latitude: float = 51.0
    longitude: float = 10.0
    timezone: float = 1.0
    name: str = ""
    meta: dict = field(default_factory=dict)

    @property
    def global_horizontal(self):
        """Global irradiance on the horizontal plane, W/m^2."""
        return self.beam + self.diffuse

    def sun(self):
        """Sun elevation and azimuth in the middle of every hour."""
        return solar_position(self.hour + 0.5, self.latitude, self.longitude, self.timezone)

    def on_surface(self, tilt, azimuth, albedo=0.2):
        """Hourly global irradiance on a plane, W/m^2 (see `irradiance_on_surface`)."""
        h, a = self.sun()
        return irradiance_on_surface(self.beam, self.diffuse, h, a, tilt, azimuth,
                                     albedo)["total"]

    def month(self):
        """Month (1 ... 12) of every hour, for a year with 365 days."""
        lengths = np.array([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])
        edges = 24*np.concatenate([[0], np.cumsum(lengths)])
        return np.searchsorted(edges, self.hour, side="right")

    def monthly_mean(self, values=None):
        """Monthly means of an hourly series (default: the outside temperature)."""
        v = self.theta_e if values is None else np.asarray(values)
        m = self.month()
        return np.array([v[m == k].mean() for k in range(1, 13)])

    def daily_mean_temperature(self):
        """Daily mean outside temperature, degC (365 values)."""
        n = len(self.theta_e)//24
        return self.theta_e[:24*n].reshape(n, 24).mean(axis=1)

    def degree_days(self, theta_i=20.0, theta_limit=15.0):
        """Heating degree days G_{theta_i/theta_limit} in K d (VDI 3807-1).

        Sum over all days with a daily mean below the heating limit of
        (theta_i - daily mean). G20/15 is the usual German measure.
        """
        t = self.daily_mean_temperature()
        heating = t < theta_limit
        return float(np.sum(theta_i - t[heating])), int(heating.sum())

    def annual_irradiation(self, tilt=0.0, azimuth=180.0, albedo=0.2):
        """Solar irradiation over the year on a plane, kWh/m^2."""
        g = self.global_horizontal if tilt == 0 else self.on_surface(tilt, azimuth, albedo)
        return float(g.sum()/1000.0)


def read_try(path, latitude=None, longitude=None, name=None):
    """Read a DWD test reference year (TRY 2017, ASCII ``*_Jahr.dat``).

    The files have a free-text header, a line with column names (``RW HW MM
    DD HH t p WR WG N x RF B D A E IL``) and the data after a line ``***``.
    Used columns: t (air temperature, degC), RF (relative humidity, %),
    B and D (direct and diffuse horizontal irradiance, W/m^2; hourly means
    ending at HH), WG (wind speed, m/s). HH runs from 1 to 24 in CET.

    Parameters
    ----------
    path : str or path-like
    latitude, longitude : float, optional
        Location; the files give Lambert coordinates (RW, HW), so pass the
        geographic ones if the sun position matters. Defaults: the centre of
        Germany (51 N, 10 E).
    name : str, optional

    Returns
    -------
    ClimateData

    Notes
    -----
    Written after the format description in the TRY handbook (DWD/BBSR 2017).
    Check the first rows against the header of your file.
    """
    with open(path, encoding="latin-1") as f:
        lines = f.read().splitlines()
    try:
        star = next(k for k, line in enumerate(lines) if line.strip().startswith("***"))
    except StopIteration:
        raise ValueError(f"{path}: no '***' line separating header and data") from None
    names_line = next(lines[k] for k in range(star - 1, -1, -1) if lines[k].strip())
    names = names_line.split()
    rows = [line.split() for line in lines[star + 1:] if line.strip()]
    data = np.array(rows, dtype=float)
    if data.shape[1] != len(names):
        raise ValueError(f"{path}: {data.shape[1]} columns but {len(names)} names")
    col = {n: data[:, k] for k, n in enumerate(names)}
    n = len(data)
    meta = {"header": [line for line in lines[:star] if line.strip()]}
    if "RW" in col:
        meta["RW"], meta["HW"] = float(col["RW"][0]), float(col["HW"][0])
    return ClimateData(
        hour=np.arange(n, dtype=float), theta_e=col["t"], phi_e=col["RF"]/100.0,
        beam=col["B"], diffuse=col["D"], wind=col.get("WG"),
        latitude=51.0 if latitude is None else latitude,
        longitude=10.0 if longitude is None else longitude,
        name=name or str(path), meta=meta)


def write_try(path, climate):
    """Write a ClimateData in the column layout of the DWD TRY (for tests and exchange)."""
    month = climate.month()
    lengths = np.array([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])
    start = 24*np.concatenate([[0], np.cumsum(lengths)])
    wind = climate.wind if climate.wind is not None else np.zeros_like(climate.theta_e)
    with open(path, "w", encoding="latin-1") as f:
        f.write(f"Testreferenzjahr (geschrieben von homesweethome): {climate.name}\n")
        f.write("RW      HW MM DD HH     t    p  WR   WG N    x  RF    B    D   A    E IL\n")
        f.write("***\n")
        for k, h in enumerate(climate.hour):
            m = month[k]
            d = int((h - start[m - 1])//24) + 1
            hh = int(h % 24) + 1
            f.write(f"4201500 2848500 {m:2d} {d:2d} {hh:2d} {climate.theta_e[k]:5.1f} 1000 180 "
                    f"{wind[k]:4.1f} 4  5.0 {100*climate.phi_e[k]:3.0f} {climate.beam[k]:4.0f} "
                    f"{climate.diffuse[k]:4.0f} 300 -330 99\n")


def clear_sky(hour, latitude, longitude, timezone=1.0, linke=None):
    """Simple clear-sky irradiance (Meinel model), beam and diffuse on the horizontal.

    Direct normal irradiance 1361 W/m^2 * E0 * 0.7^(AM^0.678) (Meinel and
    Meinel 1976) with the relative air mass AM = 1/sin(h); diffuse taken as
    10 % of the direct normal times sin(h). Good to some 10 % at noon under a
    clean sky; meant for illustrations, not for design.
    """
    h, _ = solar_position(hour, latitude, longitude, timezone)
    sin_h = np.sin(np.radians(np.maximum(h, 0.0)))
    up = h > 0.5
    am = 1.0/np.where(up, sin_h, 1.0)
    dni = np.where(up, extraterrestrial_normal(hour)*0.7**(am**0.678), 0.0)
    return dni*sin_h, 0.1*dni*sin_h


def synthetic_year(latitude=51.0, longitude=10.0, theta_mean=9.5, amplitude_year=9.0,
                   amplitude_day=4.0, coldest_day=20, cloudiness=0.6, seed=0, name=None):
    """An illustrative hourly year with a German-like climate.

    Temperature: annual sine (minimum on `coldest_day`) plus daily sine
    (minimum at 5 h, maximum at 15 h) plus a slowly varying random weather
    term; radiation: clear sky reduced by a random daily cloud factor with
    mean `cloudiness`. Use it to try the tools without downloading data; it
    is no substitute for a test reference year.
    """
    rng = np.random.default_rng(seed)
    hour = np.arange(HOURS_PER_YEAR, dtype=float)
    day = hour/24.0
    year = -amplitude_year*np.cos(2*np.pi*(day - coldest_day)/365.0)
    daily = -amplitude_day*np.cos(2*np.pi*(hour % 24 - 5.0)/20.0)*(1 + 0.5*np.sin(2*np.pi*(day - 110)/365))
    # weather: AR(1) process on days (spells of a few days), std about 3.5 K,
    # interpolated to hours
    w = np.zeros(366)
    for k in range(1, 366):
        w[k] = 0.8*w[k - 1] + rng.normal(0, 3.5*np.sqrt(1 - 0.8**2))
    weather = np.interp(day, np.arange(366) - 0.5, w)
    theta = theta_mean + year + daily*0.8 + weather
    beam_cs, diff_cs = clear_sky(hour + 0.5, latitude, longitude)
    cloud = np.clip(rng.beta(2, 2, 365)*2*cloudiness, 0, 1)
    c = np.repeat(cloud, 24)
    beam = beam_cs*(1 - c)
    diffuse = diff_cs + 0.5*beam_cs*c
    phi = np.clip(0.78 - 0.012*(theta - theta_mean) - 0.02*daily + 0.12*c, 0.3, 1.0)
    return ClimateData(hour=hour, theta_e=theta, phi_e=phi, beam=beam, diffuse=diffuse,
                       wind=np.full_like(hour, 3.0), latitude=latitude, longitude=longitude,
                       name=name or "synthetisches Jahr")


#: Parameters of three illustrative standard years for Germany, for
#: `standard_year`: a cool year of the uplands, a year of the German mean and a
#: mild year of the Upper Rhine valley. The annual means are rounded
#: orientation values: about 7.5 degC in cool low mountain ranges, 9.3 degC for
#: Germany (DWD, reference period 1991-2020) and about 11 degC on the Upper
#: Rhine. They are synthetic years (see `synthetic_year`), not the DWD test
#: reference years, which `read_try` reads. "region" is the summer climate
#: region of DIN 4108-2 (table 9) whose limit fits the year.
STANDARD_YEARS = {
    "kalt": {"name": "kühles Jahr (Mittelgebirge)", "theta_mean": 7.5, "amplitude_year": 9.5,
             "cloudiness": 0.65, "latitude": 50.5, "longitude": 11.5, "coldest_day": 22, "region": "A"},
    "mittel": {"name": "mittleres Jahr (Deutschland)", "theta_mean": 9.3, "amplitude_year": 9.0,
               "cloudiness": 0.6, "latitude": 51.0, "longitude": 10.0, "coldest_day": 20, "region": "B"},
    "warm": {"name": "mildes Jahr (Oberrhein)", "theta_mean": 11.0, "amplitude_year": 9.0,
             "cloudiness": 0.52, "latitude": 48.0, "longitude": 7.8, "coldest_day": 18, "region": "C"},
}


def standard_year(kind="mittel", seed=0):
    """One of three illustrative standard years for Germany (`STANDARD_YEARS`).

    The three years share the weather sequence (same `seed`), so that they
    differ only in climate, not in chance: cold spells come on the same days.
    The annual mean of the outside temperature is exactly `theta_mean`.

    Parameters
    ----------
    kind : {"kalt", "mittel", "warm"}
    seed : int
        Seed of the random weather.

    Returns
    -------
    ClimateData

    Examples
    --------
    >>> round(float(standard_year("warm").theta_e.mean()) - float(standard_year("kalt").theta_e.mean()), 1)
    3.5
    """
    from dataclasses import replace
    p = dict(STANDARD_YEARS[kind])
    name = p.pop("name")
    p.pop("region")
    c = synthetic_year(seed=seed, name=name, **p)
    # the daily cycle and the weather shift the mean a little: set it exactly
    return replace(c, theta_e=c.theta_e + (p["theta_mean"] - float(c.theta_e.mean())))


def period_means(hours, values, period=168):
    """Means of an hourly series over consecutive periods (default: weeks).

    Parameters
    ----------
    hours : array_like
        Hour of the year of every value (only its length is used).
    values : array_like
        Hourly values (temperature, power ...).
    period : int
        Hours per period; an incomplete last period is dropped.

    Returns
    -------
    ndarray
        One mean per period.
    """
    v = np.asarray(values, dtype=float)
    n = min(len(np.asarray(hours)), len(v))//period
    return v[:n*period].reshape(n, period).mean(axis=1)


@dataclass
class EnergySignature:
    """Heating power as a function of the outside temperature (energy signature).

    P(theta_e) = H max(theta_b - theta_e, 0) + P0

    Attributes
    ----------
    H : float
        Slope, the effective heat loss coefficient in W/K (transmission and
        ventilation minus the share of the gains that changes with theta_e).
    theta_b : float
        Base temperature (heating limit) in degC.
    P0 : float
        Power independent of the weather in W (hot water, losses of the
        boiler), 0 for space heating alone.
    rmse : float
        Root mean square deviation of the fit in W.
    """

    H: float
    theta_b: float
    P0: float
    rmse: float

    def power(self, theta_e):
        """Power in W at the outside temperature theta_e (degC)."""
        return self.H*np.maximum(self.theta_b - np.asarray(theta_e, float), 0.0) + self.P0

    def heat_load(self, theta_design=-12.0):
        """Space heating power in W at the design outside temperature (without P0)."""
        return self.H*max(self.theta_b - theta_design, 0.0)


def energy_signature(theta_e, power, theta_b=None, theta_b_range=(10.0, 20.0)):
    """Fit an energy signature to measured consumption.

    Least squares fit of P = H max(theta_b - theta_e, 0) + P0 to mean
    powers over periods (days, weeks, months; e.g. gas meter readings
    converted to W with the calorific value and the boiler efficiency) and
    the mean outside temperatures of the same periods. Without a given
    base temperature, theta_b is found by a scan over theta_b_range.

    Parameters
    ----------
    theta_e : array_like
        Mean outside temperature of each period, degC.
    power : array_like
        Mean heating power of each period, W.
    theta_b : float, optional
        Base temperature in degC; fitted if None.
    theta_b_range : (float, float)
        Range scanned for theta_b, degC.

    Returns
    -------
    EnergySignature

    References
    ----------
    ASHRAE Guideline 14-2014, Measurement of Energy, Demand, and Water
    Savings (change-point regression models).
    """
    te = np.asarray(theta_e, dtype=float)
    p = np.asarray(power, dtype=float)

    def fit(tb):
        x = np.maximum(tb - te, 0.0)
        A = np.column_stack([x, np.ones_like(x)])
        (H, P0), *_ = np.linalg.lstsq(A, p, rcond=None)
        r = p - A @ np.array([H, P0])
        return float(np.sqrt(np.mean(r*r))), float(H), float(P0)

    if theta_b is None:
        grid = np.arange(theta_b_range[0], theta_b_range[1] + 1e-9, 0.1)
        errs = [fit(tb)[0] for tb in grid]
        theta_b = float(grid[int(np.argmin(errs))])
    rmse, H, P0 = fit(theta_b)
    return EnergySignature(H, float(theta_b), P0, rmse)
