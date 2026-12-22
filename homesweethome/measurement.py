"""In-situ measurement of the U-value, and reading of logger data.

Two ways to measure the thermal transmittance of an existing wall:

* **Heat flow meter, average method** of ISO 9869-1. A heat flux plate on
  the inner surface measures q, thermocouples the surface (or air)
  temperatures on both sides. The thermal resistance is the ratio of the
  sums over the whole test,

      R = sum(theta_si - theta_se) / sum(q),

  and U = 1/(R_si + R + R_se) with the conventional surface resistances
  (or U = sum(q)/sum(theta_i - theta_e) directly from air temperatures). Over
  whole days the heat stored in the wall cancels out; the norm asks for at
  least 72 h and checks that the result has settled (`average_method`).
* **Surface temperature method** (no heat flux plate): with the
  conventional inner surface resistance R_si the heat flux is
  q = (theta_i - theta_si)/R_si, hence

      U = sum(theta_i - theta_si) / (R_si sum(theta_i - theta_e)).

  It needs only three thermometers, but the difference theta_i - theta_si
  is small (1 to 3 K on an old wall), so a sensor error of a few tenths of
  a kelvin, a draught or a radiator nearby changes the result by tens of
  per cent; the real surface resistance also differs from 0.13 m^2K/W.
  Evaluate whole days: night hours alone are biased low when the heating
  is set back at night, because the warm wall then gives heat to the room.

`synthetic_measurement` produces such a test from a layer assembly and a
climate with the finite-volume model of `homesweethome.transient`, so the
methods can be tried against a wall whose U-value is known. `read_logger`
reads the CSV files of common data loggers (semicolon or comma separated,
decimal comma or point, German or ISO date formats). For files of unknown
layout see `homesweethome.logger`, for the evaluation of a user's own files
`homesweethome.field_data`.

References
----------
ISO 9869-1:2014, Thermal insulation - Building elements - In-situ measurement
of thermal resistance and thermal transmittance - Part 1: Heat flow meter
method, sections 7.2 (average method) and 6.3 (duration).

K. Gaspar, M. Casals, M. Gangolells, "A comparison of standardized
calculation methods for in situ measurements of facades U-value", Energy and
Buildings 130 (2016) 592-599.

M. Teni, H. Krstic, P. Kosinski, "Review and comparison of current
experimental approaches for in-situ measurements of building walls thermal
transmittance", Energy and Buildings 203 (2019) 109417.
"""

import csv
import io
from dataclasses import dataclass
from datetime import datetime

import numpy as np

from .constants import DAY, ISO9869_MIN_DURATION, ISO9869_TOLERANCE, R_SE, R_SI

HOUR = 3600.0


# --- logger files -----------------------------------------------------------------------

_DATE_FORMATS = ("%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M", "%d.%m.%y %H:%M:%S", "%d.%m.%y %H:%M",
                 "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M",
                 "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M")


def _parse_time(text):
    text = text.strip()
    for f in _DATE_FORMATS:
        try:
            return datetime.strptime(text, f)
        except ValueError:
            pass
    raise ValueError(f"unknown date format: {text!r}")


def _number(text, decimal):
    text = text.strip()
    if not text:
        return np.nan
    if decimal == ",":
        text = text.replace(".", "").replace(",", ".") if text.count(",") == 1 else text
    return float(text)


def read_logger(source, columns=None, time_column=0, delimiter=None, decimal=None, skip=0):
    """Read a data logger CSV file into arrays.

    Parameters
    ----------
    source : str or path or file-like
        File name, or an open text file, or the CSV text itself (if it
        contains a line break).
    columns : dict, optional
        {name in the result: column header or index}; by default every
        column but the time column, under its header.
    time_column : int or str
        Column with date and time.
    delimiter, decimal : str, optional
        Detected when not given: ";" with decimal comma is the German
        spreadsheet format, "," with decimal point the international one.
    skip : int
        Lines to skip before the header (logger preambles).

    Returns
    -------
    dict
        "time" (numpy datetime64 array), "t" (seconds since the first
        record) and one float array per column. Empty cells become NaN.
    """
    if hasattr(source, "read"):
        text = source.read()
    elif isinstance(source, str) and "\n" in source:
        text = source
    else:
        with open(source, encoding="utf-8-sig") as f:
            text = f.read()
    lines = text.splitlines()[skip:]
    lines = [ln for ln in lines if ln.strip()]
    header = lines[0]
    if delimiter is None:
        delimiter = ";" if header.count(";") >= max(header.count(","), 1) else ("\t" if "\t" in header else ",")
    rows = list(csv.reader(io.StringIO("\n".join(lines)), delimiter=delimiter))
    head, body = [h.strip() for h in rows[0]], rows[1:]
    if decimal is None:
        sample = " ".join(c for r in body[:20] for i, c in enumerate(r) if i != (head.index(time_column)
                          if isinstance(time_column, str) else time_column))
        decimal = "," if ("," in sample and delimiter != ",") else "."
    tcol = head.index(time_column) if isinstance(time_column, str) else time_column
    if columns is None:
        columns = {h: i for i, h in enumerate(head) if i != tcol}
    idx = {name: (head.index(c) if isinstance(c, str) else c) for name, c in columns.items()}
    times = [_parse_time(r[tcol]) for r in body]
    out = {"time": np.array(times, dtype="datetime64[s]")}
    out["t"] = (out["time"] - out["time"][0]).astype(float)
    for name, i in idx.items():
        out[name] = np.array([_number(r[i], decimal) if i < len(r) else np.nan for r in body])
    return out


