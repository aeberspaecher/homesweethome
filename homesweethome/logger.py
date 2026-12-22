"""Reading the files of temperature loggers, smart homes and weather services.

`homesweethome.measurement.read_logger` reads one tidy CSV file whose columns
the caller knows. Files from the field are less tidy: every sensor has a file
of its own, a preamble stands above the header, sensors report only when the
value changes, time stamps are in UTC. `read_series` copes with that and guesses
from header and values what a column measures; `interval_means` brings all
series to common intervals.

Understood are delimiters ; , and tab, decimal comma and point, units behind the
number, German, ISO and US dates, date and time in two columns, Unix time, the
long table of the Home Assistant history export (entity_id, state,
last_changed) and the station files of the Deutscher Wetterdienst (MESS_DATUM,
-999 for a missing value).

Time is in seconds since 1970 in Central European standard time (UTC + 1 h).
Stamps with a time zone, Unix time and MESS_DATUM are converted; all others are
taken as they are, so that a logger that follows summer time is one hour off in
summer. Measurements for heating are made in winter.

References
----------
Deutscher Wetterdienst, Climate Data Center: Hourly station observations of
solar radiation and of air temperature for Germany, data set descriptions
(MESS_DATUM, FG_LBERG in J/cm^2 per hour, missing value -999).
"""

import csv
import io
import re
from calendar import timegm
from dataclasses import dataclass, replace

import numpy as np

CET = 3600.0
#: Longest gap in s bridged by interpolation: for a logger with a fixed interval, and for a
#: sensor that reports only changes.
MAX_GAP = 3*3600.0
MAX_GAP_CHANGES = 12*3600.0

_CLOCK = r"(\d{1,2}):(\d{2})(?::(\d{2})(?:[.,]\d+)?)?\s*([AaPp][Mm])?"
_DMY = re.compile(r"^(\d{1,2})([./-])(\d{1,2})[./-](\d{4}|\d{2})(?:[ T,]+" + _CLOCK + r"(?: ?Uhr)?)?$")
_YMD = re.compile(r"^(\d{4})[-./](\d{1,2})[-./](\d{1,2})(?:[ T,]+" + _CLOCK + r"\s*(Z|UTC|[+-]\d{2}:?\d{2})?)?$")
_COMPACT = re.compile(r"^((?:19|20)\d{2})(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])([01]\d|2[0-3]):?([0-5]\d)?$")
_UNIX = re.compile(r"^(1\d{9})(\d{3})?(?:\.\d+)?$")
_TIME_ONLY = re.compile("^" + _CLOCK + "$")
_NUMBER = re.compile(r"^([+-]?[\d.,]*\d(?:[eE][+-]?\d+)?)\s*(?:°?\s?C|K|k?Wh?|MWh|m³|m3|%|W/m²|W/m2)?$")
_MISSING = {"", "-", "--", "nan", "na", "n/a", "null", "none", "unavailable", "unknown", "-999", "-999.0"}


@dataclass
class Series:
    """One measured column.

    Attributes
    ----------
    name : str
        Header of the column (or the entity of a long table).
    t : ndarray
        Time of the records in s since 1970, Central European standard time, ascending.
    v : ndarray
        Values, without missing ones.
    role : str
        Guess of what is measured: "theta_i", "theta_e" (air), "theta_si", "theta_se"
        (surface), "q" (heat flux density), "power", "sun" or "" (not needed).
    unit : str
        Guess of the unit, a key of `POWER_UNITS` or `SUN_UNITS`, else "".
    """

    name: str
    t: np.ndarray
    v: np.ndarray
    role: str = ""
    unit: str = ""


# --- time stamps and numbers ------------------------------------------------------------

def _clock(h, m, s, half):
    h = int(h or 0)
    if half:
        h = h % 12 + (12 if half.lower() == "pm" else 0)
    return 3600*h + 60*int(m or 0) + int(s or 0)


