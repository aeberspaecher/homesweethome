"""Moisture of a timber roof over several years.

A roof that is tight outside dries only to the room, driven by the sun on its
membrane. The Glaser method knows no sun, and the rules of
`homesweethome.tight_roof` only tell whether a simulation is needed. This
module is that simulation: `roof_years` repeats an ordinary year in
`homesweethome.hygrothermal` until the roof repeats itself, and holds the
moisture of the timber against the limits.

What acts on the roof:

- outside, the air temperature shifted by the sun and by the long-wave loss to
  the sky, theta_e + R_se (a G - eps dL) (`outer_temperature`). At night the
  membrane is colder than the air, which counts as much as the sun by day;
- inside, the indoor climate of DIN EN 15026, Annex C;
- room air through leaks, driven by the buoyancy of the heated air column
  (`leak_flow`, infiltration model of WTA 6-2). It leaves its water on the first layer
  outside the insulation.

The section with the largest share of the area is computed, as a rule the one
between the rafters. Its sheathing is the timber at risk. The rafters themselves,
heat and vapour that flow from them sideways, rain, snow and ventilated
cavities are not modelled.

Assessment (`RoofYears.summary`), for the last year: the moisture content of
every layer of wood against `constants.WOOD_MOISTURE_MAX`, and the daily
humidity of the 10 mm next to the insulation against the limit line for wood
decay, 95 % at 0 degC to 86 % at 30 degC (WTA 6-8).

Many inputs are uncertain. `roof_range` therefore computes a favourable, a
middle and an unfavourable case. `RoofCases` holds the last two, advances them year by year
for a page and gives a verdict.

References
----------
Holzforschung Austria: Handlungsleitfaden hygrothermische Simulation, 2024
(limits, leak classes, WTA 6-2 and 6-8 as quoted there).
H. M. Künzel, D. Zirkelbach, B. Schafaczek: Berücksichtigung der Wasserdampfkonvektion
bei der Feuchteschutzbeurteilung von Holzkonstruktionen, Fraunhofer IBP.
D. Kehl, H. Künzel: Außen dampfdichte Steildächer, die neue quadriga 2/2016.

Examples
--------
>>> from homesweethome.materials import default_db
>>> from homesweethome.assembly import Assembly, Layer
>>> db = default_db()
>>> roof = Assembly([Layer(db[k], d) for k, d in [("gipskarton", 0.0125), ("dampfbremse_var", 0.0002),
...                  ("mineralwolle_035", 0.2), ("nadelholz", 0.024), ("bitumenbahn", 0.005)]], heat_flow="up")
>>> run = roof_years(roof, absorptance=0.8, years=2)
>>> run.years, run.summary()["wood"][0]["name"]
(2, 'Nadelholz (Fichte/Kiefer)')
"""

from dataclasses import dataclass, field, replace

import numpy as np

from .assembly import Assembly, Layer
from .climate import standard_year
from .constants import (ALPHA_SOLAR, Q50_COMPONENT, R_SE, R_SI_MOISTURE, SD_HUMIDITY, SD_HUMIDITY_NEW,
                        SD_HUMIDITY_WORST, SOLID_WOOD, T_ZERO_CELSIUS, WOOD_DECAY_LINE, WOOD_MOISTURE_MAX)
from .glaser import glaser, is_wood
from .hygrothermal import indoor_climate, load_hygric, simulate, wood_hygric
from .materials import default_db
from .moisture import saturation_pressure
from .tight_roof import tight_layer

AZIMUTH = {"N": 0, "NE": 45, "E": 90, "SE": 135, "S": 180, "SW": 225, "W": 270, "NW": 315}
#: Long-wave emissivity of roofing.
EMISSIVITY = 0.9
#: Density of the outside air (kg/m^3) and gravity (m/s^2) in the buoyancy of WTA 6-2.
RHO_OUT, GRAVITY = 1.3, 9.81
#: Humidity of all layers at the start.
PHI_START = 0.8
#: A roof has settled when the highest water content of the year changes by less than this share.
SETTLED = 0.01
#: Shortest and longest run, years.
YEARS = (5, 12)
#: Depth of the wood at risk next to the insulation, m.
DECAY_DEPTH = 0.010
#: The three cases of `roof_range`: label, change of the absorptance, steps in the leak class, retarder.
CASES = {"guenstig": (0.1, -1, SD_HUMIDITY_NEW), "mittel": (0.0, 0, SD_HUMIDITY), "unguenstig": (-0.1, 1, SD_HUMIDITY_WORST)}

