# homesweethome: Architektur, Gebäudemodell und Roadmap

Stand: Dezember 2026, Entwurf zur Abstimmung.

## 1. Ziel und Leitlinien

homesweethome verbindet drei Dinge zu Bauphysik und Gebäudesimulation:

1. eine **Python-Bibliothek** (`homesweethome`), die die Rechenverfahren
   implementiert, normnah, aber mit klar benannten Vereinfachungen,
2. **Jupyter-Notebooks**, die die Physik und die Modellierung erklären und
   zugleich Werkzeuge für Bauherren sind (der „Privat-Ubakus“: eigene Aufbauten
   eintragen, U-Wert, Temperatur, Glaser, später Heizlast und Simulation),
3. ein **Büchlein** („Ein Rundgang durch die Bauphysik“) im Aufbau und Stil des
   Optik-Buchs, für ein technisch-akademisch vorgebildetes Publikum.

Leitlinien, übernommen von pyoptics und dem Optik-Buch:

- Nur NumPy und SciPy als Pflichtabhängigkeiten; matplotlib, PyYAML usw. als Extras.
- Kleine, unabhängige Bausteine; jedes Modul mit Literatur und Normbezug im Docstring.
- Numerik wird gegen analytische Fälle und Norm-Prüfbeispiele getestet
  (z. B. DIN EN ISO 10211 Anhang C für die 2D-Wärmeleitung).
- Notebooks mit dreistelligen Nummern in Lesereihenfolge (Hunderter = Teil),
  immer mit Nummer **und** Namen zitiert, `names.json` und `toc.json` als Register.
- Code und Docstrings auf Englisch, Notebooks und Buch auf Deutsch.

## 2. Drei Modellebenen

Die zentrale Idee: **eine** Beschreibung des Hauses, aus der je nach Frage
unterschiedlich feine Rechenmodelle abgeleitet werden.

| Ebene | Frage | Modell | Modul |
|---|---|---|---|
| Bauteil (1D) | U-Wert, Temperaturverlauf, Tauwasser, Speicherverhalten | Schichten in Reihe; Glaser; 1D-Finite-Differenzen; Admittanzmethode (ISO 13786) | `assembly`, `glaser`, `transient` |
| Detail (2D) | Wärmebrücken: ψ-Wert, f_Rsi, Querwärmeleitung | stationäre 2D-Wärmeleitung mit linearen Dreieckselementen (FEM) | `fem2d` |
| Gebäude | Heizlast, Temperaturverlauf über Tage und Jahre, Sommer, Anlagentechnik | Raum-Graph → statische Heizlast (DIN EN 12831-1) oder RC-Netzwerk (Zustandsraum) | `building`, `hvac` |

Die Ebenen sind verkettet: U-Werte und Speicherparameter kommen aus der
Bauteil-Ebene, ψ-Werte aus der Detail-Ebene, beide fließen in das Gebäudemodell.

## 3. Wie ein Gebäude modelliert wird (Vorschlag)

### 3.1 Beschreibungsmodell (Daten)

Ein Gebäude wird in YAML beschrieben (Python-Objekte gleicher Struktur für
Notebooks). Die Hierarchie:

```
Building
├── site: Standort, Klimadatensatz, Norm-Außentemperatur
├── assemblies: Bibliothek von Schichtaufbauten (Referenzen auf Materialien)
├── zones: thermische Zonen (beheizt / unbeheizt / Erdreich)
│   └── rooms: Raum mit Fläche, Volumen, Soll-Temperatur, interne Lasten, Nutzung
│       └── elements: Bauteilfläche (Fläche, Orientierung, Neigung, Aufbau,
│                     grenzt an: außen | Erdreich | unbeheizt | Raum X)
│           └── openings: Fenster/Türen (U_w, g, Rahmenanteil, Verschattung)
├── thermal_bridges: Länge × ψ (aus Katalog oder fem2d), Zuordnung zu Räumen
├── ventilation: n50, Lüftungsanlage mit Wärmerückgewinnung, Fensterlüftung
└── systems: Wärmeerzeuger, Heizkreise, Heizflächen je Raum, Pumpen, Speicher
```

