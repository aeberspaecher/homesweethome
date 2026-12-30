"""Moisture of a wall with interior insulation over several years.

Interior insulation makes the old wall colder and slows its drying to the
room. Whether the wall gets wetter from year to year depends on the driving
rain as much as on the insulation. `LongRun` puts the question to
`homesweethome.hygrothermal` (DIN EN 15026) with an ordinary year repeated,
for three cases side by side:

* "heute": the wall as it is,
* "innen": the same wall with the interior insulation,
* "trocken": the insulated wall without driving rain. The difference to
  "innen" is the share of the rain, which a better facade could take away.

The wall as it is runs first, until an ordinary year repeats itself
(`LongRun.settled`). Then the insulation goes on that wall, with the water it
holds, and "innen" and "trocken" count their years from there. The page of
the Hauslabor computes year by year (`LongRun.advance`), so that it can show
the progress and go on later.

Assumptions: the outside follows the sol-air temperature, the inside
DIN EN 15026 Annex C; new layers start at 80 % relative humidity; plasters
without measured data take `PLASTER_W80` and `PLASTER_WF` and a water
absorption by `FACADES`; vertically perforated brick takes the values of
solid brick (`STAND_IN`). Masonry without data is refused, since a wall that
takes up no rain would look safe. Joints, cracks, beam ends and
frost are not modelled.

Assessment (`verdict`): the relative humidity where the insulation meets the
old wall, in the last year. Up to 80 % nothing grows, above 95 % the usual limit
behind interior insulation is passed (WTA-Merkblatt 6-5 as quoted by the
guides below); between them only mineral materials without wood, gypsum or
wallpaper are safe. The change of the yearly mean water content between the last two years
tells whether the wall still gets wetter.

References
----------
DIN EN 15026:2007-07; DIN 4108-3:2018-10 (water-repellent plaster: w <= 0.5 kg/(m^2 h^0.5)).
WTA-Merkblatt 6-5:2014: Innendämmung nach WTA II, Nachweis von
Innendämmsystemen mittels numerischer Berechnungsverfahren.
TU Dresden: In2EuroBuild, Leitfaden II, Fassadensanierung und Innendämmung (95 % limit).
Ein Luxemburger Leitfaden für die Planung von Innendämmprojekten durch
Messungen und Simulationen, Universität Luxemburg, orbilu 10993/65905
(95 % and 80 %; w of historic lime plaster 1 to 10 kg/(m^2 h^0.5)).

Examples
--------
>>> run = LongRun(example_wall("beispiel_ziegel_36"), system="calciumsilikat", thickness=0.06)
>>> round(run.walls["heute"].U, 2), round(run.walls["innen"].U, 2)
(1.48, 0.6)
"""

from dataclasses import replace

import numpy as np

from .assembly import Assembly, Layer
from .climate import standard_year, with_rain
from .constants import ALPHA_SOLAR, DRIVING_RAIN_COEFFICIENT, R_SE_MOISTURE, RAIN_ANNUAL_DE
from .hygrothermal import Hygric, indoor_climate, load_hygric, simulate
from .materials import default_db
from .moisture import saturation_pressure

#: Moisture content of plaster at 80 % and at free saturation, kg/m^3 (assumption).
PLASTER_W80, PLASTER_WF = 30.0, 240.0
#: Outer surface: label and water absorption w in kg/(m^2 h^0.5). 0.5 is the
#: limit for water-repellent plaster in DIN 4108-3, 3 a middle value for old
#: lime plaster (1 to 10, Luxembourg guide). None: bare masonry.
FACADES = {"putz_dicht": ("Putz, intakt und wasserabweisend", 0.5),
           "putz_alt": ("alter, saugender Putz", 3.0),
           "sicht": ("unverputztes Mauerwerk", None)}
