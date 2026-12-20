"""The notebook register: every notebook has a name and a place in toc.json."""
import json
import pathlib

NB = pathlib.Path(__file__).resolve().parent.parent / "notebooks"


def test_names_and_toc_match_files():
    names = json.loads((NB / "names.json").read_text(encoding="utf-8"))
    toc = json.loads((NB / "toc.json").read_text(encoding="utf-8"))
    files = sorted(p.stem for p in NB.glob("[0-9][0-9][0-9]_*.ipynb"))
    listed = [s for part in toc["parts"] for ch in part["chapters"] for s in ch["notebooks"]]
    assert sorted(listed) == files
    assert sorted(names) == sorted(f[:3] for f in files)
    assert listed == sorted(listed), "toc.json must follow the numbering"
