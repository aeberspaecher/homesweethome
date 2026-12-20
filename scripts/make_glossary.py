#!/usr/bin/env python
"""Write the glossary from ``docs/glossar.yaml``.

Writes ``docs/glossar.md`` for the documentation and
``book/chapters/appB_glossar.tex`` for the booklet, both sorted by term::

    python scripts/make_glossary.py          # write
    python scripts/make_glossary.py --check  # fail if out of date
"""

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT/"docs"/"glossar.yaml"
MD = ROOT/"docs"/"glossar.md"
TEX = ROOT/"book"/"chapters"/"appB_glossar.tex"


def _key(term):
    table = str.maketrans({"ä": "a", "ö": "o", "ü": "u", "ß": "ss", "Ä": "A", "Ö": "O", "Ü": "U"})
    return term.translate(table).casefold()


def load():
    entries = yaml.safe_load(SRC.read_text(encoding="utf-8"))
    return sorted(entries, key=lambda e: _key(e["term"]))


def glossary_md(entries):
    names = json.loads((ROOT/"notebooks"/"names.json").read_text(encoding="utf-8"))
    out = ["# Glossar", "",
           "Die wichtigsten Begriffe in einem Satz oder zwei, mit dem Notebook, das sie",
           "ausführlich behandelt. Die Quelle ist `docs/glossar.yaml`; das Skript",
           "`scripts/make_glossary.py` schreibt daraus diese Seite und den Anhang des Büchleins.", ""]
    for e in entries:
        head = f"**{e['term']}**"
        if e.get("symbol"):
            head += f" (${e['symbol']}$)"
        if e.get("unit"):
            head += f", in {e['unit']}"
        out.append(head)
        text = e["text"]
        if e.get("notebook"):
            n = str(e["notebook"])
            text += f" Notebook {n} ({names[n]})."
        out += [f": {text}", ""]
    return "\n".join(out)


def _tex(text):
    parts = text.split("$")
    for k in range(0, len(parts), 2):
        parts[k] = (parts[k].replace("%", r"\%").replace("&", r"\&").replace("−", "$-$")
                    .replace("≥", r"$\ge$").replace("²", r"\textsuperscript{2}")
                    .replace(" °C", r"~\si{\celsius}").replace("°C", r"\si{\celsius}")
                    .replace("ψ", r"$\psi$").replace("€", "Euro"))
    return "$".join(parts)


def glossary_tex(entries):
    out = ["% Written by scripts/make_glossary.py from docs/glossar.yaml; do not edit.",
           r"\chapter{Glossar}\label{app:glossar}", "",
           "Die wichtigsten Begriffe in einem Satz oder zwei, mit dem Notebook, das sie",
           "ausführlich behandelt.", "",
           r"\begin{description}"]
    for e in entries:
        head = _tex(e["term"])
        if e.get("symbol"):
            head += f" (${e['symbol']}$)"
        if e.get("unit"):
            head += f", in {_tex(e['unit'])}"
        text = _tex(e["text"])
        if e.get("notebook"):
            text += r" \Notebook{" + str(e["notebook"]) + "}."
        out.append(rf"  \item[{head}] {text}")
    out += [r"\end{description}", ""]
    return "\n".join(out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--check", action="store_true")
    args = p.parse_args(argv)
    entries = load()
    files = {MD: glossary_md(entries), TEX: glossary_tex(entries)}
    stale = [f for f, s in files.items() if not f.exists() or f.read_text(encoding="utf-8") != s]
    if args.check:
        for f in stale:
            print(f"out of date: {f.relative_to(ROOT)}")
        return 1 if stale else 0
    for f, s in files.items():
        f.write_text(s, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
