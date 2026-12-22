"""Design heating load room by room, after DIN EN 12831-1 (simplified method).

The design heating load of a room is the heat that keeps it at its design
temperature theta_int on the coldest design day (outside temperature theta_e
of the site, without sun and internal gains):

    Phi_HL,i = Phi_T,i + Phi_V,i + Phi_RH,i .

**Transmission.** Phi_T,i = (H_T,ie + H_T,iue + H_T,ig + H_T,ij)(theta_int,i - theta_e)
with the heat transfer coefficients in W/K

- to outside air: H_T,ie = sum A_k (U_k + Delta U_tb), with the thermal
  bridge surcharge Delta U_tb (0.10 W/(m^2 K) by default, 0.05 or less
  with details after DIN 4108 Beiblatt 2 or calculated, Notebook 201
  (Wärmebrücken-Details));
- through unheated spaces: H_T,iue = sum A_k (U_k + Delta U_tb) b_u;
- to the ground: H_T,ig = f_g1 f_g2 sum A_k U_equiv,k G_w with f_g1 = 1.45,
  f_g2 = (theta_int - theta_me)/(theta_int - theta_e) (annual mean
  theta_me) and G_w = 1.15 for shallow groundwater; U_equiv is computed here
  for a slab on ground by DIN EN ISO 13370 from the characteristic dimension
  B' = A/(0.5 P) and the floor construction, in place of the tables of the
  standard;
- to neighbouring rooms at another temperature theta_j:
  H_T,ij = sum A_k U_k f_ij with f_ij = (theta_int,i - theta_j)/(theta_int,i - theta_e)
  (negative if the neighbour is warmer). An unheated room of the file
  without its own theta gets theta_j from a steady heat balance
  (`unheated_temperatures`).

**Ventilation.** Phi_V,i = rho c_p V_i (theta_int,i - theta_e) with
rho c_p = 0.34 Wh/(m^3 K) and V_i = max(V_inf,i, V_min,i): infiltration
V_inf = 2 V n50 e epsilon (air change at 50 Pa n50 from a blower door test or
an estimate, shielding coefficient e, height factor epsilon by the height
of the room above ground, `height_factor`) and the
hygienic minimum V_min = n_min V. For the whole building only half of the
infiltration is counted (not all facades are on the windward side), and heat
flows between heated rooms cancel.

**Reheat.** Phi_RH = A f_RH for rooms with night setback (f_RH in W/m^2,
zero by default).

This follows the structure of DIN EN 12831-1:2017 and its predecessor
DIN EN 12831:2003, whose table values (shielding, minimum air change, ground
factors) are used; DIN/TS 12831-1:2020 gives the German national values
(design outside temperatures by post code, room temperatures, volume flows
by use). Results agree with the standard's procedure to within the
uncertainty of the input data; for the design of a real heating system use a
complete implementation of the standard.

References
----------
DIN EN 12831-1:2017, DIN/TS 12831-1:2020, DIN EN 12831:2003 with Beiblatt 1,
DIN EN ISO 13370:2017 (ground).
"""

from dataclasses import dataclass, field

import numpy as np

from .constants import F_G1, G_W, HEIGHT_FACTOR, LAMBDA_GROUND, R_SE, R_SI, RHO_CP_AIR, SHIELDING

BOUNDARY = ("outside", "ground", "unheated", "neighbour")


def height_factor(elevation):
    """Height correction factor epsilon of the infiltration (DIN EN 12831:2003, D.9).

    Parameters
    ----------
    elevation : float or None
        Height of the room centre above ground level, m; None counts as low.

    Returns
    -------
    float
        1.0 up to 10 m, 1.2 up to 30 m, 1.5 above.

    Examples
    --------
    >>> height_factor(None), height_factor(4.0), height_factor(12.5), height_factor(40.0)
    (1.0, 1.0, 1.2, 1.5)
    """
    if elevation is None:
        return 1.0
    return next(eps for limit, eps in HEIGHT_FACTOR if elevation <= limit)


