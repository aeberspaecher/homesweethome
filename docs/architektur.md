# Wie homesweethome aufgebaut ist

Diese Seite ist für alle, die den Code lesen, erweitern oder in eigenen
Notebooks verwenden wollen. Was die Notebooks zeigen, steht in
{doc}`examples`; Einheiten und Vorzeichen in {doc}`conventions`.

## 1. Eine Beschreibung, mehrere Rechenmodelle

Ein Haus wird **einmal** beschrieben. Daraus leitet die Bibliothek je nach Frage
ein passend feines Rechenmodell ab: den U-Wert eines Bauteils, den ψ-Wert eines
Details, die Heizlast nach Norm oder eine stündliche Simulation über ein Jahr.

![Datenfluss in homesweethome](figures/datenfluss.png)

| Ebene | Frage | Modell | Module |
|---|---|---|---|
| Bauteil (1D) | U-Wert, Temperaturverlauf, Tauwasser, Feuchte über Jahre, Speicherverhalten | Schichten in Reihe (DIN EN ISO 6946); Glaser (DIN 4108-3); Künzel-Modell (DIN EN 15026); Finite Differenzen und Admittanz (DIN EN ISO 13786) | `assembly`, `glaser`, `hygrothermal`, `transient` |
| Detail (2D) | Wärmebrücken: ψ, f_Rsi, Querleitung im Sparrenfeld | lineare Dreieckselemente (FEM) nach DIN EN ISO 10211; 2D-RC-Gitter zur Anschauung | `fem2d`, `details`, `lattice` |
| Gebäude | Heizlast, Temperaturen über Tage und Jahre, Sommer, Anlage, Sanierung | Raum-Graph → Heizlast (DIN EN 12831-1) oder RC-Netzwerk mit stündlicher Integration | `building`, `heatload`, `simulation`, `hvac`, `renovation` |

Die Ebenen sind verkettet: U-Werte und reduzierte RC-Glieder kommen aus der
Bauteil-Ebene, ψ-Werte aus der Detail-Ebene, beide fließen in das Gebäude.

## 2. Das Gebäudeformat

Ein Gebäude ist eine YAML-Datei (oder ein Python-Dictionary gleicher Struktur),
gelesen mit `homesweethome.building.load` bzw. `from_dict`. Das Beispielhaus
liegt in `homesweethome/data/buildings/einfamilienhaus_1965.yaml`, ein Altbau von 1928 mit
ausgebautem Dach in `siedlungshaus_1928.yaml` (Notebook 302 (Altbau mit ausgebautem Dach)), ein Haus mit niedrigerem Anbau und L-förmigem
Wohn-Ess-Bereich zum Üben in `einfamilienhaus_1995.yaml` (Notebook 303 (Übungshaus 1995 mit Anbau)), ein Reihenmittelhaus mit
denkmalgeschützter Fassade in `stadthaus_1905.yaml` (Notebook 304 (Stadthaus 1905 mit geschützter Fassade)), ein Bungalow
aus Holztafeln mit Einrohrheizung in `fertighaus_1975.yaml` (Notebook 305 (Fertighaus 1975 mit Einrohrheizung)); ein eigenes
Haus legt `homesweethome.typology.quick_house` aus Baujahr und Grundriss an
(Notebook 001 (Mein Haus erfassen)). Ein Ausschnitt:

```yaml
name: Einfamilienhaus 1965 (Bestand)
location: {theta_e: -12.0, theta_me: 9.5, latitude: 51.0, longitude: 10.0}
n50: 6.0
delta_U_tb: 0.10
ground: {area: 100.0, perimeter: 40.0, wall_thickness: 0.32}
assemblies:
  aussenwand:
    layers: [[kalkputz, 0.015], [hlz_1400, 0.30], [kalkzementputz, 0.02]]
  fenster:
    window: {width: 1.2, height: 1.3, glazing: zweifach_luft, frame: holz_alt}
  oberste_decke: {U: 0.90}
rooms:
  - name: Wohnen
    floor: EG
    area: 28.0
    height: 2.5
    elements:
      - {assembly: aussenwand, area: 12.95, to: outside, orientation: S}
      - {assembly: fenster, area: 2.25, to: outside, orientation: S}
      - {assembly: innenwand, area: 10.0, to: Flur}
```

Ein Aufbau ist entweder eine Schichtliste (Material und Dicke, von innen nach
außen), ein Fenster aus Verglasung und Rahmen oder nur ein U-Wert. Ein Fenster, von dem
nur der U-Wert bekannt ist, bekommt mit `{U: 2.7, g: 0.5}` auch den g-Wert des ganzen
Fensters. Ohne ihn rechnet die Simulation dort keinen Sonneneintrag. Ein Element
grenzt an `outside`, `ground`, `unheated` (mit Faktor `b_u`) oder einen anderen
Raum. Ein unbeheizter Raum der Datei (`heated: false`) ohne eigenes `theta`
bekommt in der Heizlast die Temperatur aus seiner Wärmebilanz
(`heatload.unheated_temperatures`). `elevation` gibt die Höhe der Raummitte über
dem Gelände an; über 10 m erhöht der Höhenfaktor ε der DIN EN 12831 die
Infiltration.

Eine Trennwand zum Nachbarhaus bekommt `to: neighbour`. Ohne weitere Angabe ist der
Nachbar beheizt: Die Wand verliert keine Wärme und zählt nicht zur Hüllfläche, ihre
halbe Dicke speichert aber in der Simulation mit. Mit `b_u: 0.7`
(`constants.B_U_EMPTY_NEIGHBOUR`, eine Abschätzung) steht das Haus nebenan leer und kalt.

Drei freiwillige Angaben an einem Aufbau beschreiben alte Häuser:

- `protected: true`: Die Fassade darf außen nicht verändert werden. `planning` dämmt
  sie innen und arbeitet Kastenfenster auf (`glazing: kasten_saniert`).
- `joist_ends: true`: In der Wand liegen hölzerne Balkenköpfe. Ihre Feuchte rechnet die
  Bibliothek nicht; die Angabe ist für Hinweise da.
- `light_frame: true`: Holztafelwand eines Fertighauses. `planning` nimmt vor dem Dämmen
  außen die alte Bekleidung ab, und das Hauslabor weist auf Folie, Fugen und Schadstoffe hin. Steht bei einem
  Haus bis Baujahr 1993 `faserzement` in `cladding`, zählt der Fahrplan Abbau und Entsorgung mit.

