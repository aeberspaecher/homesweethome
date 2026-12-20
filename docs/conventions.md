# Konventionen

## Einheiten

SI-Einheiten durchgehend: Meter, Sekunden, Kilogramm, Pascal, Watt. Temperaturen
in °C (`theta`), relative Feuchten als Bruch (0,5 für 50 %). Flächenbezogene
Größen (Widerstände, Kapazitäten, RC-Glieder) gelten je m².

## Geometrie und Vorzeichen

- Schichten werden **von innen nach außen** aufgezählt; die Ortskoordinate x
  beginnt an der inneren Oberfläche.
- Wärmeströme sind positiv von innen nach außen. Ausnahme sind die
  Admittanzen der DIN EN ISO 13786: $Y_{ie}$ ist der Wärmestrom *in den Raum*.
- Komplexe Amplituden schwingen wie $\mathrm e^{+\mathrm i\omega t}$; eine
  Phasenverschiebung ist die Verzögerung des Maximums.

## Normbezug

Die Rechenverfahren folgen den Normen so weit, dass die Ergebnisse vergleichbar
sind. Jeder Modul-Docstring nennt die Norm und ihre Vereinfachungen; die
normativen Konstanten stehen mit Quelle in `homesweethome.constants`.

| Thema | Norm | Modul |
|---|---|---|
| U-Wert, inhomogene Schichten, Luftschichten | DIN EN ISO 6946 | `homesweethome.assembly` |
| Glaser-Verfahren | DIN 4108-3:2018, DIN EN ISO 13788 | `homesweethome.glaser` |
| Schimmelkriterium $f_{Rsi} \ge 0{,}70$ | DIN 4108-2 | `homesweethome.glaser` |
| Dynamische Kennwerte | DIN EN ISO 13786 | `homesweethome.transient` |
| Fenster $U_w$ | DIN EN ISO 10077-1 | `homesweethome.windows` |
| Materialwerte | DIN 4108-4, DIN EN ISO 10456 (typische Werte) | `homesweethome.materials` |

Die Materialwerte und Fenstertabellen sind typische Werte zur Orientierung.
Für Nachweise gelten die Werte der verbauten Produkte.

## Notebooks

Notebooks werden immer mit Nummer **und** Namen genannt, zum Beispiel
Notebook 110 (Tauwasser und Glaser-Verfahren). Die Hunderterstelle ist der Teil
des Büchleins, die Zehnerstelle das Thema, die letzte Ziffer die Position.
