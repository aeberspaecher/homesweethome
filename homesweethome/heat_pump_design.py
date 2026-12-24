"""A heat pump for an existing house with as little work as possible.

An old heating is made for 70 degC, a heat pump wants 55 degC or less. The usual answers
are "new radiators everywhere" or "it will do". This module looks for what is really needed in one house:
which radiators have to go, whether the old pipes and the pump of the heat pump carry the
water, whether a separator is needed, and which size of heat pump fits.

**Search.** All radiators of a circuit get the same supply temperature, so for a given temperature T
every room can be decided on its own: the cheapest of its options that gives the heat load
(DIN EN 12831-1) at T. The costs of the rooms add up and the only thing that couples them is T.
Trying all T in steps of 1 K therefore finds the cheapest set of radiators for every T, without trying
the combinations of all rooms (`choose_radiators`). The options of a radiator, in order of effort (`options`):

1. leave it;
2. take off a cover or move the furniture in front of it (free);
3. a radiator with more plates on the same place: same height and length, type 22 or 33;
4. a longer one, up to `WIDER_MAX`, which moves a connection;
5. of a radiator with a known output but unknown size, one with a larger rated output.

**Hydraulics.** Each set of radiators is balanced (`hvac.placement.heat_pump_balance`) with several
spreads. A small spread allows cooler water but needs more of it. The water must reach the least flow of
the heat pump, the old pipes may have a friction of `constants.PIPE_FRICTION_OLD`, and the pump
of the heat pump has `constants.HP_HEAD`. Where that fails, the design gets what helps: wider pipes, or a
separator with a pump of its own (`hydraulics`). The cheaper way over the years is kept.

**Choice.** Investment and electricity (heating, with its back-up heater, and pumps) are added up over
the years, without interest as in `homesweethome.heating_comparison`. Of all designs those remain that no
other beats in both investment and electricity (the Pareto front). Two of them matter: the one with the
least investment that keeps the wanted supply temperature, usually 55 degC ("klein"), and the one with the least cost over
the years at any temperature the heat pump reaches ("guenstig"). They often differ: a kelvin less saves
about one per cent of the electricity, so the radiator of the room that sets the supply pays off, but not
those of all others.

**Limits.** `COSTS` are rough guide values. Pipes in the wall and their diameters are often unknown, and
the result can only be as good as they are. The heat pump itself is not part of the cost, because every design
needs one; its price and subsidy are given beside it (`heating_comparison.device_cost`). The search leaves the envelope alone and keeps the strands as they are, unless
`heat_pump_design(topology=...)` asks `homesweethome.heating_topology` for other ways to connect the radiators (experimental). It replaces no design by a
professional: heat load, noise, electrical connection and the data sheet of the unit remain to be checked.

References
----------
DIN EN 12831-1:2017, DIN EN 442-2:2015, VDI 4645:2023 (planning of heat pump systems),
VDI 2073-2. Costs: price ranges for radiators, pipe work and buffer tanks at reduco.ai and
energiefluss24.de (December 2026), rounded.

Examples
--------
>>> from homesweethome.building import example
>>> r = search(example("einfamilienhaus_1965"))
>>> bool(round(r.small.theta_v) <= 55 and r.cheap.total <= r.small.total)
True
"""

import copy
import itertools
import math
import re
from dataclasses import dataclass, field, replace

import numpy as np

from .constants import (DHW_DEMAND, EMITTER_INSTALLATION, HP_ELECTRICITY_PRICE, HP_HEAD, HP_SUPPLY_ADVISED, KFW458_SPF_MIN,
                        PIPE_FRICTION_MAX, PIPE_FRICTION_OLD, RHO_WATER)
from .heatload import heat_load
from .heating_comparison import device_cost
from .heating_form import DIAMETERS
from .hvac.emitters import Emitter
from .hvac.devices import find_heat_pump
from .hvac.heat_pump import HeatPump, seasonal_performance
from .hvac.heating_curve import HeatingCurve
from .hvac.hydraulics import G, M3H, Pipe
from .hvac.placement import floor_levels, heat_pump_balance, segments
from .hvac.pump_control import rooms_to_keep_open, system_pumps
from .hvac.system import (circuit_problems, ring_drops, ring_output, rooms_without_emitter, split_by_circuit,
                          supply_on_rings)
from .planning import COSTS as PLANNING_COSTS
from .planning import _circuit_rows, _r, _year, heat_pump_size
from .simulation import simulate

#: Rough costs in EUR with installation (assumptions): a new radiator of 2000 W rated output on the
#: old connections, moving a connection, new pipes per m of way (supply and return, on the wall), a separator or
#: buffer tank with a pump, a differential pressure controller for a strand, the hydraulic balancing.
COSTS = {"heizkoerper": PLANNING_COSTS["heizkoerper"], "anschluss": 300.0, "rohr": 120.0, "speicher": 2000.0,
         "druckregler": 250.0, "abgleich": 1000.0}
