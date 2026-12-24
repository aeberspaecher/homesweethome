"""Gas boiler, heat pump, hybrid, pellets or district heating for one house, over the years.

`compare_heating` answers the question of an owner whose boiler has to go:
what does each heating cost after subsidy, energy and maintenance, and how
much CO2 does it cause? It is the calculation of notebook 440 (Heizungen im
Vergleich) for any building:

* The hourly simulation gives the heat for the rooms, DIN V 4701-10 the hot
  water (12.5 kWh/(m^2 a)). Boilers and the district heating station have an
  annual efficiency, the heat pumps run hour by hour (`hvac.heat_pump`).
* The heat pump gets a supply temperature of at most `theta_max`. Rooms that
  need more get larger radiators, whose cost is added to the investment.
* The gas hybrid keeps the radiators. Its small heat pump has a good third of the heat
  load; above the 30 % of the boiler's power that GModG § 43 asks for, the
  boiler needs no biogenic fuel.
* A new gas boiler burns the rising biogenic share of GModG § 43, and its
  fuel carries the CO2 price of the chosen scenario (`economics.co2_price`).
* Subsidy: KfW 458 (`economics.kfw458_rate`) for one dwelling; nothing for the gas
  boiler, for the hybrid only on the part of the heat pump.

Cost is the plain sum over the years, without interest (as in notebook 440); prices stay constant
in real terms apart from the CO2 price, the biogenic share and an optional
escalation. Investment and maintenance in `HEATINGS` and the prices in `PRICES`
are rough guide values, to be replaced by offers and tariffs.

References
----------
GModG § 43, BGBl. 2026 I Nr. 226. KfW, Merkblatt 458, Stand 09/2026.
VDI 2067-1:2012-09. DIN V 4701-10:2003-08.
Prices, end of 2026: BDEW-Gaspreisanalyse (August 2026), Bundesnetzagentur
Monitoringbericht 2025 (heat pump tariff), Deutsches Pelletinstitut
(November 2026), waermepreise.info (April 2026).

Examples
--------
>>> from homesweethome.building import example
>>> r = compare_heating(example("einfamilienhaus_1965"))
>>> min(r["systems"], key=lambda s: s["total"])["key"]
'waermepumpe'
"""

import math

import numpy as np

from .constants import (CO2_FACTOR, CO2_PATH, CO2_PRICE_SCENARIOS, DHW_DEMAND, DHW_TEMPERATURE, GAS_HS_HI, GAS_PRICE_HS,
                        HP_ELECTRICITY_PRICE)
from .economics import bio_share, co2_surcharge, kfw458_cost_cap, kfw458_rate
from .heatload import heat_load
from .planning import COSTS, _r, _radiator_factors, _year, heat_pump_size
from .renovation import _emitters, default_radiators, supply_needed
from .simulation import simulate

#: Investment with installation (EUR, gross, without radiators), the part of it that
#: KfW 458 can fund, and maintenance with chimney sweep (EUR/a). Rough assumptions for a
#: single-family house, the same as in notebook 440 (Heizungen im Vergleich).
HEATINGS = {
    "gas": {"label": "Gaskessel", "invest": 13000.0, "eligible": 0.0, "maintenance": 280.0},
    "waermepumpe": {"label": "Wärmepumpe", "invest": 30000.0, "eligible": 1.0, "maintenance": 150.0},
    "hybrid": {"label": "Gas-Hybrid", "invest": 26000.0, "eligible": 16/26, "maintenance": 380.0},
    "pellets": {"label": "Pellets", "invest": 35000.0, "eligible": 1.0, "maintenance": 450.0},
    "fernwaerme": {"label": "Fernwärme", "invest": 12000.0, "eligible": 1.0, "maintenance": 100.0},
}
#: Prices in EUR/kWh, end of 2026: gas per kWh of the bill (gross calorific value),
#: electricity for heat pumps, pellets, district heating with its base price.
PRICES = {"gas": GAS_PRICE_HS, "strom": HP_ELECTRICITY_PRICE, "pellets": 0.090, "fernwaerme": 0.156}
#: Annual efficiencies on the net calorific value (assumptions).
EFFICIENCY = {"gas": 0.92, "pellets": 0.85, "fernwaerme": 0.97}
#: Extra price of biogenic gas over natural gas without CO2 price, EUR/kWh (assumption).
BIO_EXTRA = 0.06
#: Heat pump of the hybrid: capacity at A2/W35 as a fraction of the heat load.
HYBRID_SHARE = 0.35


