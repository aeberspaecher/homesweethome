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
The circulation pump may stand still for at most 8 hours a day there. The GModG
(Anlage 8) sets the minimum insulation thickness of hot water pipes.

`pipe_day` follows the temperature of a pipe through a day in which the pump and the
draws fill it with hot water again and again. `hot_water` puts everything together for
one house: useful heat, losses, energy, cost, hygiene and what each improvement saves.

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

from .constants import (CO2_FACTOR, DHW_LARGE_STORAGE, DHW_LOOP_DROP, DHW_PIPE_VOLUME_LIMIT, DHW_PUMP_OFF_MAX,
                        DHW_RETURN_MIN, DHW_STORAGE_MIN, DHW_STORAGE_MIN_SMALL, GAS_PRICE, HP_ELECTRICITY_PRICE, LEGIONELLA_RANGE,
                        PIPE_INSULATION_GMODG, PIPE_INSULATION_LAMBDA, STANDING_LOSS_DELTA_T,
                        STORAGE_CLASS_LOSS, WATER_HEAT_CAPACITY)


def draw_energy(litres, theta_hot, theta_cold=10.0):
    """Useful heat of a draw, kWh."""
    return WATER_HEAT_CAPACITY*np.asarray(litres, dtype=float)*(theta_hot - theta_cold)/1000.0


def mixed_volume(litres_at_tap, theta_tap, theta_hot, theta_cold=10.0):
    """Volume of hot water (theta_hot) needed for a draw at the mixed temperature theta_tap, l."""
    return np.asarray(litres_at_tap, dtype=float)*(theta_tap - theta_cold)/(theta_hot - theta_cold)


def storage_loss(standing_loss, theta_store, theta_room=20.0):
    """Heat loss of a storage tank, W, from the label value S (W at 45 K)."""
    return standing_loss*(np.asarray(theta_store, dtype=float) - theta_room)/STANDING_LOSS_DELTA_T


def class_loss(volume, energy_class):
    """Standing loss S (W at 45 K) at the upper limit of an energy class for a tank of `volume` litres.

    Examples
    --------
    >>> round(class_loss(300, "B"), 1)
    70.1
    """
    a, b = STORAGE_CLASS_LOSS[energy_class]
    return a + b*float(volume)**0.4 if volume > 0 else 0.0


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


#: Hours of the day in which hot water is drawn, the example day of Notebook 430
#: (Trinkwarmwasser); every draw is placed in the middle of its hour.
DRAW_HOURS = (6, 7, 8, 12, 13, 17, 19, 20, 21)
#: Steps of `pipe_day` per hour (5 minutes, also the run of a pump started by a button).
STEPS = 12
#: Copper pipes offered for the supply: inner diameter -> outer diameter, m. The
#: circulation return is one of 15 x 1 mm.
COPPER = {0.013: 0.015, 0.016: 0.018, 0.020: 0.022, 0.025: 0.028}
RETURN_PIPE = (0.013, 0.015)
#: Temperature below which the water at the tap counts as not yet warm, degC, and the
#: flow of a tap or shower, l/min (assumption).
TAP_WARM, TAP_FLOW = 40.0, 8.0
#: Rough costs in EUR of the improvements in `hot_water` (assumptions): timer, start by
#: button, closing off the circulation, pipe insulation per m as own work, new tank.
DHW_COSTS = {"zeitschaltuhr": 60.0, "taster": 250.0, "aus": 200.0, "rohr": 4.0, "speicher": 2000.0}
#: Improvements that take longer than this to pay back are left out of "together", years.
PAYBACK_MAX = 30.0