#: Share of the radiator's cost that does not depend on its size (work, valve, brackets).
FIXED_SHARE = 0.65
REFERENCE_OUTPUT = 2000.0
#: Panel radiators offered as replacement, largest extra and total length in m.
TYPES = ("22", "33")
#: Flatter types for a longer radiator instead of a deeper one (`longer_radiator`).
FLAT_TYPES = ("11", "22")
WIDER = (0.2, 0.4, 0.6)
WIDER_MAX = 3.0
#: Factors on the rated output where the size of the old radiator is unknown, and the largest usual towel radiator in W.
LARGER = (1.25, 1.5, 2.0)
TOWEL_MAX = 1500.0
#: What can simply be taken away from a radiator.
REMOVABLE = {k for k, f in EMITTER_INSTALLATION.items() if f < 1 and k != "nische_anstossend"}
#: Spreads tried for every set of radiators, K.
SPREADS = (4.0, 5.0, 6.0, 7.0, 8.0, 10.0, 12.0)
#: Spread with which the radiators are chosen, K.
SPREAD = 7.0
#: Lowest supply temperature tried, degC, and the highest that a heat pump with R290 reaches (Viessmann
#: Vitocal 250-A: 70 degC down to -10 degC outside; units with R32 or R410A stop at 55 to 60 degC).
THETA_MIN = 35
THETA_HP = 70.0
#: Difference in K by which a supply temperature may miss the wanted one.
TOLERANCE = 0.5
#: Least share by which a dearer design has to lower the running cost to be listed.
WORTHWHILE = 0.003


@dataclass
class Option:
    """What can be done with one radiator: `emitter` afterwards, `cost` in EUR, `action` and entry of the file.

    `action` is "bleibt", "frei" (cover off), "tausch" (same place), "breiter" or "staerker" (larger
    rated output, size unknown). `spec` is the entry for the building file; None keeps the old
    one, for "frei" without its installation.
    """

    emitter: Emitter
    cost: float = 0.0
    action: str = "bleibt"
    spec: dict = None


def radiator_cost(phi_n, price=COSTS["heizkoerper"]):
    """Cost of a new radiator in EUR; `price` is that of one with 2000 W rated output.

    >>> radiator_cost(2000.0, 900.0)
    900.0
    """
    return price*(FIXED_SHARE + (1 - FIXED_SHARE)*phi_n/REFERENCE_OUTPUT)


def options(emitter, costs=None):
    """The options of an emitter, without those that another one beats in cost and output.

    >>> [o.action for o in options(Emitter.panel(11, 0.6, 1.0, "Kind"))]
    ['bleibt', 'tausch', 'tausch', 'breiter', 'breiter', 'breiter', 'breiter', 'breiter']
    """
    c = {**COSTS, **(costs or {})}
    out = [Option(emitter)]
    if emitter.area:                                    # the floor stays
        return out
    stays, note = 1.0, {}
    if emitter.situation in REMOVABLE:
        out.append(Option(replace(emitter, phi_n=emitter.phi_n/emitter.factor, factor=1.0, situation="",
                                  label=emitter.label.rpartition(", ")[0]), 0.0, "frei"))
    elif emitter.factor != 1.0:                         # a niche, or a reduction of unknown reason
        stays = emitter.factor
        note = {"installation": emitter.situation or emitter.factor}

    def add(new, extra, action, spec):
        new = new if stays == 1.0 else new.installed(emitter.situation or stays)
        out.append(Option(new, radiator_cost(new.phi_n/stays, c["heizkoerper"]) + extra, action, {**spec, **note}))

    if emitter.height and emitter.length:
        height = min(max(emitter.height, 0.3), 0.9)     # range of the catalogue
        length = max(math.floor(10*emitter.length + 1e-6)/10, 0.4)
        for more in (0.0,) + WIDER:
            size = round(length + more, 2)
            if more and size > WIDER_MAX:
                continue
            for t in TYPES:
                add(Emitter.panel(t, height, size, emitter.name), c["anschluss"] if more else 0.0,
                    "breiter" if more else "tausch", {"type": int(t), "height": round(height, 3), "length": size})
    else:
        towel = emitter.kind == "badheizkoerper"
        sizes = {50.0*math.ceil(emitter.phi_n/stays*f/50) for f in LARGER} | ({TOWEL_MAX} if towel else set())
        for phi in sorted(sizes):
            if not towel or phi <= TOWEL_MAX:
                add(Emitter.radiator(phi, emitter.kind, emitter.name, label=f"mindestens {phi:.0f} W (75/65/20)"), 0.0,
                    "staerker", {"kind": emitter.kind, "phi_n": phi})
    best, front = -1.0, []
    for o in sorted(out, key=lambda o: (o.cost, -o.emitter.phi_n)):
        if o.emitter.phi_n > best + 1e-9:
            front.append(o)
            best = o.emitter.phi_n
    # leaving it is always possible, even where taking off a cover costs nothing
    return front if front[0].action == "bleibt" else [out[0]] + front


