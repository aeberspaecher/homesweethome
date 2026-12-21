# Ein Rundgang durch die Bauphysik

LaTeX-Quelle des Büchleins *Ein Rundgang durch die Bauphysik – Wärme, Feuchte
und Gebäudesimulation*, im Aufbau und Stil des Optik-Buchs *A Guided Tour of
Modern Optics*. Noch nicht geschriebene Kapitel erscheinen im PDF mit ihren
geplanten Abschnitten.

## Bauen

Voraussetzungen: TeX Live mit `latexmk`, `biber` und den Paketen `newpx`,
`koma-script`, `biblatex`, `siunitx`, `tcolorbox` und `babel-german` (Debian/Ubuntu:
`texlive-latex-extra texlive-fonts-extra texlive-science texlive-bibtex-extra
texlive-lang-german texlive-plain-generic cm-super biber latexmk`), für die Abbildungen
Python 3 mit dem Paket `homesweethome` aus diesem Repository
(`pip install -e "..[plot]"`).

    python scripts/make_index.py   # nach Änderungen an Kapiteln: Stichwörter aus index.yaml setzen
    make            # geänderte Abbildungen, dann das PDF
    make figures    # nur die Abbildungen
    make clean

Das PDF landet in `bauphysik.pdf`, Nebenprodukte in `build/`.

## Aufbau

| Pfad | Inhalt |
|---|---|
| `book.tex` | Hauptdatei: A4, KOMA-Script `scrbook` |
| `tex/preamble.tex` | Pakete, Hausstil, Kästen, Aufgaben (wie im Optik-Buch, deutsch) |
| `tex/simple_math.sty` | Mathe-Makros aus [simpleMath](https://github.com/aeberspaecher/simpleMath) |
| `tex/chapters.tex` | Teile und Reihenfolge der Kapitel |
| `frontmatter/`, `chapters/` | der Text, eine Datei je Kapitel |
| `figures/src/fig_*.py` | ein Skript je Abbildung, rechnet mit `homesweethome` |
| `figures/src/bookstyle.py` | gemeinsamer Abbildungsstil: LaTeX-Schriften, Größen, Farben |
| `figures/pdf/` | die erzeugten Abbildungen |
| `bib/bauphysik.bib` | Literatur und Normen |

## Konventionen

- **Notebooks** werden nur mit `\notebook{NNN}` genannt („Notebook NNN (Name)“),
  oder mit `\nb{NNN}` in Aufzählungen nach dem Wort „Notebooks“. Die Namen kommen
  direkt aus `../notebooks/names.json`; `make` erzeugt daraus `tex/notebooks.tex`
  und die Tabelle im Anhang. Eine unbekannte Nummer bricht den Bau ab.
- **Abbildungen** werden in `bookstyle.py` auf Textbreite (5,78 in) oder die
  Hälfte gesetzt und zu 100 % eingebunden, damit die Beschriftung (9 pt Palatino)
  zum Text passt. Achsen mit Dezimalkomma über `bookstyle.comma_axes`.
- **Zahlen** mit Dezimalkomma, Einheiten mit `siunitx` (`locale=DE`).