### Räume, die keine Rechtecke sind

Das Format kennt keine Geometrie, nur Zahlen: die Grundfläche, die Höhe und für
jedes Wandstück Fläche, Aufbau und Nachbar. Ein L-förmiger Raum ist deshalb
**ein** Raum. Seine Form steckt allein darin, welche Wandflächen eingetragen sind.

1. **Fläche:** das L in zwei Rechtecke teilen und addieren, etwa
   5 × 4 m + 3 × 2 m = 26 m².
2. **Wände:** einmal innen herumgehen. Ein L hat sechs Wandstücke, jedes wird ein
   Element mit Länge × Raumhöhe. Stücke mit gleicher Richtung und gleichem Nachbarn
   dürfen in eine Zeile. Fenster werden von der Wandfläche abgezogen.
3. **Die zwei Wände der Innenecke** grenzen meist an einen Nachbarraum, bei einem
   L-förmigen Haus an draußen, dann mit eigener Himmelsrichtung.

```yaml
- name: Wohnen
  floor: EG
  area: 26.0          # 5×4 + 3×2
  height: 2.5
  elements:
    - {assembly: aussenwand, area: 10.25, to: outside, orientation: S}  # 5 m Wand minus Fenster
    - {assembly: fenster,    area: 2.25,  to: outside, orientation: S}
    - {assembly: aussenwand, area: 15.0,  to: outside, orientation: W}  # 6 m
    - {assembly: innenwand,  area: 12.5,  to: Flur}                     # 3 m + 2 m Innenecke
    - {assembly: innenwand,  area: 15.0,  to: Kueche}                   # 2 m + 4 m
    - {assembly: bodenplatte, area: 26.0, to: ground}
```

Den Raum nicht in zwei Räume teilen: Die gedachte Trennwand würde im Modell Wärme
austauschen, die es nicht gibt. Schräge Wände und Erker gehen genauso, nur die
Flächen zählen.

**Umriss (`outline`, freiwillig).** Damit der Grundriss den Raum in seiner Form
zeigt, bekommt er seine Ecken in Metern, Innenmaße, x nach Osten, y nach Norden,
der Reihe nach (Richtung egal):

```yaml
- name: Wohnen
  floor: EG
  outline: [[0, 0], [5, 0], [5, 4], [3, 4], [3, 6], [0, 6]]   # das L von oben
  height: 2.5
  elements: [...]
```

Ohne `area` gilt die Fläche des Umrisses (Gaußsche Trapezformel, hier 26 m²).
Stehen beide da, meldet `Building.check` mehr als 5 % Abweichung. Haben **alle**
Räume eines Geschosses einen Umriss, zeichnen `plotting.plot_floor_plans` und das
Hauslabor das Geschoss maßstäblich: Kanten ohne Nachbarraum in bis zu 0,6 m
Abstand gelten als Außenwand (dick), die Fenster sitzen auf der längsten
Außenkante ihrer Himmelsrichtung. Fehlt der Umriss auch nur bei einem Raum, bleibt
das Geschoss ein Schema: jeder Raum ein Rechteck mit seiner Fläche, gelegt nach
den Himmelsrichtungen seiner Außenwände. Auf die Rechnung hat der Umriss keinen
Einfluss; die Wandflächen trägt man weiter selbst ein.

Alle Geschosse haben denselben Nullpunkt und liegen deshalb in den Zeichnungen am selben
Platz. Was ein Geschoss von den Räumen darunter frei lässt, etwa einen niedrigeren
Anbau, erscheint gestrichelt. `outline_share` (sonst 1) ist der Anteil des Umrisses, der als
Raumfläche zählt, wenn ein Raum für ein ganzes Geschoss samt Innenwänden steht.

**Anbau.** `quick_house(..., annex={"width": 5, "depth": 4, "side": "N"})` stellt einen beheizten
Anbau mit höchstens so vielen Geschossen wie das Haus an eine Seite. Wo beide sich berühren,
steht eine `trennwand` zwischen zwei Räumen; darüber bleibt die Hauswand Außenwand. Der Anbau
hat eigene Bauteile (`anbau_wand`, `anbau_fenster`, `anbau_flachdach` oder `anbau_decke`,
`anbau_boden`) und auf Wunsch ein eigenes Baujahr. Die Geschosshöhe ist die des Hauses.

### Heizkörper und Heizkreise

Freiwillig nennt die Datei auch die Heizung. `emitters` listet je Raum die Heizflächen (Kennlinie nach
DIN EN 442), `heating` die Heizkreise mit ihren Strängen:

```yaml
rooms:
  - name: Wohnen
    emitters:
      - {type: 22, height: 0.6, length: 1.4}                                  # Plattenheizkörper
      - {kind: gliederheizkoerper, height: 0.6, depth: 0.16, sections: 20}
  - name: Bad
    emitters:
      - {name: Bad HK, kind: badheizkoerper, phi_n: 900}                      # Typenschild, 75/65/20
      - {name: Bad Boden, kind: fussbodenheizung, area: 8, q: 60, theta_v: 40, theta_r: 33}
heating:
  generator: KG                                   # Geschoss von Kessel, Therme oder Innengerät
  circuits:
    - name: Heizkörper
      theta_v: 70
      theta_r: 55
      strands:                                    # [Name, Rohrlänge ab dem vorigen, ggf. Innendurchmesser] in m
        - {name: Strang 1, d: 0.016, emitters: [[Wohnen 1, 6.0], [Wohnen 2, 4.0], [Bad HK, 5.0]]}
    - {name: Boden, theta_v: 40, theta_r: 33, mixed: true, strands: [{emitters: [[Bad Boden, 5.0]]}]}
```

- **Typ statt Datenblatt:** `type` und `sections` schlagen typische Katalogwerte nach
  (`data/radiators.csv`). `phi_n` vom Typenschild geht vor, mit `n` und `rating: [90, 70, 20]`, wenn sie abweichen.