def longer_radiator(emitter, option, costs=None):
    """A longer radiator that does the same as a new one of a deeper type.

    The deeper type on the old connections is the cheaper choice of the search. Where there is room along
    the wall, a longer radiator of a flatter type gives the same heat: one with at least the rated output
    of `option`, of the same height, and not flatter than the present panel radiator.

    Parameters
    ----------
    emitter : Emitter
        The present radiator.
    option : Option
        The proposed one, from `options`.
    costs : dict, optional
        Replaces entries of `COSTS`.

    Returns
    -------
    Option
        The shortest such radiator, action "breiter"; None if the type does not change or the
        radiator would be longer than `WIDER_MAX`.

    Examples
    --------
    >>> old = Emitter.panel(22, 0.6, 1.0, "Kind")
    >>> longer_radiator(old, options(old)[1]).emitter.label      # instead of type 33: 2356/1709 = 1.38 m
    'Typ 22, 600 × 1400 mm'
    """
    spec = option.spec or {}
    if "type" not in spec:
        return None
    c = {**COSTS, **(costs or {})}
    present = re.match(r"Typ (\d+)", emitter.label)
    flattest = int(present[1]) if present else int(FLAT_TYPES[0])
    height = spec["height"]
    wanted = Emitter.panel(spec["type"], height, spec["length"]).phi_n
    found = []
    for t in sorted({flattest, *map(int, FLAT_TYPES)}):
        if flattest <= t < spec["type"]:
            length = math.ceil(10*wanted/Emitter.panel(t, height, 1.0).phi_n - 1e-6)/10
            found.append((length, t))
    if not found or min(found)[0] > WIDER_MAX:
        return None
    length, t = min(found)
    new = Emitter.panel(t, height, length, emitter.name)
    cost = radiator_cost(new.phi_n, c["heizkoerper"]) + c["anschluss"]
    if "installation" in spec:
        new = new.installed(spec["installation"])
    return Option(new, cost, "breiter", {**spec, "type": t, "length": length})


def choose_radiators(building, thetas, costs=None, load=None):
    """The cheapest radiators for every supply temperature.

    Parameters
    ----------
    building : Building
        With emitters; those on a mixed circuit keep its temperature.
    thetas : sequence of float
        Supply temperatures at the design point, degC.
    costs : dict, optional
        Replaces entries of `COSTS`.
    load : HeatLoad, optional

    Returns
    -------
    list
        For every temperature a dict emitter name -> `Option`, or the name of a room
        (str) that cannot be heated with any option.
    """
    thetas = np.asarray(thetas, float)
    rooms, load = [], load or heat_load(building)
    drops = ring_drops(building, {r.name: r.phi_HL for r in load.rooms}, SPREAD)
    for r in load.rooms:
        direct, fixed = split_by_circuit(building, building.room(r.name))
        if not direct:
            continue
        combos = list(itertools.product(*(options(e, costs) for e in direct)))
        # few and cheap changes first, so that the first sufficient combination is the choice
        combos.sort(key=lambda c: (round(sum(o.cost for o in c), 6), sum(o.action != "bleibt" for o in c),
                                   -sum(o.emitter.phi_n for o in c)))
        heat = np.array([sum(ring_output(o.emitter, thetas, r.theta, drops, SPREAD) for o in c) for c in combos])
        rooms.append((r.name, combos, heat >= r.phi_HL - fixed - 1e-6))
    out = []
    for k in range(len(thetas)):
        bad = next((name for name, _, ok in rooms if not ok[:, k].any()), None)
        out.append(bad if bad is not None else
                   {o.emitter.name: o for _, combos, ok in rooms for o in combos[int(np.argmax(ok[:, k]))]})
    return out


