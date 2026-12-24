"""Tests of the help of the Hauslabor page (docs/_extra/hauslabor/hilfe.js)."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT/"docs"/"_extra"/"hauslabor"
HELP = (PAGE/"hilfe.js").read_text(encoding="utf-8")
TOPICS = re.findall(r'^\{id: "(\w[\w-]*)", g: "(\w+)"(.*)$', HELP, re.M)


def test_topics_are_unique_and_links_between_them_resolve():
    ids = [t[0] for t in TOPICS]
    assert len(ids) == len(set(ids)) > 20
    linked = set(re.findall(r'\$\{L\("([\w-]+)"', HELP))
    assert linked and linked <= set(ids)
    for name in ("hilfefenster.js", "heizform.js"):
        text = (PAGE/name).read_text(encoding="utf-8")
        assert set(re.findall(r'data-hilfe="([\w-]+)"', text)) <= set(ids)


def test_every_planning_tool_has_a_topic():
    tools = re.search(r"^const LIST = (\[\s*\[.*?\]\s*\]);", (PAGE/"werkzeuge.js").read_text(encoding="utf-8"), re.M | re.S)
    keys = [k for k, _ in json.loads(tools.group(1))]
    assert len(keys) > 8
    # the button behind the heading of a tool looks for the topic with the key of the tool
    assert {t[0] for t in TOPICS if f'tool: "{t[0]}"' in t[2]} == set(keys)
    # its group is the group of the tool in the list of questions
    groups = re.search(r"^const TOOL_GROUPS = (\[\[.*?\]\]);", HELP, re.M | re.S)
    groups = [g for g, _, _ in json.loads(groups.group(1))]
    assert {t[1] for t in TOPICS if t[0] in keys} == set(groups)


def test_places_exist_on_the_page():
    page = "".join((PAGE/n).read_text(encoding="utf-8") for n in ("index.html", "werkzeuge.js", "heizform.js", "messdaten.js", "topologie.js", "ansicht3d.js"))
    for topic, _, rest in TOPICS:
        for place in re.findall(r'at: "([\w-]+)"', rest) + re.findall(r'"([\w-]+)"', "".join(re.findall(r"open: \[(.*?)\]", rest))):
            assert f'id="{place}"' in page or f'data-seite="{place}"' in page, (topic, place)


def test_notebooks_are_cited_by_number_and_name():
    names = json.loads((ROOT/"notebooks"/"names.json").read_text(encoding="utf-8"))
    cited = re.findall(r'\$\{NB\("?(\d+)"?, "([^"]+)"\)', HELP)
    files = {k.zfill(3): f for k, f in re.findall(r'"?(\d{3})"?: "(\d{3}_\w+)"', HELP)}
    assert cited
    for number, name in cited:
        assert names[number] == name
        assert (ROOT/"notebooks"/f"{files[number]}.ipynb").exists()
