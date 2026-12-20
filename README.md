# homesweethome

**Bauphysik und Gebäudesimulation in Python: U-Werte, Tauwasser, Wärmebrücken,
Heizlast und thermische Gebäudemodelle, mit erklärenden Notebooks und einem
Begleitbüchlein.**

Das Repository hat drei Teile:

| Teil | Ordner | Inhalt |
|---|---|---|
| Bibliothek | `homesweethome/` | Materialdatenbank, Schichtaufbau und U-Wert (DIN EN ISO 6946), Glaser-Verfahren (DIN 4108-3), Schimmelkriterium (DIN 4108-2); geplant: instationäre Wärmeleitung, 2D-FEM für Wärmebrücken, Heizlast (DIN EN 12831-1), RC-Gebäudemodelle, Anlagentechnik |
| Notebooks | `notebooks/` | erklären die Physik und sind zugleich Werkzeuge für Bauherren („Privat-Ubakus“) |
| Büchlein | `book/` | *Ein Rundgang durch die Bauphysik*, LaTeX, im Stil des Optik-Buchs ([PDF](book/bauphysik.pdf)) |

Architektur, Gebäudemodell und Roadmap: [docs/architektur.md](docs/architektur.md).

## Installation

```bash
git clone https://github.com/aeberspaecher/homesweethome.git
cd homesweethome
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
python -m pip install -e ".[notebooks]"
jupyter lab notebooks
```

## In fünf Zeilen

```python
from homesweethome.materials import default_db
from homesweethome.assembly import Assembly, Layer
from homesweethome.glaser import glaser

db = default_db()
wand = Assembly([Layer(db["kalkputz"], 0.015), Layer(db["vollziegel"], 0.365),
                 Layer(db["mineralwolle_035"], 0.14), Layer(db["kalkzementputz"], 0.01)])
print(wand.summary())
print(glaser(wand).summary())
```

## Notebooks

| Nr. | Name |
|---|---|
| 100 | [Schichtaufbau und U-Wert](notebooks/100_schichtaufbau_u_wert.ipynb) |
| 110 | [Tauwasser und Glaser-Verfahren](notebooks/110_tauwasser_glaser.ipynb) |

## Tests

```bash
python -m pip install -e ".[test]"
python -m pytest
```

## Hinweis

Die Rechenverfahren folgen den Normen so weit, dass die Ergebnisse vergleichbar
sind, und benennen ihre Vereinfachungen. Die Materialwerte sind typische
Bemessungswerte. Für Nachweise gegenüber Behörden oder Fördergebern gelten die
Normen selbst, die Werte der verbauten Produkte und eine Fachplanung.

Lizenz: BSD-3-Clause.