def write_logger(path_or_file, data, columns, delimiter=";", decimal=","):
    """Write arrays as a logger CSV in the format `read_logger` reads (German by default)."""
    def fmt(x):
        s = f"{x:.3f}"
        return s.replace(".", decimal)
    own = isinstance(path_or_file, (str, bytes)) or hasattr(path_or_file, "__fspath__")
    f = open(path_or_file, "w", encoding="utf-8", newline="") if own else path_or_file
    try:
        w = csv.writer(f, delimiter=delimiter)
        w.writerow(["Zeit"] + list(columns))
        for k, t in enumerate(data["time"]):
            stamp = t.astype(datetime).strftime("%d.%m.%Y %H:%M")
            w.writerow([stamp] + [fmt(data[c][k]) for c in columns])
    finally:
        if own:
            f.close()


# --- evaluation ---------------------------------------------------------------------

@dataclass
class UMeasurement:
    """Result of an in-situ measurement.

    Attributes
    ----------
    t : ndarray
        Time of each record in s.
    U_running : ndarray
        U-value evaluated from the start up to each record, W/(m^2 K).
    U : float
        Final value.
    duration : float
        Length of the test in s.
    checks : dict
        The criteria of ISO 9869-1, 7.2, each True or False (or None where
        the test is too short to decide): "duration" (at least 72 h),
        "last_day" (final value within 5 % of the value 24 h earlier) and
        "halves" (first and last INT(2 DT/3) days agree within 5 %).
    """

    t: np.ndarray
    U_running: np.ndarray
    U: float
    duration: float
    checks: dict

    @property
    def valid(self):
        """All criteria of ISO 9869-1 are met."""
        return all(v is True for v in self.checks.values())


def _checks(t, R_of, tol):
    duration = t[-1] - t[0]
    checks = {"duration": bool(duration >= ISO9869_MIN_DURATION - 1e-6)}
    k24 = np.searchsorted(t, t[-1] - DAY, side="right") - 1
    if k24 > 0:
        r_end, r_24 = R_of(slice(0, len(t))), R_of(slice(0, k24 + 1))
        checks["last_day"] = bool(abs(r_end/r_24 - 1) <= tol)
    else:
        checks["last_day"] = None
    days = int(2*(duration/DAY)/3)
    if days >= 1:
        first = t < t[0] + days*DAY
        last = t > t[-1] - days*DAY
        r1, r2 = R_of(first), R_of(last)
        checks["halves"] = bool(abs(r1/r2 - 1) <= tol)
    else:
        checks["halves"] = None
    return checks


def average_method(t, q, theta_in, theta_out, surface=True, rsi=R_SI["horizontal"], rse=R_SE,
                   tol=ISO9869_TOLERANCE):
    """U-value from a heat flow meter test by the average method of ISO 9869-1.

    Parameters
    ----------
    t : array
        Time in s (equidistant records, as from a logger).
    q : array
        Heat flux density through the wall, W/m^2, positive from inside to
        outside.
    theta_in, theta_out : array
        Temperatures in degC: the surface temperatures (surface=True) or the
        air temperatures inside and outside (surface=False).
    surface : bool
        With surface temperatures the conventional surface resistances rsi
        and rse are added to the measured resistance.
    rsi, rse : float
        Surface resistances in m^2 K/W.
    tol : float
        Tolerance of the convergence checks.

    Returns
    -------
    UMeasurement
    """
    t, q = np.asarray(t, float), np.asarray(q, float)
    dT = np.asarray(theta_in, float) - np.asarray(theta_out, float)
    extra = rsi + rse if surface else 0.0
    R_run = np.cumsum(dT)/np.where(np.cumsum(q) == 0, np.nan, np.cumsum(q))
    U_run = 1/(R_run + extra)

    def R_of(sel):
        return dT[sel].sum()/q[sel].sum()
    checks = _checks(t, R_of, tol)
    return UMeasurement(t, U_run, float(U_run[-1]), float(t[-1] - t[0]), checks)