@dataclass
class Design:
    """One way to run the house with a heat pump (see `search`); energies in kWh/a, costs in EUR."""

    choice: dict             # emitter name -> Option
    result: object           # placement.HeatPumpBalance
    spread: float
    pipes: list              # dicts emitter, length (m), old, new (m, inner diameter)
    separator: str           # "" none, "vorhanden", or why a new one is needed: "menge", "druck"
    controllers: list        # strands that need a differential pressure controller
    items: dict              # kind of cost -> EUR
    electricity: float       # heating with back-up heater
    pumps: float
    spf: float               # heating with back-up heater
    spf_total: float         # with hot water
    backup_share: float
    price: float             # electricity for the heat pump, EUR/kWh
    pump_price: float        # electricity for the pumps, EUR/kWh
    years: int
    tags: list = field(default_factory=list)
    way: object = None       # heating_topology.Way if the radiators are connected in another way

    @property
    def theta_v(self):
        """Supply temperature at the design point, degC."""
        return self.result.theta_v

    @property
    def invest(self):
        """Investment without the heat pump, EUR."""
        return sum(self.items.values())

    @property
    def running(self):
        """Cost of electricity for heating and pumps, EUR/a."""
        return self.price*self.electricity + self.pump_price*self.pumps

    @property
    def total(self):
        """Investment and electricity over the years, EUR."""
        return self.invest + self.years*self.running

    @property
    def changed(self):
        """The options that change something, by name of the emitter."""
        return {k: o for k, o in self.choice.items() if o.action != "bleibt"}


@dataclass
class Search:
    """Result of `search`: the designs on the Pareto front, by investment, and those that matter."""

    building: object
    designs: list
    small: Design            # least investment at theta_max; None if there is none
    cheap: Design            # least cost over the years below theta_hp; None if there is none
    power: float             # kW at A2/W35
    phi_HL: float
    theta_today: float       # needed with the present radiators
    room_today: str
    theta_max: float
    limit: tuple             # lowest temperature that the options reach, and the room that stops them
    every: list = field(default_factory=list)       # all designs that work
    hl: object = None        # heatload.HeatLoad
    sim: object = None       # simulation.SimulationResult


def _with_choice(building, choice):
    out = copy.copy(building)
    out.rooms = [replace(r, emitters=[choice[e.name].emitter if e.name in choice else e for e in r.emitters])
                 for r in building.rooms]
    return out


def _with_pipes(building, widths):
    """The building with the diameters `widths` (emitter -> m) in the strands."""
    if not widths:
        return building
    out = copy.copy(building)
    out.heating = replace(building.heating, circuits=[replace(c, strands=[replace(s, taps=[
        replace(t, d=widths.get(t.emitter, t.d)) for t in s.taps]) for s in c.strands]) for c in building.heating.circuits])
    return out


def _with_separator(building):
    out = copy.copy(building)
    out.heating = replace(building.heating, separator=True)
    return out


def hydraulics(building, spread, load, power, head=HP_HEAD, flow_min=None, fresh=()):
    """Balance a building and add what the water needs: wider pipes, a separator.

    Pipes with more friction than `constants.PIPE_FRICTION_OLD` are replaced by such with at most
    `constants.PIPE_FRICTION_MAX`. If the pump of the heat pump (`head`, Pa) cannot push the water through the
    circuits, or the circuits take less than the least flow, a separator is added. The pipes in front of the
    emitters `fresh` are new anyway: they are chosen for `PIPE_FRICTION_MAX` and are not among the replaced ones.

    Returns
    -------
    (HeatPumpBalance, list of dict, str)
        Balance, replaced pipes and the reason for a separator, as in `Design`; None if it cannot be done.
    """
    old = {t.emitter: (t.d, t.length) for c in building.heating.circuits for s in c.strands for t in s.taps}
    own, reason, widths = building.heating.separator, "", {}
    kw = {"spread": spread, "heat_load": load, "power": power, "flow_min": flow_min}
    for _ in range(12):
        o = heat_pump_balance(_with_pipes(building, widths), **kw)
        tight = [s for s in segments(o.balance) if s["R"] > (PIPE_FRICTION_MAX if s["emitter"] in fresh else PIPE_FRICTION_OLD)]
        if tight:
            for s in tight:
                wide = next((d for d in DIAMETERS if d > s["d"] + 1e-9
                             and Pipe(1.0, d).dp(s["flow"]*M3H) <= PIPE_FRICTION_MAX), None)
                if wide is None:
                    return None
                widths[s["emitter"]] = wide
            continue
        if o.separator and not building.heating.separator:
            building, reason = _with_separator(building), "menge"
            continue
        if o.dp_needed > head:
            if building.heating.separator:
                return None
            building, reason = _with_separator(building), "druck"
            continue
        if any(r.short for r in o.balance.rows):
            return None
        pipes = [{"emitter": k, "length": old[k][1], "old": old[k][0], "new": d} for k, d in widths.items() if k not in fresh]
        return o, pipes, "vorhanden" if own else reason
    return None


