# Notebooks

Die Notebooks erklären die Physik und die Modellierung und sind zugleich
Werkzeuge: Jedes endet mit einer Vorlage für den eigenen Aufbau. Sie sind
hier mit ihren gespeicherten Ausgaben zu sehen; zum Selbstrechnen siehe
{doc}`install`.

Die Nummern folgen der Lesereihenfolge: Die Hunderterstelle ist der Teil
des Büchleins, die Zehnerstelle das Thema, die letzte Ziffer die Position.

## 0xx Einstieg

Ein Rundgang für Bauherren ohne Vorkenntnisse: Heizlast, Wärmeverluste und was jede Maßnahme bringt, mit Wegweiser zu den übrigen Notebooks.

### Ihr Haus in zehn Minuten

Das Beispielhaus von 1965: Heizlast je Raum, Verluste je Bauteil, Ersparnis je Maßnahme.

- {doc}`000 Ihr Haus in zehn Minuten <notebooks/000_ihr_haus_in_zehn_minuten>`

### Mein Haus erfassen

Das eigene Haus aus Baujahr, Grundriss und Pauschalwerten der Bekanntmachung 2020, verfeinert und gegen den Verbrauch geprüft.

- {doc}`001 Mein Haus erfassen <notebooks/001_mein_haus_erfassen>`

### Faustregeln nachgerechnet

Watt im Haus und einundzwanzig Faustregeln, jede mit Formel und Gültigkeitsgrenze, am Beispielhaus nachgerechnet.

- {doc}`002 Faustregeln nachgerechnet <notebooks/002_faustregeln>`

```{toctree}
:hidden:
:caption: 0xx Einstieg

notebooks/000_ihr_haus_in_zehn_minuten
notebooks/001_mein_haus_erfassen
notebooks/002_faustregeln
```

## 1xx Bauteile: Wärme und Feuchte in einer Dimension

Schichtaufbauten von Wand, Dach und Decke: U-Wert, Temperaturverlauf, Schimmelkriterium, Tauwasser.

### Wärmedurchgang

U-Wert nach DIN EN ISO 6946, inhomogene Schichten, Temperaturfaktor, U-Wert messen nach ISO 9869-1.

- {doc}`100 Schichtaufbau und U-Wert <notebooks/100_schichtaufbau_u_wert>`
- {doc}`101 U-Wert messen <notebooks/101_u_wert_messen>`

### Feuchte

Feuchte Luft, Dampfdiffusion, das Glaser-Verfahren nach DIN 4108-3 und die hygrothermische Simulation nach DIN EN 15026. Schimmel im Haus: Ursachen finden mit Temperaturfaktor, Lüftung und Möbelstellung. Wäsche im Zimmer trocknen: zu, gelüftet oder mit Luftentfeuchter. Holzdächer, die außen dicht sind, über mehrere Jahre gerechnet.

- {doc}`110 Tauwasser und Glaser-Verfahren <notebooks/110_tauwasser_glaser>`
- {doc}`111 Feuchte über die Jahre <notebooks/111_feuchte_ueber_die_jahre>`
- {doc}`112 Schimmel: Ursachen finden <notebooks/112_schimmel_ursachen_finden>`
- {doc}`113 Wäsche trocknen im Zimmer <notebooks/113_waesche_trocknen>`
- {doc}`114 Holzdach über die Jahre <notebooks/114_holzdach_ueber_die_jahre>`

### Instationäre Wärmeleitung

Eindringtiefe, Dämpfung, Phasenverschiebung, wirksame Wärmekapazität (DIN EN ISO 13786) und die Reduktion auf RC-Glieder.

- {doc}`120 Speichern und Dämpfen <notebooks/120_speichern_und_daempfen>`
- {doc}`121 Vom Schichtaufbau zum RC-Glied <notebooks/121_schichtaufbau_zum_rc_glied>`

### Fenster

U_w nach DIN EN ISO 10077-1, Oberflächentemperatur, solare Gewinne und Verschattung.