Beispiel (Ausschnitt):

```yaml
assemblies:
  aw_bestand:
    heat_flow: horizontal
    layers:
      - {material: kalkputz, d: 0.015}
      - {material: vollziegel, d: 0.365}
      - {material: kalkzementputz, d: 0.02}
rooms:
  wohnen:
    zone: eg
    area: 28.0
    height: 2.5
    theta_set: 20
    elements:
      - {assembly: aw_bestand, area: 12.5, orientation: S, adjacent: outside,
         openings: [{type: fenster_2fach, area: 3.2}]}
      - {assembly: iw_ziegel, area: 10.0, adjacent: kueche}
      - {assembly: boden_keller, area: 28.0, adjacent: keller}
    thermal_bridges:
      - {type: fensterlaibung, length: 7.4, psi: 0.10}
```

### 3.2 Topologie als Graph

Räume (und Umgebung, Erdreich, unbeheizte Zonen) sind **Knoten**, Bauteile
**Kanten**. Eine Innenwand zwischen zwei Räumen ist eine Kante zwischen zwei
Raumknoten, eine Außenwand eine Kante zum Knoten „außen“. Aus diesem Graphen
entstehen alle Rechenmodelle durch Abbildung der Kanten:

- **Statisch (Heizlast DIN EN 12831-1):** jede Kante wird zu einem Leitwert
  H = U·A (+ Σψ·l), Lüftung zu H_V = ρ c V̇ (1 − η_WRG); die raumweise Heizlast ist
  Φ_HL = Φ_T + Φ_V + Φ_RH bei Norm-Außentemperatur. Ergebnis je Raum, Summe für
  die Erzeugerauslegung.
- **Dynamisch (RC-Netzwerk):** jede Kante wird zu einem kleinen RC-Ersatzschaltbild,
  jeder Raum zu einem Luftknoten mit Kapazität. Das Netzwerk wird automatisch zu
  einem linearen Zustandsraummodell zusammengesetzt,
  **C dT/dt = −K T + B u(t)**, mit dünn besetzten Matrizen (scipy.sparse).

### 3.3 RC-Ersatzschaltbilder für Bauteile

- **Opake Bauteile:** Standard ist ein 3R2C-Glied (innen–Masse–Masse–außen),
  wahlweise 2R1C oder feiner. Die Parameter werden aus dem Schichtaufbau
  **reduziert**: Das RC-Glied soll die thermische Admittanz des echten
  Schichtaufbaus (Matrixmethode der DIN EN ISO 13786) bei der Tagesperiode und
  den stationären U-Wert exakt treffen. Damit stimmen Wärmeverlust, Speicher-
  verhalten und Phasenverschiebung, ohne jede Schicht zu diskretisieren. Für
  Prüfzwecke gibt es die feine Diskretisierung (eine Kapazität je Teilschicht).
- **Fenster:** reiner Widerstand (keine Masse) plus solarer Eintrag g·I·A·F_Verschattung
  auf Luft- und Massenknoten.
- **Erdreich:** vereinfachtes Modell nach DIN EN ISO 13370 (stationär mit
  Monats-Amplitude), später feiner.
- **Innenbauteile und Möbel:** Kapazitäten am Raumknoten.
- **Lüftung und Infiltration:** Leitwert Raum → außen (bzw. Zuluft nach WRG).

Zeitintegration: stündlich, implizit (Crank-Nicolson oder exakt über die
Matrix-Exponentialfunktion, da das System linear ist). Regelung und Anlagen
(Thermostat, Heizkurve, Wärmepumpe) koppeln als Eingänge u(t), die von den
Zuständen abhängen, mit einem einfachen Operator-Splitting je Zeitschritt.

