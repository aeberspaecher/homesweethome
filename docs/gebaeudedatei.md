# Die Gebäudedatei

Eine Textdatei beschreibt das ganze Haus: Standort, Aufbauten der Wände und Dächer, Räume mit ihren Flächen und die
Heizung. Alles andere rechnet homesweethome daraus: Heizlast je Raum, Jahressimulation, Tauwasser, Sanierungsfahrplan
und hydraulischen Abgleich. Das Hauslabor im Browser und die Python-Bibliothek lesen dieselbe Datei.

Diese Seite erklärt jede Angabe. Zum Nachschlagen:

- [Die kleinste Datei](#die-kleinste-datei) und [wie die Teile zusammenhängen](#wie-die-teile-zusammenhängen)
- [Haus und Standort](#haus-und-standort)
- [Aufbauten (`assemblies`)](#aufbauten-assemblies): Schichten, Fenster, U-Werte
- [Räume (`rooms`)](#räume-rooms) und [ihre Flächen (`elements`)](#flächen-eines-raums-elements)
- [Heizflächen (`emitters`)](#heizflächen-emitters) und [Heizkreise (`heating`)](#heizkreise-heating)
- [Wärmepumpe](#wärmepumpe-eine-eigene-datei): eine eigene Datei
- [Prüfen und häufige Fehler](#prüfen-und-häufige-fehler)
- [Ein vollständiges Beispiel](#ein-vollständiges-beispiel)

**Niemand muss bei null anfangen.** Drei Wege führen zu einer Datei, die man danach nur noch verfeinert:

- Im [Hauslabor](https://aeberspaecher.github.io/homesweethome/hauslabor/) legt „+ Neues Haus“ auf der Seite „Häuser“
  ein Haus aus Baujahr und Maßen an, mit pauschalen U-Werten. Unter „Gebäudedatei bearbeiten“ steht es als Text.
- In Python macht `homesweethome.typology.quick_house` dasselbe, siehe Notebook 001 (Mein Haus erfassen).
- Fünf Beispielhäuser stehen im Hauslabor bereit, eine Kopie davon lässt sich ändern. Als Dateien liegen sie in
  [`homesweethome/data/buildings`](https://github.com/aeberspaecher/homesweethome/tree/main/homesweethome/data/buildings).

## Die kleinste Datei

Ein Raum für das ganze Geschoss, U-Werte statt Schichten, keine Heizung. Das reicht für eine erste Heizlast:

```yaml
name: Mein Haus
location: {theta_e: -12.0, theta_me: 9.5}
n50: 6.0
ground: {area: 80.0, perimeter: 36.0}

assemblies:
  aussenwand: {U: 1.4}
  fenster: {U: 2.7, g: 0.5}
  dach: {U: 0.8}
  bodenplatte: {U: 1.0}

rooms:
  - name: Erdgeschoss
    floor: EG
    area: 64.0
    height: 2.5
    elements:
      - {assembly: aussenwand, area: 85.0, to: outside, orientation: N}
      - {assembly: fenster, area: 8.0, to: outside, orientation: S}
      - {assembly: fenster, area: 6.0, to: outside, orientation: W}
      - {assembly: dach, area: 80.0, to: outside, tilt: 0}
      - {assembly: bodenplatte, area: 80.0, to: ground, tilt: 0}
```

Im Hauslabor fügt man den Text unter „Gebäudedatei bearbeiten“ ein und klickt „Rechnen“. In Python:

```python
from homesweethome.building import load
from homesweethome.heatload import heat_load

haus = load("mein_haus.yaml")
print(haus.check())                  # Liste der gefundenen Probleme, leer ist gut
print(heat_load(haus).summary())
```

### YAML in fünf Regeln

- `schlüssel: wert`, mit Leerzeichen nach dem Doppelpunkt.
- Einrückung zeigt, was wozu gehört. Leerzeichen verwenden, keine Tabulatoren.
- `- ` beginnt einen Eintrag einer Liste, zum Beispiel einen Raum.
- Kurz geht es in einer Zeile: `{a: 1, b: 2}` statt eingerückter Schlüssel, `[a, b]` statt einer Liste mit Strichen.
- **Dezimalpunkt statt Komma:** `2.5`, nicht `2,5`. Hinter `#` steht ein Kommentar.

JSON mit denselben Schlüsseln geht auch.

### Einheiten

Längen in m (auch Schichtdicken und Rohre: 2 cm sind `0.02`), Flächen in m², Temperaturen in °C, U-Werte in W/(m²K),
Leistungen in W.

## Wie die Teile zusammenhängen

Die Teile der Datei verweisen mit Namen aufeinander. In den roten Pfeilen stecken die meisten Tippfehler: Der Name muss
genau gleich geschrieben sein, auch in Groß- und Kleinschreibung.

![Verweise in der Gebäudedatei: Flächen nennen Aufbau und Nachbarraum, Stränge nennen Heizkörper](figures/gebaeudedatei_namen.png)

## Haus und Standort

Die Schlüssel der obersten Ebene. Pflicht ist nur `rooms`.

| Schlüssel | Vorgabe | Bedeutung |
|---|---|---|
| `name` | leer | Name des Hauses |
| `year` | keine | Baujahr. Die Heizlast nutzt es nicht. Das Hauslabor warnt damit etwa vor Asbest, und der Sanierungsfahrplan zählt bei Asbestzement die Entsorgung mit. |
| `location` | siehe unten | Standort und Auslegungstemperaturen |
| `n50` | `4.0` | Luftwechsel bei 50 Pa in 1/h aus dem Blower-Door-Test. Die Beispielhäuser haben 8 (1928), 6 (1965) und 4 (1995). Mehr in Notebook 320 (Luftdichtheit). |
| `shielding` | `moderate` | Windschutz durch die Umgebung: `none` (freie Lage), `moderate`, `good` (dicht umbaut) |
| `delta_U_tb` | `0.10` | Zuschlag für Wärmebrücken in W/(m²K) auf jede Fläche der Hülle. 0,10 ohne Nachweis, 0,05 mit Details nach DIN 4108 Beiblatt 2, 0,15 bei Innendämmung, durch die massive Bauteile wie Betondecken stoßen (DIN/TS 12831-1) |
| `ground` | keine | Maße der Bodenplatte. Nötig, sobald eine Fläche `to: ground` hat |
| `groundwater_shallow` | `false` | `true`, wenn Grundwasser weniger als 1 m unter der Bodenplatte steht |
| `assemblies` | leer | die [Aufbauten](#aufbauten-assemblies) |
| `rooms` | Pflicht | die [Räume](#räume-rooms) |
| `heating` | keine | die [Heizkreise](#heizkreise-heating) |

**`location`:**

| Schlüssel | Vorgabe | Bedeutung |
|---|---|---|
| `name` | leer | Ort, nur zur Anzeige |
| `theta_e` | `-12.0` | Norm-Außentemperatur in °C, nach Postleitzahl in DIN/TS 12831-1. Sie bestimmt die Heizlast. |
| `theta_me` | `9.5` | Jahresmittel der Außentemperatur in °C, für den Verlust ins Erdreich |
| `latitude`, `longitude` | `51.0`, `10.0` | Lage in Grad, für den Sonnenstand in der Hitzewoche |

Das Wetter der Jahressimulation steht nicht in der Datei. Im Hauslabor wählt man ein Klimajahr. In Python übergibt man
Klimadaten, siehe Notebook 500 (Klimadaten).

**`ground`** beschreibt die *ganze* Bodenplatte des Hauses, nicht den einzelnen Raum. Nach DIN EN ISO 13370 verliert der
Boden vor allem am Rand Wärme.

| Schlüssel | Vorgabe | Bedeutung |
|---|---|---|
| `area` | Fläche des Elements | Fläche der Bodenplatte in m² |
| `perimeter` | keine | Umfang in m, soweit er an Außenluft grenzt. An einem beheizten Anbau zählt er nicht. |
| `wall_thickness` | `0.3` | Dicke der Außenwand in m |

## Aufbauten (`assemblies`)

Jeder Aufbau bekommt einen Namen und wird danach beliebig oft verwendet. Es gibt drei Arten, ihn zu beschreiben:

```yaml
assemblies:
  aussenwand:                    # 1. Schichten von innen nach außen: [Material, Dicke in m]
    name: Hochlochziegel 30 cm, verputzt
    layers: [[kalkputz, 0.015], [hlz_1400, 0.30], [kalkzementputz, 0.02]]
  fenster:                       # 2. Fenster aus Verglasung und Rahmen
    window: {width: 1.2, height: 1.3, glazing: zweifach, frame: kunststoff}
  tuer: {U: 1.8}                 # 3. nur ein U-Wert
```

Welche Art passt, hängt davon ab, was man weiß und wissen will:

| | Heizlast | Speichern im Sommer | Tauwasser und Schimmel | Sonne durchs Glas |
|---|---|---|---|---|
| `layers` | ja | ja, außer mit Balken | ja | – |
| `window` | ja | – | – | ja |
| `U` | ja | nein | nein | nur mit `g` |

Schichten mit Balken speichern in der Jahressimulation keine Wärme, sie zählen dort nur mit ihrem U-Wert.

### Angaben, die für jeden Aufbau gehen

| Schlüssel | Vorgabe | Bedeutung |
|---|---|---|
| `name` | Name des Aufbaus | Beschreibung, nur zur Anzeige |
| `protected` | `false` | Denkmal: Die Fassade darf außen nicht verändert werden. Der Sanierungsfahrplan dämmt sie innen. |
| `joist_ends` | `false` | In der Wand liegen hölzerne Balkenköpfe. Das löst nur Hinweise aus, gerechnet wird ihre Feuchte nicht. |
| `light_frame` | `false` | Holztafelwand eines Fertighauses. Der Fahrplan nimmt vor dem Dämmen die alte Bekleidung ab, das Hauslabor weist auf Folie, Fugen und Schadstoffe hin. |

### Namen, die das Hauslabor kennt

In Python sind die Namen frei. Das Hauslabor ordnet Flächen nach dem **Namen des Aufbaus** einer Gruppe zu, für die
Heizlast unter dem Hausbild, Regler, Maßnahmen und Feuchteprüfung. Eine Fläche mit unbekanntem Namen, etwa `nordwand`, fehlt
dort, und das Hauslabor weist darauf hin. Für Bauteile der Hülle deshalb diese Namen verwenden:

| Gruppe | Namen |
|---|---|
| Außenwände | `aussenwand`, `aussenwand_strasse`, `aussenwand_hof`, `aussenwand_dg`, `giebelwand`, `kniestock`, `anbau_wand` |
| Dach und oberste Decke | `dach`, `flachdach`, `dachschraege`, `oberste_decke`, `kehlbalkendecke`, `anbau_flachdach`, `anbau_decke` |
| Boden | `boden`, `bodenplatte`, `kellerdecke`, `anbau_boden` |
| Fenster | `fenster`, `dachfenster`, `anbau_fenster` |
| Haustür | `tuer` |

Innenwände und Decken zwischen beheizten Räumen dürfen heißen, wie sie wollen.

### Schichten (`layers`)

Die Reihenfolge ist immer **von innen nach außen**, bei der Decke zum Dachraum also von unten nach oben und beim Fußboden
von oben nach unten. Alle Materialnamen stehen unter {doc}`materialien`.

| Schlüssel neben `layers` | Vorgabe | Werte |
|---|---|---|
| `heat_flow` | `horizontal` | Richtung des Wärmestroms: `horizontal` für Wände, `up` für Dächer und oberste Decken, `down` für Böden und Kellerdecken |
| `outside` | `air` | Was hinter der letzten Schicht kommt: `air` (Außenluft), `ventilated` (belüftete Luftschicht hinter Ziegeln oder Fassadenplatten), `unheated` (Innenluft auf beiden Seiten, für Innenwände), `ground` (Erdreich) |
| `cladding` | leer | Schichten außerhalb der belüfteten Luft, nur für die Zeichnung. Braucht `outside: ventilated`. Ausnahme: Steht hier bei einer Außenwand `faserzement` und ist das Haus von 1993 oder älter (`year`), zählt der Sanierungsfahrplan Abbau und Entsorgung von Asbestzement mit. |

`heat_flow` und `outside` legen die Wärmeübergangswiderstände nach DIN EN ISO 6946 fest.

Eine Schicht schreibt man auf eine von diesen Arten:

| Schicht | Schreibweise |
|---|---|
| Material | `[vollziegel, 0.365]`, ausführlich `{material: vollziegel, d: 0.365}` |
| ruhende Luft | `[luft, 0.04]` oder `{air: true, d: 0.04}` |
| Balken, Sparren oder Ständer | `{d: 0.20, frame: nadelholz, infill: mineralwolle_035, frame_width: 0.08, spacing: 0.70}` |

Bei Balken bedeutet:

| Schlüssel | Bedeutung |
|---|---|
| `d` | Höhe der Balken gleich Dicke der Schicht in m |
| `frame` | Material der Balken |
| `infill` | Material dazwischen. Ohne Angabe oder mit `luft` liegt ruhende Luft im Gefach. |
| `frame_width` | Breite eines Balkens in m |
| `spacing` | Abstand von Balkenmitte zu Balkenmitte in m, nicht die lichte Weite |
| `grid` | Buchstabe für die Richtung: gleicher Buchstabe längs, verschiedener quer. Ohne Angabe liegen Hölzer mit gleicher Breite und gleichem Abstand übereinander, andere kreuzen sich. |

Ein Steildach mit gedämmten Sparren, Lattung hinter dem Gipskarton und Ziegeldeckung:

```yaml
assemblies:
  dachschraege:
    heat_flow: up
    outside: ventilated
    layers:
      - [gipskarton, 0.0125]
      - {d: 0.03, frame: nadelholz, frame_width: 0.05, spacing: 0.40, grid: B}   # Lattung, quer
      - [dampfbremse_2, 0.0002]
      - {d: 0.20, frame: nadelholz, infill: mineralwolle_035, frame_width: 0.08, spacing: 0.70}
      - [holzfaser_040, 0.06]
    cladding:                                        # gezeichnet, nicht gerechnet
      - {d: 0.03, frame: nadelholz, frame_width: 0.05, spacing: 0.70}            # Konterlattung
      - {d: 0.03, frame: nadelholz, frame_width: 0.05, spacing: 0.34, grid: B}   # Traglattung
      - [dachziegel, 0.015]
```

![Steildach mit Lattung hinter Gipskarton und Ziegeldeckung](figures/dach_lattung.png)

Eine Luftschicht, die außen offen ist, etwa unter Dachziegeln, ist keine ruhende Luft. Der Aufbau endet dann innen davor,
und `outside: ventilated` sagt den Rest. Mauerfugen brauchen keine eigene Schicht, sie stecken in den Materialwerten.

**Eigene Materialien:** Das Hauslabor kennt nur die mitgelieferten. Dort nimmt man das ähnlichste oder gibt den U-Wert an. In
Python geht eine CSV-Datei in der Form von `homesweethome/data/materials.csv`.

```python
from homesweethome.materials import default_db, load_csv

db = default_db()
db.update(load_csv("meine_materialien.csv"))
haus = load("mein_haus.yaml", db)
```

### Fenster (`window`)

| Schlüssel | Vorgabe | Bedeutung |
|---|---|---|
| `width`, `height` | Pflicht | Außenmaß des Rahmens in m |
| `glazing` | `zweifach` | Verglasung, siehe unten |
| `frame` | `kunststoff` | Rahmen, siehe unten |
| `spacer` | `warme_kante` | Abstandhalter am Glasrand: `aluminium` (alte Isolierverglasung), `edelstahl`, `warme_kante`, `keiner` (Einfachglas) |
| `frame_width` | `0.115` | sichtbare Rahmenbreite in m |
| `mullions` | `0` | Zahl der senkrechten Pfosten, 1 beim zweiflügeligen Fenster |
| `psi_g` | aus `spacer` | Wärmebrücke des Glasrands in W/(mK), wenn sie im Datenblatt steht |

| `glazing` | Verglasung | U<sub>g</sub> | g |
|---|---|---|---|
| `einfach` | Einfachglas | 5,8 | 0,85 |
| `zweifach_luft` | Isolierglas ohne Beschichtung, etwa 1970 bis 1995 | 2,8 | 0,76 |
| `zweifach` | Zweifach-Wärmeschutzglas | 1,1 | 0,60 |
| `dreifach` | Dreifach-Wärmeschutzglas | 0,6 | 0,50 |
| `dreifach_passiv` | Dreifachglas mit Krypton | 0,5 | 0,50 |
| `kasten` | Kastenfenster, zweimal Einfachglas | 2,8 | 0,76 |
| `kasten_saniert` | Kastenfenster, innen Wärmeschutzglas | 0,9 | 0,52 |

| `frame` | Rahmen | U<sub>f</sub> |
|---|---|---|
| `holz_alt` | Holz, alt (68 mm) | 1,9 |
| `holz` | Holz (78 bis 92 mm) | 1,3 |
| `kunststoff_alt` | Kunststoff, 3 Kammern | 1,8 |
| `kunststoff` | Kunststoff, 5 bis 6 Kammern | 1,2 |
| `alu_ohne_trennung` | Aluminium ohne thermische Trennung | 5,9 |
| `alu` | Aluminium, thermisch getrennt | 1,6 |
| `passivhaus` | gedämmter Passivhausrahmen | 0,8 |
| `kasten` | zwei Holzflügel eines Kastenfensters | 1,2 |

Der U-Wert des ganzen Fensters folgt daraus nach DIN EN ISO 10077-1, siehe Notebook 130 (Fenster).

### Nur ein U-Wert (`U`)

`{U: 0.9}` genügt für die Heizlast. Der U-Wert schließt die Wärmeübergänge ein, wie er im Energieausweis oder im
Datenblatt steht. Beim Boden auf Erdreich ist der Wert *ohne* Erdreich gemeint, das rechnet die Bibliothek dazu.

`g` macht daraus ein Fenster: `{U: 2.7, g: 0.5}`. Es ist der g-Wert des **ganzen** Fensters samt Rahmen, als Bruch und rund 30 %
kleiner als der des Glases. Ohne `g` kommt durch die Fläche keine Sonne.

Stehen `U` und `layers` im selben Aufbau, gilt nur `U`.

## Räume (`rooms`)

| Schlüssel | Vorgabe | Bedeutung |
|---|---|---|
| `name` | Pflicht | Name, im ganzen Haus nur einmal. Auf ihn zeigen `to` und die Heizkörper. |
| `area` | aus `outline` | Grundfläche innen in m². Pflicht, wenn kein `outline` da ist. |
| `height` | `2.5` | lichte Höhe in m |
| `floor` | leer | Geschoss: `KG`, `EG`, `OG`, `1. OG`, `2. OG`, `DG`. Reine Zahlen in Anführungszeichen: `"0"`. |
| `use` | `wohnen` | Nutzung, bestimmt Temperatur und Mindestluftwechsel |
| `theta` | nach `use` | Raumtemperatur in °C, wenn sie von der Norm abweichen soll |
| `n_min` | nach `use` | Mindestluftwechsel in 1/h, nur für die Heizlast |
| `heated` | `true` | `false` für unbeheizte Räume wie Garage oder Abstellraum |
| `volume` | `area` × `height` | Luftvolumen in m³, für Räume unter Dachschrägen |
| `elevation` | keine | Höhe der Raummitte über dem Gelände in m. Wirkt erst über 10 m, dort ist es windiger. |
| `outline` | keine | Umriss für den Grundriss, siehe unten |
| `outline_share` | `1.0` | Anteil des Umrisses, der als Raumfläche zählt, etwa 0,85, wenn ein Raum für ein ganzes Geschoss mit Innenwänden steht |
| `elements` | leer | die [Flächen](#flächen-eines-raums-elements) des Raums |
| `emitters` | leer | die [Heizflächen](#heizflächen-emitters) des Raums |

### Nutzung (`use`)

| `use` | Temperatur in °C | Mindestluftwechsel in 1/h |
|---|---|---|
| `wohnen` | 20 | 0,5 |
| `schlafen` | 20 | 0,5 |
| `kind` | 20 | 0,5 |
| `arbeiten` | 20 | 0,5 |
| `kueche` | 20 | 0,5 |
| `bad` | 24 | 0,5 |
| `wc` | 20 | 0,5 |
| `flur` | 20 | 0,5 |
| `treppenhaus` (außerhalb der Wohnung) | 15 | 0,5 |
| `abstell` | 15 | 0,5 |
| `keller` (beheizt) | 10 | 0,5 |

Das sind Raumarten für die Norm-Heizlast nach DIN EN 12831-1. Ein unbekanntes Wort rechnet mit 20 °C und 0,5 /h, und das Programm weist darauf hin.

### Umriss (`outline`)

Die Ecken des Raums in m, der Reihe nach, Innenmaße, x nach Osten und y nach Norden. Alle Geschosse haben denselben
Nullpunkt.

```yaml
outline: [[0, 0], [5, 0], [5, 4], [3, 4], [3, 6], [0, 6]]   # ein L mit 26 m²
```

Der Umriss dient der Zeichnung. Haben **alle** Räume eines Geschosses einen, wird der Grundriss maßstäblich, sonst bleibt er ein Schema.
Auf die Rechnung wirkt der Umriss nur, wenn `area` fehlt. Die Wandflächen trägt man in jedem Fall selbst ein.

### L-Form, Erker, Dachschräge

- **Ein Raum bleibt ein Raum**, egal welche Form er hat. Ein L nicht in zwei Räume teilen: Die gedachte Trennwand gibt es nicht.
- Einmal innen herumgehen und jedes Wandstück eintragen. Stücke mit gleicher Richtung und gleichem Nachbarn dürfen in
  eine Zeile.
- Unter der **Dachschräge** bekommt das Dach seine Fläche entlang der Schräge, dazu `tilt` und `orientation`. Das kleinere Volumen
  steht in `volume`. In Python rechnet es `homesweethome.building.sloped_room_volume` aus. Ein Beispiel ist das Siedlungshaus in
  Notebook 302 (Altbau mit ausgebautem Dach).

## Flächen eines Raums (`elements`)

Jede Fläche des Raums ist ein Eintrag: Wand, Fenster, Tür, Decke, Boden.

| Schlüssel | Vorgabe | Bedeutung |
|---|---|---|
| `assembly` | Pflicht | Name des Aufbaus |
| `area` | Fenster: Breite × Höhe | Fläche in m². Nur bei Aufbauten mit `window` darf sie fehlen. Fenster und Türen von der Wand abziehen. |
| `count` | `1` | Anzahl gleicher Teile, vervielfacht die Fläche |
| `to` | `outside` | was dahinter liegt, siehe unten |
| `b_u` | keine | Temperaturfaktor, Pflicht bei `to: unheated` |
| `orientation` | wie Süden | Himmelsrichtung, für die Sonne |
| `tilt` | `90` | Neigung in Grad: 90 Wand, 45 Dachschräge, 0 Flachdach, Decke und Boden |
| `opening` | nur Fenster `true` | `true` für Außentüren: Durch ihre Fugen zieht Luft. |
| `heat_flow` | vom Aufbau | überschreibt die Richtung des Wärmestroms für diese Fläche |
| `perimeter` | aus `ground` | freier Umfang dieser Bodenfläche in m |
| `name` | Name des Aufbaus | Bezeichnung in Tabellen, etwa `haustuer` |

### Was dahinter liegt (`to`)

| `to` | Bedeutung | dazu gehört |
|---|---|---|
| `outside` | Außenluft | `orientation`, beim Dach `tilt` |
| `ground` | Erdreich unter der Bodenplatte | `ground` in der obersten Ebene |
| `unheated` | unbeheizter Bereich, der nicht als Raum beschrieben ist, etwa Dachboden oder Keller | `b_u` |
| `neighbour` | Nachbarhaus hinter der Trennwand | nichts, wenn dort geheizt wird |
| Name eines Raums | Nachbarraum im Haus | derselbe Eintrag auch im anderen Raum |

**`b_u`** sagt, wie kalt es dahinter ist: 1 wie draußen, 0 wie im Raum. Richtwerte:

| Bereich | `b_u` |
|---|---|
| Dachraum unter ungedämmtem Dach | 0,9 |
| Keller mit Fenstern oder Außentür | 0,8 |
| Keller ohne Fenster und Außentür | 0,5 |
| leer stehendes Nachbarhaus (`to: neighbour`) | 0,7 |

**Himmelsrichtungen** sind englisch abgekürzt: `N`, `NE`, `E`, `SE`, `S`, `SW`, `W`, `NW`, dazu die Zwischenrichtungen wie `SSW`. Osten ist
also `E`, nicht `O`. Ohne Angabe rechnet die Simulation mit Süden. Bei Fenstern sollte die Richtung deshalb nie fehlen.

**`tilt` nicht vergessen:** Ein Flachdach ohne `tilt: 0` bekommt in der Simulation die Sonne einer Südwand.

**`count` und Fugen:** Für den Windeinfluss zählt ein Eintrag als eine Öffnung, auch mit `count: 3`. Wer es genau will, gibt
jedem Fenster eine Zeile.

### Außenmaß oder Innenmaß?

- **Hülle** (Außenwand, Dach, Bodenplatte, Kellerdecke): **Außenmaße**, geteilt in der Mitte der Innenwände. Der
  Wärmebrückenzuschlag ist darauf abgestimmt.
- **Raumfläche, Umriss und Innenwände: Innenmaße.**

![Grundriss mit Außenmaßen für die Hülle und Innenmaßen für Raum und Innenwand](figures/gebaeudedatei_masse.png)

Die Raumflächen ergeben zusammen deshalb weniger als die Grundfläche des Hauses. Das ist richtig so. Eine etwas ungenaue
Raumfläche ändert die Heizlast kaum, denn die Verluste hängen an den Bauteilflächen.

### Innenwände stehen in beiden Räumen

Grenzt das Bad an den Flur, steht die Wand im Bad mit `to: Flur` und im Flur mit `to: Bad`, mit **gleichem Aufbau und gleicher Fläche**.
Die Heizlast eines Raums sieht nur seine eigenen Einträge. Die Simulation erkennt das Paar daran, dass Aufbau und Fläche übereinstimmen, und zählt es einmal.
Wer Innenwände weglässt, bekommt die Heizlast des Hauses trotzdem richtig, aber nicht die von Räumen verschiedener Temperatur.

### Unbeheizte Räume

Für einen Keller oder Dachboden genügt meist `to: unheated` mit `b_u`. Genauer geht es mit einem eigenen Raum und `heated: false`.
Ohne `theta` folgt seine Temperatur in der Heizlast aus seiner Wärmebilanz:

```yaml
assemblies:
  aussenwand: {U: 0.5}
  garagenwand: {U: 1.8}
  garagentor: {U: 3.5}
  innenwand: {U: 2.0}
  dach: {U: 0.3}
rooms:
  - name: Arbeiten
    use: arbeiten
    area: 14.0
    elements:
      - {assembly: aussenwand, area: 22.0, to: outside, orientation: S}
      - {assembly: dach, area: 16.0, to: outside, tilt: 0}
      - {assembly: innenwand, area: 10.0, to: Garage}
  - name: Garage
    use: abstell
    heated: false
    area: 18.0
    elements:
      - {assembly: garagenwand, area: 30.0, to: outside, orientation: N}
      - {assembly: garagentor, area: 5.0, to: outside, orientation: W, opening: true}
      - {assembly: dach, area: 20.0, to: outside, tilt: 0}
      - {assembly: innenwand, area: 10.0, to: Arbeiten}
```

### Trennwand zum Nachbarhaus

`{assembly: trennwand_nachbar, area: 42.0, to: neighbour, orientation: S}` verliert keine Wärme, solange nebenan
geheizt wird, speichert sie aber. Steht das Nachbarhaus leer, kommt `b_u: 0.7` dazu. Beispiel: Notebook 304 (Stadthaus 1905 mit geschützter Fassade).

## Heizflächen (`emitters`)

Die Heizung ist freiwillig und ändert die Heizlast nicht. Es gibt zwei Stufen:

1. **Nur `emitters` in den Räumen:** Die Bibliothek sagt, welchen Vorlauf jeder Raum braucht und welcher Heizkörper bremst.
2. **Dazu `heating` mit Kreisen und Strängen:** Damit gehen hydraulischer Abgleich, Pumpe und Schema.

Im Hauslabor kann man beides auch in ein Formular eintragen, unter „Heizkörper und Stränge eintragen“. Es schreibt dieselben Angaben in die Datei.

```yaml
emitters:
  - {type: 22, height: 0.6, length: 1.4}                                     # Plattenheizkörper
  - {kind: gliederheizkoerper, height: 0.6, depth: 0.16, sections: 20}       # Stahlradiator
  - {name: Bad Handtuch, kind: badheizkoerper, phi_n: 700}                   # Leistung vom Typenschild
  - {name: Bad Boden, kind: fussbodenheizung, area: 8, q: 60, theta_v: 40, theta_r: 33}
```

Es gibt fünf Arten von Einträgen. Jede hat eigene Schlüssel, andere werden mit einer Fehlermeldung abgelehnt:

| Art | Schlüssel | Bedeutung |
|---|---|---|
| Plattenheizkörper | `type`, `height`, `length` | Typ `10`, `11`, `21`, `22` oder `33`, Höhe 0,3 bis 0,9 m (Typ 10: ab 0,4 m), Länge in m |
| Gliederheizkörper | `sections`, `height`, `depth` | Zahl der Glieder, Höhe, Tiefe: `0.11`, `0.16` oder `0.22` m (Höhe 0,45 bis 1,0 m), `0.25` m (nur Höhe 0,3 m) |
| mit bekannter Leistung | `kind`, `phi_n`, `n`, `rating` | Normleistung in W vom Typenschild |
| Fußbodenheizung | `kind: fussbodenheizung`, `area`, `spacing`, dazu der Aufbau (`system`, `covering`, `screed`, `insulation`) oder `q`, `theta_v`, `theta_r` | siehe unten |
| Wand- oder Deckenheizung | `kind: wandheizung` oder `kind: deckenheizung`, `area`, `spacing`, `assembly`, dazu der Aufbau (`system`, `covering`, `plaster`, `insulation`) oder `q`, `theta_v`, `theta_r` | siehe unten |

Die erste Ziffer beim Typ zählt die Platten, die zweite die Konvektorbleche: Typ 22 hat zwei Platten und zwei Bleche. Ohne Datenblatt gelten
typische Katalogwerte, andere Fabrikate weichen um einige Prozent ab.

**Mit bekannter Leistung:** `kind` ist `plattenheizkoerper` (Vorgabe), `gliederheizkoerper`, `badheizkoerper` oder `konvektor`. `phi_n` gilt bei 75 °C Vorlauf, 65 °C Rücklauf und 20 °C im
Raum. Alte Datenblätter nennen oft 90/70/20, dann gehört `rating: [90, 70, 20]` dazu. `n` ist der Heizkörperexponent, falls er im Datenblatt steht.

**Fußbodenheizung:** `area` ist die beheizte Fläche in m², `spacing` der Rohrabstand in m (0,05 bis 0,4, Vorgabe 0,15). Die Leistung kommt auf einem von zwei Wegen in die Datei:

- **Aufbau bekannt:** Ist einer der Schlüssel `system`, `covering`, `screed` oder `insulation` da, folgen Leistung und Trägheit aus dem Aufbau. Was fehlt, bekommt seine Vorgabe.
- **Aufbau unbekannt:** `q` ist die Leistung in W/m² (Vorgabe 50) bei `theta_v` und `theta_r` (Vorgabe 35 und 28 °C).

Beides zusammen wird abgelehnt.

```yaml
emitters:
  - {name: Bad Boden, kind: fussbodenheizung, area: 8, spacing: 0.10, covering: fliesen}
  - {name: Wohnen Boden, kind: fussbodenheizung, area: 30, system: duennschicht, covering: parkett}
```

| `system` | Aufbau | Material über dem Rohr (`screed`, Vorgabe) |
|---|---|---|
| `nass` | Rohre im Zementestrich auf der Dämmung (Vorgabe) | 0,045 m |
| `duennschicht` | dünne Schicht auf dem alten Boden | 0,004 m |
| `gefraest` | Rohre in Nuten im alten Estrich | 0,004 m |
| `trocken` | Rohre in Dämmplatten mit Alublechen, darüber Trockenestrich | 0,025 m |

| `covering` | Belag | Widerstand in m²K/W |
|---|---|---|
| `ohne` | kein Belag | 0,00 |
| `fliesen` | Fliesen, 10 mm (Vorgabe) | 0,01 |
| `vinyl` | Vinyl, 4 mm | 0,02 |
| `laminat` | Laminat mit Unterlage | 0,07 |
| `parkett` | Parkett, 15 mm | 0,08 |
| `teppich` | Teppich | 0,15 |

Statt eines Namens darf bei `covering` auch der Widerstand selbst stehen, etwa `0.10`. `insulation` ist die Dämmung unter den Rohren in m
(Wärmeleitfähigkeit 0,035 W/(mK), Vorgabe 0,03). Sie zählt hier nur für die Leistung nach oben. Wie viel nach unten verloren geht, folgt aus dem Bauteil unter dem Raum.
Was Rohrabstand und Belag ausmachen, zeigt Notebook 405 (Fußbodenaufbau, Vorlauf und Trägheit).

**Wand- und Deckenheizung** (`wandheizung`, `deckenheizung`): `area` ist die Fläche mit Rohren in m², `spacing` der Rohrabstand in m (Vorgabe 0,10). Ohne weitere Angaben liegen die Rohre im Putz auf Mauerwerk.
Mit `q`, `theta_v` und `theta_r` zählt stattdessen die Leistung aus dem Datenblatt.

```yaml
emitters:
  - {name: Bad Wand, kind: wandheizung, area: 5, system: putz_daemmung}       # Außenwand mit Innendämmung
  - {name: Büro Wand, kind: wandheizung, area: 6, assembly: innenwand}        # Wand zum Nachbarraum
  - {name: Kind Decke, kind: deckenheizung, area: 12, system: platte, spacing: 0.05}
```

| `system` | Aufbau | Material über dem Rohr (`plaster`, Vorgabe) |
|---|---|---|
| `putz` | Rohre im Putz auf Mauerwerk oder Beton (Vorgabe) | 0,010 m |
| `putz_daemmung` | Rohre im Putz auf einer Innendämmung | 0,010 m |
| `platte` | Gipsfaserplatten mit eingelegten Rohren | 0,004 m |

`covering` und `insulation` bedeuten dasselbe wie beim Boden, Vorgabe ist `ohne`. `assembly` nennt das Bauteil, auf dem die Rohre liegen, mit seinem Namen unter `assemblies`. Ohne Angabe
sind es die Außenwände des Raums oder seine Decke. Davon hängt ab, wie viel Wärme hinter den Rohren verloren geht. Eine Innendämmung gehört deshalb als Schicht in das Bauteil,
`insulation` allein ändert den Verlust nicht. Mehr dazu in Notebook 406 (Wand- und Deckenheizung).

**Angaben für jede Heizfläche:**

- **`name`:** Ohne Namen heißt ein Heizkörper wie sein Raum. Hat ein Raum mehrere, heißen sie „Wohnen 1“, „Wohnen 2“ in der Reihenfolge der Liste.
  Kommt ein zweiter Heizkörper dazu, ändert sich also auch der Name des ersten.
- **`installation`:** mindert die Leistung, wenn etwas davor steht. Möglich ist auch eine Zahl wie `0.9`.

| `installation` | Situation | Faktor |
|---|---|---|
| `frei` | frei an der Wand | 1,00 |
| `verkleidung_glieder_offen` | Gliederheizkörper hinter offener Verkleidung | 0,985 |
| `verkleidung_glieder` | Gliederheizkörper hinter geschlossener Verkleidung | 0,94 |
| `verkleidung_einreihig` | Verkleidung vor einer Platte ohne Konvektor | 0,925 |
| `verkleidung_einreihig_konvektor` | Verkleidung vor einer Platte mit Konvektor | 0,94 |
| `verkleidung_mehrreihig` | Verkleidung vor mehreren Platten | 0,96 |
| `moebel_vor_nische` | Möbel vor der Heizkörpernische | 0,85 |
| `sessel` | Sessel davor | 0,95 |
| `gardine_duenn` | dünne Gardine davor | 0,97 |
| `nische_anstossend` | Heizkörper stößt oben an die Nische | 0,50 |

## Heizkreise (`heating`)

Ein Heizkreis hat eine eigene Pumpe und eigene Temperaturen. Er besteht aus Strängen, und jeder Strang zählt seine Heizkörper in der Reihenfolge auf, in
der das warme Wasser sie erreicht.

```yaml
heating:
  generator: KG
  circuits:
    - name: Heizkörper
      theta_v: 55
      theta_r: 45
      strands:
        - name: Strang 1
          d: 0.016
          emitters: [[Flur, 2.0], [Wohnen 1, 6.0], [Wohnen 2, 5.0, 0.013]]
    - name: Fußboden
      theta_v: 40
      theta_r: 33
      mixed: true
      strands:
        - {name: Verteiler, d: 0.016, emitters: [[Bad Boden, 4.0]]}
```

| Schlüssel in `heating` | Vorgabe | Bedeutung |
|---|---|---|
| `circuits` | Pflicht | Liste der Heizkreise |
| `generator` | unterstes Geschoss | Geschoss, in dem Kessel oder Innengerät steht und die Stränge beginnen. `KG` geht auch, wenn der Keller nicht als Raum beschrieben ist. |
| `separator` | `false` | `true` bei einer hydraulischen Weiche oder einem Trennspeicher zwischen Gerät und Heizkreisen |

| Schlüssel im Heizkreis | Vorgabe | Bedeutung |
|---|---|---|
| `name` | „Heizkreis 1“ | Name, nur einmal vergeben |
| `theta_v`, `theta_r` | Pflicht | Vorlauf und Rücklauf in °C am kältesten Tag. Der Vorlauf steht an der Heizkurve der Regelung. Den tatsächlichen Rücklauf rechnet der Abgleich. |
| `mixed` | `false` | `true`, wenn ein Mischer den Vorlauf senkt, etwa vor der Fußbodenheizung |
| `strands` | leer | die Stränge |

| Schlüssel im Strang | Vorgabe | Bedeutung |
|---|---|---|
| `name` | „Strang 1“ | Name |
| `emitters` | Pflicht für den Abgleich | Heizkörper der Reihe nach: `[Name, Rohrlänge]` oder `[Name, Rohrlänge, Innendurchmesser]` |
| `d` | `0.016` | Innendurchmesser am Anfang in m |
| `layout` | `zweirohr` | Bauart: `zweirohr`, `tichelmann` oder `einrohr` |
| `branch_length` | `3.0` | Anschlussleitung vom Strang zum Heizkörper in m, hin und zurück zusammen |
| `branch_d` | `0.013` | Innendurchmesser der Anschlussleitung in m |
| `home` | Länge des ersten Stücks | nur bei `einrohr`: Rohr vom letzten Heizkörper zurück in m |

**Rohrlänge:** die einfache Strecke vom vorigen Heizkörper bis zu diesem, beim ersten ab dem Wärmeerzeuger. Schätzen genügt.

**Durchmesser:** innen, in m. Eine Angabe beim Heizkörper gilt ab dort auch für alle folgenden. Übliche Kupferrohre:

| Rohr außen × Wand in mm | 15 × 1 | 18 × 1 | 22 × 1 | 28 × 1 | 35 × 1,5 |
|---|---|---|---|---|---|
| Innendurchmesser in m | `0.013` | `0.016` | `0.020` | `0.026` | `0.032` |

So sieht die Heizung des [Musterhauses](#ein-vollständiges-beispiel) aus, mit zwei Strängen und einem gemischten Kreis für den Fußboden:

![Hydraulikschema des Musterhauses, Rohre nach Wassertemperatur gefärbt](figures/gebaeudedatei_heizung.png)

### Zweirohr, Tichelmann, Einrohr

- **`zweirohr`:** Vorlauf und Rücklauf laufen nebeneinander. Der erste Heizkörper hat den kürzesten Weg, der letzte den längsten. Das ist der übliche Fall.
- **`tichelmann`:** Der Rücklauf läuft in derselben Richtung weiter und kommt erst nach dem letzten Heizkörper zurück. Alle Wege sind etwa gleich lang.
- **`einrohr`:** Alle Heizkörper sitzen nacheinander am selben Rohr. Ein Teil des Wassers geht durch den Heizkörper, der Rest daran vorbei. Hinten kommt es kühler an.

Dieselben vier Heizkörper in den drei Bauarten:

![Dieselben Heizkörper als Zweirohr-, Tichelmann- und Einrohrstrang](figures/gebaeudedatei_strangarten.png)

Mehr zu Einrohrringen in Notebook 305 (Fertighaus 1975 mit Einrohrheizung).

### Hahnblock und Einrohranteil

Ein einzelner Heizkörper mit Einrohr-Hahnblock kann auch in einem Zweirohrstrang sitzen. Dann steht statt der Liste ein Eintrag mit Schlüsseln:

```yaml
heating:
  circuits:
    - theta_v: 60
      theta_r: 50
      strands:
        - emitters:
            - {emitter: Kind, length: 6.0, d: 0.02, onepipe: 0.35, kvs: 1.6}
            - [Schlafen, 4.0]
```

| Schlüssel | Vorgabe | Bedeutung |
|---|---|---|
| `emitter`, `length` | Pflicht | Name und Rohrlänge, wie in der Liste |
| `d` | wie davor | Innendurchmesser in m |
| `onepipe` | kein Hahnblock | Anteil des Wassers, der durch den Heizkörper geht. `true` steht für 0,35. Bei `layout: einrohr` gilt 0,35 von selbst. |
| `kvs` | `1.6` | Durchlass des ganzen Hahnblocks in m³/h, aus dem Datenblatt |

Im Zweirohrstrang muss hinter dem Hahnblock noch mindestens ein Heizkörper kommen.

### Was die Heizung berechnet

```python
from homesweethome.hvac import balance
from homesweethome.renovation import supply_by_room

print(supply_by_room(haus))          # nötiger Vorlauf je Raum
abgleich = balance(haus)             # braucht heating
print(abgleich.table())
```

Erklärt wird das in Notebook 402 (Heizkörper und Heizkreise im Haus) und Notebook 412 (Wärmepumpe und hydraulischer Abgleich).

### Was nicht in der Gebäudedatei steht

Kessel oder Wärmepumpe, Energiepreise, Warmwasser, Lüftungsanlage und Photovoltaik gehören nicht zur Datei. Man wählt sie im Werkzeug, damit
sich dasselbe Haus mit verschiedenen Anlagen vergleichen lässt.

## Wärmepumpe: eine eigene Datei

Mitgeliefert sind einige Geräte. Ein weiteres beschreibt man aus seinem Datenblatt. Im Hauslabor lädt man die Datei unter „Wärmepumpen vergleichen“. In Python geht das mit
`homesweethome.hvac.load_heat_pump`.

```yaml
name: Meine Wärmepumpe 10
source: air
supply_max: 70
source_min: -20
cop:                        # Vorlauf: {Außentemperatur: COP}
  35: {-7: 3.0, 2: 4.2, 7: 5.0}
  55: {-7: 2.1, 7: 3.0}
capacity_kW:                # größte Heizleistung, gleich aufgebaut
  35: {-7: 9.7, 2: 11.0, 7: 12.0}
min_capacity_kW:            # kleinste Heizleistung
  35: {-7: 2.8, 7: 2.6}
```

| Schlüssel | Vorgabe | Bedeutung |
|---|---|---|
| `name` | „Wärmepumpe“ | Name des Geräts |
| `source` | `air` | Wärmequelle: `air` (Luft) oder `ground` (Sole) |
| `supply_max` | Pflicht | höchster Vorlauf in °C, auch je Außentemperatur: `{-20: 55, -10: 70}` |
| `source_min` | `-20` (Sole `-10`) | kälteste Quelle, bei der das Gerät läuft, in °C |
| `cop` | Pflicht, oder `points` | Tabelle der COP |
| `points` | statt `cop` | einzelne Prüfpunkte `[Quelle, Vorlauf, COP, Last in kW]`, die Last darf fehlen |
| `capacity_kW` | Pflicht | größte Heizleistung in kW |
| `min_capacity_kW` | 30 % der größten | kleinste Heizleistung in kW, wichtig für das Takten |
| `cop_load_kW` | volle Leistung | Last in kW, bei der die COP gemessen sind |
| `part_load_gain` | `0.3` | Gewinn in Teillast: Bei halber Last ist der COP um die Hälfte dieses Werts höher, also um 15 %. |
| `theta_ground` | `0` | Soletemperatur im Betrieb in °C |
| `reference`, `refrigerant`, `note` | keine | Quelle der Werte, Kältemittel, Notiz |

Was fehlt, nimmt die Rechnung an und nennt es im Ergebnis. Mehr in Notebook 414 (Wärmepumpen im Vergleich).

## Prüfen und häufige Fehler

Das Hauslabor meldet nach „Rechnen“ unbekannte Nachbarräume, fehlende `b_u`, Raumflächen, die mehr als 5 % vom Umriss abweichen, beheizte Räume ohne Heizkörper (wenn andere einen haben)
und Heizkörper, die an keinem oder an zwei Strängen hängen. In Python tut das `Building.check()`. Dazu kommen Hinweise auf Einträge, die überlesen werden oder unplausibel sind (Tabelle „Fehler mit Hinweis“).
In Python gibt `load` diese Hinweise auch als Warnung aus. Im Hauslabor stehen sie unter dem Textfeld der Gebäudedatei.

**Fehler mit Meldung**

| Meldung | Ursache |
|---|---|
| `Unbekannter Name '…'` oder `KeyError` | Aufbau, Material, Raum oder Himmelsrichtung ist falsch geschrieben, etwa `O` statt `E` |
| `unexpected keyword argument` | Schlüssel im Raum, in der Fläche oder im Standort falsch geschrieben |
| `unknown key` | Schlüssel in der Heizung oder am Heizkörper falsch geschrieben oder bei dieser Art nicht erlaubt |
| `needs an area` | Fläche fehlt. Weglassen darf man sie nur bei `window`. |
| `too many values to unpack` | Komma statt Punkt in einer Schicht: `[vollziegel, 0,365]` |
| `element to 'unheated' needs b_u` | Temperaturfaktor fehlt |
| `ground floor needs a perimeter` | `ground` in der obersten Ebene fehlt |
| `the diameter 0 m is not positive` | Komma statt Punkt beim Rohrdurchmesser: `[Bad, 5, 0,016]` |

**Fehler mit Hinweis.** Hier rechnet das Programm weiter, aber mit falschen Werten. Die Hinweise sagen, wo der Fehler steht:

| Eintrag | Was ohne Korrektur passiert |
|---|---|
| Tippfehler in der obersten Ebene (`n_50`), in `ground`, in einem Aufbau (`heatflow`) oder in einer Schicht | wird überlesen, es gilt die Vorgabe |
| `infil` statt `infill` | Luft statt Dämmung zwischen den Balken |
| `U` und `layers` im selben Aufbau | nur `U` gilt |
| unbekanntes `use` | 20 °C und 0,5 /h |
| `g: 60` statt `g: 0.60` | hundertfache Sonne |
| Schichtdicke in cm oder mm (`[eps_035, 16]`) | Schicht mit 16 m Dicke |
| Rohrdurchmesser in mm (`d: 16`) | Rohr mit 16 m Durchmesser, praktisch kein Druckverlust |
| `b_u` kleiner als 0 oder größer als 1 | unbeheizter Raum wärmer als innen oder kälter als draußen |
| Himmelsrichtung `O` statt `E`, oder `NO` (YAML liest das als „nein“) | die Heizlast stimmt, die Simulation bricht ab oder rechnet falsch |
| `orientation` fehlt an einem Fenster | Fenster nach Süden |
| `tilt: 0` fehlt am Dach | Sonne wie auf einer senkrechten Wand |
| Innenwand nur in einem der beiden Räume oder mit Flächen, die um mehr als 10 % abweichen | Heizlast eines der Räume falsch |
| Name eines Aufbaus der Hülle, den das Hauslabor nicht kennt (Hinweis nur im Hauslabor) | Fläche fehlt in der Heizlast unter dem Hausbild, bei Reglern, Maßnahmen und Feuchteprüfung |

**Fehler ohne Meldung.** Diese kann das Programm nicht erkennen:

| Eintrag | Was passiert |
|---|---|
| Fenster nicht von der Wand abgezogen | Fläche zählt doppelt |
| Zahl verschrieben, aber noch plausibel | alles rechnet mit dem falschen Wert |

Drei Proben, die fast alles finden: Ergeben Außenwände und Fenster zusammen Umfang mal Höhe des Hauses? Sieht der Grundriss
im Hauslabor aus wie das Haus? Passt die Heizlast zum Verbrauch, siehe Notebook 330 (Energiesignatur aus dem Verbrauch)?

## Ein vollständiges Beispiel

Ein Bungalow mit vier Räumen, Heizkörpern und Fußbodenheizung im Bad. Alle Flächen lassen sich am [Bild mit den Maßen](#außenmaß-oder-innenmaß) nachrechnen.
Die Datei zum Herunterladen: {download}`musterhaus.yaml`.

![Grundriss des Musterhauses mit der Heizlast je Raum in Watt](figures/gebaeudedatei_grundriss.png)

```{literalinclude} musterhaus.yaml
:language: yaml
```
