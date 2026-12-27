import pytest

from homesweethome.assembly import Assembly, Layer
from homesweethome.materials import default_db
from homesweethome.tight_roof import pitched_roof, share_above, tight_layer, tight_roof_check

DB = default_db()


def roof(foil="dampfbremse_var", *outside, cavity=False):
    air = [Layer.air(0.04)] if cavity else []
    return Assembly([Layer(DB["gipskarton"], 0.0125), Layer(DB[foil], 0.0002),
                     Layer.framed(0.20, DB["nadelholz"], DB["mineralwolle_035"], 0.08, 0.70), *air,
                     Layer(DB["osb"], 0.022), Layer(DB["bitumenbahn"], 0.005), *outside], heat_flow="up")


GOOD = {"dark": True, "shaded": False, "covered": False, "q50": 1.0, "dry_wood": True}


def rules(a, **kw):
    r = tight_roof_check(a, **{"pitch": 2.0, **GOOD, **kw})
    return r["verdict"], {q["key"]: q["ok"] for q in r["rules"]}


def test_tight_layer_is_outside_of_the_insulation():
    assert tight_layer(roof()) == 4
    assert tight_layer(roof("pe_folie")) == 4                       # not the barrier behind the board
    open_roof = Assembly([*roof("pe_folie").layers[:3], Layer(DB["holzfaser_udp"], 0.035)], heat_flow="up")
    assert tight_layer(open_roof) is None and tight_roof_check(open_roof) is None
    concrete = Assembly([Layer(DB["stahlbeton"], 0.2), Layer(DB["eps_035"], 0.2), Layer(DB["bitumenbahn"], 0.005)], heat_flow="up")
    assert tight_layer(concrete) is None                             # no wood


def test_all_seven_rules():
    verdict, r = rules(roof())
    assert verdict == "ok" and len(r) == 7 and all(r.values())


@pytest.mark.parametrize("change, key", [
    ({"pitch": 1.0}, "slope"), ({"dark": False}, "sun"), ({"shaded": True}, "sun"), ({"covered": True}, "cover"),
    ({"q50": 1.6}, "airtight"), ({"dry_wood": False}, "dry")])
def test_one_broken_rule_asks_for_a_simulation(change, key):
    verdict, r = rules(roof(), **change)
    assert verdict == "simulate" and [k for k, ok in r.items() if not ok] == [key]


def test_rules_read_from_the_layers():
    assert rules(roof("pe_folie"))[1]["retarder"] is False
    assert rules(roof(cavity=True))[1]["cavity"] is False
    assert rules(roof("dampfbremse_var", Layer(DB["kies"], 0.05)))[1]["cover"] is False


def test_missing_answers_stay_open():
    verdict, r = rules(roof(), q50=None, dark=None)
    assert verdict == "open" and r["sun"] is None and r["airtight"] is None
    assert rules(roof(), q50=None, shaded=True)[0] == "simulate"       # one failure is enough


def test_insulation_above_the_membrane_replaces_the_sun():
    # inside 0.20/0.035 = 5.71 m2K/W; outside 0.30/0.024 = 12.5: share 12.5/18.2 = 0.686
    warm = roof("dampfbremse_var", Layer(DB["pir_024"], 0.30), Layer(DB["epdm"], 0.002))
    assert share_above(warm, 4) == pytest.approx(12.5/(12.5 + 0.20/0.035))
    assert rules(warm, dark=False, covered=True)[0] == "ok"
    less = roof("dampfbremse_var", Layer(DB["pir_024"], 0.20), Layer(DB["epdm"], 0.002))
    assert rules(less, covered=True)[0] == "simulate"


def test_pitched_roofs_of_kehl_and_kuenzel():
    assert pitched_roof("W", 60, 9.0) == "ok" and pitched_roof("W", 61, 9.0) == "critical"
    assert pitched_roof("NW", 40, 9.5) == "ok" and pitched_roof("N", 40, 9.5) == "critical"
    assert pitched_roof("E", 40, 8.0) == "critical" and pitched_roof("NE", 20, 8.0) == "ok"
    assert pitched_roof("S", 45, 6.0) is None
    verdict, r = rules(roof(), pitch=35, orientation="N", theta_mean=8.0)
    assert verdict == "simulate" and r["pitch"] is False and "slope" not in r
    assert rules(roof(), pitch=35, orientation="S", theta_mean=8.0)[0] == "ok"
