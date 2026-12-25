"""Drying laundry in a room: how long does it take, and where does the water go?

A load of washing brings two to four litres of water into a room within hours. This module
follows that water minute by minute: from the laundry into the air, from there out of the window, into a
dehumidifier, into plaster and furniture, or onto the pane.

**Laundry.** The wet cloth takes the temperature theta_w at which the heat it gets from the
room covers the evaporation (a wet bulb with some radiation),

    (h_c + h_r) (theta_a - theta_w) = L beta (c_sat(theta_w) - c),   beta = h_c/(rho c_p),

and the load loses E = beta A w (c_sat(theta_w) - c). The damper the air, the slower it dries. The wet
share w of the area A is 1 until `CRITICAL_SHARE` of the water is left and then falls
in proportion to the rest: seams and thick pieces dry last. A is not the area of the cloth but an effective
one, since the pieces hang close together; `AREA_PER_KG` is set so that the model meets the
measurements in Glasgow (Menon and Porteous): a load of 3.8 to 4.8 kg gives off 2.0 to 2.5 kg of
water, 88 % of it in the first four hours, at 21 degC and 47.5 % relative humidity.

**Room.** One air node with the water balance

    V dc/dt = E + G + q (c_e - c) - buffer - pane - dehumidifier

and one node for the heat stored in walls and furniture. Plaster, furniture, books and bedding take
up moisture like one store with a time constant (`BUFFER_CAPACITY`, `BUFFER_TIME`), both derived from
the hygric inertia measured in a student's room with plastered walls (Vereecken et al.). An ideal
heater holds the air at its set point, up to its largest power, and is off while the window is
open. Evaporation cools the room, a dehumidifier gives back that heat and its own electricity.

**Surfaces.** Spots on the outer walls have the temperature given by their temperature factor f_Rsi
(`homesweethome.details`) and the mean outside temperature of the last 24 hours; at 80 % relative
humidity mould may grow if that lasts for days (DIN 4108-2). The pane follows the outside air at once;
what condenses there stays as a film and evaporates again.

**Airing.** Air flow through an open window on one side of the room after EN 15242:

    q = A_open/2 sqrt(0.01 + 0.001 v^2 + 0.0035 H abs(theta_a - theta_e))   in m^3/s.

Left out: air from other rooms (the door is shut), sun, the colder edge of the pane, the
fan of the dehumidifier blowing on the laundry (it would dry faster), and the water that stays in
cloth in equilibrium with the air: "dry" means dry for the cupboard, `DRY_SHARE`.
The heat and mass transfer coefficients are typical values for still air.

References
----------
R. Menon, C. Porteous: Design Guide: Healthy Low Energy Home Laundering. MEARU, The Glasgow School of
Art, 2011 (drying test, p. 19).
C. Porteous et al.: Domestic laundering: Environmental audit in Glasgow with emphasis on passive indoor
drying and air quality. Indoor and Built Environment 23 (2014) 373-392.
E. Vereecken, S. Roels, H. Janssen: In situ determination of the moisture buffering potential of room
enclosures. Building Simulation 2009, Glasgow, 835-842.
EN 15242:2007, air flow through windows (after W. de Gids, H. Phaff 1982).
Meaco: MeacoDry Arete One, product sheet (extraction and power of the 20 l model).

Examples
--------
>>> from homesweethome.building import example
>>> room = DryingRoom.from_building(example("einfamilienhaus_1965"), "Eltern")
>>> r = simulate(room, 48, theta_e=0.0, phi_e=0.85, loads=[(0, 2.25)])
>>> 5 < r.drying_time() < 48
True
"""

import math
from dataclasses import dataclass, field

import numpy as np

from .airtightness import infiltration_air_change
from .constants import MOULD_PHI_CRIT, R_SI, R_VAPOUR, RHO_CP_AIR, T_ZERO_CELSIUS
from .hygrothermal import H_V
from .moisture import _A_ICE, _A_WATER, _B_ICE, _B_WATER, _P0
from .transient import dynamic_characteristics

