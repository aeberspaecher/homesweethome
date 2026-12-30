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

Ein Gebäude ist eine YAML-Datei (oder ein Python-Dictionary gleicher Struktur), gelesen mit
`homesweethome.building.load` bzw. `from_dict`. Alle Angaben mit Vorgaben, Beispielen und häufigen Fehlern stehen auf der
Seite {doc}`gebaeudedatei`. Ein neuer Schlüssel im Format gehört in die Tabelle dort; `test/test_gebaeudedatei_doku.py`
prüft, dass keiner fehlt und dass die Beispiele der Seite rechnen. Hier steht, was dahinter liegt.

Beispielhäuser in `homesweethome/data/buildings/`:

| Datei | Haus | Notebook |
|---|---|---|
| `einfamilienhaus_1965.yaml` | Altbau mit einer Heizung, in der es etwas zu finden gibt | Notebook 300 (Heizlast nach DIN EN 12831-1), Notebook 400 (Heizkreis und Heizkurve) |
| `siedlungshaus_1928.yaml` | ausgebautes Dach, zwei Heizkreise | Notebook 302 (Altbau mit ausgebautem Dach), Notebook 402 (Heizkörper und Heizkreise im Haus) |
| `einfamilienhaus_1995.yaml` | niedrigerer Anbau, L-förmiger Wohn-Ess-Bereich | Notebook 303 (Übungshaus 1995 mit Anbau) |
| `stadthaus_1905.yaml` | Reihenmittelhaus mit denkmalgeschützter Fassade | Notebook 304 (Stadthaus 1905 mit geschützter Fassade) |
| `fertighaus_1975.yaml` | Bungalow aus Holztafeln mit Einrohrheizung | Notebook 305 (Fertighaus 1975 mit Einrohrheizung) |

### Räume und Umrisse

Das Format kennt keine Geometrie, nur Zahlen: Grundfläche, Höhe und für jedes Wandstück Fläche, Aufbau und Nachbar.
`outline` dient den Zeichnungen (`plotting.plot_floor_plans`, Hauslabor). Haben alle Räume eines Geschosses einen Umriss, gelten Kanten
ohne Nachbarraum in bis zu 0,6 m Abstand als Außenwand (dick), und die Fenster sitzen auf der längsten Außenkante ihrer
Himmelsrichtung. Sonst bleibt das Geschoss ein Schema: jeder Raum ein Rechteck mit seiner Fläche, gelegt nach den
Himmelsrichtungen seiner Außenwände. Was ein Geschoss von den Räumen darunter frei lässt, etwa einen niedrigeren Anbau,
erscheint gestrichelt.

Ein unbeheizter Raum ohne eigenes `theta` bekommt in der Heizlast die Temperatur aus seiner Wärmebilanz
(`heatload.unheated_temperatures`). Bei einem beheizten Nachbarhaus (`to: neighbour`) speichert in der Simulation die
halbe Dicke der Trennwand mit. Der Faktor für ein leeres, `constants.B_U_EMPTY_NEIGHBOUR`, ist eine Abschätzung.

**Anbau.** `quick_house(..., annex={"width": 5, "depth": 4, "side": "N"})` stellt einen beheizten
Anbau mit höchstens so vielen Geschossen wie das Haus an eine Seite. Wo beide sich berühren,
steht eine `trennwand` zwischen zwei Räumen; darüber bleibt die Hauswand Außenwand. Der Anbau
hat eigene Bauteile (`anbau_wand`, `anbau_fenster`, `anbau_flachdach` oder `anbau_decke`,
`anbau_boden`) und auf Wunsch ein eigenes Baujahr. Die Geschosshöhe ist die des Hauses.

### Welche Fläche worauf wirkt

Eine Geschossfläche, gegen die geprüft würde, gibt es im Format nicht. Jede Zahl wirkt nur dort, wo sie gebraucht wird:

- **Wärmeverluste durch Bauteile** hängen nur an den Elementflächen.
- **Lüftung und Luftmasse** hängen am Volumen, also Fläche × Höhe (oder `volume`).
- **Aufheizzuschlag** (DIN EN 12831-1) und alle Werte je m² hängen an der Raumfläche. Ist die Summe zu groß, wirkt das
  Haus pro m² besser.
- **Erdreich** (DIN EN ISO 13370) braucht das Maß B' der *ganzen* Bodenplatte, daher `ground` für das ganze Haus. Fehlt
  `area` darin, nimmt die Rechnung die Bodenfläche des einzelnen Raums, und der Boden verliert zu viel.