- **Namen:** ein Heizkörper heißt wie sein Raum, bei mehreren „Raum 1“, „Raum 2“, oder nach `name`.
- **Mehrere Heizkreise:** jeder hat seine Pumpe und seine Auslegungstemperaturen, `mixed: true` setzt einen Mischer davor.
- **Reihenfolge:** Ein Strang zählt die Heizkörper so auf, wie der Vorlauf sie erreicht. Davon hängen
  Druckverlust und Ventileinstellung ab, nicht die Heizlast. `layout: tichelmann` führt den Rücklauf in
  gleicher Richtung weiter; woran man das im Bestand erkennt, steht im Buch im Kapitel „Hydraulik“. Den Druck in Vor- und
  Rücklauf entlang eines Strangs gibt `Balance.pressure_profile`.
- **Einrohrring:** `layout: einrohr` hängt alle Heizkörper eines Strangs nacheinander an ein Rohr, jeden an einen Hahnblock
  (`onepipe`, Vorgabe 0,35). Hinter dem letzten geht das Rohr über `home` Meter zurück. Durch alle fließt dasselbe Wasser; seine Menge folgt
  aus der Spreizung des Heizkreises. Wie viel kühler es bei jedem Heizkörper ankommt, gibt `hvac.system.ring_drops`; der nötige
  Vorlauf (`renovation.supply_by_room`) rechnet damit.
- **Einrohr-Hahnblock:** `{emitter: Kind, length: 6, d: 0.02, onepipe: 0.35, kvs: 1.6}` hängt einen Heizkörper in den Vorlauf.
  Der Anteil `onepipe` fließt durch ihn, der Rest durch den Bypass, und beides speist die Heizkörper dahinter mit
  kühlerem Wasser. So lässt sich die Bestandsanlage aus Kapitel 10 des Buchs beschreiben. Ein solcher Strang behält seine Richtung, wenn
  das Gerät in ein anderes Geschoss kommt.
- **Weiche:** `separator: true` unter `heating` setzt eine hydraulische Weiche oder einen Trennspeicher zwischen Gerät und Heizkreise.
- **Geschoss des Wärmeerzeugers:** `generator` nennt das Geschoss, in dem die Stränge beginnen, `KG` auch ohne beschriebene
  Kellerräume. Steht das Gerät in der Mitte des Hauses, führt ein Strang nach oben und einer nach unten. Ohne Angabe gilt
  das unterste Geschoss. `hvac.placement.move_generator` setzt das Gerät probeweise in ein anderes Geschoss und schneidet die
  vorhandenen Stränge dort auf.
- **Einbau:** `installation: verkleidung_glieder` mindert die Leistung eines Heizkörpers um den Faktor aus
  `constants.EMITTER_INSTALLATION`; eine Zahl wie `0.9` gilt direkt.

Wer nur `emitters` angibt, bekommt den nötigen Vorlauf je Raum (`renovation.supply_by_room`); mit `heating` rechnet
`hvac.balance` den hydraulischen Abgleich und zeichnet das Schema. Beispiel mit zwei Heizkreisen:
`siedlungshaus_1928.yaml`, gerechnet in Notebook 402 (Heizkörper und Heizkreise im Haus). Die Anlage in
`einfamilienhaus_1965.yaml` ist erfunden und zum Suchen gemacht: ein Bad mit schwachem Handtuchheizkörper, das den Vorlauf für alle
bestimmt, ein flacher Heizkörper in der Küche, Verkleidungen im Wohnzimmer, ein Tichelmann-Ring im Erdgeschoss und ein
Zweirohrstrang im Obergeschoss (Notebook 400 (Heizkreis und Heizkurve)).

![Hydraulikschema des Siedlungshauses 1928](figures/heizkreise.png)

### Balkenlagen mit Luft

Eine Balkenlage oder Sparren ohne Dämmung zwischen den Hölzern ist eine gemischte
Schicht ohne `infill` (oder mit `infill: luft`):

```yaml
oberste_decke:
  heat_flow: up
  layers: [[kalkputz, 0.015], [schilfrohr, 0.02],
           {d: 0.18, frame: nadelholz, frame_width: 0.08, spacing: 0.70},
           [nadelholz, 0.024]]
```

Die Luft im Gefach zählt als kleiner, abgeteilter Luftraum nach DIN EN ISO 6946,
Anhang D (Breite kleiner als zehnmal Dicke): Sie strahlt weniger als eine breite
Luftschicht, ihr Widerstand ist etwas größer als der Tabellenwert. In der gemischten
Schicht wirkt sie wie ein Stoff mit λ = d/R. `[luft, 0.04]` ist eine ruhende
Luftschicht. Liegt die Luft hinter einer Deckung, die außen offen ist (Faserzement-
oder Ziegeldeckung auf Lattung), ist sie nicht ruhend: Dann endet der Aufbau innen
vor dieser Luft, und der Aufbau bekommt `outside: ventilated` (Deckung und Lattung
zählen nicht, außen gilt R_se = R_si).

### Lattung hinter Gipskarton, Ziegel auf Lattung

Holzlagen mit gleicher Breite und gleichem Abstand liegen längs übereinander, andere kreuzen sich.
`grid` sagt es ausdrücklich: gleicher Buchstabe längs, verschiedener Buchstabe quer (ohne Angabe
bekommt die erste Größe `A`). Was außerhalb der belüfteten Ebene liegt, steht unter `cladding`: Die
Zeichnungen zeigen es, die Rechnung lässt es weg.