def _sized_curve(building, radiators):
    from .hvac.heating_curve import HeatingCurve
    tv, room = supply_needed(building, radiators)
    return tv, room, HeatingCurve(tv, tv - 7.0, building.location.theta_e, 20.0)


def _enlarged(radiators, factors):
    from dataclasses import replace
    out = dict(radiators)
    for room, f in factors.items():
        v = out[room]
        out[room] = v*f if isinstance(v, (int, float)) else [replace(e, phi_n=e.phi_n*f, label="") for e in _emitters(v)]
    return out


def _path(carrier, years):
    y, v = zip(*CO2_PATH[carrier], strict=True)
    return np.interp(years, y, v)


def yearly_cost(energy, years, prices, scenario="mittel", bio=False, escalation=0.0, installed="2027-01-01"):
    """Energy cost (EUR) and CO2 (kg) of every year.

    Parameters
    ----------
    energy : dict
        Carrier ("gas", "strom", "pellets", "fernwaerme") -> final energy in kWh/a
        (gas on the net calorific value).
    years : array_like of int
    prices : dict
        EUR/kWh as in `PRICES`; that of gas contains the CO2 price of 2026.
    scenario : {"niedrig", "mittel", "hoch"}
    bio : bool
        The gas boiler falls under the biogenic share of GModG § 43.
    escalation : float
        Real yearly increase of all energy prices (not of the CO2 price).
    installed : str
        ISO date of installation.
    """
    years = np.asarray(years)
    grow = (1.0 + escalation)**(years - years[0])
    share = bio_share(years, installed) if bio else np.zeros(years.size)
    gas = ((prices["gas"]*GAS_HS_HI - co2_surcharge("gas", 2026) + share*BIO_EXTRA)*grow
           + (1 - share)*co2_surcharge("gas", years, scenario))
    price = {"gas": gas, **{k: prices[k]*grow for k in ("strom", "pellets", "fernwaerme")}}
    factor = {"gas": (1 - share)*CO2_FACTOR["gas"] + share*CO2_FACTOR["holz"], "strom": _path("strom", years),
              "pellets": np.full(years.size, CO2_FACTOR["holz"]), "fernwaerme": _path("fernwaerme", years)}
    return sum(e*price[k] for k, e in energy.items()), sum(e*factor[k] for k, e in energy.items())


def device_cost(key, work=0.0, invest=None, maintenance=None, subsidy=True, date="2027-03-01", owner_occupier=True, replaces_fossil=True,
                taxable_income=None, children=False, eu_heat_pump=True):
    """Price of a heating with the work around it, less the subsidy of KfW 458.

    Parameters
    ----------
    key : str
        Of `HEATINGS`, whose guide values `invest` (EUR) and `maintenance` (EUR/a) replace.
    work : float
        Radiators, pipes and balancing for it, EUR; funded together with a heating that is funded.
    subsidy, date, owner_occupier, replaces_fossil, taxable_income, children, eu_heat_pump
        As in `compare_heating`.

    Returns
    -------
    dict
        label, invest, work, rate, subsidy, net (invest + work - subsidy) in EUR and maintenance in EUR/a.

    Examples
    --------
    >>> d = device_cost("waermepumpe", work=1000.0)
    >>> round(d["net"]) == round(31000 - d["rate"]*kfw458_cost_cap(date="2027-03-01"))
    True
    >>> device_cost("gas", work=1000.0)["net"]
    14000.0
    """
    h = HEATINGS[key]
    invest, maintenance = h["invest"] if invest is None else float(invest), h["maintenance"] if maintenance is None else float(maintenance)
    if min(invest, maintenance, work) < 0:
        raise ValueError("Kosten dürfen nicht negativ sein.")
    rate = 0.0
    if subsidy and h["eligible"]:
        rate = kfw458_rate(owner_occupier, replaces_fossil, taxable_income, children, date,
                           non_eu_heat_pump=not eu_heat_pump and key in ("waermepumpe", "hybrid"))
    grant = rate*min(invest*h["eligible"] + work, kfw458_cost_cap(date=date))
    return {"label": h["label"], "invest": invest, "work": work, "rate": rate, "subsidy": grant, "net": invest + work - grant,
            "maintenance": maintenance}


