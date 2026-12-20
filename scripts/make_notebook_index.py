#!/usr/bin/env python
"""Write the notebook indexes from ``notebooks/toc.json`` and ``notebooks/names.json``.

Writes ``docs/examples.md`` (sections per part and topic, with the toctrees of
the documentation) and the notebook table between the ``<!-- toc:start -->``
and ``<!-- toc:end -->`` markers in ``README.md``. Run it after adding a
notebook::

    python scripts/make_notebook_index.py          # write
    python scripts/make_notebook_index.py --check  # fail if out of date

``test/test_notebook_index.py`` runs the check.
"""

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NB = ROOT/"notebooks"


def load():
    toc = json.loads((NB/"toc.json").read_text(encoding="utf-8"))
    names = json.loads((NB/"names.json").read_text(encoding="utf-8"))
    return toc, names


def examples_md(toc, names):
    out = ["# Notebooks", "",
           "Die Notebooks erklären die Physik und die Modellierung und sind zugleich",
           "Werkzeuge: Jedes endet mit einer Vorlage für den eigenen Aufbau. Sie sind",
           "hier mit ihren gespeicherten Ausgaben zu sehen; zum Selbstrechnen siehe",
           "{doc}`install`.", "",
           "Die Nummern folgen der Lesereihenfolge: Die Hunderterstelle ist der Teil",
           "des Büchleins, die Zehnerstelle das Thema, die letzte Ziffer die Position.", ""]
    for part in toc["parts"]:
        p = part["number"]
        out += [f"## {p}xx {part['title']}", "", part["intro"], ""]
        for chapter in part["chapters"]:
            out += [f"### {chapter['title']}", "", chapter["intro"], ""]
            for stem in chapter["notebooks"]:
                num = stem[:3]
                out.append(f"- {{doc}}`{num} {names[num]} <notebooks/{stem}>`")
            out.append("")
        out += ["```{toctree}", ":hidden:", f":caption: {p}xx {part['title']}", ""]
        out += [f"notebooks/{s}" for ch in part["chapters"] for s in ch["notebooks"]]
        out += ["```", ""]
    return "\n".join(out)


def readme_table(toc, names):
    rows = ["| Nr. | Name |", "|---|---|"]
    for part in toc["parts"]:
        for chapter in part["chapters"]:
            for stem in chapter["notebooks"]:
                num = stem[:3]
                rows.append(f"| {num} | [{names[num]}](notebooks/{stem}.ipynb) |")
    return "\n".join(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    toc, names = load()
    targets = {}
    targets[ROOT/"docs"/"examples.md"] = examples_md(toc, names)
    readme = (ROOT/"README.md").read_text(encoding="utf-8")
    new_readme = re.sub(r"(<!-- toc:start -->\n).*?(<!-- toc:end -->)",
                        lambda m: m.group(1) + readme_table(toc, names) + "\n" + m.group(2),
                        readme, flags=re.S)
    targets[ROOT/"README.md"] = new_readme
    stale = [p for p, text in targets.items()
             if not p.exists() or p.read_text(encoding="utf-8") != text]
    if args.check:
        if stale:
            print("out of date:", ", ".join(str(p.relative_to(ROOT)) for p in stale))
            return 1
        return 0
    for p in stale:
        p.write_text(targets[p], encoding="utf-8")
        print("wrote", p.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
