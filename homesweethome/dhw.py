"""Domestic hot water: demand, storage and circulation losses, hygiene.

The useful heat of a draw of V litres heated from the cold water
temperature theta_cw to theta_hot is Q = 1.163 Wh/(l K) V (theta_hot -
theta_cw). The losses of a central system often reach the same order:

* A storage tank loses its standing loss S (W, measured at 45 K difference
  per EU regulation 812/2013 and EN 12897) scaled to the actual difference,
  P = S (theta_store - theta_room)/45 K.
* A circulation pipe that runs loses per metre q = (theta_w - theta_room)/(R_ins + R_se)
  with the cylindrical insulation resistance R_ins = ln(D/d)/(2 pi lambda)
  and the outer surface resistance R_se = 1/(h pi D). A pipe that is switched
  off cools down (time constant of one to two hours for an insulated pipe of
  18 mm) and loses its heat content once per start.

DVGW W 551 asks for 60 degC at the outlet of the storage tank and 55 degC in
the circulation return in large installations (tank over 400 l or more than
3 l in a pipe to the furthest tap); for small ones it recommends the same.
The GModG (Anlage 8) sets the minimum insulation thickness of hot water
pipes.

References
----------
Gebäudemodernisierungsgesetz (GModG) vom 23.07.2026, Anlage 8.
DVGW-Arbeitsblatt W 551, Trinkwassererwärmungs- und Trinkwasserleitungsanlagen;
technische Maßnahmen zur Verminderung des Legionellenwachstums.
Delegierte Verordnung (EU) Nr. 812/2013 (energy label of water heaters and
storage tanks); DIN EN 12897 (indirectly heated storage tanks).
DIN V 18599-8, Nutz- und Endenergiebedarf von Warmwasserbereitungssystemen.

Examples
--------
>>> round(float(draw_energy(40, 45.0, 10.0)), 3)     # kWh for 40 l at 45 degC
1.628
"""

import numpy as np

from .constants import (DHW_LARGE_STORAGE, DHW_PIPE_VOLUME_LIMIT, DHW_RETURN_MIN, DHW_STORAGE_MIN,
                        PIPE_INSULATION_GMODG, PIPE_INSULATION_LAMBDA, STANDING_LOSS_DELTA_T,
                        WATER_HEAT_CAPACITY)


def draw_energy(litres, theta_hot, theta_cold=10.0):
    """Useful heat of a draw, kWh."""
    return WATER_HEAT_CAPACITY*np.asarray(litres, dtype=float)*(theta_hot - theta_cold)/1000.0


def mixed_volume(litres_at_tap, theta_tap, theta_hot, theta_cold=10.0):
    """Volume of hot water (theta_hot) needed for a draw at the mixed temperature theta_tap, l."""
    return np.asarray(litres_at_tap, dtype=float)*(theta_tap - theta_cold)/(theta_hot - theta_cold)


def storage_loss(standing_loss, theta_store, theta_room=20.0):
    """Heat loss of a storage tank, W, from the label value S (W at 45 K)."""
    return standing_loss*(np.asarray(theta_store, dtype=float) - theta_room)/STANDING_LOSS_DELTA_T


def gmodg_insulation(d_inner):
    """Minimum insulation thickness (m) of a hot water pipe by GModG Anlage 8 (lambda = 0.035)."""
    for d_max, s in PIPE_INSULATION_GMODG:
        if d_inner <= d_max:
            return s
    return min(d_inner, 0.100)


def pipe_loss(d_outer, insulation, theta_water, theta_room=20.0, lambda_ins=PIPE_INSULATION_LAMBDA,
              h_out=8.0):
    """Heat loss of an insulated pipe per metre, W/m.

    Parameters
    ----------
    d_outer : float
        Outer diameter of the pipe, m.
    insulation : float
        Thickness of the insulation, m (0 for a bare pipe).
    theta_water, theta_room : float
        Water and surrounding air temperature, degC.
    lambda_ins : float
        Thermal conductivity of the insulation, W/(m K).
    h_out : float
        Outer surface coefficient (convection and radiation), W/(m^2 K).
    """
    D = d_outer + 2.0*insulation
    R_ins = np.log(D/d_outer)/(2.0*np.pi*lambda_ins) if insulation > 0 else 0.0
    R_se = 1.0/(h_out*np.pi*D)
    return (np.asarray(theta_water, dtype=float) - theta_room)/(R_ins + R_se)


def pipe_heat_capacity(d_inner, d_outer, length, rho_c_wall=3.45e6):
    """Heat capacity of a water-filled pipe (water plus wall, copper by default), J/K."""
    water = np.pi/4.0*d_inner**2*4.18e6
    wall = np.pi/4.0*(d_outer**2 - d_inner**2)*rho_c_wall
    return (water + wall)*length


def pipe_volume(d_inner, length):
    """Water content of a pipe, litres."""
    return np.pi/4.0*d_inner**2*length*1000.0


def hygiene_check(theta_store, theta_return=None, storage_volume=0.0, pipe_litres=0.0):
    """Check temperatures against DVGW W 551.

    Returns
    -------
    dict
        large (bool): large installation in the sense of W 551; storage_ok,
        return_ok (bool or None); and the required values.
    """
    large = storage_volume > DHW_LARGE_STORAGE or pipe_litres > DHW_PIPE_VOLUME_LIMIT
    return {"large": large,
            "storage_ok": theta_store >= DHW_STORAGE_MIN,
            "return_ok": None if theta_return is None else theta_return >= DHW_RETURN_MIN,
            "required_storage": DHW_STORAGE_MIN, "required_return": DHW_RETURN_MIN}
