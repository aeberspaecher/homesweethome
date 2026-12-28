"""Night setback of every heating circuit: what a cooler heating curve or a circuit switched off saves in euros.

`thermal_response.cooling_down` lowers the set point of all rooms at once. A central controller cannot do that: it
knows circuits, and during the night it lowers the **supply temperature** of a circuit by some
kelvin or stops its pump. How cool the rooms get follows from the house and the emitters. That is what this module
calculates, hour by hour over a year, for one circuit at a time while the others go on as usual.

**Emitters** (`CircuitEmitters`). The circuits are balanced (`hvac.placement.heat_pump_balance`), so every emitter
has a fixed flow q and, on a one-pipe ring, a known supply. The most it can take from the water solves

    rho c_p q (theta_V - theta_R) = Phi_n (dT_lm/dT_n)^n

for the supply theta_V of the hour and the present room temperature: a cooler room draws more, so a room with a lower
supply settles by itself. Thermostats keep the rooms from getting warmer than their set points. The body of the
emitter follows its water with the time constant tau of `constants.EMITTER_LAG`, a heated floor, wall or ceiling of known build-up with its own (`hvac.floor`):
its output lies between those of closed and open valve,

    Phi_old/(1 + dt/tau) <= Phi <= (Phi_old + dt/tau Phi_max)/(1 + dt/tau),

and the water gives Phi + tau dPhi/dt. A floor heating (4 h) goes on heating long after it is switched off, and
needs its heat back in the morning.

**Controller.** The supply follows the heating curve. During the setback it is lowered or the
circuit is off; afterwards it is raised by `boost` for `BOOST_HOURS`. On nights that are colder than `cold_limit`
(mean of the last 24 h) there is no setback.

**Generator.** It makes the highest supply that a running circuit asks for. A heat pump is charged with the COP of the hour
(`hvac.heat_pump.HeatPump.operate`, with cycling and back-up heater), a condensing boiler with the efficiency at the
mixed return (`hvac.boiler`). So three effects are in the result: a cooler house loses less; heat is moved from
the cold night to the warmer day; and the boost costs efficiency. The pump of a circuit that is off stands still.

**What is left out.** Heat of the pipes, wear, noise, tariffs by the hour, and heat pumps that would answer the
morning peak with the back-up heater although they could manage alone. Hours are the time step, starts between the hours count by their share.

References
----------
DIN EN 442-2, DIN EN 1264-2 (emitters); DIN EN 12831-1:2017, 6.4.4 (heating up after a setback).
Umweltbundesamt, FAQ Absenkung der Raumtemperatur in Herbst und Winter (lowest temperatures of rooms).

Examples
--------
>>> clock("22:30"), clock("5:30")
(22.5, 5.5)
>>> [float(x) for x in night_share([21, 22, 23, 5, 6], 22.5, 5.5)]
[0.0, 0.5, 1.0, 0.5, 0.0]
"""

from itertools import pairwise

import numpy as np

from .constants import (BOILER_APPROACH, CP_WATER, ELECTRICITY_PRICE, GAS_HS_HI, GAS_PRICE_HS,
                        HP_ELECTRICITY_PRICE, RHO_WATER, SETBACK_ROOM_MIN)
from .heatload import heat_load
from .hvac.boiler import boiler_efficiency
from .hvac.heat_pump import HeatPump
from .hvac.heating_curve import HeatingCurve
from .hvac.hydraulics import M3H
from .hvac.placement import heat_pump_balance
from .hvac.pump_control import circuit_kind, system_pumps
from .hvac.system import circuit_problems
from .planning import _r, _year, heat_pump_size
from .simulation import BuildingModel, simulate, simulate_emitters, time_constant

#: Daily mean of the outside temperature above which the circuits rest, degC.
HEATING_LIMIT = 15.0
#: Kelvins by which the supply is lowered: circuits with hot water (radiators), with cool water (floor).
OFFSETS = {"warm": (5.0, 10.0, 15.0, 20.0), "cool": (2.0, 4.0, 6.0, 8.0)}
#: Hours after the setback in which the supply is raised.
BOOST_HOURS = 2.0
#: A room counts as warm again at most this many kelvins below its temperature without setback.
WARM_AGAIN = 0.5
#: A setback is only proposed if the rooms are warm again within this many hours in nine of ten nights ...
LATE_MAX = 3.0
#: ... and if it saves at least this share of the yearly cost and this many euros a year.
WORTH_SHARE, WORTH_EUR = 0.01, 10.0
#: Usual spreads, K.
SPREAD = {"waermepumpe": 7.0, "gas": 15.0}


