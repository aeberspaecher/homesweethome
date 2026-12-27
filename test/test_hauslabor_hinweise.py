"""Tests of the hints of the Hauslabor page (docs/_extra/hauslabor/hinweise.js), run with node."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from homesweethome.building import example, from_dict
from homesweethome.hauslabor import corner_factors, house_data
from homesweethome.planning import quick_building

PAGE = Path(__file__).resolve().parent.parent/"docs"/"_extra"/"hauslabor"
_TEXT = (PAGE/"data.js").read_text(encoding="utf-8")
DATA = json.loads(_TEXT[_TEXT.index("{"):_TEXT.rindex("}") + 1])
CAT = {m["key"]: m["category"] for m in DATA["catalogue"]["materials"]}
JS = """global.window = {}; require(process.argv[1]);
const {h, st, x, cat} = JSON.parse(require("fs").readFileSync(0, "utf8"));
x.cat = k => cat[k];
x.layers = s => s.layers.map(([k, d]) => ({d, parts: [{key: k}]}));
console.log(JSON.stringify(window.HINTS.hints(h, st, x)));"""

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")


def hints(house, rooms=(), load=1.0, u=None, **state):
    """Hints by id. Group U-values in `state` scale the constructions of the group as on the page."""
    h = DATA["houses"][house] if isinstance(house, str) else house
    st = {"heat": "gas", "klima": "mittel", "wrg": False, "ti": 20, "vl": 70, "n": h["n"], "over": {},
          **{g: v["U"] for g, v in h["groups"].items()}, **state}
    now = {c["name"]: c["U"]*st[c["group"]]/h["groups"][c["group"]]["U"] for c in h["constructions"]}
    x = {"limits": DATA["limits"], "uNow": {**now, **(u or {})}, "rooms": list(rooms), "load": load}
    out = subprocess.run(["node", "-e", JS, str(PAGE/"hinweise.js")], input=json.dumps({"h": h, "st": st, "x": x, "cat": CAT}),
                         capture_output=True, text=True, check=True).stdout
    found = json.loads(out)
    assert len({q["id"] for q in found}) == len(found)
    for q in found:
        assert q["title"] and q["why"] and q["todo"]
        assert "undefined" not in json.dumps(q) and "NaN" not in json.dumps(q)
    return {q["id"]: q for q in found}


def test_corner_table_is_that_of_the_library_and_fits_other_walls():
    from homesweethome.details import outside_corner
    table = DATA["limits"]["corner"]
    assert table == corner_factors()
    U, f = zip(*table, strict=True)
    assert list(U) == sorted(U) and list(f) == sorted(f, reverse=True)
    for name in ("einfamilienhaus_1965", "einfamilienhaus_1995"):       # other bricks, other insulation
        a = example(name).constructions["aussenwand"].assembly
        i = next(k for k, v in enumerate(U) if v > a.U)
        between = f[i - 1] + (f[i] - f[i - 1])*(a.U - U[i - 1])/(U[i] - U[i - 1])
        assert between == pytest.approx(outside_corner(a, L=1.5).f_rsi, abs=0.02)


def test_houses_as_they_are_get_only_hints_about_themselves():
    for house in DATA["houses"]:
        assert not any(q["set"] for q in hints(house).values()), house
    assert set(hints("einfamilienhaus_1965")) == {"kalte-ecke"}
    old = hints("siedlungshaus_1928")
    assert {"kalte-ecke", "tauwasser", "keller"} <= set(old)
    # flat roof of the extension: 11 g condensate, 16 g evaporation, 250 g reserve asked for
    flat = hints("einfamilienhaus_1995")["trocknungsreserve"]
    assert "Flachdach" in flat["title"] and " 5 g/m²" in flat["why"] and "250 g/m²" in flat["why"]


def test_wood_of_a_roof_built_in_the_workshop():
    from homesweethome.browser import assembly_report

    def built(foil):
        spec = {"heat_flow": "up", "layers": [["gipskarton", 0.0125], [foil, 0.0002], ["mineralwolle_035", 0.2], ["osb", 0.022],
                                              ["bitumenbahn", 0.005]]}
        r = json.loads(assembly_report(json.dumps(spec)))
        name = next(c["name"] for c in DATA["houses"]["einfamilienhaus_1995"]["constructions"] if c["label"] == "Flachdach")
        return hints("einfamilienhaus_1995", over={name: {"U": r["U"], "spec": spec, "moisture": r["moisture"]}})
    wet = built("dampfbremse_2")["tauwasser"]
    assert wet["set"] and "OSB-Platte nimmt 3,5 % seiner Masse" in wet["why"] and "erlaubt sind 3 %" in wet["why"]
    # hardly any condensate, but no way out either
    found = built("alu_dampfsperre")
    assert "tauwasser" not in found and "250 g/m²" in found["trocknungsreserve"]["why"]


def test_new_windows_before_a_cold_wall():
    found = hints("einfamilienhaus_1965", fenster=0.9)
    assert found["fenster-kalte-wand"]["level"] == "achtung" and "kalte-ecke" not in found
    assert next(iter(found)) == "fenster-kalte-wand"                   # damage first
    # with the wall insulated the ventilation is left to settle
    found = hints("einfamilienhaus_1965", fenster=0.9, wand=0.2)
    assert "lueftungskonzept" in found and "fenster-kalte-wand" not in found
    assert "lueftungskonzept" not in hints("einfamilienhaus_1965", fenster=0.9, wand=0.2, wrg=True)


def test_ventilation():
    assert "anlage-undicht" in hints("einfamilienhaus_1965", wrg=True)
    assert "anlage-undicht" not in hints({**DATA["houses"]["einfamilienhaus_1965"], "n50": 1.0}, wrg=True)
    assert "wenig-luft" in hints("einfamilienhaus_1965", n=0.4)
    assert "wenig-luft" not in hints("einfamilienhaus_1965", n=0.4, wrg=True)


def test_limits_of_law_and_grant():
    assert "0,24" in hints("einfamilienhaus_1965", wand=0.30)["mindestwert"]["why"]
    found = hints("einfamilienhaus_1965", wand=0.22)
    assert "mindestwert" not in found and "Außenwände" in found["foerderung"]["title"]
    found = hints("einfamilienhaus_1965", wand=0.20)
    assert "beantragen" in found["foerderung"]["title"]


def test_heat_pump_supply():
    rooms = [{"name": "Bad", "tv": 62.0}, {"name": "Flur", "tv": 45.0}, {"name": "Boden", "tv": None}]
    found = hints("siedlungshaus_1928", rooms, heat="wp", vl=50)
    assert "Bad braucht" in found["vorlauf-zu-niedrig"]["why"] and "vorlauf-hoch" not in found
    found = hints("siedlungshaus_1928", rooms, heat="wp", vl=70)
    assert "62 °C" in found["vorlauf-hoch"]["why"] and "vorlauf-zu-niedrig" not in found
    assert not {"vorlauf-hoch", "vorlauf-zu-niedrig"} & set(hints("siedlungshaus_1928", rooms, vl=70))


def _town_house(**wall):
    h = json.loads(json.dumps(DATA["houses"]["siedlungshaus_1928"]))
    next(c for c in h["constructions"] if c["name"] == "aussenwand").update(wall)
    return h


def test_interior_insulation_joists_and_monument():
    inside = {"spec": {"layers": [["kalkputz", 0.01], ["calciumsilikat", 0.06], ["vollziegel", 0.38], ["kalkzementputz", 0.02]]},
              "U": 0.6, "moisture": None}
    outside = {"spec": {"layers": [["kalkputz", 0.015], ["vollziegel", 0.38], ["mineralwolle_035", 0.14]]}, "U": 0.2, "moisture": None}
    go = lambda h, o: hints(h, over={"aussenwand": o}, u={"aussenwand": o["U"]})
    found = go("siedlungshaus_1928", inside)
    assert "Wetterseite" in found["innendaemmung"]["title"] and "balkenkoepfe" not in found       # wall to the west, too
    assert "innendaemmung" not in go("siedlungshaus_1928", outside)
    assert go(_town_house(joist_ends=True), inside)["balkenkoepfe"]["level"] == "achtung"
    # a protected facade can only be insulated inside, whatever sets the U-value
    found = hints(_town_house(protected=True), wand=0.4)
    assert {"denkmal", "innendaemmung"} <= set(found) and "mindestwert" not in found
    assert "denkmal" in hints(_town_house(protected=True), fenster=0.9)
    assert "denkmal" not in hints(_town_house(protected=True))


def test_old_materials_need_a_year_or_a_layer():
    assert "1965" in hints("einfamilienhaus_1965", wand=0.2)["schadstoffe"]["why"]
    assert "schadstoffe" not in hints("einfamilienhaus_1995", wand=0.2)
    assert "schadstoffe" not in hints({**DATA["houses"]["einfamilienhaus_1965"], "year": None}, wand=0.2)
    assert "Schüttungen" in hints({**DATA["houses"]["siedlungshaus_1928"], "year": None}, boden=0.25)["schadstoffe"]["why"]


def test_ceiling_below_the_attic_and_year_of_a_quick_house():
    # U = 1/(0.90 + 2*0.10) = 0.91 is the limit of DIN 4108-2: 0.90 of the house of 1965 just passes
    assert DATA["limits"]["u_top_ceiling"] == pytest.approx(1/1.1, abs=1e-3)
    b = from_dict(quick_building({"year": 1935, "length": 10, "width": 9}))
    h = house_data(b, simulate_reference=False)
    assert h["year"] == 1935 and h["years"] is None
    assert h["groups"]["dach"]["U"] > 0.92 and "nachruestpflicht" in hints(h)
    assert "nachruestpflicht" not in hints(h, dach=0.14)


def test_empty_neighbour():
    h = json.loads(json.dumps(DATA["houses"]["einfamilienhaus_1965"]))
    h["heatload"]["rooms"][0]["elements"].append({"construction": "trennwand", "to": "neighbour", "A": 50.0, "U": 1.0, "H": 0.0, "ref": "e"})
    # 50 m^2 * 1 W/(m^2 K) * 0.7 * 32 K = 1.1 kW; the house may bring its own factor
    assert "1,1 kW" in hints(h)["nachbar"]["why"]
    assert "0,8 kW" in hints({**h, "neighbour": {"b_empty": 0.5}})["nachbar"]["why"]


def test_orientations_of_the_constructions():
    c = next(c for c in DATA["houses"]["einfamilienhaus_1965"]["constructions"] if c["name"] == "aussenwand")
    assert set(c["orientations"]) == {"N", "E", "S", "W"} and sum(c["orientations"].values()) == pytest.approx(c["area"], abs=0.05)


def test_buttons_lead_somewhere():
    text = (PAGE/"hinweise.js").read_text(encoding="utf-8")
    import re
    tools = set(re.findall(r'\["(#?[\w-]+)", "[^"]+"\]', text))
    page, js = (PAGE/"index.html").read_text(encoding="utf-8"), (PAGE/"werkzeuge.js").read_text(encoding="utf-8")
    assert len(tools) > 6
    for t in tools:
        assert f'id="{t[1:]}"' in page if t[0] == "#" else f'["{t}", "' in js, t


def test_town_house_of_1905():
    h = "stadthaus_1905"
    assert {"kalte-ecke", "sommerhitze", "keller", "nachbar"} == set(hints(h))
    assert "6,5 kW" in hints(h)["nachbar"]["why"]                       # 220 m^2, both sides, b = 0.7
    assert "nachbar" not in hints(h, nb=2)                              # the slider has it already
    # box windows refurbished to 1.15: the limit of the grant for ordinary windows does not apply to a monument
    windows = hints(h, fenster=1.15)
    assert "fenster-kalte-wand" in windows and "denkmal" in windows and "Knapp" not in windows["foerderung"]["title"]
    assert {"balkenkoepfe", "innendaemmung", "denkmal"} <= set(hints(h, wand=0.32))


def test_plan_names_the_one_room_that_brakes():
    js = """global.window = {}; require(process.argv[1]);
