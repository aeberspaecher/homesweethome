"""Renovation planning: measures, their order and what each step brings.

A renovation roadmap (individueller Sanierungsfahrplan, iSFP) is a sequence
of measures: windows, roof or top ceiling, facade, air tightness, heating.
This module evaluates every *state* of the building, that is every set of
measures already done, with the tools of the library:

* design heat load per DIN EN 12831-1 (`homesweethome.heatload`),
* annual heating demand from the hourly simulation (`homesweethome.simulation`),
* supply temperature the existing radiators need in the critical room
  (`homesweethome.hvac.emitters`),
* final energy, primary energy, CO2 and energy cost of the heating system:
  a boiler with an annual efficiency, or a heat pump whose seasonal
  performance follows from the simulation and the heating curve
  (`homesweethome.hvac.heat_pump`); domestic hot water with the standard
  value of DIN V 4701-10,
* the energy efficiency class of the energy performance certificate.

`plan` evaluates one order of measures, `compare_orders` all orders, with the
investment and energy cost added up over the years of the roadmap.

The class limits refer to final energy per m^2 of the building's floor
area A_N in the certificate; here the heated living area is used, which
puts a house roughly one class worse than its certificate. Prices, costs
and lifetimes are assumptions of the user, not constants of the library.

References
----------
GEG (Gebäudeenergiegesetz, since 2026 GModG), Anlagen 4, 9 and 10.
dena/BAFA, Individueller Sanierungsfahrplan (iSFP), Handbuch für Energieberater.
DIN V 4701-10:2003-08, standard value for domestic hot water.
"""

import itertools
from dataclasses import dataclass, field, replace

import numpy as np

from .economics import co2_surcharge
from .constants import (CO2_FACTOR, DHW_DEMAND, DHW_TEMPERATURE, EFFICIENCY_CLASSES,
                        ELECTRICITY_PRICE, GAS_PRICE, HP_ELECTRICITY_PRICE, PRIMARY_ENERGY_FACTOR)
from .heatload import heat_load
from .hvac.emitters import Emitter
from .hvac.heat_pump import HeatPump, seasonal_performance
from .hvac.heating_curve import HeatingCurve
from .hvac.system import ring_drops, split_by_circuit, supply_on_rings
from .simulation import simulate


@dataclass
class Measure:
    """A renovation measure.

    Attributes
    ----------
    name : str
    constructions : dict
        Construction name -> new Construction (`building.construction`).
    changes : dict
        Changed building attributes (n50, delta_U_tb, ...).
    cost : float
        Investment in EUR (full cost; subsidies are up to the user).
    radiators : dict
        Room -> factor on the rated output of its emitters (radiator exchange).
    heating : str, optional
        New heat generator: "waermepumpe" or "gas".
    theta_shift : float
        Change of all heating set points in K in the simulation (e.g. -1 for
        one degree cooler); the design heat load keeps the design temperatures.
    set_points : dict
        Room -> heating set point in degC in the simulation (wins over
        theta_shift for that room).
    simulation : dict
        Further keywords for `homesweethome.simulation.simulate` while the
        measure is in place, e.g. ``{"shutters": 0.165}`` or
        ``{"setback": (4.0, (22, 6))}``.
    air_change : dict
        Room -> air change rate in 1/h in the simulation (e.g. a fan).
    electricity : float
        Change of the auxiliary electricity in kWh/a (pump: negative,
        fan: positive), counted with the factors and price of electricity.
    """

    name: str
    constructions: dict = field(default_factory=dict)
    changes: dict = field(default_factory=dict)
    cost: float = 0.0
    radiators: dict = field(default_factory=dict)
    heating: str = None
    theta_shift: float = 0.0
    set_points: dict = field(default_factory=dict)
    simulation: dict = field(default_factory=dict)
    air_change: dict = field(default_factory=dict)
    electricity: float = 0.0