```yaml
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

`glaser.lining_check` prüft, ob die Bekleidung innen feuchtetechnisch harmlos ist: wie feucht die Raumluft
an der Dampfbremse oder an der kalten Seite der Luftschicht wird. Die Aufbau-Werkstatt im Hauslabor hat
dafür Vorlagen und zeigt das Ergebnis. Gerechnet wird das in Notebook 100 (Schichtaufbau und U-Wert).
Mauerfugen brauchen keine eigene Schicht: Die Bemessungswerte für Mauerwerk enthalten sie.

### Nutzung (`use`) und Raumtemperatur

`use` wählt für einen Raum die Norm-Innentemperatur und den Mindestluftwechsel
(`constants.THETA_INT`, `constants.N_MIN`): `wohnen`, `schlafen`, `kind`,
`arbeiten`, `kueche`, `wc` und `flur` (Flur und Treppe innerhalb der Wohnung)
20 °C, `bad` 24 °C, `treppenhaus` (gemeinsames, beheiztes Treppenhaus außerhalb
der Wohnungen) und `abstell` 15 °C, `keller` 10 °C; Küche, Bad und WC mit
1,5 /h, sonst 0,5 /h. Das sind die Raumarten der Tabelle der nationalen
Ergänzung DIN/TS 12831-1 (Tabelle 32), keine Nutzungsprofile wie in DIN V 18599;
`abstell` und `keller` sind Praxiswerte. `theta` und `n_min` am Raum
überschreiben die Vorgabe, etwa für einen Flur, der bewusst kühler bleibt. Im
Hauslabor lassen sich die Temperaturen unter „Heizlast Raum für Raum“ für jeden
Raum ändern.

### Wenn die Raumflächen nicht zum Geschoss passen

Eine Geschossfläche, gegen die geprüft würde, gibt es im Format nicht. Jede Zahl
wirkt nur dort, wo sie gebraucht wird:

- **Wärmeverluste durch Bauteile** hängen nur an den Elementflächen. Eine
  ungenaue Raumfläche ändert sie nicht, eine ungenaue Bodenfläche nur den Anteil
  des Bodens.
- **Lüftung und Luftmasse** hängen am Volumen, also Fläche × Höhe (oder `volume`).
- **Aufheizzuschlag** (DIN EN 12831-1) und alle Werte je m² (W/m², kWh/m²)
  hängen an der Fläche. Ist die Summe zu groß, wirkt das Haus pro m² besser.
- **Erdreich** (DIN EN ISO 13370) braucht das Maß B' der *ganzen* Bodenplatte,
  daher `ground: {area, perimeter}` für das ganze Erdgeschoss. Fehlt es, nimmt die
  Rechnung die Bodenfläche des einzelnen Raums, und der Boden verliert zu viel.

Die Raumflächen sind Innenmaße, die Geschossfläche außen gemessen enthält die
Wände: Die Summe der Räume ist darum immer kleiner, und das ist richtig. Ein
paar Prozent Abweichung ändern die Heizlast kaum. Fehlt ein ganzer Raum (etwa
der Flur), fehlen seine Verluste; zeigt ein anderer Raum mit `to: Flur` auf ihn,
meldet `Building.check` das.

## 3. Vom Raum-Graphen zum Rechenmodell

Räume, Außenluft, Erdreich und unbeheizte Räume sind **Knoten**, Bauteile
**Kanten** (`Building.graph`). Beide Gebäudemodelle sind Abbildungen dieser Kanten:

- **Heizlast** (`heatload`): jede Kante wird zum Leitwert H = U·A, dazu
  Wärmebrückenzuschlag, Lüftung und Aufheizzuschlag nach DIN EN 12831-1, Erdreich
  nach DIN EN ISO 13370. `uncertainty` legt Monte-Carlo-Streuung darüber.
- **Simulation** (`simulation`, `network`): je Raum ein Luftknoten und ein Knoten
  für die innere Masse; jedes Bauteil mit Schichtaufbau wird zu einem 3R2C-Glied,
  das den U-Wert exakt und die Admittanz nach DIN EN ISO 13786 bei der Tagesperiode
  trifft. Bauteile mit Balkenlagen sind ohne `framed_storage` reine Leitwerte; damit zählen Balken und
  Gefach nach ihrer Fläche (`transient.mean_matrix`). Außen wirkt die Sonnenlufttemperatur, Fenster bringen solare Gewinne.
  Integriert wird stündlich implizit; eine ideale Heizung hält den Sollwert über
  die Einflussmatrix ohne Iteration. Stationär reproduziert das Netzwerk die
  Heizlast raumweise (Test).
- **Aus Messdaten** (`identification`): ein 2R2C-Modell des ganzen Hauses wird
  an gemessene Temperaturen und Heizleistung angepasst.

Die Anlage (`hvac`) rechnet auf den Ergebnissen: Heizkörper gegen die Raumheizlast,
Heizkurve, Rohrnetz mit Pumpen, Wärmepumpe mit Jahresarbeitszahl aus der
Simulation. `renovation` bewertet daraus jeden Zustand des Hauses und jede
Reihenfolge von Maßnahmen, `economics` die Kosten und die Förderung.

## 4. Module

```
homesweethome/
├── constants.py        Normwerte (R_si/R_se, Glaser-Klima, Schimmelkriterium)    
├── moisture.py         feuchte Luft: p_sat, Taupunkt, absolute Feuchte             
├── materials.py        Material, MaterialDB, CSV-Import; data/materials.csv        
├── assembly.py         Schichtaufbau, U-Wert (ISO 6946, inhomogene Schichten)      
├── measurement.py     U-Wert messen (ISO 9869-1, Thermometer-Methode), Logger-CSV lesen
├── glaser.py           Glaser (DIN 4108-3:2018/2001), Feuchteprofil, Trocknungsreserve
├── hygrothermal.py     Wärme und Feuchte instationär (Künzel, DIN EN 15026), Innenklima Anhang C
├── interior_insulation.py Innendämmung über Jahre: Wand heute, gedämmt, gedämmt ohne Schlagregen; Bewertung 80/95 %
├── plotting.py         Schnittbild, Temperatur, Glaser, Feuchte, report(), R- und s_d-Anteile,
│                       Fensteransicht, 2D-Geometrie, Raumschema je Geschoss          
├── network.py         Lineares RC-Netzwerk: Knoten, Leitwerte, Kapazitäten, Zustandsraum
├── circuits.py         Ersatzschaltbilder: Widerstandskette, RC-Glied, Raum-Netzwerk
├── windows.py          Fenster: U_w aus U_g, U_f, ψ_g (EN ISO 10077-1), g-Wert     
├── transient.py        1D-Finite-Differenzen, Admittanz (ISO 13786), RC-Reduktion  
├── climate.py          DWD-TRY-Leser, Sonnenstand, Strahlung auf geneigte Flächen,
│                       synthetisches Jahr mit Regen und Wind, Schlagregen je Fassade
├── sky.py              Anisotroper Himmel nach Perez (1990) für geneigte Flächen   
├── fem2d.py           2D-FEM: Rechteck-Netz, Wärme und Diffusion, ψ und f_Rsi     
├── lattice.py          2D-RC-Netz eines Sparrenfelds, Grenzfälle = ISO-6946-Grenzwerte
├── details.py         Detailkatalog: Ecke, Deckenauflager, Balkon, Fensterlaibung 
├── building.py        Gebäude, Räume, Bauteile, YAML-Format, Raum-Graph            
├── typology.py        Pauschal-U-Werte nach Baualter (BAnz AT 04.12.2020 B1), quick_house
├── model3d.py         Flächen im Raum für die 3D-Ansicht: Umrisse in Außenmaßen, Dachformen, Prüfhinweise
├── heatload.py        Raumheizlast (Verfahren nach DIN EN 12831-1, Erdreich ISO 13370)
├── uncertainty.py     Monte-Carlo-Unsicherheit der Heizlast, Rangkorrelation (JCGM 101)
├── identification.py  2R2C-Grey-Box-Modell des Hauses aus Messdaten (Madsen, Bacher)
├── logger.py          Messdateien unbekannter Bauart lesen (Logger, Home Assistant, DWD), Stundenmittel
├── field_data.py      Eigene Messungen auswerten: U-Wert einer Wand, Wärmeverlust des Hauses
├── simulation.py      Gebäude → RC-Netzwerk, Jahressimulation, ideale Heizung, Sommer
├── renovation.py      Sanierungsfahrplan: Maßnahmen, Zustände, Reihenfolgen, Kennzahlen
├── planning.py        Planungsfragen an ein Haus: Fahrplan, Sommer, Ecken, Spanne, Verbrauch, WP, Lüftung, kleine Hebel
├── heat_pump_design.py Wärmepumpe im Bestand mit wenig Aufwand: Heizkörper, Rohre, Pumpe, Trennspeicher suchen
├── heat_pump_comparison.py Mehrere Wärmepumpen im selben Haus: Strom, Bivalenzpunkt, ungedeckter Bedarf, Takten
├── heating_comparison.py Gaskessel, Wärmepumpe, Hybrid, Pellets und Fernwärme über die Jahre: Kosten, Förderung, CO₂
├── thermal_response.py Hitzewoche mit Wärmebilanz, Auskühlen und Nachtabsenkung, Bauteil am heißen Tag
├── airtightness.py    Luftdichtheit: Blower Door (ISO 9972), Auftrieb, Wind, Fugen, Tauwasser
├── economics.py       Wirtschaftlichkeit: Annuität, Kapitalwert, BEG-Förderung (Stand 07/2026), CO₂-Preis, Biotreppe des GModG
├── comfort.py         Behaglichkeit: PMV/PPD (ISO 7730), Strahlungsasymmetrie, Kaltluftabfall, adaptiv
├── comfort_map.py     Behaglichkeit je Raum und Stunde: Oberflächen, Feuchtebilanz, PMV mit passender Kleidung
├── cellar.py          Keller lüften: Taupunktvergleich, Kellerjahr mit speichernden Wänden
├── indoor_air.py      Raumluft: Formaldehyd umrechnen, Asbest-Freimessung
├── ventilation.py     Lüftung: DIN 1946-6, Feuchte, CO₂, WRG, Ventilatorstrom        
├── dhw.py             Trinkwarmwasser: Zapfungen, Speicher, Zirkulation, Hygiene (W 551)
├── heating_form.py    Heizkörper und Stränge als Formular: lesen, vorschlagen, schreiben
└── hvac/
    ├── emitters.py      Heizkörper und Fußbodenheizung (DIN EN 442, DIN EN 1264)
    ├── system.py        Heizkörper je Raum, Heizkreise, Stränge, hydraulischer Abgleich
    ├── placement.py     Geschoss des Wärmeerzeugers, Fülldruck, Auftrieb, Abgleich für die Wärmepumpe
    ├── heating_curve.py Heizkurve: Vorlauf über Außentemperatur
    ├── hydraulics.py    Rohrnetz, Ventile, Pumpen, Mischer, Weiche (Newton-Verfahren)
    ├── pump_control.py  Betriebsart und Förderhöhe der Pumpen, Teillast, Strom, Spreizung, Weiche
    ├── heat_pump.py     COP, Leistung, Bivalenz, JAZ
    ├── performance_map.py Kennfeld: Carnot-Anteil oder Tabelle aus dem Datenblatt
    ├── devices.py       Wärmepumpen aus YAML-Dateien: mitgelieferte (data/heat_pumps) und eigene
    ├── storage.py       Pufferspeicher (Heizwasser): Starts und Laufzeit; Warmwasserspeicher (Trinkwasser): Ladungen, Verluste
    ├── boiler.py        Brennwertkessel: Wirkungsgrad aus der Verbrennung über dem Rücklauf
    ├── schematic.py     Hydraulikschema, Rohre nach Wassertemperatur gefärbt, auf Wunsch so dick wie ihr Durchmesser
    └── examples.py      Beispielanlagen
