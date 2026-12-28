"""Heat emitters: radiators, convectors and underfloor heating.

The heat output of an emitter follows the characteristic of DIN EN 442-2,

    Phi = Phi_n (Delta theta / Delta theta_n)^n,

with the logarithmic mean excess temperature

    Delta theta = (theta_V - theta_R) / ln((theta_V - theta_i)/(theta_R - theta_i)),

the rated output Phi_n at the rating conditions 75/65/20 degC
(Delta theta_n = 49.83 K) and the exponent n (about 1.3 for panel radiators,
1.1 for underfloor heating, whose output is in essence that of DIN EN 1264
for a given floor build-up).

For a given water flow and supply temperature the return temperature follows
from the energy balance Phi = m c_p (theta_V - theta_R) and the
characteristic; `Emitter.outlet` solves both.

Types
-----
`Emitter.radiator` takes the rated output from a data sheet and the typical
exponent of the kind (`RADIATOR_EXPONENT`). Without a data sheet,
`Emitter.panel` (type 10, 11, 21, 22, 33: number of panels and of convector
plates) and `Emitter.sections` (sectional radiator, so many sections of a height
and depth) look up typical catalogue values in ``data/radiators.csv``. The
values of one maker stand for the type; another maker's radiator of the same
size differs by a few per cent. Old data sheets are often rated at 90/70/20
(DIN 4703, DIN 4704): pass that as `rating`.

Heated floors take their output at given water temperatures (`Emitter.underfloor`) or from their
build-up (`Emitter.heated_surface` with `homesweethome.hvac.floor`).

Installation
------------
A cover, furniture in front or a niche that is too tight lowers the output.
`Emitter.installed` applies the factors of `EMITTER_INSTALLATION` (guide
values of a maker's planning documents) to the rated output.

References
----------
DIN EN 442-2:2015, Radiators and convectors, test methods and rating.
DIN EN 1264-2:2021, Water based surface embedded heating and cooling systems.
Recknagel, Taschenbuch für Heizung und Klimatechnik, chapter on emitters.
"""

import csv
import math
from dataclasses import dataclass, replace
from functools import lru_cache
from importlib import resources

import numpy as np
from scipy.optimize import brentq

from ..constants import (CEILING_EXCESS_MAX, CP_WATER, EMITTER_INSTALLATION, EMITTER_LAG, EN442_RATING, FLOOR_EXCESS_MAX, FLOOR_OUTPUT,
                         H_CEILING_HEATED, H_WALL_HEATED,
                         RADIATOR_EXPONENT, RHO_WATER, SECTION_LENGTH, WALL_EXCESS_MAX)

#: German display names of the emitter kinds.
KIND_LABELS = {"plattenheizkoerper": "Plattenheizkörper", "gliederheizkoerper": "Gliederheizkörper",
               "badheizkoerper": "Badheizkörper", "konvektor": "Konvektor",
               "fussbodenheizung": "Fußbodenheizung", "wandheizung": "Wandheizung", "deckenheizung": "Deckenheizung"}
#: Kinds with pipes in a surface of the room (`Emitter.area` is set).
SURFACE_KINDS = ("fussbodenheizung", "wandheizung", "deckenheizung")
#: What the description of an installed radiator adds, by key of `EMITTER_INSTALLATION`.
INSTALLATION_LABELS = {"frei": "", "verkleidung_glieder_offen": "offene Verkleidung", "verkleidung_glieder": "verkleidet",
                       "verkleidung_einreihig": "verkleidet", "verkleidung_einreihig_konvektor": "verkleidet",
                       "verkleidung_mehrreihig": "verkleidet", "moebel_vor_nische": "Möbel davor",
                       "sessel": "Sessel davor", "gardine_duenn": "Gardine davor", "nische_anstossend": "stößt an die Nische"}


_NUMBER = (int, float)