Als **Grobmodell** gibt es zusätzlich das 5R1C-Modell der DIN EN ISO 13790 /
ISO 52016-1 (ein Knoten je Zone), schnell genug für Variantenmatrizen und als
Plausibilitätsvergleich zum feinen Netzwerk.

**Detaillierungsgrad wählbar:** dieselbe Beschreibung liefert ein 1-Zonen-,
ein Zonen- oder ein raumweises Modell, indem Räume zu Knoten zusammengefasst
werden.

### 3.4 Wärmebrücken: 2D-FEM

- Geometrie aus achsparallelen Rechtecken mit Materialien (JSON), optional aus
  einer Rastermaske (Bild) für Lernfälle.
- Strukturiertes Dreiecksnetz mit Verfeinerung an Materialgrenzen, reiner
  Python-/SciPy-Code (keine Pflichtabhängigkeit auf gmsh).
- Lineare Dreieckselemente, Robin-Randbedingungen (R_si, R_se mit θ),
  adiabate Schnittebenen nach DIN EN ISO 10211.
- Ausgaben: Temperaturfeld, Isothermen, Wärmestromlinien, L_2D,
  ψ = L_2D − Σ U_j l_j, minimaler f_Rsi.
- Validierung: Prüfbeispiele der DIN EN ISO 10211 (Anhang C) und Vergleich
  mit Ubakus-Details.
- Später: transient (Kapazitätsmatrix), 3D-Ecken nur als Ausblick.

### 3.5 Anlagentechnik

| Thema | Modell |
|---|---|
| Heizflächen | Heizkörperkennlinie Q = Q_N (ΔT_log/ΔT_log,N)^n, n ≈ 1,3 (Heizkörper) bzw. 1,1 (Fußbodenheizung) |
| Vorlauf/Rücklauf | Energiebilanz Q = ṁ c (θ_VL − θ_RL), Spreizung, Heizkurve θ_VL(θ_e) |
| Hydraulik | Rohrnetz mit Druckverlusten (Darcy-Weisbach, k_v-Werte), Anlagenkennlinie, hydraulischer Abgleich (Verfahren A/B) |
| Pumpen | Kennlinien, Betriebspunkt, Regelungsarten konstant / Δp-c / Δp-v, elektrische Leistung |
| Hydraulische Trennung | hydraulische Weiche und Pufferspeicher als Mischknoten bzw. geschichteter Speicher (Mehrknoten), Wärmetauscher |
| Wärmepumpe | Carnot-COP mal Gütegrad bzw. Kennfeld aus Datenblatt, Bivalenzpunkt, JAZ aus Simulation |
| Lüftung | Wärmebereitstellungsgrad, Ventilatorleistung |

## 4. Paketstruktur

