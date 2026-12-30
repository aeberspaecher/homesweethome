"""Planning questions about one house, answered from its description.

The functions here put the modules of the library behind the questions that
owners, renovators and energy consultants ask, and return plain dicts with the
numbers and curves a page can draw. The Hauslabor page
(``docs/_extra/hauslabor/``) calls them through `homesweethome.browser.tool`.

* `quick_building`: a building description from a dozen numbers
  (`homesweethome.typology.quick_house` with later insulation and new windows).
* `default_measures`, `make_planner`: renovation measures from short specs
  (group of components and target U-value) for `homesweethome.renovation`,
  `plan_result` and `order_result` for the steps and the best order.
* `summer`: overheating degree-hours of every room (DIN 4108-2) with and
  without external shading and night ventilation.
* `cold_corners`: mould risk (f_Rsi of DIN 4108-2) at the corner, window
  reveal, floor slab and balcony of a wall (`homesweethome.details`).
* `heat_load_range`: spread of the design heat load and what a better
  knowledge of each input is worth (`homesweethome.uncertainty`).
* `consumption_check`: calculated against billed energy use.
* `heat_pump_check`: size, back-up heater, seasonal performance, electricity
  with photovoltaics, and sound at the neighbour's window (TA Lärm).
* `heat_pump_circuits`: supply temperature, flows, valve settings and pump of the
  heating circuits fed by a heat pump or a gas boiler standing in any storey
  (`homesweethome.hvac.placement`), and when the boiler condenses.
* `ventilation_check`: need for a ventilation measure (DIN 1946-6, simplified)
  and the indoor humidity month by month against the limit for mould.
* `roof_run`, `roof_result`: moisture of a tight timber roof over several years
  (`homesweethome.roof_moisture`).
* `interior_run`, `interior_result`: moisture of a wall with interior
  insulation over several years, with driving rain
  (`homesweethome.interior_insulation`).
* `small_levers`: the cheap measures of "Kleiner Aufwand, guter Hebel" (one
  degree less, setback, shutters, pump, top and cellar ceiling, shower head,
  circulation, pipes, attic hatch) for one house, ranked by the cost of a
  saved kWh.

Costs in `COSTS` are rough assumptions to be replaced by offers. The results
are for orientation and replace no proof or design by a professional.

References
----------
DIN EN 12831-1, DIN 4108-2:2013-02, DIN 1946-6:2019-12, TA Lärm (1998).
M. Sunikka-Blank, R. Galvin: Introducing the prebound effect, Building
Research & Information 40 (2012), 260-273.

Examples
--------
>>> from homesweethome.building import from_dict
>>> b = from_dict(quick_building({"year": 1965, "length": 10, "width": 9}))
>>> [r.name for r in b.rooms]
['Geschoss 1', 'Geschoss 2']
"""

from dataclasses import replace
from functools import lru_cache

import numpy as np
from scipy.optimize import brentq

from .building import Construction, construction
from .climate import STANDARD_YEARS, standard_year
from .constants import (ASBESTOS_LAST_YEAR, CO2_FACTOR, CO2_GUIDE, DHW_DEMAND, DHW_TEMPERATURE, ELECTRICITY_PRICE, GAS_HS_HI, GAS_PRICE,
                        HP_ELECTRICITY_PRICE, HP_SUPPLY_ADVISED, OVERHEATING_LIMIT, SD_HUMIDITY, TA_LAERM, THETA_SUMMER, U_MAX_BEG_EM,
                        WATER_HEAT_CAPACITY)
from .economics import beg_em_subsidy, co2_surcharge, kfw458_subsidy
from .hauslabor import LABELS, _group
from .heatload import heat_load
from .renovation import Measure, Planner, Prices, _emitters, default_radiators, supply_needed
from .materials import default_db
from .simulation import BuildingModel, simulate
from .tight_roof import tight_layer

#: Rough full costs in EUR (assumptions, without subsidy): per m^2 of component,
#: or per piece/house for door, airtightness, radiators (per room) and heat pump.
COSTS = {"fenster": 900.0, "wand": 220.0, "dachschraege": 280.0, "decke": 60.0, "flachdach": 220.0,
         "innendaemmung": 180.0, "kastenfenster": 600.0, "kellerdecke": 70.0, "bodenplatte": 150.0, "tuer": 3500.0, "dichtheit": 2000.0,
         "heizkoerper": 900.0, "waermepumpe": 30000.0}
#: Removal and disposal of an asbestos cement facade in EUR per m^2 of wall: low, assumed, high. The ends
#: are two worked examples of a guide (hausjournal.net, Asbest-Fassade sanieren, prices of about 2022: 9025 + 4320
#: and 13210 + 9750 EUR for 192 m^2), the value between is their rounded mean. Without scaffold and new facade.
ASBESTOS_FACADE_COSTS = (70.0, 95.0, 120.0)
#: Target U-values offered for opaque components, W/(m^2 K): the technical
#: minimum requirements of BEG EM (wall 0.20, roof and top ceiling 0.14,
#: cellar ceiling and slab 0.25, door 1.3).
TARGET_U = {k: U_MAX_BEG_EM[k] for k in ("wand", "dach", "boden", "tuer")}
#: Target for a protected facade, insulated from the inside: the requirement of
#: BEG EM for walls of listed buildings, W/(m^2 K).
TARGET_U_PROTECTED = 0.45
#: Inside plaster on the interior insulation (calcium silicate boards), m.
INTERIOR_PLASTER = 0.005


@lru_cache(maxsize=4)
def _year(kind):
    return standard_year(kind)


def _r(x, k=1):
    """Rounded float, or list of rounded floats."""
    if np.ndim(x):
        return [round(float(v), k) for v in np.asarray(x)]
    return round(float(x), k)


# --- a house from a few numbers -----------------------------------------------------------
def quick_building(p):
    """Building description from a few numbers, with later improvements.

    Parameters
    ----------
    p : dict
        Arguments of `homesweethome.typology.quick_house` (year, length, width, storeys,
        wall, window, roof, roof_kind, floor, floor_kind, window_share, theta_e,
        name, ...), and optionally window_year (year of the present windows),
        wall_insulation, roof_insulation and floor_insulation (thickness added
        later, m, lambda = 0.035 W/(m K)). annex is the dict of `quick_house` for
        an extension; it may have the same extra keys. Without a year of its own the
        extension takes window_year and the later insulation from the house, with one
        they count as unchanged since then.

    Returns
    -------
    dict
        For `homesweethome.building.from_dict`.
    """
    from .typology import annex_defaults, quick_house
    p = {k: v for k, v in p.items() if v is not None and v != ""}
    year = int(p.pop("year"))
    keys = {"wall": p.get("wall", "aw_hochlochziegel"), "roof": p.get("roof", "decke_holz"),
            "floor": p.get("floor", "boden_beton"), "window": p.get("window", "fenster_holz")}
    later = {k: p.pop(k) for k in _LATER if k in p}
    annex = p.pop("annex", None)
    if annex:
        a = {k: v for k, v in annex.items() if v is not None and v != ""}
        inherited = {} if "year" in a else later
        a_later = {**inherited, **{k: a.pop(k) for k in _LATER if k in a}}
        a = annex_defaults(a, year=year, roof_kind=p.get("roof_kind", "dachboden"),
                           floor_kind=p.get("floor_kind", "erdreich"), **keys)
        a["U"] = {**_improved_u(int(a["year"]), a, a_later, "der Anbau"), **a.get("U", {})}
        p["annex"] = a
    return quick_house(year, U=_improved_u(year, keys, later), **p)   # g of the windows from their U-value


#: Improvements since the house was built, as `quick_building` takes them.
_LATER = ("window_year", "wall_insulation", "roof_insulation", "floor_insulation")


def _improved_u(year, keys, later, what="das Haus"):
    """U-values by role: default of the year, windows of window_year, insulation added."""
    from .typology import default_u
    window_year = int(later.get("window_year", year))
    if window_year < year:
        raise ValueError(f"Die Fenster können nicht älter sein als {what}.")
    U = {"window": default_u(keys["window"], window_year)}
    for role in ("wall", "roof", "floor"):
        d = float(later.get(f"{role}_insulation", 0.0))
        if d < 0:
            raise ValueError("Die Dämmdicke darf nicht negativ sein.")
        u = default_u(keys[role], year)
        U[role] = round(1.0/(1.0/u + d/0.035), 3) if d else u
    return U


# --- measures ---------------------------------------------------------------------------------
def _key(c):
    return c.base or c.name


def _envelope(building):
    """Construction name -> [Construction, area, group] of the envelope."""
    out = {}
    for _, e in building.envelope():
        g = _group(e.construction)
        if g is None:
            continue
        k = _key(e.construction)
        if k not in out:
            out[k] = [building.constructions.get(k, e.construction), 0.0, g]
        out[k][1] += e.area
    return out


def _label(name):
    return LABELS.get(name, name.replace("_", " ").capitalize())


def _roof_cost(name):
    return COSTS["dachschraege" if name == "dachschraege" else
                 "flachdach" if name in ("flachdach", "anbau_flachdach") else "decke"]


def asbestos_facade_area(building):
    """Area in m^2 of outside walls behind fibre cement boards that are probably asbestos cement.

    Counted are walls with "faserzement" in their `cladding` if the house has a year of
    construction up to `constants.ASBESTOS_LAST_YEAR`. Only a sample tells for certain.
    """
    if building.year is None or building.year > ASBESTOS_LAST_YEAR:
        return 0.0
    board = default_db()["faserzement"].name
    return sum(A for c, A, g in _envelope(building).values() if g == "wand" and not c.protected and c.assembly
               and any(m.name == board for layer in c.assembly.cladding for m, _ in layer.parts))


def default_measures(building):
    """Measures a page can offer for a building, with target values and rough costs.

    Returns
    -------
    list of dict
        key, label, on (preselected), cost in EUR and, by kind, area (m^2), U
        (existing, area mean, W/(m^2 K)) and U_new, glazing, n50 (existing) and
        n50_new, theta_v (target supply temperature for new radiators, degC).
        The keys are those `make_planner` takes: "fenster", "wand", "tuer",
        "dichtheit", "heizkoerper", "waermepumpe", and "bauteil:<name>" for
        every roof and floor construction and every protected facade (insulated from
        the inside, with "inside": True). Windows and floors on the ground are
        listed; the latter are not preselected. Box-type windows have "box": True and
        are to be refurbished ("kasten_saniert"). If old fibre cement boards hang in front
        of the walls (`asbestos_facade_area`), the cost of "wand" includes their removal,
        and "asbestos" gives that part in EUR, "asbestos_range" its low and high value.
    """
    env = _envelope(building)
    out = []

    def add(key, label, on, cost, **kw):
        out.append(dict(key=key, label=label, on=bool(on), cost=round(cost, -2), **kw))

    def total(group):
        rows = [v for v in env.values() if v[2] == group and not (group == "wand" and v[0].protected)]
        A = sum(v[1] for v in rows)
        return A, (sum(v[0].U*v[1] for v in rows)/A if A else 0.0)

    A, U = total("fenster")
    if A:
        A_box = sum(v[1] for v in env.values() if _is_box(v[0]))
        add("fenster", "Fenster", U > 1.3, A_box*COSTS["kastenfenster"] + (A - A_box)*COSTS["fenster"], area=_r(A),
            U=_r(U, 2), glazing="kasten_saniert" if A_box else "dreifach", **({"box": True} if A_box else {}))
    ground = {_key(e.construction) for _, e in building.envelope() if e.to == "ground"}
    for name, (c, A, g) in env.items():
        if g not in ("dach", "boden"):
            continue
        slab = name in ground
        cost = _roof_cost(name) if g == "dach" else COSTS["bodenplatte" if slab else "kellerdecke"]
        add(f"bauteil:{name}", _label(name), not slab and c.U > 2*TARGET_U[g], A*cost, area=_r(A),
            U=_r(c.U, 2), U_new=TARGET_U[g])
    A, U = total("wand")
    if A:
        low, boards, high = (round(asbestos_facade_area(building)*c, -2) for c in ASBESTOS_FACADE_COSTS)
        add("wand", "Außenwände" if not any(v[0].protected for v in env.values()) else "Übrige Außenwände von außen",
            U > 0.35, A*COSTS["wand"] + boards, area=_r(A), U=_r(U, 2), U_new=TARGET_U["wand"],
            **({"asbestos": boards, "asbestos_range": [low, high]} if boards else {}))
    for name, (c, A, g) in env.items():
        if g == "wand" and c.protected:
            add(f"bauteil:{name}", f"{_label(name)} von innen", c.U > 2*TARGET_U_PROTECTED, A*COSTS["innendaemmung"],
                area=_r(A), U=_r(c.U, 2), U_new=TARGET_U_PROTECTED, inside=True)
    A, U = total("tuer")
    if A:
        add("tuer", "Haustür", False, COSTS["tuer"], area=_r(A), U=_r(U, 2), U_new=TARGET_U["tuer"])
    add("dichtheit", "Luftdichtheit", False, COSTS["dichtheit"], n50=building.n50,
        n50_new=min(3.0, building.n50))
    add("heizkoerper", "Größere Heizkörper", False, 3*COSTS["heizkoerper"], theta_v=50.0)
    add("waermepumpe", "Wärmepumpe", True, COSTS["waermepumpe"])
    return out