def log_mean_excess(theta_v, theta_r, theta_i):
    """Logarithmic mean excess temperature in K (arithmetic mean for theta_V = theta_R,
    0 if the water is not warmer than the room)."""
    if isinstance(theta_v, _NUMBER) and isinstance(theta_r, _NUMBER) and isinstance(theta_i, _NUMBER):
        # one state: the searches for a flow or a return temperature ask a million times
        a, b = float(theta_v) - theta_i, float(theta_r) - theta_i
        if not (a > 0 and b > 0):
            return 0.0
        return 0.5*(a + b) if abs(a - b) <= 1e-9*max(a, 1.0) else float((a - b)/math.log(a/b))
    a = np.asarray(theta_v, float) - theta_i
    b = np.asarray(theta_r, float) - theta_i
    a, b = np.broadcast_arrays(a, b)
    ok = (a > 0) & (b > 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        lm = (a - b)/np.log(np.where(ok, a, 1.0)/np.where(ok, b, 1.0))
    same = np.abs(a - b) <= 1e-9*np.maximum(np.abs(a), 1.0)
    out = np.where(ok, np.where(same, 0.5*(a + b), lm), 0.0)
    return out if out.ndim else float(out)


DT_N = log_mean_excess(*EN442_RATING)


@lru_cache(maxsize=1)
def radiator_catalogue():
    """Typical rated outputs (75/65/20) by type and size, from ``data/radiators.csv``.

    Returns
    -------
    tuple of dict
        kind, type ("" for sectional radiators), height and depth in m (depth
        None for panels), unit ("m" of length or "glied"), phi_n in W per unit,
        n (typical value of the kind where the source gives none), source.
    """
    text = (resources.files("homesweethome")/"data"/"radiators.csv").read_text(encoding="utf-8")
    out = []
    for r in csv.DictReader(text.splitlines()):
        out.append({"kind": r["kind"], "type": r["type"], "height": float(r["height"]),
                    "depth": float(r["depth"]) if r["depth"] else None, "unit": r["unit"],
                    "phi_n": float(r["phi_n"]),
                    "n": float(r["n"]) if r["n"] else RADIATOR_EXPONENT[r["kind"]],
                    "source": r["source"]})
    return tuple(out)


def _at_height(rows, height, what):
    """Rated output per unit and exponent, linear in the height between catalogue rows."""
    rows = sorted(rows, key=lambda r: r["height"])
    h = [r["height"] for r in rows]
    if not h[0] - 1e-9 <= height <= h[-1] + 1e-9:
        raise ValueError(f"{what}: height {height:g} m outside the catalogue ({h[0]:g} to {h[-1]:g} m); "
                         "give phi_n from the data sheet")
    return (float(np.interp(height, h, [r["phi_n"] for r in rows])),
            float(np.interp(height, h, [r["n"] for r in rows])))


def floor_output(excess):
    """Heat output of a warm floor in W/m^2 for its mean surface excess in K (DIN EN 1264-2).

    >>> round(floor_output(9.0))
    100
    """
    c, m = FLOOR_OUTPUT
    return c*excess**m


#: Largest output of a floor in the occupied zone, W/m^2 (9 K surface excess).
FLOOR_OUTPUT_MAX = floor_output(FLOOR_EXCESS_MAX)
#: Largest output of heated surfaces, W/m^2.
SURFACE_OUTPUT_MAX = {"fussbodenheizung": FLOOR_OUTPUT_MAX, "wandheizung": H_WALL_HEATED*WALL_EXCESS_MAX,
                      "deckenheizung": H_CEILING_HEATED*CEILING_EXCESS_MAX}


@dataclass
class Emitter:
    """A heat emitter with the characteristic Phi = Phi_n (dT/dT_n)^n.

    Attributes
    ----------
    phi_n : float
        Rated output in W at the rating excess temperature `dt_n`.
    n : float
        Exponent of the characteristic.
    dt_n : float
        Rating log mean excess temperature in K (EN 442: 49.83 K).
    name : str
    kind : str
        Key of `RADIATOR_EXPONENT`: plattenheizkoerper, gliederheizkoerper,
        badheizkoerper, konvektor, fussbodenheizung, wandheizung or deckenheizung.
    label : str
        Type and size for display, e.g. "Typ 22, 600 × 1400 mm".
    area : float, optional
        Heated area in m^2 of a floor, wall or ceiling (`SURFACE_KINDS`).
    spacing : float
        Pipe spacing in m of a heated surface, for the length of the loops.
    height, length : float, optional
        Size in m, where it is known (panel and sectional radiators).
    situation : str
        Key of `EMITTER_INSTALLATION` if the output is reduced by the installation.
    factor : float
        Factor of the installation contained in phi_n.
    type : str
        Type of a panel radiator ("22"), "" if not known.
    buildup : homesweethome.hvac.floor.FloorBuildup, optional
        Build-up of a heated floor, wall or ceiling, if the output comes from it.
    assembly : str
        Key of the assembly a heated wall or ceiling lies on; "" for the outer walls or the ceiling of the room.
    """

    phi_n: float
    n: float = 1.3
    dt_n: float = DT_N
    name: str = ""
    kind: str = "plattenheizkoerper"
    label: str = ""
    area: float = None
    spacing: float = 0.15
    height: float = None
    length: float = None
    situation: str = ""
    factor: float = 1.0
    type: str = ""
    buildup: object = None
    assembly: str = ""

    @classmethod
    def radiator(cls, phi_n, kind="plattenheizkoerper", name="", n=None, rating=EN442_RATING, label=""):
        """Radiator with the rated output of its data sheet.

        `n` defaults to the typical exponent of the kind. `rating` gives the
        temperatures (supply, return, room) that phi_n holds for, if not 75/65/20.

        >>> r = Emitter.radiator(1000.0, rating=(90, 70, 20))    # old data sheet
        >>> round(r.phi_n)
        795
        """
        if kind not in RADIATOR_EXPONENT:
            raise ValueError(f"unknown emitter kind {kind!r}; known: {sorted(RADIATOR_EXPONENT)}")
        n = RADIATOR_EXPONENT[kind] if n is None else float(n)
        phi = float(phi_n)*(DT_N/log_mean_excess(*rating))**n
        return cls(phi, n, DT_N, name, kind, label)

    @classmethod
    def panel(cls, type, height, length, name=""):
        """Panel radiator of a type ("10", "11", "21", "22", "33"), height and length in m.

        >>> Emitter.panel(22, 0.6, 1.0).phi_n
        1709.0
        """
        rows = [r for r in radiator_catalogue() if r["kind"] == "plattenheizkoerper" and r["type"] == str(type)]
        if not rows:
            types = sorted({r["type"] for r in radiator_catalogue() if r["type"]})
            raise ValueError(f"unknown panel radiator type {type!r}; known: {', '.join(types)}")
        phi, n = _at_height(rows, height, f"Typ {type}")
        return cls(phi*length, n, DT_N, name, "plattenheizkoerper",
                   f"Typ {type}, {1000*height:.0f} × {1000*length:.0f} mm", height=height, length=length,
                   type=str(type))

    @classmethod
    def sections(cls, height, depth, count, name=""):
        """Sectional radiator (steel) of `count` sections, height and depth in m."""
        rows = [r for r in radiator_catalogue()
                if r["kind"] == "gliederheizkoerper" and abs(r["depth"] - depth) < 1e-6]
        if not rows:
            depths = sorted({r["depth"] for r in radiator_catalogue() if r["depth"]})
            raise ValueError(f"no sectional radiator of depth {depth!r} m; known: {depths}")
        phi, n = _at_height(rows, height, f"Gliederheizkörper {1000*depth:.0f} mm")
        return cls(phi*count, n, DT_N, name, "gliederheizkoerper",
                   f"{count} Glieder {1000*height:.0f} × {1000*depth:.0f} mm", height=height, length=SECTION_LENGTH*count)

    @classmethod
    def from_design(cls, phi, theta_v, theta_r, theta_i=20.0, n=1.3, name=""):
        """Emitter that gives phi (W) at the design temperatures theta_v/theta_r/theta_i."""
        dt = log_mean_excess(theta_v, theta_r, theta_i)
        return cls(phi*(DT_N/dt)**n, n, DT_N, name)

    @classmethod
    def underfloor(cls, area, q_design=50.0, theta_v=35.0, theta_r=28.0, theta_i=20.0, name="",
                   spacing=0.15, kind="fussbodenheizung"):
        """Underfloor heating (or another of `SURFACE_KINDS`) of `area` m^2 giving q_design W/m^2 at the design temperatures."""
        e = cls.from_design(q_design*area, theta_v, theta_r, theta_i, RADIATOR_EXPONENT[kind], name)
        e.kind, e.area, e.spacing = kind, float(area), spacing
        e.label = f"{area:g} m² {KIND_LABELS[kind]}"
        return e

    @classmethod
    def heated_surface(cls, area, buildup, name="", assembly=""):
        """Heated floor, wall or ceiling of `area` m^2 with the output of its build-up (`hvac.floor`).

        >>> from homesweethome.hvac.floor import FloorBuildup
        >>> e = Emitter.heated_surface(20.0, FloorBuildup(covering="parkett"))
        >>> round(e.required_supply(1000.0, spread=5.0), 1), round(e.lag, 1)
        (36.5, 7.5)
        """
        from .floor import Q_FIT
        n = buildup.exponent
        e = cls(Q_FIT*area*(DT_N/buildup.excess(Q_FIT))**n, n, DT_N, name, buildup.kind, f"{area:g} m² {KIND_LABELS[buildup.kind]}")
        e.area, e.spacing, e.buildup, e.assembly = float(area), buildup.spacing, buildup, assembly
        return e

    @property
    def lag(self):
        """Time constant with which the output follows the water, h: of the build-up, else typical of the kind."""
        return EMITTER_LAG[self.kind] if self.buildup is None else self.buildup.lag

    @property
    def output_max(self):
        """Largest output of a heated surface in W/m^2 at the limit of its temperature (`SURFACE_OUTPUT_MAX`), None for others."""
        return SURFACE_OUTPUT_MAX.get(self.kind)

    def installed(self, situation):
        """The emitter with its output reduced by the installation.

        `situation` is a key of `EMITTER_INSTALLATION` ("frei",
        "verkleidung_einreihig", "moebel_vor_nische", ...) or a factor.

        >>> round(Emitter.radiator(2000.0).installed("moebel_vor_nische").phi_n)
        1700
        >>> Emitter.panel(22, 0.6, 1.0).installed("moebel_vor_nische").description
        'Typ 22, 600 × 1000 mm, Möbel davor'
        """
        if isinstance(situation, str):
            if situation not in EMITTER_INSTALLATION:
                raise ValueError(f"unknown installation {situation!r}; known: {sorted(EMITTER_INSTALLATION)}")
            f = EMITTER_INSTALLATION[situation]
        else:
            f = float(situation)
            if not 0 < f <= 1:
                raise ValueError("installation factor must be in (0, 1]")
        note = INSTALLATION_LABELS.get(situation, "" if f == 1 else f"nur {100*f:.0f} % Leistung")
        label = f"{self.description}, {note}" if note else self.label
        return replace(self, phi_n=self.phi_n*f, label=label, factor=self.factor*f,
                       situation=situation if isinstance(situation, str) else "")

    @property
    def description(self):
        """Kind and size for display."""
        return self.label or KIND_LABELS[self.kind]

    def output(self, theta_v, theta_r, theta_i=20.0):
        """Heat output in W for supply and return temperature."""
        dt = log_mean_excess(theta_v, theta_r, theta_i)
        return self.phi_n*((max(dt, 0.0) if isinstance(dt, float) else np.maximum(dt, 0.0))/self.dt_n)**self.n

    def output_mean(self, theta_mean, theta_i=20.0):
        """Heat output in W for an arithmetic mean water temperature (approximation)."""
        return self.phi_n*(np.maximum(theta_mean - theta_i, 0.0)/self.dt_n)**self.n

    def outlet(self, theta_in, flow, theta_i=20.0):
        """Return temperature and output for a volume flow (m^3/s) and inlet temperature.

        Returns
        -------
        theta_out, phi : float
        """
        if theta_in <= theta_i + 1e-9 or flow <= 0:
            return (theta_in if flow > 0 else theta_i), 0.0
        W = RHO_WATER*CP_WATER*flow

        def f(theta_out):
            return W*(theta_in - theta_out) - self.output(theta_in, theta_out, theta_i)

        lo = theta_i + 1e-9*(theta_in - theta_i)
        if f(lo) <= 0:                      # a trickle leaves at room temperature
            return theta_i, W*(theta_in - theta_i)
        theta_out = brentq(f, lo, theta_in - 1e-12, xtol=1e-10)
        return theta_out, W*(theta_in - theta_out)

    def required_supply(self, phi, theta_i=20.0, spread=None, flow=None):
        """Supply temperature in degC needed for the output phi.

        Give either the spread theta_V - theta_R in K or the volume flow in m^3/s.
        """
        if phi <= 0:
            return theta_i
        if flow is not None:
            spread = phi/(RHO_WATER*CP_WATER*flow)
        if spread is None:
            raise ValueError("give spread or flow")

        def f(theta_v):
            return self.output(theta_v, theta_v - spread, theta_i) - phi

        return brentq(f, theta_i + spread + 1e-9, 200.0, xtol=1e-8)

    def required_return(self, phi, theta_v, theta_i=20.0):
        """Return temperature in degC at which the emitter gives phi with the supply theta_v.

        This fixes the water flow a room needs: a generous radiator sends the
        water back cold and needs little of it (a far too large one at room
        temperature, theta_i). Returns None if phi exceeds
        the output at theta_R = theta_V (endless flow).
        """
        if phi <= 0:
            return theta_i
        if theta_v <= theta_i or self.output(theta_v, theta_v, theta_i) <= phi:
            return None
        lowest = theta_i + 1e-9*(theta_v - theta_i)
        if self.output(theta_v, lowest, theta_i) >= phi:
            return theta_i
        return brentq(lambda t: self.output(theta_v, t, theta_i) - phi, lowest, theta_v, xtol=1e-9)

    def design_flow(self, theta_v, theta_r, theta_i=20.0):
        """Volume flow in m^3/s at the given temperatures."""
        return self.output(theta_v, theta_r, theta_i)/(RHO_WATER*CP_WATER*(theta_v - theta_r))