def _stamp(text, month_first=False):
    """Seconds since 1970 of a time stamp; None if it is none."""
    text = text.strip()
    if not text or not text[0].isdigit():
        return None
    try:
        if m := _DMY.match(text):
            d, _, mo, y, *clock = m.groups()
            if month_first:
                d, mo = mo, d
            y = int(y) + (2000 if len(y) == 2 else 0)
            return _day(y, int(mo), int(d)) + _clock(*clock)
        if m := _YMD.match(text):
            y, mo, d, h, mi, s, half, zone = m.groups()
            t = _day(int(y), int(mo), int(d)) + _clock(h, mi, s, half)
            if zone:
                off = 0 if zone in ("Z", "UTC") else (1 if zone[0] == "+" else -1)*(
                    3600*int(zone[1:3]) + 60*int(zone[-2:]))
                t += CET - off
            return t
        if m := _COMPACT.match(text):
            y, mo, d, h, mi = m.groups()
            return _day(int(y), int(mo), int(d)) + _clock(h, mi, 0, None)
        if m := _UNIX.match(text):
            return float(m.group(1)) + CET
    except ValueError:
        pass
    return None


def _day(y, m, d):
    from datetime import date
    return float(timegm(date(y, m, d).timetuple()))


def _is_month_first(cells):
    """US order: a slash date whose second number exceeds 12."""
    return any(m and m.group(2) == "/" and int(m.group(3)) > 12 for m in map(_DMY.match, cells))


def _values(cells):
    """Numbers of a column, NaN where missing or no number; the decimal sign is the last one."""
    out = np.full(len(cells), np.nan)
    for i, c in enumerate(cells):
        c = c.strip()
        if c.lower() in _MISSING:
            continue
        m = _NUMBER.match(c)
        if not m:
            continue
        x = m.group(1)
        if "," in x:
            x = x.replace(",", "") if x.rfind(",") < x.rfind(".") else x.replace(".", "").replace(",", ".")
        try:
            out[i] = float(x)
        except ValueError:
            pass
    return out


# --- what a column is ---------------------------------------------------------------------

#: Units offered for the heating power: factor to W, or a meter in kWh or m^3 of gas.
POWER_UNITS = ("W", "kW", "kWh_meter", "kWh_row", "gas_meter")
#: Units of the solar irradiance with their factor to W/m^2 (J/cm^2 is an hourly sum).
SUN_UNITS = {"W/m2": 1.0, "J/cm2": 1e4/3600.0}

_ROLES = [
    ("", r"vorlauf|rücklauf|ruecklauf|flow.?temp|return|feucht|humid|\brf\b|rf_tu|%|druck|pressure|batter|co2|taupunkt|dew|\brssi|zenit|atmo_|fd_|sd_"),
    ("sun", r"strahl|solar|irradi|global|fg_lberg|shortwave|\bsun\b|sonne"),
    ("q", r"wärmestrom|waermestrom|heat.?flux|wärmefluss|waermefluss|\bq\b|w/m²|w/m2|hfp"),
    ("power", r"leistung|power|wärmemenge|waermemenge|zähler|zaehler|energie|energy|kwh|\[k?w\]|\(k?w\)|\bgas\b|m³|heizung|phi"),
    ("theta_se", r"theta_se|(auß|auss).*(oberfl|wand|surface)|(oberfl|wand|surface).*(auß|auss|out)"),
    ("theta_si", r"theta_si|oberfl|wand|surface"),
    ("theta_e", r"theta_e|auß|auss|outdoor|outside|extern|tt_tu|temperature_2m|garten|balkon"),
    ("theta_i", r"theta_i|innen|raum|room|indoor|temp|zimmer|wohn|schlaf|küche|kueche|bad|flur|büro|buero|kind|°c"),
]