# --- time ---------------------------------------------------------------------------------------------
def clock(value):
    """Hour of the day as a number from "22:30", 22.5 or 22."""
    try:
        if isinstance(value, str) and ":" in value:
            h, m = value.split(":")[:2]
            h, m = int(h), int(m)
            if not 0 <= m < 60:
                raise ValueError
            x = h + m/60
        else:
            x = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"Keine Uhrzeit: {value!r}. Bitte so angeben: 22:30.") from None
    if not 0 <= x <= 24:
        raise ValueError(f"Keine Uhrzeit: {value!r}. Bitte so angeben: 22:30.")
    return x % 24


def night_share(hour, start, end):
    """Share of every hour [h, h + 1) that lies between start and end (hours of the day, over midnight if start > end)."""
    h = np.asarray(hour, float) % 24
    length = (end - start) % 24
    return sum(np.clip(np.minimum(h + 1, start + length + d) - np.maximum(h, start + d), 0.0, 1.0) for d in (-24, 0, 24))


# --- emitters --------------------------------------------------------------------------------------------
def _by_halves(f, lo, hi, steps=45):
    """Root of an increasing function between the arrays lo and hi."""
    for _ in range(steps):
        mid = 0.5*(lo + hi)
        high = f(mid) > 0
        lo, hi = np.where(high, lo, mid), np.where(high, mid, hi)
    return 0.5*(lo + hi)


def _log_mean(a, b):
    """Log mean of the excess a of the supply and b of the return."""
    a, b = np.maximum(a, 1e-12), np.maximum(b, 1e-12)
    with np.errstate(divide="ignore", invalid="ignore"):
        x = (a - b)/np.log(a/b)
    return np.where(np.abs(a - b) < 1e-9*a, a, x)


#: -ln of the excess of the return over that of the supply, and the log mean over the excess of the supply.
_X = np.r_[0.0, np.geomspace(1e-4, 700.0, 6000)]
_Y = np.r_[1.0, -np.expm1(-_X[1:])/_X[1:]]


def _return_share(mean):
    """Excess of the return over that of the supply for their log mean over that of the supply."""
    return np.exp(-np.interp(-np.asarray(mean), -_Y, _X))