### Heizung

`emitters` und `heating` liest `hvac.system`. Nur mit `emitters` gibt `renovation.supply_by_room` den nötigen Vorlauf je Raum;
mit `heating` rechnet `hvac.balance` den Abgleich und zeichnet das Schema.

- **Heizkörper:** `type` und `sections` schlagen typische Katalogwerte nach (`data/radiators.csv`), die Kennlinie folgt DIN EN 442.
  `installation` mindert die Leistung nach `constants.EMITTER_INSTALLATION`.
- **Druck:** Den Druck in Vor- und Rücklauf entlang eines Strangs gibt `Balance.pressure_profile`.
- **Einrohrring:** Durch alle Heizkörper fließt dasselbe Wasser; seine Menge folgt aus der Spreizung des Heizkreises. Wie viel kühler
  es bei jedem Heizkörper ankommt, gibt `hvac.system.ring_drops`.
- **Geschoss des Wärmeerzeugers:** `hvac.placement.move_generator` setzt das Gerät probeweise in ein anderes Geschoss und
  schneidet die vorhandenen Stränge dort auf. Ein Strang mit Hahnblock behält seine Richtung.

![Hydraulikschema des Siedlungshauses 1928](figures/heizkreise.png)

### Luft und Holz in der Schicht

Luft im Gefach zählt als kleiner, abgeteilter Luftraum nach DIN EN ISO 6946, Anhang D (Breite kleiner als zehnmal
Dicke): Sie strahlt weniger als eine breite Luftschicht, ihr Widerstand ist etwas größer als der Tabellenwert. In der
gemischten Schicht wirkt sie wie ein Stoff mit λ = d/R. Hinter einer belüfteten Deckung gilt außen R_se = R_si.

`glaser.lining_check` prüft, ob eine Bekleidung mit Lattung innen feuchtetechnisch harmlos ist: wie feucht die Raumluft
an der Dampfbremse oder an der kalten Seite der Luftschicht wird. Die Aufbau-Werkstatt im Hauslabor hat
dafür Vorlagen und zeigt das Ergebnis. Gerechnet wird das in Notebook 100 (Schichtaufbau und U-Wert).

**μ-Werte.** `glaser` rechnet mit dem ungünstigeren Ende des μ-Bereichs jeder Schicht (DIN 4108-3): klein auf der warmen Seite der
Tauwasserebene, groß auf der kalten. Es probiert alle Lagen der Ebene und nimmt die mit dem meisten Tauwasser; `mu="mean"` rechnet mit
Mittelwerten. `reverse_diffusion`, die 2D-Feuchte in `fem2d` und `hygrothermal` bleiben bei Mittelwerten, weil sie kein Nachweis der Norm sind.
`hauslabor.moisture_checks` prüft jeden Abschnitt eines Bauteils, also auch Sparren und Ständer, und zeigt den, der durchfällt.

**Holz und heiße Tage.** `glaser` prüft für jede Holzschicht am Tauwasser, wie viel feuchter sie wird (5 % der Masse, Holzwerkstoffe
3 %); ist es zu viel, gilt der Nachweis als nicht erfüllt. `GlaserResult.drying_days` nennt die Trocknungsdauer, `drying_reserve` die Reserve nach
DIN 68800-2. `reverse_diffusion` rechnet dieselbe Bilanz für einen heißen Tag mit feuchten Außenschichten; das Klima dafür
(`constants.REVERSE_DIFFUSION_CLIMATE`) ist eine Annahme, keine Norm. `hauslabor.moisture_checks` gibt alles an die Aufbau-Werkstatt und
die Hinweise weiter. Gezeigt wird es in Notebook 110 (Tauwasser und Glaser-Verfahren).

**Außen dichte Dächer.** Liegt über Dämmung und Holz eine dichte Schicht (s_d ab 10 m), ist das Glaser-Verfahren kein
Nachweis. `tight_roof.tight_roof_check` geht dann die sieben Regeln für Flachdächer durch oder vergleicht Steildächer mit den Grenzen für Richtung und
Neigung; unbekannte Angaben bleiben offen. Die Aufbau-Werkstatt fragt sie ab. Beispiele stehen in Notebook 620 (Dach sanieren).