def insulate(construction, U_new):
    """The construction with insulation (lambda = 0.035) outside, down to U_new.

    A protected facade (`Construction.protected`) gets plastered calcium silicate
    boards inside instead. Whether the wall stays dry behind them is a question for
    `interior_run`. Layered constructions keep their layers and so their heat storage; the
    thickness follows from the U-value of the whole assembly (DIN EN ISO 6946).
    A construction that is already better stays as it is.

    Examples
    --------
    >>> from homesweethome.building import example
    >>> wall = example("siedlungshaus_1928").constructions["aussenwand"]
    >>> round(insulate(wall, 0.20).U, 3)
    0.2
    """
    from .assembly import Layer
    if not U_new > 0:
        raise ValueError("Der Ziel-U-Wert muss größer als null sein.")
    if construction.U <= U_new:
        return construction
    a = construction.assembly
    if a is None:
        return replace(construction, U=float(U_new))
    if construction.light_frame:                 # the old cladding has to go first
        a = replace(a, cladding=[])
    db = default_db()

    def with_layer(d):
        if construction.protected:
            return replace(a, layers=[Layer(db["kalkputz"], INTERIOR_PLASTER), Layer(db["calciumsilikat"], d), *a.layers])
        return replace(a, layers=[*a.layers, Layer(db["mineralwolle_035"], d)])

    d = brentq(lambda d: with_layer(d).U - U_new, 1e-4, 3.0, xtol=1e-6)
    b = with_layer(d)
    return replace(construction, U=b.U, assembly=b)


def _is_box(construction):
    from .windows import BOX_GLAZINGS, GLAZINGS
    w = construction.window
    return w is not None and w.glazing in [GLAZINGS[k] for k in BOX_GLAZINGS]


def _new_window(construction, glazing):
    """New window of the same size. "kasten_saniert" refurbishes box-type windows; others get triple glazing."""
    from .windows import BOX_GLAZINGS, FRAMES, GLAZINGS, SPACERS, Window
    w = construction.window
    if glazing in BOX_GLAZINGS:
        if _is_box(construction):
            new = replace(w, glazing=GLAZINGS[glazing], psi_g=SPACERS["warme_kante"])
            return Construction(construction.name, new.U_w, window=new, base=construction.base)
        glazing = "dreifach"
    new = Window(w.width if w else 1.2, w.height if w else 1.3, GLAZINGS[glazing], FRAMES["kunststoff"],
                 psi_g=SPACERS["warme_kante"], mullions=w.mullions if w else 0)
    return Construction(construction.name, new.U_w, window=new, base=construction.base)


def _radiator_factors(building, radiators, theta_v, spread=7.0):
    """Room -> factor on its emitters so that theta_v is enough at the design point."""
    from .hvac.system import ring_drops, ring_output, split_by_circuit
    out, rooms = {}, heat_load(building).rooms
    drops = ring_drops(building, {r.name: r.phi_HL for r in rooms}, spread)
    for r in rooms:
        direct, fixed = split_by_circuit(building, building.room(r.name), _emitters(radiators[r.name]))
        have = fixed + sum(float(ring_output(e, theta_v, r.theta, drops, spread)) for e in direct)
        if direct and have > 0 and r.phi_HL > have:
            out[r.name] = float(r.phi_HL/have)
    return out


def make_measures(building, specs, subsidy=False, isfp=False):
    """`renovation.Measure` objects from the specs of `default_measures`.

    Specs with "on" False are left out. With `subsidy` the cost is reduced by the
    BEG grant (`economics.beg_em_subsidy`, for the heat pump
    `economics.kfw458_subsidy` for an owner-occupier who replaces a fossil
    boiler, without income bonus). New radiators are sized for the house with
    all chosen envelope measures done.

    Returns
    -------
    (list of Measure, dict)
        The dict gives name -> notes for display: thickness of the added
        insulation in m ("d"), new U-value ("U"), subsidy in EUR ("subsidy"), full
        cost ("cost") and the rooms with new radiators ("rooms", with factor).
    """
    env = _envelope(building)
    out, notes = [], {}
    for sp in specs:
        if not sp.get("on", True):
            continue
        key, name = sp["key"], sp.get("label") or sp["key"]
        cost = float(sp.get("cost") or 0.0)
        if cost < 0:
            raise ValueError("Kosten dürfen nicht negativ sein.")
        m, note = Measure(name), {}
        if key == "fenster":
            m.constructions = {k: _new_window(c, sp.get("glazing", "dreifach"))
                               for k, (c, _, g) in env.items() if g == "fenster"}
        elif key in ("wand", "tuer") or key.startswith("bauteil:"):
            names = [k for k, v in env.items() if v[2] == key and not v[0].protected] if key in ("wand", "tuer") else [key[8:]]
            if not all(n in env for n in names):
                raise ValueError(f"Das Haus hat kein Bauteil {key[8:]!r}.")
            m.constructions = {k: insulate(env[k][0], float(sp["U_new"])) for k in names}
            old = sum(len(env[k][0].assembly.layers) for k in names if env[k][0].assembly)
            if old:
                note["d"] = max((c.assembly.thickness - env[k][0].assembly.thickness
                                 for k, c in m.constructions.items() if c.assembly), default=0.0)
        elif key == "dichtheit":
            m.changes = {"n50": float(sp["n50_new"])}
        elif key == "waermepumpe":
            m.heating = "waermepumpe"
        elif key != "heizkoerper":
            raise ValueError(f"Unbekannte Maßnahme {key!r}.")
        if m.constructions:
            areas = {k: env[k][1] for k in m.constructions}
            note["U"] = sum(c.U*areas[k] for k, c in m.constructions.items())/sum(areas.values())
        grant = 0.0
        if subsidy:
            grant = kfw458_subsidy(cost) if key == "waermepumpe" else beg_em_subsidy(cost, isfp)
        m.cost = cost - grant
        note.update(cost=cost, subsidy=grant, key=key)
        out.append(m)
        notes[name] = note
    if len({m.name for m in out}) < len(out):
        raise ValueError("Zwei Maßnahmen haben denselben Namen.")
    rad = next((sp for sp in specs if sp["key"] == "heizkoerper" and sp.get("on", True)), None)
    if rad:
        done = building
        for m in out:
            if m.constructions or m.changes:
                done = done.with_constructions(m.constructions, **m.changes)
        f = _radiator_factors(done, default_radiators(building), float(rad.get("theta_v", 50.0)))
        name = rad.get("label") or "heizkoerper"
        next(m for m in out if m.name == name).radiators = f
        notes[name]["rooms"] = {k: _r(v, 2) for k, v in f.items()}
    return out, notes


def make_planner(building, specs, climate="mittel", heating="gas", gas=GAS_PRICE, electricity=HP_ELECTRICITY_PRICE,
                 subsidy=False, isfp=False):
    """A `renovation.Planner` and the notes of `make_measures`.

    `gas` and `electricity` are today's prices in EUR/kWh, gas per kWh of net calorific value. The CO2 price of
    2026 contained in the gas price is taken out, because
    `renovation.Planner.cost_over_time` adds that of every year.
    """
    measures, notes = make_measures(building, specs, subsidy, isfp)
    prices = Prices(gas=gas - co2_surcharge("gas", 2026), strom=electricity, strom_wp=electricity)
    return Planner(building, _year(climate), measures, heating=heating, prices=prices), notes


def _state(s, gas_surcharge):
    return {"name": s.name, "phi_HL": _r(s.phi_HL, 0), "Q_h": _r(s.Q_h, 0), "theta_v": _r(s.theta_supply),
            "spf": None if np.isnan(s.spf) else _r(s.spf, 2), "final": _r(s.final_energy, 0),
            "final_specific": _r(s.final_specific), "class": s.efficiency_class, "co2": _r(s.co2/1000, 2),
            "cost": _r(s.energy_cost + (s.final_energy*gas_surcharge if s.carrier == "gas" else 0.0), 0)}


def plan_result(planner, order, notes, years_between=2, horizon=20, scenario="mittel"):
    """The steps of one order of measures with their yearly and cumulative numbers.

    Returns
    -------
    dict
        steps (existing state first: phi_HL in W, Q_h in kWh/a, theta_v in degC,
        spf, final in kWh/a, final_specific, class, co2 in t/a, cost in EUR/a at
        today's prices, and rooms: heat load in W and supply temperature in degC
        per room), years, cumulative cost and CO2 of the plan and of the
        unchanged house, and notes.
    """
    from .renovation import supply_by_room
    sur = co2_surcharge("gas", 2026)
    steps = []
    for k, s in enumerate(planner.plan(order)):
        d = _state(s, sur)
        b, rad, _ = planner.state_building(order[:k])
        tv = supply_by_room(b, rad)
        d["rooms"] = [{"name": r.name, "phi": _r(r.phi_HL, 0), "theta_v": _r(tv[r.name]) if r.name in tv else None}
                      for r in heat_load(b).rooms]
        d["measure"] = order[k - 1] if k else "Bestand"
        steps.append(d)
    years, cost, co2 = planner.cost_over_time(order, years_between, horizon, scenario)
    _, cost0, co20 = planner.cost_over_time([], years_between, horizon, scenario)
    return {"steps": steps, "years": [int(y) for y in years], "cost": _r(cost, 0), "co2": _r(co2, 2),
            "cost0": _r(cost0, 0), "co20": _r(co20, 2), "order": list(order), "notes": notes}


def order_result(planner, years_between=2, horizon=20, scenario="mittel"):
    """Best and worst order of the measures by the cumulative cost, and the range."""
    rows = planner.compare_orders(None, years_between, horizon, scenario)
    pick = lambda r: {"order": list(r[0]), "cost": _r(r[1], 0), "co2": _r(r[2])}
    return {"n": len(rows), "best": [pick(r) for r in rows[:3]], "worst": pick(rows[-1])}