#: Wood based materials without hygric data -> material whose data are used, scaled with the density.
STAND_IN = {"brettsperrholz": "nadelholz", "holzfaser_udp": "holzfaser_038", "holzfaser_einblas_040": "holzfaser_038",
            "hanf_040": "zellulose_040", "flachs_040": "zellulose_040", "seegras_045": "zellulose_040",
            "schafwolle_040": "zellulose_040", "strohballen": "zellulose_040", "holzspaene": "zellulose_040"}
#: Example roofs of `example_roof`: label, insulation between the rafters, insulation on the sheathing.
EXAMPLES = {"beispiel_flach": ("Flachdach mit 24 cm Mineralwolle", "mineralwolle_035", 0.0),
            "beispiel_zellulose": ("Flachdach mit 24 cm Zellulose", "zellulose_040", 0.0),
            "beispiel_aufdach": ("Flachdach mit 10 cm Dämmung unter und 16 cm über der Schalung", "mineralwolle_035", 0.16)}
#: Vapour retarders of `with_retarder`: material key, None for none.
RETARDERS = {"variabel": "dampfbremse_var", "fest": "dampfbremse_2", "folie": "pe_folie", "alu": "alu_dampfsperre",
             "keine": None}
_FOIL, _INSULATION = "Bahnen und Folien", "Dämmstoffe"


def outer_temperature(climate, tilt=0.0, orientation="S", absorptance=ALPHA_SOLAR, shade=0.0):
    """Temperature that acts on the outer surface, degC.

    Parameters
    ----------
    climate : ClimateData
    tilt : float
        Pitch of the roof, degrees.
    orientation : str
        "N", "NE" ... "NW"; without effect on a flat roof.
    absorptance : float
        Solar absorptance of the surface: 0.8 or more for dark membranes, 0.2 to 0.4 for bright ones.
    shade : float
        Share of the sun and of the sky that something above the roof takes away, 0 ... 1.

    Returns
    -------
    ndarray
    """
    if not 0 <= absorptance <= 1 or not 0 <= shade <= 1:
        raise ValueError("absorptance and shade must lie between 0 and 1")
    gain = absorptance*climate.on_surface(tilt, AZIMUTH[orientation]) - EMISSIVITY*climate.sky_loss(tilt)
    return climate.theta_e + R_SE*(1 - shade)*gain


def leak_flow(q50, height, theta_i, theta_e):
    """Room air that leaks into a component under the buoyancy of the house, m^3/(m^2 h) (WTA 6-2).

    Parameters
    ----------
    q50 : float
        Air permeability of the component at 50 Pa, m^3/(m^2 h) (`constants.Q50_COMPONENT`).
    height : float
        Height of the connected heated air space, m.
    theta_i, theta_e : float or array_like
        Air temperatures, degC.

    Examples
    --------
    Six metres of house at 20 degC, 0 degC outside: 1.3 x 20/293 x 9.81 x 3 = 2.6 Pa.

    >>> round(float(leak_flow(0.2, 6.0, 20.0, 0.0)), 4)
    0.0104
    """
    t = np.asarray(theta_i, float) + T_ZERO_CELSIUS
    dp = RHO_OUT*(np.asarray(theta_i, float) - np.asarray(theta_e, float))/t*GRAVITY*height/2
    return np.maximum(dp, 0.0)*q50/50.0


def main_section(assembly):
    """The section of an assembly with the largest share of the area."""
    return max(assembly.sections(), key=lambda s: s[0])[2]


def cold_layer(assembly):
    """Index of the first board outside the innermost insulation, where leaking air condenses.

    Air layers and foils (a vapour retarder behind an insulated service cavity) are passed over; if
    nothing else follows, the last layer counts.
    """
    insulated, last = False, None
    for k, layer in enumerate(assembly.layers):
        category = layer.parts[0][0].category
        if insulated and category != _INSULATION and not layer.is_air:
            if category != _FOIL:
                return k
            last = k
        insulated = insulated or category == _INSULATION
    if last is None or last != len(assembly.layers) - 1:
        raise ValueError("Das Dach braucht eine Dämmung und außen davon mindestens eine Schicht.")
    return last