data/ im Paket: materials.csv, hygric.csv, radiators.csv, u_pauschal.csv, buildings/*.yaml, heat_pumps/*.yaml
```

Das **Hauslabor** (`docs/_extra/hauslabor/`) ist eine statische Seite der Doku, die die
Beispielhäuser im Browser rechnet. Ihre Daten (Leitwerte je Bauteilgruppe, Tagesmittel des
Testjahrs, die Stundensimulation in drei synthetischen Standardjahren (`climate.standard_year`:
kühl, mittel, mild) als Kalibrierung und für das Jahresdiagramm, dazu die schematischen Grundrisse mit der
Heizlast je Raum, die Schichtaufbauten der Hüllbauteile, die Heizkörper und der Abgleich der Heizkreise) schreibt `scripts/make_hauslabor_data.py`;
nach Änderungen an den Beispielhäusern neu laufen lassen.

Die Abschnitte stehen nach Häufigkeit der Nutzung: Regler, Planen, Heizkörper, Grundrisse und Bauteile,
Aufbau-Werkstatt, Jahr, Varianten, Kosten über die Jahre, Gebäudedatei. Die Leiste oben bleibt beim Rollen stehen,
am Rechner auch das Bild des Hauses mit den Kennzahlen. „Haus“ und „Mehr“ klappen in der Leiste die selteneren Abschnitte auf.
Sie nennt auch das geladene Haus und seinen Stand („Bestand“ oder „geändert“), am Handy in einer eigenen Zeile; der Link führt zur Hausauswahl.
Jedes Thema mit eigener Überschrift ist ein eigener Abschnitt (`section.band`) auf dunklerem Grund, der als Streifen
dazwischen steht. Alle Abschnitte unter den Reglern lassen sich einklappen; unter der Überschrift steht dann die wichtigste
Zahl (`brief` in `index.html`, Absatz `kz-…`). Bis 860 px Breite starten nur Regler, Hinweise und „Planen“ offen, am Rechner
alles außer Werkstatt, Kosten und Editor. Was man selbst auf- oder zuklappt, merkt sich der Browser; Sprünge aus Leiste,
Hinweisen, Hilfe und Adresse öffnen ihren Abschnitt nur für diesen Besuch. Farben stehen als `light-dark()` in `:root`:
Neue Zeichnungen nehmen diese Variablen, damit sie auch im dunklen Theme lesbar sind.
Ein Knopf oder Link mit `data-go="hb"` öffnet von überall das Werkzeug mit diesem Schlüssel, die Adresse `#t-hb` tut dasselbe.

Schieberegler, Kosten über die Jahre und Variantenvergleich rechnet die Seite selbst in
JavaScript, sofort und ohne Python. Für alles, was die Bibliothek braucht, lädt sie bei Bedarf
[Pyodide](https://pyodide.org) (CPython für WebAssembly mit NumPy, SciPy und PyYAML, etwa
30 MB beim ersten Mal) und die Bibliothek selbst: `docs/conf.py` packt das Paket bei jedem
Doku-Bau als Zip mit den Beispielhäusern in ein Skript, `_extra/hauslabor/py/bundle.js`. Ein
`<script>`-Tag lädt es; das geht auch dort, wo `fetch()` oder Zip-Dateien nicht ausgeliefert werden
(lokal geöffnete Datei, Artifact).
Die Seite ruft dann `homesweethome.browser` auf: `analyse` rechnet eine Gebäudedatei (YAML
oder JSON im Format von `building.from_dict`) mit Heizlast, Stundensimulation, Grundrissen,
Aufbauten, Tauwasser und Schimmelprüfung; `assembly_report` rechnet einen Aufbau der
Aufbau-Werkstatt, auch Phasenverschiebung und Dämpfung (`thermal_response.component_day`). Das Werkzeug
„Innendämmung über Jahre“ (`interior_insulation.LongRun`) rechnet jahrweise, damit die Seite den Fortschritt zeigt
und später weiterrechnen kann. So gibt es nur eine Implementierung der Bauphysik (Ausnahme: `keller.js`, damit die Antwort im Keller ohne Python da ist; ein Test vergleicht beide), und was im Browser
erscheint, ist dasselbe wie im Notebook. Gerechnet wird auf dem Gerät des Nutzers.

Eigene Häuser liegen nur im `localStorage` des Browsers (`hauslabor-eigen`), Varianten, Raumtemperaturen und der
Abgleichfaktor je Haus in weiteren Einträgen unter demselben Schlüssel. „Dieses Haus löschen“ räumt sie alle ab
(`deleteOwn`); wer je Haus etwas Neues speichert, nimmt den Eintrag dort in die Liste auf. So stehen auch die Angaben
unter „Planen“ je Haus in `hauslabor-werkzeuge` (`keep` und `recall` in `werkzeuge.js`, jedes Feld mit einer `id` ist dabei).

Energiepreise gibt es nur einmal (`PRICES` in `index.html`, gespeichert in `hauslabor-preise`): Gas wie auf der Rechnung,
also je kWh Brennwert, Strom für die Wärmepumpe und Haushaltsstrom. Startwerte für Gas und Wärmepumpenstrom sind die aus
`heating_comparison.PRICES`. Ein Feld mit `data-price` zeigt und ändert den gemeinsamen Preis. Wo Gas je kWh Heizwert zählt
(Kennzahlen oben, Sanierungsfahrplan, Warmwasser, kleine Hebel), rechnet `HL.price("gas")` ihn mit `GAS_HS_HI` um;
`compare_heating` macht das selbst.

Was gerechnet wird, steht überall dabei: `configText` (`werkzeuge.js`) beschreibt Haus, Maßnahmen und Klimajahr über dem
Formular, über jedem Ergebnis (Stand beim Rechnen) und damit im Bericht. Abschnitte, die den Reglern folgen, bekommen ein
Element mit `data-conf` (`drawConfig` in `index.html`).

**Farben in der Gebäudedatei** (`editor.js`): ein kleiner Zerleger für YAML und JSON färbt eine Ebene hinter dem
Textfeld, ohne fremde Bibliothek. Die Vorlagen darüber sind alle Beispielhäuser aus `data.js`.

**Warnungen und Hinweise** (`hinweise.js`): eine reine Funktion aus Haus (`house_data`), Reglerstand und Grenzwerten, damit die
Liste jedem Regler sofort folgt. Neue Bauphysik gehört nicht hinein: Feuchte, Heizlast und Sommer kommen mit dem Haus, die
Eckentemperaturen (`hauslabor.corner_factors`, 2D-FEM) und die Grenzwerte mit Quelle aus `constants.py` über `DATA.limits`.
Eine neue Regel ruft `add(id, level, set, title, why, todo, go)` auf und bekommt einen Fall in `test/test_hauslabor_hinweise.py`.
Freiwillige Angaben in der Gebäudedatei, die nur hier zählen: `year` (Baujahr).

Ein Haus aus „Wärmepumpe auslegen“ trägt `start: {heat: "wp", vl}`. `pumpForms` stellt danach Abgleich, Warmwasser und kleine
Hebel auf die Wärmepumpe um, der Fahrplan beginnt mit ihr. Wer danach von Hand Gas wählt, behält diese Wahl.

„Diese Einstellung im Fahrplan rechnen“ übersetzt die Regler in Maßnahmen (`fromSliders`). Ändert sich eine Eingabe, bleibt
das alte Ergebnis blass stehen (`stale`). Kennt ein Haus keine Heizkörper, rechnet der hydraulische Abgleich mit dem
Vorschlag aus `heating_form` und sagt das dazu.

Unter den Grundrissen lässt sich „Das Haus in 3D“ aufklappen (`ansicht3d.js`). Die Flächen rechnet
`model3d.building_3d`: Raumumrisse auf Außenmaße geweitet, Geschosse gestapelt, Dachschrägen aus Neigung, Kniestock und
Raumhöhe. Die Seite zeichnet sie mit WebGL, ohne Zusatzbibliothek, gefärbt nach Heizlast, U-Wert (mit den Reglern)
oder Temperatur. Was die Datei nicht sagt, ist vereinfacht: Fenster sitzen gleichmäßig verteilt auf der Außenwand ihrer
Himmelsrichtung, über einer obersten Decke steht ein angenommenes Satteldach. Bei Häusern mit Umrissen nennt die Ansicht
Außenkanten ohne Bauteil und Bauteile ohne Außenkante, meist eine falsche Himmelsrichtung.
Dieselben Flächen zeichnet `plotting.plot_building_3d` als Explosionsansicht für Notebooks und Büchlein, mit den Farben
von `plot_floor_plans`; verdeckte Flächen entfernt ein Tiefenpuffer in NumPy.

Der Abschnitt „Planen“ (`werkzeuge.js`) stellt der Gebäudedatei Planungsfragen. Er ruft
`browser.tool` auf, das die Funktionen von `homesweethome.planning` anbietet; die Datei selbst
fragt nur ab und zeichnet. Die Werkzeuge sind nach Fragen gruppiert (Sanieren, Heizen, Sommer und
Behaglichkeit, Feuchte und Lüften, Prüfen und Messen, Bericht). Ein neues Werkzeug bekommt eine Zeile in `LIST`
(`werkzeuge.js`) und ein Hilfethema mit demselben Schlüssel in `hilfe.js`; dessen Feld `g` nennt die Gruppe für beide.
Die Gruppen selbst stehen in `TOOL_GROUPS` (`hilfe.js`):

| Werkzeug | Funktion | Grundlage |
|---|---|---|
| Haus in zwei Minuten | `quick_building` | `typology`, U-Werte nach Baujahr; auf Wunsch mit Anbau (`annex`) |
| Sanierungsfahrplan | `make_planner`, `plan_result`, `order_result` | `renovation`, `economics` |
| Sommerhitze | `summer` | `simulation`, Übertemperaturgradstunden nach DIN 4108-2 |
| Hitzewoche im Zimmer | `thermal_response.heat_week` | `climate.heat_wave`, `simulation` mit Wärmebilanz des Raums (`BuildingModel.links`) |
| Behaglichkeit | `comfort_map.comfort_year` | `simulation`, `comfort` (PMV nach DIN EN ISO 7730) mit Oberflächentemperaturen und Feuchtebilanz je Raum |
| Auskühlen und Aufheizen | `thermal_response.cooling_down` | `simulation`, Heizkurve und Arbeitszahl je Stunde |
| Schimmel an Ecken | `cold_corners` | `details` (2D-FEM), f_Rsi |
| Innendämmung über Jahre | `interior_run`, `interior_result` | `interior_insulation`, `hygrothermal`, `climate` |
| Spanne der Heizlast | `heat_load_range` | `uncertainty` (Monte Carlo) |
| Verbrauch abgleichen | `consumption_check` | `simulation` bei kühleren Räumen |
| Eigene Messdaten | `field_data.wall_from_data`, `field_data.house_from_data` | `logger` liest die Dateien; `measurement` (ISO 9869-1), `identification` (RC-Modell) |
| Heizungen im Vergleich | `heating_comparison.compare_heating` | `simulation`, `hvac.heat_pump`, `economics` (KfW 458, CO₂-Preis, Biotreppe); Rechnung aus Notebook 440 (Heizungen im Vergleich) |
| Wärmepumpe und PV | `heat_pump_check` | `hvac.heat_pump`, `pv`, TA Lärm |
| Hydraulischer Abgleich | `heat_pump_circuits`, mit `source="gas"` für einen Brennwertkessel | `hvac.placement`, `hvac.system`, `hvac.boiler`; braucht `heating`, das Formular darüber trägt es ein |
| Wärmepumpen vergleichen | `heat_pump_comparison.heat_pump_units`; `browser.heat_pump_file` prüft eine eigene Gerätedatei | `hvac.devices`, `hvac.heat_pump`, `hvac.storage`, `simulation` in allen drei Klimajahren; Rechnung aus Notebook 414 (Wärmepumpen im Vergleich) und Notebook 415 (Speicher und Takten) |
| Wärmepumpe auslegen | `heat_pump_design.heat_pump_design`, mit `unit` für ein Gerät aus `hvac.devices`; `browser.design_file` übernimmt eine Lösung als eigenes Haus | `hvac.placement`, `hvac.system`, `hvac.heat_pump`, `simulation`; braucht `heating`; Rechnung aus Notebook 413 (Wärmepumpe mit wenig Aufwand) |
| Warmwasser und Zirkulation | `dhw.hot_water` | `dhw` (Speicher, Rohr über den Tag), `hvac.heat_pump`, DVGW W 551; hängt nicht an der Hülle |
| Lüftung | `ventilation_check` | `ventilation`, `moisture`, DIN 1946-6 |
| Keller lüften | `cellar.cellar_year`; die Sofortantwort `cellar.airing_now` steht auch in `keller.js` | `moisture`, Wasserbilanz mit speichernden Wänden |
| Kleine Hebel | `small_levers` | `renovation`, `dhw`, `airtightness`, `economics` |

Das Formular „Heizkörper und Stränge“ (`heizform.js`, Rechnung in `heating_form.py`) füllt den Block `heating` ohne YAML.
Es folgt dem Rohr: Jede Heizfläche steht einmal, an ihrem Platz im Strang, mit Raum, Bauart, Größe, Einbau (Verkleidung, Nische), Rohrlänge und
Innendurchmesser; die Skizze der Stränge wächst beim Eintragen mit. Für ein Haus ohne Heizkreise schlägt `suggest`
Plattenheizkörper nach der Heizlast (Typ 22, 70/55 °C) und Rohre mit höchstens 100 Pa/m vor. Hahnblock und Weiche lassen sich auswählen. `reroute` teilt die Stränge für ein
Gerät in einem anderen Geschoss auf, `write_form` schreibt sie in die Gebäudedatei, wobei deren Kommentare verloren gehen.

Zum Abgleich gehört die Einstellung der Pumpen (`control` in der Antwort von `heat_pump_circuits`, Rechnung in
`hvac/pump_control.py`): Betriebsart nach Art des Heizkreises, Einstellwert, Strom mit dem Lastprofil der Verordnung (EG)
641/2009. Dazu kommen drei Vergleiche über das Jahr: Spreizung gegen Arbeitszahl oder Brennwertnutzen und Pumpenstrom, der
Volumenstrom vor einer Weiche und die Pumpe, wie sie heute eingestellt ist. Welche Warnung daraus folgt, entscheidet `hydraulicHints` in
`hinweise.js`; die ernsten stehen auch bei den Hinweisen zum Haus, solange das Ergebnis gilt. Im Schema zum Hahnblock (unten) sieht man,
warum dessen Pumpe den Druck halten soll. Vereinfacht ist: Die Arbeitszahl hängt nur am Vorlauf, Takten und Heizstab fehlen, und die
Pumpenkennlinien sind Parabeln üblicher Größen.

Das Werkzeug „Wärmepumpe auslegen“ sucht den kleinsten Umbau (`heat_pump_design.py`). Bei festem Vorlauf hängen die Räume nicht
voneinander ab, also genügt es, den Vorlauf in Schritten von 1 K zu senken und in jedem Raum die billigsten Heizkörper zu wählen, die
noch reichen. Jeder Satz wird mit mehreren Spreizungen abgeglichen. Rohre über 300 Pa/m werden ersetzt, und wo die Pumpe des Geräts oder die Wassermenge
nicht reicht, kommt ein Trennspeicher dazu. Gezeigt werden die Lösungen, zu denen es keine zugleich billigere und
sparsamere gibt; hervorgehoben sind der kleinste Umbau für den gewünschten Vorlauf und die über die Jahre günstigste. Die Kosten (`heat_pump_design.COSTS`) sind
grobe Richtwerte und lassen sich im Formular ändern. Die Hülle bleibt, wie sie ist. Das Schema dazu ist das der Heizkreise des Hauses
mit der gewählten Lösung.

Eigene Messdaten (`messdaten.js`) bleiben im Speicher der Seite. `logger.read_series` liest Dateien von Loggern, Home
Assistant und Wetterdienst und rät, was jede Spalte misst, `field_data.hourly` bringt sie auf gemeinsame Stundenmittel und
nimmt das längste Stück ohne Lücke. Beim ganzen Haus trennt eine Erwartung für die inneren Gewinne (3 ± 1,5 W/m²) den
Wärmeverlust von den Gewinnen, sonst passen in gleichmäßigem Wetter beide zugleich größer ebenso gut.

Die **Hilfe** steht nur einmal, in `hilfe.js`: je Thema Titel, Suchwörter, Text und die Stelle der Seite, zu der es gehört.
`hilfefenster.js` zeigt sie neben den Formularen (am Handy als Blatt am unteren Rand) und setzt die ?-Knöpfe, `hilfe.html` zeigt alle
Themen auf einer eigenen Seite. `#hilfe=bypass` hinter der Adresse öffnet ein Thema. Auch die Begriffe des Berichts stehen dort.
Wer ein Werkzeug ergänzt oder ein Feld umbenennt, ändert das Thema mit; `test/test_hauslabor_hilfe.py` prüft, dass jedes
Werkzeug eines hat und alle Verweise stimmen. Das Thema zum Hahnblock zeigt sein Schema, ebenfalls aus `make_hauslabor_schema.py`:

![Hydraulikschema: Heizkörper am Hahnblock, dessen Bypass das Geschoss darüber speist](_extra/hauslabor/schema_hahnblock.svg)

Die Kosten der Maßnahmen (`planning.COSTS`) und die Streuungen der U-Werte
(`planning.KNOWLEDGE`) sind Annahmen. Der Bericht sammelt die gerechneten Werkzeuge
für den Druck. Er soll ohne die Seite lesbar sein: Zu jedem Teil stehen Frage, Leseanleitung und
Eingaben, die Maßnahmen mit Kosten und Förderung, am Ende die Begriffe. Das Hydraulikschema der Wärmepumpe zeichnet `scripts/make_hauslabor_schema.py`:

![Hydraulikschema der Wärmepumpe mit Heizkörpern und Fußbodenheizung](_extra/hauslabor/schema_wp.svg)

Der Heizungsvergleich zeigt daneben die Gas-Hybridheizung, bei der die Wärmepumpe den Rücklauf vorwärmt:

![Hydraulikschema der Gas-Hybridheizung mit Wärmepumpe, Gaskessel und Heizkörpern](_extra/hauslabor/schema_hybrid.svg)

Jeder Modul-Docstring nennt Norm, Literatur und Vereinfachungen; normative
Konstanten stehen mit Quelle in `constants.py`. Abhängigkeiten sind nur NumPy und
SciPy, matplotlib und PyYAML sind Extras.

## 5. Grenzen (bewusst)

- Die Bibliothek ist ein Lern- und Plausibilitätswerkzeug. Verbindliche
  Nachweise (GEG, Heizlast für die Förderung, Feuchteschutz) bleiben Fachplanung
  mit zugelassener Software.
- Materialwerte sind typische Bemessungswerte; für Nachweise gelten die Werte
  aus Leistungserklärung oder Zulassung. Für alte Baustoffe (Schüttungen, Lehm, Holzwolle-
  und Faserzementplatten) stammen die Werte aus den alten Ausgaben der DIN 4108 und
  streuen stark. Hygrische Kennwerte gibt es erst für wenige Materialien.
- Das hygrothermische Modell folgt Künzel und ist gegen Analytik und die
  Prüffälle getestet, ersetzt aber kein validiertes WUFI oder Delphin. Der Regen
  des synthetischen Jahrs ist ein Zufallsregen mit mittleren Monatssummen; die
  Testreferenzjahre des DWD enthalten keinen (`climate.with_rain` ergänzt ihn).
- Ein Luftknoten je Raum: keine Schichtung, keine Luftströmung zwischen Räumen,
  keine langwellige Abstrahlung an den Himmel.
- Die Anlage ist nicht dynamisch an das Gebäude gekoppelt; Pufferspeicher und
  Takten der Wärmepumpe fehlen.

## 6. Offen

- Validierung gegen Ubakus für U-Wert, Glaser und 2D-Details.
- Dynamische Kopplung von Anlage und Gebäude, Pufferspeicher.
- Instationäre 2D-Rechnung (Kapazitätsmatrix im FEM).
- Batteriespeicher und dynamische Stromtarife für die Wärmepumpe.