def _guess(name, v):
    """Role and unit of a column from its header, and for a meter from its values."""
    text = name.lower()
    role = next((r for r, pattern in _ROLES if re.search(pattern, text)), "")
    unit = ""
    if role == "sun":
        unit = "J/cm2" if re.search(r"lberg|j/cm", text) else "W/m2"
    if role == "power":
        rising = len(v) > 5 and v[-1] > v[0] and np.all(np.diff(v) >= 0)
        gas = re.search(r"m³|m3|\bgas", text)
        if rising:
            unit = "gas_meter" if gas else "kWh_meter"
        elif "kwh" in text:
            unit = "kWh_row"
        elif re.search(r"kw", text) or (len(v) and np.max(v) < 60 and not re.search(r"\[w\]|\(w\)| w$", text)):
            unit = "kW"
        else:
            unit = "W"
    return role, unit


# --- files ----------------------------------------------------------------------------------

def _delimiter(lines):
    sample = lines[-60:]
    # a decimal comma also counts as a comma, so that sign comes last
    return next((d for d in ";\t," if sum(d in ln for ln in sample) > 0.9*len(sample)), ";")


def read_series(text, name="Datei"):
    """All numeric columns of a logger file.

    Parameters
    ----------
    text : str
        Content of the file.
    name : str
        Name of the file, for error messages and for columns without a header.

    Returns
    -------
    list of Series

    Raises
    ------
    ValueError
        With a message in German, if there is no time column or no numbers.

    Examples
    --------
    >>> s = read_series('''Logger 7
    ... Datum;Uhrzeit;Wohnzimmer °C;Feuchte %
    ... 03.01.2026;12:00;20,5;41
    ... 03.01.2026;12:10;20,7;41''')
    >>> [(x.name, x.role, x.v.tolist()) for x in s]
    [('Wohnzimmer °C', 'theta_i', [20.5, 20.7]), ('Feuchte %', '', [41.0, 41.0])]
    """
    lines = [ln for ln in text.lstrip("\ufeff").splitlines() if ln.strip(" ;,\t")]
    if len(lines) < 2:
        raise ValueError(f"{name}: Die Datei enthält keine Messwerte.")
    rows = list(csv.reader(io.StringIO("\n".join(lines)), delimiter=_delimiter(lines)))
    # the first row with a time stamp starts the data, the row above it is the header
    start = next((i for i, r in enumerate(rows[:200]) if any(_stamp(c) is not None for c in r)), None)
    if start is None:
        raise ValueError(f"{name}: Keine Spalte mit Datum und Uhrzeit gefunden.")
    body = rows[start:]
    n = max(len(r) for r in body[:50])
    head = [c.strip() for c in rows[start - 1]] if start else []
    head += [""]*(n - len(head))
    cols = [[r[i].strip() if i < len(r) else "" for r in body] for i in range(n)]
    low = [h.lower() for h in head]
    if {"entity_id", "state"} <= set(low) and any(k in low for k in ("last_changed", "last_updated")):
        return _long_table(cols, low, name)

    # among several time columns (DWD: also true solar time) the first counts
    k = next(i for i, c in enumerate(body[0]) if _stamp(c) is not None)
    first = _is_month_first(cols[k])
    t = np.array([np.nan if (x := _stamp(c, first)) is None else x for c in cols[k]])
    used = {k}
    if ":" not in body[0][k] and k + 1 < n and _TIME_ONLY.match(cols[k + 1][0]):
        clock = [_TIME_ONLY.match(c) for c in cols[k + 1]]
        t += np.array([_clock(*m.groups()) if m else np.nan for m in clock])
        used.add(k + 1)
    if low[k].startswith("mess_datum"):
        t += CET
    out = []
    for i in range(n):
        if i in used or low[i] == "stations_id" or low[i].startswith("qn_"):    # DWD: station, quality
            continue
        s = _series(head[i] or f"{name}, Spalte {i + 1}", t, _values(cols[i]))
        if s is not None:
            out.append(s)
    if not out:
        raise ValueError(f"{name}: Neben der Zeit steht keine Spalte mit Zahlen.")
    return out