- {doc}`130 Fenster <notebooks/130_fenster>`

```{toctree}
:hidden:
:caption: 1xx Bauteile: Wärme und Feuchte in einer Dimension

notebooks/100_schichtaufbau_u_wert
notebooks/101_u_wert_messen
notebooks/110_tauwasser_glaser
notebooks/111_feuchte_ueber_die_jahre
notebooks/112_schimmel_ursachen_finden
notebooks/113_waesche_trocknen
notebooks/114_holzdach_ueber_die_jahre
notebooks/120_speichern_und_daempfen
notebooks/121_schichtaufbau_zum_rc_glied
notebooks/130_fenster
```

## 2xx Wärmebrücken: Felder in zwei Dimensionen

Wärmeleitung und Diffusion im Querschnitt mit finiten Elementen: Sparrenfeld, Ecken, Anschlüsse.

### Wärmebrücken

2D-FEM, U-Wert inhomogener Bauteile, ψ-Wert und Temperaturfaktor f_Rsi (DIN EN ISO 10211, DIN 4108-2). Wärmebilder richtig lesen: Emissionsgrad, Wetter und was eine kalte Stelle bedeutet.

- {doc}`200 Wärmeleitung in 2D <notebooks/200_waermeleitung_2d>`
- {doc}`201 Wärmebrücken-Details <notebooks/201_waermebruecken_details>`
- {doc}`202 Wärmebild lesen <notebooks/202_waermebild_lesen>`

```{toctree}
:hidden:
:caption: 2xx Wärmebrücken: Felder in zwei Dimensionen

notebooks/200_waermeleitung_2d
notebooks/201_waermebruecken_details
notebooks/202_waermebild_lesen
```

## 3xx Räume und Gebäude

Vom Bauteil zum Haus: Gebäudebeschreibung, Heizlast, Energiebilanz und dynamische Simulation.

### Heizlast

Raumweise Heizlast nach dem Verfahren der DIN EN 12831-1, Sanierungsschritte, Wärmepumpe.

- {doc}`300 Heizlast nach DIN EN 12831-1 <notebooks/300_heizlast>`
- {doc}`301 Unsicherheit der Heizlast <notebooks/301_unsicherheit_der_heizlast>`
- {doc}`302 Altbau mit ausgebautem Dach <notebooks/302_altbau_mit_dachgeschoss>`
- {doc}`303 Übungshaus 1995 mit Anbau <notebooks/303_uebungshaus_1995>`
- {doc}`304 Stadthaus 1905 mit geschützter Fassade <notebooks/304_stadthaus_1905>`
- {doc}`305 Fertighaus 1975 mit Einrohrheizung <notebooks/305_fertighaus_1975>`

### Dynamische Simulation

Das Haus als RC-Netzwerk: Jahressimulation, Heizwärmebedarf, Heizungsausfall und sommerlicher Wärmeschutz nach DIN 4108-2.

- {doc}`310 Gebäude als RC-Netzwerk <notebooks/310_gebaeude_rc_netzwerk>`
- {doc}`311 Sommerlicher Wärmeschutz <notebooks/311_sommerlicher_waermeschutz>`

### Luftdichtheit

Blower-Door-Test nach DIN EN ISO 9972, Grenzwerte des GModG, Kamineffekt und Wind, Infiltration, Wärmerückgewinnung und Tauwasser durch Fugen.

- {doc}`320 Luftdichtheit <notebooks/320_luftdichtheit>`

### Messdaten

Energiesignatur aus Zählerständen: Heizlast aus dem Verbrauch, Witterungsbereinigung, Prebound-Effekt.

- {doc}`330 Energiesignatur aus dem Verbrauch <notebooks/330_energiesignatur>`
- {doc}`331 Hausmodell aus Messdaten <notebooks/331_hausmodell_aus_messdaten>`

### Behaglichkeit

PMV und PPD nach DIN EN ISO 7730, Strahlungsasymmetrie und Kaltluftabfall am Fenster, adaptives Modell der DIN EN 16798-1 für den Sommer.

