"""Two old walls with rules of their own: exposed timber framing and two-leaf masonry.

**Timber framing (Fachwerk).** Rain enters through the joints between wood
and infill, which open and close with the seasons and cannot be sealed for good. The wall has to dry,
to both sides. Interior insulation cools the wood and hinders the drying, so the
WTA leaflets keep it thin and neither open nor tight to vapour
(`timber_frame_check`).

**Two-leaf masonry.** A wall with an air gap between the leaves can be filled
by blowing water-repellent insulation into it (Kerndämmung, `fill_cavity`). The outer leaf
gets colder and wetter, since the warmth from inside no longer dries it.

References
----------
WTA-Merkblatt 8-1 and 8-5: Fachwerkinstandsetzung nach WTA.
K. Sedlbauer, M. Krus: Möglichkeiten der Innendämmung beim Fachwerkbau,
Fraunhofer-Institut für Bauphysik.

Examples
--------
>>> from homesweethome.materials import default_db
>>> from homesweethome.assembly import Assembly, Layer
>>> db = default_db()
>>> wall = Assembly([Layer(db["ks_1800"], 0.175), Layer.air(0.06), Layer(db["klinker_2000"], 0.115)])
>>> filled = fill_cavity(wall)
>>> round(wall.U, 2), round(filled.U, 2)
(1.55, 0.46)
"""

from .assembly import Layer
from .constants import TIMBER_FRAME_RULES
from .materials import default_db


def timber_frame_check(inner, driving_rain=None):
    """Interior insulation of exposed timber framing against the WTA rules.

    Parameters
    ----------
    inner : list of Layer
        The new layers on the room side of the old wall, from the room outwards.
    driving_rain : float, optional
        Driving rain on the facade, l/m^2 per year.

    Returns
    -------
    dict
        delta_R (m^2 K/W), sd (m) of the new layers and the verdicts R_ok,
        sd_ok, rain_ok (None without `driving_rain`) and passed.

    Notes
    -----
    Capillary active systems (loam with wood fibre, calcium silicate) are often
    more open than the lower s_d limit. Their manufacturers prove them by
    simulation; here they fail the simple rule.
    """
    T = TIMBER_FRAME_RULES
    r, sd = sum(la.resistance() for la in inner), sum(la.sd() for la in inner)
    out = {"delta_R": float(r), "sd": float(sd), "R_ok": bool(r <= T["delta_R"] + 1e-9),
           "sd_ok": bool(T["sd"][0] - 1e-9 <= sd <= T["sd"][1] + 1e-9),
           "rain_ok": None if driving_rain is None else bool(driving_rain <= T["driving_rain"])}
    out["passed"] = out["R_ok"] and out["sd_ok"] and out["rain_ok"] is not False
    return out


def cavity(assembly):
    """Index of an air gap between two leaves of masonry, or None."""
    layers = assembly.layers

    def masonry(part):
        return any(m.category == "Mauerwerk" for layer in part for m, _ in layer.parts)
    for k, layer in enumerate(layers):
        if layer.is_air and masonry(layers[:k]) and masonry(layers[k + 1:]):
            return k
    return None


def fill_cavity(assembly, material="mw_einblas_035"):
    """The two-leaf wall with its air gap filled with insulation.

    Parameters
    ----------
    assembly : Assembly
    material : str or Material
        Has to be water-repellent (cellulose is not).
    """
    k = cavity(assembly)
    if k is None:
        raise ValueError("the wall has no air gap between two leaves of masonry")
    m = default_db()[material] if isinstance(material, str) else material
    layers = list(assembly.layers)
    layers[k] = Layer(m, layers[k].d)
    return assembly._like(layers, "gefüllt")