Verlangen die Regeln eine Simulation, rechnet `roof_moisture.roof_years` das Dach über mehrere Jahre (Notebook 114 (Holzdach über die
Jahre)). Holz und feuchtevariable Bremsen haben dort einen Dampfwiderstand, der mit der Feuchte sinkt, Raumluft aus Undichtigkeiten bringt Wasser an die kalte Schalung,
und `ClimateData.sky_loss` kühlt die Bahn nachts. `roof_range` rechnet günstige, mittlere und ungünstige Annahmen. `RoofCases` rechnet die mittleren und die ungünstigen Annahmen Jahr für Jahr für das Werkzeug „Dach über Jahre“ im Hauslabor.

**Lüftungskonzept.** `ventilation_concept` rechnet nach DIN 1946-6: Infiltration $e_z V n_{50}$ gegen den Feuchteschutz, die Gesamtluft einer Anlage und ihre Aufteilung auf die Räume.
Der Normtext lag nicht vor, die Werte in `constants.py` nennen ihre Sekundärquelle. Für den Jahresverbrauch gilt weiter $n_{50}$ · 0,07 (DIN V 18599-2). Beispiel: Notebook 422 (Lüftungskonzept nach DIN 1946-6).

**Lüftung je Raum.** `ventilation` rechnet das Haus als eine Zone, `room_ventilation` jeden beheizten Raum als eigene. Türen kennt das Format nicht:
`door_graph` verbindet jeden Raum mit dem Flur seines Geschosses und die Flure über die Treppe. Die Nutzung (`use`) bestimmt, wer wo schläft und wo Zu- und Abluft sitzen.
`compare_ventilation` rechnet das Werkzeug „Lüftung je Raum“ im Hauslabor, `plotting.plot_air_paths` zeichnet den Weg der Luft. Beispiel: Notebook 421 (Lüftung Raum für Raum).

**Alte Wände.** `old_walls.timber_frame_check` prüft Innendämmung an Sichtfachwerk nach den WTA-Grenzen, `old_walls.fill_cavity` füllt die
Luftschicht einer zweischaligen Wand. Beides rechnet Notebook 622 (Fachwerk und Kerndämmung).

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
- **Rechenzeit:** Im Browser kostet jeder Aufruf von NumPy ein Vielfaches der eigentlichen Rechnung. Die Zeitschleifen in
  `simulation` und `hygrothermal` rechnen deshalb vorab, was nicht vom Zustand abhängt. Die Heizung versucht zuerst die Räume
  der Stunde davor (`_SteadyControl`), und `transient.reduce` merkt sich, was es schon angepasst hat.