# --- summer ------------------------------------------------------------------------------------
def summer(building, climate="mittel", shading="aussen_jalousie", night_ventilation=2.0):
    """Overheating of every room with and without shading and night ventilation.

    Four hourly simulations: as it is, with a movable solar protection
    (`windows.SHADING`, active above 200 W/m^2 on the window), with windows open
    at night (23 to 6 h, `night_ventilation` in 1/h) and with both. Degree-hours
    above the limit of the summer climate region (DIN 4108-2: 25/26/27 degC);
    the set points and gains are those of the library's yearly simulation, so
    the comparison with 1200 K h/a is an indication, not the proof of the norm.

    Returns
    -------
    dict
        region, theta_limit, limit (K h/a), cases (label, Kh by room), rooms, worst (room),
        and week: the hottest seven days with the hour of the year of its start,
        theta_e and the operative temperature of the worst room in the first and
        the last case.
    """
    from .windows import SHADING
    if not night_ventilation >= 0:
        raise ValueError("Der Luftwechsel darf nicht negativ sein.")
    c = _year(climate)
    region = STANDARD_YEARS[climate]["region"]
    model = BuildingModel(building)
    F = SHADING[shading]
    runs = [("wie es ist", {}), ("Sonnenschutz", {"shading": F}),
            ("Nachtlüftung", {"night_ventilation": night_ventilation}),
            ("beides", {"shading": F, "night_ventilation": night_ventilation})]
    res = [simulate(model, c, **kw) for _, kw in runs]
    heated = [i for i, r in enumerate(model.rooms) if r.heated]
    Kh = [r.overheating(region) for r in res]
    worst = max(heated, key=lambda i: Kh[0][i])
    te = np.asarray(c.theta_e)[:8760]
    start = 24*int(np.argmax(np.convolve(te.reshape(365, 24).mean(axis=1), np.ones(7), "valid")))
    week = slice(start, start + 168)
    return {"region": region, "theta_limit": THETA_SUMMER[region], "limit": OVERHEATING_LIMIT["wohnen"],
            "F_c": F, "rooms": [model.rooms[i].name for i in heated], "worst": model.rooms[worst].name,
            "cases": [{"label": lab, "Kh": _r([k[i] for i in heated], 0)} for (lab, _), k in zip(runs, Kh, strict=True)],
            "week": {"start": start, "theta_e": _r(te[week]), "before": _r(res[0].theta_op[week, worst]),
                     "after": _r(res[3].theta_op[week, worst])}}


# --- thermal bridges ---------------------------------------------------------------------------
def _raster(result, view, n=72):
    """Temperatures on a regular grid (rows from the top; None outside the body) and the outlines."""
    f = result.field_mould
    x0, y0, x1, y1 = view
    m = max(x1 - x0, y1 - y0)
    nx, ny = max(int(round(n*(x1 - x0)/m)), 2), max(int(round(n*(y1 - y0)/m)), 2)
    xs = x0 + (np.arange(nx) + 0.5)*(x1 - x0)/nx
    ys = y1 - (np.arange(ny) + 0.5)*(y1 - y0)/ny
    nodes = f.mesh.nodes
    ux, uy = np.unique(np.round(nodes[:, 0], 9)), np.unique(np.round(nodes[:, 1], 9))
    grid = np.full((len(ux), len(uy)), np.nan)
    grid[np.searchsorted(ux, np.round(nodes[:, 0], 9)), np.searchsorted(uy, np.round(nodes[:, 1], 9))] = f.theta
    i = np.clip(np.searchsorted(ux, xs) - 1, 0, len(ux) - 2)
    j = np.clip(np.searchsorted(uy, ys) - 1, 0, len(uy) - 2)
    s = ((xs - ux[i])/(ux[i + 1] - ux[i]))[:, None]
    t = ((ys - uy[j])/(uy[j + 1] - uy[j]))[None, :]
    T = ((1 - s)*(1 - t)*grid[np.ix_(i, j)] + s*(1 - t)*grid[np.ix_(i + 1, j)]
         + (1 - s)*t*grid[np.ix_(i, j + 1)] + s*t*grid[np.ix_(i + 1, j + 1)])
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    inside = np.zeros_like(T, dtype=bool)
    for r in f.geometry.rects:
        inside |= r.contains(X, Y)
    rows = [[_r(T[a, b], 2) if inside[a, b] and np.isfinite(T[a, b]) else None for a in range(nx)]
            for b in range(ny)]
    rects = []
    for r in f.geometry.rects:
        q = (max(r.x0, x0), max(r.y0, y0), min(r.x1, x1), min(r.y1, y1))
        if q[2] - q[0] > 1e-6 and q[3] - q[1] > 1e-6:
            rects.append({"name": r.name, "rect": _r(q, 4)})
    return {"theta": rows, "view": _r(view, 4), "rects": rects}


def _coldest(result):
    """The point (x, y) of the inner surface where theta_si_min occurs (not the window itself)."""
    f = result.field_mould
    warm = max(b.theta for b in f.geometry.boundaries if b.R > 0)
    n = np.unique(np.concatenate([f.edges[b.name].ravel() for b in f.geometry.boundaries if b.R > 0 and b.theta == warm]))
    return _r(f.mesh.nodes[n[np.argmin(np.abs(f.theta[n] - result.theta_si_min))]], 4)


def _inner_surface(result, view, step=0.01):
    """Temperatures along the inner surfaces in the view, without the glass (no mould criterion there).

    One entry per straight piece: start and end (m), room (unit vector into the room)
    and theta at evenly spaced points from start to end.
    """
    f = result.field_mould
    warm = max(b.theta for b in f.geometry.boundaries if b.R > 0)
    x0, y0, x1, y1 = view
    out = []
    for b in f.geometry.boundaries:
        if b.R == 0 or b.theta != warm or b.name in ("in_frame2", "in_glass"):
            continue
        a, e = np.array(b.start, dtype=float), np.array(b.end, dtype=float)
        s, theta = f.surface_temperatures(b.name)
        u = (e - a)/np.linalg.norm(e - a)
        p, q = np.clip(a, (x0, y0), (x1, y1)), np.clip(e, (x0, y0), (x1, y1))
        length = np.linalg.norm(q - p)
        if length < 1e-6:
            continue
        n = np.array([-u[1], u[0]])
        if any(r.contains(*((p + q)/2 + 1e-4*n)) for r in f.geometry.rects):
            n = -n
        at = np.linspace(0, length, max(int(np.ceil(length/step)), 2) + 1) + (p - a) @ u
        out.append({"start": _r(p, 4), "end": _r(q, 4), "room": _r(n, 0), "theta": _r(np.interp(at, s, theta), 2)})
    return out


def cold_corners(building, wall=None, balcony=False):
    """Mould risk at the junctions of an outside wall.

    Steady 2D heat conduction (`homesweethome.details`) at 20 degC inside and -5 degC
    outside with R_si = 0.25 m^2 K/W: lowest surface temperature and f_Rsi, which
    DIN 4108-2 wants to be at least 0.70 (12.6 degC).

    Parameters
    ----------
    building : Building
    wall : str, optional
        Construction name; default the outside wall with the largest area.
    balcony : bool
        Include a concrete slab running through to a balcony.

    Returns
    -------
    dict
        wall, label, U, walls (the walls to choose from), theta_wall (surface temperature
        of the undisturbed wall, degC), theta_mould and theta_dew (surface temperatures
        with 80 % and 100 % humidity at 50 % in the room, degC) and details: name,
        theta_si (degC), f_rsi, psi (W/(m K), external dimensions), ok, rh_max (highest
        room humidity without mould at -5 degC, fraction), advice and field: temperatures
        on a grid, view and outlines, coldest (point of the inner surface), surface
        (temperatures along the inner surfaces, see `_inner_surface`), air (the regions of air with "side" innen or außen) and tags (text, x, y, and vertical where
        the text runs upwards); lengths in m, x and y as in `homesweethome.details`.
    """
    from . import details as dt
    from .moisture import dew_point_from_rh, max_room_humidity, mould_surface_temperature
    env = _envelope(building)
    walls = {k: v for k, v in env.items() if v[2] == "wand" and v[0].assembly is not None
             and v[0].assembly.homogeneous}
    if not walls:
        raise ValueError("Für diese Prüfung braucht eine Außenwand einen Aufbau aus durchgehenden Schichten. "
                         "Legen Sie ihn in der Aufbau-Werkstatt oder in der Gebäudedatei an.")
    if wall is None or wall not in walls:
        wall = max(walls, key=lambda k: walls[k][1])
    a = walls[wall][0].assembly
    win = [v for v in env.values() if v[2] == "fenster"]
    c = max(win, key=lambda v: v[1])[0] if win else None
    Uf, Ug = (1.3, 0.7) if c is None else (c.window.frame.U_f, c.window.glazing.U_g) if c.window else (c.U, c.U)
    # blocks of equivalent conductivity need U < 1/(R_si + R_se)
    Uf, Ug = min(Uf, 5.5), min(Ug, 5.5)
    D = a.thickness
    e = 0.45
    p = 0.14        # strip of air shown beside a wall
    warm, cold = "innen, 20 °C", "außen, −5 °C"

    def air(side, *rect):
        return {"side": side, "rect": _r(rect, 4)}

    def tag(text, x, y, vertical=False):
        return {"text": text, "x": _r(x, 4), "y": _r(y, 4), "vertical": vertical}

    # name, solver, view, advice, regions of air, labels
    todo = [("Außenecke", lambda: dt.outside_corner(a, L=max(1.5, D + 1.0)), (-p, -p, D + e, D + e),
             "Möbel und Vorhänge aus der Ecke rücken. Dauerhaft hilft Dämmung, außen ganz oder innen als Streifen.",
             [air("außen", -p, -p, D + e, D + e), air("innen", D, D, D + e, D + e)],
             [tag(warm, D + e/2, D + e/2), tag(cold, (D + e - p)/2, -p/2), tag(cold, -p/2, (D + e)/2, True),
              tag("Wand", D/2, D + e/2, True), tag("Wand", D + e/2, D/2)]),
            ("Fensterlaibung", lambda: dt.window_reveal(a, U_f=Uf, U_g=Ug), (-p, -e, D + p, 0.35),
             "Beim Fenstertausch die Laibung mitdämmen, zwei bis drei Zentimeter reichen oft.",
             [air("innen", -p, -e, D/2, 0.35), air("außen", D/2, -e, D + p, 0.35)],
             [tag(warm, -p/2, -e/2, True), tag(cold, D + p/2, 0.0, True), tag("Wand", D/2, -e/2)]),
            ("Geschossdecke (Beton)", lambda: dt.slab_edge(a), (-e, -e, D + p, e),
             "Ein Dämmstreifen vor der Deckenstirn oder Außendämmung über die Decke hinweg.",
             [air("innen", -e, -e, 0, e), air("außen", D, -e, D + p, e)],
             [tag(warm, -e/2, 0.27), tag(warm, -e/2, -0.27), tag(cold, D + p/2, 0.0, True),
              tag("Decke", -e/2, 0.0), tag("Wand", D/2, 0.27)])]
    if balcony:
        todo.append(("Durchlaufende Balkonplatte", lambda: dt.balcony_slab(a), (-e, -e, D + e, e),
                     "Balkonplatte einpacken oder abtrennen und davorstellen.",
                     [air("innen", -e, -e, 0, e), air("außen", D, -e, D + e, e)],
                     [tag(warm, -e/2, 0.27), tag(warm, -e/2, -0.27), tag(cold, D + e/2, 0.27),
                      tag(cold, D + e/2, -0.27), tag("Decke", -e/2, 0.0), tag("Balkon", D + e/2, 0.0),
                      tag("Wand", D/2, 0.27)]))
    out = []
    for name, f, view, advice, regions, tags in todo:
        r = f()
        if name == "Fensterlaibung":
            for q in r.field_mould.geometry.rects:
                if q.name in ("Rahmen", "Verglasung"):
                    # beside the slim window, on the inner side
                    tags.append(tag("Rahmen" if q.name == "Rahmen" else "Glas", q.x0 - 0.1,
                                    (q.y0 + min(q.y1, view[3]))/2))
        out.append({"name": name, "theta_si": _r(r.theta_si_min), "f_rsi": _r(r.f_rsi, 2), "psi": _r(r.psi, 2),
                    "ok": bool(r.mould_ok), "rh_max": _r(min(max_room_humidity(r.theta_si_min), 1.0), 2),
                    "advice": advice, "field": {**_raster(r, view), "coldest": _coldest(r),
                              "surface": _inner_surface(r, view), "air": regions, "tags": tags}})
    R = sum(layer.d/layer.parts[0][0].lambda_ for layer in a.layers)
    theta_wall = dt.THETA_I - (dt.THETA_I - dt.THETA_E)*dt.RSI_MOULD/(dt.RSI_MOULD + R + dt.RSE)
    return {"wall": wall, "label": _label(wall), "U": _r(a.U, 2), "theta_wall": _r(theta_wall),
            "theta_mould": _r(mould_surface_temperature()), "theta_dew": _r(dew_point_from_rh(20.0, 0.5)),
            "walls": [{"name": k, "label": _label(k)} for k in walls], "details": out}