```
homesweethome/
├── constants.py        Normwerte (R_si/R_se, Glaser-Klima, Schimmelkriterium)      [da]
├── moisture.py         feuchte Luft: p_sat, Taupunkt, absolute Feuchte               [da]
├── materials.py        Material, MaterialDB, CSV-Import; data/materials.csv          [da]
├── assembly.py         Schichtaufbau, U-Wert (ISO 6946, inhomogene Schichten)        [da]
├── glaser.py           Glaser (DIN 4108-3:2018/2001), Feuchteprofil, Trocknungsreserve [da]
├── hygrothermal.py     Wärme und Feuchte instationär (Künzel, DIN EN 15026), Innenklima Anhang C [da]
├── plotting.py         Schnittbild, Temperatur, Glaser, Feuchte, report(), R- und s_d-Anteile,
│                       Fensteransicht, 2D-Geometrie, Raumschema je Geschoss            [da]
├── circuits.py         Ersatzschaltbilder: Widerstandskette, RC-Glied, Raum-Netzwerk  [da]
├── windows.py          Fenster: U_w aus U_g, U_f, ψ_g (EN ISO 10077-1), g-Wert       [da]
├── transient.py        1D-Finite-Differenzen, Admittanz (ISO 13786), RC-Reduktion    [da]
├── climate.py          DWD-TRY-Leser, Sonnenstand, Strahlung auf geneigte Flächen    [da]
├── sky.py              Anisotroper Himmel nach Perez (1990) für geneigte Flächen     [da]
├── fem2d.py           2D-FEM: Rechteck-Netz, Wärme und Diffusion, ψ und f_Rsi       [da]
├── lattice.py          2D-RC-Netz eines Sparrenfelds, Grenzfälle = ISO-6946-Grenzwerte [da]
├── details.py         Detailkatalog: Ecke, Deckenauflager, Balkon, Fensterlaibung   [da]
├── building.py        Gebäude, Räume, Bauteile, YAML-Format, Raum-Graph              [da]
├── typology.py        Pauschal-U-Werte nach Baualter (BAnz AT 04.12.2020 B1), quick_house [da]
├── heatload.py        Raumheizlast (Verfahren nach DIN EN 12831-1, Erdreich ISO 13370) [da]
├── uncertainty.py     Monte-Carlo-Unsicherheit der Heizlast, Rangkorrelation (JCGM 101)
├── identification.py  2R2C-Grey-Box-Modell des Hauses aus Messdaten (Madsen, Bacher)
├── simulation.py      Gebäude → RC-Netzwerk, Jahressimulation, ideale Heizung, Sommer [da]
├── renovation.py      Sanierungsfahrplan: Maßnahmen, Zustände, Reihenfolgen, Kennzahlen [da]
├── airtightness.py    Luftdichtheit: Blower Door (ISO 9972), Auftrieb, Wind, Fugen, Tauwasser [da]
├── economics.py       Wirtschaftlichkeit: Annuität, Kapitalwert, BEG-Förderung (Stand 07/2026) [da]
├── comfort.py         Behaglichkeit: PMV/PPD (ISO 7730), Strahlungsasymmetrie, Kaltluftabfall, adaptiv [da]
├── ventilation.py     Lüftung: DIN 1946-6, Feuchte, CO₂, WRG, Ventilatorstrom          [da]
├── dhw.py             Trinkwarmwasser: Zapfungen, Speicher, Zirkulation, Hygiene (W 551) [da]
└── hvac/              emitters, heating_curve, hydraulics (Pumpen, Mischer, Weiche), heat_pump, examples [da]
data/ im Paket: materials.csv, buildings/*.yaml (Beispielhäuser)
```

## 5. Notebooks (Plan)