- {doc}`340 Thermische Behaglichkeit <notebooks/340_thermische_behaglichkeit>`

```{toctree}
:hidden:
:caption: 3xx Räume und Gebäude

notebooks/300_heizlast
notebooks/301_unsicherheit_der_heizlast
notebooks/302_altbau_mit_dachgeschoss
notebooks/303_uebungshaus_1995
notebooks/304_stadthaus_1905
notebooks/305_fertighaus_1975
notebooks/310_gebaeude_rc_netzwerk
notebooks/311_sommerlicher_waermeschutz
notebooks/320_luftdichtheit
notebooks/330_energiesignatur
notebooks/331_hausmodell_aus_messdaten
notebooks/340_thermische_behaglichkeit
```

## 4xx Anlagentechnik

Wie die Wärme in die Räume kommt: Heizkörper, Heizkurve, Hydraulik, Pumpen und Wärmepumpe.

### Heizkreis und Hydraulik

Heizkörperkennlinie (DIN EN 442), Heizkurve, Druckverlust, Pumpenregelung, hydraulischer Abgleich, hydraulische Weiche am Beispiel einer Bestandsanlage; Heizkörpertypen, Heizkreise und Voreinstellwerte für ein ganzes Haus; Nachtabsenkung je Heizkreis mit Kosten; Strahlung und Konvektion von Heizkörpern und Fußbodenheizung.

- {doc}`400 Heizkreis und Heizkurve <notebooks/400_heizkreis_heizkurve>`
- {doc}`401 Hydraulik und Pumpen <notebooks/401_hydraulik_pumpen>`
- {doc}`402 Heizkörper und Heizkreise im Haus <notebooks/402_heizkoerper_heizkreise>`
- {doc}`403 Nachtabsenkung je Heizkreis <notebooks/403_nachtabsenkung>`
- {doc}`404 Strahlung und Konvektion der Heizflächen <notebooks/404_strahlung_konvektion>`
- {doc}`405 Fußbodenaufbau, Vorlauf und Trägheit <notebooks/405_fussbodenaufbau>`
- {doc}`406 Wand- und Deckenheizung <notebooks/406_wand_deckenheizung>`

### Wärmepumpe

Leistungszahl, Bivalenzpunkt und Jahresarbeitszahl im Bestand, mit der Gebäudesimulation; mit Photovoltaik: Eigenverbrauch, Speicher, Zähler; mit abgeglichenen Heizkreisen: Volumenstrom, Pumpe und das Geschoss des Innengeräts; der kleinste Umbau, der für ein Haus im Bestand reicht; Geräte von acht Herstellern im selben Haus und das eigene als YAML-Datei; Pufferspeicher für Heizwasser gegen das Takten und Warmwasserspeicher für Trinkwasser.

- {doc}`410 Wärmepumpe im Bestand <notebooks/410_waermepumpe_im_bestand>`
- {doc}`411 Wärmepumpe und PV <notebooks/411_waermepumpe_und_pv>`
- {doc}`412 Wärmepumpe und hydraulischer Abgleich <notebooks/412_waermepumpe_abgleich>`
- {doc}`413 Wärmepumpe mit wenig Aufwand <notebooks/413_waermepumpe_wenig_aufwand>`
- {doc}`414 Wärmepumpen im Vergleich <notebooks/414_waermepumpen_vergleich>`
- {doc}`415 Speicher und Takten <notebooks/415_speicher_und_takten>`

### Lüftung

Luftmengen nach DIN 1946-6, Feuchte und CO₂, Infiltration gegen Feuchteschutz, Abluft und Wärmerückgewinnung, trockene Winterluft, Badlüfter. Raum für Raum: CO₂ und Feuchte hinter geschlossenen Türen, Fensterlüften, Abluft, Einzelgeräte und zentrale Anlage im Vergleich. Lüftungskonzept: Reichen die Fugen, und wie viel Luft braucht welches Zimmer?

