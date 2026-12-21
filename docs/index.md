# homesweethome

```{include} ../README.md
:start-after: <!-- docs:about-start -->
:end-before: <!-- docs:about-end -->
```

## Wo anfangen

- {doc}`install`: Installation in eine virtuelle Umgebung.
- {doc}`examples`: die Notebooks mit Erklärungen und Werkzeugen, zum Beispiel
  Notebook 100 (Schichtaufbau und U-Wert) als U-Wert-Rechner für den eigenen Aufbau.
- {doc}`conventions`: Einheiten, Vorzeichen und Normbezüge.
- {doc}`architektur`: wie die Bibliothek aufgebaut ist, Gebäudeformat und Module.
- {doc}`api/index`: alle Module, Klassen und Funktionen.
- [Hausregler](https://aeberspaecher.github.io/homesweethome/hausregler/): die Beispielhäuser im Browser, mit Schiebereglern für
  U-Werte, Lüftung, Raumtemperatur und Heizung in drei Klimajahren (kühl, mittel, mild) mit der
  Stundensimulation über das Jahr, dazu Grundrisse mit der Heizlast je Raum, die
  Bauteilaufbauten mit Tauwasser- und Schimmelprüfung, eine Aufbau-Werkstatt, Kosten über die
  Jahre und ein Variantenvergleich. Eigene Gebäudedateien (YAML oder JSON) rechnet die Seite mit
  der Bibliothek selbst im Browser.

Das Begleitbüchlein *Ein Rundgang durch die Bauphysik* liegt als
[PDF im Repository](https://github.com/aeberspaecher/homesweethome/blob/main/book/bauphysik.pdf).

```{toctree}
:hidden:

install
examples
conventions
glossar
architektur
api/index
```