#: Residual moisture of cotton after spinning, kg water per kg dry laundry, at 1400 rpm (buyer's guide of
#: Coolblue: 53, 50 and 44 % at 1200, 1400 and 1600 rpm; EU product fiche Samsung WW80J6400EW: 44 %).
RESIDUAL_MOISTURE = 0.50
#: Heat transfer by convection at laundry, walls and pane, W/(m^2 K) (still air).
H_CONVECTION = 2.5
#: Effective radiative part at the laundry, W/(m^2 K): less than half of the 5.7 of a free surface,
#: since the pieces mostly face each other (assumption; `AREA_PER_KG` is fitted with it).
H_RADIATION = 2.0
#: Share of the water left when the first pieces are dry and the drying slows down (fitted, see module docstring).
CRITICAL_SHARE = 0.15
#: Effective evaporating area, m^2 per kg of dry laundry on a loosely hung rack (fitted, see module docstring).
AREA_PER_KG = 3.4
#: The laundry counts as dry when this share of its water is left.
DRY_SHARE = 0.05
#: Hygric inertia of a student's room, g/(m^3 %), for 8 h and for 1 h of high humidity a day
#: (Vereecken et al. 2009, effective capacitance model).
HYGRIC_INERTIA = {8: 0.72, 1: 0.18}
#: One store with these two numbers gives the measured inertia (`buffer_from_inertia`): kg of water per m^3
#: of room and unit of relative humidity, and its time constant in h.
BUFFER_CAPACITY, BUFFER_TIME = 0.0872, 4.32
#: Extraction in litres per day and electric power in W of a "20 l" dehumidifier (MeacoDry Arete One 20L) at
#: 10, 20, 30 degC (rows) and 50, 60, 80 % relative humidity (columns).
DEHUMIDIFIER_THETA, DEHUMIDIFIER_PHI = (10.0, 20.0, 30.0), (0.50, 0.60, 0.80)
DEHUMIDIFIER_RATE = ((2.0, 3.4, 5.68), (5.78, 8.5, 14.02), (None, 13.78, 20.2))
DEHUMIDIFIER_POWER = ((179.0, 180.0, 184.0), (211.0, 216.0, 225.0), (None, 265.0, 281.0))
#: Coefficients of EN 15242 for airing on one side: turbulence, wind, stack.
AIRING = (0.01, 0.001, 0.0035)

_RHO_CP_H = RHO_CP_AIR/3600.0                        # Wh/(m^3 K)
_BETA = H_CONVECTION/_RHO_CP_H                       # m/h
_L = H_V/3.6e6                                       # kWh/kg


def _c_sat(theta):
    """Vapour density at saturation, kg/m^3 (scalar, as `moisture.absolute_humidity`)."""
    a, b = (_A_WATER, _B_WATER) if theta >= 0 else (_A_ICE, _B_ICE)
    return _P0*math.exp(a*theta/(b + theta))/(R_VAPOUR*(theta + T_ZERO_CELSIUS))


def buffer_from_inertia(hir8=HYGRIC_INERTIA[8], hir1=HYGRIC_INERTIA[1]):
    """Capacity (kg/m^3 per unit of humidity) and time constant (h) of a store with a given hygric inertia.

    The inertia is the water that goes in and out per % when the humidity is high for 8 h (or 1 h) and low
    for the rest of each day. For a store with time constant tau the settled daily swing is
    (1 - e^(-a/tau)) (1 - e^(-(24-a)/tau))/(1 - e^(-24/tau)) of its capacity.

    Examples
    --------
    >>> C, tau = buffer_from_inertia()
    >>> round(C, 3), round(tau, 1)
    (0.087, 4.3)
    """
    from scipy.optimize import brentq

    def swing(a, tau):
        return math.expm1(-a/tau)*math.expm1(-(24 - a)/tau)/-math.expm1(-24/tau)

    tau = brentq(lambda t: swing(1, t)/swing(8, t) - hir1/hir8, 0.3, 200.0)
    return 0.1*hir8/swing(8, tau), tau               # g/% = 0.1 kg per unit