# --- uncertainty --------------------------------------------------------------------------------
#: Relative spread (sigma of the logarithm) of a U-value by how well it is known.
KNOWLEDGE = {"geschätzt": 0.20, "Aufbau bekannt": 0.10, "gemessen": 0.05}
#: The same for the airtightness: estimated, or measured with a blower door.
KNOWLEDGE_N50 = {"geschätzt": 0.35, "Aufbau bekannt": 0.35, "gemessen": 0.05}


def heat_load_range(building, knowledge=None, n=300, seed=0):
    """Spread of the design heat load, and what better knowledge of each input brings.

    Every envelope U-value and n50 is lognormal around the value of the file, the
    thermal bridge surcharge uniform between half and one and a half times its
    value; the spreads are assumptions by state of knowledge (`KNOWLEDGE`).

    Parameters
    ----------
    building : Building
    knowledge : dict, optional
        Input (construction name or "n50") -> key of `KNOWLEDGE`; default "geschätzt".
    n : int
        Number of samples.

    Returns
    -------
    dict
        nominal, p5, p50, p95 (W), hist (edges in W, counts) and inputs, the most
        useful measurement first: name, label, value, knowledge, rank (Spearman
        correlation) and width (p95 - p5 in W once this input is measured).
    """
    from .uncertainty import fixed, heat_load_samples, lognormal, rank_correlation, sample, uniform
    knowledge = knowledge or {}
    env = {k: v[0] for k, v in _envelope(building).items()}
    level = {k: knowledge.get(k, "geschätzt") for k in [*env, "n50"]}
    dU = building.delta_U_tb
    draw = {k: lognormal(c.U, KNOWLEDGE[level[k]]) for k, c in env.items()}
    draw["n50"] = lognormal(building.n50, KNOWLEDGE_N50[level["n50"]])
    draw["delta_U_tb"] = uniform(0.5*dU, 1.5*dU) if dU else fixed(0.0)
    s = sample(draw, n, seed)
    phi = heat_load_samples(building, s)
    rank = rank_correlation(s, phi)
    q = lambda v: np.percentile(v, [5, 50, 95])
    lo, mid, hi = q(phi)
    value = {**{k: c.U for k, c in env.items()}, "n50": building.n50}
    inputs = []
    for k in value:
        sig = (KNOWLEDGE_N50 if k == "n50" else KNOWLEDGE)
        # same random numbers, spread of a measured value
        z = (s[k]/value[k])**(sig["gemessen"]/sig[level[k]])*value[k]
        a, _, b = q(heat_load_samples(building, {**s, k: z}))
        inputs.append({"name": k, "label": "Luftdichtheit n50" if k == "n50" else _label(k), "value": _r(value[k], 2),
                       "knowledge": level[k], "rank": _r(rank[k], 2), "width": _r(b - a, 0)})
    inputs.sort(key=lambda d: d["width"])
    counts, edges = np.histogram(phi, bins=20)
    return {"nominal": _r(heat_load(building).phi_HL, 0), "p5": _r(lo, 0), "p50": _r(mid, 0), "p95": _r(hi, 0),
            "hist": {"edges": _r(edges, 0), "counts": [int(c) for c in counts]}, "inputs": inputs, "n": n}


# --- consumption ---------------------------------------------------------------------------------
#: Energy content in kWh (net calorific value) of one unit of the bill.
FUEL_UNITS = {"gas_kwh": 1.0/GAS_HS_HI, "gas_m3": 10.3/GAS_HS_HI, "oel_l": 10.0}


def consumption_check(building, amount, unit="gas_kwh", climate="mittel", efficiency=0.90,
                      hot_water=True):
    """Calculated against billed energy use of a house with a boiler.

    Parameters
    ----------
    building : Building
    amount : float
        Consumption of one year, better the mean of three.
    unit : {"gas_kwh", "gas_m3", "oel_l"}
        kWh on the gas bill (gross calorific value), m^3 of gas (10.3 kWh/m^3
        gross assumed) or litres of heating oil.
    efficiency : float
        Annual efficiency of the boiler on the net calorific value.
    hot_water : bool
        The boiler also makes the hot water (12.5 kWh/(m^2 a), DIN V 4701-10).

    Returns
    -------
    dict
        measured and calculated (final energy, kWh/a, net), ratio, factor (on the
        calculated heating energy so that both agree), Q_h and Q_h_measured (kWh/a),
        curve (final energy for rooms cooler by up to 6 K) and theta_shift (K, the
        uniform change of all room temperatures that would explain the
        difference; None outside -6 ... +2 K).
    """
    amount = float(amount)
    if not amount > 0:
        raise ValueError("Bitte einen Jahresverbrauch größer als null eingeben.")
    c = _year(climate)
    model = BuildingModel(building)
    Q_w = DHW_DEMAND*building.heated_area if hot_water else 0.0
    shifts = np.array([-6.0, -4.0, -2.0, 0.0, 2.0])
    Q = np.array([simulate(model, c, theta_heat={r.name: r.theta + d for r in building.rooms}).Q_h
                  for d in shifts])
    final = (Q + Q_w)/efficiency
    measured = amount*FUEL_UNITS[unit]
    Q_m = measured*efficiency - Q_w
    if Q_m <= 0:
        raise ValueError("Der Verbrauch reicht rechnerisch nicht einmal für das Warmwasser. Stimmt die Einheit?")
    shift = float(np.interp(measured, final, shifts)) if final[0] <= measured <= final[-1] else None
    return {"measured": _r(measured, 0), "calculated": _r(final[3], 0), "ratio": _r(measured/final[3], 3),
            "factor": _r(Q_m/Q[3], 3), "Q_h": _r(Q[3], 0), "Q_h_measured": _r(Q_m, 0), "Q_w": _r(Q_w, 0),
            "curve": {"shift": _r(shifts), "final": _r(final, 0)},
            "theta_shift": None if shift is None else _r(shift)}


# --- heat pump, photovoltaics, sound -----------------------------------------------------------------
def _heat_pump_sizes(sim, phi, curve):
    """Sizes in kW around the design heat load phi (W) and their `seasonal_performance` on a heating curve."""
    from .hvac.heat_pump import HeatPump, seasonal_performance
    sizes = np.unique(np.round(np.linspace(max(0.3*phi/1000, 2.0), max(1.4*phi/1000, 5.0), 12)*2)/2)
    return sizes, [seasonal_performance(sim, HeatPump(phi_nominal=1000.0*k, min_modulation=0.3), curve) for k in sizes]


def heat_pump_size(sim, phi, theta_e):
    """Proposed heat pump of a house, the same in every tool.

    The smallest size whose back-up heater supplies at most two points more of the yearly heat than
    that of the largest. It is taken at a supply temperature of `constants.HP_SUPPLY_ADVISED`: hotter
    water is a matter of the radiators. A larger unit does not help there, because above its limit the
    heater runs whatever the size, and the rule would settle for a unit that is too small.

    Parameters
    ----------
    sim : SimulationResult
        Year of the house.
    phi : float
        Design heat load in W.
    theta_e : float
        Design outside temperature, degC.

    Returns
    -------
    float
        Heating capacity at A2/W35 in kW.
    """
    from .hvac.heating_curve import HeatingCurve
    sizes, rows = _heat_pump_sizes(sim, phi, HeatingCurve(HP_SUPPLY_ADVISED, HP_SUPPLY_ADVISED - 7.0, theta_e, 20.0))
    share = np.array([r["backup_share"] for r in rows])
    return float(sizes[np.argmax(share <= share.min() + 0.02)])


def heat_pump_check(building, radiators=None, climate="mittel", power=None, L_W=55.0, distance=6.0,
                    place="Wand", area_type="allgemeines Wohngebiet", kWp=0.0, tilt=35.0, azimuth=180.0,
                    battery=0.0, household=3500.0, price=ELECTRICITY_PRICE, feed_in=0.08):
    """Size, efficiency, electricity and sound of an air/water heat pump for a house.

    Parameters
    ----------
    building : Building
    radiators : dict, optional
        As in `renovation.supply_needed`; default those of the building.
    power : float, optional
        Heating capacity at A2/W35 in kW; default `heat_pump_size`.
    L_W, distance, place, area_type
        Sound power level in dB(A), distance to the neighbour's window in m, place of the
        unit (`constants.SOUND_DIRECTIVITY`) and kind of area (`constants.TA_LAERM`).
    kWp, tilt, azimuth, battery, household
        Photovoltaics in kWp, its orientation, battery in kWh and electricity of the
        household in kWh/a (`homesweethome.pv`).
    price, feed_in : float
        Electricity price and feed-in tariff in EUR/kWh.

    Returns
    -------
    dict
        phi_HL (W), theta_v (degC), room, power (kW), bivalence (degC or None), spf
        (heating), spf_total (with hot water), backup_share, cycling_share (of the
        heating hours), W_heat, W_dhw (kWh/a), sizes (kW, spf and backup share over the
        capacity), line (outside temperature, demand and capacity in kW), sound and pv.
    """
    from .hvac.heat_pump import HeatPump, distance_for_level, seasonal_performance, sound_pressure_level
    from .hvac.heating_curve import HeatingCurve
    from .pv import electricity_cost, household_load, pv_power, self_consumption
    c = _year(climate)
    te_d = building.location.theta_e
    phi = heat_load(building).phi_HL
    tv, room = supply_needed(building, radiators or default_radiators(building))
    sim = simulate(building, c)
    curve = HeatingCurve(tv, tv - 7.0, te_d, 20.0)

    sizes, rows = _heat_pump_sizes(sim, phi, curve)
    power = float(heat_pump_size(sim, phi, te_d) if power is None or power == "" else power)
    if not power > 0 or not float(distance) > 0:
        raise ValueError("Leistung und Abstand müssen größer als null sein.")
    hp = HeatPump(phi_nominal=1000.0*power, min_modulation=0.3)
    o = seasonal_performance(sim, hp, curve)
    te = np.asarray(c.theta_e)
    Q_w = DHW_DEMAND*building.heated_area
    w_dhw = Q_w/len(te)/hp.cop(DHW_TEMPERATURE, te)
    W_w = float(w_dhw.sum())
    x = np.arange(te_d - 3, 16.0, 1.0)
    biv = hp.bivalence_point(phi, te_d)
    heating_hours = max(int((sim.phi_heat.sum(axis=1) > 0).sum()), 1)
    day, night = TA_LAERM[area_type]
    out = {"phi_HL": _r(phi, 0), "theta_v": _r(tv), "room": room, "power": power,
           "bivalence": None if np.isnan(biv) else _r(biv), "spf": _r(o["spf"], 2),
           "spf_total": _r((o["Q"] + Q_w)/(o["W"] + W_w), 2), "backup_share": _r(o["backup_share"], 3),
           "cycling_share": _r(o["cycling_hours"]/heating_hours, 2), "W_heat": _r(o["W"], 0), "W_dhw": _r(W_w, 0),
           "sizes": {"kW": _r(sizes), "spf": _r([r["spf"] for r in rows], 2),
                     "backup": _r([r["backup_share"] for r in rows], 3)},
           "line": {"theta_e": _r(x), "demand": _r(np.maximum(phi*(15 - x)/(15 - te_d), 0)/1000, 2),
                    "capacity": _r(hp.capacity(x)/1000, 2)},
           "sound": {"level": _r(sound_pressure_level(float(L_W), float(distance), place)), "night": night,
                     "day": day, "min_distance": _r(distance_for_level(float(L_W), night, place)),
                     "area_type": area_type}}
    load = o["electricity"]/1000.0 + w_dhw + household_load(float(household), len(te))
    gen = pv_power(c, float(kWp), tilt, azimuth) if kWp else np.zeros(len(te))
    bal = self_consumption(gen, load, float(battery) if kWp else 0.0)
    month = c.month()
    sums = lambda v: _r([v[month == k].sum() for k in range(1, 13)], 0)
    out["pv"] = {"generation": _r(bal["generation"], 0), "demand": _r(bal["demand"], 0),
                 "import": _r(bal["grid_import"], 0), "export": _r(bal["grid_export"], 0),
                 "self_consumption": _r(bal["self_consumption_rate"], 3), "autarky": _r(bal["autarky"], 3),
                 "cost": _r(electricity_cost(bal, price, feed_in), 0), "cost_without": _r(bal["demand"]*price, 0),
                 "gen_month": sums(gen), "load_month": sums(load), "import_month": sums(bal["import_h"])}
    return out