def heat_pump_year(sim, curve, area, power, theta_hp=THETA_HP, unit=None):
    """Electricity of a heat pump over a year, the same for `search` and `homesweethome.heating_topology`.

    Parameters
    ----------
    sim : homesweethome.simulation.SimulationResult
    curve : HeatingCurve
        Supply temperature at the heat pump (anything with supply(theta_e) and theta_i).
    area : float
        Heated area in m^2, for the hot water.
    power, theta_hp : float
        Size at A2/W35 in kW and highest supply temperature in degC of an average heat pump.
    unit : HeatPump, optional
        A product in its place.

    Returns
    -------
    dict
        Q and W (kWh/a, room heating with the back-up heater), spf, spf_total (with hot water) and backup_share.
    """
    hp = unit or HeatPump(phi_nominal=1000.0*power, min_modulation=0.3, theta_supply_max=theta_hp)
    year = seasonal_performance(sim, hp, curve)
    q_w = DHW_DEMAND*area
    return {"Q": year["Q"], "W": year["W"], "spf": year["spf"], "backup_share": year["backup_share"],
            "spf_total": (year["Q"] + q_w)/(year["W"] + hp.hot_water_electricity(q_w, sim.theta_e))}


def _design(building, choice, spread, load, power, sim, price, pump_price, years, costs, head, flow_min, theta_hp, unit=None, fresh=()):
    found = hydraulics(_with_choice(building, choice), spread, load, power, head, flow_min, fresh)
    if found is None:
        return None
    o, pipes, separator = found
    own = system_pumps(o, False)
    if not all(p.ok for p in own):
        return None
    curve = HeatingCurve(o.theta_v, o.theta_v - spread, building.location.theta_e, 20.0)
    hours = int((np.asarray(sim.theta_e) < curve.heating_limit).sum())
    year = heat_pump_year(sim, curve, building.heated_area, power, theta_hp, unit)
    loud = set(o.loud_valves)
    controllers = [s.name for c in o.building.heating.circuits for s in c.strands if loud & {t.emitter for t in s.taps}]
    items = {"heizkoerper": sum(x.cost for x in choice.values()),
             "rohr": costs["rohr"]*sum(p["length"] for p in pipes),
             "speicher": costs["speicher"] if separator in ("menge", "druck") else 0.0,
             "druckregler": costs["druckregler"]*len(controllers), "abgleich": costs["abgleich"]}
    return Design(choice, o, spread, pipes, separator, controllers, items, year["W"], sum(p.energy(hours) for p in own),
                  year["spf"], year["spf_total"], year["backup_share"], price, pump_price, years)


def _of_unit(unit, theta_e):
    """Capacity at A2/W35 in kW and highest supply temperature at the outside temperature of a product."""
    return float(unit.capacity(2.0, 35.0))/1000, float(unit.map.supply_max(unit.source_temperature(theta_e)))


def search(building, theta_max=HP_SUPPLY_ADVISED, price=HP_ELECTRICITY_PRICE, years=20, power=None, costs=None, climate="mittel",
           head=HP_HEAD, flow_min=None, theta_hp=THETA_HP, unit=None, household_price=None, like=None, way=None):
    """Search the designs for a building.

    Parameters
    ----------
    building : homesweethome.building.Building
        With emitters and heating circuits.
    theta_max : float
        Wanted supply temperature at the design point, degC; met if it is exceeded by less than `TOLERANCE`.
    price : float
        Electricity for the heat pump, EUR/kWh.
    years : int
        Years over which the electricity counts.
    power : float, optional
        Size of the heat pump at A2/W35 in kW; default `planning.heat_pump_size`.
    costs : dict, optional
        Replaces entries of `COSTS`.
    climate : str
        Key of `climate.STANDARD_YEARS`.
    head : float
        Pressure the pump of the heat pump has left for the circuits, Pa.
    flow_min : float, optional
        Least flow of the heat pump, m^3/h.
    theta_hp : float
        Highest supply temperature of the heat pump, degC. Above it the model leaves the heat to the heating rod.
    unit : HeatPump, optional
        A product (`hvac.devices`). Its data replace power (the capacity at A2/W35) and theta_hp (the limit at
        the design temperature).
    household_price : float, optional
        Electricity of the household, EUR/kWh, on which the pumps run; default `price`, one tariff for all.
    like : Search, optional
        Of the same house with other strands, whose heat load, simulated year and size of heat pump are used again.
    way : homesweethome.heating_topology.Way, optional
        The other strands that `building` has, with the cost of the work for them.

    Returns
    -------
    Search
    """
    pump_price = price if household_price is None else household_price
    costs = {**COSTS, **(costs or {})}
    hl = like.hl if like else heat_load(building)
    today = heat_pump_balance(building, heat_load=hl)
    te = building.location.theta_e
    sim = like.sim if like else simulate(building, _year(climate))
    if unit is not None:
        power, theta_hp = _of_unit(unit, te)
    if power is None:
        power = heat_pump_size(sim, hl.phi_HL, te)
    mixed = [c.theta_v for c in building.heating.circuits if c.mixed]
    direct = any(not c.mixed for c in building.heating.circuits)
    keep = {e.name: Option(e) for r in building.rooms for e in r.emitters}
    low = max([THETA_MIN] + [math.ceil(t) for t in mixed])
    thetas = np.arange(low, math.ceil(today.theta_v))[::-1].astype(float) if direct else np.array([])
    sets, limit = [keep], (None, "")
    for t, c in zip(thetas, choose_radiators(building, thetas, costs, hl) if len(thetas) else [], strict=True):
        if isinstance(c, str):
            limit = (float(t) + 1.0, c)
            break
        limit = (float(t), "")
        if {k: o.emitter for k, o in c.items()} != {k: sets[-1][k].emitter for k in c}:
            sets.append({**keep, **c})
    designs = []
    for c in sets:
        found = [_design(building, c, s, hl, power, sim, price, pump_price, years, costs, head, flow_min, theta_hp, unit,
                         way.fresh if way else ()) for s in SPREADS]
        designs += [d for d in found if d is not None]
    if not designs:
        raise ValueError("Mit diesen Rohren und dieser Pumpe findet die Suche keine Lösung.")
    if way:
        for d in designs:
            d.way, d.items = way, {**d.items, "rohrwege": way.cost}
    front, small, cheap = _front(designs, theta_max, theta_hp)
    return Search(building, front, small, cheap, float(power), hl.phi_HL, today.theta_v, today.room, float(theta_max), limit, designs, hl, sim)