| Nr. | Name | Inhalt | Meilenstein |
|---|---|---|---|
| 000 | Ihr Haus in zehn Minuten | Einstieg für Bauherren: Heizlast, Verluste je Bauteil, Ersparnis je Maßnahme, Wegweiser | ✔ |
| 001 | Mein Haus erfassen | Eigenes Haus aus Baujahr, Grundriss und Pauschalwerten; verfeinern, gegen den Verbrauch prüfen (Prebound), als YAML speichern | ✔ |
| 100 | Schichtaufbau und U-Wert | Privat-Ubakus: U-Wert, Temperatur, Sparren | M1 ✔ |
| 110 | Tauwasser und Glaser-Verfahren | Diffusion, Glaser, Innendämmung, Grenzen | M1 ✔ |
| 111 | Feuchte über die Jahre | Sorption, Kapillarität, Saugversuch, Innendämmung im Vergleich | ✔ |
| 120 | Speichern und Dämpfen | Phasenverschiebung, Amplitudendämpfung, Dachgeschoss | M2 ✔ |
| 121 | Vom Schichtaufbau zum RC-Glied | Modellreduktion, Vergleich mit FD | M2 ✔ |
| 130 | Fenster | U_w, g-Wert, Austausch alt gegen neu | M2 ✔ |
| 200 | Wärmeleitung in 2D | FEM erklärt, Sparrenfeld (Wärme und Feuchte), Außenecke | M3 ✔ |
| 201 | Wärmebrücken-Details | Ecke, Deckenauflager, Balkon, Fensterlaibung: ψ, f_Rsi, ΔU_WB | M3 ✔ |
| 300 | Heizlast nach DIN EN 12831-1 | raumweise Heizlast, Sanierungsschritte, Wärmepumpe | M4 ✔ |
| 301 | Unsicherheit der Heizlast | Monte-Carlo über unsichere Eingaben, Rangkorrelation, Wert von Messungen | ✔ |
| 310 | Gebäude als RC-Netzwerk | Aufbau, Probe gegen Heizlast, Heizungsausfall, Jahressimulation, Dauerlinie | M5 ✔ |
| 311 | Sommerlicher Wärmeschutz | Übertemperaturgradstunden (DIN 4108-2), Sonnenschutz, Nachtlüftung, Speichermasse | M5 ✔ |
| 320 | Luftdichtheit | Blower Door, GModG § 26, Kamineffekt, Infiltration, WRG, Tauwasser durch Fugen | Review ✔ |
| 330 | Energiesignatur aus dem Verbrauch | Zählerstände, Heizlast aus dem Verbrauch, Witterungsbereinigung, Prebound-Effekt | Review ✔ |
| 331 | Hausmodell aus Messdaten | 2R2C-Grey-Box aus stündlichen Daten, Vorhersage, Aufheizen, Auskühlen, nötige Messdauer | ✔ |
| 340 | Thermische Behaglichkeit | operative Temperatur, PMV/PPD, kaltes Fenster (Asymmetrie, Kaltluftabfall), Feuchte, adaptives Modell | Review ✔ |
| 400 | Heizkreis und Heizkurve | Heizkörperkennlinie, Spreizung, Heizkurve, Heizkörper-Check, Mischer | M6 ✔ |
| 401 | Hydraulik und Pumpen | Druckverlust, Pumpenregelung, Abgleich, Weiche, Bestandsanlage mit Einrohr-Hahnblock | M6 ✔ |
| 410 | Wärmepumpe im Bestand | COP, Bivalenzpunkt, JAZ aus der Simulation, Kosten | M6 ✔ |
| 420 | Lüftung und Wärmerückgewinnung | DIN 1946-6, Feuchte, CO₂, Infiltration, WRG mit Wärmepumpe, Enthalpietauscher, Badlüfter | Review ✔ |
| 430 | Trinkwarmwasser | Bedarf, Speicher- und Zirkulationsverluste, Legionellen, Wärmepumpe | Review ✔ |
| 500 | Klimadaten | DWD-TRY, Sonnenstand, Strahlung, Gradtagzahl | M2 ✔ |
| 600 | Sanierungsfahrplan | Maßnahmen, Reihenfolge, Energie, CO₂, Kosten, Effizienzklasse, Anlagenschema | M7 ✔ |
| 610 | Wirtschaftlichkeit und Förderung | Ohnehin-Kosten, Annuität, Kapitalwert, BEG EM, KfW 458, Wärmepumpe gegen Gas | Review ✔ |

## 6. Roadmap

1. **M1 Bauteil stationär** (dieser PR): Paket, Materialdatenbank, U-Wert nach
   DIN EN ISO 6946 inkl. inhomogener Schichten, Glaser nach DIN 4108-3:2018,
   Schimmelkriterium, Notebooks 100 und 110, Buchgerüst mit Kapitel 1.
2. **M2 Zeit und Klima:** instationäre 1D-Wärmeleitung, Admittanz und
   RC-Reduktion, Fenster, Klimadaten (DWD Open Data, TRY), Buchkapitel 2 und 3.
3. **M3 Wärmebrücken:** 2D-FEM mit ψ und f_Rsi, Detailbibliothek, Kapitel 4.
   Erster Fall ist das Sparrenfeld (Sparren mit Gefach, wie im Schnittbild von
   `plotting.plot_assembly`): 2D-Temperaturfeld, dann das 2D-Dampfdruck- und
   Feuchtefeld mit demselben Netz (Diffusion als zweite Laplace-Gleichung mit
   δ = δ₀/μ). Das ersetzt die getrennten 1D-Abschnitte und zeigt den
   Wärmebrückeneffekt des Sparrens auf U-Wert und Feuchte, wie es Ubakus in 2D tut.
