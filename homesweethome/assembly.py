"""Layered building components: thermal resistance, U-value, temperature profile.

An `Assembly` is a wall, roof or floor built from plane layers, listed from
the inside to the outside. A layer is either homogeneous, a still air layer,
or *inhomogeneous*: rafters or studs with insulation between them, described
by the area fractions of its parts. For inhomogeneous components the thermal
resistance follows the method of upper and lower limits of DIN EN ISO 6946
(section 6.7):

* the upper limit R'_T assumes that heat flows straight through each
  *section* (for example "rafter" and "bay"), in parallel:
  1/R'_T = sum_j f_j/R_Tj;
* the lower limit R''_T assumes that every plane parallel to the surfaces is
  isothermal, so each layer is replaced by its area-weighted conductivity;
* R_T = (R'_T + R''_T)/2, with the relative error estimate
  e = (R'_T - R''_T)/(2 R_T).

Layers that share a ``grid`` key are aligned (a rafter and its counter batten
on top of it); layers on different grids are assumed to cross, and their
sections combine with the products of their fractions. Battens that carry
plasterboard run across the rafters or studs, so they get a grid of their own.

What lies outside a ventilated cavity (roof tiles, tiling battens, a facade
cladding) does not count in the U-value (DIN EN ISO 6946, 6.9.4). It goes into
`Assembly.cladding`, which the drawings show and no calculation reads.

The methods here cover the thermal side. Water vapour and condensation are in
`homesweethome.glaser`; a 2D field around thermal bridges will follow in a
module of its own.

Examples
--------
>>> from homesweethome.materials import default_db
>>> from homesweethome.assembly import Assembly, Layer
>>> db = default_db()
>>> wall = Assembly([
...     Layer(db["gipsputz"], 0.015),
...     Layer(db["ks_1800"], 0.175),
...     Layer(db["eps_035"], 0.16),
...     Layer(db["kunstharzputz"], 0.005),
... ], name="KS + WDVS")
>>> round(wall.U, 3)
0.202
"""

import itertools
import math
from dataclasses import dataclass, field

import numpy as np

from .constants import EPS_SURFACE, H_RO, R_SE, R_SI
from .materials import Material

#: Still air, as a material for vapour diffusion (mu = 1) and heat capacity.
AIR = Material(key="luft", name="Luftschicht (ruhend)", lambda_=0.025, rho=1.2, c=1006.0,
               mu_min=1.0, mu_max=1.0, category="Luft", source="DIN EN ISO 6946")

# Thermal resistance of still air layers in m^2 K/W, DIN EN ISO 6946 Table 8,
# by thickness in m and direction of heat flow (linear between the values).
_AIR_D = [0.0, 0.005, 0.007, 0.010, 0.015, 0.025, 0.050, 0.100, 0.300]
_AIR_R = {
    "up": [0.0, 0.11, 0.13, 0.15, 0.16, 0.16, 0.16, 0.16, 0.16],
    "horizontal": [0.0, 0.11, 0.13, 0.15, 0.17, 0.18, 0.18, 0.18, 0.18],
    "down": [0.0, 0.11, 0.13, 0.15, 0.17, 0.19, 0.21, 0.22, 0.23],
}


def air_layer_resistance(d, heat_flow="horizontal", width=None):
    """Thermal resistance in m^2 K/W of a still air layer of thickness d (m).

    After DIN EN ISO 6946, Table 8, for surfaces of high emissivity. Beyond
    0.3 m the value is kept constant. With `width` (m, across the heat flow)
    less than ten times the thickness, the layer is a small or divided air
    void, such as the air between joists or rafters, and `air_void_resistance`
    applies.
    """
    if width is not None and width < 10*d:
        return air_void_resistance(d, width, heat_flow)
    return float(np.interp(d, _AIR_D, _AIR_R[heat_flow]))


