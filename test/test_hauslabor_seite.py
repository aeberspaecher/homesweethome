"""Tests of the wiring of the Hauslabor page (docs/_extra/hauslabor)."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from homesweethome.building import Construction
from homesweethome.constants import ELECTRICITY_PRICE
from homesweethome.heating_comparison import GAS_HS_HI, PRICES
from homesweethome.hvac.devices import example_heat_pump, from_text, heat_pump_names
from homesweethome.planning import _new_window

PAGE = Path(__file__).resolve().parent.parent/"docs"/"_extra"/"hauslabor"
INDEX = (PAGE/"index.html").read_text(encoding="utf-8")
TOOLS = (PAGE/"werkzeuge.js").read_text(encoding="utf-8")
VIEWS = (PAGE/"ansichten.js").read_text(encoding="utf-8")


def _tools():
    return json.loads(re.search(r"^const LIST = (\[\s*\[.*?\]\s*\]);", TOOLS, re.M | re.S).group(1))


def _pages():
    body = re.search(r"^const PAGES = \{(.*?)\};", VIEWS, re.M | re.S).group(1)
    return set(re.findall(r'"?([\w-]+)"?: \["', body))


def _data():
    text = (PAGE/"data.js").read_text(encoding="utf-8")
    return json.loads(text[text.index("{"):text.rindex("}") + 1])


def test_prices_and_glazings_of_the_page_are_those_of_the_library():
    data = _data()
    assert data["prices"]["gas"] == pytest.approx(100*PRICES["gas"])
    assert data["prices"]["wp"] == pytest.approx(100*PRICES["strom"])
    assert data["prices"]["haus"] == pytest.approx(100*ELECTRICITY_PRICE)
    assert data["prices"]["hs_hi"] == GAS_HS_HI
    window = Construction("Fenster", 1.3)
    assert set(data["glazings"]) == {"zweifach", "dreifach", "dreifach_passiv"}
    for name, U in data["glazings"].items():
        assert _new_window(window, name).U == pytest.approx(U, abs=0.005)


def test_heat_pumps_of_the_page_are_those_of_the_library():
    units = json.loads(re.search(r"^const UNITS = (\[.*?^\]);", TOOLS, re.M | re.S).group(1))
    assert units == [[n, example_heat_pump(n).name] for n in heat_pump_names()]
    # the template for an own unit is a valid file with nothing left to assume but the gain in part load
    own = from_text(re.search(r"^const UNIT_FILE = `(.*?)`;", TOOLS, re.M | re.S).group(1))
    assert own.name == "Meine Wärmepumpe" and len(own.assumptions) == 1


def test_every_tool_is_in_the_report_lists():
    keys = [k for k, _ in _tools()]
    for table in ("READ", "NAME", "SUM"):
        body = re.search(rf"^const {table} = \{{(.*?)\}};$", TOOLS, re.M | re.S).group(1)
        # the report itself, the house in use and measured data have sentences of their own
        missing = {k for k in keys if not re.search(rf"\b{k}(:|\()", body)}
        assert missing <= {"report", "use", "data"}, table


def test_what_is_stored_per_house_goes_with_the_house():
    stored = set(re.findall(r'"hauslabor(-\w+)"', INDEX + TOOLS)) - {"-preise", "-yaml", "-waermepumpen"}      # not per house
    removed = re.search(r'PER_HOUSE = (\["-eigen".*?\])', INDEX).group(0)
    assert "-werkzeuge" in stored
    assert stored <= set(re.findall(r'"(-\w+)"', removed))


def test_links_on_the_page_lead_to_pages_places_and_tools():
    tools = {k for k, _ in _tools()}
    for target in re.findall(r'href="#([\w-]+)"', INDEX):
        assert f'id="{target}"' in INDEX + TOOLS or target[2:] in tools or target in _pages(), target


def test_sections_that_follow_the_sliders_name_the_configuration():
    for section in ("regler", "heizflaechen", "jahr", "kosten-jahre"):
        body = re.search(rf'<section[^>]*id="{section}".*?</section>', INDEX, re.S).group(0)
        assert "data-conf=" in body, section
    # results of the tools: one line put before every result, also in the report
    assert 'insertAdjacentHTML("afterbegin", conf)' in TOOLS


def test_the_bar_names_the_house_in_use():
    bar = re.search(r'<div class="kopf">.*?</div>', INDEX, re.S).group(0)
    assert re.search(r'<a class="hier" id="hier" href="#haeuser"', bar)
    config = re.search(r"^function drawConfig\(\) \{.*?^\}", INDEX, re.M | re.S).group(0)
    assert '$("hier")' in config and "houseName(H[s.house])" in config


def test_every_section_is_on_a_page_that_can_be_reached():
    pages = _pages()
    sections = re.findall(r'<section class="band" id="([\w-]+)"( data-seite="([\w -]+)")?', INDEX)
    assert len(sections) == INDEX.count("<section") > 10
    used = {p for names in re.findall(r'data-seite="([\w -]+)"', INDEX) for p in names.split()}
    assert used == pages | {"werkzeuge"}
    linked = set(re.findall(r'href="#([\w-]+)"', INDEX))
    assert pages <= linked
    for name, own, _ in sections:
        assert own or name in ("verluste", "monate-box"), name          # these two share the page "jahr"


def test_every_tool_has_a_question_and_a_way_in():
    tools = {k for k, _ in _tools()}
    body = re.search(r"^const QUESTION = \{(.*?)\};$", TOOLS, re.M | re.S).group(1)
    assert set(re.findall(r'(?:^|, |,\n\s*)(\w+): "', body)) == tools
    # the list of questions leaves out two groups, their tools are linked from the views
    assert {"t-plan", "t-hebel", "t-report"} <= set(re.findall(r'href="#([\w-]+)"', INDEX))


def test_the_workshop_is_one_tap_away_from_every_view():
    for view in ("haus", "umbauen"):
        body = re.search(rf'<div[^>]*data-seite="{view}">.*?\n</div>', INDEX, re.S).group(0)
        assert 'href="#werkstatt"' in body, view
    assert 'qRow("werkstatt"' in TOOLS                                   # list of questions
    assert 'ANSICHT.open("werkstatt")' in INDEX                          # button at a construction


def test_templates_of_the_workshop_use_known_materials():
    known = {m["key"] for m in _data()["catalogue"]["materials"]}
    body = re.search(r"^function wsTemplate\(t\) \{.*?^\}", INDEX, re.M | re.S).group(0)
    used = set(re.findall(r'\["(\w+)", 0\.\d+\]', body))
    assert {"eps_035", "calciumsilikat", "dampfbremse_var"} <= used <= known
    for t in ("aussen", "innen", "wolle", "bremse", "luft", "daemm", "ziegel"):
        assert f'data-t="{t}"' in INDEX, t


def test_inputs_stand_above_the_results_they_define():
    def order(*marks):
        places = [INDEX.index(m) for m in marks]
        assert places == sorted(places), marks
    order('id="hk-name"', 'id="heizung"', 'id="klima"', 'id="p-gas"', 'id="sliders"', 'id="haus"', 'id="o-hl"', 'id="hw-list"')
    order('id="klima-j"', 'id="bars"', 'id="j-heat"')
    order('id="heizung-h"', 'id="hu-now"', 'id="hu-print"')
    order('id="hl-table"', 'id="plans"')
    order('id="ws-c"', 'id="ws-out"', 'id="ws-bild"', 'id="ws-apply"', 'id="ws-verdict"')
    order('id="k-inv"', 'id="kosten"')
    # the same choice on several pages offers the same values
    for key in ("heat", "klima"):
        lists = re.findall(rf'<select id="[\w-]+" data-wahl="{key}">(.*?)</select>', INDEX)
        assert len(lists) == 2 and len(set(lists)) == 1


def test_addresses_of_the_former_long_page_still_work():
    old = dict(re.findall(r'"?([\w-]+)"?: "([\w-]+)"', re.search(r"^const OLD = \{(.*?)\}", VIEWS, re.M).group(1)))
    for name in ("regler", "werkzeuge", "heizflaechen", "haus-info", "bauteile", "werkstatt", "jahr", "varianten", "kosten-jahre", "editor", "hinweise",
                 "verluste", "haus-wahl", "quick-box", "hl-box", "v3-box"):
        assert old.get(name, name) in _pages() or f'id="{name}"' in INDEX, name


def test_every_example_can_be_copied_and_read_in_the_editor():
    # its key in data.js is the file name of the YAML file in the bundle
    assert '(await bundle()).yaml[key]' in INDEX
    files = {f.stem for f in (PAGE.parents[2]/"homesweethome"/"data"/"buildings").glob("*.yaml")}
    assert set(_data()["houses"]) == files


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_colours_of_the_editor():
    js = """global.window = {}; require(process.argv[1]);