- {doc}`420 Lüftung und Wärmerückgewinnung <notebooks/420_lueftung_waermerueckgewinnung>`
- {doc}`421 Lüftung Raum für Raum <notebooks/421_lueftung_raum_fuer_raum>`
- {doc}`422 Lüftungskonzept nach DIN 1946-6 <notebooks/422_lueftungskonzept>`

### Trinkwarmwasser

Bedarf aus Zapfungen, Verluste von Speicher und Zirkulation, Legionellen nach DVGW W 551, Warmwasser mit der Wärmepumpe.

- {doc}`430 Trinkwarmwasser <notebooks/430_trinkwarmwasser>`

### Heizungen im Vergleich

Gaskessel, Wärmepumpe, Gas-Hybrid, Pellets und Fernwärme über 20 Jahre: Anschaffung, Förderung, Betrieb und CO₂, mit der Biotreppe des GModG.

- {doc}`440 Heizungen im Vergleich <notebooks/440_heizungen_im_vergleich>`

```{toctree}
:hidden:
:caption: 4xx Anlagentechnik

notebooks/400_heizkreis_heizkurve
notebooks/401_hydraulik_pumpen
notebooks/402_heizkoerper_heizkreise
notebooks/403_nachtabsenkung
notebooks/404_strahlung_konvektion
notebooks/405_fussbodenaufbau
notebooks/406_wand_deckenheizung
notebooks/410_waermepumpe_im_bestand
notebooks/411_waermepumpe_und_pv
notebooks/412_waermepumpe_abgleich
notebooks/413_waermepumpe_wenig_aufwand
notebooks/414_waermepumpen_vergleich
notebooks/415_speicher_und_takten
notebooks/420_lueftung_waermerueckgewinnung
notebooks/421_lueftung_raum_fuer_raum
notebooks/422_lueftungskonzept
notebooks/430_trinkwarmwasser
notebooks/440_heizungen_im_vergleich
```

## 5xx Klima, Daten und Sanierungsplanung

Wetterdaten für die Simulation und die Planung einer Sanierung am ganzen Haus.

### Klimadaten

Testreferenzjahre des DWD, Sonnenstand, Strahlung auf geneigte Flächen, Gradtagzahl.

- {doc}`500 Klimadaten <notebooks/500_klimadaten>`

### Sanierungsplanung

Maßnahmen, Reihenfolge und ihre Wirkung auf Heizlast, Vorlauftemperatur, Energie, CO₂, Kosten und Effizienzklasse.

- {doc}`600 Sanierungsfahrplan <notebooks/600_sanierungsfahrplan>`

### Wirtschaftlichkeit

Ohnehin-Kosten, Annuität, Kosten der eingesparten Kilowattstunde, Kapitalwert, BEG-Förderung und der Vergleich Wärmepumpe gegen Gaskessel. Graue Energie: wann Dämmung ihr CO₂ zurückholt.

- {doc}`610 Wirtschaftlichkeit und Förderung <notebooks/610_wirtschaftlichkeit_foerderung>`
- {doc}`611 Graue Energie <notebooks/611_graue_energie>`

### Bauteile sanieren

Dach und Keller des Siedlungshauses Schritt für Schritt: Aufbauten, Feuchte, Wärmebrücken am Sockel, Ersparnis und Kosten. Dächer, die außen dicht sind. Sichtfachwerk von innen dämmen und zweischaliges Mauerwerk füllen.

- {doc}`620 Dach sanieren <notebooks/620_dach_sanieren>`
- {doc}`621 Keller und Sockel <notebooks/621_keller_und_sockel>`
- {doc}`622 Fachwerk und Kerndämmung <notebooks/622_fachwerk_kerndaemmung>`

```{toctree}
:hidden:
:caption: 5xx Klima, Daten und Sanierungsplanung

notebooks/500_klimadaten
notebooks/600_sanierungsfahrplan
notebooks/610_wirtschaftlichkeit_foerderung
notebooks/611_graue_energie
notebooks/620_dach_sanieren
notebooks/621_keller_und_sockel
notebooks/622_fachwerk_kerndaemmung
```