def wet_cloth_temperature(theta_a, c):
    """Temperature (degC) of wet laundry in air of theta_a (degC) with c kg/m^3 of vapour."""
    lo, hi = -20.0, theta_a + 30.0
    k = (H_CONVECTION + H_RADIATION)/(1000.0*_L*_BETA)        # kg/(m^3 K)
    x = min(theta_a, 40.0)
    for _ in range(30):                              # Newton, c_sat is convex: safe from above
        s = _c_sat(x)
        f = s - c - k*(theta_a - x)
        step = f/(s*4100.0/(x + 237.3)**2 + k)
        x = min(max(x - step, lo), hi)
        if abs(step) < 1e-6:
            break
    return x


def window_flow(area, height, theta_i, theta_e, wind=2.0):
    """Outside air (m^3/h) through an open window on one side of a room (EN 15242).

    Examples
    --------
    >>> round(window_flow(1.0, 1.2, 20.0, 0.0))
    563
    """
    t, w, s = AIRING
    return 1800.0*area*math.sqrt(t + w*wind**2 + s*height*abs(theta_i - theta_e))


@dataclass(frozen=True)
class Dehumidifier:
    """A condensing dehumidifier with a hygrostat.

    Parameters
    ----------
    size : float
        Scales extraction and power of the "20 l" device.
    phi_on, phi_off : float
        Switches on above and off below this relative humidity.
    """

    size: float = 1.0
    phi_on: float = 0.50
    phi_off: float = 0.45

    def performance(self, theta, phi):
        """Extraction in kg/h and electric power in W, bilinear in the table of the product sheet.

        Outside the table the edge slopes go on (extraction not below 0).
        """
        th, ph = DEHUMIDIFIER_THETA, DEHUMIDIFIER_PHI
        i, j = (0 if theta < th[1] else 1), (0 if phi < ph[1] else 1)
        x, y = (theta - th[i])/(th[i + 1] - th[i]), (phi - ph[j])/(ph[j + 1] - ph[j])
        out = []
        for tab in (_RATE, _POWER):
            low = tab[i][j] + y*(tab[i][j + 1] - tab[i][j])
            high = tab[i + 1][j] + y*(tab[i + 1][j + 1] - tab[i + 1][j])
            out.append(low + x*(high - low))
        return self.size*max(out[0], 0.0)/24.0, self.size*max(out[1], 0.0)


def _filled(table):
    """The sheet has no value at 30 degC and 50 %: continue the step from 60 % at 20 degC in proportion."""
    a = [list(r) for r in table]
    a[2][0] = a[2][1]*a[1][0]/a[1][1]
    return a


_RATE, _POWER = _filled(DEHUMIDIFIER_RATE), _filled(DEHUMIDIFIER_POWER)


