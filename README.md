# homesweethome

[![tests](https://github.com/aeberspaecher/homesweethome/actions/workflows/tests.yml/badge.svg)](https://github.com/aeberspaecher/homesweethome/actions/workflows/tests.yml)
[![docs](https://github.com/aeberspaecher/homesweethome/actions/workflows/docs.yml/badge.svg)](https://aeberspaecher.github.io/homesweethome/)

<!-- docs:about-start -->
**Bauphysik und Gebäudesimulation in Python: U-Werte, Tauwasser, Wärmebrücken,
Heizlast, thermische Gebäudemodelle, Anlagentechnik und Sanierungsplanung, mit erklärenden Notebooks und einem
Begleitbüchlein.**
<!-- docs:about-end -->

**Ohne Installation ausprobieren:** Das **[Hauslabor](https://aeberspaecher.github.io/homesweethome/hauslabor/)** rechnet
im Browser ein Beispielhaus oder das eigene durch: Dämmung, Lüftung, Heizkörper, Wärmepumpe, Kosten und Förderung.

Das Repository hat vier Teile:

| Teil | Ordner | Inhalt |
|---|---|---|
| Bibliothek | `homesweethome/` | Materialdatenbank, Schichtaufbau und U-Wert (DIN EN ISO 6946), Glaser-Verfahren (DIN 4108-3), Schimmelkriterium (DIN 4108-2), dynamische Kennwerte (DIN EN ISO 13786), RC-Netzwerke, Fenster (DIN EN ISO 10077-1), 2D-FEM für Wärmebrücken (DIN EN ISO 10211), Heizlast (DIN EN 12831-1), dynamische Gebäudesimulation als RC-Netzwerk, Klimadaten, Anlagentechnik (Heizkörper, Hydraulik, Wärmepumpe), Sanierungsplanung |
| Hauslabor | `docs/_extra/hauslabor/` | die Bibliothek als Werkzeug im Browser, für Bauherren ohne Programmierkenntnisse ([Hilfe](https://aeberspaecher.github.io/homesweethome/hauslabor/hilfe.html)) |
| Notebooks | `notebooks/` | erklären die Physik und sind zugleich Werkzeuge für Bauherren („Privat-Ubakus“) |
| Büchlein | `book/` | *Ein Rundgang durch die Bauphysik*, LaTeX, im Stil des Optik-Buchs ([PDF](book/bauphysik.pdf)) |

**[Dokumentation](https://aeberspaecher.github.io/homesweethome/)** ·
**[Notebooks](https://aeberspaecher.github.io/homesweethome/examples.html)** ·
**[Das eigene Haus beschreiben: die Gebäudedatei](https://aeberspaecher.github.io/homesweethome/gebaeudedatei.html)** · **[Aufbau der Bibliothek](docs/architektur.md)**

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

<!-- toc:start -->
| Nr. | Name |
|---|---|
| 000 | [Ihr Haus in zehn Minuten](notebooks/000_ihr_haus_in_zehn_minuten.ipynb) |
| 001 | [Mein Haus erfassen](notebooks/001_mein_haus_erfassen.ipynb) |
| 002 | [Faustregeln nachgerechnet](notebooks/002_faustregeln.ipynb) |
| 100 | [Schichtaufbau und U-Wert](notebooks/100_schichtaufbau_u_wert.ipynb) |
| 101 | [U-Wert messen](notebooks/101_u_wert_messen.ipynb) |
| 110 | [Tauwasser und Glaser-Verfahren](notebooks/110_tauwasser_glaser.ipynb) |
| 111 | [Feuchte über die Jahre](notebooks/111_feuchte_ueber_die_jahre.ipynb) |
| 112 | [Schimmel: Ursachen finden](notebooks/112_schimmel_ursachen_finden.ipynb) |
| 113 | [Wäsche trocknen im Zimmer](notebooks/113_waesche_trocknen.ipynb) |
| 114 | [Holzdach über die Jahre](notebooks/114_holzdach_ueber_die_jahre.ipynb) |
| 120 | [Speichern und Dämpfen](notebooks/120_speichern_und_daempfen.ipynb) |
| 121 | [Vom Schichtaufbau zum RC-Glied](notebooks/121_schichtaufbau_zum_rc_glied.ipynb) |
| 130 | [Fenster](notebooks/130_fenster.ipynb) |
| 200 | [Wärmeleitung in 2D](notebooks/200_waermeleitung_2d.ipynb) |
| 201 | [Wärmebrücken-Details](notebooks/201_waermebruecken_details.ipynb) |
| 202 | [Wärmebild lesen](notebooks/202_waermebild_lesen.ipynb) |
| 300 | [Heizlast nach DIN EN 12831-1](notebooks/300_heizlast.ipynb) |
| 301 | [Unsicherheit der Heizlast](notebooks/301_unsicherheit_der_heizlast.ipynb) |
| 302 | [Altbau mit ausgebautem Dach](notebooks/302_altbau_mit_dachgeschoss.ipynb) |
| 303 | [Übungshaus 1995 mit Anbau](notebooks/303_uebungshaus_1995.ipynb) |
| 304 | [Stadthaus 1905 mit geschützter Fassade](notebooks/304_stadthaus_1905.ipynb) |
| 305 | [Fertighaus 1975 mit Einrohrheizung](notebooks/305_fertighaus_1975.ipynb) |
| 310 | [Gebäude als RC-Netzwerk](notebooks/310_gebaeude_rc_netzwerk.ipynb) |
| 311 | [Sommerlicher Wärmeschutz](notebooks/311_sommerlicher_waermeschutz.ipynb) |
| 320 | [Luftdichtheit](notebooks/320_luftdichtheit.ipynb) |
| 330 | [Energiesignatur aus dem Verbrauch](notebooks/330_energiesignatur.ipynb) |
| 331 | [Hausmodell aus Messdaten](notebooks/331_hausmodell_aus_messdaten.ipynb) |
| 340 | [Thermische Behaglichkeit](notebooks/340_thermische_behaglichkeit.ipynb) |
| 400 | [Heizkreis und Heizkurve](notebooks/400_heizkreis_heizkurve.ipynb) |
| 401 | [Hydraulik und Pumpen](notebooks/401_hydraulik_pumpen.ipynb) |
| 402 | [Heizkörper und Heizkreise im Haus](notebooks/402_heizkoerper_heizkreise.ipynb) |
| 403 | [Nachtabsenkung je Heizkreis](notebooks/403_nachtabsenkung.ipynb) |
| 404 | [Strahlung und Konvektion der Heizflächen](notebooks/404_strahlung_konvektion.ipynb) |
| 405 | [Fußbodenaufbau, Vorlauf und Trägheit](notebooks/405_fussbodenaufbau.ipynb) |
| 406 | [Wand- und Deckenheizung](notebooks/406_wand_deckenheizung.ipynb) |
| 410 | [Wärmepumpe im Bestand](notebooks/410_waermepumpe_im_bestand.ipynb) |
| 411 | [Wärmepumpe und PV](notebooks/411_waermepumpe_und_pv.ipynb) |
| 412 | [Wärmepumpe und hydraulischer Abgleich](notebooks/412_waermepumpe_abgleich.ipynb) |
| 413 | [Wärmepumpe mit wenig Aufwand](notebooks/413_waermepumpe_wenig_aufwand.ipynb) |
| 414 | [Wärmepumpen im Vergleich](notebooks/414_waermepumpen_vergleich.ipynb) |
| 415 | [Speicher und Takten](notebooks/415_speicher_und_takten.ipynb) |
| 420 | [Lüftung und Wärmerückgewinnung](notebooks/420_lueftung_waermerueckgewinnung.ipynb) |
| 421 | [Lüftung Raum für Raum](notebooks/421_lueftung_raum_fuer_raum.ipynb) |
| 422 | [Lüftungskonzept nach DIN 1946-6](notebooks/422_lueftungskonzept.ipynb) |
| 430 | [Trinkwarmwasser](notebooks/430_trinkwarmwasser.ipynb) |
| 440 | [Heizungen im Vergleich](notebooks/440_heizungen_im_vergleich.ipynb) |
| 500 | [Klimadaten](notebooks/500_klimadaten.ipynb) |
| 600 | [Sanierungsfahrplan](notebooks/600_sanierungsfahrplan.ipynb) |
| 610 | [Wirtschaftlichkeit und Förderung](notebooks/610_wirtschaftlichkeit_foerderung.ipynb) |
| 611 | [Graue Energie](notebooks/611_graue_energie.ipynb) |
| 620 | [Dach sanieren](notebooks/620_dach_sanieren.ipynb) |
| 621 | [Keller und Sockel](notebooks/621_keller_und_sockel.ipynb) |
| 622 | [Fachwerk und Kerndämmung](notebooks/622_fachwerk_kerndaemmung.ipynb) |
<!-- toc:end -->

## Tests

```bash
python -m pip install -e ".[test]"
python -m pytest
```

## Dokumentation bauen

```bash
python -m pip install -e ".[docs]"
python -m sphinx -b html docs docs/_build/html
```

## Hinweis

Die Rechenverfahren folgen den Normen so weit, dass die Ergebnisse vergleichbar
sind, und benennen ihre Vereinfachungen. Die Materialwerte sind typische
Bemessungswerte. Für Nachweise gegenüber Behörden oder Fördergebern gelten die
Normen selbst, die Werte der verbauten Produkte und eine Fachplanung.

Lizenz: BSD-3-Clause.