- **Rechenkern in C:** Die Zeitschleife der Feuchterechnung gibt es zweimal. In `hygrothermal` steht sie in Python, das ist die
  lesbare Fassung und der Maßstab. `kernel/hygrothermal.c` rechnet dasselbe, übersetzt in eine kleine WebAssembly-Datei. Sie läuft im
  Browser und mit dem Extra `fast` (Paket wasmtime) auch in Notebooks. Fehlt beides, rechnet Python. Wer eine Fassung ändert, ändert
  beide, ruft `scripts/build_kernel.sh` auf (braucht clang und wasm-ld) und nimmt die neue `.wasm`-Datei mit in den Commit.
  `test/test_kernel.py` vergleicht die Fassungen und merkt, wenn die Datei nicht zum Quelltext passt.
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
├── glaser.py           Glaser (DIN 4108-3:2018/2001), Holzfeuchte, Trocknungsdauer und -reserve, Umkehrdiffusion
├── tight_roof.py       Holzdächer, die außen dicht sind: Regeln für Flach- und Steildach
├── old_walls.py        Sichtfachwerk von innen dämmen, Hohlraum im zweischaligen Mauerwerk füllen
├── hygrothermal.py     Wärme und Feuchte instationär (Künzel, DIN EN 15026), Innenklima Anhang C
├── kernel/             dieselbe Zeitschleife in C, übersetzt in WebAssembly (Browser, wasmtime)
├── roof_moisture.py    Holzdach über Jahre: Sonne, Himmel, Luftundichtigkeit, Holzfeuchte und Fäulnisgrenze, Spanne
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
├── file_check.py      Hinweise auf überlesene und unplausible Einträge der Gebäudedatei
├── typology.py        Pauschal-U-Werte nach Baualter (BAnz AT 04.12.2020 B1), quick_house
├── model3d.py         Flächen im Raum für die 3D-Ansicht: Umrisse in Außenmaßen, Dachformen, Prüfhinweise
├── heating3d.py       Heizkreise im Raum: Erzeuger, Heizkörper, Rohre mit Wassertemperatur (Skizze)
├── heatload.py        Raumheizlast (Verfahren nach DIN EN 12831-1, Erdreich ISO 13370)
├── uncertainty.py     Monte-Carlo-Unsicherheit der Heizlast, Rangkorrelation (JCGM 101)
├── identification.py  2R2C-Grey-Box-Modell des Hauses aus Messdaten (Madsen, Bacher)
├── logger.py          Messdateien unbekannter Bauart lesen (Logger, Home Assistant, DWD), Stundenmittel
├── field_data.py      Eigene Messungen auswerten: U-Wert einer Wand, Wärmeverlust des Hauses
├── simulation.py      Gebäude → RC-Netzwerk, Jahressimulation, ideale Heizung, Sommer
├── renovation.py      Sanierungsfahrplan: Maßnahmen, Zustände, Reihenfolgen, Kennzahlen
├── planning.py        Planungsfragen an ein Haus: Fahrplan, Sommer, Ecken, Spanne, Verbrauch, WP, Lüftung, kleine Hebel
├── heat_pump_design.py Wärmepumpe im Bestand mit wenig Aufwand: Heizkörper, Rohre, Pumpe, Trennspeicher suchen
├── heating_topology.py Experimentell: Heizkörper anders anschließen, möglichst auf alten Rohren; Nutzen und Annahmen
├── heat_pump_comparison.py Mehrere Wärmepumpen im selben Haus: Strom, Bivalenzpunkt, ungedeckter Bedarf, Takten
├── heating_comparison.py Gaskessel, Wärmepumpe, Hybrid, Pellets und Fernwärme über die Jahre: Kosten, Förderung, CO₂
├── thermal_response.py Hitzewoche mit Wärmebilanz, Auskühlen und Nachtabsenkung, Bauteil am heißen Tag
├── night_setback.py   Nachtabsenkung je Heizkreis: Heizkurve tiefer oder Kreis aus, Kosten und Aufheizen
├── airtightness.py    Luftdichtheit: Blower Door (ISO 9972), Auftrieb, Wind, Fugen, Tauwasser
├── economics.py       Wirtschaftlichkeit: Annuität, Kapitalwert, BEG-Förderung (Stand 07/2026), CO₂-Preis, Biotreppe des GModG
├── comfort.py         Behaglichkeit: PMV/PPD (ISO 7730), Strahlungsasymmetrie, Kaltluftabfall, adaptiv
├── emission.py        Heizflächen im Hausmodell: Strahlung, Konvektion, beheizter Boden mit Verlust nach unten
├── comfort_map.py     Behaglichkeit je Raum und Stunde: Oberflächen, Feuchtebilanz, PMV mit passender Kleidung
├── cellar.py          Keller lüften: Taupunktvergleich, Kellerjahr mit speichernden Wänden
├── laundry.py         Wäsche trocknen im Zimmer: Verdunstung, Lüften, Luftentfeuchter, Feuchtepuffer, kalte Stellen
├── indoor_air.py      Raumluft: Formaldehyd umrechnen, Asbest-Freimessung
├── ventilation.py     Lüftung: DIN 1946-6, Feuchte, CO₂, WRG, Ventilatorstrom        
├── ventilation_concept.py Lüftungskonzept nach DIN 1946-6: reichen die Fugen, Luftmengen je Stufe und Raum
├── room_ventilation.py Lüftung je Raum: CO₂ und Feuchte über einen Wintertag, Türen, Fenster, Fugen, Abluft, Einzelgeräte, zentrale Anlage
├── dhw.py             Trinkwarmwasser: Zapfungen, Speicher, Zirkulation, Hygiene (W 551)
├── heating_form.py    Heizkörper und Stränge als Formular: lesen, vorschlagen, schreiben
└── hvac/
    ├── emitters.py      Heizkörper und Fußbodenheizung (DIN EN 442, DIN EN 1264)
    ├── floor.py         Boden-, Wand- und Deckenheizung: Leistung, Vorlauf und Trägheit aus Rohrabstand, Estrich, Belag und Dämmung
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