def unheated_temperatures(building, theta_e=None):
    """Steady temperatures of the unheated rooms of a building at design conditions.

    An unheated room of the file (``heated: false``) without its own theta
    settles where the heat from its heated neighbours equals its losses to
    outside, ground and by air exchange (DIN EN 12831-1 allows the
    temperature of an adjacent unheated space to be calculated from such a
    heat balance instead of taking b_u):

        sum_k A_k U_k (theta_u - theta_k) + rho c_p n_min V (theta_u - theta_e) = 0,

    with theta_k the outside air, the ground (annual mean) or the
    neighbouring room. Unheated rooms that border each other are solved
    together. Partitions listed in both rooms count once; elements to
    "unheated" of an unheated room are left out.

    Parameters
    ----------
    building : Building
    theta_e : float, optional
        Design outside temperature, degC (default: the building's location).

    Returns
    -------
    dict
        Room name -> temperature in degC for every unheated room without a
        given theta.
    """
    th_e = building.location.theta_e if theta_e is None else theta_e
    th_me = building.location.theta_me
    free = [r for r in building.rooms if not r.heated and not getattr(r, "theta_given", True)]
    if not free:
        return {}
    idx = {r.name: i for i, r in enumerate(free)}
    names = {r.name for r in building.rooms}
    n = len(free)
    A = np.zeros((n, n))
    rhs = np.zeros(n)

    def link(i, other, G):
        A[i, i] += G
        if other in idx:
            A[i, idx[other]] -= G
        else:
            rhs[i] += G*building.room(other).theta

    for r in free:
        i = idx[r.name]
        G_air = RHO_CP_AIR*r.n_min*r.volume/3600
        A[i, i] += G_air
        rhs[i] += G_air*th_e
        own = set()
        for e in r.elements:
            G = e.area*e.U
            if e.to == "outside":
                A[i, i] += G
                rhs[i] += G*th_e
            elif e.to == "neighbour":        # as warm as a heated room, or colder by b_u
                A[i, i] += G
                rhs[i] += G*(20.0 - e.b_u*(20.0 - th_e))
            elif e.to == "ground":
                A[i, i] += G
                rhs[i] += G*th_me
            elif e.to in names:
                own.add(e.to)
                link(i, e.to, G)
        for q in building.rooms:            # partitions listed only in the neighbour
            if q is r or q.name in own:
                continue
            for e in q.elements:
                if e.to == r.name:
                    link(i, q.name, e.area*e.U)
    theta = np.linalg.solve(A, rhs) if np.all(np.diag(A) > 0) else np.full(n, np.nan)
    return {r.name: (float(theta[idx[r.name]]) if np.isfinite(theta[idx[r.name]]) else r.theta)
            for r in free}


def u_ground_slab(area, perimeter, R_floor, wall_thickness=0.3, lambda_ground=LAMBDA_GROUND):
    """U-value of a slab on ground by DIN EN ISO 13370 (section 9.1), W/(m^2 K).

    Parameters
    ----------
    area, perimeter : float
        Floor area (m^2) and exposed perimeter (m) of the whole ground floor.
    R_floor : float
        Thermal resistance of the floor construction (layers only), m^2 K/W.
    wall_thickness : float
        Thickness w of the outside walls, m.
    lambda_ground : float
        Thermal conductivity of the ground, W/(m K).

    Notes
    -----
    Characteristic dimension B' = A/(0.5 P) and equivalent thickness
    d_t = w + lambda (R_si + R_f + R_se); for d_t < B' (poorly insulated)
    U = 2 lambda/(pi B' + d_t) ln(pi B'/d_t + 1), otherwise
    U = lambda/(0.457 B' + d_t).
    """
    B = area/(0.5*perimeter)
    dt = wall_thickness + lambda_ground*(R_SI["down"] + R_floor + R_SE)
    if dt < B:
        return 2*lambda_ground/(np.pi*B + dt)*np.log(np.pi*B/dt + 1)
    return lambda_ground/(0.457*B + dt)