# --- heat pump and hydraulic balancing ------------------------------------------------------------------
def _condensing(result, building, climate):
    """Condensing of a gas boiler on balanced circuits (`placement.HeatPumpBalance`), see `heat_pump_circuits`."""
    from .constants import BOILER_APPROACH
    from .hvac.boiler import boiler_efficiency, flue_dew_point
    from .hvac.heating_curve import HeatingCurve
    dew = flue_dew_point() - BOILER_APPROACH
    curve = HeatingCurve(result.theta_v, result.theta_r_hp, building.location.theta_e, 20.0)
    te = np.asarray(_year(climate).theta_e)
    te = te[te < curve.heating_limit]
    load, back = curve.load(te), curve.supply_return(te)[1]
    grid = np.arange(building.location.theta_e, curve.heating_limit, 0.5)
    cold = curve.supply_return(grid)[1] <= dew
    return {"dew": _r(dew), "eta": _r(float(boiler_efficiency(result.theta_r_hp, BOILER_APPROACH)), 3),
            "eta_year": _r(float(load.sum()/(load/boiler_efficiency(back, BOILER_APPROACH)).sum()), 3),
            "condensing": _r(float(load[back <= dew].sum()/load.sum()), 2),
            "theta_e": _r(float(grid[np.argmax(cold)])) if cold.any() else None}


#: Spreads (K) compared in `heat_pump_circuits`, and ratios of generator flow to circuit flow at a separator.
SPREADS = {"waermepumpe": (3, 4, 5, 6, 7, 8, 10, 12), "gas": (5, 8, 10, 12, 15, 20, 25)}
FLOW_RATIOS = (0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0)


def _pump_result(p, balance, hours):
    """A `pump_control.PumpSetting` as a dict for the page, see `heat_pump_circuits`."""
    from .constants import PUMP_PROFILE
    from .hvac.hydraulics import M3H
    from .hvac.pump_control import valve_pressure
    q = np.linspace(0.0, p.pump.Q0, 41)
    quiet = None
    if p.kind == "heizkoerper" and p.ok:
        part = min(x for x, _ in PUMP_PROFILE)
        quiet = {"share": part, "own": _r(valve_pressure(balance, p.circuits, p.head_at(part), part)/1000),
                 "constant": _r(valve_pressure(balance, p.circuits, p.head, part)/1000)}
    return {"name": p.name, "kind": p.kind, "mode": p.mode, "circuits": list(p.circuits), "ok": p.ok,
            "flow": _r(1000*p.flow, 0), "head": _r(p.head, 2),
            # the dial has steps of 0.1 m: round up
            "setting": None if p.mode == "flow" else _r(np.ceil(10*p.pump.setting - 1e-6)/10),
            "size": _r(p.pump.H0), "power": _r(p.power()), "power_low": _r(p.power(min(x for x, _ in PUMP_PROFILE))),
            "kwh": _r(p.energy(hours), 0), "valve": quiet,
            "curve": {"flow": _r(1000*q, 0), "max": _r(p.pump.head_max(q*M3H), 2),
                      "control": None if p.mode == "flow" else [_r(float(p.pump.head(x*M3H)), 2) for x in q]},
            "points": [{"share": x, "time": t, "flow": _r(1000*p.flow*(1.0 if p.mode == "flow" else x), 0),
                        "head": _r(p.head_at(x), 2), "power": _r(p.power(x))} for x, t in PUMP_PROFILE]}


def _pump_control(o, building, climate, gas, run, spread, available, pump_head, pump_power):
    """Pumps, spread, separator and the pump of today for `heat_pump_circuits`; `run` balances for a spread."""
    from .constants import PUMP_EXCESS
    from .hvac.heating_curve import HeatingCurve
    from .hvac.pump_control import PRESSURE, rooms_to_keep_open, season_factor, system_pumps, valve_pressure
    sim = simulate(building, _year(climate))
    curve = lambda tv, tr: HeatingCurve(tv, tr, building.location.theta_e, 20.0)
    te = np.asarray(sim.theta_e)
    on = te < curve(50, 40).heating_limit
    heat, te, hours = float(sim.phi_heat[on].sum()/1000), te[on], int(on.sum())
    demand = curve(50, 40).load(te)                 # weights as in `_condensing`
    pumps = system_pumps(o, gas)
    names = [c.name for c in o.building.heating.circuits]

    def season(tv, tr, ratio=None):
        return season_factor(curve(tv, tr), te, demand, gas, ratio)

    rows = []
    for s in sorted({*SPREADS["gas" if gas else "waermepumpe"], spread}):
        x = run(s)
        own = system_pumps(x, gas)
        f = season(x.theta_v, x.theta_r_hp)
        ok = all(p.ok for p in own) and x.dp_needed <= available
        rows.append({"spread": _r(s), "theta_v": _r(x.theta_v), "theta_r": _r(x.theta_r_hp),
                     "flow": _r(1000*x.flow_line, 0), "dp_needed": _r(x.dp_needed/1000), "factor": _r(f, 3),
                     "energy": _r(heat/f, 0), "ok": bool(ok),
                     "pumps": _r(sum(p.energy(hours) for p in own), 0) if ok else None})
    mixing = None
    if o.separator:
        mixing = {"ratio": list(FLOW_RATIOS), "flow": _r(1000*o.flow_circuits, 0),
                  "open": [_r(season(o.theta_v, o.theta_r, k), 3) for k in FLOW_RATIOS],
                  "half": [_r(season(o.theta_v, o.theta_r, 2*k), 3) for k in FLOW_RATIOS]}
    direct = [c.name for c in o.building.heating.circuits if not c.mixed] or names
    need = max(o.balance.head[n] for n in direct)
    today = None
    if pump_head is not None or pump_power is not None:
        today = {"kwh": None if pump_power is None else _r(pump_power*hours/1000, 0), "head": pump_head}
    if pump_head is not None:
        first = next((p for p in pumps if set(p.circuits) & set(direct)), pumps[0])
        # the pump of a heat pump also feeds the line outside
        circuits = pump_head - (o.dp_line/PRESSURE if first.kind == "geraet" and not o.separator else 0.0)
        dial = first.head if first.mode == "flow" else first.pump.setting
        today |= {"setting": _r(dial, 2), "strong": bool(pump_head > PUMP_EXCESS*dial), "weak": bool(pump_head < 0.95*first.head)}
        if circuits > 0:
            net = o.balance.network(head=dict.fromkeys(direct, circuits)).solve()
            base = net if abs(circuits/need - 1) < 1e-9 else o.balance.network().solve()
            back, back0 = float(net.theta["R"]), float(base.theta["R"])
            today |= {"flow": _r(1000*net.flow["Erzeuger" if not o.building.heating.separator else "Vorlauf Sammler"], 0),
                      "theta_r": _r(back), "theta_r_set": _r(back0), "factor": _r(season(o.theta_v, back), 3),
                      "factor_set": _r(season(o.theta_v, back0), 3),
                      "valve": _r(valve_pressure(o.balance, direct, circuits, 0.25)/1000)}
    keep = None
    if not gas and not o.separator and o.flow_min > 0:
        rooms = rooms_to_keep_open(o.balance, o.flow_min)
        keep = None if rooms == [] else {"share": _r(o.flow_min/o.flow_circuits, 2), "rooms": rooms}
    return {"hours": hours, "heat": _r(heat, 0), "pumps": [_pump_result(p, o.balance, hours) for p in pumps],
            "spreads": rows, "separator": mixing, "today": today, "keep_open": keep}


def _circuit_rows(o):
    """The circuits of a `placement.HeatPumpBalance` with strands and rows for the page, see `heat_pump_circuits`."""
    from .hvac.placement import buoyancy
    lph = lambda q: _r(1000*q, 0)
    names = {e.name: r.floor for r in o.building.rooms for e in r.emitters}
    rows = {r.emitter.name: r for r in o.balance.rows}
    circuits = []
    for c in o.building.heating.circuits:
        strands = []
        for s in c.strands:
            taps = []
            for t in s.taps:
                r = rows[t.emitter]
                taps.append({"emitter": t.emitter, "label": r.emitter.description, "floor": names[t.emitter],
                             "phi": _r(r.phi, 0), "theta_r": _r(r.theta_r), "flow": lph(r.flow),
                             "dp_valve": _r(r.dp_valve/1000), "kv": _r(r.kv, 3), "d": _r(1000*t.d, 0),
                             "length": _r(t.length), "underfloor": bool(r.emitter.area),
                             "theta_v": _r(r.theta_v), "phi_out": _r(r.phi_out, 0), "onepipe": _r(t.onepipe, 2),
                             "buoyancy": _r(buoyancy(c.theta_v, r.theta_r, o.heights[t.emitter]), 0)})
            g = o.balance.rings.get((c.name, s.name))
            strands.append({"name": s.name, "layout": s.layout, "rows": taps, "ring": None if g is None else {
                "flow": lph(g.flow), "theta_r": _r(g.theta_r), "dp": _r(g.dp/1000), "kv": _r(g.kv, 2)}})
        circuits.append({"name": c.name, "theta_v": _r(c.theta_v), "mixed": c.mixed,
                         "head": _r(o.balance.head[c.name], 2), "flow": lph(o.balance.flow[c.name]), "strands": strands})
    return circuits