class CircuitEmitters:
    """The emitters of balanced circuits as heat source of `simulation.simulate_emitters`.

    Parameters
    ----------
    balance : homesweethome.hvac.system.Balance
    room_names : list of str
        Rooms of the simulation.
    supply_day, supply_night : ndarray, shape (hours, circuits) or (hours, runs, circuits)
        Supply temperature outside and during the setback, degC.
    day, night : ndarray, same shape
        Share of the hour in which the circuit runs with either; what is missing to 1 it is off.

    Attributes
    ----------
    water : ndarray, shape (hours, emitters) or (hours, runs, emitters)
        Heat in W the water has given, filled by the simulation.
    room_temperature : ndarray, same shape
        Temperature of the room at the start of the hour, degC.
    """

    STEP, TOP = 0.5, 120.0          # table of the outputs over the excess of the supply, K

    def __init__(self, balance, room_names, supply_day, supply_night, day, night):
        rows = [r for r in balance.rows if r.flow > 0]
        circuits = [c.name for c in balance.building.heating.circuits]
        design = {c.name: c.theta_v for c in balance.building.heating.circuits}
        self.rows, self.n_rooms = rows, len(room_names)
        self.room = np.array([room_names.index(r.room) for r in rows])
        self.circuit = np.array([circuits.index(r.circuit) for r in rows])
        self.W = RHO_WATER*CP_WATER*M3H*np.array([r.flow for r in rows])
        self.phi_n = np.array([r.emitter.phi_n for r in rows])
        self.n = np.array([r.emitter.n for r in rows])
        self.dt_n = np.array([r.emitter.dt_n for r in rows])
        self.lag = np.array([r.emitter.lag for r in rows])
        # behind other radiators of a one-pipe ring the water is cooler, in proportion to its excess
        self.arrives = np.array([(r.theta_v - r.theta_i)/(design[r.circuit] - r.theta_i) for r in rows])
        self.theta_i = np.array([r.theta_i for r in rows])
        self.excess = np.arange(0.0, self.TOP + self.STEP, self.STEP)
        self.table = self.output(self.excess[:, None]*np.ones(len(rows)))
        self.supply, self.share = (supply_day, supply_night), (day, night)
        self._used = [w.reshape(len(w), -1).any(axis=1) for w in self.share]
        shape = np.shape(day)[:-1] + (len(rows),)
        self.water, self.room_temperature = np.zeros(shape), np.zeros(shape)
        self.phi = np.zeros(shape[1:])
        self.to_room = np.zeros((len(rows), self.n_rooms))
        self.to_room[np.arange(len(rows)), self.room] = 1.0
        self._columns = np.arange(len(rows))

    def at_emitters(self, supply):
        """Supply temperature at every emitter for that of the circuits (last axis), degC."""
        return self.theta_i + (supply[..., self.circuit] - self.theta_i)*self.arrives

    def output(self, excess):
        """Heat in W the emitters take from their full flow for the excess of the supply over the room, K."""
        a = np.maximum(np.asarray(excess, float), 0.0)
        s = _by_halves(lambda s: self.W*s - self.phi_n*(_log_mean(a, a - s)/self.dt_n)**self.n, np.zeros_like(a), a)
        return self.W*s

    def _most(self, excess):
        x = np.minimum(np.maximum(excess/self.STEP, 0.0), len(self.excess) - 1.001)
        i = x.astype(int)
        lo, hi = self.table[i, self._columns], self.table[i + 1, self._columns]
        return lo + (x - i)*(hi - lo)

    def bounds(self, k, theta_air):
        """Least and largest power of every room in step k, W."""
        T = theta_air[..., self.room]
        self.room_temperature[k] = T
        water = 0.0
        for s, w, used in zip(self.supply, self.share, self._used, strict=True):
            if used[k]:
                water = water + w[k][..., self.circuit]*self._most(self.at_emitters(s[k]) - T)
        x = 1.0/self.lag
        self._least, self._range = self.phi/(1 + x), x*water/(1 + x)
        self._rooms = self._least @ self.to_room, self._range @ self.to_room
        return self._rooms[0], self._rooms[0] + self._rooms[1]

    def give(self, k, power):
        """Share the power of the rooms (W) among their emitters and note what the water gave."""
        least, span = self._rooms
        f = np.minimum(np.maximum((power - least)/np.maximum(span, 1e-9), 0.0), 1.0)
        new = self._least + f[..., self.room]*self._range
        water = new + self.lag*(new - self.phi)
        self.water[k] = np.where(water > 0.01, water, 0.0)          # below: rounding with the valve shut
        self.phi = new

    def back(self, supply, run=...):
        """Return temperature of every emitter and hour, degC, for the supply (hours, circuits) and the heat given."""
        T, water = self.room_temperature[:, run], self.water[:, run]
        a = np.maximum(self.at_emitters(supply) - T, 0.01)
        # thermostats throttle: with less heat the water leaves cooler
        return T + np.where(water > 0, a*_return_share(self.dt_n*(water/self.phi_n)**(1/self.n)/a), 0.0)


