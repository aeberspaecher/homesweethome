"""Tests of the help of the Hauslabor page (hilfe.js, hilfe_wissen.js and hilfe_daten.js in docs/_extra/hauslabor)."""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT/"docs"/"_extra"/"hauslabor"
HELP = "".join((PAGE/n).read_text(encoding="utf-8") for n in ("hilfe.js", "hilfe_wissen.js"))
WRITTEN = (PAGE/"hilfe_daten.js").read_text(encoding="utf-8")            # by scripts/make_hauslabor_hilfe.py
DATA = json.loads(WRITTEN[WRITTEN.index("{"):WRITTEN.rindex("}") + 1])
TOPICS = re.findall(r'^\{id: "(\w[\w-]*)", g: "(\w+)"(.*)$', HELP, re.M)


def test_topics_are_unique_and_links_between_them_resolve():
    ids = [t[0] for t in TOPICS] + [t["id"] for t in DATA["datei"]]
    assert len(ids) == len(set(ids)) > 20
    linked = set(re.findall(r'\$\{L\("([\w-]+)"', HELP))
    assert linked and linked <= set(ids)
    for name in ("hilfefenster.js", "heizform.js", "hilfe_daten.js", "werkzeuge.js", "index.html"):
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


def test_help_stands_on_its_own():
    # a notebook is named only in the last line of a topic, as further reading, and never by the page itself
    for line in HELP.splitlines():
        if "${NB(" in line and not line.startswith("const more"):
            assert 'class="h-more"' in line, line[:120]
    assert not re.search(r"Notebook|Python-|homesweethome\.", DATA["materialien"] + DATA["uwerte"] + "".join(t["b"] for t in DATA["datei"]))
    for path in [*PAGE.glob("*.js"), *PAGE.glob("*.html")]:
        text = path.read_text(encoding="utf-8")
        assert "../gebaeudedatei" not in text and "Büchlein" not in text, path.name
        if path.name != "hilfe.js":
            assert "../notebooks" not in text, path.name


def test_pictures_of_the_help_exist():
    pictures = set(re.findall(r'(?:src="|pic\(")((?:bild|schema)_[\w.]+)"', HELP + "".join(t["b"] for t in DATA["datei"])))
    assert len(pictures) > 10
    assert {p for p in pictures if not (PAGE/p).exists()} == set()


def test_written_part_is_up_to_date():
    r = subprocess.run([sys.executable, str(ROOT/"scripts"/"make_hauslabor_hilfe.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr + "\nRun python scripts/make_hauslabor_hilfe.py"


def test_notebooks_are_cited_by_number_and_name():
    names = json.loads((ROOT/"notebooks"/"names.json").read_text(encoding="utf-8"))
    cited = re.findall(r'(?:\$\{NB\(|\[)"?(\d{3})"?, "([^"]+)"[\])]', HELP)
    files = {k.zfill(3): f for k, f in re.findall(r'"?(\d{3})"?: "(\d{3}_\w+)"', HELP)}
    assert cited
    for number, name in cited:
        assert names[number] == name
        assert (ROOT/"notebooks"/f"{files[number]}.ipynb").exists()