def _series(name, t, v):
    ok = np.isfinite(t) & np.isfinite(v)
    if ok.sum() < 2:
        return None
    t, v = t[ok], v[ok]
    # sorted, one value per time stamp (the last one)
    order = np.argsort(t, kind="stable")
    t, v = t[order], v[order]
    keep = np.r_[np.diff(t) > 0, True]
    t, v = t[keep], v[keep]
    if len(t) < 2:
        return None
    return Series(name, t, v, *_guess(name, v))


def _long_table(cols, low, name):
    """The Home Assistant export: one row per change of any entity."""
    when = cols[low.index("last_changed" if "last_changed" in low else "last_updated")]
    t = np.array([np.nan if (x := _stamp(c)) is None else x for c in when])
    ids, v = np.array(cols[low.index("entity_id")]), _values(cols[low.index("state")])
    out = [s for e in dict.fromkeys(ids.tolist()) if (s := _series(e, t[ids == e], v[ids == e])) is not None]
    if not out:
        raise ValueError(f"{name}: Keine der Entitäten liefert Zahlen.")
    return out


# --- common time steps ------------------------------------------------------------------------

def interval_means(series, edges, hold=False):
    """Mean of a series in each interval, exact for its piecewise linear (or constant) course.

    Parameters
    ----------
    series : Series
    edges : ndarray
        Limits of the intervals in s, n + 1 ascending values.
    hold : bool
        A value of a sensor that reports only changes holds until the next one (heating
        power); otherwise the course between two records is linear.

    Returns
    -------
    ndarray
        n means, NaN where the interval touches a gap (`MAX_GAP`, `MAX_GAP_CHANGES`) or
        lies outside the record.

    Examples
    --------
    >>> s = Series("x", np.array([0.0, 3600.0, 7200.0]), np.array([0.0, 2.0, 2.0]))
    >>> interval_means(s, np.array([0.0, 3600.0, 7200.0])).tolist()
    [1.0, 2.0]
    """
    t, v = series.t, series.v
    d = np.diff(t)
    changes = _reports_changes(t)
    i = np.clip(np.searchsorted(t, edges, side="right") - 1, 0, len(t) - 2)
    x = np.clip(edges, t[0], t[-1]) - t[i]
    if hold and changes:
        C = np.r_[0.0, np.cumsum(v[:-1]*d)][i] + v[i]*x
    else:
        C = np.r_[0.0, np.cumsum(0.5*(v[:-1] + v[1:])*d)][i] + v[i]*x + 0.5*(v[i + 1] - v[i])/d[i]*x**2
    return _masked(np.diff(C)/np.maximum(np.diff(np.clip(edges, t[0], t[-1])), 1e-9), t, edges, changes)


def meter_means(series, edges):
    """Mean increase per second of a meter reading in each interval (NaN as in `interval_means`).

    A meter shows whole steps. Only the records at which it moved are used, so that a step
    of 1 kWh is spread over the time it took. A meter that was reset goes on from there.
    """
    t, v = series.t, np.r_[0.0, np.cumsum(np.maximum(np.diff(series.v), 0.0))]
    moved = np.r_[True, np.diff(v) > 0]
    moved[-1] = True
    return _masked(np.diff(np.interp(edges, t[moved], v[moved]))/np.diff(edges), t, edges, _reports_changes(t))


def _reports_changes(t):
    d = np.diff(t)
    return bool(np.percentile(d, 95) > 3*np.median(d))


def _masked(mean, t, edges, changes):
    d = np.diff(t)
    gap = np.where(d > max(MAX_GAP_CHANGES if changes else MAX_GAP, 1.01*np.median(d)), d, 0.0)
    missing = np.diff(np.interp(edges, t, np.r_[0.0, np.cumsum(gap)])) > 1.0
    slack = np.median(d)
    out = (edges[:-1] < t[0] - slack) | (edges[1:] > t[-1] + slack)
    return np.where(missing | out, np.nan, mean)


def per_row_as_meter(series):
    """A series of amounts per record (kWh in the interval that ends at the stamp) as a meter reading."""
    return replace(series, v=np.r_[0.0, np.cumsum(series.v[1:])])