# --- house with controller ------------------------------------------------------------------------------------
class SetbackStudy:
    """A house with balanced circuits and generator; `run` simulates a year with setbacks.

    Parameters as in `night_setback`.
    """

    def __init__(self, building, radiators=None, climate="mittel", source="gas", start="22:30", end="5:30",
                 boost=10.0, cold_limit=-5.0, theta_v=None, spread=None, power=None, gas=GAS_PRICE_HS,
                 electricity=HP_ELECTRICITY_PRICE, household_price=ELECTRICITY_PRICE, internal_gains=3.0):
        if source not in SPREAD:
            raise ValueError(f"Unbekannter Wärmeerzeuger {source!r}.")
        if building.heating is None:
            raise ValueError("Das Haus nennt noch keine Heizkreise. Bitte unter „Heizkörper und Stränge eintragen“ ausfüllen.")
        issues = circuit_problems(building)
        if issues:
            raise ValueError("Die Heizkreise passen nicht zu den Räumen: " + "; ".join(issues))
        given = lambda v: None if v in (None, "") else float(v)
        self.start, self.end = clock(start), clock(end)
        self.hours = (self.end - self.start) % 24
        if not 0 < self.hours <= 14:
            raise ValueError("Die Absenkung muss zwischen einer Minute und 14 Stunden dauern.")
        self.boost, self.cold_limit = float(boost), float(cold_limit)
        if not 0 <= self.boost <= 20:
            raise ValueError("Der Vorlauf lässt sich morgens um 0 bis 20 K anheben.")
        theta_v, power = given(theta_v), given(power)
        spread = SPREAD[source] if given(spread) is None else float(spread)
        if not 2 <= spread <= 30:
            raise ValueError("Die Spreizung muss zwischen 2 und 30 K liegen.")
        if theta_v is not None and not 25 + spread <= theta_v <= 90:
            raise ValueError("Der Vorlauf passt nicht zu dieser Spreizung.")
        if power is not None and not power > 0:
            raise ValueError("Die Leistung muss größer als null sein.")
        self.gas, self.prices = source == "gas", (float(gas if source == "gas" else electricity), float(household_price))
        self.source, self.gains, self.year = source, internal_gains, _year(climate)
        hl = heat_load(building)
        self.phi_HL = hl.phi_HL
        te_d = building.location.theta_e
        self.model = BuildingModel(building, framed_storage=True)
        if power is None:
            power = hl.phi_HL/1000 if self.gas else heat_pump_size(simulate(self.model, self.year), hl.phi_HL, te_d)
        self.power = power
        kw = {"spread": spread, "theta_v": theta_v, "radiators": radiators, "heat_load": hl, "power": power}
        self.system = o = heat_pump_balance(building, None, **kw, **({"flow_min": 0.0, "line_length": 0.0} if self.gas else {}))
        self.balance, self.circuits = o.balance, o.building.heating.circuits
        self.names = [c.name for c in self.circuits]
        self.pumps = system_pumps(o, self.gas)
        self.rooms = [r.name for r in self.model.rooms]
        self.set_points = np.array([r.theta for r in self.model.rooms])
        # rooms by circuit, only those the circuit heats
        self.rooms_of = [sorted({self.rooms.index(r.room) for r in self.balance.rows if r.circuit == n and r.flow > 0})
                         for n in self.names]
        self.kinds = [circuit_kind(self.balance, n) for n in self.names]

        te = np.asarray(self.year.theta_e, float)
        past = np.cumsum(np.r_[te[-24:], te])
        self.theta_e, mean = te, (past[24:] - past[:-24])/24          # of the last 24 h
        self.season = mean < HEATING_LIMIT
        self.curve = np.empty((len(te), len(self.names)))
        for j, c in enumerate(self.circuits):
            rows = [r for r in self.balance.rows if r.circuit == c.name and r.flow > 0]
            phi, W = sum(r.phi_out for r in rows), RHO_WATER*CP_WATER*M3H*max(self.balance.flow[c.name], 1e-9)
            n = float(np.average([r.emitter.n for r in rows], weights=[r.phi_out for r in rows])) if phi > 0 else 1.3
            back = min(c.theta_v - 0.1, max(c.theta_v - phi/W, 20.5))
            self.curve[:, j] = HeatingCurve(c.theta_v, back, te_d, 20.0, n, np.inf).supply(te)
        hod = np.asarray(self.year.hour) % 24
        self.night = night_share(hod, self.start, self.end)*(mean >= self.cold_limit)
        self.morning = night_share(hod, self.end, (self.end + BOOST_HOURS) % 24)*(mean >= self.cold_limit)
        # the boost grows with the excess of the water, so that all circuits get the same extra share of heat
        top = max(c.theta_v for c in self.circuits) - 20.0
        self.boosts = np.array([self.boost*(c.theta_v - 20.0)/top for c in self.circuits])
        self.hod = hod

    def offsets(self, j):
        """Kelvins to try for circuit j."""
        return OFFSETS["warm" if self.circuits[j].theta_v >= 48.0 else "cool"]

    def run(self, setbacks=None):
        """Simulate a year; see `runs`."""
        return self.runs([setbacks])[0]

    def runs(self, plans):
        """Simulate a year for several plans at once.

        Parameters
        ----------
        plans : list of dict
            Index of a circuit -> K by which its supply is lowered at night, or None: switched off.

        Returns
        -------
        list of dict
            energy (kWh of gas, H_s, or electricity of the heat pump), pumps (kWh), cost (EUR), heat (kWh), spf or
            eta (`factor`), backup (kWh), theta (hours, rooms), supply (hours, circuits; nan while off).
        """
        n, m = self.curve.shape
        shape = (n, len(plans), m)
        day = np.broadcast_to(self.curve[:, None], shape).copy()
        low, run_day, run_low = day.copy(), np.ones(shape), np.zeros(shape)
        for i, plan in enumerate(plans):
            for j, K in (plan or {}).items():
                run_day[:, i, j] = 1 - self.night
                run_low[:, i, j] = 0.0 if K is None else self.night
                low[:, i, j] = np.maximum(self.curve[:, j] - (K or 0.0), 20.0)
                day[:, i, j] += self.boosts[j]*np.minimum(self.morning/np.maximum(1 - self.night, 1e-9), 1.0)
        run_day *= self.season[:, None, None]
        run_low *= self.season[:, None, None]
        emitters = CircuitEmitters(self.balance, self.rooms, day, low, run_day, run_low)
        theta = simulate_emitters(self.model, self.year, emitters, len(plans), internal_gains=self.gains)
        running = run_day + run_low
        with np.errstate(invalid="ignore", divide="ignore"):
            supply = np.where(running > 0, (run_day*day + run_low*low)/running, np.nan)
        return [self._account(emitters, i, theta[:, i], supply[:, i], running[:, i]) for i in range(len(plans))]

    def _account(self, emitters, i, theta, supply, running):
        """Energy and cost of run i of the simulated emitters."""
        water, known = emitters.water[:, i], np.nan_to_num(supply, nan=20.0)
        heat = np.stack([water[:, emitters.circuit == j].sum(axis=1) for j in range(len(self.names))], axis=1)
        demand = heat.sum(axis=1)
        top = np.where(heat > 0, known, 20.0).max(axis=1)
        out = {"heat": demand.sum()/1000, "theta": theta, "supply": supply, "demand": demand, "backup": 0.0}
        if self.gas:
            # water of the generator that brings each part of the heat, at the common supply
            flow = water/np.maximum(top[:, None] - emitters.back(known, i), 0.1)
            total = flow.sum(axis=1)
            mixed = top - np.where(total > 0, demand/np.maximum(total, 1e-9), 0.0)
            fuel = np.where(demand > 0, demand/boiler_efficiency(mixed, BOILER_APPROACH), 0.0).sum()/1000
            out |= {"energy": fuel*GAS_HS_HI, "factor": out["heat"]/fuel if fuel > 0 else np.nan}
        else:
            hp = HeatPump(phi_nominal=1000.0*self.power, min_modulation=0.3,
                          theta_supply_max=max(60.0, self.system.theta_v + self.boost + 1.0))
            o = hp.operate(demand, self.theta_e, top)
            out |= {"energy": o["W"], "factor": o["spf"], "backup": o["backup_heat"].sum()/1000}
        out["pumps"] = self._pumps(running)
        out["cost"] = out["energy"]*self.prices[0] + out["pumps"]*self.prices[1]
        return out

    def _pumps(self, running):
        kwh = 0.0
        for p in self.pumps:
            # the pump of a heat pump rests only if nobody wants heat
            which = range(len(self.names)) if p.kind == "geraet" else [self.names.index(c) for c in p.circuits]
            kwh += p.energy(float(running[:, list(which)].max(axis=1).sum()))
        return kwh

    def comfort(self, base, result, j):
        """How cool the rooms of circuit j get, and when they are warm again.

        Returns
        -------
        dict
            low (degC, coldest hour of the year), low_room, drop (K, mean over the nights with setback of the
            greatest difference to the run without setback, mean of the rooms), late and late_often (hours after the end of
            the setback until every room is within `WARM_AGAIN`: median and value kept in nine of ten nights).
        """
        rooms = self.rooms_of[j]
        T, T0 = result["theta"][:, rooms], base["theta"][:, rooms]
        i = int(np.argmin(np.where(self.season[:, None], T, np.inf).min(axis=0)))
        gap = T0 - T
        first = int(np.floor(self.end))
        ends = np.flatnonzero((self.hod == first) & self.season & (np.roll(self.night, 1) > 0))
        ends = ends[(ends >= 14) & (ends + 18 < len(T))]
        late, drop = [], []
        for k in ends:
            drop.append(gap[k - 12:k + 3].mean(axis=1).max())
            ok = np.flatnonzero(gap[k:k + 18].max(axis=1) <= WARM_AGAIN)
            # values hold at the end of their hour
            late.append(max(first + 1 + ok[0] - self.end, 0.0) if len(ok) else 18.0)
        return {"low": float(T[self.season].min()), "low_room": self.rooms[rooms[i]],
                "drop": float(np.mean(drop)) if drop else 0.0,
                "late": float(np.median(late)) if late else 0.0,
                "late_often": float(np.quantile(late, 0.9, method="higher")) if late else 0.0}

    def winter_night(self, result, j):
        """Mean room temperature, supply and heat over 24 h from noon, mean of the days with setback from December to February."""
        month = self.year.month()
        starts = [k for k in np.flatnonzero(self.hod == 12) if k + 24 <= len(month) and month[k] in (12, 1, 2)
                  and np.any(self.night[k:k + 24] > 0) and self.season[k:k + 24].all()]
        if not starts:
            return None
        pick = np.array(starts)[:, None] + np.arange(24)
        supply = result["supply"][:, j]
        return {"theta": result["theta"][:, self.rooms_of[j]].mean(axis=1)[pick].mean(axis=0),
                "supply": np.where(np.isnan(supply), np.nan, supply)[pick].mean(axis=0),
                "power": result["demand"][pick].mean(axis=0)/1000}


