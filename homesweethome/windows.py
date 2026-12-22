"""Windows: thermal transmittance U_w and solar gains.

The thermal transmittance of a window follows DIN EN ISO 10077-1,

    U_w = (A_g U_g + A_f U_f + l_g psi_g)/(A_g + A_f),

with the glazed area A_g, the frame area A_f, the visible perimeter of the
glazing l_g and the linear thermal transmittance psi_g of the glass edge
(spacer). The solar gain through the glazing is g A_g F_c F_s I with the total
solar energy transmittance g, a shading factor F_c (blinds, shutters), a
factor F_s for shading by surroundings and the irradiance I on the window
plane. A closed external shutter adds a thermal resistance Delta R that
depends on its air permeability (`shutter_delta_R`, `with_shutter`).

The tables below hold *typical* values for orientation: windows of the
1960s to today. For a real product use the values from its declaration of
performance.

References
----------
DIN EN ISO 10077-1:2020, Thermal performance of windows, doors and shutters,
part 1 (U_w; tabulated psi_g of spacers in annex G).
DIN EN 673:2011, Glass in building, U value of glazing (U_g).
DIN EN 410:2011, Glass in building, luminous and solar characteristics (g).
TR Wärmeschutz, Bundesverband Rollladen + Sonnenschutz, April 2024 (Delta R of
shutters after DIN EN ISO 10077-1, recommended R_sh of slats).
DIN 4108-2:2013-02, table 7: reduction factors F_c of solar protection
devices.

Examples
--------
>>> from homesweethome.windows import Window, GLAZINGS, FRAMES
>>> w = Window(1.23, 1.48, GLAZINGS["dreifach"], FRAMES["kunststoff"])
>>> round(w.U_w, 2)
0.89
"""

from dataclasses import dataclass

from .constants import SHUTTER_DELTA_R, SHUTTER_R_SH


@dataclass(frozen=True)
class Glazing:
    """Glazing with centre-of-glass U_g in W/(m^2 K) and total solar energy transmittance g."""

    name: str
    U_g: float
    g: float


@dataclass(frozen=True)
class Frame:
    """Window frame with thermal transmittance U_f in W/(m^2 K)."""

    name: str
    U_f: float


#: Typical glazings (U_g per DIN EN 673, g per DIN EN 410), rounded values of
#: products of each period.
GLAZINGS = {
    "einfach": Glazing("Einfachglas", 5.8, 0.85),
    "zweifach_luft": Glazing("2-fach Isolierglas, Luft (1970-1995)", 2.8, 0.76),
    "zweifach": Glazing("2-fach Wärmeschutzglas, Argon", 1.1, 0.60),
    "dreifach": Glazing("3-fach Wärmeschutzglas, Argon", 0.6, 0.50),
    "dreifach_passiv": Glazing("3-fach Wärmeschutzglas, Krypton/Passivhaus", 0.5, 0.50),
    # box-type windows: two sashes behind each other, `coupled_u` of single glass twice,
    # and of single glass outside with coated double glazing (1.1) inside
    "kasten": Glazing("Kastenfenster, zweimal Einfachglas", 2.8, 0.76),
    "kasten_saniert": Glazing("Kastenfenster, innen Wärmeschutzglas", 0.9, 0.52),
}
#: Glazings that belong into a box-type window.
BOX_GLAZINGS = ("kasten", "kasten_saniert")

#: Typical frames (U_f per DIN EN ISO 10077-2), rounded values of products of
#: each period.
FRAMES = {
    "holz_alt": Frame("Holz, alt (68 mm)", 1.9),
    "holz": Frame("Holz (78-92 mm)", 1.3),
    "kunststoff_alt": Frame("Kunststoff, 3 Kammern", 1.8),
    "kunststoff": Frame("Kunststoff, 5-6 Kammern", 1.2),
    "alu_ohne_trennung": Frame("Aluminium ohne thermische Trennung", 5.9),
    "alu": Frame("Aluminium, thermisch getrennt", 1.6),
    "passivhaus": Frame("gedämmter Passivhausrahmen", 0.8),
    "kasten": Frame("Kastenfenster, zwei Holzflügel (je 45 mm)", 1.2),     # coupled_u(2.4, 2.4)
}

