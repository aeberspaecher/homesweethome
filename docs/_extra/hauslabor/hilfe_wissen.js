// Help of the Hauslabor, second part: what the page takes for granted elsewhere. These topics explain the
// building physics, the heating and the money behind the tools, so that nobody has to read a notebook or the
// booklet first. They are plain topics like those of hilfe.js, which adds them to its list; L links to another
// topic, NB to a notebook. A notebook may only be named in a last line of class h-more ("Zum Vertiefen").
// D holds the tables and the building file reference that scripts/make_hauslabor_hilfe.py writes.
(() => {
"use strict";
window.HILFE_WISSEN = ({L, NB, D}) => {
const more = (...nb) => `<p class="h-more">Zum Vertiefen, nicht nötig: ${nb.map(([n, t]) => NB(n, t)).join(", ")}</p>`;
const pic = (file, alt) => `<img class="h-schema" loading="lazy" src="${file}" alt="${alt}">`;
return [
// ---- how to: the own house ------------------------------------------------------------------------------------
{id: "aufnehmen", g: "wie", t: "Haus ausmessen und Unterlagen sammeln", k: "maße außenmaß innenmaß zollstock bauplan grundriss fensterfläche aufmaß baujahr energieausweis vorbereiten", b: `
  <p>Für den ersten Durchgang genügt eine halbe Stunde mit Zollstock und Bauplan. Genauer werden können Sie später, Bauteil für Bauteil.</p>
  <h4>Bereitlegen</h4>
  <ul><li>Baujahr und die Jahre, in denen Fenster, Dach, Fassade oder Heizung erneuert wurden</li>
  <li>Länge und Tiefe des Hauses von außen, Zahl der beheizten Geschosse</li>
  <li>Breite und Höhe der Fenster, je Himmelsrichtung</li>
  <li>die Abrechnungen für Gas, Öl oder Strom aus drei Jahren</li></ul>
  <h4>Richtig messen</h4>
  ${pic("bild_datei_masse.png", "Grundriss mit Außenmaßen und Innenmaßen: Hüllflächen werden außen gemessen, die Raumfläche innen")}
  <ul><li><b>Wände, Dach und Boden:</b> Außenmaße. Die Hülle reicht bis zur Außenkante der Wand.</li>
  <li><b>Höhe:</b> von Fußboden zu Fußboden, also mit Decke.</li>
  <li><b>Fläche des Raums:</b> innen, von Wand zu Wand.</li>
  <li><b>Fenster:</b> die Öffnung in der Wand, mit Rahmen. Diese Fläche wird von der Wand abgezogen.</li></ul>
  <p>Zehn Zentimeter daneben ändern an der Heizlast fast nichts. Ein vergessener Anbau oder ein falscher ${L("w-uwert", "U-Wert")} dagegen viel.</p>
  <p class="h-tip">Danach: ${L("eigenes-haus", "Eigenes Haus anlegen")}. Was in Wand und Decke steckt, verrät ${L("bauteile-erkennen", "Alte Bauteile erkennen")}.</p>
  ${more(["001", "Mein Haus erfassen"])}`},
{id: "bauteile-erkennen", g: "wie", t: "Alte Bauteile erkennen", k: "rundgang wandaufbau mauerwerk ziegel vollziegel hochlochziegel bims schlacke fehlboden lehm heraklith holzwolle schilfrohr asbest eternit bohrstaub klopfen zweischalig balkenkopf", b: `
  <p>Ein Rundgang mit Taschenlampe und Zollstock klärt meist, woraus Wände und Decken sind. Der Schlüssel ist der Name in der ${L("materialien", "Materialliste")}.</p>
  <div class="h-tab" tabindex="0"><table><thead><tr><th>Wo nachsehen</th><th>Was Sie sehen oder hören</th><th>Was es meist ist</th></tr></thead><tbody>
  <tr><td>Außenwand: Kellerwand, Fensterlaibung, Steckdosenloch</td><td>rote Steine ohne Löcher</td><td>Vollziegel, <code>vollziegel</code></td></tr>
  <tr><td>ebenda</td><td>Ziegel mit senkrechten Löchern, ab etwa 1950</td><td>Hochlochziegel, <code>hlz_1400</code></td></tr>
  <tr><td>ebenda</td><td>leichter, grauer, poriger Stein</td><td>Bims, <code>bims_800</code></td></tr>
  <tr><td>Decke: Dielen anheben, Loch für ein Rohr</td><td>graue bis schwarze, porige Körner zwischen den Balken</td><td>Fehlboden mit Schlacke, <code>schlacke</code></td></tr>
  <tr><td>ebenda</td><td>Lehmbrocken mit Stroh oder trockener Sand</td><td><code>strohlehm_1200</code>, <code>sand_schuettung</code></td></tr>
  <tr><td>Dachschräge: klopfen, ein Dübelloch</td><td>klingt hohl, graue Späne mit Zement</td><td>Holzwolleplatte, <code>holzwolle_hwl</code></td></tr>
  <tr><td>ebenda</td><td>Putz auf Schilfhalmen</td><td>Schilfrohrmatte, <code>schilfrohr</code></td></tr>
  <tr><td>Dachboden</td><td>gelbe oder graue Matte, die staubt</td><td>alte Mineralwolle oder <code>schlackenwolle</code></td></tr>
  <tr><td>Fassade, Dach, Balkon</td><td>graue, faserige Platten, glatt oder gewellt</td><td>Faserzement, <code>faserzement</code></td></tr></tbody></table></div>
  <p><b>Wie dick ist die Wand?</b> An einem offenen Fenster von innen nach außen messen. Klopft es innen und außen verschieden und ist die Wand dicker als 30 cm, kann sie zwei Schalen mit Luft dazwischen haben. Ein kleines Bohrloch klärt das.</p>
  <h4>Vorsicht</h4>
  <ul><li><b>Asbest:</b> Faserzement von vor 1993 enthält ihn meist. Nicht bohren, schleifen oder brechen, das ist Sache eines Fachbetriebs.</li>
  <li><b>Mineralwolle von vor 1996:</b> nur mit Maske und Handschuhen anfassen.</li>
  <li><b>Balken in der Außenwand:</b> weiche Enden, kleine runde Löcher oder Bohrmehl vor dem Dämmen ansehen lassen.</li></ul>
  <p>Bleibt ein Bauteil unklar, rechnen Sie mit dem ungünstigeren Stoff oder mit dem ${L("uwerte-baujahr", "U-Wert nach Baujahr")}. Ist es feucht, stimmt kein Tabellenwert. Dann zuerst die Ursache beheben.</p>
  ${more([302, "Altbau mit ausgebautem Dach"])}`},
{id: "werte-finden", g: "wie", t: "Wo steht welcher Wert?", k: "datenblatt rechnung typenschild energielabel gasrechnung arbeitspreis brennwert volumenstrom restförderhöhe schallleistung norm-außentemperatur postleitzahl blower door quelle angaben", b: `
  <p>Was Sie nicht finden, lassen Sie leer oder beim Vorschlag. Diese Werte lohnen die Suche:</p>
  <div class="h-tab" tabindex="0"><table><thead><tr><th>Wert</th><th>Wo er steht</th><th>Üblich, wenn er fehlt</th></tr></thead><tbody>
  <tr><td>Gaspreis, Strompreis</td><td>Abrechnung, „Arbeitspreis“ in ct/kWh, mit Mehrwertsteuer. Der Grundpreis zählt nicht mit.</td><td>Gas 12 ct, Strom 32 ct, Wärmepumpenstrom 27 ct</td></tr>
  <tr><td>Verbrauch</td><td>Abrechnung in kWh. Steht dort nur m³ Gas: mal etwa 10.</td><td>mitteln Sie drei Jahre</td></tr>
  <tr><td>Norm-Außentemperatur</td><td>Karte des Bundesverbands Wärmepumpe nach Postleitzahl, oder alte Heizlastrechnung</td><td>−10 bis −14 °C, am Niederrhein −6, in den Bergen bis −18 °C</td></tr>
  <tr><td>Luftdichtheit n<sub>50</sub></td><td>Protokoll des Blower-Door-Tests</td><td>Altbau 4 bis 10, saniert 1 bis 3, Neubau unter 1,5</td></tr>
  <tr><td>U-Wert der Fenster</td><td>eingeprägt im Rand zwischen den Scheiben (U<sub>g</sub> des Glases), Rechnung (U<sub>w</sub>, ganzes Fenster)</td><td>${L("uwerte-baujahr", "nach Baujahr")}</td></tr>
  <tr><td>Normleistung eines Heizkörpers</td><td>Typ, Höhe und Länge messen; Tabelle des Herstellers bei 75/65/20 °C</td><td>schlägt das Formular vor</td></tr>
  <tr><td>Rohr innen</td><td>Umfang außen mit einem Faden messen, durch 3,14 teilen, zweimal die Wandstärke abziehen (Kupfer 1 mm, Stahl 2,5 mm)</td><td>Kupfer 15 × 1 hat innen 13 mm</td></tr>
  <tr><td>Restförderhöhe, Mindestvolumenstrom</td><td>Datenblatt der Wärmepumpe oder Therme, Abschnitt Hydraulik</td><td>Feld leer lassen</td></tr>
  <tr><td>Schallleistung nachts</td><td>Datenblatt, „Schallleistungspegel L<sub>WA</sub>“, Nachtbetrieb. Nicht der Schalldruck in 3 m.</td><td>50 bis 58 dB(A)</td></tr>
  <tr><td>Speicherverlust</td><td>Energielabel (Klasse) oder Datenblatt, „Warmhalteverlust“</td><td>Klasse C</td></tr></tbody></table></div>
  <p>Zur Größe von Räumen und Bauteilen: ${L("aufnehmen", "Haus ausmessen")}. Zum Typ eines Heizkörpers: ${L("w-heizkoerper", "Heizkörper verstehen")}.</p>`},
{id: "schimmel-finden", g: "wie", t: "Schimmel: die Ursache finden", k: "schwarze flecken ecke schrank laibung sockel salz feuchte wand bad schlafzimmer entfernen alkohol hygrometer infrarot", b: `
  <p>Schimmel wächst, wo eine Oberfläche tagelang etwa 80 % Feuchte hat. Schuld ist also entweder eine zu kalte Stelle oder zu feuchte Luft, oft beides. Wo er sitzt, verrät meist die Ursache:</p>
  <div class="h-tab" tabindex="0"><table><thead><tr><th>Wo er sitzt</th><th>Ursache</th><th>Was hilft</th></tr></thead><tbody>
  <tr><td>in Außenecken, an Decke oder Boden</td><td>${L("w-bruecken", "Wärmebrücke")} und feuchte Luft</td><td>lüften, heizen, Möbel abrücken; dauerhaft die Fassade dämmen</td></tr>
  <tr><td>hinter Schrank oder Bett an der Außenwand</td><td>Möbel halten die Wärme fern</td><td>5 bis 10 cm Abstand; Einbauschränke an Innenwände</td></tr>
  <tr><td>an der Fensterlaibung, nach neuen Fenstern</td><td>Fenster dichter und wärmer als die Laibung</td><td>mehr ${L("w-luft", "lüften")}, Laibung dämmen</td></tr>
  <tr><td>nur im Bad oder Schlafzimmer</td><td>viel Wasserdampf, kalter Raum</td><td>Badlüfter, nicht unter 16 °C, Tür zu wärmeren Räumen schließen</td></tr>
  <tr><td>ganze Wand auf der Wetterseite</td><td>Regen, kaputter Putz oder Fugen</td><td>Fassade instand setzen</td></tr>
  <tr><td>am Sockel bis 1 m Höhe, mit Salzrand</td><td>aufsteigende Feuchte</td><td>Abdichtung durch Fachbetrieb, nicht wegheizen</td></tr>
  <tr><td>fleckig an der Decke unter dem Dach</td><td>warme Luft strömt durch Lücken ins Dach</td><td>luftdichte Ebene reparieren</td></tr>
  <tr><td>überall im ersten Winter nach dem Umbau</td><td>Wasser aus Putz und Estrich</td><td>ein Jahr lang kräftig lüften und heizen</td></tr></tbody></table></div>
  <h4>Selbst prüfen</h4>
  <ol><li>An einem kalten Morgen Temperatur und Feuchte im Raum ablesen, das Hygrometer eine Stunde vorher hinlegen.</li>
  <li>Die Oberfläche an der kältesten Stelle mit einem Infrarot-Thermometer messen.</li>
  <li>Mit dem Bild vergleichen: Liegt Ihr Punkt im farbigen Bereich, ist es dort zu feucht.</li></ol>
  ${pic("bild_schimmel.svg", "Diagramm: Raumfeuchte bei 20 °C, ab der an einer Oberfläche Schimmel möglich ist. Bei 12,6 °C sind es 50 Prozent")}
  <p>Bis etwa einen halben Quadratmeter dürfen Bewohner selbst entfernen: Handschuhe, FFP2-Maske, 70-prozentiger Alkohol, nicht trocken abbürsten. Mehr davon, nasse Dämmung oder kranke Bewohner sind Sache eines Fachbetriebs. Ohne die Ursache zu beheben, kommt er wieder.</p>
  <p class="h-tip">Rechnen: ${L("mould", "Schimmel an Ecken")} und ${L("air", "Lüftungskonzept")}.</p>
  ${more([112, "Schimmel: Ursachen finden"])}`},
// ---- heat ---------------------------------------------------------------------------------------------------------
{id: "w-energie", g: "wissen", t: "Kilowatt, Kilowattstunde und Kelvin", k: "einheit kw kwh mwh leistung energie grad unterschied grundlagen heizwert brennwert", b: `
  <ul><li><b>Kilowatt (kW)</b> ist Leistung: wie viel Wärme in diesem Moment fließt. Ein Wasserkocher hat 2 kW, ein Heizkörper 0,5 bis 2 kW.</li>
  <li><b>Kilowattstunde (kWh)</b> ist Energie: 1 kW eine Stunde lang. Sie steht auf der Rechnung. 1.000 kWh sind 1 MWh.</li>
  <li><b>Kelvin (K)</b> ist ein Grad Unterschied. Von −5 bis 20 °C sind es 25 K.</li></ul>
  <h4>Drei Zahlen für ein Haus</h4>
  <ul><li><b>Heizlast in kW:</b> wie stark die Heizung am kältesten Tag sein muss. Siehe ${L("w-heizlast", "Heizlast")}.</li>
  <li><b>Heizwärme in kWh im Jahr:</b> was in den Räumen ankommen muss.</li>
  <li><b>Endenergie in kWh im Jahr:</b> was Sie als Gas oder Strom kaufen. Beim Kessel ist es mehr als die Heizwärme, bei der Wärmepumpe etwa ein Drittel davon.</li></ul>
  <p>Faustregel: Heizwärme im Jahr durch 2.000 Stunden ergibt grob die Heizlast. 24.000 kWh gehören also zu etwa 12 kW.</p>
  <div class="h-tab" tabindex="0"><table><thead><tr><th>Brennstoff</th><th>Energie, ungefähr</th></tr></thead><tbody>
  <tr><td>1 m³ Erdgas</td><td>10 kWh</td></tr><tr><td>1 Liter Heizöl</td><td>10 kWh</td></tr><tr><td>1 kg Holzpellets</td><td>5 kWh</td></tr></tbody></table></div>
  <p><b>Heizwert und Brennwert:</b> Der Brennwert zählt die Wärme im Wasserdampf des Abgases mit und ist bei Gas etwa 11 % größer. Die Gasrechnung nennt den Brennwert, Wirkungsgrade beziehen sich meist auf den Heizwert. Das Hauslabor rechnet das um.</p>`},
{id: "w-uwert", g: "wissen", t: "Der U-Wert: wie gut ein Bauteil dämmt", k: "wärmedurchgang lambda wärmeleitfähigkeit dämmstärke dämmdicke wls wärmeverlust dämmstoff zentimeter", b: `
  <p>Der U-Wert sagt, wie viel Watt durch 1 m² eines Bauteils gehen, wenn es draußen 1 K kälter ist als drinnen. Klein ist gut.</p>
  <p><b>Verlust = U-Wert × Fläche × Temperaturunterschied.</b> Eine Wand mit 100 m² und U = 1,4 verliert bei 30 K Unterschied 4.200 W. Gedämmt auf 0,2 sind es 600 W.</p>
  ${pic("bild_wand.svg", "Temperaturverlauf durch eine Ziegelwand bei −5 °C draußen, oben ungedämmt, unten mit 14 cm Dämmung außen. Gedämmt ist die Wand innen fast so warm wie der Raum")}
  <p>Fast die ganze Temperatur fällt in der Dämmung ab. Dahinter bleibt die Wand warm und trocken.</p>
  <h4>Wie viel Dämmung?</h4>
  <p>Jeder Stoff hat eine Wärmeleitfähigkeit λ. „WLS 035“ heißt λ = 0,035 W/(mK). Dämmung allein hat etwa U = λ geteilt durch die Dicke in Metern: 14 cm ergeben 0,035 / 0,14 = 0,25.</p>
  ${pic("bild_daemmdicke.svg", "Diagramm: U-Wert einer Altbauwand über der Dicke der Dämmung. Die ersten Zentimeter bringen am meisten")}
  ${D.tab.daemmung}
  <p>Die Tabelle gilt für eine Altbauwand mit U = 1,4 und Dämmung WLS 035. Die ersten Zentimeter bringen am meisten. Weil Gerüst und Putz aber ohnehin bezahlt werden, kosten 16 statt 8 cm nur wenig mehr.</p>
  <h4>Zur Einordnung</h4>
  <div class="h-tab" tabindex="0"><table><thead><tr><th>Bauteil</th><th>alt</th><th>Pflicht beim Erneuern</th><th>für Förderung</th></tr></thead><tbody>
  <tr><td>Außenwand</td><td>1,0 bis 1,7</td><td>0,24</td><td>0,20</td></tr><tr><td>Dach</td><td>0,8 bis 2,6</td><td>0,24</td><td>0,14</td></tr>
  <tr><td>Kellerdecke, Boden</td><td>0,8 bis 1,6</td><td>0,30</td><td>0,25</td></tr><tr><td>Fenster</td><td>1,8 bis 5</td><td>1,3</td><td>0,95</td></tr></tbody></table></div>
  <p class="h-tip">Werte für Ihr Baujahr: ${L("uwerte-baujahr", "U-Werte nach Baujahr")}. Eigene Schichten rechnen: ${L("werkstatt", "Aufbau-Werkstatt")}.</p>
  ${more([100, "Schichtaufbau und U-Wert"])}`},
{id: "w-heizlast", g: "wissen", t: "Heizlast und Heizwärme verstehen", k: "din en 12831 norm-außentemperatur abminderungsfaktor b_u unbeheizt nachbar erdreich watt je quadratmeter auslegung klimajahr", b: `
  <p>Die <b>Heizlast</b> ist die Leistung am kältesten Tag, den die Norm für Ihren Ort annimmt. Nach ihr richten sich Heizung und Heizkörper. Sie hat zwei Teile:</p>
  <ul><li><b>Durch die Hülle (Transmission):</b> je Bauteil U-Wert × Fläche × Temperaturunterschied, dazu ein Zuschlag für ${L("w-bruecken", "Wärmebrücken")}.</li>
  <li><b>Mit der Luft (Lüftung):</b> 0,34 × Luftmenge in m³ je Stunde × Temperaturunterschied. Bei 160 m³/h und 32 K sind das rund 1,7 kW.</li></ul>
  <p>Grenzt ein Bauteil nicht an die Außenluft, ist der Verlust kleiner. Der Faktor b<sub>u</sub> drückt das aus: 0 heißt so warm wie der Raum, 1 so kalt wie draußen. Ein Keller hat etwa 0,5, ein ungedämmter Dachboden 0,9.</p>
  <h4>Ist die Zahl plausibel?</h4>
  <div class="h-tab" tabindex="0"><table><thead><tr><th>Haus</th><th>Heizlast je m² Wohnfläche</th></tr></thead><tbody>
  <tr><td>bis etwa 1970, unsaniert</td><td>um 120 W</td></tr><tr><td>1990er-Jahre</td><td>um 60 W</td></tr><tr><td>rundum saniert oder neu</td><td>30 bis 45 W</td></tr></tbody></table></div>
  <p>Die <b>Heizwärme</b> zählt dagegen das ganze Jahr. Sonne und Bewohner heizen mit, deshalb hört das Heizen bei etwa 15 °C draußen auf, im gut gedämmten Haus schon bei 10 bis 12 °C. Ein Grad weniger im ganzen Haus spart 6 bis 10 %.</p>
  <p>Ein <b>Klimajahr</b> ist ein erfundenes, aber typisches Wetterjahr. Im Mittel hat das kühle 7,5 °C, das mittlere 9,3 °C und das milde 11 °C.</p>
  <p class="h-tip">Ihr Haus: ${L("heizlast", "Heizlast Raum für Raum")}. Wie genau die Zahl ist: ${L("range", "Wie sicher ist die Heizlast?")}</p>
  ${more([300, "Heizlast nach DIN EN 12831-1"], ["002", "Faustregeln nachgerechnet"])}`},
{id: "w-bruecken", g: "wissen", t: "Wärmebrücken", k: "psi laibung balkon rollladenkasten sockel ecke anschluss deckenauflager 0,10 0,05 zuschlag frsi", b: `
  <p>An manchen Stellen geht mehr Wärme verloren als in der Fläche: an Ecken, Fensterrändern, Deckenauflagern, Rollladenkästen und durchlaufenden Balkonplatten. Dort ist auch die Oberfläche innen am kältesten.</p>
  <ul><li><b>Für den Verlust</b> gibt es ψ (Psi), den zusätzlichen Verlust je Meter Länge. Wer nicht jeden Anschluss rechnet, schlägt pauschal auf alle U-Werte 0,10 W/(m²K) auf, bei geplanten Anschlüssen 0,05, bei sehr guten 0,03. Stoßen massive Decken durch eine Innendämmung, sind es 0,15.</li>
  <li><b>Für den Schimmel</b> gibt es f<sub>Rsi</sub>. 1 heißt so warm wie der Raum, 0 so kalt wie draußen. Gefordert sind 0,70. Bei 20 °C drinnen und −5 °C draußen sind das 12,6 °C an der Oberfläche.</li></ul>
  <h4>Nach dem Dämmen zählt jede Lücke</h4>
  <ul><li><b>Fenster</b> gehören in die Ebene der Dämmung oder an die Außenkante der Mauer. Die Dämmung überdeckt den Rahmen.</li>
  <li><b>Laibungen</b> mit 2 bis 3 cm mitdämmen, wenn das Fenster bleibt, wo es ist.</li>
  <li><b>Sockel:</b> die Fassadendämmung unter die Kellerdecke hinabziehen.</li>
  <li><b>Balkonplatte:</b> rundum einpacken oder abschneiden und einen neuen Balkon davorstellen.</li>
  <li><b>Rollladenkasten:</b> dämmen und abdichten. Das ist an einem Nachmittag getan.</li></ul>
  <p class="h-tip">Rechnen: ${L("mould", "Schimmel an Ecken")}.</p>
  ${more([201, "Wärmebrücken-Details"])}`},
// ---- air and moisture ---------------------------------------------------------------------------------------------
{id: "w-luft", g: "wissen", t: "Lüften und Luftdichtheit", k: "n50 blower door luftwechsel stoßlüften kipplüften infiltration lüftungsanlage wärmerückgewinnung wrg lüftungskonzept din 1946-6 co2 personen badlüfter", b: `
  <p>Luft muss hinein, damit Feuchte und CO₂ hinauskommen. Zu viel davon kostet Heizwärme. Der <b>Luftwechsel</b> sagt, wie oft je Stunde die Luft im Haus erneuert wird. Üblich sind 0,5 je Stunde.</p>
  <h4>Durch die Fugen</h4>
  <p>n<sub>50</sub> ist der Luftwechsel bei 50 Pascal Druck, gemessen mit einem Ventilator in der Haustür (Blower-Door-Test). Im Alltag geht etwa ein Fünfzehntel davon durch die Fugen: Bei n<sub>50</sub> = 6 sind das 0,4 je Stunde, bei 1,5 nur 0,1.</p>
  <div class="h-tab" tabindex="0"><table><thead><tr><th>Haus</th><th>n<sub>50</sub> je Stunde</th></tr></thead><tbody><tr><td>Altbau</td><td>4 bis 10</td></tr><tr><td>saniert</td><td>1 bis 3</td></tr><tr><td>Neubau</td><td>unter 1,5</td></tr><tr><td>Passivhaus</td><td>unter 0,6</td></tr></tbody></table></div>
  <p>Im Winter drückt warme Luft oben hinaus. Lücken im Dach sind deshalb besonders schädlich: Die feuchte Luft kühlt in der Dämmung ab, und es wird dort nass.</p>
  <h4>Nach neuen Fenstern</h4>
  <p>Vorher lüfteten die Fugen mit, danach nicht mehr. Werden mehr als ein Drittel der Fenster getauscht oder mehr als ein Drittel der Dachfläche abgedichtet, verlangt DIN 1946-6 ein <b>Lüftungskonzept</b>: Reicht die Luft auch ohne offene Fenster gegen Schimmel? Im Haus von 1965 mit vier Bewohnern bringen die Fugen das nur, solange n<sub>50</sub> über 2,6 liegt. Mit neuen Fenstern ist es meist weniger.</p>
  <h4>Womit lüften?</h4>
  <ul><li><b>Stoßlüften:</b> drei- bis viermal am Tag alle Fenster ein paar Minuten weit auf, im Winter kürzer. Gegen Feuchte genügt das, für die ganze Nacht im Schlafzimmer nicht.</li>
  <li><b>Gekippte Fenster:</b> Über Nacht halten sie die Luft frisch, kosten aber viel Wärme und kühlen die Laibung aus.</li>
  <li><b>Offene Schlafzimmertür:</b> Sie verteilt die verbrauchte Luft im Haus und hilft in der Nacht fast so viel wie zweimal Stoßlüften.</li>
  <li><b>Badlüfter:</b> Ein kleiner, der immer leise läuft, hilft mehr als ein großer, der nur mit dem Licht angeht.</li>
  <li><b>Anlage mit Wärmerückgewinnung:</b> Die Abluft wärmt die Zuluft vor, 75 bis 90 % der Wärme bleiben im Haus. Das lohnt sich nur, wenn das Haus dicht ist, am besten mit n<sub>50</sub> unter 1,5.</li></ul>
  <p>Ob genug gelüftet wird, zeigt ein CO₂-Messgerät: Unter 1.000 ppm ist die Luft gut.</p>
  <p class="h-tip">Rechnen: ${L("air", "Lüftungskonzept")} und ${L("luft", "Lüftung je Raum")}. Für den Keller gilt etwas anderes: ${L("cellar", "Keller lüften, ja oder nein?")}</p>
  ${more([320, "Luftdichtheit"], [420, "Lüftung und Wärmerückgewinnung"], [421, "Lüftung Raum für Raum"], [422, "Lüftungskonzept nach DIN 1946-6"])}`},
{id: "w-feuchte", g: "wissen", t: "Luftfeuchte, Taupunkt und Schimmel", k: "relative feuchte absolute wasserdampf gramm kondenswasser 12,6 grad 80 prozent hygrometer beschlagen", b: `
  <p>Warme Luft kann mehr Wasser tragen als kalte. Die <b>relative Feuchte</b> sagt, wie voll sie ist:</p>
  <div class="h-tab" tabindex="0"><table><thead><tr><th>Temperatur</th><th>höchstens in 1 m³ Luft</th></tr></thead><tbody><tr><td>−5 °C</td><td>3,2 g</td></tr><tr><td>0 °C</td><td>4,8 g</td></tr><tr><td>10 °C</td><td>9,4 g</td></tr><tr><td>16 °C</td><td>13,6 g</td></tr><tr><td>20 °C</td><td>17,3 g</td></tr><tr><td>24 °C</td><td>21,7 g</td></tr></tbody></table></div>
  <p>Kühlt Luft ab, steigt ihre relative Feuchte, obwohl kein Wasser dazukommt. Bei 100 % ist der <b>Taupunkt</b> erreicht, dann beschlägt die Oberfläche. Schimmel braucht kein flüssiges Wasser, ihm genügen 80 % an der Oberfläche über mehrere Tage. Die Grenze liegt also höher als der Taupunkt:</p>
  ${D.tab.taupunkt}
  <h4>Was daraus folgt</h4>
  <ul><li><b>Winterluft trocknet</b>, auch bei Nebel. 0 °C und 80 % sind auf 20 °C erwärmt nur noch gut 20 %.</li>
  <li><b>Sommerluft macht Keller feucht.</b> Sie kühlt dort ab.</li>
  <li><b>Kalte Zimmer</b> nicht mit warmer Wohnluft heizen. Tür zu, oder richtig heizen.</li>
  <li><b>Gut gedämmte Wände</b> vertragen mehr Raumfeuchte:</li></ul>
  ${D.tab.schimmel}
  <p>Die Tabelle gilt in der Fläche der Wand bei −5 °C draußen. Ecken sind kälter. Eine Familie gibt am Tag 6 bis 12 Liter Wasser an die Luft ab, angenehm sind 40 bis 60 % Raumfeuchte.</p>
  <p class="h-tip">Schon Schimmel da? ${L("schimmel-finden", "Die Ursache finden")}. Rechnen: ${L("mould", "Schimmel an Ecken")}.</p>
  ${more([112, "Schimmel: Ursachen finden"], [113, "Wäsche trocknen im Zimmer"])}`},
{id: "w-tauwasser", g: "wissen", t: "Tauwasser im Bauteil und das Glaser-Verfahren", k: "dampfbremse dampfsperre sd-wert mü diffusion din 4108-3 trocknungsreserve umkehrdiffusion holzfeuchte winter sommer", b: `
  <p>Im Winter wandert Wasserdampf durch die Wand von innen nach außen. Wird es unterwegs zu kalt für ihn, fällt <b>Tauwasser</b> aus. Das ist erlaubt, wenn es wenig ist und im Sommer wieder trocknet.</p>
  <h4>Wer bremst den Dampf?</h4>
  <ul><li><b>μ</b> sagt, wie viel stärker ein Stoff bremst als Luft: Mineralwolle 1, Ziegel 5 bis 10, Holz 50, Beton um 100.</li>
  <li><b>s<sub>d</sub> = μ × Dicke in Metern</b> ist der Widerstand einer Schicht, gemessen in Metern Luft. Eine Dampfbremse hat 2 bis 100 m, eine Unterdeckbahn 0,02 m.</li></ul>
  <p><b>Faustregel: innen dichter als außen.</b> Was hineinkommt, muss leichter hinaus. Noch wichtiger ist, dass die innere Schicht luftdicht ist, denn durch eine Fuge strömt viel mehr Wasser als durch die ganze Fläche wandert.</p>
  <h4>Was die Prüfung rechnet</h4>
  <p>Das Glaser-Verfahren nach DIN 4108-3 nimmt 90 Wintertage mit 20 °C und 50 % drinnen und −5 °C und 80 % draußen an. Danach kommen 90 Sommertage zum Trocknen. Bestanden ist, wenn</p>
  <ul><li>höchstens 1,0 kg Wasser je m² ausfällt, an Schichten, die nicht saugen, höchstens 0,5 kg,</li>
  <li>alles im Sommer wieder trocknet,</li>
  <li>Holz höchstens um 5 % seiner Masse feuchter wird, Holzplatten um 3 %,</li>
  <li>bei Holzbauteilen eine Reserve bleibt: 250 g/m² im Dach, 100 g/m² in Wänden und Decken.</li></ul>
  <h4>Was sie nicht sieht</h4>
  <p>Regen auf der Fassade, Sonne auf dem Dach, Wasser, das im Mauerwerk wandert, und Lücken in der Dampfbremse. Dafür gibt es ${L("inner", "Innendämmung über Jahre")} und ${L("roof", "Dach über Jahre")}.</p>
  <p class="h-tip">Ausprobieren: ${L("werkstatt", "Aufbau-Werkstatt")}.</p>
  ${more([110, "Tauwasser und Glaser-Verfahren"], [111, "Feuchte über die Jahre"])}`},
{id: "w-innen", g: "wissen", t: "Innendämmung: wann sie gut geht", k: "calciumsilikat kapillaraktiv holzfaser schlagregen balkenkopf holzbalkendecke fachwerk denkmal kerndämmung zweischalig hinterströmung", b: `
  <p>Von außen zu dämmen ist fast immer besser. Von innen geht es, wenn die Fassade bleiben muss. Die alte Wand wird dabei kalt: Sie trocknet schlechter, und Wasser bleibt länger in ihr.</p>
  <ol><li><b>Zuerst der Regen.</b> Eine Fassade, die Wasser aufsaugt, muss vorher in Ordnung sein: Risse, Fugen, Putz, Regenrinnen.</li>
  <li><b>Nicht zu dick.</b> 4 bis 8 cm sind üblich. Schon 4 cm Calciumsilikat halbieren den U-Wert einer Altbauwand, und jeder weitere Zentimeter macht die Wand kälter.</li>
  <li><b>Vollflächig kleben.</b> Hinter der Dämmung darf keine Luft strömen.</li>
  <li><b>Kapillaraktive Platten</b> wie Calciumsilikat oder Holzfaser saugen Tauwasser auf und geben es an den Raum zurück. Eine feuchtevariable Dampfbremse geht auch, eine dichte Folie ist an einer Wand mit Regen riskant.</li>
  <li><b>Ränder mitdenken:</b> Laibungen dämmen, an Innenwänden und Decken einen Streifen von 30 bis 50 cm.</li></ol>
  <p>Ohne weiteren Nachweis erlaubt DIN 4108-3 eine dünne Dämmung mit R bis 0,5 m²K/W, das sind 2 cm WLS 040, oder bis 1,0 (4 cm), wenn die innere Schicht einen s<sub>d</sub>-Wert von mindestens 0,5 m hat.</p>
  <p><b>Holzbalken in der Außenwand</b> sind die gefährlichste Stelle. Ihre Köpfe liegen nach dem Dämmen im Kalten. Das gehört in die Hand einer Fachplanung.</p>
  <p><b>Fachwerk, das außen sichtbar ist,</b> verträgt nur eine dünne Innendämmung und wenig Schlagregen. <b>Zweischalige Wände</b> mit Luftschicht haben es leichter: Dort lässt sich Dämmung in den Hohlraum blasen, günstig und ohne Platzverlust.</p>
  <p class="h-tip">Rechnen: ${L("inner", "Innendämmung über Jahre")} für Ihre Wand.</p>
  ${more([111, "Feuchte über die Jahre"], [622, "Fachwerk und Kerndämmung"])}`},
{id: "w-dach", g: "wissen", t: "Dach dämmen: Schräge, Decke, Flachdach", k: "aufsparrendämmung zwischensparrendämmung untersparren unterdeckbahn oberste geschossdecke spitzboden flachdach umkehrdach dampfbremse luftdicht dachfenster", b: `
  ${pic("bild_datei_dach_lattung.png", "Schnitt durch ein Dach mit Lattung und Konterlattung: Außen von der Dämmung liegt ein belüfteter Raum")}
  <ul><li><b>Oberste Geschossdecke:</b> Dachboden nicht bewohnt? Dann die Decke dämmen. Das ist die billigste Dämmung am ganzen Haus und lässt sich selbst machen.</li>
  <li><b>Zwischen den Sparren:</b> von innen, ohne neue Ziegel. Die Dicke ist durch die Sparren begrenzt, dazu passt eine Lage darunter.</li>
  <li><b>Auf den Sparren:</b> wenn ohnehin neu gedeckt wird. Sie überdeckt die Balken und stört innen nicht.</li></ul>
  <p>Die Reihenfolge von innen nach außen: Bekleidung, Lattung für die Leitungen, <b>luftdichte Dampfbremse</b>, Dämmung, offene Unterdeckbahn, Luft, Ziegel. Die Dampfbremse muss an Wänden, Rohren und Dachfenstern verklebt sein. Die meisten Schäden am Dach beginnen an Lücken.</p>
  <h4>Flachdach aus Holz mit Bitumen, Folie oder Blech</h4>
  <p>Außen kann nichts trocknen, nur nach innen, und nur wenn die Sonne die Bahn erwärmt. Ohne Feuchtesimulation geht das, wenn alle sieben Regeln erfüllt sind:</p>
  <ol><li>Gefälle mindestens 3 %</li><li>dunkle Bahn, die mindestens 80 % der Sonnenwärme aufnimmt, ohne Schatten</li><li>nichts darauf: kein Kies, kein Gründach, keine Solarmodule</li>
  <li>feuchtevariable Dampfbremse</li><li>keine Hohlräume auf der kalten Seite der Dämmung</li><li>geprüfte Luftdichtheit, q<sub>50</sub> bis 1,5 m³ je Stunde und m² Hülle</li><li>Holzfeuchte vor dem Schließen gemessen</li></ol>
  <p>Liegen mindestens zwei Drittel der Dämmung über der Holzebene, sind Farbe und Belag frei. Ein steiles Norddach unter Blech oder Bitumen ist auch dann riskant, wenn der Rest stimmt.</p>
  <p class="h-tip">Rechnen: ${L("roof", "Dach über Jahre")}. Hitze unterm Dach: ${L("w-sommer", "Sommer")}.</p>
  ${more([620, "Dach sanieren"], [114, "Holzdach über die Jahre"])}`},
// ---- comfort --------------------------------------------------------------------------------------------------------
{id: "w-sommer", g: "wissen", t: "Hitze im Sommer: was hilft", k: "g-wert fc rollladen markise jalousie phasenverschiebung speichermasse nachtlüftung dachfenster übertemperatur din 4108-2 klimaregion", b: `
  <p>Die meiste Hitze kommt nicht durch die Wand, sondern als Sonne durch das Fenster. 1 m² Dachfenster ohne Schatten bringt mittags 300 bis 400 W ins Zimmer, so viel wie vier Menschen abgeben.</p>
  <p><b>Was am meisten bringt, der Reihe nach:</b></p>
  <ol><li><b>Schatten außen.</b> Der Faktor F<sub>c</sub> sagt, wie viel Sonne noch durchkommt: Rollladen oder Außenjalousie 0,25 bis 0,3, Vorhang oder Plissee innen um 0,75.</li>
  <li><b>Nachts quer lüften,</b> mit offenen Fenstern auf zwei Seiten oder über das Treppenhaus. Gekippt bringt nur einen Bruchteil.</li>
  <li><b>Tagsüber zu,</b> sobald es draußen wärmer ist als drinnen.</li>
  <li><b>Masse:</b> Schwere Böden, Wände und Lehmputz nehmen Wärme auf und geben sie nachts ab. Ohne Nachtlüftung hilft das nur ein paar Tage.</li></ol>
  <p>Beim g-Wert des Glases gilt: 0,5 heißt, die Hälfte der Sonnenwärme kommt durch. Im Winter ist das willkommen, darum ist Schatten nach Bedarf besser als dunkles Glas.</p>
  <h4>Phasenverschiebung</h4>
  <p>So viele Stunden braucht die Mittagshitze durch das Bauteil. Ab 10 bis 12 Stunden kommt sie erst nachts an, wenn man lüften kann. Holzfaser schafft das leichter als Schaum. Bei guter Dämmung kommt aber durch das Bauteil ohnehin wenig, das Fenster zählt viel mehr.</p>
  <h4>Ab wann ist es zu heiß?</h4>
  <p>DIN 4108-2 zählt Kelvinstunden über einer Grenze, die von der Gegend abhängt: 25 °C in kühlen, 26 °C in mittleren, 27 °C in warmen Lagen wie dem Rheintal. Erlaubt sind 1.200 im Jahr. Ein Tag mit 10 Stunden bei 2 Grad zu viel zählt 20.</p>
  <p class="h-tip">Rechnen: ${L("summer", "Sommerhitze")} für das ganze Jahr, ${L("week", "Hitzewoche im Zimmer")} für ein paar heiße Tage.</p>
  ${more([311, "Sommerlicher Wärmeschutz"], [120, "Speichern und Dämpfen"])}`},
{id: "w-wohl", g: "wissen", t: "Wann ein Raum behaglich ist", k: "operative temperatur gefühlte pmv ppd strahlung zugluft kalte füße wandtemperatur feuchte clo kleidung", b: `
  <p>Der Körper spürt nicht nur die Luft, sondern auch Wände, Fenster und Boden. Die <b>gefühlte Temperatur</b> liegt etwa in der Mitte zwischen beiden: Bei 20 °C Luft und 16 °C Wänden fühlt es sich wie 18 °C an. Darum reichen im gedämmten Haus 20 °C, wo es im Altbau 22 sein müssen.</p>
  <ul><li><b>Kalte Fenster:</b> An ihnen sinkt kühle Luft herab und zieht über den Boden. Ein Heizkörper darunter fängt sie ab. Vor Dreifachglas braucht es ihn nicht mehr.</li>
  <li><b>Boden:</b> zwischen 19 und 29 °C angenehm. Über einem kalten Keller hilft die Dämmung der Kellerdecke oft mehr als wärmere Luft.</li>
  <li><b>Kopf und Füße:</b> höchstens 3 K Unterschied, sonst zieht es gefühlt.</li>
  <li><b>Feuchte:</b> 40 bis 60 %. Darunter reizt trockene Luft, darüber wird es im Sommer schwül.</li>
  <li><b>Kleidung:</b> Ein Pullover ist etwa so viel wert wie 1 bis 2 Grad.</li></ul>
  <h4>PMV und PPD</h4>
  <p>Der PMV fasst Temperatur, Strahlung, Feuchte, Luftbewegung, Kleidung und Tätigkeit in eine Zahl: 0 ist genau richtig, −1 etwas kühl, +1 etwas warm. Bis ±0,5 gilt ein Raum als behaglich. Auch dann sind noch 10 % unzufrieden, das sagt der PPD.</p>
  <p class="h-tip">Ihr Haus: ${L("comfort", "Behaglichkeit nach Raum und Zeit")}.</p>
  ${more([340, "Thermische Behaglichkeit"], [404, "Strahlung und Konvektion der Heizflächen"])}`},
// ---- heating --------------------------------------------------------------------------------------------------------
{id: "w-heizkoerper", g: "wissen", t: "Heizkörper, Vorlauf und Heizkurve", k: "typ 11 21 22 33 normleistung 75/65/20 90/70 exponent rücklauf spreizung verkleidung gliederheizkörper niedertemperatur steilheit", b: `
  <p>Warmes Wasser kommt als <b>Vorlauf</b> an und geht als <b>Rücklauf</b> kühler zurück. Der Unterschied heißt Spreizung. Je heißer das Wasser, desto mehr gibt derselbe Heizkörper ab:</p>
  ${pic("bild_heizkoerper.svg", "Diagramm: Leistung eines Heizkörpers über dem Vorlauf. Bei 75 °C sind es 100 Prozent, bei 55 °C gut die Hälfte")}
  <p>Im Bild bleibt die Wassermenge gleich. Die Tabelle gilt für übliche Paare von Vorlauf und Rücklauf:</p>
  ${D.tab.heizkoerper}
  <p>Die <b>Normleistung</b> im Prospekt gilt bei 75/65/20 °C: Vorlauf, Rücklauf, Raum. Alte Angaben mit 90/70 liegen rund ein Viertel höher.</p>
  <h4>Den Typ erkennen</h4>
  <p>Von oben hineinsehen. Die erste Ziffer zählt die Platten mit Wasser, die zweite die Blechlamellen dazwischen: Typ 11 hat je eins, Typ 22 zwei, Typ 33 drei. Typ 33 leistet bei gleicher Länge fast das Zweieinhalbfache von Typ 11. Verkleidungen, lange Vorhänge und Möbel davor kosten 5 bis 20 %.</p>
  <h4>Die Heizkurve</h4>
  <p>Sie sagt dem Kessel oder der Wärmepumpe, wie warm das Wasser bei welcher Außentemperatur sein soll.</p>
  ${pic("bild_heizkurve.svg", "Diagramm: Vorlauf über der Außentemperatur. Ein Altbau braucht bei −12 °C 70 °C, ein gedämmtes Haus oder eines mit größeren Heizkörpern 50 °C")}
  <p><b>Selbst ausprobieren:</b> An einem kalten Tag alle Thermostate ganz öffnen. Die Heizkurve alle ein bis zwei Tage etwas senken, bis ein Raum nicht mehr warm wird. Dieser Raum bestimmt den Vorlauf für das ganze Haus. Ein größerer Heizkörper dort senkt ihn für alle.</p>
  <p class="h-tip">Ihr Haus: ${L("heizflaechen", "Heizkörper und Heizkreise ansehen")}.</p>
  ${more([400, "Heizkreis und Heizkurve"], [402, "Heizkörper und Heizkreise im Haus"])}`},
{id: "w-hydraulik", g: "wissen", t: "Wie das Wasser fließt: Stränge, Pumpe, Weiche", k: "zweirohr einrohr tichelmann hydraulik volumenstrom druckverlust förderhöhe pumpe delta-p mischer trennspeicher überströmventil abgleich gluckert rauscht", b: `
  <p>Wasser nimmt den leichtesten Weg. Ohne Einstellung bekommt der nächste Heizkörper zu viel und der letzte zu wenig.</p>
  ${pic("bild_datei_strangarten.png", "Hydraulikschema der Strangarten: Zweirohr mit umkehrendem Rücklauf, Tichelmann, Einrohrring und Hahnblock mit Bypass")}
  <ul><li><b>Zweirohr:</b> ein Rohr hin, eins zurück. Fast alle Häuser.</li>
  <li><b>Tichelmann:</b> Der Rücklauf läuft erst weiter in Richtung des Vorlaufs, so sind alle Wege gleich lang. Zu erkennen an einem dritten Rohr oder daran, dass der erste Heizkörper am Vorlauf der letzte am Rücklauf ist.</li>
  <li><b>Einrohr:</b> Alle hängen an einem Rohr, das Wasser wird von einem zum nächsten kühler.</li></ul>
  <h4>Wie viel Wasser?</h4>
  <p>1 kW Wärme braucht bei 10 K Spreizung 86 Liter je Stunde, bei 5 K doppelt so viel. Doppelt so viel Wasser braucht im selben Rohr viermal so viel Druck. Zu enge Rohre rauschen und überfordern die Pumpe.</p>
  <h4>Hydraulischer Abgleich</h4>
  <p>An jedem Ventil wird eingestellt, wie viel Wasser höchstens durchgeht. Danach werden alle Räume gleichzeitig warm, der Vorlauf kann sinken, und die Pumpe braucht weniger Strom.</p>
  <h4>Pumpe</h4>
  <ul><li><b>Δp-c</b> hält den Druck gleich. Gut für Fußbodenheizung und Einrohr.</li><li><b>Δp-v</b> senkt den Druck, wenn Thermostate schließen. Gut für Heizkörper an langen Leitungen.</li>
  <li>Eine alte Pumpe, die immer auf voller Stufe läuft, braucht 400 bis 550 kWh im Jahr, eine neue 50 bis 100.</li></ul>
  <h4>Weiche und Trennspeicher</h4>
  <p>Beide trennen das Gerät von den Heizkreisen, damit jede Seite so viel Wasser fördern kann, wie sie braucht. Passen die Mengen nicht zusammen, mischt sich heißes mit kühlem Wasser. Bei einer Wärmepumpe kostet das Strom, beim Brennwertkessel den Brennwert. Wer sie nicht braucht, lässt sie weg.</p>
  <p class="h-tip">Rechnen: ${L("hb", "Hydraulischer Abgleich")}. Eintragen: ${L("heizkoerper", "Heizkörper und Stränge")}, ${L("einrohr", "Einrohrheizung")}, ${L("bypass", "Hahnblock")}.</p>
  ${more([401, "Hydraulik und Pumpen"], [412, "Wärmepumpe und hydraulischer Abgleich"])}`},
{id: "w-flaeche", g: "wissen", t: "Fußboden-, Wand- und Deckenheizung", k: "fußbodenheizung wandheizung deckenheizung flächenheizung estrich nassestrich dünnschicht eingefräst trockenbau verlegeabstand parkett fliesen teppich oberflächentemperatur trägheit kühlen", b: `
  ${pic("bild_datei_heizung.png", "Hydraulikschema: zwei Stränge mit Heizkörpern und ein eigener Kreis mit Mischer für die Fußbodenheizung")}
  <p>Große Flächen brauchen nur lauwarmes Wasser. Das spart bei der Wärmepumpe viel Strom. Neben Heizkörpern bekommt die Flächenheizung einen eigenen Kreis mit Mischer.</p>
  <h4>Fußboden: Belag und Rohrabstand entscheiden</h4>
  ${D.tab.boden}
  <p>Vorlauf für 50 W/m² bei 20 °C im Raum, Rohre im Nassestrich. Mehr als etwa 100 W/m² gibt ein Boden nicht her, denn er darf höchstens 29 °C warm werden, im Bad 33 °C.</p>
  <div class="h-tab" tabindex="0"><table><thead><tr><th>Bauart</th><th>gut zu wissen</th></tr></thead><tbody>
  <tr><td>Nassestrich</td><td>speichert viel, reagiert über Stunden. Nachtabsenkung spart kaum.</td></tr>
  <tr><td>Dünnschicht</td><td>2 bis 3 cm auf dem alten Boden, reagiert schneller</td></tr>
  <tr><td>eingefräst</td><td>Nuten im alten Estrich, keine zusätzliche Höhe. Der Estrich muss dick und fest genug sein.</td></tr>
  <tr><td>Trockenbau</td><td>leicht, für Holzdecken. Braucht etwas wärmeres Wasser.</td></tr></tbody></table></div>
  <h4>Wand und Decke</h4>
  <ul><li><b>Wand:</b> bis 40 °C an der Oberfläche und 160 W/m². Auf einer ungedämmten Außenwand geht etwa ein Viertel mehr Wärme verloren, mit 6 cm Dämmung dahinter noch 8 %. Besser ist eine Innenwand. Möbel dürfen nicht davorstehen.</li>
  <li><b>Decke:</b> nur bis etwa 28 °C und 50 bis 60 W/m², sonst wird der Kopf zu warm. Im Sommer kann sie gut kühlen, solange sie über dem Taupunkt bleibt.</li></ul>
  <p class="h-tip">Eintragen: ${L("heizkoerper", "Heizkörper und Stränge")}, in der Datei ${L("datei-heizflaechen", "Heizflächen")}.</p>
  ${more([405, "Fußbodenaufbau, Vorlauf und Trägheit"], [406, "Wand- und Deckenheizung"])}`},
{id: "w-waermepumpe", g: "wissen", t: "Wärmepumpe verstehen", k: "cop jaz jahresarbeitszahl bivalenzpunkt heizstab takten modulation puffer schall ta lärm abstand nachbar kältemittel propan r290 innengerät altbau", b: `
  <p>Eine Wärmepumpe holt Wärme aus der Luft und hebt sie mit Strom auf die Temperatur des Heizwassers. Der <b>COP</b> sagt, wie viel Wärme aus 1 kWh Strom wird. Kaltes Wetter und heißes Heizwasser drücken ihn:</p>
  ${D.tab.cop}
  <p>So rechnet das Hauslabor mit einem mittleren Gerät. Gute Geräte liegen darüber. Je Grad weniger Vorlauf sinkt der Strombedarf um etwa 2 %. Die <b>Jahresarbeitszahl</b> ist das Mittel über das Jahr, im Altbau meist 2,8 bis 3,5. Die Förderung verlangt mindestens 3,0.</p>
  <h4>Die richtige Größe</h4>
  ${pic("bild_bivalenz.svg", "Diagramm: Der Bedarf des Hauses steigt bei Kälte, die Leistung der Wärmepumpe sinkt. Am Bivalenzpunkt bei −2 °C schneiden sich die Linien, darunter hilft der Heizstab")}
  <p>Je kälter es ist, desto mehr braucht das Haus und desto weniger kann das Gerät. Unter dem <b>Bivalenzpunkt</b> hilft der Heizstab. Üblich ist ein Bivalenzpunkt zwischen −4 und −8 °C, dann liefert er nur wenige Prozent der Wärme.</p>
  <p>Zu groß ist auch nicht gut. Unter etwa 30 % ihrer Leistung kommt die Pumpe nicht, an milden Tagen geht sie dann ständig an und aus: Sie <b>taktet</b>. Doppelt so viel Wasser in der Heizung halbiert die Starts.</p>
  ${pic("schema_wp.svg", "Hydraulikschema: Wärmepumpe mit Heizkörpern, Fußbodenheizung und Warmwasserspeicher")}
  <h4>Was im Altbau zählt</h4>
  <ul><li>Bei 55 °C Vorlauf oder weniger arbeitet sie gut. Oft müssen dafür nur wenige Heizkörper größer werden.</li>
  <li>Sie braucht 80 bis 100 Liter Wasser je Stunde und kW Gerätegröße, damit sie abtauen kann.</li>
  <li>Ein Trennspeicher, der 3 K mischt, kostet rund 7 % mehr Strom.</li></ul>
  <h4>Schall</h4>
  <p>Nachts darf am Fenster des Nachbarn ankommen: 35 dB(A) im reinen, 40 im allgemeinen Wohngebiet, 45 im Mischgebiet. Doppelter Abstand bringt 6 dB weniger. Für 40 dB(A) braucht es ohne Zuschlag für brummende Töne:</p>
  ${D.tab.schall}
  <p>Ein hörbarer Ton zählt 3 bis 6 dB extra, der Abstand wächst dann auf das Anderthalb- bis Doppelte.</p>
  <p class="h-tip">Rechnen: ${L("wpa", "Wärmepumpe auslegen")}, ${L("wpv", "Wärmepumpen vergleichen")}, ${L("hp", "Wärmepumpe und PV")}.</p>
  ${more([410, "Wärmepumpe im Bestand"], [413, "Wärmepumpe mit wenig Aufwand"], [415, "Speicher und Takten"])}`},
{id: "w-pv", g: "wissen", t: "Solarstrom, Batterie und Wärmepumpe", k: "photovoltaik eigenverbrauch autarkie einspeisung kwp batterie speicher winter mittag wallbox 14a", b: `
  <p>1 kWp Solaranlage braucht etwa 5 m² Dach und liefert nach Süden im Jahr um 1.000 kWh. Davon fallen nur etwa 15 % in die Monate November bis Februar, in denen am meisten geheizt wird.</p>
  <ul><li><b>Selbst verbraucht</b> spart jede kWh den Preis vom Versorger, also oft mehr als 20 ct.</li><li><b>Eingespeist</b> bringt sie nur rund 8 ct.</li></ul>
  <p>Darum zählen zwei Zahlen, die man leicht verwechselt:</p>
  <ul><li><b>Eigenverbrauch:</b> welcher Teil des Solarstroms im Haus bleibt. Er sinkt, je größer die Anlage ist.</li>
  <li><b>Autarkie:</b> welcher Teil Ihres Strombedarfs vom Dach kommt. Mit Wärmepumpe meist deutlich unter 50 %.</li></ul>
  <h4>Was hilft</h4>
  <ul><li>Warmwasser mittags bereiten statt nachts. Das kostet nichts.</li>
  <li>Eine Batterie verschiebt Strom vom Mittag in den Abend, nicht vom Sommer in den Winter. 1 kWh Speicher je kWp genügt.</li>
  <li>Wärmepumpen mit mehr als 4,2 kW Strom meldet der Betrieb beim Netzbetreiber an. Er darf sie bei Engpässen drosseln, dafür sinkt das Netzentgelt (§ 14a EnWG).</li></ul>
  <p class="h-tip">Rechnen: ${L("hp", "Wärmepumpe und PV")}.</p>
  ${more([411, "Wärmepumpe und PV"])}`},
{id: "w-kessel", g: "wissen", t: "Gas, Hybrid, Pellets, Fernwärme", k: "brennwertkessel kondensation rücklauf biotreppe biogas gmodg gesetz co2-preis hybrid pellets lager wärmenetz austauschpflicht", b: `
  ${pic("schema_hybrid.svg", "Hydraulikschema der Gas-Hybridheizung: Die Wärmepumpe wärmt den Rücklauf vor, der Gaskessel heizt nach")}
  <ul><li><b>Gas-Brennwertkessel:</b> Er nutzt auch die Wärme im Wasserdampf des Abgases, aber nur, wenn das Wasser kühl zurückkommt. Unter etwa 50 °C Rücklauf fängt das an, je 10 K kühler bringt es rund 3 Prozentpunkte. In der Anschaffung am billigsten, ohne Förderung.</li>
  <li><b>Gas-Hybrid:</b> Eine kleine Wärmepumpe macht den größten Teil, der Kessel hilft bei Kälte. Heizkörper können bleiben. Dafür gibt es zwei Geräte zu warten.</li>
  <li><b>Pellets:</b> kommen mit heißem Wasser zurecht. Sie brauchen ein Lager von etwa 1,5 m² je kW Heizlast, dazu Ascheentleerung und mehr Wartung.</li>
  <li><b>Fernwärme:</b> wenig Technik im Haus, aber nur ein Anbieter. Vor dem Anschluss den Preis je kWh und die Preisformel ansehen.</li></ul>
  <h4>Was Gas teurer macht</h4>
  <p>Der CO₂-Preis: 100 € je Tonne sind 2,4 ct je kWh. Ab 2028 bildet er sich am Markt, deshalb rechnet das Hauslabor mit einem niedrigen, mittleren und hohen Verlauf. Dazu kommt für neue Öl- und Gaskessel, die seit dem 29. Juli 2026 eingebaut werden, ein wachsender Anteil Biogas oder anderer grüner Brennstoffe:</p>
  <div class="h-tab" tabindex="0"><table><thead><tr><th>ab</th><th>2029</th><th>2030</th><th>2035</th><th>2040</th></tr></thead><tbody><tr><td>Anteil</td><td>10 %</td><td>15 %</td><td>30 %</td><td>60 %</td></tr></tbody></table></div>
  <h4>Ab wann ist die Wärmepumpe im Betrieb billiger?</h4>
  <p>Wenn ihre Jahresarbeitszahl größer ist als Strompreis geteilt durch Gaspreis, mal 0,9 für den Kessel. Mit 27 ct für Wärmepumpenstrom und 12 ct für Gas ist das bei etwa 1,9 bis 2 der Fall. Das schafft fast jede.</p>
  <p class="h-tip">Rechnen: ${L("heat", "Heizungen im Vergleich")}. Förderung: ${L("w-geld", "Kosten und Förderung")}.</p>
  ${more([440, "Heizungen im Vergleich"])}`},
{id: "w-wasser", g: "wissen", t: "Warmwasser, Zirkulation und Legionellen", k: "speicher boiler durchlauferhitzer frischwasserstation 60 grad 55 grad dvgw w 551 dusche sparduschkopf bereitschaftsverlust rohrdämmung", b: `
  ${pic("schema_warmwasser.svg", "Hydraulikschema: Warmwasserspeicher mit Zirkulationsleitung und Pumpe bis zum fernsten Hahn")}
  <p>Fünf Minuten duschen brauchen etwa 1,3 kWh. Dazu kommen Verluste, die man nicht sieht: Der Speicher kühlt aus, und in der Zirkulation läuft Tag und Nacht warmes Wasser durch die Wände. Im Einfamilienhaus geht so oft mehr verloren, als aus dem Hahn kommt.</p>
  <h4>Legionellen</h4>
  <p>Diese Bakterien vermehren sich zwischen 25 und 45 °C, wenn Wasser lange steht. Eingeatmet, etwa beim Duschen, machen sie krank.</p>
  <ul><li><b>Speicher auf 60 °C,</b> das zurückkommende Wasser der Zirkulation mindestens 55 °C.</li>
  <li>Pflicht ist das bei großen Anlagen: Speicher über 400 Liter oder mehr als 3 Liter im Rohr bis zum Hahn. Ein- und Zweifamilienhäuser gelten als kleine Anlagen, dort ist es eine Empfehlung. Unter 50 °C sollte es auch da nicht sein.</li>
  <li>Kaltes Wasser kalt halten, Leitungen ohne Nutzung stilllegen, nach dem Urlaub alle Hähne kurz laufen lassen.</li></ul>
  <h4>Sparen, ohne kühler zu stellen</h4>
  <ul><li><b>Zeitschaltuhr oder Taster</b> für die Zirkulation. Oft geht es ganz ohne.</li>
  <li><b>Rohre dämmen:</b> Ein nacktes warmes Rohr im Keller verliert etwa 100 kWh je Meter und Jahr. Vorgeschrieben sind bei dünnen Rohren 20 mm Dämmung.</li>
  <li><b>Sparduschkopf:</b> um 190 kWh je Person und Jahr.</li></ul>
  <p class="h-tip">Rechnen: ${L("dhw", "Warmwasser und Zirkulation")}, ${L("hebel", "Kleine Hebel")}.</p>
  ${more([430, "Trinkwarmwasser"])}`},
{id: "w-nacht", g: "wissen", t: "Speichern, Auskühlen, Nachtabsenkung", k: "zeitkonstante wärmekapazität speichermasse schweres haus leichtes haus aufheizen absenken lohnt", b: `
  <p>Ein Haus speichert Wärme in Wänden, Decken und Estrich. Die <b>Zeitkonstante</b> sagt, wie träge es ist. Nach dieser Zeit ohne Heizung ist der Unterschied zu draußen auf gut ein Drittel gefallen. Ein ungedämmter Altbau hat 1 bis 2 Tage, ein gut gedämmtes schweres Haus eine Woche.</p>
  <h4>Spart Absenken?</h4>
  <p>Ja, denn ein kühleres Haus verliert weniger. Die Wärme, die morgens zum Aufheizen nötig ist, wurde nachts gespart. Mehr als das kommt nicht dazu. „Das Aufheizen frisst alles wieder auf“ stimmt also nicht. Wie viel übrig bleibt, hängt vom Haus ab:</p>
  <ul><li><b>Altbau mit Heizkörpern und Kessel:</b> Das Haus kühlt nachts spürbar ab. Einige Prozent sind drin.</li>
  <li><b>Gut gedämmtes Haus:</b> Es kühlt nachts kaum aus, die Ersparnis ist klein.</li>
  <li><b>Fußbodenheizung im Estrich:</b> Sie reagiert erst nach Stunden. Lieber durchlaufen lassen.</li>
  <li><b>Wärmepumpe:</b> Zum Aufheizen braucht sie morgens heißeres Wasser und manchmal den Heizstab. Das kostet oft so viel, wie die Nacht gespart hat. Höchstens wenige Grad absenken.</li></ul>
  <p>Nicht unter 16 °C im Raum: An kalten Ecken droht sonst ${L("w-feuchte", "Schimmel")}.</p>
  <p class="h-tip">Rechnen: ${L("night", "Nachtabsenkung je Heizkreis")}, ${L("cold", "Auskühlen und Aufheizen")}.</p>
  ${more([120, "Speichern und Dämpfen"], [403, "Nachtabsenkung je Heizkreis"])}`},
// ---- money and planning ---------------------------------------------------------------------------------------------
{id: "w-massnahmen", g: "wissen", t: "Welche Maßnahme, in welcher Reihenfolge?", k: "sanierung reihenfolge fassade fenster dach kellerdecke heizung zuerst ohnehin-kosten sockel isfp energieberater", b: `
  <p>Zwei Regeln helfen fast immer. <b>Erstens:</b> Dämmen, wenn das Bauteil ohnehin dran ist. Wer die Fassade neu verputzt, bezahlt Gerüst und Putz sowieso, die Dämmung kostet dann nur den Aufpreis. <b>Zweitens:</b> Erst die Hülle, dann die Heizung, oder die Heizung gleich passend zum späteren Haus wählen.</p>
  <div class="h-tab" tabindex="0"><table><thead><tr><th>Maßnahme</th><th>Kosten je m², grob</th><th>gut zu wissen</th></tr></thead><tbody>
  <tr><td>Oberste Geschossdecke</td><td>60 €</td><td>billig, geht selbst, fast immer zuerst</td></tr>
  <tr><td>Kellerdecke von unten</td><td>70 €</td><td>warme Füße; Kopfhöhe prüfen</td></tr>
  <tr><td>Außenwand</td><td>220 €</td><td>spart meist am meisten; Fenster und Sockel mitplanen</td></tr>
  <tr><td>Dachschräge</td><td>280 €</td><td>mit neuer Eindeckung</td></tr>
  <tr><td>Fenster</td><td>900 €</td><td>danach das ${L("w-luft", "Lüften")} klären; am besten zusammen mit der Wand</td></tr>
  <tr><td>Innendämmung</td><td>180 €</td><td>nur wenn es außen nicht geht, siehe ${L("w-innen", "Innendämmung")}</td></tr></tbody></table></div>
  <h4>Was zusammengehört</h4>
  <ul><li><b>Fenster und Fassade:</b> Neue Fenster in einer ungedämmten Wand sind dichter und wärmer als die Laibung. Dort droht Schimmel.</li>
  <li><b>Dach und Fassade:</b> Dachüberstand und Anschlüsse vorher festlegen, sonst fehlt später der Platz.</li>
  <li><b>Wärmepumpe vor der Dämmung:</b> geht, wenn sie für danach nicht viel zu groß ist. Die Zeit bis dahin überbrückt der Heizstab.</li>
  <li><b>Kleines zuerst:</b> Rohre dämmen, Heizkurve senken, neue Pumpe und Abgleich kosten wenig und wirken sofort.</li></ul>
  <p class="h-tip">Für Ihr Haus: ${L("plan", "Sanierungsfahrplan")} und ${L("hebel", "Kleine Hebel")}.</p>
  ${more([600, "Sanierungsfahrplan"], [621, "Keller und Sockel"])}`},
{id: "w-geld", g: "wissen", t: "Kosten, Förderung und ob es sich lohnt", k: "beg kfw 458 bafa zuschuss isfp klimabonus einkommensbonus amortisation kapitalwert zins steuer ohnehin-kosten effizienzklasse antrag", b: `
  <p>Stand Dezember 2026. Die Sätze ändern sich oft. Vor dem Antrag bitte bei KfW und BAFA nachsehen.</p>
  <h4>Hülle, Lüftung, Abgleich (BEG, beim BAFA)</h4>
  <ul><li>15 % Zuschuss auf höchstens 30.000 € je Wohnung und Jahr.</li>
  <li>Mit individuellem Sanierungsfahrplan (iSFP) auf höchstens 60.000 €, und für den Teil über 30.000 € sind es 20 %.</li>
  <li>Das Bauteil muss gut genug sein: Wand 0,20, Dach 0,14, Fenster 0,95, Boden 0,25, Haustür 1,3 W/(m²K).</li></ul>
  <h4>Neue Heizung (KfW 458)</h4>
  <div class="h-tab" tabindex="0"><table><thead><tr><th>Zuschuss</th><th>Höhe</th><th>für wen</th></tr></thead><tbody>
  <tr><td>Grundförderung</td><td>30 %</td><td>alle, keine reinen Gas- und Ölkessel</td></tr>
  <tr><td>Klimabonus</td><td>16 %</td><td>wer im Haus wohnt und eine alte fossile Heizung ersetzt. Ab Februar 2027 jedes halbe Jahr 4 Punkte weniger.</td></tr>
  <tr><td>Einkommensbonus</td><td>40, 30 oder 10 %</td><td>zu versteuerndes Einkommen bis 30.000, 40.000 oder 50.000 €</td></tr></tbody></table></div>
  <p>Zusammen höchstens 70 %, bis 30.000 € Einkommen 80 %. Gerechnet wird auf höchstens 28.000 € Kosten für die erste Wohnung, ab Februar 2027 jedes halbe Jahr 750 € weniger. Eine Wärmepumpe muss eine Jahresarbeitszahl von 3,0 erreichen.</p>
  <p><b>Wichtig:</b> Erst den Antrag stellen, dann fest beauftragen. Ein Vertrag, der erst mit der Zusage gilt, ist erlaubt.</p>
  <h4>Lohnt es sich?</h4>
  <ul><li><b>Ohnehin-Kosten</b> abziehen. Was auch ohne Energiesparen fällig wäre, etwa der neue Putz, zählt nicht zur Dämmung.</li>
  <li><b>Amortisation:</b> nach wie vielen Jahren die Ersparnis die Ausgabe eingeholt hat. Einfach, aber sie sagt nichts über die Jahre danach. Dämmung hält 40 Jahre, eine Heizung etwa 20.</li>
  <li><b>Kapitalwert:</b> alle Einnahmen und Ausgaben, auf heute umgerechnet. Positiv heißt, es lohnt sich.</li>
  <li><b>Vorsicht mit der Ersparnis:</b> Unsanierte Häuser verbrauchen oft weniger als gerechnet, siehe ${L("w-verbrauch", "Verbrauch und Rechnung")}.</li></ul>
  <h4>Effizienzklasse</h4>
  <div class="h-tab" tabindex="0"><table><thead><tr><th>Klasse</th><th>A+</th><th>A</th><th>B</th><th>C</th><th>D</th><th>E</th><th>F</th><th>G</th><th>H</th></tr></thead><tbody><tr><td>kWh/m² im Jahr bis</td><td>30</td><td>50</td><td>75</td><td>100</td><td>130</td><td>160</td><td>200</td><td>250</td><td>mehr</td></tr></tbody></table></div>
  <p class="h-tip">Rechnen: ${L("plan", "Sanierungsfahrplan")}, ${L("heat", "Heizungen im Vergleich")}, ${L("kosten", "Kosten über die Jahre")}.</p>
  ${more([610, "Wirtschaftlichkeit und Förderung"])}`},
// ---- measuring and calculating --------------------------------------------------------------------------------------
{id: "w-verbrauch", g: "wissen", t: "Warum Verbrauch und Rechnung abweichen", k: "prebound rebound bedarf gasverbrauch zählerstand energiesignatur heizgrenze gradtage kalibrieren", b: `
  <p>Die Rechnung nimmt überall 20 °C an. Wer Schlafzimmer und Flur kühl lässt, verbraucht weniger, und das umso mehr, je schlechter das Haus ist. Unsanierte Häuser liegen im Mittel rund 30 % unter dem gerechneten Bedarf. Das heißt <b>Prebound-Effekt</b> und ist kein Fehler.</p>
  <p><b>Folge:</b> Auch die Ersparnis fällt kleiner aus als gerechnet. Rechnen Sie Kosten deshalb mit ${L("use", "abgeglichenem Verbrauch")}. Nach der Sanierung ist es dafür überall warm.</p>
  <ul><li><b>Verbrauch viel kleiner als gerechnet:</b> kühle Räume, milde Winter, oder U-Werte besser als angenommen.</li>
  <li><b>Verbrauch größer als gerechnet:</b> Suchen Sie einen Fehler. Vergessener Anbau, zu gute U-Werte, Warmwasser nicht mitgezählt oder ein schlecht eingestellter Kessel.</li></ul>
  <h4>Die Energiesignatur: jede Woche den Zähler ablesen</h4>
  <ol><li>Einen Winter lang einmal in der Woche Zählerstand und mittlere Außentemperatur aufschreiben.</li>
  <li>Verbrauch je Tag über der Temperatur auftragen.</li>
  <li>Die Punkte liegen auf einer schrägen Linie mit einem Knick. Rechts vom Knick bleibt das Warmwasser. Der Knick ist die Heizgrenze, die Steigung der Wärmeverlust des Hauses.</li>
  <li>Verlängern Sie die Linie bis zur Norm-Außentemperatur, dann haben Sie die Heizlast: Verbrauch je Tag ohne Warmwasser, mal Nutzungsgrad, geteilt durch 24 Stunden.</li></ol>
  <p>Nach einer Sanierung zeigt dieselbe Linie, was sie gebracht hat, unabhängig vom Wetter.</p>
  <p class="h-tip">Rechnen: ${L("use", "Verbrauch abgleichen")}, ${L("data", "Eigene Messdaten auswerten")}.</p>
  ${more([330, "Energiesignatur aus dem Verbrauch"])}`},
{id: "w-messen", g: "wissen", t: "U-Wert und Haus selbst vermessen", k: "wärmeflussplatte thermometer logger drei thermometer methode iso 9869 nordwand messdauer sensor kalibrieren blower door wärmebild", b: `
  <h4>U-Wert einer Wand</h4>
  <p><b>Mit Wärmeflussplatte:</b> Die Platte klebt innen auf der Wand und misst den Wärmestrom. Zusammen mit den Temperaturen drinnen und draußen ergibt das den U-Wert.</p>
  <p><b>Mit drei Thermometern:</b> eines in der Raumluft, eines an der Wand innen, eines draußen. Je näher die Wand an der Raumtemperatur liegt, desto besser dämmt sie: U = 7,7 × (Raum − Wand) geteilt durch (Raum − draußen). Beispiel: 20 °C im Raum, 15 °C an der Wand, −5 °C draußen ergibt 7,7 × 5 / 25 = 1,5.</p>
  <p>Bei ungedämmten Wänden macht ein Messfehler von 0,3 K etwa 8 % aus, bei gedämmten mehr als ein Drittel. Dort braucht es die Platte.</p>
  <h4>Damit es stimmt</h4>
  <ul><li>Im Winter, mit mindestens 10 bis 15 K Unterschied zu draußen.</li>
  <li>An einer Nordwand ohne Sonne, einen Meter weg von Ecken, Fenstern und Heizkörpern, nicht hinter Möbeln.</li>
  <li>Mindestens drei Tage und Nächte, bei dicken Wänden ein bis zwei Wochen. Einzelne Ablesungen taugen nichts, weil die Wand Wärme speichert.</li>
  <li>Ganze Tage auswerten, nicht nur die Nächte.</li>
  <li>Fühler vorher eine Stunde in dasselbe Glas Wasser halten oder nebeneinanderlegen und die Unterschiede notieren.</li></ul>
  <h4>Das ganze Haus</h4>
  <p>Raumtemperatur, Außentemperatur und Heizleistung über zwei bis vier Winterwochen reichen, um Wärmeverlust und Trägheit zu schätzen. Eine Nachtabsenkung hilft dabei, weil sie das Haus einmal am Tag abkühlt.</p>
  <h4>Luftdichtheit</h4>
  <p>Ein Blower-Door-Test kostet einige hundert Euro und findet auch die Lücken. Am besten, bevor innen verkleidet wird.</p>
  <p class="h-tip">Auswerten: ${L("data", "Eigene Messdaten")}. Was das Messen bringt: ${L("range", "Wie sicher ist die Heizlast?")}</p>
  ${more([101, "U-Wert messen"], [331, "Hausmodell aus Messdaten"], [202, "Wärmebild lesen"])}`},
{id: "w-regeln", g: "wissen", t: "Normen und Gesetze, kurz erklärt", k: "gmodg geg gebäudeenergiegesetz din 4108 din en 12831 dvgw ta lärm denkmal nachrüstpflicht oberste geschossdecke 10 prozent regel vorschrift", b: `
  <p>Diese Namen tauchen in Ergebnissen und Hinweisen auf. Sie müssen keine davon lesen.</p>
  <div class="h-tab" tabindex="0"><table><thead><tr><th>Name</th><th>Worum es geht</th></tr></thead><tbody>
  <tr><td>GModG, früher GEG</td><td>Gebäudegesetz: höchste U-Werte, wenn ein Bauteil erneuert wird, Regeln für neue Heizungen, Dämmung von Rohren und oberster Decke</td></tr>
  <tr><td>DIN 4108-2</td><td>Mindestwärmeschutz, kein Schimmel (f<sub>Rsi</sub> mindestens 0,70), Hitze im Sommer</td></tr>
  <tr><td>DIN 4108-3</td><td>Tauwasser im Bauteil, Glaser-Verfahren</td></tr>
  <tr><td>DIN 68800-2</td><td>Holzschutz, Trocknungsreserve</td></tr>
  <tr><td>DIN EN 12831-1</td><td>Heizlast, Raum für Raum</td></tr>
  <tr><td>DIN EN 442</td><td>Normleistung von Heizkörpern</td></tr>
  <tr><td>DIN 1946-6</td><td>Lüftung von Wohnungen, Lüftungskonzept</td></tr>
  <tr><td>DIN EN ISO 7730</td><td>Behaglichkeit, PMV</td></tr>
  <tr><td>DVGW W 551</td><td>Warmwasser ohne Legionellen</td></tr>
  <tr><td>TA Lärm</td><td>erlaubter Schall beim Nachbarn</td></tr>
  <tr><td>TRGS 519</td><td>Arbeiten an Asbest, nur für Fachbetriebe</td></tr></tbody></table></div>
  <ul><li>Wer mehr als 10 % der Fläche eines Bauteils erneuert, etwa den Putz abschlägt, muss es auf den ${L("w-uwert", "U-Wert des Gesetzes")} dämmen.</li>
  <li>Am <b>Denkmal</b> sind Ausnahmen möglich. Vorher mit der Denkmalbehörde sprechen, das ist auch für die Förderung nötig.</li></ul>
  <p>Das Hauslabor prüft vereinfacht. Es ersetzt keinen Nachweis und keine Beratung zum Recht.</p>`},
{id: "w-rechnung", g: "wissen", t: "So rechnet das Hauslabor, und wie genau es ist", k: "modell annahmen genauigkeit grenzen simulation kalibriert python pyodide unsicherheit synthetisch testreferenzjahr", b: `
  <p>Es gibt zwei Rechenwege, deshalb können zwei Zahlen leicht verschieden sein:</p>
  <ul><li><b>Regler und Kennzahlen</b> rechnen sofort, mit einer Bilanz je Tag. Sie ist im Bestand an die genaue Rechnung angepasst.</li>
  <li><b>Fragen und Gebäudedatei</b> rechnen Raum für Raum und Stunde für Stunde, im Browser, mit der Python-Bibliothek dieses Projekts.</li></ul>
  <h4>Annahmen</h4>
  <ul><li>Bewohner und Geräte geben 3 W/m² Wärme ab. Dazu kommt die Sonne durch die Fenster.</li>
  <li>Geheizt wird überall auf die Normtemperatur, solange Sie nichts ändern.</li>
  <li>Warmwasser pauschal 12,5 kWh je m² und Jahr, außer im ${L("dhw", "eigenen Werkzeug")} dafür.</li>
  <li>CO₂ je kWh: Gas 0,24 kg, Strom 0,56 kg, wie im Gesetz.</li>
  <li>Das Wetter ist erfunden, aber typisch. Es ist kein Testreferenzjahr des Wetterdienstes für Ihren Ort.</li></ul>
  <h4>Wie genau?</h4>
  <div class="h-tab" tabindex="0"><table><thead><tr><th>Ergebnis</th><th>typische Unsicherheit</th></tr></thead><tbody>
  <tr><td>Heizlast mit U-Werten nach Baujahr</td><td>±15 bis 20 %</td></tr><tr><td>Heizlast mit bekannten Schichten</td><td>±10 %</td></tr>
  <tr><td>Verbrauch im Jahr</td><td>±30 %, ohne ${L("use", "Abgleich")}</td></tr><tr><td>Vergleich zweier Varianten</td><td>deutlich besser, weil sich Fehler aufheben</td></tr>
  <tr><td>Baukosten</td><td>±30 % und mehr, bis Angebote da sind</td></tr></tbody></table></div>
  <p>Für Entscheidungen reicht das meist. Vor dem Bauen gehört eine Fachplanung dazu, vor allem bei Feuchte, Statik, Brandschutz und Schall.</p>
  <p class="h-more">Zum Vertiefen, nicht nötig: ${NB(301, "Unsicherheit der Heizlast")}. Die Notebooks nehmen ein anderes Wetterjahr, ihre Heizwärme liegt deshalb einige Prozent neben der hier.</p>`},
// ---- reference ------------------------------------------------------------------------------------------------------
{id: "uwerte-baujahr", g: "rest", t: "U-Werte nach Baujahr", k: "tabelle pauschalwerte baualtersklasse bestand unsaniert wand dach fenster kellerdecke tür", b: `
  <p>Amtliche Pauschalwerte in W/(m²K) für Bauteile, die nie nachträglich gedämmt wurden. „Eigenes Haus anlegen“ nimmt sie von selbst. Wurde ein Bauteil später erneuert, zählt das Jahr der Erneuerung.</p>
  ${D.uwerte}
  <p>Die Werte liegen eher auf der sicheren Seite. Kennen Sie die Schichten, ist die ${L("werkstatt", "Aufbau-Werkstatt")} genauer. Quelle: Regeln zur Datenaufnahme im Wohngebäudebestand, 2020.</p>`},
{id: "materialien", g: "rest", t: "Materialien und Kennwerte", k: "tabelle stoffwerte wärmeleitfähigkeit rohdichte schlüssel dämmstoff mauerwerk putz holz folie", b: `
  <p>Alle Stoffe, die Werkstatt und Gebäudedatei kennen. Der Schlüssel unter dem Namen gehört in die ${L("datei-aufbauten", "Aufbauten der Gebäudedatei")}.</p>
  <ul><li><b>λ</b> in W/(mK): Wärmeleitfähigkeit, klein dämmt gut.</li><li><b>ρ</b> in kg/m³: Rohdichte. Schwere Stoffe speichern mehr Wärme.</li>
  <li><b>μ:</b> Widerstand gegen Wasserdampf, feucht / trocken. Bei Folien steht gleich der s<sub>d</sub>-Wert.</li></ul>
  <p>Fehlt Ihr Stoff, nehmen Sie einen mit ähnlichem λ und ähnlicher Dichte.</p>
  ${D.materialien}`},
// ---- the building file, from docs/gebaeudedatei.md ----------------------------------------------------------------------
...D.datei.map(t => ({...t, g: "datei", k: "yaml json schlüssel format gebäudedatei"})),
];
};
})();