def air_void_resistance(d, b, heat_flow="horizontal", eps=EPS_SURFACE):
    """Thermal resistance in m^2 K/W of a small or divided still air void.

    DIN EN ISO 6946:2018, annex D: an air space of thickness d (in the
    direction of heat flow) and width b (across it), for example the bay
    between two joists, has

        R_g = 1/(h_a + E h_ro (1 + sqrt(1 + d^2/b^2) - d/b)/2)

    with the convective coefficient h_a = max(1.25, 0.025/d) for horizontal
    heat flow, max(1.95, 0.025/d) upwards and max(0.12 d^-0.44, 0.025/d)
    downwards, the emissivity factor E = 1/(1/eps + 1/eps - 1) and h_ro = 5.1
    W/(m^2 K). The side walls of a narrow void see less of the far face, so
    radiation carries less heat than across a wide layer and R_g is larger.
    For b much larger than d the bracket tends to 2 and R_g to that of an
    unbounded air layer.

    >>> round(air_void_resistance(0.18, 0.62, "up"), 3)   # joists 8 cm on 70 cm
    0.178
    """
    if heat_flow == "horizontal":
        h_a = max(1.25, 0.025/d)
    elif heat_flow == "up":
        h_a = max(1.95, 0.025/d)
    else:
        h_a = max(0.12*d**-0.44, 0.025/d)
    E = 1.0/(2.0/eps - 1.0)
    r = d/b
    return float(1.0/(h_a + E*H_RO*(1.0 + np.sqrt(1.0 + r*r) - r)/2.0))


@dataclass(frozen=True)
class Layer:
    """One plane layer of an assembly.

    Parameters
    ----------
    material : Material or None
        The material of a homogeneous layer. Leave None and give `parts` for
        an inhomogeneous layer.
    d : float
        Thickness in m.
    parts : tuple of (Material, float), optional
        Materials and area fractions of an inhomogeneous layer, for example
        ``((db["nadelholz"], 0.12), (db["mineralwolle_035"], 0.88))``. The
        fractions must sum to one.
    grid : str
        Layers with the same grid key are aligned, others cross.
    name : str, optional
        Label for tables and plots; defaults to the material name.
    frame_width, spacing : float, optional
        Width and centre distance of the frame members (first part) in m,
        for drawings; `framed` sets them. The calculation uses the fractions.

    Notes
    -----
    Use `Layer.air` for a still air layer, whose resistance depends on the
    direction of heat flow and is taken from DIN EN ISO 6946.
    """

    material: Material = None
    d: float = 0.0
    parts: tuple = None
    grid: str = "A"
    name: str = None
    is_air: bool = False
    frame_width: float = None
    spacing: float = None
    air_width: float = None

    def __post_init__(self):
        if self.parts is None:
            if self.material is None:
                raise ValueError("give a material or parts")
            object.__setattr__(self, "parts", ((self.material, 1.0),))
        else:
            parts = tuple((m, float(f)) for m, f in self.parts)
            total = sum(f for _, f in parts)
            if abs(total - 1.0) > 1e-6:
                raise ValueError(f"area fractions sum to {total}, not 1")
            object.__setattr__(self, "parts", parts)
        if self.d <= 0:
            raise ValueError("thickness must be positive")
        if self.name is None:
            object.__setattr__(self, "name", " / ".join(m.name for m, _ in self.parts))

    @classmethod
    def mixed(cls, d, parts, grid="A", name=None):
        """Inhomogeneous layer of thickness d from (material, fraction) pairs."""
        return cls(None, d, parts=tuple(parts), grid=grid, name=name)

    @classmethod
    def framed(cls, d, frame, infill, frame_width, spacing, grid="A", name=None):
        """Rafters or studs of width frame_width on centres spacing, with infill between.

        A convenience for `mixed`: the frame fraction is frame_width/spacing.
        `infill` None (or the material `AIR`) means still air between the
        members, for example an open joist floor or rafters without
        insulation; its resistance is that of a small air void of thickness d
        and width spacing - frame_width (DIN EN ISO 6946, annex D).
        """
        if infill is None:
            infill = AIR
        f = frame_width/spacing
        return cls(None, d, parts=((frame, f), (infill, 1.0 - f)), grid=grid, name=name,
                   frame_width=frame_width, spacing=spacing)

    @classmethod
    def air(cls, d, name=None, width=None):
        """Still (unventilated) air layer of thickness d; with `width` (m)
        less than 10 d a small air void (DIN EN ISO 6946, annex D)."""
        return cls(AIR, d, name=name or "Luftschicht", is_air=True, air_width=width)

    @property
    def homogeneous(self):
        """True if the layer has one material."""
        return len(self.parts) == 1

    def is_air_part(self, part):
        """True if part `part` is still air (an air layer, or air between joists)."""
        return self.is_air or self.parts[part][0] is AIR

    def _air_width(self):
        if self.air_width is not None:
            return self.air_width
        if self.frame_width and self.spacing:
            return self.spacing - self.frame_width
        return None

    def resistance(self, heat_flow="horizontal", part=0):
        """Thermal resistance of one part in m^2 K/W: d/lambda, or for still
        air DIN EN ISO 6946 (an air void between joists by annex D)."""
        if self.is_air_part(part):
            return air_layer_resistance(self.d, heat_flow, self._air_width())
        return self.d/self.parts[part][0].lambda_

    def part_lambda(self, part=0, heat_flow="horizontal"):
        """Conductivity of one part in W/(m K); for still air the equivalent
        d/R of DIN EN ISO 6946 (6.7.2: air in an inhomogeneous layer counts as
        a material of this conductivity)."""
        if self.is_air_part(part):
            return self.d/self.resistance(heat_flow, part)
        return self.parts[part][0].lambda_

    def lower_limit_resistance(self, heat_flow="horizontal"):
        """Resistance with the area weighted conductivity (isothermal planes)."""
        if self.is_air:
            return self.resistance(heat_flow)
        lam = sum(f*self.part_lambda(k, heat_flow) for k, (m, f) in enumerate(self.parts))
        return self.d/lam

    def sd(self, part=0, mu="mean"):
        """Equivalent air layer thickness in m of one part."""
        m = self.parts[part][0]
        if m.sd is not None:
            return m.sd
        return m.mu_value(mu)*self.d

    def heat_capacity(self):
        """Areal heat capacity sum f rho c d in J/(m^2 K)."""
        return sum(f*m.rho*m.c for m, f in self.parts)*self.d

    def mass(self):
        """Areal mass in kg/m^2."""
        return sum(f*m.rho for m, f in self.parts)*self.d

    def section_layer(self, part):
        """The homogeneous layer made of one part."""
        m = self.parts[part][0]
        if self.is_air_part(part):
            return Layer(AIR, self.d, name=self.name if self.is_air else m.name, is_air=True,
                         air_width=self._air_width())
        return Layer(m, self.d, name=m.name)