const s = JSON.parse(require("fs").readFileSync(0, "utf8")); console.log(JSON.stringify(s.map(window.HINTS.brakingRoom)));"""
    step = lambda **tv: {"rooms": [{"name": k, "theta_v": v} for k, v in tv.items()]}
    plans = [[step(Bad=63, Wohnen=64, Keller=None), step(Bad=63, Wohnen=50, Keller=None)],
             [step(Bad=63, Wohnen=60), step(Bad=63, Wohnen=50)],
             [step(Bad=52, Wohnen=50)], [step(Bad=38, Wohnen=30)], [step(Wohnen=60)]]
    out = json.loads(subprocess.run(["node", "-e", js, str(PAGE/"hinweise.js")], input=json.dumps(plans),
                                    capture_output=True, text=True, check=True).stdout)
    assert out[0] == {"room": "Bad", "theta_v": 63, "rest": 50, "always": False} and out[1]["always"]
    assert out[2:] == [None, None, None]          # close together, cool anyway, only one room


def test_prefabricated_house_of_1975():
    h = "fertighaus_1975"
    now = hints(h)
    assert "raumluft" in now and "1975" in now["raumluft"]["why"] and not {"holztafel", "einrohr"} & set(now)
    wall = hints(h, wand=0.2)
    assert wall["holztafel"]["level"] == "pruefen" and "Asbestzement" in wall["schadstoffe"]["why"]
    assert any("TRGS 519" in t for t in wall["schadstoffe"]["todo"])
    assert "Asbestzement" not in hints(h, dach=0.14)["schadstoffe"]["why"]      # the boards hang on the wall only
    assert "einrohr" in hints(h, heat="wp")
    # other houses: no panels, no rings
    assert not {"holztafel", "raumluft", "einrohr"} & set(hints("einfamilienhaus_1965", wand=0.2, heat="wp"))