def _front(designs, theta_max, theta_hp):
    """The Pareto front in investment and running cost, by investment, with the tags; the two that matter."""
    for d in designs:
        d.tags = []
    fits = lambda limit: [d for d in designs if d.theta_v <= limit + TOLERANCE]
    small = min(fits(theta_max), key=lambda d: (round(d.invest), d.running), default=None)
    cheap = min(fits(theta_hp), key=lambda d: d.total, default=None)
    front, best = [], 1e12
    for d in sorted(designs, key=lambda d: (round(d.invest), d.running)):
        if d.running < (1 - WORTHWHILE)*best or d is small or d is cheap:
            front.append(d)
            best = min(best, d.running)
    for d, tag in ((small, "klein"), (cheap, "guenstig")):
        if d is not None:
            d.tags.append(tag)
    return front, small, cheap


# --- for the page ------------------------------------------------------------------------------------
def _thin(designs, most):
    """At most `most` designs, evenly over the investment, with the first, the last and those with a tag."""
    must = {0, len(designs) - 1} | {k for k, d in enumerate(designs) if d.tags}
    while len(must) < min(most, len(designs)):
        x = [d.invest for d in designs]
        rest = [k for k in range(len(designs)) if k not in must]
        must.add(max(rest, key=lambda k: min(abs(x[k] - x[j]) for j in must)))
    return [designs[k] for k in sorted(must)]


def _longer(emitter, option, costs):
    o = longer_radiator(emitter, option, costs)
    return None if o is None else {"new": o.emitter.description, "cost": _r(o.cost, 0)}