def pipe_day(filled, theta_hot, theta_room, capacity, ua):
    """Temperature and heat loss of a pipe through a day that repeats itself.

    While hot water flows the pipe has its temperature; otherwise it cools down
    exponentially with the time constant capacity/ua. All arguments are per metre
    or for the whole pipe alike.

    Parameters
    ----------
    filled : array_like of bool
        For equal steps of the day: hot water flows.
    theta_hot, theta_room : float
        Water and surrounding air temperature, degC.
    capacity : float
        Heat capacity of pipe and water, J/K.
    ua : float
        Heat loss coefficient, W/K.

    Returns
    -------
    theta : ndarray
        Temperature at the end of each step, degC.
    before : ndarray
        Temperature at its beginning, degC.
    loss : float
        Heat lost in a day, kWh.

    Examples
    --------
    >>> theta, before, loss = pipe_day([True]*24, 60.0, 20.0, 1000.0, 0.2)
    >>> round(loss, 3)       # 0.2 W/K * 40 K * 24 h
    0.192
    """
    filled = np.asarray(filled, dtype=bool)
    n = len(filled)
    if not filled.any():
        still = np.full(n, float(theta_room))
        return still, still.copy(), 0.0
    dt = 86400.0/n
    decay = np.exp(-ua*dt/capacity)
    steps = np.arange(n)
    # steps since the pipe was last filled, looking back into the day before
    last = np.maximum.accumulate(np.where(np.r_[filled, filled], np.arange(2*n), -1))[n:] - n
    theta = theta_room + (theta_hot - theta_room)*decay**(steps - last)
    before = np.roll(theta, 1)
    # what flows in replaces what the pipe has lost: hot water during the step, and the refill
    supplied = filled*(ua*(theta_hot - theta_room)*dt + capacity*(theta_hot - before))
    return theta, before, float(supplied.sum())/3.6e6