Die Seite hat fünf **Ansichten**: Haus, Umbauen, Heizung, Fragen und Bericht, am Handy als Leiste unten, am Rechner links. Dahinter liegen
Seiten: je Abschnitt (`#werkstatt`, `#heizflaechen` …) und je Werkzeug (`#t-hb` …) eine. `ansichten.js` zeigt immer nur eine davon;
`data-seite="haus umbauen"` an einem Element nennt die Seiten, auf denen es steht. Die Adresse nennt die Seite oder eine Stelle darauf
(`#hl-box`), deshalb gehen Links, Lesezeichen, die Zurück-Taste und die Adressen der früheren langen Seite (`OLD`).
Skripte wechseln mit `ANSICHT.open(id)`, das Ereignis `seite` meldet jeden Wechsel (die Werkstatt rechnet erst dann). Eine neue Seite braucht einen Eintrag in `PAGES` und einen Link aus einer Ansicht (getestet).
Die Zeilen unter „Das Haus im Einzelnen“ und „Weiter damit“ zeigen die wichtigste Zahl ihrer Seite (`brief` in `index.html`, `kz-…`).
Der Streifen oben führt zurück zur Ansicht und nennt das geladene Haus und seinen Stand („Bestand“ oder „geändert“); der Link führt zur
Seite „Häuser“ (`#haeuser`).
Auf jeder Seite stehen die Eingaben über dem, was daraus folgt: unter „Haus“ erst Haus, Heizung, Klimajahr und Preise, dann Bild und Kennzahlen;
unter „Umbauen“ erst die Regler (am Handy zeigt die kleine Leiste darüber ihre Wirkung), dann das Ergebnis. Heizung und Klimajahr lassen sich
auf mehreren Seiten wählen: Jedes Feld mit `data-wahl="heat"` oder `"klima"` zeigt und setzt denselben Wert. Die Aufbau-Werkstatt ist aus Haus, Umbauen und Fragen direkt verlinkt.
Die Fragen und Überschriften der Werkzeuge stehen in `QUESTION` in `werkzeuge.js`, die Gruppen in `hilfe.js`. Farben stehen als `light-dark()` in `:root`:
Neue Zeichnungen nehmen diese Variablen, damit sie auch im dunklen Theme lesbar sind.
Was zusammengehört, steht zusammen: Unter „Heizung“ (`#heizen`) liegen Heizkörper, Abgleich, Pumpe, Wärmepumpe und Warmwasser,
also alle Werkzeuge der Gruppe `heizen`. Jede Zeile zeigt ihre wichtigste Zahl (`BRIEF` in `werkzeuge.js`), „Fragen“ findet sie
nur noch über die Suche. Mehr als fünf Ansichten passen am Handy nicht in die Leiste.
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
„Innendämmung über Jahre“ (`interior_insulation.LongRun`) rechnet jahrweise, ebenso „Dach über Jahre“ (`roof_moisture.RoofCases`), damit die Seite den Fortschritt zeigt
und später weiterrechnen kann. So gibt es nur eine Implementierung der Bauphysik (Ausnahme: `keller.js`, damit die Antwort im Keller ohne Python da ist; ein Test vergleicht beide), und was im Browser
erscheint, ist dasselbe wie im Notebook. Gerechnet wird auf dem Gerät des Nutzers.

Eigene Häuser liegen nur im `localStorage` des Browsers (`hauslabor-eigen`), Varianten, Raumtemperaturen und der
Abgleichfaktor je Haus in weiteren Einträgen unter demselben Schlüssel. `PER_HOUSE` in `index.html` ist die Liste
dieser Einträge: Kopieren, Umbenennen und Löschen auf der Seite „Häuser“ gehen sie durch; wer je Haus etwas Neues speichert, nimmt den Eintrag dort auf.
Die Regler stehen als Abweichung vom Bestand in `hauslabor-regler`, der Tag der letzten Sicherung als Datei in `hauslabor-sicherung`. Ein eigenes Haus trägt den Text seiner
Gebäudedatei bei sich (`text`); der Editor zeigt immer das ausgewählte Haus, ungerechnete Änderungen liegen bis zum Schließen der Seite in `drafts`. So stehen auch die Angaben
der Werkzeuge je Haus in `hauslabor-werkzeuge` (`keep` und `recall` in `werkzeuge.js`, jedes Feld mit einer `id` ist dabei).

