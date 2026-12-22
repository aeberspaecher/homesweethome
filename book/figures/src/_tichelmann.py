"""The example strand of the section on the Tichelmann return: five equal radiators, return direct or Tichelmann."""
from homesweethome.building import from_dict
from homesweethome.hvac import balance

DIAMETERS = (0.020, 0.020, 0.016, 0.016, 0.013)
LENGTH = 6.0


def strand(layout):
    """Balance of five equal rooms (1 kW each) at 60 degC with one strand of 5 x 6 m."""
    rooms = [{"name": f"HK {k}", "area": 15.0, "elements": [{"assembly": "wand", "area": 21.7}],
              "emitters": [{"phi_n": 1500}]} for k in range(1, 6)]
    return balance(from_dict({
        "name": "Strang", "assemblies": {"wand": {"U": 1.0}}, "rooms": rooms,
        "heating": {"circuits": [{"name": "HK", "theta_v": 60, "theta_r": 50, "strands": [
            {"name": "S", "layout": layout, "d": DIAMETERS[0],
             "emitters": [[f"HK {k + 1}", LENGTH, d] for k, d in enumerate(DIAMETERS)]}]}]}}))