def _system(c, te):
    """Heat, energy and pipe temperatures of one configuration of `hot_water` (dict c)."""
    d_i, hot = c["diameter"], c["theta_store"]
    n = 24*STEPS
    draw = np.zeros(n, bool)
    draw[[h*STEPS + STEPS//2 for h in DRAW_HOURS]] = True
    if c["pump"] == "stunden":
        pump = np.repeat(np.isin(np.arange(24), c["hours"]), STEPS)
    elif c["pump"] == "taster":
        pump = np.roll(draw, -1)                    # pressed five minutes before the draw
    else:
        pump = np.zeros(n, bool)
    pipes = [("supply", d_i, COPPER[d_i], pump | draw, hot)]
    if c["pump"] != "keine":
        pipes.append(("return", *RETURN_PIPE, pump, hot - DHW_LOOP_DROP))
    cellar = min(c["cellar_length"], c["length"])
    loss = {"cellar": 0.0, "heated": 0.0}
    curves, running, cold = {}, 0.0, np.zeros(n)
    for name, di, da, filled, theta in pipes:
        s = c["insulation"] if c["insulation"] is not None else gmodg_insulation(di)
        ua, cap = float(pipe_loss(da, s, 1.0, 0.0)), pipe_heat_capacity(di, da, 1.0)
        mean = np.zeros(n)
        for place, length, room in (("cellar", cellar, c["theta_cellar"]), ("heated", c["length"] - cellar, 20.0)):
            if length <= 0:
                continue
            t, before, q = pipe_day(filled, theta, room, cap, ua)
            loss[place] += q*length*365
            running += ua*length*(theta - room)
            mean += t*length/c["length"]
            if name == "supply":
                cold += (before < TAP_WARM)*length       # metres that must be run off first
        curves[name] = mean
    # water to run off until the tap is warm: the pipe wall takes heat as well
    per_m = pipe_volume(d_i, 1.0)*pipe_heat_capacity(d_i, COPPER[d_i], 1.0)/(np.pi/4*d_i**2*4.18e6)
    waste = float((cold*draw*~pump).sum())*per_m*365
    store = float(storage_loss(c["standing_loss"], hot, c["theta_cellar"] if c["store_in_cellar"] else 20.0))*8.76
    useful = float(draw_energy(c["persons"]*c["litres"], 40.0))*365
    season = np.repeat(te.reshape(-1, 24).mean(axis=1) < 15.0, 24)
    gain = (loss["heated"] + (0.0 if c["store_in_cellar"] else store))*season.mean()
    heat = useful + store + loss["cellar"] + loss["heated"]
    if c["heating"] == "waermepumpe":
        from .hvac.heat_pump import HeatPump
        hp = HeatPump()
        per_heat = float((1.0/hp.cop(hot + 5.0, te)).mean())
        per_gain = float((1.0/hp.cop(45.0, te[season])).mean()) if season.any() else 0.0
    else:
        per_heat = per_gain = 1.0/(0.90 if c["heating"] == "gas" else 1.0)
    carrier = "gas" if c["heating"] == "gas" else "strom"
    hours = float(pump.sum())/STEPS
    w_pump = c["pump_power"]*hours*0.365
    final, credit = heat*per_heat, gain*per_gain
    price = {"gas": c["gas"], "waermepumpe": c["electricity"], "strom": c["household_price"]}[c["heating"]]
    lo, hi = LEGIONELLA_RANGE
    return {"useful": useful, "store": store, "pipe_cellar": loss["cellar"], "pipe_heated": loss["heated"],
            "heat": heat, "gain": gain, "final": final, "credit": credit, "pump_energy": w_pump, "hours": hours,
            "cost": (final - credit)*price + w_pump*c["household_price"],
            "co2": (final - credit)*CO2_FACTOR[carrier] + w_pump*CO2_FACTOR["strom"],
            "waste": waste, "wait": c["length"]*per_m/TAP_FLOW*60.0,
            "flow": running/(WATER_HEAT_CAPACITY*DHW_LOOP_DROP) if c["pump"] != "keine" else 0.0,
            "curves": curves, "pump": pump, "efficiency": useful/heat if heat else None,
            "lukewarm": {k: float(((v >= lo) & (v <= hi)).sum())/STEPS for k, v in curves.items()}}


def hot_water(building=None, climate="mittel", heating="gas", persons=3, litres=45.0, volume=300.0,
              energy_class="C", standing_loss=None, theta_store=60.0, store_in_cellar=True, length=12.0,
              cellar_length=6.0, diameter=0.016, insulation=0.009, pump="stunden", hours=tuple(range(24)),
              pump_power=15.0, theta_cellar=15.0, gas=GAS_PRICE, electricity=HP_ELECTRICITY_PRICE,
              household_price=None):
    """Hot water of a house: losses of tank and pipes, running time of the pump, hygiene.

    The supply pipe runs from the tank to the furthest tap; with a circulation a return
    pipe (15 x 1 mm) of the same length runs beside it. Every draw and every run of the
    pump fills the pipe with hot water, in between it cools down (`pipe_day`). The
    return is taken 5 K colder than the tank, as DVGW W 551 allows at most. Branches to
    the other taps are left out. Losses within the heated rooms replace heating on days
    colder than 15 degC on average; this share is subtracted from energy cost and CO2.

    Parameters
    ----------
    building : Building, optional
        Not needed; the tools of the Hauslabor page pass the house first.
    climate : str
        Key of `climate.STANDARD_YEARS`.
    heating : str
        "gas" (boiler, 90 %), "waermepumpe" (air/water, supply 5 K above the tank)
        or "strom" (immersion heater).
    persons, litres : float
        Persons and litres at 40 degC per person and day.
    volume : float
        Volume of the tank in litres, 0 without a tank.
    energy_class : str
        Class of the tank (`constants.STORAGE_CLASS_LOSS`), its upper limit counts.
    standing_loss : float, optional
        Standing loss in W at 45 K from the label, instead of the class.
    theta_store : float
        Temperature of the tank, degC.
    store_in_cellar : bool
        Tank in the unheated cellar or in a heated room.
    length, cellar_length : float
        Length of the pipe to the furthest tap and the part of it in the cellar, m.
    diameter : float
        Inner diameter of the supply pipe, m (key of `COPPER`).
    insulation : float or None
        Thickness, m; None for the minimum of GModG Anlage 8.
    pump : str
        "stunden" (runs in the hours of the day in `hours`), "taster" (five minutes
        before every draw) or "keine" (no circulation).
    hours : sequence of int
        Hours of the day, 0 to 23, for "stunden".
    pump_power : float
        Electric power of the pump, W.
    theta_cellar : float
        Temperature of the cellar, degC.
    gas, electricity : float
        Prices in EUR/kWh, gas per kWh of net calorific value, electricity that of the heat pump.
    household_price : float, optional
        Electricity of the household in EUR/kWh, for the pump and for heating with "strom"; default `electricity`,
        one tariff for all.

    Returns
    -------
    dict
        useful, store, pipe_cellar, pipe_heated, heat, gain (heat, kWh/a), final, credit
        and pump_energy (final energy, kWh/a), cost (EUR/a), co2 (kg/a), efficiency,
        flow (l/h the pump needs for 5 K), wait (s at the furthest tap when the pipe is
        cold), waste (l/a run off until it is warm), day (hour, pump, supply, return in
        degC), hygiene, levers (key, label, invest in EUR, final in kWh/a, euro, co2 in
        kg/a, loss, waste, payback in years or None), together (the same for all levers that
        pay back within `PAYBACK_MAX`, with their names in parts, or None) and raise (the
        same for the temperature hygiene asks for, None if the tank has it).
    """
    from .climate import standard_year
    persons, litres, volume = float(persons), float(litres), float(volume)
    length, cellar_length, pump_power = float(length), float(cellar_length), float(pump_power)
    theta_store, diameter = float(theta_store), float(diameter)
    if min(persons, litres, volume, length, cellar_length, pump_power) < 0 or length == 0:
        raise ValueError("Personen, Mengen und Längen dürfen nicht negativ sein, die Leitung braucht eine Länge.")
    if cellar_length > length:
        raise ValueError("Im Keller kann nicht mehr Rohr liegen, als die Leitung lang ist.")
    if not 40.0 <= theta_store <= 80.0:
        raise ValueError("Die Temperatur im Speicher muss zwischen 40 und 80 °C liegen.")
    if heating not in ("gas", "waermepumpe", "strom"):
        raise ValueError("Heizung muss gas, waermepumpe oder strom sein.")
    if pump not in ("stunden", "taster", "keine"):
        raise ValueError("Zirkulation muss stunden, taster oder keine sein.")
    if diameter not in COPPER:
        raise ValueError("Unbekannter Rohrdurchmesser.")
    hours = sorted({int(h) for h in hours if 0 <= int(h) < 24})
    if pump == "stunden" and not hours:
        pump = "keine"
    S = class_loss(volume, energy_class) if standing_loss in (None, "") else float(standing_loss)
    if S < 0:
        raise ValueError("Der Warmhalteverlust darf nicht negativ sein.")
    c = {"heating": heating, "persons": persons, "litres": litres, "standing_loss": S if volume else 0.0,
         "theta_store": theta_store, "store_in_cellar": bool(store_in_cellar), "length": length,
         "cellar_length": cellar_length, "diameter": diameter,
         "insulation": None if insulation is None else float(insulation), "pump": pump, "hours": hours,
         "pump_power": pump_power, "theta_cellar": float(theta_cellar), "gas": float(gas),
         "electricity": float(electricity),
         "household_price": float(electricity if household_price is None else household_price)}
    te = np.asarray(standard_year(climate).theta_e, dtype=float)
    base = _system(c, te)

    litres_pipe = float(pipe_volume(diameter, length))
    large = hygiene_check(theta_store, None, volume, litres_pipe)["large"]
    circulating = pump != "keine"
    required = DHW_STORAGE_MIN if large or circulating else DHW_STORAGE_MIN_SMALL
    off = 24.0 - base["hours"]
    hygiene = {"large": large, "pipe_litres": litres_pipe, "theta_store": theta_store, "required_storage": required,
               "storage_ok": theta_store >= required, "theta_return": theta_store - DHW_LOOP_DROP if circulating else None,
               "return_ok": theta_store - DHW_LOOP_DROP >= DHW_RETURN_MIN if circulating else None,
               "off_hours": off if circulating else None,
               "off_ok": off <= DHW_PUMP_OFF_MAX if circulating else None, "lukewarm": base["lukewarm"]}

    # improvements, each alone against the present state; none may break the rules of a large installation
    steps = []
    if circulating and off < DHW_PUMP_OFF_MAX:
        steps.append(("Pumpe nachts 8 Stunden aus", DHW_COSTS["zeitschaltuhr"],
                      {"pump": "stunden", "hours": list(range(6, 22))}, "pump_night"))
    if pump == "stunden" and not large:
        steps.append(("Pumpe nur auf Knopfdruck", DHW_COSTS["taster"], {"pump": "taster"}, "pump_button"))
    if circulating and not large:
        steps.append(("Zirkulation stilllegen", DHW_COSTS["aus"], {"pump": "keine"}, "pump_off"))
    if c["insulation"] is not None and c["insulation"] < gmodg_insulation(diameter):
        steps.append(("Rohre dämmen wie vorgeschrieben", length*(2 if circulating else 1)*DHW_COSTS["rohr"],
                      {"insulation": None}, "insulation"))
    if volume and S > 1.1*class_loss(volume, "A"):
        steps.append(("Neuer Speicher der Klasse A", DHW_COSTS["speicher"],
                      {"standing_loss": class_loss(volume, "A")}, "store"))
    if theta_store > DHW_STORAGE_MIN:
        steps.append(("Speicher auf 60 °C statt " + f"{theta_store:g}".replace(".", ",") + " °C", 0.0,
                      {"theta_store": DHW_STORAGE_MIN}, "cooler"))

    def compare(label, cost, change, key):
        r = _system({**c, **change}, te)
        euro = base["cost"] - r["cost"]
        saved = base["final"] - base["credit"] + base["pump_energy"] - (r["final"] - r["credit"] + r["pump_energy"])
        return {"key": key, "label": label, "invest": round(cost), "final": round(saved), "euro": round(euro),
                "co2": round(base["co2"] - r["co2"]), "loss": round(base["heat"] - r["heat"]),
                "waste": round(r["waste"] - base["waste"]),
                "payback": round(float(cost/euro), 1) if euro > 1 else None}

    levers = [compare(*s) for s in steps]
    levers.sort(key=lambda r: -r["euro"])
    # together: what pays back in time, and of the ways to run the pump the one that saves most
    # without giving up the comfort
    pays = {r["key"] for r in levers if r["euro"] > 0 and r["invest"] <= PAYBACK_MAX*r["euro"]}
    steps = [s for s in steps if s[3] in pays]
    keys = [s[3] for s in steps]
    drop = {"pump_off"} | ({"pump_night"} if "pump_button" in keys else set())
    chosen = [s for s in steps if s[3] not in drop]
    together = None
    if len(chosen) > 1:
        change = {k: v for s in chosen for k, v in s[2].items()}
        together = compare("Zusammen", sum(s[1] for s in chosen), change, "all")
        together["parts"] = [s[0] for s in chosen]
    out = {k: round(base[k]) for k in ("useful", "store", "pipe_cellar", "pipe_heated", "heat", "gain", "final",
                                       "credit", "pump_energy", "cost", "co2", "waste", "wait", "flow")}
    raised = None
    if theta_store < required:
        raised = compare("", 0.0, {"theta_store": required}, "raise")
    return {**out, "efficiency": None if base["efficiency"] is None else round(base["efficiency"], 3),
            "standing_loss": round(c["standing_loss"], 1), "hours": round(base["hours"], 1), "heating": heating,
            "circulation": pump, "hygiene": hygiene, "levers": levers, "together": together, "raise": raised,
            "day": {"hour": [round((i + 1)/STEPS, 3) for i in range(24*STEPS)],
                    "pump": [bool(v) for v in base["pump"]],
                    **{k: [round(float(t), 1) for t in v] for k, v in base["curves"].items()}}}