@dataclass
class TemperatureProfile:
    """Steady temperatures through a homogeneous assembly.

    Attributes
    ----------
    x : ndarray
        Positions of the layer boundaries in m, from the inner surface (0)
        to the outer surface.
    theta : ndarray
        Temperatures in degC at these positions.
    theta_i, theta_e : float
        Air temperatures inside and outside.
    q : float
        Heat flux density in W/m^2 (positive from inside to outside).
    """

    x: np.ndarray
    theta: np.ndarray
    theta_i: float
    theta_e: float
    q: float

    @property
    def theta_si(self):
        """Inner surface temperature in degC."""
        return float(self.theta[0])

    @property
    def theta_se(self):
        """Outer surface temperature in degC."""
        return float(self.theta[-1])

    @property
    def f_rsi(self):
        """Temperature factor (theta_si - theta_e)/(theta_i - theta_e)."""
        return (self.theta_si - self.theta_e)/(self.theta_i - self.theta_e)

    def at(self, x):
        """Temperature at position x (m from the inner surface)."""
        return np.interp(x, self.x, self.theta)


@dataclass
class Assembly:
    """A layered building component, layers listed from inside to outside.

    Parameters
    ----------
    layers : list of Layer
        From the inner to the outer surface.
    heat_flow : {"horizontal", "up", "down"}
        Direction of heat flow: walls "horizontal", roofs and ceilings below
        cold attics "up", floors above cold cellars or outside air "down".
        Fixes the interior surface resistance and that of air layers.
    outside : {"air", "ventilated", "unheated", "ground"}
        What lies beyond the last layer. For "ventilated" (a rear-ventilated
        cladding or roof covering: leave the layers outside the ventilated
        cavity out) and "unheated" the outer surface resistance equals the
        inner one, for "ground" it is zero; see DIN EN ISO 6946.
    name : str
        Label.
    rsi, rse : float, optional
        Override the surface resistances in m^2 K/W.
    cladding : list of Layer, optional
        Covering outside the layers, from the ventilated cavity outwards
        (counter battens, tiling battens, roof tiles). For the drawing only:
        it counts neither in the U-value nor in thickness, mass or moisture.
        Needs ``outside="ventilated"``.

    Examples
    --------
    Plasterboard on battens across the rafters, and a tiled roof:

    >>> from homesweethome.materials import default_db
    >>> db = default_db()
    >>> wood, wool = db["nadelholz"], db["mineralwolle_035"]
    >>> roof = Assembly([
    ...     Layer(db["gipskarton"], 0.0125),
    ...     Layer.framed(0.03, wood, None, 0.05, 0.40, grid="B"),
    ...     Layer(db["dampfbremse_2"], 0.0002),
    ...     Layer.framed(0.20, wood, wool, 0.08, 0.70),
    ...     Layer(db["holzfaser_040"], 0.06),
    ... ], heat_flow="up", outside="ventilated", cladding=[
    ...     Layer.framed(0.03, wood, None, 0.05, 0.70),
    ...     Layer.framed(0.03, wood, None, 0.05, 0.34, grid="B"),
    ...     Layer(db["dachziegel"], 0.015)])
    >>> round(roof.U, 3), len(roof.sections())
    (0.154, 4)
    """

    layers: list
    heat_flow: str = "horizontal"
    outside: str = "air"
    name: str = ""
    rsi: float = None
    rse: float = None
    cladding: list = field(default_factory=list)
    _sections: list = field(default=None, init=False, repr=False)

    def __post_init__(self):
        if self.heat_flow not in R_SI:
            raise ValueError(f"heat_flow must be one of {list(R_SI)}")
        if self.outside not in ("air", "ventilated", "unheated", "ground"):
            raise ValueError("outside must be air, ventilated, unheated or ground")
        self.layers = list(self.layers)
        self.cladding = list(self.cladding or [])
        if self.cladding and self.outside != "ventilated":
            raise ValueError('cladding needs outside="ventilated"; layers without a ventilated'
                             " cavity in front of them count and belong into layers")

    # --- surface resistances ------------------------------------------------
    @property
    def R_si(self):
        """Inner surface resistance in m^2 K/W."""
        return self.rsi if self.rsi is not None else R_SI[self.heat_flow]

    @property
    def R_se(self):
        """Outer surface resistance in m^2 K/W."""
        if self.rse is not None:
            return self.rse
        if self.outside == "air":
            return R_SE
        if self.outside == "ground":
            return 0.0
        return R_SI[self.heat_flow]

    # --- geometry and simple sums -------------------------------------------
    @property
    def thickness(self):
        """Total thickness in m."""
        return sum(layer.d for layer in self.layers)

    @property
    def homogeneous(self):
        """True if every layer is homogeneous."""
        return all(layer.homogeneous for layer in self.layers)

    @property
    def mass(self):
        """Areal mass in kg/m^2."""
        return sum(layer.mass() for layer in self.layers)

    @property
    def heat_capacity(self):
        """Areal heat capacity in J/(m^2 K)."""
        return sum(layer.heat_capacity() for layer in self.layers)

    def boundaries(self):
        """Positions of the layer boundaries in m, from 0 at the inner surface."""
        return np.concatenate([[0.0], np.cumsum([layer.d for layer in self.layers])])

    # --- sections of an inhomogeneous assembly -------------------------------
    def sections(self):
        """The sections through an inhomogeneous assembly.

        Returns
        -------
        list of (float, str, Assembly)
            Area fraction, label and the homogeneous assembly of every section.
            A homogeneous assembly has one section with fraction one.
        """
        if self._sections is not None:
            return self._sections
        grids = {}
        for layer in self.layers:
            if layer.homogeneous:
                continue
            fractions = tuple(f for _, f in layer.parts)
            known = grids.setdefault(layer.grid, fractions)
            if len(known) != len(fractions) or any(abs(a - b) > 1e-9 for a, b in zip(known, fractions, strict=True)):
                raise ValueError(f"layers on grid {layer.grid!r} have different fractions")
        keys = list(grids)
        result = []
        for combo in itertools.product(*(range(len(grids[k])) for k in keys)):
            choice = dict(zip(keys, combo, strict=True))
            fraction = math.prod(grids[k][i] for k, i in choice.items())
            layers, labels = [], []
            for layer in self.layers:
                if layer.homogeneous:
                    layers.append(layer)
                else:
                    part = choice[layer.grid]
                    layers.append(layer.section_layer(part))
                    labels.append(layer.parts[part][0].name)
            label = " + ".join(dict.fromkeys(labels)) or "homogen"
            result.append((fraction, label, self._like(layers, label if labels else "")))
        self._sections = result
        return result

    def section(self, index=0):
        """The homogeneous assembly of one section."""
        return self.sections()[index][2]

    def _like(self, layers, suffix=""):
        name = f"{self.name} ({suffix})" if self.name and suffix else self.name
        return Assembly(layers, heat_flow=self.heat_flow, outside=self.outside, name=name,
                        rsi=self.rsi, rse=self.rse, cladding=self.cladding)

    # --- thermal resistance and U-value --------------------------------------
    def layer_resistances(self):
        """Thermal resistances of the layers of a homogeneous assembly in m^2 K/W."""
        if not self.homogeneous:
            raise ValueError("assembly is inhomogeneous; use sections() or R_T")
        return np.array([layer.resistance(self.heat_flow) for layer in self.layers])

    def _R_T_homogeneous(self):
        return float(self.R_si + self.layer_resistances().sum() + self.R_se)

    @property
    def R_upper(self):
        """Upper limit R'_T of the total resistance (parallel sections), m^2 K/W."""
        if self.homogeneous:
            return self._R_T_homogeneous()
        return 1.0/sum(f/s._R_T_homogeneous() for f, _, s in self.sections())

    @property
    def R_lower(self):
        """Lower limit R''_T of the total resistance (isothermal planes), m^2 K/W."""
        return self.R_si + sum(layer.lower_limit_resistance(self.heat_flow)
                               for layer in self.layers) + self.R_se

    @property
    def R_T(self):
        """Total thermal resistance, surface resistances included, m^2 K/W."""
        if self.homogeneous:
            return self._R_T_homogeneous()
        return 0.5*(self.R_upper + self.R_lower)

    @property
    def R(self):
        """Thermal resistance of the layers alone (surface to surface), m^2 K/W."""
        return self.R_T - self.R_si - self.R_se

    @property
    def U(self):
        """Thermal transmittance in W/(m^2 K)."""
        return 1.0/self.R_T

    @property
    def U_error(self):
        """Relative error estimate (R'_T - R''_T)/(2 R_T) of DIN EN ISO 6946."""
        return (self.R_upper - self.R_lower)/(2*self.R_T)

    # --- temperatures --------------------------------------------------------
    def temperature_profile(self, theta_i=20.0, theta_e=-5.0, rsi=None, rse=None, section=None):
        """Steady temperature profile through the assembly.

        Parameters
        ----------
        theta_i, theta_e : float
            Air temperatures inside and outside in degC.
        rsi, rse : float, optional
            Surface resistances; by default those of the assembly. Use
            `R_SI_MOISTURE` (0.25) for mould and condensation checks.
        section : int, optional
            For an inhomogeneous assembly, the section to follow (see
            `sections`). The one-dimensional profile ignores the lateral heat
            flow between sections; the 2D module will resolve it.

        Returns
        -------
        TemperatureProfile
        """
        if not self.homogeneous:
            if section is None:
                raise ValueError("inhomogeneous assembly: choose a section (see sections())")
            return self.section(section).temperature_profile(theta_i, theta_e, rsi, rse)
        rsi = self.R_si if rsi is None else rsi
        rse = self.R_se if rse is None else rse
        R = self.layer_resistances()
        R_T = rsi + R.sum() + rse
        q = (theta_i - theta_e)/R_T
        theta = theta_i - q*(rsi + np.concatenate([[0.0], np.cumsum(R)]))
        return TemperatureProfile(self.boundaries(), theta, theta_i, theta_e, q)

    # --- vapour diffusion ------------------------------------------------------
    def sd_values(self, mu="mean"):
        """Equivalent air layer thicknesses of the layers of a homogeneous assembly, m."""
        if not self.homogeneous:
            raise ValueError("assembly is inhomogeneous; use sections()")
        return np.array([layer.sd(mu=mu) for layer in self.layers])

    # --- reporting --------------------------------------------------------------
    def table(self):
        """Rows (name, d in mm, lambda, R, s_d) of a homogeneous assembly, for display."""
        rows = []
        for layer in self.layers:
            m = layer.parts[0][0]
            lam = "" if layer.is_air else m.lambda_
            rows.append((layer.name, 1000*layer.d, lam, layer.resistance(self.heat_flow),
                         layer.sd()))
        return rows

    def summary(self):
        """A short text summary with U-value, thickness and mass."""
        lines = [self.name or "Bauteil",
                 f"  Dicke        {1000*self.thickness:7.1f} mm",
                 f"  R_T          {self.R_T:7.3f} m²K/W",
                 f"  U            {self.U:7.3f} W/(m²K)",
                 f"  Flächenmasse {self.mass:7.1f} kg/m²"]
        if not self.homogeneous:
            lines.append(f"  R'_T / R''_T {self.R_upper:.3f} / {self.R_lower:.3f}"
                         f" (Fehler {100*self.U_error:.1f} %)")
        return "\n".join(lines)