Energiepreise gibt es nur einmal (`PRICES` in `index.html`, gespeichert in `hauslabor-preise`): Gas wie auf der Rechnung,
also je kWh Brennwert, Strom für die Wärmepumpe und Haushaltsstrom. Startwerte für Gas und Wärmepumpenstrom sind die aus
`heating_comparison.PRICES`, der für den Haushalt ist `constants.ELECTRICITY_PRICE`. Pumpen und der Heizstab für Warmwasser
rechnen mit dem Haushaltsstrom (`household_price` in `dhw.hot_water` und `heat_pump_design`). Mit dem Häkchen „Ein Strompreis“ (`onePrice`)
zahlt auch die Wärmepumpe den Haushaltspreis; ihr eigener bleibt gespeichert. Den geltenden Preis in ct liefert `HL.cents`. Ein Feld mit `data-price` zeigt und ändert den gemeinsamen Preis. Wo Gas je kWh Heizwert zählt
(Kennzahlen oben, Sanierungsfahrplan, Warmwasser, kleine Hebel), rechnet `HL.price("gas")` ihn mit `GAS_HS_HI` um;
`compare_heating` macht das selbst.

Was gerechnet wird, steht überall dabei: `configText` (`werkzeuge.js`) beschreibt Haus, Maßnahmen und Klimajahr über dem
Formular, über jedem Ergebnis (Stand beim Rechnen) und damit im Bericht. Abschnitte, die den Reglern folgen, bekommen ein
Element mit `data-conf` (`drawConfig` in `index.html`).

**Farben in der Gebäudedatei** (`editor.js`): ein kleiner Zerleger für YAML und JSON färbt eine Ebene hinter dem
Textfeld, ohne fremde Bibliothek. Beispielhäuser holt der Editor aus `py/bundle.js`.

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

Neben der Hausauswahl, auf den Seiten „Haus“ und „Häuser“, steht das Haus in 3D (`ansicht3d.js`; es ist eine Ansicht,
die mit der Seite umzieht). Die Flächen rechnet
`model3d.building_3d`: Raumumrisse auf Außenmaße geweitet, Geschosse gestapelt, Dachschrägen aus Neigung, Kniestock und
Raumhöhe. Die Seite zeichnet sie mit WebGL, ohne Zusatzbibliothek, gefärbt nach Heizlast, U-Wert (mit den Reglern)
oder Temperatur. Was die Datei nicht sagt, ist vereinfacht: Fenster sitzen gleichmäßig verteilt auf der Außenwand ihrer
Himmelsrichtung, über einer obersten Decke steht ein angenommenes Satteldach. Bei Häusern mit Umrissen nennt die Ansicht
Außenkanten ohne Bauteil und Bauteile ohne Außenkante, meist eine falsche Himmelsrichtung.
Der Knopf „Heizkreis“ macht das Haus gläsern und zeigt darin, was `heating3d.heating_3d` liefert: Erzeuger, Heizkörper und
Rohre in der Farbe ihrer Wassertemperatur nach `hvac.system.balance`. Raum, Strangfolge und Geschoss des Erzeugers
(`generator`, sonst das unterste) stehen in der Datei. Der Platz im Raum und der Weg der Rohre sind eine Skizze. Ohne Heizkreise
gibt es den Knopf nicht.
Dieselben Flächen zeichnet `plotting.plot_building_3d` als Explosionsansicht für Notebooks und Büchlein, mit den Farben
von `plot_floor_plans`; verdeckte Flächen entfernt ein Tiefenpuffer in NumPy.

