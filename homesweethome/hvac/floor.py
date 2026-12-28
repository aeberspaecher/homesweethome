"""Heated floors from their build-up: output, water temperature and slowness.

`FloorBuildup` knows the pipes, what lies above and below them, and derives

* the **characteristic** of the floor, W/m^2 for the mean excess of the water over the room, and with it the supply a room needs,
* the **surface temperature**,
* the **time constant** with which the output follows, for the night setback.

**Between the pipes** the floor is cooler than above them. A row of pipes with the spacing T gives the heat q' = q T per metre to the plane
they lie in. Along the floor the temperature in this plane is a Fourier series with the wave numbers k_s = 2 pi s/T, and every wave sees the
layers above and below as an admittance Y(k), which passes from layer to layer like in the matrix method of DIN EN ISO 13786:

    Y_in = lambda k (tanh kd + Y/(lambda k))/(1 + Y/(lambda k) tanh kd),    Y = h at the surface.

The mean over the floor (s = 0) feels plain resistances R_o up and R_u down. The waves add a resistance between the water
and the plane. With pipes of outer diameter D in a material lambda it is

    R_x = T/(2 pi lambda) [ln(T/(pi D)) + sum_s (2 lambda k_s/(Y_o + Y_u) - 1)/s];

the logarithm is that of pipes in an infinite body, the sum corrects it for the surfaces and layers. A sheet of
aluminium in the plane conducts along it and adds G k^2 to the admittance. Together with the wall of the pipe R_p:

    theta_water - theta_i = q R_o + (R_x + R_p)(q + q_down),    q_down = q R_o/R_u

for a room below of the same temperature, as in the rating of DIN EN 1264-2. The transfer at the surface follows
q = 8.92 dT^1.1 (`emitters.floor_output`), the only part that is not linear; the characteristic is therefore a power law with
an exponent between 1.01 and 1.06.

**Slowness.** The time constant is the mean delay of the heat (Elmore): every capacity C between the pipes and the room, and
in what lies on the insulation below, times the resistance from there to the room.

The test compares with finite elements (`homesweethome.fem2d`) and with the tables of a maker to DIN EN 1264. Contact resistances, the
resistance between water and pipe, and gaps between aluminium sheets are neglected, so dry systems come out somewhat too good.

References
----------
DIN EN 1264-2:2021 (output of a heated floor). DIN EN ISO 11855-2 (pipes in a slab, resistance method).
VOGEL&NOOT, Floortec, technische Informationen (output of wet systems with 16 x 2 mm pipes, 45 mm of screed above).
Uponor, Minitec, technische Informationen (thin system, pipe 9.9 x 1.1 mm, 4 mm above the pipe).

Examples
--------
>>> tiles, carpet = FloorBuildup(covering="fliesen"), FloorBuildup(covering="teppich")
>>> [round(20 + b.excess(50.0)) for b in (tiles, carpet)]      # mean water temperature for 50 W/m^2
[30, 37]
"""

import math
from dataclasses import dataclass

import numpy as np

from ..constants import CP_WATER, FLOOR_COVERINGS, FLOOR_OUTPUT, FLOOR_SYSTEMS, H_FLOOR_HEATED, R_SI, RHO_WATER

#: Conductivity of the insulation below, W/(m K).
LAMBDA_INSULATION = 0.035
#: Output at which the power law of the characteristic is fitted, W/m^2.
Q_FIT = 50.0
_WAVES = 400


def _admittance(layers, k, h):
    """Admittance at the pipes of layers [(d, lambda), ...] listed from the outer face (heat transfer h) inwards."""
    y = np.full_like(k, h)
    for d, lam in layers:
        a, t = lam*k, np.tanh(k*d)
        y = a*(t + y/a)/(1 + y/a*t)
    return y


