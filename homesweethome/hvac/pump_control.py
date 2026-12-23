"""Setting of heating pumps: control mode, head, part load, and what it does to boiler and heat pump.

**Mode.** The makers agree on the main cases (Wilo-Stratos PICO plus and Grundfos ALPHA2,
operating instructions and data sheets):

* radiators on two pipes: proportional pressure (Delta p-v). Closing thermostatic valves
  lower the flow, the pump lowers its head to as little as half, and the valves stay quiet;
* underfloor heating: constant pressure (Delta p-c), most of the loss is in the loops themselves;
* one-pipe systems and valve blocks: constant pressure or a fixed speed. The water has to go on
  flowing for the radiators further along;
* a heat pump without separator needs its least flow at all times: its pump holds a flow, not a pressure.

**Head.** The balancing gives flow and head at design. A Delta p-v pump is set at the point where
its control line meets the maximum curve, so the number on the dial is larger than the head at
design (`proportional_setting`).

**Part load.** Flows and times follow the load profile of Regulation (EC) 641/2009
(`constants.PUMP_PROFILE`): a quarter of the flow in 44 per cent of the time.

**Spread.** More water (a small spread) lets the supply be cooler for the same heat. A heat pump gains
from that, a condensing boiler only looks at the return, which gets colder with *less* water. The
pump pays with about the third power of the flow. `season_factor` weighs all of it over a year.

**Hydraulic separator** (`separator_temperatures`). If the generator side moves more water than the
circuits, hot supply water runs straight back into the return: the boiler stops condensing. If it moves
less, return water mixes into the supply, and the generator has to run hotter. That costs a heat pump
efficiency, a boiler hardly anything. Thermostats that close reduce only the flow of the circuits, so a
generator pump of fixed speed overheats the return most in mild weather.

References
----------
Regulation (EC) No 641/2009, Annex II (load profile, energy efficiency index).
Wilo-Stratos PICO plus, installation and operating instructions; Wilo, Hydraulischer Abgleich (example of a
house with 0.92 m^3/h at 1.51 m, set to 1.9 m).
Grundfos ALPHA2, data sheet (sizes, choice of the control mode).
VDI 2073-2, Hydraulischer Abgleich.
"""

from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq

from ..constants import BOILER_APPROACH, PUMP_EFFICIENCY, PUMP_PROFILE, PUMP_SIZES, RHO_WATER
from .boiler import boiler_efficiency
from .heat_pump import HeatPump
from .hydraulics import M3H, G, Pump
from .system import _branch_pipe, _path_losses

PRESSURE = RHO_WATER*G          # Pa per m of head
#: Control mode by kind of circuit.
MODE = {"heizkoerper": "proportional", "fussboden": "constant", "einrohr": "constant", "geraet": "flow"}


def circuit_kind(balance, name):
    """Kind of a circuit: "einrohr" (with a one-pipe block), "fussboden" (floor heating only) or "heizkoerper"."""
    rows = [r for r in balance.rows if r.circuit == name]
    if any(r.onepipe for r in rows):
        return "einrohr"
    return "fussboden" if all(r.emitter.area for r in rows) else "heizkoerper"


def proportional_setting(pump, flow, head):
    """Dial value (m) of a Delta p-v pump that gives `head` (m) at `flow` (m^3/h).

    The control line falls from the setting, where it meets the maximum curve, to half of it
    at zero flow (`hydraulics.Pump`).
    """
    top = float(pump.head_max(flow*M3H))
    if head > top:
        raise ValueError("the pump is too small")

    def line(s):
        return s*(0.5 + 0.5*flow/(pump.Q0*np.sqrt(1 - s/pump.H0))) - head

    return head if flow <= 0 or head <= 0 or line(top) <= 0 else brentq(line, head, top)


@dataclass
class PumpSetting:
    """A pump with its setting for a design point; flow in m^3/h, head in m."""

    kind: str
    flow: float
    head: float
    pump: Pump
    ok: bool               # the largest size of `constants.PUMP_SIZES` reaches the design point
    name: str = ""
    circuits: tuple = ()   # names of the circuits it drives

    @property
    def mode(self):
        return self.pump.mode

    def head_at(self, share):
        """Head in m if only this share of the design flow is taken."""
        if self.mode == "flow" or not self.ok:
            return self.head
        return float(self.pump.head(share*self.flow*M3H))

    def power(self, share=1.0):
        """Electrical power in W at a share of the design flow; a pump in flow mode keeps its flow."""
        share = 1.0 if self.mode == "flow" else share
        return float(self.pump.power(share*self.flow*M3H, self.head_at(share)))

    def energy(self, hours):
        """Electricity in kWh for the hours of a heating season, with the load profile."""
        return hours*sum(t*self.power(x) for x, t in PUMP_PROFILE)/1000


def pump_setting(kind, flow, head, name="", circuits=()):
    """The smallest usual pump that reaches the design point, with its mode and setting.

    Parameters
    ----------
    kind : str
        Key of `MODE`.
    flow, head : float
        Design point in m^3/h and m.

    Returns
    -------
    PumpSetting
    """
    sizes = [Pump(H0=h, Q0=q, eta_max=PUMP_EFFICIENCY, name=name) for h, q in PUMP_SIZES]
    pump = next((p for p in sizes if p.head_max(flow*M3H) >= head), None)
    ok = pump is not None
    pump = pump or sizes[-1]
    pump.mode = MODE[kind]
    pump.setting = flow if pump.mode == "flow" else \
        proportional_setting(pump, flow, head) if ok and pump.mode == "proportional" else head
    return PumpSetting(kind, flow, head, pump, ok, name, tuple(circuits))