def _as_dict(d, s, load, costs=None, device=None):
    o, b = d.result, s.building
    curve = HeatingCurve(o.theta_v, o.theta_v - d.spread, b.location.theta_e, 20.0)
    te = np.array([b.location.theta_e, -5.0, 0.0, 5.0, 10.0])
    heats = {r.name: r.phi_HL for r in load.rooms}
    rooms, before = [], ring_drops(b, heats, d.spread)
    drops = ring_drops(d.way.building, heats, d.spread) if d.way else before
    need = lambda r, emitters, phi, drops=drops: _r(supply_on_rings(phi, b.room(r.name), emitters, drops, d.spread))
    for r in load.rooms:
        direct, fixed = split_by_circuit(b, b.room(r.name))
        if not direct:
            continue
        new = [d.choice[e.name].emitter for e in direct]
        swapped = any(d.choice[e.name].cost for e in direct)
        gap = r.phi_HL - fixed - sum(float(ring_output(e, o.theta_v, r.theta, drops, d.spread)) for e in direct)
        rooms.append({"room": r.name, "phi": _r(r.phi_HL, 0), "theta": _r(r.theta),
                      "theta_before": need(r, direct, r.phi_HL - fixed, before),
                      "theta_after": need(r, new, r.phi_HL - fixed),
                      # heat that an electric heater would have to add on the coldest day if the old radiator stayed
                      "gap": _r(max(gap, 0.0), 0) if swapped and b.room(r.name).use == "bad" else None,
                      "emitters": [{"name": e.name, "old": e.description, "new": d.choice[e.name].emitter.description,
                                    "action": d.choice[e.name].action, "cost": _r(d.choice[e.name].cost, 0),
                                    "phi_n": _r(d.choice[e.name].emitter.phi_n, 0),
                                    "longer": _longer(e, d.choice[e.name], costs)} for e in direct]})
    pump = next((p for p in system_pumps(o, False) if p.name == "Gerät"), None)
    open_rooms = None if o.separator or o.flow_min <= 0 else rooms_to_keep_open(o.balance, o.flow_min)
    return {"tags": d.tags, "theta_v": _r(o.theta_v), "theta_r": _r(o.theta_r), "spread": _r(d.spread), "room": o.room,
            "invest": _r(d.invest, 0), "items": {k: _r(v, 0) for k, v in d.items.items()},
            "electricity": _r(d.electricity, 0), "pumps": _r(d.pumps, 0), "running": _r(d.running, 0), "total": _r(d.total, 0),
            "spf": _r(d.spf, 2), "spf_total": _r(d.spf_total, 2), "backup_share": _r(d.backup_share, 3), "separator": d.separator,
            "controllers": d.controllers, "tight": o.tight_valves,
            "narrow": [{"emitter": p["emitter"], "d": _r(1000*p["d"], 0), "R": _r(p["R"], 0)} for p in o.narrow_pipes],
            "pipes": [{"emitter": p["emitter"], "length": _r(p["length"]), "old": _r(1000*p["old"], 0),
                       "new": _r(1000*p["new"], 0)} for p in d.pipes],
            "mixers": [{"name": c.name, "theta_v": _r(c.theta_v), "needed": bool(o.theta_v > c.theta_v + 2.0)}
                       for c in b.heating.circuits if c.mixed],
            "pump": {"flow": _r(1000*o.flow_line, 0), "dp": _r(o.dp_needed/1000), "head": None if pump is None else _r(pump.head, 2)},
            "circuit_pumps": [{"name": p.name, "head": _r(p.head, 2), "flow": _r(1000*p.flow, 0)}
                              for p in system_pumps(o, False) if p.name != "Gerät"],
            "flow_circuits": _r(1000*o.flow_circuits, 0), "flow_min": _r(1000*o.flow_min, 0), "keep_open": open_rooms,
            "curve": {"theta_e": _r(te), "theta_v": _r(curve.supply(te))}, "rooms": rooms,
            "floor": o.floor, "circuits": _circuit_rows(o), "topology": d.way.as_dict(d) if d.way else None,
            "device": {k: v if k == "label" else _r(v, 2 if k == "rate" else 0) for k, v in device_cost("waermepumpe", d.invest, **(device or {})).items()},
            "change": d.way.change(d) if d.way else {"theta_v": _r(o.theta_v), "theta_r": _r(o.theta_v - d.spread), "separator": bool(d.separator),
                       "pipes": {p["emitter"]: p["new"] for p in d.pipes},
                       "emitters": {k: {"free": True} if x.action == "frei" else x.spec for k, x in d.changed.items()}}}