def compare_heating(building, radiators=None, climate="mittel", systems=None, prices=None, years=20,
                    scenario="mittel", escalation=0.0, theta_max=55.0, radiator=COSTS["heizkoerper"], date="2027-03-01",
                    subsidy=True, owner_occupier=True, replaces_fossil=True, taxable_income=None,
                    children=False, eu_heat_pump=True):
    """Cost and CO2 of the heatings in `HEATINGS` for a building.

    Parameters
    ----------
    building : Building
    radiators : dict, optional
        As in `renovation.supply_needed`; default those of the building.
    systems : dict, optional
        Key of `HEATINGS` -> dict with "invest" and "maintenance" to replace the
        guide values; only the systems named are compared. Default all.
    prices : dict, optional
        Replaces entries of `PRICES`, EUR/kWh.
    years : int
        Years of operation from the year of the application (2027 at the earliest).
    scenario, escalation
        As in `yearly_cost`.
    theta_max : float
        Highest supply temperature of the heat pump at the design point, degC.
    radiator : float
        Cost of the larger radiators per room that needs them, EUR.
    date : str
        ISO date of the application for the subsidy.
    subsidy, owner_occupier, replaces_fossil, taxable_income, children, eu_heat_pump
        Subsidy of KfW 458, see `economics.kfw458_rate`.

    Returns
    -------
    dict
        phi_HL (W), Q_h, Q_w (kWh/a), theta_v (degC, needed with today's radiators) and
        room, years, scenario, cap (eligible cost in EUR) and systems: for each key,
        label, invest, extra (cost of larger radiators), subsidy, rate, net (EUR),
        maintenance (EUR/a), energy (kWh/a by carrier), energy_cost (EUR in the first
        year and the last), cumulative (EUR, from year 0), total (EUR), range (total with
        the lowest and highest CO2 price scenario) and co2 (t); heat pumps also power (kW),
        theta_v and spf (heating and hot water), rooms (with factor of their radiators),
        the hybrid share (of the room heat from its heat pump). break_even: electricity
        price in EUR/kWh at which heat pump and gas boiler cost the same, or None.
    """
    from .hvac.heat_pump import HeatPump, seasonal_performance
    years = int(years)
    if not 1 <= years <= 40:
        raise ValueError("Bitte 1 bis 40 Jahre betrachten.")
    if not 35 <= theta_max <= 60:
        raise ValueError("Der Vorlauf der Wärmepumpe muss zwischen 35 und 60 °C liegen.")
    if not radiator >= 0:
        raise ValueError("Kosten dürfen nicht negativ sein.")
    chosen = {k: {} for k in HEATINGS} if systems is None else systems
    if not chosen:
        raise ValueError("Bitte mindestens eine Heizung ankreuzen.")
    for k, v in chosen.items():
        if k not in HEATINGS:
            raise ValueError(f"Unbekannte Heizung {k!r}.")
        if min(v.get("invest", 0), v.get("maintenance", 0)) < 0:
            raise ValueError("Kosten dürfen nicht negativ sein.")
    prices = {**PRICES, **(prices or {})}
    if min(prices.values()) <= 0:
        raise ValueError("Preise müssen größer als null sein.")
    c = _year(climate)
    radiators = radiators or default_radiators(building)
    phi = heat_load(building).phi_HL
    sim = simulate(building, c)
    Q_h, Q_w = sim.Q_h, DHW_DEMAND*building.heated_area
    tv, room, curve = _sized_curve(building, radiators)
    te = np.asarray(c.theta_e)

    def run(kw, curve):
        hp = HeatPump(phi_nominal=1000.0*kw, min_modulation=0.3)
        return seasonal_performance(sim, hp, curve), float(np.mean(Q_w/hp.cop(DHW_TEMPERATURE, te)))

    def heat_pump():
        factors = _radiator_factors(building, radiators, theta_max) if tv > theta_max else {}
        tv1, _, curve1 = _sized_curve(building, _enlarged(radiators, factors)) if factors else (tv, room, curve)
        kw = heat_pump_size(sim, phi, building.location.theta_e)
        o, W_w = run(kw, curve1)
        W = o["W"] + W_w
        return {"strom": W}, {"power": kw, "theta_v": _r(tv1), "spf": _r((Q_h + Q_w)/W, 2),
                              "rooms": {k: _r(f, 2) for k, f in factors.items()},
                              "radiators": len(factors)*radiator}

    def hybrid():
        kw = max(math.ceil(2*HYBRID_SHARE*phi/1000)/2, 3.0)
        o, W_w = run(kw, curve)
        W, rest = float(o["hp_electricity"].sum())/1000 + W_w, float(o["backup_heat"].sum())/1000
        return {"strom": W, "gas": rest/EFFICIENCY["gas"]}, {
            "power": kw, "theta_v": _r(tv), "spf": _r((Q_h - rest + Q_w)/W, 2), "share": _r(1 - rest/Q_h, 3) if Q_h else 1.0}

    start = max(int(str(date)[:4]), 2027)
    y = np.arange(start, start + years)
    cap = kfw458_cost_cap(date=date)
    out = []
    for key, base in HEATINGS.items():
        if key not in chosen:
            continue
        h = {**base, **chosen[key]}
        if key == "waermepumpe":
            energy, more = heat_pump()
        elif key == "hybrid":
            energy, more = hybrid()
        else:
            energy, more = {key: (Q_h + Q_w)/EFFICIENCY[key]}, {}
        extra = more.pop("radiators", 0.0)
        d = device_cost(key, extra, h["invest"], h["maintenance"], subsidy, date, owner_occupier, replaces_fossil, taxable_income, children,
                        eu_heat_pump)
        rate, grant, net = d["rate"], d["subsidy"], d["net"]
        cost = {s: yearly_cost(energy, y, prices, s, key == "gas", escalation, date) for s in CO2_PRICE_SCENARIOS}
        total = {s: net + float(v[0].sum()) + years*h["maintenance"] for s, v in cost.items()}
        e, co2 = cost[scenario]
        out.append({"key": key, "label": h["label"], "invest": _r(h["invest"], 0), "extra": _r(extra, 0),
                    "subsidy": _r(grant, 0), "rate": _r(rate, 2), "net": _r(net, 0),
                    "maintenance": _r(h["maintenance"], 0), "energy": {k: _r(v, 0) for k, v in energy.items()},
                    "energy_cost": _r([e[0], e[-1]], 0),
                    "cumulative": _r(net + np.concatenate([[0.0], np.cumsum(e + h["maintenance"])]), 0),
                    "total": _r(total[scenario], 0), "range": _r([min(total.values()), max(total.values())], 0),
                    "co2": _r(co2.sum()/1000), **more})
    by = {s["key"]: s for s in out}
    even = None
    if "gas" in by and "waermepumpe" in by:
        grow = float(np.sum((1.0 + escalation)**np.arange(years)))
        even = prices["strom"] + (by["gas"]["total"] - by["waermepumpe"]["total"])/(by["waermepumpe"]["energy"]["strom"]*grow)
        even = _r(even, 3) if even > 0 else None
    return {"phi_HL": _r(phi, 0), "Q_h": _r(Q_h, 0), "Q_w": _r(Q_w, 0), "theta_v": _r(tv), "room": room,
            "theta_max": _r(theta_max), "years": [int(v) for v in y], "scenario": scenario, "cap": _r(cap, 0),
            "prices": prices, "systems": out, "break_even": even}