#: Interior insulation systems: label and layers from the room outwards;
#: None is the thickness of the insulation.
SYSTEMS = {
    "calciumsilikat": ("Calciumsilikat, verputzt", [("kalkputz", 0.005), ("calciumsilikat", None)]),
    "holzfaser": ("Holzfaserplatte, verputzt", [("kalkputz", 0.010), ("holzfaser_040", None)]),
    "mw_bremse": ("Mineralwolle mit Dampfbremse (s_d 2 m)",
                  [("gipskarton", 0.0125), ("dampfbremse_2", 0.0005), ("mineralwolle_035", None)]),
    "mw_offen": ("Mineralwolle ohne Dampfbremse", [("gipskarton", 0.0125), ("mineralwolle_035", None)]),
    "eps": ("Styropor (EPS) mit Gipskarton", [("gipskarton", 0.0125), ("eps_035", None)]),
}
#: Walls to try when the file knows no layers: label and layers.
EXAMPLES = {
    "beispiel_ziegel_24": ("Beispiel: Vollziegel 24 cm, verputzt",
                           [("gipsputz", 0.015), ("vollziegel", 0.24), ("kalkzementputz", 0.02)]),
    "beispiel_ziegel_36": ("Beispiel: Vollziegel 36,5 cm, verputzt",
                           [("gipsputz", 0.015), ("vollziegel", 0.365), ("kalkzementputz", 0.02)]),
    "beispiel_ks_24": ("Beispiel: Kalksandstein 24 cm, verputzt",
                       [("gipsputz", 0.015), ("ks_1800", 0.24), ("kalkzementputz", 0.02)]),
}
#: Materials that take the hygric data of a similar one.
STAND_IN = {"hlz_1400": "vollziegel"}
#: Exposure of the wall: factor on the driving rain coefficient (assumption; the
#: coefficients at real buildings range from 0.3 to 3.7 times the usual one).
EXPOSURE = {"geschuetzt": 0.5, "normal": 1.0, "frei": 2.0}
AZIMUTH = {"N": 0, "NE": 45, "E": 90, "SE": 135, "S": 180, "SW": 225, "W": 270, "NW": 315}
#: Relative humidity behind the insulation: no growth below, usual limit.
PHI_SAFE, PHI_LIMIT = 0.80, 0.95
#: Change of the yearly mean water content that counts as a trend: kg/m^2 and
#: share of the water content.
TREND = (0.2, 0.02)
#: Longest run of the wall as it is, years.
SETTLE_YEARS = 12
CASES = ("heute", "innen", "trocken")
#: Categories without hygric data that really take up next to no water.
_DRY = ("Dämmstoffe", "Bahnen und Folien", "Platten")


def example_wall(key):
    """One of the walls in `EXAMPLES`."""
    db = default_db()
    return Assembly([Layer(db[k], d) for k, d in EXAMPLES[key][1]], name=EXAMPLES[key][0])


def _material(layer):
    return layer.parts[0][0]


def default_facade(wall):
    """Key of `FACADES` that fits the outermost layer."""
    return "sicht" if _material(wall.layers[-1]).category == "Mauerwerk" else "putz_dicht"


def with_facade(wall, facade):
    """The wall with a plaster outside, or without one for "sicht"."""
    layers = list(wall.layers)
    plaster = _material(layers[-1]).category.startswith("Putz")
    if facade == "sicht":
        while len(layers) > 1 and _material(layers[-1]).category.startswith("Putz"):
            layers.pop()
        if _material(layers[-1]).category != "Mauerwerk":
            raise ValueError("Unter dem Putz liegt hier kein Mauerwerk. Bitte einen Putz als Außenseite wählen.")
    elif not plaster:
        layers.append(Layer(default_db()["kalkzementputz"], 0.02))
    return replace(wall, layers=layers)


def hygric_data(wall, facade):
    """`Hygric` per layer index of the wall, and notes on assumed values."""
    data, out, notes = load_hygric(), {}, []
    last = len(wall.layers) - 1
    for k, layer in enumerate(wall.layers):
        m = _material(layer)
        if k == last and FACADES[facade][1] is not None:
            out[k] = Hygric(PLASTER_W80, PLASTER_WF, FACADES[facade][1]/60, source="Annahme")
        elif m.key in data and (data[m.key].A > 0 or m.category in _DRY):
            out[k] = data[m.key]
        elif m.key in STAND_IN:
            out[k] = data[STAND_IN[m.key]]
            notes.append(f"{m.name}: gerechnet mit den Feuchtewerten von {default_db()[STAND_IN[m.key]].name}")
        elif m.category.startswith("Putz"):
            w = FACADES["putz_alt" if m.key == "kalkputz" else "putz_dicht"][1]
            out[k] = Hygric(PLASTER_W80, PLASTER_WF, w/60, source="Annahme")
        elif m.category not in _DRY:
            raise ValueError(f"Für {m.name} fehlen Feuchtewerte (Speicherung, Saugfähigkeit). Damit ließe sich nicht "
                             "sagen, wie viel Regen die Wand aufnimmt. Zum Ausprobieren gibt es Beispielwände.")
    # equal data must be the same object: `simulate` tells materials apart by identity
    return out, notes