def heat_pump_design(building, theta_max=HP_SUPPLY_ADVISED, price=HP_ELECTRICITY_PRICE, years=20, power=None, costs=None,
                     climate="mittel", head=None, flow_min=None, theta_hp=THETA_HP, most=8, unit=None, household_price=None,
                     topology=None, device=None):
    """`search` as a dict for the Hauslabor page.

    Parameters
    ----------
    building, theta_max, price, years, power, costs, climate, theta_hp, household_price
        As in `search`.
    head : float, optional
        Lift the pump of the heat pump has left, m of water.
    flow_min : float, optional
        Least flow of the heat pump, l/h.
    most : int
        Largest number of designs returned.
    unit : dict, optional
        A product as for `hvac.devices.find_heat_pump`; it replaces power and theta_hp.
    topology : dict, optional
        If given, other ways to connect the radiators are searched too (`homesweethome.heating_topology.ways`, experimental):
        its keywords room, risers, closed, max_work and costs.
    device : dict, optional
        Keywords of `homesweethome.heating_comparison.device_cost` for the price of the heat pump and its subsidy.

    Returns
    -------
    dict
        unit (name of the product or ""),
        phi_HL (W), power (kW), theta_today (degC) and room_today, theta_max, theta_hp, limit (theta, room or ""), years, price, spf_min
        (for the subsidy), costs, cold_rooms (heated rooms without emitter), levels (storey -> m) and designs, by investment. Each
        has tags ("klein", "guenstig"), theta_v, theta_r, spread, room (that sets the supply), invest and its items (EUR),
        electricity and pumps (kWh/a), running (EUR/a), total (EUR), spf (heating), spf_total (with hot water), backup_share, separator, controllers, tight, narrow
        (pipes that stay with some friction), pipes (replaced ones), mixers, pump and circuit_pumps, flows in l/h, keep_open (emitters
        without thermostat), curve, rooms with their emitters (longer: `longer_radiator`
        with its cost, or None), circuits (as in `planning.heat_pump_circuits`), device (price of the heat pump with this work and its
        subsidy), topology (`heating_topology.Way.as_dict`, None if the strands stay) and change (for `apply_design`, or `heating_topology.apply_topology` with a topology).
        With `topology` also topology: tried, ways (number of other pipe layouts for which radiators were chosen), small and cheap (EUR over the
        years and to build that the best of them saves against the old strands, None if one side has no solution), plans, places and today (drawing).
    """
    if building.heating is None:
        raise ValueError("Das Haus nennt noch keine Heizkreise.")
    issues = circuit_problems(building)
    if issues:
        raise ValueError("Die Heizkreise passen nicht zu den Räumen: " + "; ".join(issues))
    given = lambda v: None if v in (None, "") else float(v)
    power, head, flow_min, household_price = map(given, (power, head, flow_min, household_price))
    if unit:
        unit = find_heat_pump(unit)
        power, theta_hp = _of_unit(unit, building.location.theta_e)
        if float(theta_max) > theta_hp >= 35:
            raise ValueError(f"{unit.name} schafft am kältesten Tag höchstens {theta_hp:.0f} °C Vorlauf. Bitte einen kühleren Vorlauf oder ein anderes Gerät wählen.")
    if not 35 <= float(theta_max) <= float(theta_hp) <= 80:
        raise ValueError("Der gewünschte Vorlauf muss zwischen 35 °C und dem höchsten Vorlauf der Wärmepumpe liegen, dieser höchstens bei 80 °C.")
    if any(v is not None and not v > 0 for v in (power, head, flow_min, household_price)) or not float(price) > 0:
        raise ValueError("Leistung, Förderhöhe, Volumenstrom und Preis müssen größer als null sein.")
    if not 1 <= int(years) <= 40:
        raise ValueError("Bitte 1 bis 40 Jahre betrachten.")
    unknown = set(costs or {}) - set(COSTS)
    if unknown or any(not float(v) >= 0 for v in (costs or {}).values()):
        raise ValueError("Kosten dürfen nicht negativ sein." if not unknown else f"Unbekannte Kosten: {', '.join(sorted(unknown))}.")
    lift, flow = HP_HEAD if head is None else head*RHO_WATER*G, None if flow_min is None else flow_min/1000
    keys = dict(theta_max=float(theta_max), price=float(price), years=int(years), power=power, costs=costs, climate=climate, head=lift,
                flow_min=flow, theta_hp=float(theta_hp), unit=unit or None, household_price=household_price)
    other = None
    if topology is None:
        s = search(building, **keys)
    else:
        from .heating_topology import joint_search
        s, other = joint_search(building, keys, **topology)
    hl = s.hl
    return {"unit": unit.name if unit else "", "phi_HL": _r(s.phi_HL, 0), "power": _r(s.power), "theta_today": _r(s.theta_today), "room_today": s.room_today,
            "theta_max": _r(s.theta_max), "theta_hp": _r(float(theta_hp)), "limit": {"theta": s.limit[0], "room": s.limit[1]}, "years": int(years), "price": float(price), "spf_min": KFW458_SPF_MIN,
            "costs": {**COSTS, **(costs or {})}, "levels": {k: _r(v) for k, v in floor_levels(building).items()},
            "cold_rooms": [{"room": r.name, "phi": _r(r.phi_HL, 0)} for r in hl.rooms if r.name in rooms_without_emitter(building)],
            "topology": other, "designs": [_as_dict(d, s, hl, costs, device) for d in _thin(s.designs, most)]}


def apply_design(data, change):
    """The building file (dict) with a design carried out: radiators, pipes, separator and temperatures.

    `change` is the entry of that name of a design of `heat_pump_design`.
    """
    from .building import from_dict
    from .heating_form import read_form, write_form
    form, b = read_form(data), from_dict(data)
    form["separator"] = bool(change["separator"])
    for c, circuit in zip(form["circuits"], b.heating.circuits, strict=True):
        if not c["mixed"]:
            c["theta_v"], c["theta_r"] = change["theta_v"], change["theta_r"]
        for s, strand in zip(c["strands"], circuit.strands, strict=True):
            for row, tap in zip(s["rows"], strand.taps, strict=True):
                spec = change["emitters"].get(tap.emitter)
                if spec and spec.get("free"):
                    row["spec"] = {k: v for k, v in row["spec"].items() if k != "installation"}
                elif spec:
                    row["spec"] = dict(spec)
                row["d"] = change["pipes"].get(tap.emitter, row["d"])
    return write_form(data, form)