@dataclass
class RoomLoad:
    """Heating load of one room (W) and its parts."""

    name: str
    theta: float
    area: float
    volume: float
    H_ie: float
    H_iue: float
    H_ig: float
    H_ij: float
    phi_T: float
    V_inf: float
    V_min: float
    phi_V: float
    phi_RH: float
    elements: list = field(default_factory=list)   # (element, construction, neighbour, Phi in W)
    #: (element, construction, neighbour, A in m^2, U in W/(m^2 K), H in W/K, reference): the
    #: element's heat flow is H (theta - theta_ref) with theta_ref the design outside temperature
    #: ("e"; to outside, and to unheated spaces with b_u in H), the annual mean outside
    #: temperature ("me"; ground, f_g1 and G_w in H) or the neighbour room's temperature.
    coefficients: list = field(default_factory=list)

    @property
    def phi_HL(self):
        """Design heat load of the room, W: transmission, ventilation and reheat."""
        return self.phi_T + self.phi_V + self.phi_RH

    @property
    def specific(self):
        """W per m^2 of floor area."""
        return self.phi_HL/self.area

    @property
    def V(self):
        """Design air volume flow, m^3/h."""
        return max(self.V_inf, self.V_min)


@dataclass
class HeatLoad:
    """Heating load of a building."""

    building: object
    rooms: list
    theta_e: float
    phi_T: float           # building: transmission to outside, unheated and ground, W
    phi_V: float           # building: ventilation with half the infiltration, W
    phi_RH: float

    @property
    def phi_HL(self):
        """Design heating load of the building, W."""
        return self.phi_T + self.phi_V + self.phi_RH

    @property
    def sum_rooms(self):
        """Sum of the room loads (larger than the building load), W."""
        return sum(r.phi_HL for r in self.rooms)

    @property
    def specific(self):
        """Building load per m^2 of heated floor area, W/m^2."""
        return self.phi_HL/self.building.heated_area

    def by_construction(self):
        """Transmission to outside, unheated and ground by construction name, W."""
        out = {}
        for r in self.rooms:
            for _, cname, to, phi in r.elements:
                if to in BOUNDARY:
                    out[cname] = out.get(cname, 0.0) + phi
        return out

    def table(self):
        """Rows (room, theta, A, Phi_T, Phi_V, Phi_RH, Phi_HL, W/m^2)."""
        return [(r.name, r.theta, r.area, r.phi_T, r.phi_V, r.phi_RH, r.phi_HL, r.specific)
                for r in self.rooms]

    def summary(self):
        """Table of the rooms and the building as text (German headings)."""
        lines = [f"{'Raum':16s} {'θ_int':>6s} {'A [m²]':>7s} {'Φ_T [W]':>8s} {'Φ_V [W]':>8s} "
                 f"{'Φ_HL [W]':>9s} {'W/m²':>6s}"]
        for name, th, A, pT, pV, _pR, pHL, sp in self.table():
            lines.append(f"{name[:16]:16s} {th:6.0f} {A:7.1f} {pT:8.0f} {pV:8.0f} {pHL:9.0f} {sp:6.0f}")
        lines.append(f"{'Summe Räume':16s} {'':6s} {self.building.heated_area:7.1f} "
                     f"{sum(r.phi_T for r in self.rooms):8.0f} {sum(r.phi_V for r in self.rooms):8.0f} "
                     f"{self.sum_rooms:9.0f}")
        lines.append(f"Gebäudeheizlast Φ_HL = {self.phi_HL/1000:.1f} kW "
                     f"({self.specific:.0f} W/m², Φ_T = {self.phi_T/1000:.1f} kW, "
                     f"Φ_V = {self.phi_V/1000:.1f} kW) bei θ_e = {self.theta_e:.1f} °C")
        return "\n".join(lines)


