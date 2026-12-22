"""Tests of the wiring of the Hauslabor page (docs/_extra/hauslabor)."""

import json
import re
from pathlib import Path

import pytest

from homesweethome.building import Construction
from homesweethome.heating_comparison import GAS_HS_HI, PRICES
from homesweethome.planning import _new_window

PAGE = Path(__file__).resolve().parent.parent/"docs"/"_extra"/"hauslabor"
INDEX = (PAGE/"index.html").read_text(encoding="utf-8")
TOOLS = (PAGE/"werkzeuge.js").read_text(encoding="utf-8")


def _data():
    text = (PAGE/"data.js").read_text(encoding="utf-8")
    return json.loads(text[text.index("{"):text.rindex("}") + 1])


def test_prices_and_glazings_of_the_page_are_those_of_the_library():
    data = _data()
    assert data["prices"]["gas"] == pytest.approx(100*PRICES["gas"])
    assert data["prices"]["wp"] == pytest.approx(100*PRICES["strom"])
    assert data["prices"]["hs_hi"] == GAS_HS_HI
    window = Construction("Fenster", 1.3)
    assert set(data["glazings"]) == {"zweifach", "dreifach", "dreifach_passiv"}
    for name, U in data["glazings"].items():
        assert _new_window(window, name).U == pytest.approx(U, abs=0.005)


def test_every_tool_is_in_the_report_lists():
    keys = [k for k, _ in json.loads(re.search(r"^const LIST = (\[\s*\[.*?\]\s*\]);", TOOLS, re.M | re.S).group(1))]
    for table in ("READ", "NAME", "SUM"):
        body = re.search(rf"^const {table} = \{{(.*?)\}};$", TOOLS, re.M | re.S).group(1)
        # the report itself, the house in use and measured data have sentences of their own
        missing = {k for k in keys if not re.search(rf"\b{k}(:|\()", body)}
        assert missing <= {"report", "use", "data"}, table


def test_what_is_stored_per_house_goes_with_the_house():
    stored = set(re.findall(r'"hauslabor(-\w+)"', INDEX + TOOLS)) - {"-preise", "-yaml", "-zu"}      # not per house
    removed = re.search(r'\["-eigen".*?\]', INDEX).group(0)
    assert "-werkzeuge" in stored
    assert stored <= set(re.findall(r'"(-\w+)"', removed))


def test_links_of_the_bar_lead_to_sections_and_tools():
    nav = re.search(r'<nav class="jump".*?</nav>', INDEX, re.S).group(0)
    for target in re.findall(r'href="#([\w-]+)"', nav):
        assert f'id="{target}"' in INDEX or re.search(rf'\["{target[2:]}", "', TOOLS), target


def test_sections_that_follow_the_sliders_name_the_configuration():
    for section in ("regler", "heizflaechen", "jahr", "kosten-jahre"):
        body = re.search(rf'<section[^>]*id="{section}".*?</section>', INDEX, re.S).group(0)
        assert "data-conf=" in body, section
    # results of the tools: one line put before every result, also in the report
    assert 'insertAdjacentHTML("afterbegin", conf)' in TOOLS
