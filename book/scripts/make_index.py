"""Put \\index entries into the chapters from book/index.yaml.

For every entry and every chapter, \\index{sort@entry} goes after the first
match of one of its patterns in running text: not in comments, maths or the
argument of a command (headings, captions, box titles, item labels). The
script first removes all \\index{...} it finds, so it can be run again after
editing. Sort keys spell umlauts out (ä = ae) so that makeindex sorts them
as German dictionaries do.

    python scripts/make_index.py
"""
import re
from pathlib import Path

import yaml

BOOK = Path(__file__).resolve().parent.parent
INDEX = re.compile(r"\\index\{(?:[^{}]|\{[^{}]*\})*\}")


def sortkey(entry):
    s = entry.replace("$_2$", "2").replace("$", "")
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("Ä", "Ae"), ("Ö", "Oe"), ("Ü", "Ue"), ("ß", "ss")):
        s = s.replace(a, b)
    return s.lower()


def running_text(text):
    """Boolean per character: True in running text.

    Running text is outside maths, comments and the arguments of commands
    (headings, captions, box titles, item labels), except \\emph{...}: a
    definition counts as running text.
    """
    ok = [False]*len(text)
    stack, maths, comment = [], False, False
    k = 0
    while k < len(text):
        c = text[k]
        if comment:
            if c == "\n":
                comment = False
            k += 1
            continue
        if c == "%":
            comment = True
        elif c == "\\":
            if text.startswith("item[", k + 1):          # description label: skip to "]"
                k = text.index("]", k) + 1
                continue
            if text.startswith("emph{", k + 1):
                stack.append(True)
                k += 6
                continue
            k += 2
            continue
        elif c == "$":
            maths = not maths
        elif c == "{":
            stack.append(False)
        elif c == "}":
            if stack:
                stack.pop()
        else:
            ok[k] = all(stack) and not maths
        k += 1
    return ok


def main():
    terms = yaml.safe_load((BOOK/"index.yaml").read_text(encoding="utf-8"))
    compiled = [(e, re.compile(r"(?<![\w-])(?:" + "|".join(p for p in pats) + r")(?![\w-])"))
                for e, pats in terms.items()]
    total = 0
    for path in sorted((BOOK/"chapters").glob("ch*.tex")):
        text = INDEX.sub("", path.read_text(encoding="utf-8"))
        ok = running_text(text)
        inserts = []
        for entry, rx in compiled:
            for m in rx.finditer(text):
                if all(ok[m.start():m.end()]):
                    inserts.append((m.end(), "\\index{%s@%s}" % (sortkey(entry), entry)))
                    total += 1
                    break
        for pos, tag in sorted(inserts, reverse=True):
            text = text[:pos] + tag + text[pos:]
        path.write_text(text, encoding="utf-8")
    print(f"{total} index entries in {len(list((BOOK/'chapters').glob('ch*.tex')))} chapters")


if __name__ == "__main__":
    main()