@dataclass(frozen=True)
class DryingRoom:
    """A room in which laundry dries.

    Attributes
    ----------
    volume : float
        Air volume, m^3.
    H : float
        Transmission to the outside, W/K.
    capacity : float
        Heat stored in walls and furniture, Wh/K.
    surface : float
        Area of all surfaces, m^2.
    pane_area, pane_f : float
        Glass area (m^2) and temperature factor of the inner pane.
    open_area, open_height : float
        Clear opening of the window used for airing, m^2 and m.
    air_change : float
        Air change with closed windows, 1/h.
    spots : dict
        Name and temperature factor f_Rsi of the surfaces to watch.
    heater : float
        Largest heating power, W.
    """

    volume: float
    H: float
    capacity: float
    surface: float
    pane_area: float
    pane_f: float
    open_area: float
    open_height: float
    air_change: float
    spots: dict = field(default_factory=dict)
    heater: float = 2500.0

    @classmethod
    def from_building(cls, building, name, spots=None, n50=None, **changes):
        """Take the room `name` from a building; it needs a window described by its parts.

        Closed windows let in n50 times 0.07 (DIN V 18599-2). One sash of the size of the window in the file can be
        opened. Without `spots` the plain outside wall is watched (R_si = 0.25 m^2 K/W).
        """
        from .comfort_map import surface_area
        room = next(r for r in building.rooms if r.name == name)
        H, C, glass, window, wall = 0.0, 60e3*room.area/3600.0, 0.0, None, None
        for e in room.elements:
            if e.to in ("outside", "unheated"):
                H += e.area*(e.U + building.delta_U_tb)*(1.0 if e.to == "outside" else e.b_u)
            a = e.construction.assembly
            if e.construction.kind == "window":
                window = e.construction.window
                glass += e.area*(1.0 - window.frame_fraction)
            elif a is not None and a.homogeneous:
                C += e.area*dynamic_characteristics(a).kappa_i/3600.0
                if e.to == "outside":
                    wall = a
        if window is None:
            raise ValueError(f"{name}: kein Fenster mit Verglasung und Rahmen beschrieben")
        if spots is None:
            spots = {} if wall is None else {"Außenwand": 1.0 - 0.25/(wall.R_T - wall.R_si + 0.25)}
        n50 = building.n50 if n50 is None else n50
        values = dict(volume=room.volume, H=H, capacity=C, surface=surface_area(room), pane_area=glass,
                      pane_f=1.0 - R_SI["horizontal"]*window.glazing.U_g, open_area=window.A_g,
                      open_height=window._pane_height, air_change=float(infiltration_air_change(n50)), spots=dict(spots))
        return cls(**{**values, **changes})


@dataclass
class DryingResult:
    """Series of `simulate`, one value per step (at its end), and what follows from them.

    Attributes
    ----------
    hour : ndarray
        Time since the start, h.
    laundry, buffer, film, air : ndarray
        Water in the laundry, in plaster and furniture, on the pane and in the air, kg.
    phi, theta, theta_w, theta_pane : ndarray
        Relative humidity and temperature of the air, temperature of the laundry and of the pane.
    evaporated, vented, extracted, condensed, released : ndarray
        kg per step: from the laundry, out with the air (negative: in), into the dehumidifier, onto the pane (negative:
        back), and from people.
    heat, electricity : ndarray
        kWh per step of the heater and the dehumidifier.
    mass : ndarray
        Temperature of walls and furniture, degC.
    spots : dict
        Relative humidity at every watched spot.
    """

    room: DryingRoom
    dt: float
    hour: np.ndarray
    laundry: np.ndarray
    buffer: np.ndarray
    film: np.ndarray
    air: np.ndarray
    phi: np.ndarray
    theta: np.ndarray
    theta_w: np.ndarray
    theta_pane: np.ndarray
    mass: np.ndarray
    evaporated: np.ndarray
    vented: np.ndarray
    extracted: np.ndarray
    condensed: np.ndarray
    released: np.ndarray
    heat: np.ndarray
    electricity: np.ndarray
    spots: dict

    def drying_time(self, start=0.0):
        """Hours from `start` (a load is hung up) until it is dry; inf if it never gets there."""
        k = int(round(start/self.dt))
        load = self.laundry[k] + self.evaporated[k]
        dry = np.flatnonzero(self.laundry[k:] <= DRY_SHARE*load)
        return float((dry[0] + 1)*self.dt) if load > 0 and len(dry) else math.inf

    def hours_above(self, spot, limit=MOULD_PHI_CRIT, start=0.0, end=math.inf):
        """Hours between start and end in which the humidity at a spot reaches `limit`."""
        now = (self.hour > start) & (self.hour <= end)
        return float(np.sum(self.spots[spot][now] >= limit)*self.dt)

    def heat_use(self, start=0.0):
        """Heat of the heater from `start` on in kWh, corrected for the heat the walls lost or gained."""
        k = int(round(start/self.dt))
        return float(self.heat[k:].sum() - self.room.capacity*(self.mass[-1] - self.mass[k])/1000.0)