# --- the tool ------------------------------------------------------------------------------------------------------
def _acceptable(row):
    return row["low"] >= SETBACK_ROOM_MIN and row["late_often"] <= LATE_MAX


def _choose(rows, cost0):
    """Row to propose: the one that saves most of those the rooms can bear, None if none is worth it."""
    good = [r for r in rows if _acceptable(r) and r["saving"] >= max(WORTH_EUR, WORTH_SHARE*cost0)]
    return max(good, key=lambda r: r["saving"]) if good else None


def night_setback(building, radiators=None, climate="mittel", source="gas", start="22:30", end="5:30", boost=10.0,
                  cold_limit=-5.0, theta_v=None, spread=None, power=None, gas=GAS_PRICE_HS,
                  electricity=HP_ELECTRICITY_PRICE, household_price=ELECTRICITY_PRICE, cost=0.0, offset=None):
    """What a night setback of every single heating circuit saves, from a cooler heating curve to switching it off.

    Every circuit is tried with the kelvins of `OFFSETS`, with the middle of the last step its rooms can bear and
    the first they cannot, and switched off. The proposal is the one that saves most among those the rooms can bear.

    Parameters
    ----------
    building : Building
        With emitters and heating circuits.
    radiators : dict, optional
        As in `renovation.supply_needed`; default those of the building.
    climate : str
        Key of `climate.STANDARD_YEARS`.
    source : str
        "gas" (condensing boiler) or "waermepumpe".
    start, end : str or float
        Time of the setback, "22:30" or 22.5.
    boost : float
        Kelvins by which the supply is raised for `BOOST_HOURS` in the morning, at the hottest circuit.
    cold_limit : float
        No setback while the mean outside temperature of the last 24 h is lower, degC.
    theta_v, spread, power
        Supply on the coldest day in degC, spread in K, generator in kW; as in `planning.heat_pump_circuits`.
    gas, electricity, household_price : float
        EUR/kWh: gas per kWh of H_s, electricity of the heat pump and of the circulation pumps.
    cost : float
        One-off cost per circuit in EUR, for example of a controller.
    offset : float, optional
        A further value in K to calculate for every circuit.

    Returns
    -------
    dict
        source, start, end (hours), hours, boost, cold_limit, theta_v, power (kW), tau (time constant of the house in h), nights (with setback); base: energy (kWh),
        pumps (kWh), cost (EUR/a), heat (kWh), factor (seasonal performance factor or efficiency H_i), backup (kWh);
        circuits: name, kind, theta_v, rooms, hour (12 to 35), base (`SetbackStudy.winter_night`), best (index of the
        proposed row or None), rows: offset (K, None: off), saving (EUR/a, all energy), share, energy, pumps (kWh saved), heat (kWh saved),
        factor, low, low_room, drop, late, late_often (`SetbackStudy.comfort`), ok (rooms stay above
        `constants.SETBACK_ROOM_MIN` and are warm again in time), payback (years, None if never) and night; together: the proposals
        of all circuits at once (as a row, without night), None if fewer than two.
    """
    cost = float(cost or 0.0)
    if cost < 0:
        raise ValueError("Die Kosten dürfen nicht negativ sein.")
    offset = None if offset in (None, "") else float(offset)
    if offset is not None and not 0 < offset <= 50:
        raise ValueError("Der eigene Wert muss zwischen 0 und 50 K liegen.")
    study = SetbackStudy(building, radiators, climate, source, start, end, boost, cold_limit, theta_v, spread, power,
                         gas, electricity, household_price)
    # all steps, and between them the middles of which one may be shown, in one go
    wanted = {j: list(dict.fromkeys([*study.offsets(j), *(() if offset is None else (offset,)), None,
                                     *((a + b)/2 for a, b in pairwise((0.0, *study.offsets(j))))]))
              for j in range(len(study.circuits)) if study.rooms_of[j]}
    plans = [(j, K) for j, Ks in wanted.items() for K in Ks]
    base, *results = study.runs([{}, *({j: K} for j, K in plans)])
    results = dict(zip(plans, results, strict=True))

    def compare(x, comfort, n=1):
        saving = base["cost"] - x["cost"]
        row = {"saving": saving, "share": saving/base["cost"], "energy": base["energy"] - x["energy"],
               "pumps": base["pumps"] - x["pumps"], "heat": base["heat"] - x["heat"], "factor": x["factor"], **comfort,
               "payback": n*cost/saving if saving > 0 else None}
        return row | {"ok": _acceptable(row)}

    def tidy(row):
        digits = {"saving": 0, "share": 4, "energy": 0, "pumps": 0, "heat": 0, "factor": 3, "low": 1, "drop": 1, "late": 1,
                  "late_often": 1, "payback": 1}
        return {k: _r(v, digits[k]) if k in digits and v is not None else v for k, v in row.items()}

    def night(x, j):
        w = study.winter_night(x, j)
        return None if w is None else {k: [None if np.isnan(q) else _r(float(q), 2) for q in v] for k, v in w.items()}

    circuits, plan = [], {}
    for j, c in enumerate(study.circuits):
        if not study.rooms_of[j]:
            continue
        found = {}

        def calculate(K, j=j, found=found):
            if K not in found:
                x = results[j, K]
                found[K] = {"offset": K} | compare(x, study.comfort(base, x, j)) | {"night": night(x, j)}

        steps = study.offsets(j)
        for K in (*steps, None, *(() if offset is None else (offset,))):
            calculate(K)
        # the largest step the rooms can bear lies between two of the coarse ones: try the middle
        bear = [K for K in steps if found[K]["ok"]]
        after = [K for K in steps if not found[K]["ok"] and (not bear or K > max(bear))]
        if after:
            calculate((max(bear, default=0.0) + min(after))/2)
        rows = [found[K] for K in sorted(found, key=lambda K: np.inf if K is None else K)]
        best = _choose(rows, base["cost"])
        if best is not None:
            plan[j] = best["offset"]
        circuits.append({"name": c.name, "kind": study.kinds[j], "theta_v": _r(c.theta_v),
                         "rooms": [study.rooms[i] for i in study.rooms_of[j]], "hour": list(range(12, 36)),
                         "base": night(base, j), "best": None if best is None else rows.index(best),
                         "rows": [tidy(r) for r in rows]})
    together = None
    if len(plan) > 1:
        x = study.run(plan)
        worst = [study.comfort(base, x, j) for j in plan]
        low = min(worst, key=lambda q: q["low"])
        together = tidy(compare(x, {**low, **{k: max(q[k] for q in worst) for k in ("drop", "late", "late_often")}}, len(plan)))
    return {"source": source, "start": study.start, "end": study.end, "hours": _r(study.hours, 2), "boost": study.boost,
            "cold_limit": study.cold_limit, "theta_v": _r(study.system.theta_v), "power": _r(study.power),
            "tau": _r(time_constant(study.model), 0), "nights": int(np.sum((study.hod == int(study.start)) & study.season & (study.night > 0))), "room_min": SETBACK_ROOM_MIN,
            "late_max": LATE_MAX,
            "base": {"energy": _r(base["energy"], 0), "pumps": _r(base["pumps"], 0), "cost": _r(base["cost"], 0),
                     "heat": _r(base["heat"], 0), "factor": _r(base["factor"], 3), "backup": _r(base["backup"], 0)},
            "circuits": circuits, "together": together}