Die Werkzeuge (`werkzeuge.js`) stellen der Gebäudedatei Planungsfragen. Sie rufen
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
| Behaglichkeit | `comfort_map.comfort_year` | `simulation` mit `emission` (Strahlung der Heizflächen), `comfort` (PMV nach DIN EN ISO 7730) mit Oberflächentemperaturen und Feuchtebilanz je Raum |
| Auskühlen und Aufheizen | `thermal_response.cooling_down` | `simulation`, Heizkurve und Arbeitszahl je Stunde |
| Nachtabsenkung je Heizkreis | `night_setback.night_setback` | `simulation` mit trägen Heizflächen (`emitters`), `hvac.placement`, `hvac.heating_curve`, `hvac.boiler`, `hvac.heat_pump`; braucht `heating`; Rechnung aus Notebook 403 (Nachtabsenkung je Heizkreis) |
| Schimmel an Ecken | `cold_corners` | `details` (2D-FEM), f_Rsi |
| Innendämmung über Jahre | `interior_run`, `interior_result` | `interior_insulation`, `hygrothermal`, `climate` |
| Dach über Jahre | `roof_run`, `roof_result` | `roof_moisture`, `hygrothermal`, `climate`, zum Vergleich `glaser`; Rechnung aus Notebook 114 (Holzdach über die Jahre) |
| Spanne der Heizlast | `heat_load_range` | `uncertainty` (Monte Carlo) |
| Verbrauch abgleichen | `consumption_check` | `simulation` bei kühleren Räumen |
| Eigene Messdaten | `field_data.wall_from_data`, `field_data.house_from_data` | `logger` liest die Dateien; `measurement` (ISO 9869-1), `identification` (RC-Modell) |
| Heizungen im Vergleich | `heating_comparison.compare_heating` | `simulation`, `hvac.heat_pump`, `economics` (KfW 458, CO₂-Preis, Biotreppe); Rechnung aus Notebook 440 (Heizungen im Vergleich) |
| Wärmepumpe und PV | `heat_pump_check` | `hvac.heat_pump`, `pv`, TA Lärm |
| Hydraulischer Abgleich | `heat_pump_circuits`, mit `source="gas"` für einen Brennwertkessel | `hvac.placement`, `hvac.system`, `hvac.boiler`; braucht `heating`, das Formular darüber trägt es ein |
| Hydraulikschema im Heizungs-PDF | `heating_schematic` | `hvac.schematic.draw_network` mit dem abgeglichenen Netz aus `hvac.system`; die Seite lädt dafür matplotlib nach |
| Wärmepumpen vergleichen | `heat_pump_comparison.heat_pump_units`; `browser.heat_pump_file` prüft eine eigene Gerätedatei | `hvac.devices`, `hvac.heat_pump`, `hvac.storage`, `simulation` in allen drei Klimajahren; Rechnung aus Notebook 414 (Wärmepumpen im Vergleich) und Notebook 415 (Speicher und Takten) |
| Wärmepumpe auslegen | `heat_pump_design.heat_pump_design`, mit `unit` für ein Gerät aus `hvac.devices` und `topology` für andere Rohrwege (`heating_topology.joint_search`); `browser.design_file` übernimmt eine Lösung als eigenes Haus | `hvac.placement`, `hvac.system`, `hvac.heat_pump`, `simulation`; braucht `heating`; Rechnung aus Notebook 413 (Wärmepumpe mit wenig Aufwand) |
| Rohre neu ordnen (experimentell) | `heating_topology.heating_topology`, mit `today_source`, wenn das Gerät wechselt; `browser.design_file` übernimmt einen Vorschlag als eigenes Haus | `heating_comparison.device_cost` (Gerätepreis, KfW 458), `hvac.placement`, `hvac.system`, `hvac.pump_control`, `heating3d` (Plätze), `heat_pump_design` (Heizkörper für einen gewünschten Vorlauf); braucht `heating` |
| Warmwasser und Zirkulation | `dhw.hot_water` | `dhw` (Speicher, Rohr über den Tag), `hvac.heat_pump`, DVGW W 551; hängt nicht an der Hülle |
| Lüftungskonzept | `ventilation_check` | `ventilation_concept`, `ventilation`, `moisture`, DIN 1946-6 |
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

„Rohre neu ordnen“ (`topologie.js`, Rechnung in `heating_topology.py`) ist experimentell. Eine Strahlsuche ändert die Topologie Schritt für
Schritt: Strang teilen, Enden tauschen, Heizkörper umhängen, von hinten speisen, Hahnblock durch T-Stücke ersetzen, Weiche aus- oder einbauen.
Für jede sucht der Algorithmus von Dijkstra die Rohrwege über alte Rohre (je einmal nutzbar) und neue, wobei ein Wechsel des Geschosses neben
vorhandenen Rohren billig und ein neuer Durchbruch teuer ist. Eine Schätzung mit festen Wassermengen siebt vor, die besten werden mit
`heat_pump_balance` abgeglichen. Verglichen werden drei Zustände: heute, die alte Verrohrung hergerichtet, die neue. So steht beim Nutzen (Euro, Heizleistung
bei gleichem Vorlauf, Vorlauf, Pumpenstrom) nur das auf dem Konto der Rohre, was sie wirklich bringen. Die Gebäudedatei nennt weder den Platz der
Heizkörper noch die Deckendurchgänge; was das Formular nicht erfragt oder leer bleibt, wird angenommen und in `assumptions` mit Wert, Herkunft und Grund ausgegeben.
Wechselt das Gerät („Heizung heute“ und „Heizung danach“), rechnet „heute“ mit dem alten, die beiden anderen Zustände mit dem neuen, samt Gerätepreis, Förderung und Wartung
aus dem Heizungsvergleich. Den Strom der Wärmepumpe rechnen beide Werkzeuge mit derselben Funktion (`heat_pump_design.heat_pump_year`).
Mit „Auch andere Rohrwege prüfen“ sucht „Wärmepumpe auslegen“ Vorlauf, Heizkörper und Rohre zusammen (`joint_search`): Die Strahlsuche liefert bis zu drei andere
Topologien, die mehr bringen als die heutige, jede bekommt die volle Suche nach Heizkörpern, und alle Lösungen treten gegeneinander an. Bei guter Verrohrung bleibt keine übrig.
Grenzen: ein Heizkreis ohne Mischer, keine verzweigten Rohre, alle Heizkörper bleiben an ihrem Platz. Vorher und nachher stehen als Strangschema,
im Grundriss und auf Wunsch als Hydraulikschema (`heating_schematic`) da.