def heat_pump_circuits(building, radiators=None, climate="mittel", floor=None, power=None, spread=7.0,
                       theta_v=None, flow_min=None, head=None, line_length=None, source="waermepumpe",
                       pump_head=None, pump_power=None):
    """Supply temperature, water flows, valve settings and pump of the circuits fed by a heat pump or a gas boiler.

    The balancing is the same for both. A heat pump wants much water at a low supply temperature; a condensing
    boiler wants a cold return, stands inside (no line to an outdoor unit) and has an overflow valve instead
    of a least flow, but its pump passes only so much water (`constants.BOILER_MAX_FLOW`).

    Parameters
    ----------
    building : Building
        With emitters and heating circuits in its description.
    radiators : dict, optional
        As in `renovation.supply_needed`; default those of the building.
    floor : str, optional
        Storey of the indoor unit; default the one of the file.
    power : float, optional
        Size of the generator in kW; default the proposal of `heat_pump_check`, for a boiler the heat load.
    spread : float
        Wanted spread in K.
    theta_v : float, optional
        Supply temperature in degC; default what the critical room needs.
    flow_min : float, optional
        Least flow of the generator in l/h; default from its size, none for a boiler.
    head : float, optional
        Lift of the generator's own pump in m of water; default `constants.HP_HEAD` or `constants.BOILER_HEAD`.
    line_length : float, optional
        Line between outdoor and indoor unit, one way, m (heat pump only).
    source : str
        "waermepumpe" or "gas" (condensing boiler).
    pump_head, pump_power : float, optional
        Head in m to which the pump of the radiators is set today, and its power in W.

    Returns
    -------
    dict
        phi_HL (W), power (kW), theta_v, theta_need (degC), room, floor, floor_file, spread; flows in
        l/h: flow_circuits, flow_design, flow_min, flow_line; separator (bool), separator_file (bool: the house has
        one), theta_mixed (degC behind it if the generator gives only flow_unit), flow_unit (least flow of a heat
        pump, for a boiler that at `constants.BOILER_SPREAD`), flow_max (None for a heat pump), spread_circuits (K),
        theta_r, theta_r_hp, dp_line, dp_needed, dp_available (kPa), line_length (m), line_d (mm);
        pressure (`placement.fill_pressure`), tight, loud (names of emitters), pipes (segments with too
        much friction), short (names), cold_rooms (heated rooms without emitter and their heat load); circuits (name, theta_v, mixed, head in m, flow, strands
        with ring (flow, theta_r, dp in kPa and k_v of its valve; None unless it is a one-pipe ring) and rows with emitter, floor, phi, phi_out (W it gives), onepipe (share, 0 without block), theta_v, theta_r, flow, dp_valve in kPa, kv, buoyancy in Pa, d in mm, length);
        floors (the same house with the unit in every storey: head of the circuits without mixer in m,
        dp_needed in kPa, highest friction R in Pa/m and where, pre-charge, line_length and number of loud valves), levels (storey -> m) and curve (theta_v, flow, dp_needed
        over the supply temperature, and the return theta_r). source and boiler (None for a heat pump): dew
        (return below which the flue gas condenses, degC), eta (efficiency at design, H_i), eta_year and
        condensing (over the heating season, weighted with the load, with the balanced flows all winter), theta_e
        (outside temperature above which it condenses, degC; None if never).
        control (`hvac.pump_control`): hours and heat (kWh) of the heating season; pumps (name, kind, mode, circuits,
        ok, flow in l/h, head and setting in m, size: largest head in m, power and power_low in W at full and at a quarter of the flow,
        kwh, valve: highest pressure at a valve in kPa at a share of the flow with this mode and with constant pressure,
        curve, points over the load profile); spreads (theta_v, theta_r, flow, dp_needed, factor: efficiency or seasonal
        performance factor, energy and pumps in kWh/a, ok: the pumps manage it, else pumps is None); separator (factor over the ratio of the
        generator's flow to that of the circuits, with all thermostats open and with half the flow; None without one); today (the pump as it is:
        kwh, head, setting it should have, strong, weak, flow, theta_r and factor at the generator, the same balanced (_set), valve in kPa; None if
        nothing is given); keep_open (heat pump without separator: least share of the flow, emitters without thermostat).
    """
    from .constants import BOILER_HEAD, BOILER_MAX_FLOW, BOILER_SPREAD, CP_WATER, HP_HEAD, RHO_WATER
    from .hvac.hydraulics import G, separator_mixing
    from .hvac.system import circuit_problems, rooms_without_emitter
    from .hvac.placement import floor_levels, generator_floor, heat_pump_balance, segments
    if source not in ("waermepumpe", "gas"):
        raise ValueError(f"Unbekannter Wärmeerzeuger {source!r}.")
    gas = source == "gas"
    if building.heating is None:
        raise ValueError("Das Haus nennt noch keine Heizkreise. Bitte oben unter „Heizkörper und Stränge eintragen“ "
                         "ausfüllen; ein Vorschlag steht dort schon.")
    issues = circuit_problems(building)
    if issues:
        raise ValueError("Die Heizkreise passen nicht zu den Räumen: " + "; ".join(issues))
    given = lambda v: None if v in (None, "") else float(v)
    power, theta_v, flow_min, head, line_length, pump_head, pump_power = map(
        given, (power, theta_v, flow_min, head, line_length, pump_head, pump_power))
    spread = float(spread)
    most = 30.0 if gas else 20.0
    if not 2.0 <= spread <= most:
        raise ValueError(f"Die Spreizung muss zwischen 2 und {most:.0f} K liegen.")
    if any(v is not None and not v > 0 for v in (power, flow_min, head, line_length, pump_head, pump_power)):
        raise ValueError("Leistung, Volumenstrom, Förderhöhe und Leitungslänge müssen größer als null sein.")
    if theta_v is not None and not theta_v >= 25.0 + spread:
        raise ValueError("Der Vorlauf ist zu niedrig für diese Spreizung.")
    hl = heat_load(building)
    kw = {"spread": spread, "radiators": radiators, "heat_load": hl, "line_length": 0.0 if gas else line_length}
    if gas:
        power = hl.phi_HL/1000 if power is None else power
        flow_min = flow_min or 0.0
        kw["flow_min"] = flow_min/1000
    need = heat_pump_balance(building, floor, **kw)
    if power is None:
        power = heat_pump_size(simulate(building, _year(climate)), hl.phi_HL, building.location.theta_e)
    kw |= {"power": power, "flow_min": None if flow_min is None else flow_min/1000}

    def run(where, tv):
        return heat_pump_balance(building, where, theta_v=tv, **kw)

    o = run(floor, theta_v)
    lph = lambda q: _r(1000*q, 0)
    circuits = _circuit_rows(o)
    floors = []
    for f in floor_levels(building):
        x = o if f == o.floor else run(f, theta_v)
        worst = max(segments(x.balance), key=lambda s: s["R"])
        lift = [x.balance.head[c.name] for c in x.building.heating.circuits if not c.mixed] or [0.0]
        floors.append({"floor": f, "head": _r(max(lift), 2), "dp_needed": _r(x.dp_needed/1000),
                       "R": _r(worst["R"], 0), "at": worst["emitter"], "line_length": _r(x.line_length),
                       "precharge": _r(x.pressure()["precharge"]), "loud": len(x.loud_valves)})
    temps = np.unique(np.round(np.linspace(need.theta_v, need.theta_v + 14.0, 8), 1))
    curve = [run(floor, float(max(t, need.theta_v))) for t in temps]
    q_unit = o.flow_min
    if gas and not q_unit:
        q_unit = 1000*power/(RHO_WATER*CP_WATER*BOILER_SPREAD)*3600
    head_unit = (BOILER_HEAD if gas else HP_HEAD) if head is None else head*RHO_WATER*G
    control = _pump_control(o, building, climate, gas, lambda s: heat_pump_balance(building, floor, **{**kw, "spread": s}),
                            spread, head_unit, pump_head, pump_power)
    return {"source": source, "boiler": _condensing(o, building, climate) if gas else None, "flow_unit": lph(q_unit),
            "flow_max": lph(next(q for p, q in BOILER_MAX_FLOW if power <= p)) if gas else None,
            "phi_HL": _r(hl.phi_HL, 0), "power": _r(power), "theta_v": _r(o.theta_v), "theta_need": _r(need.theta_v),
            "room": need.room, "floor": o.floor, "floor_file": generator_floor(building), "spread": spread,
            "flow_circuits": lph(o.flow_circuits), "flow_design": lph(o.flow_design), "flow_min": lph(o.flow_min),
            "flow_line": lph(o.flow_line), "separator": bool(o.separator),
            "separator_file": building.heating.separator, "theta_mixed": _r(separator_mixing(o.theta_v, o.theta_r, q_unit, o.flow_circuits) if o.separator else o.theta_v),
            "spread_circuits": _r(o.theta_v - o.theta_r), "theta_r": _r(o.theta_r),
            "theta_r_hp": _r(o.theta_r_hp), "dp_line": _r(o.dp_line/1000), "dp_needed": _r(o.dp_needed/1000),
            "dp_available": _r(head_unit/1000), "control": control,
            "line_length": _r(o.line_length), "line_d": _r(1000*o.line_d, 0),
            "pressure": {k: v if isinstance(v, bool) else _r(v) for k, v in o.pressure().items()},
            "tight": o.tight_valves, "loud": o.loud_valves, "short": [r.emitter.name for r in o.balance.rows if r.short],
            "cold_rooms": [{"room": r.name, "phi": _r(r.phi_HL, 0)} for r in hl.rooms
                           if r.name in rooms_without_emitter(building)],
            "pipes": [{"emitter": s["emitter"], "d": _r(1000*s["d"], 0), "R": _r(s["R"], 0), "flow": lph(s["flow"])}
                      for s in o.narrow_pipes],
            "circuits": circuits, "floors": floors, "levels": {k: _r(v) for k, v in floor_levels(building).items()},
            "curve": {"theta_v": _r(temps), "flow": [lph(x.flow_circuits) for x in curve],
                      "theta_r": [_r(x.theta_r) for x in curve],
                      "dp_needed": [_r(x.dp_needed/1000) for x in curve]}}


def heating_schematic(building, radiators=None, floor=None, spread=7.0, theta_v=None, flow_min=None,
                      source="waermepumpe"):
    """The hydraulic schematic of a house as SVG: pumps, mixers, valves and pipes coloured by water temperature.

    Drawn with `hvac.schematic.draw_network` for the balanced circuits on the coldest day, one line per strand.
    Give the values that `heat_pump_circuits` returned to draw the state it calculated. A separator is
    drawn only if the house has one.

    Parameters
    ----------
    building : Building
        With emitters and heating circuits in its description.
    radiators, floor, spread, theta_v, source
        As in `heat_pump_circuits`.
    flow_min : float, optional
        Least flow of the generator in l/h.

    Returns
    -------
    dict
        svg (text of the drawing, A4 landscape within its margins or higher) and theta_min, theta_max (range of the
        colours, degC).
    """
    import io
    import re

    import matplotlib
    from matplotlib.backends.backend_svg import FigureCanvasSVG
    from matplotlib.figure import Figure

    from .hvac.placement import heat_pump_balance
    from .hvac.schematic import draw_network
    o = heat_pump_balance(building, floor, spread=float(spread), theta_v=theta_v, radiators=radiators,
                          flow_min=None if flow_min is None else flow_min/1000, line_length=0.0)
    net, layout = o.balance.network(source="Kessel" if source == "gas" else "WP"), o.balance.layout()
    x, y = np.array(list(layout["nodes"].values()) + [p for path in layout["paths"].values() for p in path]).T
    width = 10.4                                              # inches: A4 landscape without its margins
    fig = Figure(figsize=(width, max(2.2, 1.0 + (width - 1.0)*(np.ptp(y) + 2.0)/(np.ptp(x) + 4.0))))
    FigureCanvasSVG(fig)
    ax = fig.add_axes((0.0, 0.0, 0.92, 1.0))
    # room for the longest name between two emitters 3.5 apart, in points
    room, longest = 72*0.92*width*3.0/(np.ptp(x) + 4.0), max(len(r.emitter.name) for r in o.balance.rows)
    sm = draw_network(ax, net, layout, net.solve(), fontsize=min(7.0, max(5.0, room/(0.55*longest))))
    cax = fig.add_axes((0.94, 0.15, 0.012, 0.7))
    fig.colorbar(sm, cax=cax).ax.tick_params(labelsize=7)
    cax.set_title("°C", fontsize=7)
    for t in ax.texts:                                        # decimal comma
        t.set_text(re.sub(r"(\d)\.(\d)", r"\1,\2", t.get_text()))
    out = io.StringIO()
    with matplotlib.rc_context({"svg.fonttype": "path"}):     # looks the same without the font
        fig.savefig(out, format="svg", metadata={"Date": None})
    return {"svg": out.getvalue(), "theta_min": _r(sm.norm.vmin), "theta_max": _r(sm.norm.vmax)}