#: Typical linear thermal transmittance of the glass edge psi_g, W/(m K), in
#: the range of the tables of DIN EN ISO 10077-1, annex G.
SPACERS = {
    "aluminium": 0.08,
    "edelstahl": 0.06,
    "warme_kante": 0.04,
    "keiner": 0.0,      # single glazing
}

#: Typical shading factors F_c for 2- and 3-fold glazing, rounded from
#: DIN 4108-2:2013-02, table 7.
SHADING = {
    "keine": 1.0,
    "innen_jalousie": 0.75,
    "aussen_rollladen": 0.30,
    "aussen_jalousie": 0.25,
    "aussen_markise": 0.40,
}


def coupled_u(U_1, U_2, R_s=0.18):
    """U-value of two windows, panes or sashes behind each other (box-type window).

    DIN EN ISO 10077-1, double windows: 1/(1/U_1 - R_si + R_s - R_se + 1/U_2)
    with R_si = 0.13, R_se = 0.04 and the resistance R_s of the air between them
    in m^2 K/W (0.18: uncoated glass, more than 15 mm apart).

    Examples
    --------
    >>> round(coupled_u(5.8, 5.8), 2), round(coupled_u(5.8, 1.1), 2)
    (2.82, 0.92)
    """
    return 1.0/(1.0/U_1 - 0.13 + R_s - 0.04 + 1.0/U_2)


def shutter_delta_R(R_sh=SHUTTER_R_SH["kunststoff"], air_class=3):
    """Additional thermal resistance of a closed external shutter, m^2 K/W.

    Delta R = a R_sh + b with the coefficients of DIN EN ISO 10077-1
    by air permeability class (1: very high, 5: tight; an ordinary roller
    shutter in guide rails is usually taken as class 3).
    """
    if R_sh >= 0.3:
        raise ValueError("the formula holds for R_sh < 0.3 m^2 K/W")
    a, b = SHUTTER_DELTA_R[air_class]
    return a*R_sh + b


def with_shutter(U_w, delta_R):
    """Thermal transmittance in W/(m^2 K) of a window with a closed shutter, 1/(1/U_w + Delta R)."""
    return 1.0/(1.0/U_w + delta_R)


@dataclass
class Window:
    """A rectangular window with a frame of constant width.

    Parameters
    ----------
    width, height : float
        Outer dimensions of the frame in m.
    glazing : Glazing
    frame : Frame
    frame_width : float
        Visible frame width in m (sash and frame together, typically 0.10 to 0.13).
    psi_g : float
        Linear thermal transmittance of the glass edge in W/(m K).
    mullions : int
        Number of vertical mullions (sash bars of full frame width), dividing
        the glazing into mullions + 1 panes.
    """

    width: float
    height: float
    glazing: Glazing
    frame: Frame
    frame_width: float = 0.115
    psi_g: float = SPACERS["warme_kante"]
    mullions: int = 0

    @property
    def A_w(self):
        """Window area in m^2."""
        return self.width*self.height

    @property
    def _pane_width(self):
        n = self.mullions + 1
        return (self.width - 2*self.frame_width - self.mullions*self.frame_width)/n

    @property
    def _pane_height(self):
        return self.height - 2*self.frame_width

    @property
    def A_g(self):
        """Glazed area in m^2."""
        return (self.mullions + 1)*self._pane_width*self._pane_height

    @property
    def A_f(self):
        """Frame area in m^2."""
        return self.A_w - self.A_g

    @property
    def l_g(self):
        """Visible perimeter of the glazing in m."""
        return (self.mullions + 1)*2*(self._pane_width + self._pane_height)

    @property
    def frame_fraction(self):
        """Frame fraction A_f/A_w."""
        return self.A_f/self.A_w

    @property
    def U_w(self):
        """Thermal transmittance of the window in W/(m^2 K), DIN EN ISO 10077-1."""
        return (self.A_g*self.glazing.U_g + self.A_f*self.frame.U_f + self.l_g*self.psi_g)/self.A_w

    @property
    def g_w(self):
        """Solar energy transmittance of the whole window, g A_g/A_w."""
        return self.glazing.g*self.A_g/self.A_w

    def solar_gain(self, irradiance, F_c=1.0, F_s=1.0):
        """Solar heat gain in W for the irradiance (W/m^2) on the window plane."""
        return self.glazing.g*self.A_g*F_c*F_s*irradiance

    def heat_loss(self, theta_i, theta_e):
        """Transmission heat loss in W."""
        return self.U_w*self.A_w*(theta_i - theta_e)