Eigene Messdaten (`messdaten.js`) bleiben im Speicher der Seite. `logger.read_series` liest Dateien von Loggern, Home
Assistant und Wetterdienst und rät, was jede Spalte misst, `field_data.hourly` bringt sie auf gemeinsame Stundenmittel und
nimmt das längste Stück ohne Lücke. Beim ganzen Haus trennt eine Erwartung für die inneren Gewinne (3 ± 1,5 W/m²) den
Wärmeverlust von den Gewinnen, sonst passen in gleichmäßigem Wetter beide zugleich größer ebenso gut.

Die **Hilfe** steht nur einmal, in `hilfe.js`: je Thema Titel, Suchwörter, Text und die Stelle der Seite, zu der es gehört.
Sie kommt ohne Notebooks, Büchlein und diese Doku aus. Was man wissen muss, steht in ihr selbst: die Grundlagen in
`hilfe_wissen.js`, Tabellen, Diagramme und die Gebäudedatei in `hilfe_daten.js` und `bild_*`. Diese schreibt
`python scripts/make_hauslabor_hilfe.py` aus `gebaeudedatei.md`, der Materialliste und der Bibliothek; ein Test prüft, ob sie
aktuell sind. Ein Notebook darf nur in der letzten Zeile eines Themas stehen („Zum Vertiefen, nicht nötig“).
`hilfefenster.js` zeigt sie neben den Formularen (am Handy als Blatt am unteren Rand) und setzt die ?-Knöpfe, `hilfe.html` zeigt alle
Themen auf einer eigenen Seite. `#hilfe=bypass` hinter der Adresse öffnet ein Thema. Auch die Begriffe des Berichts stehen dort.
Wer ein Werkzeug ergänzt oder ein Feld umbenennt, ändert das Thema mit; `test/test_hauslabor_hilfe.py` prüft, dass jedes
Werkzeug eines hat und alle Verweise stimmen. Das Thema zum Hahnblock zeigt sein Schema, ebenfalls aus `make_hauslabor_schema.py`:

![Hydraulikschema: Heizkörper am Hahnblock, dessen Bypass das Geschoss darüber speist](_extra/hauslabor/schema_hahnblock.svg)

Die Kosten der Maßnahmen (`planning.COSTS`) und die Streuungen der U-Werte
(`planning.KNOWLEDGE`) sind Annahmen. Der Bericht sammelt die gerechneten Werkzeuge
für den Druck. Er soll ohne die Seite lesbar sein: Zu jedem Teil stehen Frage, Leseanleitung und
Eingaben, die Maßnahmen mit Kosten und Förderung, am Ende die Begriffe.
Der Knopf „Heizung als PDF“ druckt nur die Heizung (`buildHeatingReport`): Hydraulikschema, Abgleich und Pumpe immer, dazu die
gerechneten Werkzeuge der Gruppe `heizen`, die angehakt sind. Breite Schemata bekommen eine Seite im Querformat (`@page quer`). Das Hydraulikschema der Wärmepumpe zeichnet `scripts/make_hauslabor_schema.py`:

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
  streuen stark. Hygrische Kennwerte gibt es erst für wenige Materialien; die der Holzwerkstoffe und der
  Holzfaserdämmplatte sind Messwerte des Fraunhofer IBP (2004).
- Das hygrothermische Modell folgt Künzel und ist gegen Analytik und
  zwei HAMSTAD-Fälle getestet, ersetzt aber kein validiertes WUFI oder Delphin. Der Regen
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