def with_retarder(assembly, retarder):
    """The roof with another vapour retarder.

    Foils on the room side of the cold layer are taken out, the new one takes their place, or lies
    on the room side of the insulation if there was none.

    Parameters
    ----------
    assembly : Assembly
    retarder : str
        Key of `RETARDERS`.
    """
    at = cold_layer(main_section(assembly))
    foils = [k for k in range(at) if assembly.layers[k].parts[0][0].category == _FOIL]
    first = next(k for k, la in enumerate(assembly.layers) if any(m.category == _INSULATION for m, _ in la.parts))
    place = foils[0] if foils else first
    key = RETARDERS[retarder]
    new = [] if key is None else [Layer(default_db()[key], 0.0002)]
    kept = [[la for k, la in enumerate(assembly.layers) if k not in foils and (k < place) == inner] for inner in (True, False)]
    return replace(assembly, layers=[*kept[0], *new, *kept[1]])


def example_roof(name):
    """Flat timber roof of `EXAMPLES`: plasterboard, variable retarder, rafters, sheathing, bitumen."""
    db = default_db()
    _, insulation, above = EXAMPLES[name]
    rafters = Layer.framed(0.10 if above else 0.24, db["nadelholz"], db[insulation], 0.08, 0.80)
    # the first membrane on the sheathing is the vapour barrier of the insulation above
    top = [Layer(db["bitumenbahn"], 0.004), Layer(db["eps_035"], above)] if above else []
    return Assembly([Layer(db["gipskarton"], 0.0125), Layer(db["dampfbremse_var"], 0.0002), rafters,
                     Layer(db["nadelholz"], 0.024), *top, Layer(db["bitumenbahn"], 0.005)], heat_flow="up")


def roof_hygric(roof):
    """Hygric data for the layers of a roof, and notes on assumed values.

    Wood and plant fibres without data of their own get those of a relative (`STAND_IN`), scaled
    with the density. Without them they would hold no water and always look dry. Everything
    else without data holds none.

    Returns
    -------
    hygric : dict of Hygric
    notes : list of str
    """
    data, notes, db = load_hygric(), [], default_db()
    for layer in roof.layers:
        m = layer.parts[0][0]
        if m.key in data:
            continue
        if m.key in STAND_IN:
            other = db[STAND_IN[m.key]]
            data[m.key] = wood_hygric(data[other.key].w80*m.rho/other.rho, "Annahme")
            notes.append(f"{m.name}: gerechnet mit den Feuchtewerten von {other.name}")
        elif is_wood(m):
            raise ValueError(f"Für {m.name} fehlen Feuchtewerte.")
    return data, notes


def decay_limit(theta):
    """Humidity from which wood decays at the temperature theta (degC), `constants.WOOD_DECAY_LINE`."""
    t, phi = zip(*WOOD_DECAY_LINE, strict=True)
    return np.interp(theta, t, phi)


@dataclass
class RoofYears:
    """A roof computed over several years, daily means.

    Attributes
    ----------
    assembly : Assembly
        The section that was computed.
    cold : int
        Layer on which leaking air condenses.
    x, dx, layer : ndarray
        Centre, width and layer of every cell.
    theta, w, phi : ndarray
        Temperature (degC), moisture content (kg/m^3) and relative humidity per day and cell.
    settled : bool
        True when the last year repeats the one before.
    """

    assembly: object
    cold: int
    x: np.ndarray
    dx: np.ndarray
    layer: np.ndarray
    theta: np.ndarray = field(repr=False)
    w: np.ndarray = field(repr=False)
    phi: np.ndarray = field(repr=False)
    settled: bool = False

    @property
    def years(self):
        """Number of years computed."""
        return len(self.w)//365

    def wood_moisture(self, k):
        """Daily moisture content of wooden layer k as a mass fraction."""
        m = self.layer == k
        return (self.w[:, m]*self.dx[m]).sum(axis=1)/(self.dx[m].sum()*self.assembly.layers[k].parts[0][0].rho)

    def water(self):
        """Daily water content of the whole roof, kg/m^2."""
        return (self.w*self.dx).sum(axis=1)

    def risk_zone(self):
        """Daily temperature and humidity of the 10 mm next to the insulation on its cold side."""
        cells = np.flatnonzero(self.layer == self.cold)
        depth = np.cumsum(self.dx[cells]) - self.dx[cells]
        cells = cells[depth < DECAY_DEPTH - 1e-9]
        share = self.dx[cells]/self.dx[cells].sum()
        return self.theta[:, cells] @ share, np.minimum(self.phi[:, cells], 1.0) @ share

    def summary(self):
        """Key figures of the last year.

        Returns
        -------
        dict
            wood (per wooden layer: layer, name, u_max and limit as mass
            fractions, passed), decay_days (days above `decay_limit`, None if
            the cold layer is not wood), settled, passed.
        """
        wood = []
        for k, layer in enumerate(self.assembly.layers):
            material = layer.parts[0][0]
            if is_wood(material):
                limit = WOOD_MOISTURE_MAX["solid" if material.key in SOLID_WOOD else "panel"]
                top = float(self.wood_moisture(k)[-365:].max())
                wood.append({"layer": k, "name": layer.name or material.name, "u_max": top, "limit": limit,
                             "passed": top <= limit})
        days = None
        if is_wood(self.assembly.layers[self.cold].parts[0][0]):
            theta, phi = self.risk_zone()
            days = int((phi > decay_limit(theta))[-365:].sum())
        return {"wood": wood, "decay_days": days, "settled": self.settled,
                "passed": self.settled and all(p["passed"] for p in wood) and not days}