def surface_temperature_method(t, theta_i, theta_si, theta_e, rsi=R_SI["horizontal"], mask=None,
                               tol=ISO9869_TOLERANCE):
    """U-value from air and inner surface temperatures alone.

    U = sum(theta_i - theta_si)/(rsi sum(theta_i - theta_e)), over the records
    selected by `mask` (for example the night hours). The checks of ISO 9869-1
    are applied in the same way as for the average method, although the norm
    does not cover this method.
    """
    t = np.asarray(t, float)
    a = np.asarray(theta_i, float) - np.asarray(theta_si, float)
    b = np.asarray(theta_i, float) - np.asarray(theta_e, float)
    m = np.ones_like(t, bool) if mask is None else np.asarray(mask, bool)
    a, b, tm = np.where(m, a, 0.0), np.where(m, b, 0.0), t
    U_run = np.cumsum(a)/(rsi*np.where(np.cumsum(b) == 0, np.nan, np.cumsum(b)))

    def R_of(sel):                       # resistance analogue: 1/U
        return rsi*b[sel].sum()/a[sel].sum()
    checks = _checks(tm, R_of, tol)
    return UMeasurement(t, U_run, float(U_run[-1]), float(t[-1] - t[0]), checks)


# --- synthetic tests ------------------------------------------------------------------

def synthetic_measurement(assembly, t, theta_i, theta_e, solar=None, absorptance=0.6,
                          rsi=None, rse=None, dx=0.01, noise=0.0, noise_q=0.0, offset_si=0.0,
                          spinup=7*DAY, seed=0):
    """Simulated in-situ test on a wall with known layers.

    The wall is integrated with the finite-volume network of
    `homesweethome.transient.assembly_network` (Crank-Nicolson), starting
    `spinup` seconds before t[0] with the first values repeated, so that the
    wall is not in an artificial steady state at the start.

    Parameters
    ----------
    assembly : Assembly
        Homogeneous layers.
    t : array
        Record times in s, equidistant.
    theta_i, theta_e : array or float
        Air temperatures in degC.
    solar : array, optional
        Irradiance on the outer surface in W/m^2; absorbed with `absorptance`.
    rsi, rse : float, optional
        Surface resistances of the real wall (default those of the assembly).
    noise, noise_q : float
        Standard deviation of the random error of each temperature reading
        (K) and of the heat flux reading (relative, e.g. 0.05).
    offset_si : float
        Systematic error of the inner surface sensor in K.
    seed : int
        Seed of the random generator.

    Returns
    -------
    dict
        "t", "time" (datetime64 from 2026-01-01), "theta_i", "theta_e",
        "theta_si", "theta_se", "q" (heat flux density at the inner surface)
        and "U_true".
    """
    from .transient import assembly_network
    t = np.asarray(t, float)
    n = len(t)
    dt = t[1] - t[0]
    ti = np.broadcast_to(np.asarray(theta_i, float), (n,)).copy()
    te = np.broadcast_to(np.asarray(theta_e, float), (n,)).copy()
    sol = np.zeros(n) if solar is None else np.broadcast_to(np.asarray(solar, float), (n,)).copy()
    rsi = assembly.R_si if rsi is None else rsi
    rse = assembly.R_se if rse is None else rse
    net, _ = assembly_network(assembly, dx=dx, rsi=rsi, rse=rse)
    ns = int(round(spinup/dt))
    pad = lambda x: np.r_[np.full(ns, x[:int(round(DAY/dt))].mean()) if ns else [], x]
    # spin-up: repeat the mean of the first day, then the real series
    tt = np.arange(ns + n)*dt
    res = net.simulate(tt, {"i": pad(ti), "e": pad(te)}, {"q_se": pad(absorptance*sol)}, theta=0.5)
    sl = slice(ns, ns + n)
    tsi, tse = res["si"][sl], res["se"][sl]
    q = (ti - tsi)/rsi
    rng = np.random.default_rng(seed)
    out = {"t": t, "time": np.datetime64("2026-01-01T00:00") + np.round(t - t[0]).astype("int64").astype("timedelta64[s]"),
           "theta_i": ti + noise*rng.standard_normal(n),
           "theta_e": te + noise*rng.standard_normal(n),
           "theta_si": tsi + offset_si + noise*rng.standard_normal(n),
           "theta_se": tse + noise*rng.standard_normal(n),
           "q": q*(1 + noise_q*rng.standard_normal(n)),
           "U_true": assembly.U}
    return out