# --- ventilation ----------------------------------------------------------------------------------------
def _corner_factor(building):
    """Temperature factor of the outside corner of the largest layered wall, 0.70 without one."""
    from .details import outside_corner
    walls = [v for v in _envelope(building).values() if v[2] == "wand" and v[0].assembly is not None and v[0].assembly.homogeneous]
    if not walls:
        return 0.70
    a = max(walls, key=lambda v: v[1])[0].assembly
    return outside_corner(a, L=max(1.5, a.thickness + 1.0), h=0.02).f_rsi


def ventilation_check(building, persons=3, moisture=None, n50=None, climate="mittel", recovery=0.8,
                      f_rsi=None, wind="schwach", insulation=None, reason="fenster"):
    """Does the leakage still protect the house from moisture, and what does air cost?

    Parameters
    ----------
    building : Building
    persons : float
    moisture : float, optional
        Moisture released per day in kg; default 2 kg per person.
    n50 : float, optional
        Airtightness in 1/h, e.g. after new windows; default the building's.
    recovery : float
        Heat recovery efficiency of a ventilation system.
    f_rsi : float, optional
        Temperature factor of the coldest corner; default that of the outside corner
        of the largest layered wall, else 0.70.
    wind : {"schwach", "stark"}
        Wind at the place, for the infiltration of the ventilation concept.
    insulation : {"hoch", "gering"}, optional
        Thermal protection; "hoch" is WSchV 1995 or better. Default: "hoch" if the mean U-value of the envelope is below 0.5 W/(m^2 K).
    reason : {"fenster", "dach", "neubau", "nichts"}
        What is done to the house, see `ventilation_concept.ventilation_concept`.

    Returns
    -------
    dict
        concept (`ventilation_concept.ventilation_concept` with the stages of the fans, rounded), flows (m^3/h by DIN 1946-6: FL, RL, NL, IL),
        infiltration (m^3/h, by the ventilation concept), needed (bool: measure needed), n50, f_rsi, moisture (kg/d), months (theta_e, rh_limit: highest
        humidity without mould, and the indoor humidity at 20 degC for infiltration
        only, reduced and nominal ventilation; fractions, at most 1), co2 (ppm with everyone
        at home at reduced and nominal ventilation), and heat (kWh/a): without a system, where joints and
        windows together bring the nominal air flow or the joints alone bring more; with heat recovery, where the air through the
        joints bypasses the unit (joints: its share) and the fans need electricity (fan).
    """
    from . import ventilation as vt
    from .moisture import absolute_humidity, max_room_humidity
    from .ventilation_concept import stages, ventilation_concept
    persons = float(persons)
    n50 = building.n50 if n50 in (None, "") else float(n50)
    moisture = 2.0*persons if moisture in (None, "") else float(moisture)
    if not persons > 0 or n50 < 0 or moisture < 0:
        raise ValueError("Personenzahl, Feuchte und n50 müssen positiv sein.")
    c = _year(climate)
    env = _envelope(building)
    V = building.heated_volume
    f_rsi = _corner_factor(building) if f_rsi is None else f_rsi
    area = sum(v[1] for v in env.values())
    well = sum(v[0].U*v[1] for v in env.values())/area < 0.5
    concept = ventilation_concept(building, persons, n50, wind, insulation or ("hoch" if well else "gering"), reason)
    flows, q_inf = concept["flows"], concept["infiltration"]
    q_year = vt.infiltration_flow(n50, V)            # mean over the year for the heat, the concept has the flow of design
    te = c.monthly_mean()
    c_e = 1000.0*c.monthly_mean(absolute_humidity(np.asarray(c.theta_e), np.asarray(c.phi_e)))
    sat = 1000.0*float(absolute_humidity(20.0, 1.0))
    G = 1000.0*moisture/24.0
    rh = lambda flow: _r(np.minimum(vt.steady_humidity(G, max(flow, 1.0), c_e)/sat, 1.0), 3)
    limit = np.minimum(max_room_humidity(te + f_rsi*(20.0 - te)), 1.0)
    G_t = float(np.maximum(20.0 - np.asarray(c.theta_e), 0.0)[np.repeat(c.daily_mean_temperature() < 15.0, 24)].sum())
    return {"flows": {k: _r(v, 0) for k, v in flows.items()}, "infiltration": _r(q_inf, 0),
            "concept": concept | {"stages": {k: _r(v, 0) for k, v in stages(concept["total"]).items()},
                                  "flows": {k: _r(v, 1) for k, v in flows.items()},
                                  "rooms": concept["rooms"] and [x | {"supply": _r(x["supply"], 0), "exhaust": _r(x["exhaust"], 0)} for x in concept["rooms"]]}
            | {k: _r(concept[k], 1) for k in ("infiltration", "missing", "inlets", "n50_enough", "area", "volume", "total")},
            "needed": concept["needed"], "n50": n50, "f_rsi": _r(f_rsi, 2), "moisture": moisture,
            "well_insulated": bool(well),
            "months": {"theta_e": _r(te), "rh_limit": _r(limit, 3), "infiltration": rh(q_inf),
                       "RL": rh(flows["RL"]), "NL": rh(flows["NL"])},
            "co2": {"RL": _r(vt.co2_concentration(persons, flows["RL"]), 0),
                    "NL": _r(vt.co2_concentration(persons, flows["NL"]), 0), "guide": CO2_GUIDE["unbedenklich"]},
            "heat": {"without": _r(vt.heat_loss(max(flows["NL"], q_year), G_t), 0), "recovery": recovery,
                     "with": _r(vt.heat_loss(flows["NL"], G_t, recovery) + vt.heat_loss(q_year, G_t), 0),
                     "joints": _r(vt.heat_loss(q_year, G_t), 0),
                     "fan": _r(vt.fan_energy(flows["NL"]), 0)}}


# --- small levers ----------------------------------------------------------------------------------
#: Rough costs in EUR of the small levers (material and a little help, own work
#: assumed): per m^2 for the top ceiling and the cellar ceiling, per m of pipe,
#: per piece otherwise.
LEVER_COSTS = {"pumpe": 1000.0, "decke": 30.0, "kellerdecke": 35.0, "rohr": 4.0, "zeitschaltuhr": 60.0,
               "duschkopf": 30.0, "bodentreppe": 80.0}


def small_levers(building, climate="mittel", heating="gas", persons=3, cellar_pipes=0.0, circulation=0.0,
                 gas=GAS_PRICE, electricity=ELECTRICITY_PRICE, years=15, rate=0.03, renovated=None):
    """The small levers of "Kleiner Aufwand, guter Hebel" for one house, ranked.

    Every lever is compared alone with the house as it is (or after the
    measures `renovated` of `make_measures`). Levers of the operation and
    the envelope run through the hourly simulation of `renovation.Planner`;
    hot water and pipe losses are counted directly and converted to final
    energy with the efficiency (boiler) or seasonal performance factor (heat
    pump) of the house.

    Parameters
    ----------
    building : Building
    climate : str
        Key of `climate.STANDARD_YEARS`.
    heating : str
        "gas" or "waermepumpe".
    persons : float
        Persons who shower (5 minutes a day each).
    cellar_pipes : float
        Length in m of bare heating pipes (supply and return) in an unheated
        cellar, 0 if there are none.
    circulation : float
        Length in m of a bare hot water circulation pipe that runs day and
        night, 0 if there is none.
    gas, electricity : float
        Prices in EUR/kWh, gas per kWh of net calorific value.
    years, rate : float
        Life and interest rate for the cost of a saved kWh
        (`economics.cost_of_saved_energy`).

    Returns
    -------
    dict
        levers: list sorted by the cost of a saved kWh, each with label,
        cost (EUR), final (kWh/a final energy saved), euro (EUR/a), co2 (kg/a),
        ct (cent per saved kWh), payback (years, None if never) and note;
        state (final energy, cost and CO2 of the house as it is); together
        (all levers at once, the simulated ones together).
    """
    from .airtightness import leak_heat_loss
    from .dhw import pipe_loss
    from .economics import cost_of_saved_energy
    if heating not in ("gas", "waermepumpe"):
        raise ValueError("Heizung muss gas oder waermepumpe sein.")
    persons, cellar_pipes, circulation = float(persons), float(cellar_pipes or 0), float(circulation or 0)
    if persons < 0 or cellar_pipes < 0 or circulation < 0:
        raise ValueError("Personen und Rohrlängen dürfen nicht negativ sein.")
    if renovated:
        planner0, _ = make_planner(building, renovated, climate)
        building, _, _ = planner0.state_building(list(planner0.measures))
    env = _envelope(building)
    to = {}
    for _, e in building.envelope():
        to.setdefault(_key(e.construction), set()).add(e.to)
    rows, measures = [], []

    def lever(label, cost, note, **kw):
        measures.append(Measure(label, cost=cost, **kw))
        rows.append({"label": label, "cost": cost, "note": note})

    lever("1 Grad weniger in allen Räumen", 0.0, "Thermostat einen Punkt zurück, Pullover an.", theta_shift=-1.0)
    lever("Nachtabsenkung 4 K von 22 bis 6 Uhr", 0.0, "Am meisten bringt sie in schlecht gedämmten Häusern." + (
          " Eine Wärmepumpe braucht morgens zum Aufheizen mehr Vorlauf, das ist hier nicht gerechnet. "
          "Das Werkzeug „Auskühlen und Aufheizen“ zeigt, was übrig bleibt." if heating == "waermepumpe" else ""),
          simulation={"setback": (4.0, (22, 6))})
    from .windows import shutter_delta_R
    lever("Rollläden nachts schließen", 0.0, "Wo Rollläden da sind. Tagsüber im Winter offen lassen: Die Sonne heizt mit.",
          simulation={"shutters": shutter_delta_R(0.10, 3)})
    if heating == "gas":
        lever("Hocheffizienzpumpe und hydraulischer Abgleich", LEVER_COSTS["pumpe"],
              "Alte ungeregelte Pumpe gegen geregelte, dabei die Ventile einstellen.", electricity=-450.0)
    attic = None
    for name, (c, A, g) in env.items():
        if g == "dach" and to.get(name) == {"unheated"} and c.U > 0.4:
            lever(f"{_label(name)} selbst dämmen", round(A*LEVER_COSTS["decke"], -1),
                  f"{_r(A, 0):g} m² begehbar dämmen, Ziel U {TARGET_U['dach']:.2f}".replace(".", ",") + ".",
                  constructions={name: insulate(c, TARGET_U["dach"])})
            attic = attic or name
        if g == "boden" and to.get(name) == {"unheated"} and c.U > 0.6:
            lever(f"{_label(name)} von unten dämmen", round(A*LEVER_COSTS["kellerdecke"], -1),
                  f"{_r(A, 0):g} m² Platten unter die Decke kleben, Ziel U 0,30.",
                  constructions={name: insulate(c, 0.30)})
    year = _year(climate)
    planner = Planner(building, year, measures, heating=heating,
                      prices=Prices(gas=gas, strom=electricity, strom_wp=electricity))
    s0 = planner.evaluate(())
    for row in rows:
        s = planner.evaluate([row["label"]])
        row.update(final=s0.final_energy - s.final_energy, euro=s0.energy_cost - s.energy_cost, co2=s0.co2 - s.co2)
    together = planner.evaluate([m.name for m in measures])
    # levers outside the simulation: heat saved -> final energy of the house
    eff = planner.boiler_efficiency if heating == "gas" else s0.spf
    carrier = "gas" if heating == "gas" else "strom"
    price = gas if heating == "gas" else electricity
    direct = []

    def heat_lever(label, cost, heat, note):
        f = heat/eff
        direct.append({"label": label, "cost": cost, "note": note, "final": f, "euro": f*price,
                       "co2": f*CO2_FACTOR[carrier]})

    if persons:
        heat = persons*5*365*(9.0 - 6.0)*WATER_HEAT_CAPACITY*(40.0 - 10.0)/1000.0
        heat_lever("Sparduschkopf 6 statt 9 l/min", LEVER_COSTS["duschkopf"]*max(1, round(persons/3)), heat,
                   f"{persons:g} Personen, je 5 Minuten am Tag bei 40 °C.")
    if circulation:
        bare = float(pipe_loss(0.022, 0.0, 55.0, 15.0))*circulation*8760/1000
        good = float(pipe_loss(0.022, 0.02, 55.0, 15.0))*circulation*4*365/1000
        heat_lever("Zirkulation dämmen, Zeitschaltuhr 4 h am Tag", LEVER_COSTS["zeitschaltuhr"]
                   + circulation*LEVER_COSTS["rohr"], bare - good,
                   f"{circulation:g} m Rohr 22 mm im Keller bei 15 °C. Speicher weiter auf 60 °C.")
    if cellar_pipes:
        hours = float(np.sum(year.daily_mean_temperature() < 15.0))*24
        loss = lambda d: float(pipe_loss(0.022, d, 45.0, 12.0))*cellar_pipes*hours/1000
        heat_lever("Heizungsrohre im Keller dämmen", cellar_pipes*LEVER_COSTS["rohr"], loss(0.0) - loss(0.02),
                   f"{cellar_pipes:g} m Rohr 22 mm, im Mittel 45 °C, Keller 12 °C. Pflicht nach GModG.")
    if attic:
        floors = {}
        for r in building.rooms:
            if r.heated:
                floors[r.floor] = max(floors.get(r.floor, 0.0), r.height + 0.3)     # with the slab
        h = 0.5*sum(floors.values())                    # neutral plane at half the heated height
        r = leak_heat_loss(0.002, 3.6, 0.03, h, np.asarray(year.theta_e))
        heat_lever("Bodentreppe abdichten", LEVER_COSTS["bodentreppe"], r["heat"],
                   f"2 mm Spalt rundum, im Mittel {_r(r['flow'], 0):g} m³/h. Im Dach schlagen sich bis zu "
                   f"{_r(r['condensate'], 0):g} kg Wasser im Jahr nieder.")
    rows += direct
    for row in rows:
        row["ct"] = _r(100*cost_of_saved_energy(row["cost"], row["final"], years, rate), 1) if row["final"] > 1 else None
        row["payback"] = _r(row["cost"]/row["euro"], 1) if row["euro"] > 1 else None
        for k in ("final", "euro", "co2"):
            row[k] = _r(row[k], 0)
    rows.sort(key=lambda r: (r["ct"] is None, r["ct"] or 0.0, -r["final"]))
    tot = {k: sum(r[k] for r in direct) for k in ("final", "euro", "co2", "cost")}
    return {"levers": rows,
            "state": {"final": _r(s0.final_energy, 0), "cost": _r(s0.energy_cost, 0), "co2": _r(s0.co2, 0),
                      "heating": heating},
            "together": {"final": _r(s0.final_energy - together.final_energy + tot["final"], 0),
                         "euro": _r(s0.energy_cost - together.energy_cost + tot["euro"], 0),
                         "co2": _r(s0.co2 - together.co2 + tot["co2"], 0),
                         "cost": _r(sum(m.cost for m in measures) + tot["cost"], 0)}}