def heat_load(building, theta_e=None, f_RH=0.0, delta_U_tb=None):
    """Design heating load of every room and of the building.

    Parameters
    ----------
    building : Building
    theta_e : float, optional
        Design outside temperature, degC (default: the building's location).
    f_RH : float
        Reheat factor in W/m^2 for all rooms.
    delta_U_tb : float, optional
        Thermal bridge surcharge in W/(m^2 K) (default: the building's).

    Returns
    -------
    HeatLoad
    """
    th_e = building.location.theta_e if theta_e is None else theta_e
    th_me = building.location.theta_me
    dU = building.delta_U_tb if delta_U_tb is None else delta_U_tb
    e_one, e_many = SHIELDING[building.shielding]
    g = building.ground or {}
    theta_u = unheated_temperatures(building, th_e)
    rooms = []
    bphi_T = bphi_V = bphi_RH = 0.0
    for r in building.rooms:
        if not r.heated:
            continue
        th_i = r.theta
        dT = th_i - th_e
        H = {"ie": 0.0, "iue": 0.0, "ig": 0.0, "ij": 0.0}
        parts, coef = [], []
        for e in r.elements:
            if e.to == "outside":
                h = e.area*(e.U + dU)
                H["ie"] += h
                coef.append((h, "e"))
            elif e.to == "unheated":
                if e.b_u is None:
                    raise ValueError(f"{r.name}: element to 'unheated' needs b_u")
                h = e.area*(e.U + dU)*e.b_u
                H["iue"] += h
                coef.append((h, "e"))
            elif e.to == "neighbour":        # party wall: no thermal bridges, b_u = 0 for a heated neighbour
                h = e.area*e.U*e.b_u
                H["iue"] += h
                coef.append((h, "e"))
            elif e.to == "ground":
                A_g = g.get("area", e.area)
                P_g = e.perimeter or g.get("perimeter")
                if P_g is None:
                    raise ValueError("ground floor needs a perimeter (element or building.ground)")
                R_f = max(1.0/e.U - R_SI["down"], 0.0) if e.construction.assembly is None else \
                    float(sum(e.construction.assembly.layer_resistances()))
                U_eq = u_ground_slab(A_g, P_g, R_f, g.get("wall_thickness", 0.3))
                f_g2 = (th_i - th_me)/dT
                h = F_G1*f_g2*e.area*U_eq*G_W[bool(building.groundwater_shallow)]
                H["ig"] += h
                coef.append((F_G1*e.area*U_eq*G_W[bool(building.groundwater_shallow)], "me"))
            else:
                th_j = theta_u.get(e.to, building.room(e.to).theta)
                h = e.area*e.U*(th_i - th_j)/dT
                H["ij"] += h
                coef.append((e.area*e.U, e.to))
            parts.append((e.name or e.construction.name, e.construction.name, e.to, h*dT))
            c, ref = coef[-1]
            coef[-1] = (e.name or e.construction.name, e.construction.name, e.to, e.area, e.U, c, ref)
        phi_T = sum(H.values())*dT
        n_open = r.exposed_openings()
        e_shield = 0.0 if n_open == 0 else (e_one if n_open == 1 else e_many)
        V_inf = 2*r.volume*building.n50*e_shield*height_factor(r.elevation)
        V_min = r.n_min*r.volume
        phi_V = RHO_CP_AIR*max(V_inf, V_min)/3600*dT
        phi_RH = f_RH*r.area
        rooms.append(RoomLoad(r.name, th_i, r.area, r.volume, H["ie"], H["iue"], H["ig"], H["ij"],
                              phi_T, V_inf, V_min, phi_V, phi_RH, parts, coef))
        bphi_T += (H["ie"] + H["iue"] + H["ig"])*dT
        bphi_V += RHO_CP_AIR*max(0.5*V_inf, V_min)/3600*dT
        bphi_RH += phi_RH
    return HeatLoad(building, rooms, th_e, bphi_T, bphi_V, bphi_RH)