def daily_hours(hours, dt=1/60, spells=((7.0, 10.0),), clock=0.0):
    """Steps (bool array) that lie in daily spells (clock time, minutes), also past midnight; the run starts at `clock`.

    Examples
    --------
    >>> np.flatnonzero(daily_hours(24, dt=1.0, spells=[(22, 480)]))       # asleep from 22 to 6 h
    array([ 0,  1,  2,  3,  4,  5, 22, 23])
    """
    t = clock + np.arange(int(round(hours/dt)))*dt + 1e-9
    return np.any([(t - h) % 24.0 < minutes/60.0 for h, minutes in spells], axis=0)


def simulate(room, hours, theta_e, phi_e, theta_set=20.0, loads=(), airing=False, airing_wet=False,
             dehumidifier=None, source=0.0, phi0=0.5, start=None, wind=2.0, area=None, heating=True, dt=1/60,
             buffer=(BUFFER_CAPACITY, BUFFER_TIME)):
    """Water and heat in a room with drying laundry, step by step.

    Parameters
    ----------
    room : DryingRoom
    hours : float
        Length of the run.
    theta_e, phi_e : float or array_like
        Outside air: constant or one value per hour.
    theta_set : float
        Set point of the heater, degC.
    loads : list of (float, float)
        Hour at which a load is hung up and its water in kg.
    airing : bool or ndarray
        Window open, per step (`daily_hours`).
    airing_wet : bool or ndarray
        Window open in these steps only as long as the laundry is not dry.
    dehumidifier : Dehumidifier, optional
        Runs as long as the laundry is not dry.
    source : float or ndarray
        Water from people, kg/h, per step.
    phi0 : float
        Relative humidity at the start.
    start : DryingResult, optional
        Start with the last state of this run instead.
    wind : float
        Wind speed for the airing, m/s.
    area : float, optional
        Effective area of the laundry in m^2; default from the largest load with `RESIDUAL_MOISTURE` and `AREA_PER_KG`.
    heating : bool
        False: no heating (summer); walls start at theta_set.
    dt : float
        Step, h.
    buffer : (float, float)
        Capacity (kg/m^3 per unit of humidity) and time constant (h) of plaster and furniture.

    Returns
    -------
    DryingResult
    """
    n = int(round(hours/dt))
    per_hour = int(round(1/dt))
    te_h, pe_h = (np.broadcast_to(np.asarray(v, float), (int(math.ceil(hours)),)) if np.ndim(v) == 0
                  else np.asarray(v, float) for v in (theta_e, phi_e))
    if len(te_h)*per_hour < n or len(pe_h)*per_hour < n:
        raise ValueError("theta_e und phi_e brauchen einen Wert je Stunde")
    day = np.array([te_h[max(0, k - 23):k + 1].mean() for k in range(len(te_h))])     # what the walls feel
    airing, airing_wet = (np.broadcast_to(v, (n,)) for v in (airing, airing_wet))
    source = np.broadcast_to(np.asarray(source, float), (n,))
    hang = {}
    for h, w in loads:
        hang[int(round(h/dt))] = hang.get(int(round(h/dt)), 0.0) + w
    if area is None:
        area = max((w for _, w in loads), default=0.0)/RESIDUAL_MOISTURE*AREA_PER_KG

    V, C_b = room.volume, buffer[0]*room.volume
    k_b = C_b/buffer[1]                                          # kg/h per unit of humidity
    if start is not None:
        T, Tm, film, m = start.theta[-1], start.mass[-1], start.film[-1], start.laundry[-1]
        c, phi_b = start.air[-1]/V, start.buffer[-1]/C_b
    else:
        T = Tm = float(theta_set)
        c, phi_b, film, m = phi0*_c_sat(T), phi0, 0.0, 0.0
    G_m = H_CONVECTION*room.surface                              # W/K air to walls and furniture
    C_a = _RHO_CP_H*V                                            # Wh/K
    G_p = _BETA*room.pane_area                                   # m^3/h
    load, wet, running = max(m, 1e-12), m > 0, False
    names = ("laundry", "buffer", "film", "air", "phi", "theta", "theta_w", "theta_pane", "mass", "evaporated", "vented",
             "extracted", "condensed", "released", "heat", "electricity")
    out = np.empty((n, len(names)))
    te_wall = np.empty(n)
    for k in range(n):
        h = k//per_hour
        te, ce = te_h[h], pe_h[h]*_c_sat(te_h[h])
        if k in hang:
            m += hang[k]
            load, wet = m, True
        is_open = bool(airing[k]) or (wet and bool(airing_wet[k]))
        q = room.air_change*V + (window_flow(room.open_area, room.open_height, T, te, wind) if is_open else 0.0)
        # laundry: evaporation -beta A w (c - c_w) enters implicitly
        if m > 0:
            tw = wet_cloth_temperature(T, c)
            cw, G_l = _c_sat(tw), _BETA*area*min(1.0, m/(CRITICAL_SHARE*load))
        else:
            tw, cw, G_l = T, 0.0, 0.0
        # pane: condenses, or evaporates while there is a film
        tp = te + room.pane_f*(T - te)
        cp = _c_sat(tp)
        G = G_p if (c > cp or film > 0) else 0.0
        # dehumidifier
        rate = power = 0.0
        if dehumidifier is not None and wet:
            phi = c/_c_sat(T)
            running = phi > (dehumidifier.phi_off if running else dehumidifier.phi_on)
            if running:
                rate, power = dehumidifier.performance(T, phi)
        else:
            running = False
        cs = _c_sat(T)
        c_new = (V*c + dt*(source[k] + q*ce + G_l*cw + G*cp + k_b*phi_b - rate))/(V + dt*(q + G_l + G + k_b/cs))
        evap = dt*G_l*(cw - c_new)
        if evap > m:                                             # the rest of the water
            evap = m
        cond = max(dt*G*(c_new - cp), -film)
        flux = dt*k_b*(c_new/cs - phi_b)
        vent = dt*q*(c_new - ce)
        # the balance with the limited terms closes exactly
        c += (evap + dt*(source[k] - rate) - cond - flux - vent)/V
        m, film, phi_b = m - evap, film + cond, phi_b + flux/C_b
        if wet and m <= DRY_SHARE*load:
            wet = False
        # heat: implicit in the air and the mass node, W and Wh
        gain = 1000.0*_L*(-evap + cond*room.pane_f + dt*rate)/dt + power
        gain_m = 1000.0*_L*flux/dt
        a11 = C_a/dt + _RHO_CP_H*q + room.H + G_m
        a22 = room.capacity/dt + G_m
        r1 = C_a/dt*T + (_RHO_CP_H*q + room.H)*te + gain
        r2 = room.capacity/dt*Tm + gain_m
        P = 0.0
        if heating and not is_open:
            P = min(max(a11*theta_set - r1 - G_m*(r2 + G_m*theta_set)/a22, 0.0), room.heater)
        T = (r1 + P + G_m*r2/a22)/(a11 - G_m**2/a22)
        Tm = (r2 + G_m*T)/a22
        te_wall[k] = day[h]
        out[k] = (m, C_b*phi_b, film, c*V, c/_c_sat(T), T, tw, tp, Tm, evap, vent, dt*rate, cond, dt*source[k],
                  dt*P/1000.0, dt*power/1000.0)
    s = dict(zip(names, out.T, strict=True))
    p = s["air"]/V*R_VAPOUR*(s["theta"] + T_ZERO_CELSIUS)        # vapour pressure in the room
    from .moisture import saturation_pressure
    spots = {name: np.minimum(p/saturation_pressure(te_wall + f*(s["mass"] - te_wall)), 1.0)
             for name, f in room.spots.items()}
    return DryingResult(room=room, dt=dt, hour=(np.arange(n) + 1)*dt, spots=spots, **s)