const t = JSON.parse(require("fs").readFileSync(0, "utf8")); console.log(JSON.stringify(t.map(window.EDITOR.tokens)));"""
    folder = PAGE.parents[2]/"homesweethome"/"data"/"buildings"
    files = [f.read_text(encoding="utf-8") for f in sorted(folder.glob("*.yaml"))]
    small = ["name: Haus#1 # Rest\n- {U: 3.0, to: Flur EG, ok: true}", '{"a": [1, "x: y"], "b":-2e3}', "a: 'offen\nb: [1, <2", "url: http://x.de:80"]
    out = subprocess.run(["node", "-e", js, str(PAGE/"editor.js")], input=json.dumps(files + small), capture_output=True, text=True, check=True).stdout
    found = json.loads(out)
    # nothing is lost or added, or the colours would shift against the text
    assert ["".join(t for _, t in f) for f in found] == files + small
    one, two, three, four = [[(k, t) for k, t in f if k not in ("", "pun")] for f in found[-4:]]
    assert one == [("key", "name"), ("str", "Haus#1"), ("com", "# Rest"), ("key", "U"), ("num", "3.0"), ("key", "to"),
                   ("str", "Flur EG"), ("key", "ok"), ("word", "true")]
    assert two == [("key", '"a"'), ("num", "1"), ("str", '"x: y"'), ("key", '"b"'), ("num", "-2e3")]
    assert three == [("key", "a"), ("str", "'offen"), ("key", "b"), ("num", "1"), ("str", "<2")]
    assert four == [("key", "url"), ("str", "http://x.de:80")]


def test_taking_over_a_house_says_what_comes_next():
    page = (PAGE/"index.html").read_text(encoding="utf-8")
    tools = (PAGE/"werkzeuge.js").read_text(encoding="utf-8")
    # every way to a new house ends in the box with one highlighted next step, and replaces no other house
    assert page.count("guideHouse(NEXT_PLAN)") == 2 and tools.count("HL.guideHouse(") == 2
    assert page.count("fresh: true") + tools.count("fresh: true") == 3
    box = page[page.index("function guideHouse"):page.index("const NEXT_PLAN")]
    assert box.count('class="haupt"') == 1
    # the next step is a tool that exists
    keys = {k for k, _ in json.loads(re.search(r"^const LIST = (\[\s*\[.*?\]\s*\]);", tools, re.M | re.S).group(1))}
    assert {"plan", "hb"} <= keys
    assert set(re.findall(r'\{go: "(\w+)"', page + tools)) <= keys


def test_tools_follow_an_adopted_heat_pump():
    forms = re.search(r"^function pumpForms.*?^}", TOOLS, re.M | re.S).group(0)
    assert '$("hb-src").value = $("wa-h").value = $("lv-h").value = "waermepumpe"' in forms
    # set when the design is taken over, and for houses taken over before
    assert "pumpForms(unit); keep();" in TOOLS and "if (hasPump() && !old?.pump) { pumpForms(); keep(); }" in TOOLS
    assert 'heating: hasPump() ? "waermepumpe" : "gas"' in TOOLS


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_the_verdict_on_airing_does_not_contradict_itself():
    body = re.search(r"^function airCorner\(.*?^}", TOOLS, re.M | re.S).group(0)
    js = f"const fmt = v => String(Math.round(v)); {body} console.log(JSON.stringify([[0, 0, 135, 88], [0, 2, 135, 88], [3, 2, 60, 88], [3, 0, 60, 88]].map(a => airCorner(...a))));"
    dry, tight, wall, air = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert "trocken genug" in dry and "Schimmelgrenze" not in dry
    # leaky joints bring more air than reduced ventilation: dry now, damp once the house is tight
    assert "trocken genug" in tight and "Abdichtung" in tight and "in 2 von 5" in tight and "Wand das Problem" not in tight
    assert "Selbst mit" in wall and "Wand das Problem" in wall
    assert "in 3 von 5" in air and "Wand das Problem" not in air


def test_everything_about_the_heating_is_in_its_view():
    view = re.search(r'<section[^>]*id="heizen".*?</section>', INDEX, re.S).group(0)
    help_ = (PAGE/"hilfe.js").read_text(encoding="utf-8")
    heating = {k for k, _ in _tools() if re.search(rf'^\{{id: "{k}", g: "heizen"', help_, re.M)}
    assert {"hb", "wpa", "wpv", "heat"} <= heating
    assert {f"t-{k}" for k in heating} | {"heizflaechen"} == set(re.findall(r'<a href="#([\w-]+)"><b>', view))
    brief = re.search(r"^const BRIEF = \{(.*?)^\};", TOOLS, re.M | re.S).group(1)
    assert set(re.findall(r"^  (\w+)(?::|\()", brief, re.M)) == heating
    assert 'id="hu-print"' in view


def test_the_editor_and_the_saved_file_belong_to_the_selected_house():
    # the text of the editor once stayed with the house computed last, and was saved under any other
    assert 'function selectHouse' in INDEX and re.search(r"^function selectHouse.*?fillEditor\(\);.*?^\}", INDEX, re.M | re.S)
    assert re.search(r"^async function saveHouse\(key\) \{\n  const text = await textOf\(key\);", INDEX, re.M)
    for name in ("werkzeuge.js", "heizform.js"):
        assert '$("ed-text").value =' not in (PAGE/name).read_text(encoding="utf-8")


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_a_house_without_text_is_written_as_yaml():
    js = """global.window = {}; require(process.argv[1]);
