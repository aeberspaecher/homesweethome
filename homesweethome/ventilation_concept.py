"""Ventilation concept of a dwelling after DIN 1946-6 (Lüftungskonzept).

The concept answers two questions. **Is a measure needed?** The infiltration through the joints of the envelope,

    q_inf = e_z V n50,

with e_z by wind and number of storeys, must reach the flow for the moisture protection

    q_FL = f_WS (-0.002 A^2 + 1.15 A + 11),

because this stage has to work while nobody is at home to open a window. f_WS depends on the thermal protection and on the
floor area per person. If the joints bring less, the dwelling needs a ventilation measure ("lüftungstechnische Maßnahme").
**Which one, and how much air for which room?** Outside air inlets alone (free ventilation) are laid out for the reduced stage, windows do the
rest. Fans are laid out for the nominal stage: the total is the nominal flow or the sum of the exhaust air of the wet rooms, but not more than 1.2 times
the nominal flow. The exhaust air is shared among the wet rooms by their own values, the supply air among living rooms and bedrooms
by the factors of the standard. The stages differ by 0.7 (reduced) and 1.3 (intensive).

A concept is due for new buildings and when more than a third of the windows are replaced or, in a single-family house, more than a third of
the roof is sealed.

The text of the standard was not at hand: all numbers are taken from the secondary sources below, which agree with each other. The concept
of the standard also covers sound, hygiene, fireplaces and the sizing of inlets by wind pressure, which are not in here.

References
----------
DIN 1946-6:2019-12, Raumlufttechnik -- Teil 6: Lüftung von Wohnungen.
T. Fiedel: Lüftungskonzept, IKZ-Haustechnik 10/2022, https://www.ikz.de/fileadmin/user_upload/Lueftungskonzept_neu.pdf.
MAICO: Planungsleitfaden zentrale Lüftung, 2023 (example of a flat of 54 m^2).
SBZ: Lüftungskonzept und Berechnung der Luftvolumenströme, https://www.sbz-online.de/lueftung-klima/lueftungskonzept-und-berechnung-der-luftvolumenstroeme.

Examples
--------
The flat of the MAICO example, 54 m^2 and 135 m^3 on one storey with n50 = 1.0/h in a place with little wind:

>>> round(infiltration(135.0, 1.0)), round(moisture_flow(54.0, "hoch", "hoch"))
(5, 20)
>>> round(total_flow(54.0, [40.0, 40.0]))
80
"""

from .constants import (BEDROOM_FLOW, DIN1946_6_EXHAUST, DIN1946_6_EXHAUST_LIMIT, DIN1946_6_FACTORS, DIN1946_6_LOW_OCCUPANCY,
                        DIN1946_6_MOISTURE, DIN1946_6_N50, DIN1946_6_SUPPLY, DIN1946_6_SUPPLY_BEDROOM_MAX, DIN1946_6_WIND)
from .ventilation import nominal_air_flow

#: What is done to the house, and whether it makes a ventilation concept due.
REASONS = {"fenster": True, "dach": True, "neubau": True, "nichts": False}


def infiltration(volume, n50, storeys=1, wind="schwach"):
    """Infiltration through the joints for the concept, m^3/h.

    Parameters
    ----------
    volume : float
        Air volume of the dwelling, m^3.
    n50 : float
        Airtightness, 1/h.
    storeys : int
        Storeys of the dwelling (not of the building).
    wind : {"schwach", "stark"}
        "stark" for a yearly mean wind speed above 3.3 m/s.
    """
    if wind not in DIN1946_6_WIND:
        raise ValueError(f"Unbekannte Windlage: {wind!r}; bekannt sind {', '.join(DIN1946_6_WIND)}.")
    return DIN1946_6_WIND[wind][storeys > 1]*volume*n50


def occupancy(area, persons):
    """"gering" from 40 m^2 per person on, else "hoch"."""
    return "gering" if area >= DIN1946_6_LOW_OCCUPANCY*persons else "hoch"


def moisture_flow(area, insulation, occupied):
    """Outside air flow for the moisture protection, m^3/h.

    Parameters
    ----------
    area : float
        Floor area, m^2.
    insulation : {"hoch", "gering"}
        "hoch" for the thermal protection of WSchV 1995 or better.
    occupied : {"hoch", "gering"}
        See `occupancy`.
    """
    return DIN1946_6_MOISTURE[insulation, occupied]*nominal_air_flow(area)["NL"]


def total_flow(area, exhaust):
    """Total flow of fans at nominal ventilation, m^3/h, for the exhaust air of the wet rooms (m^3/h each)."""
    q = nominal_air_flow(area)["NL"]
    return max(q, min(sum(exhaust), DIN1946_6_EXHAUST_LIMIT*q))


