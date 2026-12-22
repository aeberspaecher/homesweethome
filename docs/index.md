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
- [Hauslabor](https://aeberspaecher.github.io/homesweethome/hauslabor/): die Beispielhäuser im Browser, mit Schiebereglern für
  U-Werte, Lüftung, Raumtemperatur und Heizung in drei Klimajahren (kühl, mittel, mild) mit der
  Stundensimulation über das Jahr, dazu Grundrisse mit der Heizlast je Raum, eine drehbare 3D-Ansicht, die
  Bauteilaufbauten mit Tauwasser- und Schimmelprüfung, eine Aufbau-Werkstatt, Kosten über die
  Jahre und ein Variantenvergleich. Ein eigenes Haus lässt sich aus einem Dutzend Angaben anlegen
  oder als Gebäudedatei (YAML oder JSON) laden und unter der Hausauswahl wieder löschen. Die Bibliothek rechnet dafür im Browser auch
  Sanierungsfahrplan, Sommerhitze, Schimmel an Ecken, die Spanne der Heizlast, den Abgleich mit dem
  Verbrauch, Wärmepumpe mit Photovoltaik und Schall sowie die Lüftung, und druckt daraus einen Bericht.
  Eine [Hilfe](https://aeberspaecher.github.io/homesweethome/hauslabor/hilfe.html) erklärt jede Funktion.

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