4. **M4 Gebäudebeschreibung und Heizlast:** YAML-Schema, Beispiel-Einfamilienhaus,
   DIN EN 12831-1 raumweise, Kapitel 5 und 6.
5. **M5 Dynamische Gebäudesimulation:** RC-Netzwerk aus der Gebäudebeschreibung
   (Luftknoten und innere Masse je Raum, 3R2C-Glieder für Bauteile mit Schichtaufbau,
   Sonnenlufttemperatur, Erdreich nach ISO 13370), implizites Euler-Verfahren mit
   idealer Heizung/Kühlung über die Einflussmatrix, Nachtlüftung je Raum
   (Woodbury-Update), Sonnenschutz. Stationär reproduziert das Netzwerk die
   Heizlastrechnung raumweise (Test). Notebooks 310 (Gebäude als RC-Netzwerk) und
   311 (Sommerlicher Wärmeschutz); Kapitel 7 und 8 im Buch folgen. Ein 5R1C-Grobmodell
   nach ISO 13790 bleibt als Option für später.
6. **M6 Anlagentechnik:** Heizkörper nach DIN EN 442, Heizkurve, Hydraulik-Netz
   (Newton für Volumenströme und Drücke, Pumpen mit Δp-c, Δp-v, fester Drehzahl
   oder festem Volumenstrom, Dreiwegemischer mit idealer Regelung, hydraulische Weiche),
   Beispielanlage eines Lesers (Weiche, drei Etagenkreise, Einrohr-Hahnblock),
   Wärmepumpe mit Gütegrad-Modell und JAZ aus der Simulation von M5. Notebooks 400
   (Heizkreis und Heizkurve), 401 (Hydraulik und Pumpen), 410 (Wärmepumpe im Bestand).
   Offen: Pufferspeicher, Warmwasser, dynamische Kopplung von Anlage und Gebäude;
   Buchkapitel 9 bis 12.
7. **M7 Sanierungsplanung:** `renovation.py` bewertet jeden Zustand des Hauses
   (Heizlast, Heizwärmebedarf aus der Simulation, Vorlauf im kritischen Raum,
   Kessel oder Wärmepumpe mit Warmwasser, End- und Primärenergie, CO₂ nach
   GEG/GModG Anlagen 4 und 9, Effizienzklasse nach Anlage 10, Energiekosten) und
   vergleicht alle Reihenfolgen über einen Zeithorizont. Notebook 600
   (Sanierungsfahrplan). Offen: Förderung, CO₂-Preis, Instandhaltung; Buchkapitel 13 und 14.

## 7. Grenzen (bewusst)

- Glaser ist ein Diffusions-Screening; kapillare Feuchte und Sorption brauchen
  eine instationäre hygrothermische Simulation (DIN EN 15026). Ein vereinfachtes
  Modell ist möglich, ersetzt aber kein WUFI/Delphin.
- Materialwerte sind typische Bemessungswerte; für Nachweise gelten die Werte
  aus Leistungserklärung oder Zulassung.
- Die Heizlast ist ein Lern- und Plausibilitätsmodell; verbindliche Nachweise
  bleiben Fachplanung.

## 8. Quellen, die eingearbeitet werden sollen

- DWD Open Data (Klimadaten, TRY) für `climate.py`
- Ubakus als Referenz zur Validierung von U-Wert, Glaser und 2D-Details
- Vorlesung Gebäudeautomation (j3l7h.de) für Regelung und Anlagentechnik
- building-physics.net, Skript „Grundlagen der Bauphysik“ und
  physik-konferenzen.de/bauphysik als Lektüre und Querprüfung für das Büchlein
- Normen: DIN EN ISO 6946, 10211, 13786, 13788, 13790/52016-1, 13370,
  DIN 4108-2/-3/-4, DIN EN ISO 10456, DIN EN 12831-1, DIN EN 15026