def system_pumps(result, gas):
    """The pumps of a system balanced with `placement.heat_pump_balance`.

    A circuit has a pump of its own behind a mixer or a separator. All others are pushed by the
    pump of the generator: with a heat pump it also feeds the line to the outdoor unit and holds the flow.

    Parameters
    ----------
    result : homesweethome.hvac.placement.HeatPumpBalance
    gas : bool
        The generator is a boiler, which needs no fixed flow.

    Returns
    -------
    list of PumpSetting
        The pump of the generator first ("Gerät"), if it has something to push.
    """
    b, out = result.balance, []
    circuits = result.building.heating.circuits
    direct = [c.name for c in circuits if not (c.mixed or result.separator)]
    if direct or not gas:
        kinds = {circuit_kind(b, n) for n in direct}
        kind = "geraet" if not gas else "einrohr" if "einrohr" in kinds else \
            "fussboden" if kinds == {"fussboden"} else "heizkoerper"
        flow = sum(b.flow[n] for n in direct) if gas else result.flow_line
        out.append(pump_setting(kind, flow, result.dp_needed/PRESSURE, "Gerät", direct))
    return out + [pump_setting(circuit_kind(b, c.name), b.flow[c.name], b.head[c.name], c.name, [c.name])
                  for c in circuits if c.name not in direct]


def valve_pressure(balance, circuits, head, share):
    """Largest pressure (Pa) at a valve if every emitter takes only a share of its flow and the pump gives `head` (m)."""
    worst = 0.0
    for c in balance.building.heating.circuits:
        if c.name not in circuits:
            continue
        for s in c.strands:
            if s.ring:                          # the bypasses stay open, no valve gets the whole head
                continue
            rows = [balance.row(t.emitter) for t in s.taps]
            q = share*np.array([r.flow for r in rows])*M3H
            pipes = _path_losses(s, q)
            worst = max([worst] + [head*PRESSURE - p - _branch_pipe(s, r.emitter).dp(x)
                                   for r, p, x in zip(rows, pipes, q, strict=True) if r.flow > 0 and not r.onepipe])
    return float(worst)


def separator_temperatures(theta_v, theta_r, flow_generator, flow_circuits):
    """Supply the generator has to make and return it gets, with a hydraulic separator, degC.

    Parameters
    ----------
    theta_v, theta_r : float or array_like
        Supply the circuits need and their return.
    flow_generator, flow_circuits : float
        Flows on both sides, same unit.

    Returns
    -------
    supply, back : ndarray or float

    Examples
    --------
    Twice as much water as the circuits take: half of it returns unused. Half as much: twice the spread.

    >>> separator_temperatures(60.0, 40.0, 2.0, 1.0)
    (60.0, 50.0)
    >>> separator_temperatures(60.0, 40.0, 1.0, 2.0)
    (80.0, 40.0)
    """
    if flow_generator >= flow_circuits:
        x = flow_circuits/flow_generator
        return theta_v, x*theta_r + (1 - x)*theta_v
    return theta_r + (theta_v - theta_r)*flow_circuits/flow_generator, theta_r


def season_factor(curve, theta_e, demand, gas, flow_ratio=None):
    """Efficiency (boiler, H_i) or seasonal performance factor (heat pump) over a heating season.

    Only the temperatures of the water count: no standby losses, cycling, back-up heater or hot water. The
    COP follows the supply temperature (`heat_pump.HeatPump`), the efficiency of the boiler its return.

    Parameters
    ----------
    curve : homesweethome.hvac.heating_curve.HeatingCurve
        Of the circuits.
    theta_e, demand : array_like
        Outside temperature (degC) and heat demand (W) of the hours with heating.
    gas : bool
    flow_ratio : float, optional
        Water of the generator over water of the circuits, with a hydraulic separator.

    Returns
    -------
    float
    """
    te, demand = np.asarray(theta_e, float), np.asarray(demand, float)
    supply, back = curve.supply_return(te)
    if flow_ratio is not None:
        supply, back = separator_temperatures(supply, back, flow_ratio, 1.0)
    x = boiler_efficiency(back, BOILER_APPROACH) if gas else HeatPump().cop(supply, te)
    return float(demand.sum()/(demand/x).sum())


def rooms_to_keep_open(balance, flow):
    """The fewest emitters that together take at least `flow` (m^3/h) at design, largest first.

    Returns a list of names, or None if all together take less. One-pipe rings let their water pass with all
    thermostats closed, so it counts without any emitter.
    """
    flow = flow - sum(g.flow for g in balance.rings.values())
    if flow <= 0:
        return []
    rows = sorted((r for r in balance.rows if not r.onepipe), key=lambda r: -r.flow)
    total = np.cumsum([r.flow for r in rows])
    if not len(rows) or total[-1] < flow:
        return None
    return [r.emitter.name for r in rows[:int(np.argmax(total >= flow)) + 1]]