class RoofRun:
    """A roof computed year by year, an ordinary year repeated.

    Parameters
    ----------
    assembly : Assembly
        Roof from inside to outside, may have rafters. Ventilated roofs are refused.
    tilt, orientation, absorptance, shade
        As in `outer_temperature`.
    climate : str or ClimateData
        Kind of `homesweethome.climate.standard_year` or a climate of its own (8760 hours).
    q50, height : float
        As in `leak_flow`.
    load : str
        Moisture load of the rooms, "normal" or "high" (`hygrothermal.indoor_climate`).
    sd_humidity, hygric : dict, optional
        As in `hygrothermal.simulate`; hygric defaults to `roof_hygric`.

    Attributes
    ----------
    roof : Assembly
        The section that is computed.
    cold : int
        Layer on which leaking air condenses.
    settled : bool
        True when the last year repeats the one before.
    """

    def __init__(self, assembly, tilt=0.0, orientation="S", climate="mittel", absorptance=ALPHA_SOLAR, shade=0.0,
                 q50=Q50_COMPONENT["neubau"], height=6.0, load="normal", sd_humidity=None, hygric=None):
        if assembly.outside != "air":
            raise ValueError("Diese Rechnung gilt für Dächer ohne belüftete Luftschicht über der letzten Schicht.")
        self.roof = main_section(assembly)
        self.cold = cold_layer(self.roof)
        c = standard_year(climate) if isinstance(climate, str) else climate
        te = outer_temperature(c, tilt, orientation, absorptance, shade)
        # the vapour pressure of the air stays that of the climate
        fe = c.phi_e*saturation_pressure(c.theta_e)/saturation_pressure(te)
        ti, fi = indoor_climate(c.theta_e, load)
        # insulation coarse, everything else fine
        dx = [0.02 if la.parts[0][0].category == _INSULATION else 0.0025 if k == self.cold else 0.005
              for k, la in enumerate(self.roof.layers)]
        self._climate = (ti, fi, te, fe)
        self._options = {"hygric": roof_hygric(self.roof)[0] if hygric is None else hygric, "dx": dx,
                         "leak": leak_flow(q50, height, ti, c.theta_e), "leak_layer": self.cold,
                         "rsi": R_SI_MOISTURE, "rse": R_SE, "tolerance": 1e-4, "sd_humidity": sd_humidity}
        self._start = {"phi0": PHI_START, "theta0": 10.0}
        self._runs, self._tops, self.settled = [], [], False

    @property
    def years(self):
        """Number of years computed so far."""
        return len(self._runs)

    @property
    def done(self):
        """True when the roof has settled, or after the longest run (`YEARS`)."""
        return self.years >= YEARS[1] or self.settled and self.years >= YEARS[0]

    @property
    def rising(self):
        """True when the last year was wetter than the one before."""
        return len(self._tops) > 1 and self._tops[-1] > self._tops[-2]

    def advance(self):
        """Compute one more year."""
        r = simulate(self.roof, *self._climate, **self._options, **self._start)
        self._start = {"w0": r.w[-1], "theta0": r.theta[-1]}
        self._grid = (r.x, r.dx, r.layer)
        self._runs.append([v[1:].reshape(365, 24, -1).mean(axis=1) for v in (r.theta, r.w, r.phi)])
        self._tops.append(r.total_water().max())
        self.settled = self.years > 1 and abs(self._tops[-1] - self._tops[-2]) <= SETTLED*self._tops[-2]

    def result(self):
        """The years computed so far as `RoofYears`."""
        theta, w, phi = (np.concatenate(v) for v in zip(*self._runs, strict=True))
        return RoofYears(self.roof, self.cold, *self._grid, theta, w, phi, self.settled)