def room_flows(rooms, persons=3):
    """Supply and exhaust air of the heated rooms at nominal ventilation.

    A bedroom that would get less than 15 m^3/h for each sleeper gets a larger factor, in steps of 0.5 up to 3 as the standard allows.

    Returns
    -------
    list of dict or None
        name, use, factor (of the supply air), supply, exhaust (m^3/h) and, for bedrooms, sleepers and enough (at least 15 m^3/h for each); None if the file
        names no wet or no dry rooms.
    """
    from .room_ventilation import household
    rooms = list(rooms)
    supply = [DIN1946_6_SUPPLY.get(r.use, 0.0) for r in rooms]
    exhaust = [DIN1946_6_EXHAUST.get(r.use, 0.0) for r in rooms]
    if not (any(supply) and any(exhaust)):
        return None
    total = total_flow(sum(r.area for r in rooms), exhaust)
    beds = household(rooms, max(1, round(persons))).beds if any(r.use in ("schlafen", "kind", "arbeiten") for r in rooms) else {}
    short = True
    while short:
        short = [k for k, n in beds.items() if rooms[k].use in ("schlafen", "kind") and total*supply[k]/sum(supply) < BEDROOM_FLOW*n
                 and supply[k] < DIN1946_6_SUPPLY_BEDROOM_MAX]
        for k in short:
            supply[k] += 0.5
    out = []
    for k, r in enumerate(rooms):
        row = {"name": r.name, "use": r.use, "factor": supply[k], "supply": total*supply[k]/sum(supply), "exhaust": total*exhaust[k]/sum(exhaust)}
        if beds.get(k):
            row |= {"sleepers": beds[k], "enough": row["supply"] >= BEDROOM_FLOW*beds[k]}
        out.append(row)
    return out


def ventilation_concept(building, persons=3, n50=None, wind="schwach", insulation="gering", reason="fenster"):
    """Ventilation concept of a single-family house or flat.

    Parameters
    ----------
    building : Building
    persons : float
    n50 : float, optional
        Airtightness after the work, 1/h; default the building's.
    wind : {"schwach", "stark"}
    insulation : {"hoch", "gering"}
        Thermal protection: "hoch" is WSchV 1995 or better, "gering" also a house that only gets new windows.
    reason : {"fenster", "dach", "neubau", "nichts"}
        New windows or a sealed roof (more than a third each), a new building, or none of it.

    Returns
    -------
    dict
        due (a concept is due), needed (a measure is needed), infiltration, flows (FL, RL, NL, IL; m^3/h), missing (flow the joints lack for the
        moisture protection), inlets (flow that inlets must add for reduced ventilation), n50_enough (n50 at which the joints would just do), other_wind (needed in the
        other wind class), design (n50 that the standard assumes without a measurement, and needed for it), occupancy, insulation, wind, storeys, area, volume, n50, total (fans at nominal ventilation) and rooms (`room_flows`).
    """
    if reason not in REASONS:
        raise ValueError(f"Unbekannter Anlass: {reason!r}; bekannt sind {', '.join(REASONS)}.")
    if insulation not in ("hoch", "gering"):
        raise ValueError("Der Wärmeschutz ist „hoch“ oder „gering“.")
    n50 = building.n50 if n50 is None else float(n50)
    if not persons > 0 or n50 < 0:
        raise ValueError("Personenzahl und n50 müssen positiv sein.")
    rooms = [r for r in building.rooms if r.heated]
    A, V, storeys = building.heated_area, building.heated_volume, len({r.floor for r in rooms})
    occupied, q = occupancy(A, persons), nominal_air_flow(A)
    flows = {"FL": moisture_flow(A, insulation, occupied)} | {k: q[k] for k in ("RL", "NL", "IL")}
    q_inf = infiltration(V, n50, storeys, wind)
    other = infiltration(V, n50, storeys, "stark" if wind == "schwach" else "schwach")
    plan = room_flows(rooms, persons)
    design = DIN1946_6_N50["neubau" if reason == "neubau" else "bestand"]
    return {"due": REASONS[reason], "needed": q_inf < flows["FL"], "infiltration": q_inf, "flows": flows,
            "missing": max(flows["FL"] - q_inf, 0.0), "inlets": max(flows["RL"] - q_inf, 0.0),
            "n50_enough": flows["FL"]/infiltration(V, 1.0, storeys, wind), "other_wind": other < flows["FL"],
            "design": {"n50": design, "needed": infiltration(V, design, storeys, wind) < flows["FL"]},
            "occupancy": occupied, "insulation": insulation, "wind": wind, "storeys": storeys, "area": A, "volume": V, "n50": n50,
            "total": sum(r["exhaust"] for r in plan) if plan else flows["NL"], "rooms": plan}


def stages(total):
    """Flows of the fans at reduced, nominal and intensive ventilation for the nominal total, m^3/h."""
    return {k: DIN1946_6_FACTORS[k]*total for k in ("RL", "NL", "IL")}