class LongRun:
    """Three cases of a wall, advanced year by year.

    Parameters
    ----------
    wall : Assembly
        The wall as it is, of continuous layers.
    system : str
        Key of `SYSTEMS`.
    thickness : float
        Thickness of the insulation, m.
    facade : str, optional
        Key of `FACADES`; default by the outermost layer.
    orientation : str
        Side the wall faces, "N", "NE" ... "NW".
    exposure : str
        Key of `EXPOSURE`.
    rain : float
        Precipitation in mm per year.
    load : str
        Moisture load of the rooms, "normal" or "high" (`indoor_climate`).
    climate : str
        Kind of `homesweethome.climate.standard_year`.

    Attributes
    ----------
    walls : dict
        `Assembly` per case.
    years : dict
        Years computed so far per case.
    driving_rain : float
        Driving rain on the wall, kg/m^2 per year.
    """

    def __init__(self, wall, system="calciumsilikat", thickness=0.06, facade=None, orientation="W",
                 exposure="normal", rain=RAIN_ANNUAL_DE, load="normal", climate="mittel"):
        if not wall.homogeneous or any(la.is_air for la in wall.layers):
            raise ValueError("Diese Rechnung braucht eine Wand aus durchgehenden Schichten ohne Luftschicht.")
        if not 0.01 <= thickness <= 0.30:
            raise ValueError("Die Dämmung muss zwischen 1 und 30 cm dick sein.")
        if not 0 <= rain <= 3000:
            raise ValueError("Der Niederschlag muss zwischen 0 und 3000 mm im Jahr liegen.")
        self.facade = facade or default_facade(wall)
        old = with_facade(wall, self.facade)
        db = default_db()
        inner = [Layer(db[k], thickness if d is None else d) for k, d in SYSTEMS[system][1]]
        new = replace(old, layers=[*inner, *old.layers])
        self.n_inner = len(inner)
        self.walls = {"heute": old, "innen": new, "trocken": new}
        hyg_old, self.notes = hygric_data(old, self.facade)
        hyg_new, _ = hygric_data(new, self.facade)
        self._hygric = {"heute": hyg_old, "innen": hyg_new, "trocken": hyg_new}

        c = with_rain(standard_year(climate), rain)
        az = AZIMUTH[orientation]
        self._te = c.theta_e + ALPHA_SOLAR*R_SE_MOISTURE*c.on_surface(90, az)
        # the vapour pressure of the air stays that of the climate
        self._fe = c.phi_e*saturation_pressure(c.theta_e)/saturation_pressure(self._te)
        self._ti, self._fi = indoor_climate(c.theta_e, load)
        self._rain = c.driving_rain(az, DRIVING_RAIN_COEFFICIENT*EXPOSURE[exposure])
        self.driving_rain = float(self._rain.sum())
        self.years = dict.fromkeys(CASES, 0)
        self._runs = {k: [] for k in CASES}

    @property
    def settled(self):
        """True when the wall as it is repeats its year (or after `SETTLE_YEARS`)."""
        n = self.years["heute"]
        return n >= SETTLE_YEARS or n > 1 and self.summary("heute")["trend"] == "gleich"

    def _end(self, runs):
        """Moisture content to go on with; for the wall as it is, extrapolated to its steady cycle.

        The yearly changes of a wall that fills or dries form nearly a
        geometric series. Every third year its sum is added cell by cell
        (Aitken), which saves many years; the years after it show whether the
        wall has settled.
        """
        w = runs[-1].w[-1]
        if runs is self._runs["heute"] and len(runs) % 3 == 0 and not self.settled:
            c1, c2 = (float(((r.w[-1] - r.w[0])*r.dx).sum()) for r in runs[-2:])
            q = c2/c1 if c1 else 0.0
            if 0 < q < 0.9:
                wf = [self._hygric["heute"][k].wf if k in self._hygric["heute"] else np.inf for k in runs[-1].layer]
                w = np.clip(w + (w - runs[-1].w[0])*q/(1 - q), 0.2*w, np.maximum(w, 0.95*np.array(wf)))
        return w

    def advance(self, case):
        """Compute one more year of a case (first the wall as it is, until it has settled)."""
        if case != "heute":
            while not self.settled:
                self.advance("heute")
        wall, runs = self.walls[case], self._runs[case]
        dx = [0.01]*(len(wall.layers) - 1) + [0.01 if self.facade == "sicht" else 0.002]
        start = {"phi0": 0.8, "theta0": 10.0}
        if runs:
            start = {"w0": self._end(runs), "theta0": runs[-1].theta[-1]}
        elif case != "heute":
            # the old wall as it stands, the new layers at 80 %
            first = simulate(wall, 20.0, 0.5, 0.0, 0.8, hygric=self._hygric[case], dx=dx, steps=1, phi0=0.8)
            old, new = self._runs["heute"][-1], first.layer < self.n_inner
            w0, t0 = first.w[0].copy(), np.full(len(new), 15.0)
            w0[~new], t0[~new] = old.w[-1], old.theta[-1]
            start = {"w0": w0, "theta0": t0}
        runs.append(simulate(wall, self._ti, self._fi, self._te, self._fe, hygric=self._hygric[case],
                             rain=self._rain if case != "trocken" else 0.0, dx=dx, store_every=24,
                             tolerance=1e-4, **start))
        self.years[case] += 1

    def series(self, case):
        """Daily values of a case.

        Returns
        -------
        dict of ndarray
            phi, theta: at the inner surface of the old wall, behind the
            insulation; water: of the whole wall, kg/m^2.
        """
        runs = self._runs[case]
        i = int(np.argmax(runs[0].layer == (0 if case == "heute" else self.n_inner)))
        return {"phi": np.concatenate([np.minimum(r.phi[1:, i], 1.0) for r in runs]),
                "theta": np.concatenate([r.theta[1:, i] for r in runs]),
                "water": np.concatenate([r.total_water()[1:] for r in runs])}

    def summary(self, case):
        """Key figures of the last year.

        Returns
        -------
        dict
            phi_max, days_safe (days above `PHI_SAFE`), days_limit (above
            `PHI_LIMIT`), days_frost (above the limit and below 0 degC), water_mean (kg/m^2), change (of the
            yearly mean against the year before, None after one year), trend
            ("nasser", "trockener", "gleich" or None), level (0 below
            `PHI_SAFE`, 1 between, 2 above `PHI_LIMIT`).
        """
        s = self.series(case)
        phi, water = s["phi"][-365:], s["water"]
        mean = water[-365:].mean()
        change = trend = None
        if self.years[case] > 1:
            change = float(mean - water[-730:-365].mean())
            small = max(TREND[0], TREND[1]*mean)
            trend = "nasser" if change > small else "trockener" if change < -small else "gleich"
        top = float(phi.max())
        return {"phi_max": top, "days_safe": int((phi > PHI_SAFE).sum()), "days_limit": int((phi > PHI_LIMIT).sum()),
                "days_frost": int(((phi > PHI_LIMIT) & (s["theta"][-365:] < 0)).sum()),
                "water_mean": float(mean), "change": change, "trend": trend,
                "level": 2 if top > PHI_LIMIT else 1 if top > PHI_SAFE else 0}

    def verdict(self):
        """"kritisch" above the limit, "offen" while the wall still gets wetter, else "bedingt" or "gut"."""
        s = self.summary("innen")
        if s["level"] == 2:
            return "kritisch"
        if s["trend"] in ("nasser", None):
            return "offen"
        return "bedingt" if s["level"] else "gut"

    def profile(self, case):
        """Relative humidity through the wall in the last year.

        Returns
        -------
        dict
            x (m from the inside), lo, hi (lowest and highest daily value),
            layers (name, d, colour, new for the interior insulation).
        """
        from .plotting import _colour
        r = self._runs[case][-1]
        phi = np.minimum(r.phi[1:], 1.0)
        n = 0 if case == "heute" else self.n_inner
        return {"x": r.x, "lo": phi.min(axis=0), "hi": phi.max(axis=0),
                "layers": [{"name": _material(la).name, "d": la.d, "colour": _colour(_material(la)), "new": k < n}
                           for k, la in enumerate(self.walls[case].layers)]}