@dataclass(frozen=True)
class FloorBuildup:
    """Build-up of a heated floor.

    Parameters
    ----------
    system : str
        Key of `constants.FLOOR_SYSTEMS`: nass (pipes in the screed), duennschicht (thin layer on an old floor), gefraest (grooves in the
        old screed) or trocken (aluminium sheets below dry boards).
    spacing : float
        Between the pipes, m.
    covering : str or float
        Key of `constants.FLOOR_COVERINGS` or the thermal resistance in m^2 K/W (DIN EN 1264: at most 0.15).
    screed : float, optional
        Material above the pipes, m; default by the system.
    insulation : float
        Insulation (0.035 W/(m K)) below, m.
    """

    system: str = "nass"
    spacing: float = 0.15
    covering: str | float = "fliesen"
    screed: float = None
    insulation: float = 0.03

    def __post_init__(self):
        if self.system not in FLOOR_SYSTEMS:
            raise ValueError(f"unknown floor system {self.system!r}; known: {', '.join(FLOOR_SYSTEMS)}")
        if isinstance(self.covering, str):
            if self.covering not in FLOOR_COVERINGS:
                raise ValueError(f"unknown covering {self.covering!r}; known: {', '.join(FLOOR_COVERINGS)} or a resistance in m²K/W")
        elif not 0 <= float(self.covering) <= 0.5:
            raise ValueError("the covering is a resistance between 0 and 0.5 m²K/W")
        if self.screed is not None and not 0.002 <= self.screed <= 0.2:
            raise ValueError("screed above the pipes: 0.002 to 0.2 m")
        if not 0.05 <= self.spacing <= 0.4:
            raise ValueError("spacing: 0.05 to 0.4 m")
        if not 0 <= self.insulation <= 0.5:
            raise ValueError("insulation: 0 to 0.5 m")

    @property
    def _s(self):
        return FLOOR_SYSTEMS[self.system]

    @property
    def cover(self):
        """Thickness above the pipes, m."""
        return self._s["cover"] if self.screed is None else self.screed

    def layers_above(self):
        """[(name, d, lambda, rho c)] from the room down to the axis of the pipes."""
        s = self._s
        if isinstance(self.covering, str):
            d, lam, rc = FLOOR_COVERINGS[self.covering]
            top = [(self.covering, d, lam, rc)] if d else []
        else:
            top = [("covering", 0.2*self.covering, 0.2, 1.0e6)] if self.covering else []
        half = 0.0 if s["sheet"] else 0.5*s["pipe"][0]          # pipes below a sheet lie in the insulation
        return top + [("screed", self.cover + half, s["lambda"], s["rho_c"])]

    def layers_below(self):
        """The same from the axis of the pipes down to the insulation, without it."""
        s = self._s
        own = [] if s["sheet"] else [("screed", 0.5*s["pipe"][0], s["lambda"], s["rho_c"])]
        return own + ([("old screed", *s["old"])] if s["old"] else [])

    @property
    def R_up(self):
        """Resistance from the plane of the pipes to the room, m^2 K/W, with the transfer coefficient 10.8 W/(m^2 K)."""
        return 1/H_FLOOR_HEATED + sum(d/lam for _, d, lam, _ in self.layers_above())

    @property
    def R_down(self):
        """Resistance from the plane of the pipes to a room below, m^2 K/W."""
        return sum(d/lam for _, d, lam, _ in self.layers_below()) + self.insulation/LAMBDA_INSULATION + R_SI["down"]

    @property
    def R_pipe(self):
        """Resistance between the water and the mean temperature of the plane of the pipes, for the heat per m^2 of floor, m^2 K/W."""
        s, T = self._s, self.spacing
        D, wall, lam_p = s["pipe"]
        n = np.arange(1, _WAVES + 1)
        k = 2*math.pi*n/T
        up = _admittance([(d, lam) for _, d, lam, _ in self.layers_above()], k, H_FLOOR_HEATED)
        base = [(self.insulation, LAMBDA_INSULATION)] if self.insulation else []
        down = _admittance(base + [(d, lam) for _, d, lam, _ in reversed(self.layers_below())], k, 1/R_SI["down"])
        if s["sheet"]:
            R_x = float(np.sum(2*np.cos(k*D/2)/(up + down + s["sheet"]*k**2)))
        else:
            lam = s["lambda"]
            R_x = T/(2*math.pi*lam)*(math.log(T/(math.pi*D)) + float(np.sum((2*lam*k/(up + down) - 1)/n)))
        return R_x + T*math.log(D/(D - 2*wall))/(2*math.pi*lam_p)

    def surface_excess(self, q):
        """Mean excess of the floor surface over the room for q W/m^2, K."""
        c, m = FLOOR_OUTPUT
        return (q/c)**(1/m)

    @property
    def _linear(self):
        """Resistance from the water to the surface, m^2 K/W (without what flows down for the surface's own excess)."""
        inner = self.R_up - 1/H_FLOOR_HEATED
        return inner + self.R_pipe*(1 + self.R_up/self.R_down)

    def excess(self, q):
        """Mean excess of the water over the room for the output q in W/m^2, K."""
        return q*self._linear + self.surface_excess(q)

    @property
    def exponent(self):
        """Exponent n of the characteristic q ~ dT^n at `Q_FIT`."""
        s = self.surface_excess(Q_FIT)
        return self.excess(Q_FIT)/(Q_FIT*self._linear + s/FLOOR_OUTPUT[1])

    @property
    def lag(self):
        """Time constant with which the output follows, h."""
        R, total = 1/H_FLOOR_HEATED, 0.0
        for _, d, lam, rc in self.layers_above():
            total += rc*d*(R + 0.5*d/lam)
            R += d/lam
        for _, d, _, rc in self.layers_below():
            total += rc*d*R
        D, wall, _ = self._s["pipe"]
        total += RHO_WATER*CP_WATER*math.pi/4*(D - 2*wall)**2/self.spacing*R
        return total/3600.0

    @property
    def height(self):
        """What the system adds on top of the insulation or the old floor, with the covering, m."""
        s = self._s
        return sum(d for _, d, _, _ in self.layers_above()) + (0.0 if s["sheet"] else 0.5*s["pipe"][0])