# --- interior insulation over the years ------------------------------------------------------------
def interior_run(building, wall=None, orientation=None, **kw):
    """A `homesweethome.interior_insulation.LongRun` for a wall of the building.

    Parameters
    ----------
    building : Building
    wall : str, optional
        Construction name or a key of `interior_insulation.EXAMPLES`; default
        the layered outside wall with the largest area.
    orientation : str, optional
        Default: the side of this wall that gets the most driving rain, west
        for the examples.
    **kw
        Further parameters of `LongRun`.

    Returns
    -------
    run : LongRun
        With the additional attributes label and orientation.
    """
    from . import interior_insulation as ii
    if wall in ii.EXAMPLES:
        a, label = ii.example_wall(wall), ii.EXAMPLES[wall][0]
    else:
        env = _envelope(building)
        walls = {k: v for k, v in env.items() if v[2] == "wand" and v[0].assembly is not None}
        if wall is None and walls:
            wall = max(walls, key=lambda k: walls[k][1])
        if wall not in walls:
            raise ValueError("Von dieser Außenwand sind die Schichten nicht bekannt. Wählen Sie eine Beispielwand, oder "
                             "tragen Sie den Aufbau in der Gebäudedatei ein.")
        a, label = walls[wall][0].assembly, _label(wall)
    if not orientation:
        sides = {e.orientation for _, e in building.envelope() if _key(e.construction) == wall} & set(ii.AZIMUTH)
        c = _year("mittel")
        orientation = max(sorted(sides), key=lambda s: c.driving_rain(ii.AZIMUTH[s]).sum(), default="W")
    run = ii.LongRun(a, orientation=orientation, **kw)
    run.label, run.orientation = label, orientation
    return run


def interior_result(run):
    """The numbers and curves of an interior insulation run for a page.

    Returns
    -------
    dict
        label, orientation, facade (label), driving_rain (kg/(m^2 a)), years, verdict,
        notes, limits (`PHI_SAFE`, `PHI_LIMIT`) and cases: per case U, phi and water (weekly means, for "heute" of the last
        year only), the figures of `LongRun.summary`, and profile for "heute" and "innen".
    """
    from . import interior_insulation as ii
    cases = {}
    for k in ii.CASES:
        s = run.series(k)
        if k == "heute":            # repeats itself: one year is enough
            s = {q: v[-365:] for q, v in s.items()}
        n = len(s["phi"])//7
        week = {q: s[q][:7*n].reshape(n, 7).mean(axis=1) for q in ("phi", "water")}
        cases[k] = {"U": _r(run.walls[k].U, 2), "phi": _r(week["phi"], 4), "water": _r(week["water"], 2), **run.summary(k)}
        if k != "trocken":
            p = run.profile(k)
            cases[k]["profile"] = {**p, "x": _r(p["x"], 4), "lo": _r(p["lo"], 3), "hi": _r(p["hi"], 3)}
    return {"label": run.label, "orientation": run.orientation, "facade": ii.FACADES[run.facade][0],
            "driving_rain": _r(run.driving_rain), "years": run.years["innen"], "verdict": run.verdict(),
            "notes": run.notes, "limits": [ii.PHI_SAFE, ii.PHI_LIMIT], "cases": cases}


# --- tight timber roof over the years ------------------------------------------------------------
def roof_run(building, roof=None, spec=None, retarder=None, tilt=None, orientation=None, **kw):
    """A `homesweethome.roof_moisture.RoofCases` for a roof of the building.

    Parameters
    ----------
    building : Building
    roof : str, optional
        Construction name or a key of `roof_moisture.EXAMPLES`; default the tight
        roof with the largest area.
    spec : dict, optional
        A construction as in the building file, instead of roof.
    retarder : str, optional
        Key of `roof_moisture.RETARDERS`; default as built.
    tilt, orientation : optional
        Default: those of the largest part of this roof, flat for examples and specs.
    **kw
        Further parameters of `RoofCases`.

    Returns
    -------
    run : RoofCases
        With the additional attributes label, tilt and orientation.
    """
    from . import roof_moisture as rm
    parts = []
    if spec is not None:
        a, label = construction("Dach", spec).assembly, "Aufbau aus der Werkstatt"
        if a is None:
            raise ValueError("Der Aufbau aus der Werkstatt hat keine Schichten.")
    elif roof in rm.EXAMPLES:
        a, label = rm.example_roof(roof), rm.EXAMPLES[roof][0]
    else:
        roofs = {k: v for k, v in _envelope(building).items() if v[2] == "dach" and v[0].assembly is not None}
        if roof is None:
            tight = [k for k, v in roofs.items() if tight_layer(v[0].assembly) is not None]
            roof = max(tight, key=lambda k: roofs[k][1], default=None)
        if roof not in roofs:
            raise ValueError("In diesem Haus ist kein außen dichtes Holzdach mit bekannten Schichten eingetragen. Wählen Sie ein "
                             "Beispiel, oder bauen Sie Ihr Dach in der Aufbau-Werkstatt nach.")
        a, label = roofs[roof][0].assembly, _label(roof)
        parts = [e for _, e in building.envelope() if _key(e.construction) == roof]
    main = max(parts, key=lambda e: e.area, default=None)
    tilt = float((main.tilt if main else 0.0) if tilt is None else tilt)
    if not 0 <= tilt <= 85:
        raise ValueError("Die Dachneigung muss zwischen 0 und 85 Grad liegen.")
    orientation = orientation or main and main.orientation or "S"
    if retarder:
        rm.cold_layer(rm.main_section(a))          # a clear message if there is no insulation
        a = rm.with_retarder(a, retarder)
    run = rm.RoofCases(a, tilt=tilt, orientation=orientation, **kw)
    run.label, run.tilt, run.orientation = label, tilt, orientation
    return run


def roof_result(run):
    """The numbers and curves of a roof for a page.

    Returns
    -------
    dict
        label, tilt, orientation, layers (name, d), wood (name of the layer at risk), limit (mass
        fraction), verdict (`RoofCases.verdict`), notes, glaser (condensate and evaporation in kg/m^2,
        passed), variable (the roof has a variable retarder) and cases: per computed case state, years, settled, rising, u (weekly mean moisture content of the wood as mass
        fraction), water (weekly mean of the whole roof, kg/m^2), u_max and decay_days of the last year.
    """
    cases = {}
    for k, r in run.runs.items():
        if not r.years:
            continue
        y, s = r.result(), r.result().summary()
        n = len(y.w)//7
        week = [v[:7*n].reshape(n, 7).mean(axis=1) for v in (y.wood_moisture(run.wood), y.water())]
        risk = next(w for w in s["wood"] if w["layer"] == run.wood)
        cases[k] = {"state": run.state(k), "years": r.years, "settled": bool(r.settled), "rising": bool(r.rising), "u": _r(week[0], 4), "water": _r(week[1], 2),
                    "u_max": _r(risk["u_max"], 4), "decay_days": s["decay_days"]}
    g = run.glaser()
    return {"label": run.label, "tilt": run.tilt, "orientation": run.orientation, "wood": risk["name"], "limit": risk["limit"],
            "layers": [{"name": la.name, "d": _r(la.d, 4)} for la in r.roof.layers], "verdict": run.verdict(), "notes": run.notes,
            "variable": any(la.parts[0][0].key in SD_HUMIDITY for la in r.roof.layers),
            "glaser": {"mass": _r(g.mass, 3), "evaporation": _r(g.evaporation, 3), "passed": bool(g.check()["passed"])}, "cases": cases}