@dataclass
class Prices:
    """Energy prices in EUR/kWh of final energy, by default those of `constants`.

    `gas` and `oel` count per kWh of net calorific value, like the final energy
    of the boiler; a gas price from the bill is multiplied by `constants.GAS_HS_HI`.
    """

    gas: float = GAS_PRICE
    strom: float = ELECTRICITY_PRICE
    strom_wp: float = HP_ELECTRICITY_PRICE
    oel: float = 0.10


@dataclass
class StateResult:
    """Evaluation of one state of the building."""

    name: str
    measures: tuple
    heating: str
    phi_HL: float          # W
    q_h: float             # kWh/(m^2 a) heating demand (useful heat)
    Q_h: float             # kWh/a
    Q_w: float             # kWh/a domestic hot water
    theta_supply: float    # degC, needed at the design point
    spf: float             # heat pump seasonal performance factor (nan for a boiler)
    final_energy: float    # kWh/a
    carrier: str
    primary_energy: float  # kWh/a
    co2: float             # kg/a
    energy_cost: float     # EUR/a
    area: float
    electricity: float = 0.0   # kWh/a change of auxiliary electricity (in final_energy)

    @property
    def final_specific(self):
        """Final energy in kWh/(m^2 a)."""
        return self.final_energy/self.area

    @property
    def efficiency_class(self):
        """Efficiency class of the energy certificate (A+ ... H) of this state."""
        return efficiency_class(self.final_specific)


def efficiency_class(final_energy_specific):
    """Energy efficiency class (A+ ... H) for a final energy in kWh/(m^2 a)."""
    for name, limit in EFFICIENCY_CLASSES:
        if final_energy_specific <= limit:
            return name
    return "H"


def default_radiators(building, theta_v=70.0, theta_r=55.0, reserve=1.0):
    """The emitters of the building file, room by room.

    Rooms without emitters get the rated output (75/65/20) of a panel radiator
    sized for their heat load at theta_v/theta_r.

    Returns
    -------
    dict
        Room -> list of `Emitter`, or the rated output in W where it is assumed.
    """
    hl = heat_load(building)
    out = {}
    for r in hl.rooms:
        own = building.room(r.name).emitters
        out[r.name] = list(own) if own else \
            Emitter.from_design(r.phi_HL*reserve, theta_v, theta_r, r.theta).phi_n
    return out


def _emitters(value):
    """List of emitters from a rated output in W, an Emitter or a list of them."""
    if isinstance(value, Emitter):
        return [value]
    if isinstance(value, (list, tuple)):
        return list(value)
    return [Emitter.radiator(value)]


def supply_by_room(building, radiators=None, spread=7.0):
    """Supply temperature in degC every room needs at the design point.

    Parameters
    ----------
    building : Building
    radiators : dict, optional
        Room -> rated output in W (panel radiator, n = 1.3), `Emitter` or list of
        emitters; default `default_radiators`.
    spread : float
        Supply minus return temperature in K.

    Returns
    -------
    dict
        Room -> temperature. Emitters on a mixed circuit of the building keep
        that circuit's temperature and only take their share off the heat load
        (`hvac.system.split_by_circuit`); a room heated by them alone is left out. On a one-pipe
        ring the water gets colder from room to room (`hvac.system.ring_drops`); the
        temperature is that at the start of the ring.
    """
    radiators = default_radiators(building) if radiators is None else radiators
    rooms = heat_load(building).rooms
    need, drops = {}, ring_drops(building, {r.name: r.phi_HL for r in rooms}, spread)
    for r in rooms:
        direct, fixed = split_by_circuit(building, building.room(r.name), _emitters(radiators[r.name]))
        if direct:
            need[r.name] = supply_on_rings(r.phi_HL - fixed, building.room(r.name), direct, drops, spread)
    return need


def supply_needed(building, radiators, spread=7.0):
    """Supply temperature in degC the critical room needs at the design point, and the room."""
    need = supply_by_room(building, radiators, spread)
    room = max(need, key=need.get)
    return need[room], room


