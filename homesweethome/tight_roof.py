"""Timber roofs with a vapour-tight outer side: when do they work without a simulation?

A bitumen or plastic membrane, sheet metal or a sealed flat roof lets no vapour
out. Water that gets into the timber can only dry back to the room, driven
by the sun on the membrane. The Glaser method does not see the sun and is no
proof for such roofs. Practice has two sets of rules instead:

- **Flat roofs**: the "seven golden rules" of the consensus paper of the 2nd
  Holz[Bau]Physik congress (Leipzig 2011), taken over by WTA-Merkblatt 6-8.
  If all hold, no calculation is needed; if one fails, a hygrothermal
  simulation (DIN EN 15026) is (`flat_roof_rules`).
- **Pitched roofs**: a simulation study by Kehl and Künzel (2016) with a
  moisture-variable vapour retarder of the second generation. Whether the
  roof dries depends on orientation, pitch and climate (`pitched_roof`).

If the membrane is bright, shaded or covered, the rules can still be met with
at least two thirds of the thermal insulation above it.

References
----------
WTA-Merkblatt 6-8:2016-08: Feuchtetechnische Bewertung von Holzbauteilen,
Vereinfachte Nachweise und Simulation.
D. Kehl, H. Künzel: Außen dampfdichte Steildächer, Holzbau, die neue quadriga 2/2016.
Both as quoted by ubakus.de, "Außen dampfdichte Dächer, das müssen Sie wissen".

Examples
--------
>>> pitched_roof("S", 60, 8.0), pitched_roof("N", 30, 8.0), pitched_roof("N", 30, 9.5)
('ok', 'critical', 'ok')
"""

import math

from .constants import FLAT_ROOF_RULES, PITCHED_ROOF_LIMITS, SD_TIGHT, WARM_REGION_THETA
from .glaser import is_wood

#: Below this pitch in degrees the rules of flat roofs hold (assumption).
FLAT_BELOW = 5.0
#: Material categories that count as thermal insulation.
_INSULATION = "Dämmstoffe"
#: Layers on a membrane that keep the sun off.
_COVER = ("kies", "gruendach_substrat")


def tight_layer(assembly):
    """Index of the tight layer on the cold side of the insulation, or None.

    The first layer with s_d >= `constants.SD_TIGHT` that has insulation and wood on its
    room side. A vapour barrier behind the lining has no insulation inside and does not count.
    """
    insulated = wood = False
    for k, layer in enumerate(assembly.layers):
        materials = [m for m, _ in layer.parts]
        if insulated and wood and all(layer.sd(part=p) >= SD_TIGHT for p in range(len(materials))):
            return k
        insulated = insulated or any(m.category == _INSULATION for m in materials)
        wood = wood or any(is_wood(m) for m in materials)
    return None


def _main(layer):
    """Index of the part with the largest share."""
    return max(range(len(layer.parts)), key=lambda p: layer.parts[p][1])


def share_above(assembly, k):
    """Share of the thermal resistance of the insulation that lies outside layer k."""
    r = [layer.resistance(assembly.heat_flow, _main(layer)) if layer.parts[_main(layer)][0].category == _INSULATION else 0.0
         for layer in assembly.layers]
    return sum(r[k + 1:])/sum(r)


def pitched_roof(orientation, pitch, theta_mean):
    """Does a tight pitched roof with a variable vapour retarder dry (Kehl and Künzel)?

    Parameters
    ----------
    orientation : str
        "N", "NE" ... "NW".
    pitch : float
        Degrees.
    theta_mean : float
        Annual mean outside temperature, degC.

    Returns
    -------
    str or None
        "ok", "critical", or None below 6.5 degC, which the study does not cover.

    Notes
    -----
    The limits hold for retarders of the second generation (s_d in humid air well
    below 0.5 m). In the study roofs with older ones fail everywhere in the cold
    region, and in the warm one do slightly worse than the "cold" limits.
    """
    if theta_mean < WARM_REGION_THETA[0]:
        return None
    limit, included = PITCHED_ROOF_LIMITS["warm" if theta_mean >= WARM_REGION_THETA[1] else "cold"][orientation]
    return "ok" if pitch < limit or included and pitch == limit else "critical"


def tight_roof_check(assembly, pitch=1.7, orientation="S", theta_mean=9.0, dark=None, shaded=None, covered=None,
                     q50=None, dry_wood=None):
    """The rules for a timber roof with a tight outer side, one by one.

    Parameters
    ----------
    assembly : Assembly
        May be inhomogeneous.
    pitch : float
        Degrees; 3 % are 1.7 degrees. Below `FLAT_BELOW` the seven rules for flat
        roofs hold, above it the study on pitched roofs replaces the first one.
    orientation, theta_mean
        As in `pitched_roof`; not used for flat roofs.
    dark : bool, optional
        Membrane with a solar absorptance of at least 80 %. None: not known.
    shaded : bool, optional
        Shaded by trees, houses, a parapet or solar panels.
    covered : bool, optional
        Gravel, green roof or terrace on the membrane. Such layers in the
        assembly count anyway.
    q50 : float, optional
        Measured air permeability of the envelope, m^3/(m^2 h).
    dry_wood : bool, optional
        Wood moisture measured and written down before closing.

    Returns
    -------
    dict or None
        None if the roof has no tight layer outside its insulation. Otherwise
        flat (bool), share_above, rules (list of dicts with key and ok: True,
        False or None if not known) and verdict: "ok" (no simulation needed),
        "simulate" (a rule fails) or "open" (answers are missing).

    Notes
    -----
    For pitched roofs the other rules are applied as for flat ones, a
    conservative reading: the study used such roofs.
    """
    k = tight_layer(assembly)
    if k is None:
        return None
    layers, R = assembly.layers, FLAT_ROOF_RULES
    flat = pitch < FLAT_BELOW
    above = share_above(assembly, k)
    warm = above >= R["share_above"] - 1e-9
    if flat:
        first = {"key": "slope", "ok": 100*math.tan(math.radians(pitch)) >= R["slope"] - 0.05}
    else:
        state = pitched_roof(orientation, pitch, theta_mean)
        first = {"key": "pitch", "ok": state == "ok"}
    cover = True if any(m.key in _COVER for layer in layers[k + 1:] for m, _ in layer.parts) else covered
    sun = False if dark is False or shaded else None if dark is None or shaded is None else True
    # insulation outside the membrane keeps it warm: the sun is not needed then
    variable = any(m.key == "dampfbremse_var" for layer in layers[:k] for m, _ in layer.parts)
    tighter = any(m.sd is not None and m.key != "dampfbremse_var" and m.sd > 0.5 for layer in layers[:k] for m, _ in layer.parts)
    first_insulation = next(i for i, layer in enumerate(layers) if any(m.category == _INSULATION for m, _ in layer.parts))
    cavity = any(layer.is_air_part(p) for layer in layers[first_insulation + 1:k] for p in range(len(layer.parts)))
    rules = [first,
             {"key": "sun", "ok": True if warm else sun},
             {"key": "cover", "ok": True if warm else None if cover is None else not cover},
             {"key": "retarder", "ok": variable and not tighter},
             {"key": "cavity", "ok": not cavity},
             {"key": "airtight", "ok": None if q50 is None else q50 <= R["q50"]},
             {"key": "dry", "ok": dry_wood}]
    verdict = "simulate" if any(r["ok"] is False for r in rules) else "open" if any(r["ok"] is None for r in rules) else "ok"
    return {"flat": flat, "share_above": above, "rules": rules, "verdict": verdict}
