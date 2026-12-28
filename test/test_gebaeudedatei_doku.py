"""The page docs/gebaeudedatei.md: its examples load, and it names every key and value of the format."""

import dataclasses
import re
import subprocess
import sys
from pathlib import Path

import pytest

from homesweethome import constants, windows
from homesweethome.building import Building, Element, Location, Room, construction, from_dict, load
from homesweethome.hauslabor import GROUPS
from homesweethome.heatload import heat_load
from homesweethome.hvac import balance, devices, system
from homesweethome.simulation import AZIMUTH

yaml = pytest.importorskip("yaml")
ROOT = Path(__file__).resolve().parent.parent
PAGE = (ROOT/"docs"/"gebaeudedatei.md").read_text(encoding="utf-8")
BLOCKS = [yaml.safe_load(b) for b in re.findall(r"^```yaml\n(.*?)^```", PAGE, re.M | re.S)]
CODE = set(re.findall(r"`([^`\n]+)`", PAGE))
#: name in the class -> key in the file, for the fields that differ; None: not in the file
FILE_KEY = {"air_volume": "volume", "constructions": "assemblies", "construction": "assembly",
            "file_issues": None}


def test_every_example_loads():
    seen = set()
    for b in BLOCKS:
        if "rooms" in b:
            h = from_dict(b)
            assert h.check() == []
            assert heat_load(h).phi_HL > 0
            seen.add("house")
        elif "assemblies" in b:
            assert all(construction(k, v).U > 0 for k, v in b["assemblies"].items())
            seen.add("assemblies")
        elif "emitters" in b:
            assert all(e.phi_n > 0 for e in system.emitters_from_list(b["emitters"], "Bad"))
            seen.add("emitters")
        elif "heating" in b:
            assert system.system_from_dict(b["heating"]).circuits
            seen.add("heating")
        elif "capacity_kW" in b:
            devices.from_dict(b)
            seen.add("heat pump")
        else:
            assert set(b) == {"outline"}
    assert seen == {"house", "assemblies", "emitters", "heating", "heat pump"}


def test_example_house_adds_up():
    h = load(ROOT/"docs"/"musterhaus.yaml")
    assert h.check() == []
    # 9.0 m x 8.0 m outside and 2.8 m high: facades, ceiling and slab
    walls = sum(e.area for _, e in h.envelope() if e.to == "outside")
    assert walls == pytest.approx(2*(9.0 + 8.0)*2.8, abs=0.02)
    assert h.envelope_area() - walls == pytest.approx(2*72.0, abs=0.02)
    # every partition stands in both rooms with the same area
    pairs = [(r.name, e.to, e.area) for r in h.rooms for e in r.elements if e.construction.name == "innenwand"]
    assert {(b, a, A) for a, b, A in pairs} == set(pairs)
    assert not any(r.short for r in balance(h).rows)


def test_page_names_every_key():
    keys = {FILE_KEY.get(f.name, f.name) for c in (Building, Room, Element, Location) for f in dataclasses.fields(c)} - {None}
    keys |= {f.name for f in dataclasses.fields(windows.Window)} | devices.KEYS
    keys |= {"count", "layers", "window", "U", "g", "heat_flow", "outside", "cladding", "infill", "spacing", "grid"}
    assert {k for k in keys if k not in CODE} == set()


def test_page_names_every_value():
    values = (set(windows.GLAZINGS) | set(windows.FRAMES) | set(windows.SPACERS) | set(constants.THETA_INT)
              | set(constants.SHIELDING) | set(constants.R_SI) | set(constants.EMITTER_INSTALLATION)
              | set(constants.FLOOR_SYSTEMS) | set(constants.FLOOR_COVERINGS) | set(system.FLOOR_KEYS) | set(constants.PANEL_SYSTEMS) | set(system.PANEL_KEYS) | set(constants.RADIATOR_EXPONENT) - {"fussbodenheizung"} | set(system.LAYOUTS) | set(GROUPS)
              | {k for k in AZIMUTH if len(k) < 3})
    assert values - CODE == set()


def _row(key):
    line = next(line for line in PAGE.splitlines() if line.startswith(f"| `{key}`"))
    return [c.strip() for c in line.strip("|").split("|")]


def _value(text):
    return float(text.replace(",", "."))


def test_numbers_of_the_tables():
    for use, theta in constants.THETA_INT.items():
        assert [_value(x) for x in _row(use)[1:]] == [theta, constants.N_MIN[use]], use
    for key, f in constants.EMITTER_INSTALLATION.items():
        assert _value(_row(key)[2]) == f, key
    for key, s in (constants.FLOOR_SYSTEMS | constants.PANEL_SYSTEMS).items():
        assert _value(_row(key)[2].split()[0]) == s["cover"], key
    for key, (d, lam, _) in constants.FLOOR_COVERINGS.items():
        assert _value(_row(key)[2]) == round(d/lam, 2), key
    glass, frame = PAGE.split("| `frame` | Rahmen |")[0], PAGE.split("| `frame` | Rahmen |")[1]
    for key, z in windows.GLAZINGS.items():
        cells = re.search(rf"^\| `{key}` \|.*$", glass, re.M).group(0).strip("|").split("|")
        assert [_value(c) for c in cells[2:4]] == [z.U_g, z.g], key
    for key, z in windows.FRAMES.items():
        cells = re.search(rf"^\| `{key}` \|.*$", frame, re.M).group(0).strip("|").split("|")
        assert _value(cells[2]) == z.U_f, key


def test_material_page_is_up_to_date():
    r = subprocess.run([sys.executable, str(ROOT/"scripts"/"make_material_table.py"), "--check"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr + "\nRun python scripts/make_material_table.py"