def roof_years(assembly, years=None, **options):
    """Moisture of a timber roof, an ordinary year repeated.

    Parameters
    ----------
    assembly : Assembly
        Roof from inside to outside, may have rafters. Ventilated roofs are refused.
    years : int, optional
        Number of years. Default: until the roof has settled, `YEARS`.
    **options
        As in `RoofRun`.

    Returns
    -------
    RoofYears
    """
    run = RoofRun(assembly, **options)
    while run.years < years if years else not run.done:
        run.advance()
    return run.result()


def _case(case, absorptance, leak_class):
    """Options of `RoofRun` for a case of `CASES`."""
    da, step, sd = CASES[case]
    classes = list(Q50_COMPONENT)
    at = min(max(classes.index(leak_class) + step, 0), len(classes) - 1)
    return {"absorptance": float(np.clip(absorptance + da, 0, 1)), "q50": Q50_COMPONENT[classes[at]], "sd_humidity": sd}


def roof_range(assembly, absorptance=ALPHA_SOLAR, leak_class="neubau", **options):
    """The roof with favourable, middle and unfavourable assumptions.

    The absorptance moves by 0.1, the leak class (`constants.Q50_COMPONENT`)
    by one step, and a variable vapour retarder is new, aged, or aged with the tolerance used up.

    Parameters
    ----------
    assembly, absorptance
        As in `roof_years`.
    leak_class : str
        Key of `constants.Q50_COMPONENT`.
    **options
        Passed on to `roof_years`.

    Returns
    -------
    dict of RoofYears
        Keys "guenstig", "mittel", "unguenstig".
    """
    return {case: roof_years(assembly, **_case(case, absorptance, leak_class), **options) for case in CASES}


class RoofCases:
    """A tight timber roof with middle and unfavourable assumptions, advanced year by year.

    The two cases decide: the middle one tells whether the roof works, the unfavourable
    one whether it has a reserve.

    Parameters
    ----------
    assembly : Assembly
        Roof that is tight outside (`tight_roof.tight_layer`) and has wood between the rafters.
    absorptance, leak_class
        As in `roof_range`.
    **options
        As in `RoofRun`.

    Attributes
    ----------
    runs : dict of RoofRun
        Keys "mittel" and "unguenstig".
    notes : list of str
        Assumed hygric data.
    wood : int
        The wooden layer at risk: the cold layer, or the outermost of wood.
    """

    def __init__(self, assembly, absorptance=ALPHA_SOLAR, leak_class="neubau", **options):
        if tight_layer(assembly) is None:
            raise ValueError("Dieses Dach ist außen nicht dicht, oder der Aufbau enthält kein Holz und keine Dämmung. Es kann nach "
                             "außen trocknen. Dafür genügt die Aufbau-Werkstatt.")
        self.assembly = assembly
        self.runs = {k: RoofRun(assembly, **_case(k, absorptance, leak_class), **options) for k in ("mittel", "unguenstig")}
        run = self.runs["mittel"]
        wood = [k for k, la in enumerate(run.roof.layers) if is_wood(la.parts[0][0])]
        if not wood:
            raise ValueError("Zwischen den Sparren liegt in diesem Dach kein Holz. Diese Rechnung prüft die Schalung.")
        self.wood = run.cold if run.cold in wood else wood[-1]
        self.notes = roof_hygric(run.roof)[1]

    def glaser(self):
        """The same section by the Glaser method (`homesweethome.glaser.glaser`)."""
        return glaser(self.runs["mittel"].roof, kind="roof")

    def state(self, case):
        """State of a case: "nass" (over a limit), "steigt" (below, but wetter every year) or "trocken"."""
        run, s = self.runs[case], self.runs[case].result().summary()
        if s["decay_days"] or not all(p["passed"] for p in s["wood"]):
            return "nass"
        return "steigt" if run.rising and not run.settled else "trocken"

    def verdict(self):
        """Verdict: "gut", "knapp" (fails with unfavourable assumptions), "steigt" or "nass".

        The unfavourable case is needed only if the middle one stays dry.
        """
        middle = self.state("mittel")
        return middle if middle != "trocken" else "gut" if self.state("unguenstig") == "trocken" else "knapp"