const t = JSON.parse(require("fs").readFileSync(0, "utf8")); console.log(JSON.stringify(t.map(window.EDITOR.yaml)));"""
    folder = PAGE.parents[2]/"homesweethome"/"data"/"buildings"
    houses = [yaml.safe_load(f.read_text(encoding="utf-8")) for f in sorted(folder.glob("*.yaml"))]
    odd = {"name": "Haus #1: \"alt\"", "no": "yes", "3": ["1e3", "12:30", "2020-01-01", "", " a ", "a\nb", "- x", "Bad, WC", None, True],
           "x": [1e-7, 1.5e-9, 1e21, -3, [], {}], "tief": {"a": [{"lang": "wort "*30, "b": [[1, 2], {"c": []}]}, ["w"*120]]}}
    houses.append(odd)
    out = subprocess.run(["node", "-e", js, str(PAGE/"editor.js")], input=json.dumps(houses), capture_output=True, text=True, check=True)
    texts = json.loads(out.stdout)
    assert [yaml.safe_load(t) for t in texts] == json.loads(json.dumps(houses))
    assert all(not t.startswith("{") for t in texts)


def test_the_button_of_the_house_list_does_not_style_the_folds():
    # ".mehr{width:44px}" for the button once squeezed every <details class="hl mehr"> of the tools
    assert 'class="hl mehr"' in TOOLS
    assert not re.search(r"(?:^|[},])\s*\.mehr\b[^{]*\{", INDEX, re.M)