class Planner:
    """Evaluates states of a building under a set of measures (results are cached).

    Parameters
    ----------
    building : Building
        The existing building.
    climate : ClimateData
        Hourly climate for the simulation.
    measures : list of Measure
    heating : str
        Existing heat generator: "gas" or "oel" (boiler) or "waermepumpe".
    boiler_efficiency : float
        Annual efficiency of the boiler (on the net calorific value).
    radiators : dict, optional
        Existing emitters: room -> rated output in W, `Emitter` or list of them
        (default `default_radiators`: those of the building file, else sized for
        70/55 degC).
    prices : Prices
    heat_pump_sizing : float
        Heat pump capacity at the design outside temperature as a fraction of
        the heat load (the rest is the back-up heater).
    internal_gains : float
        W/m^2 for the simulation.
    """

    def __init__(self, building, climate, measures, heating="gas", boiler_efficiency=0.90,
                 radiators=None, prices=None, heat_pump_sizing=0.8, internal_gains=3.0,
                 dhw=DHW_DEMAND):
        self.building = building
        self.climate = climate
        self.measures = {m.name: m for m in measures}
        self.heating = heating
        self.boiler_efficiency = boiler_efficiency
        self.radiators = radiators or default_radiators(building)
        self.prices = prices or Prices()
        self.heat_pump_sizing = heat_pump_sizing
        self.internal_gains = internal_gains
        self.dhw = dhw
        self._cache = {}
        self._sim_cache = {}

    def _simulation(self, names, building):
        """Hourly simulation of a state and its auxiliary electricity (kWh/a).

        Cached by the measures that touch the building or its operation: new
        radiators or another heat generator leave the heating demand alone.
        """
        kw, aux = self._operation(names, building)
        def matters(m):
            return bool(m.constructions or m.changes or m.theta_shift or m.set_points
                        or m.simulation or m.air_change)

        key = frozenset(n for n in names if matters(self.measures[n]))
        if key not in self._sim_cache:
            self._sim_cache[key] = simulate(building, self.climate, internal_gains=self.internal_gains, **kw)
        return self._sim_cache[key], aux

    def state_building(self, names):
        """Building, radiators and heat generator after the measures `names`."""
        b = self.building
        rad = dict(self.radiators)
        heating = self.heating
        for n in self._ordered(names):
            m = self.measures[n]
            if m.constructions or m.changes:
                b = b.with_constructions(m.constructions, **m.changes)
            for room, f in m.radiators.items():
                rad[room] = rad[room]*f if isinstance(rad[room], (int, float)) else \
                    [replace(e, phi_n=e.phi_n*f, label="") for e in _emitters(rad[room])]
            if m.heating:
                heating = m.heating
        return b, rad, heating

    def _operation(self, names, building):
        """Simulation keywords and auxiliary electricity (kWh/a) of the measures `names`."""
        kw, aux = {}, 0.0
        shift = 0.0
        set_points, air_change = {}, {}
        for n in self._ordered(names):
            m = self.measures[n]
            shift += m.theta_shift
            set_points.update(m.set_points)
            air_change.update(m.air_change)
            kw.update(m.simulation)
            aux += m.electricity
        if shift or set_points:
            kw["theta_heat"] = {r.name: set_points.get(r.name, r.theta + shift)
                                for r in building.rooms}
        if air_change:
            default = max(0.5, building.n50/20.0)
            kw["air_change"] = {r.name: air_change.get(r.name, default) for r in building.rooms}
        return kw, aux

    def _ordered(self, names):
        return [n for n in self.measures if n in set(names)]

    def evaluate(self, names=()):
        """`StateResult` of the state with the measures `names` done."""
        key = frozenset(names)
        if key in self._cache:
            return self._cache[key]
        b, rad, heating = self.state_building(names)
        hl = heat_load(b)
        sim, aux = self._simulation(names, b)
        area = b.heated_area
        Q_h = sim.Q_h
        Q_w = self.dhw*area
        tv, critical = supply_needed(b, rad)
        tr = tv - 7.0
        if heating == "waermepumpe":
            hp = HeatPump()
            hp.phi_nominal = self.heat_pump_sizing*hl.phi_HL/max(
                float(hp.capacity(b.location.theta_e))/hp.phi_nominal, 1e-6)
            n = max(e.n for e in _emitters(rad[critical]))     # the critical room bends the curve
            curve = HeatingCurve(tv, tr, b.location.theta_e, 20.0, n)
            sp = seasonal_performance(sim, hp, curve)
            W_h = sp["W"]
            # hot water: COP at the yearly mean outside temperature
            cop_w = float(hp.cop(DHW_TEMPERATURE, float(np.mean(self.climate.theta_e))))
            W_w = Q_w/cop_w
            final = W_h + W_w
            carrier = "strom"
            spf = (Q_h + Q_w)/final
            price = self.prices.strom_wp
        else:
            final = (Q_h + Q_w)/self.boiler_efficiency
            carrier = heating
            spf = np.nan
            price = getattr(self.prices, heating)
        res = StateResult(
            name=" + ".join(self._ordered(names)) or "Bestand", measures=tuple(self._ordered(names)),
            heating=heating, phi_HL=hl.phi_HL, q_h=Q_h/area, Q_h=Q_h, Q_w=Q_w, theta_supply=tv,
            spf=spf, final_energy=final + aux, carrier=carrier,
            primary_energy=final*PRIMARY_ENERGY_FACTOR[carrier] + aux*PRIMARY_ENERGY_FACTOR["strom"],
            co2=final*CO2_FACTOR[carrier] + aux*CO2_FACTOR["strom"],
            energy_cost=final*price + aux*self.prices.strom, area=area, electricity=aux)
        self._cache[key] = res
        return res

    def plan(self, order):
        """Results after each step of an order of measures (first: the existing state)."""
        out = [self.evaluate(())]
        done = []
        for n in order:
            done.append(n)
            out.append(self.evaluate(done))
        return out

    def cost_over_time(self, order, years_between=2, horizon=20, co2_scenario=None,
                       start_year=2027):
        """Cumulative cost (investment + energy) over `horizon` years, EUR.

        Measure k of the order is done at the start of year k*years_between.
        With `co2_scenario` ("niedrig", "mittel", "hoch") the CO2 price of
        that scenario is added to gas and oil, year by year from `start_year`
        (`homesweethome.economics.co2_surcharge`); the prices in `Prices` are
        then taken without CO2 price.
        Returns (years, cumulative cost, cumulative CO2 in t).
        """
        steps = self.plan(order)
        years = np.arange(horizon + 1)
        cost = np.zeros(horizon + 1)
        co2 = np.zeros(horizon + 1)
        for y in range(horizon):
            # measures done at the start of years 0, years_between, ...
            done = sum(1 for j in range(len(order)) if j*years_between <= y)
            invest = sum(self.measures[order[j]].cost for j in range(len(order))
                         if j*years_between == y)
            state = steps[done]
            energy = state.energy_cost
            if co2_scenario is not None:
                fuel = state.final_energy - state.electricity
                energy += fuel*co2_surcharge(state.carrier, start_year + y, co2_scenario)
            cost[y + 1] = cost[y] + invest + energy
            co2[y + 1] = co2[y] + state.co2/1000.0
        return years, cost, co2

    def compare_orders(self, names=None, years_between=2, horizon=20, co2_scenario=None):
        """All orders of the measures, sorted by the cumulative cost after `horizon` years.

        Returns a list of (order, total cost EUR, total CO2 t).
        """
        names = list(self.measures) if names is None else list(names)
        rows = []
        for order in itertools.permutations(names):
            _, c, e = self.cost_over_time(order, years_between, horizon, co2_scenario)
            rows.append((order, float(c[-1]), float(e[-1])))
        return sorted(rows, key=lambda r: r[1])
