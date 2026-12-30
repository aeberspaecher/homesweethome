// Help of the Hauslabor: the texts about the page. The page shows them in a window beside the forms
// (hilfefenster.js), hilfe.html shows all of them for reading in a tab of its own. The help stands on its own:
// what a user must know is in here, never behind a link. The background is in hilfe_wissen.js, tables, diagrams
// and the reference of the building file come from scripts/make_hauslabor_hilfe.py (hilfe_daten.js). A topic has an id, a
// group, a title, search words that are not in the text, the place on the page it belongs to
// (at: id of an element, tool: a tool with a page of its own, open: ids of <details> to unfold) and its text.
// The group of a tool topic is also its group under "Planen": this is the only place that names it.
window.HILFE = (() => {
"use strict";
const NB = (n, t) => `<a href="../notebooks/${FILES[n]}.html" target="_blank">Notebook ${n} (${t})</a>`;
const FILES = {"001": "001_mein_haus_erfassen", "002": "002_faustregeln", "100": "100_schichtaufbau_u_wert", "101": "101_u_wert_messen", "110": "110_tauwasser_glaser", "111": "111_feuchte_ueber_die_jahre", "112": "112_schimmel_ursachen_finden", "113": "113_waesche_trocknen", "114": "114_holzdach_ueber_die_jahre", "120": "120_speichern_und_daempfen", "201": "201_waermebruecken_details", "202": "202_waermebild_lesen", "300": "300_heizlast", "301": "301_unsicherheit_der_heizlast", "302": "302_altbau_mit_dachgeschoss", "311": "311_sommerlicher_waermeschutz", "320": "320_luftdichtheit", "330": "330_energiesignatur", "331": "331_hausmodell_aus_messdaten", "340": "340_thermische_behaglichkeit", "400": "400_heizkreis_heizkurve", "401": "401_hydraulik_pumpen", "402": "402_heizkoerper_heizkreise", "403": "403_nachtabsenkung", "404": "404_strahlung_konvektion", "405": "405_fussbodenaufbau", "406": "406_wand_deckenheizung", "410": "410_waermepumpe_im_bestand", "411": "411_waermepumpe_und_pv", "412": "412_waermepumpe_abgleich", "413": "413_waermepumpe_wenig_aufwand", "415": "415_speicher_und_takten", "420": "420_lueftung_waermerueckgewinnung",
  "421": "421_lueftung_raum_fuer_raum", "422": "422_lueftungskonzept",
  "430": "430_trinkwarmwasser", "440": "440_heizungen_im_vergleich", "600": "600_sanierungsfahrplan", "610": "610_wirtschaftlichkeit_foerderung", "620": "620_dach_sanieren", "621": "621_keller_und_sockel", "622": "622_fachwerk_kerndaemmung"};
const L = (id, t) => `<a href="#hilfe=${id}" data-hilfe="${id}">${t}</a>`;

// groups of the planning tools: key, name, the question they answer
const TOOL_GROUPS = [["sanieren", "Sanieren", "Was lohnt sich am Haus, und in welcher Reihenfolge?"],
  ["heizen", "Heizen", "Welche Heizung passt, und wie läuft sie gut?"],
  ["sommer", "Sommer und Behaglichkeit", "Wo und wann ist es behaglich, und was hilft bei Hitze?"],
  ["feuchte", "Feuchte und Lüften", "Bleibt es trocken, oder droht Schimmel?"],
  ["messen", "Prüfen und Messen", "Wie gut passt die Rechnung zu Ihrem Haus?"],
  ["bericht", "Bericht", "Alles Gerechnete zum Ausdrucken."]];
const GROUPS = [["wie", "Wie geht das?"], ["wissen", "Verstehen: Haus, Heizung, Geld"], ["oben", "Haus und Umbauen"], ["planen", "Fragen"], ...TOOL_GROUPS.map(([k, t]) => [k, {sanieren: "Umbauen: Fahrplan und kleine Hebel", heizen: "Heizung", bericht: "Bericht"}[k] || "Fragen: " + t]), ["haus", "Räume und Bauteile"], ["selbst", "Selbst eingeben"], ["rest", "Nachschlagen"], ["datei", "Gebäudedatei, Schlüssel für Schlüssel"]];
const TOPICS = [
// ---- how to ----------------------------------------------------------------------------------------------
{id: "start", g: "wie", t: "Erste Schritte", at: "haus", k: "anfangen einführung überblick", b: `
  <p>Das Hauslabor hat fünf Ansichten. Am Handy stehen sie unten, am Rechner links.</p>
  <ul><li><b>Haus:</b> oben die Angaben zu Haus, Heizung, Klima und Preisen, darunter Kennzahlen und Warnungen, dann Räume, Bauteile und Jahr.</li>
  <li><b>Umbauen:</b> Regler ziehen und die Wirkung sofort sehen, dazu Werkstatt, Fahrplan, Varianten und Kosten.</li>
  <li><b>Heizung:</b> Heizkörper, Abgleich, Pumpe, Wärmepumpe und Warmwasser, auch ${L("heizung-pdf", "als eigenes PDF")}.</li>
  <li><b>Fragen:</b> Jede Frage hat eine eigene Seite. Hier rechnet die Bibliothek das Haus Raum für Raum, das dauert etwas länger.</li>
  <li><b>Bericht:</b> alles Gerechnete zum Ausdrucken.</li></ul>
  <ol><li>Wählen Sie unter „Haus“ mit „Haus wechseln oder anlegen“ ein Beispielhaus, das Ihrem ähnelt, oder ${L("eigenes-haus", "legen Sie Ihr eigenes an")}.</li>
  <li>Klicken Sie unter „Umbauen“ auf „Neue Fenster“ oder „Rundum saniert“, oder ziehen Sie einen Regler. Heizlast, Heizwärme, Kosten und CO₂ ändern sich mit.</li>
  <li>Gefällt Ihnen eine Einstellung, ${L("varianten", "speichern Sie sie als Variante")}.</li>
  <li>Öffnen Sie dann den ${L("plan", "Sanierungsfahrplan")} oder eine der Fragen und klicken Sie auf „Rechnen“.</li></ol>
  <p>Oben steht immer das geladene Haus, daneben führt ‹ zurück zur Ansicht. Die Zurück-Taste des Browsers geht auch.</p>
  <p>Hinter jedem <b class="h-q">?</b> steht die Hilfe zu dieser Stelle. Das Fenster bleibt offen, während Sie weiterarbeiten. Sie brauchen dazu nichts anderes: Auch die ${L("w-energie", "Grundlagen")}, ${L("uwerte-baujahr", "Tabellen")} und ${L("begriffe", "Begriffe")} stehen hier.</p>`},
{id: "eigenes-haus", g: "wie", t: "Eigenes Haus anlegen", at: "quick-box", open: ["quick-box"], k: "anbau neu baujahr öffnen laden yaml json beispielhaus kopie", b: `
  <p>Alle Häuser stehen auf der Seite „Häuser“. Sie öffnet sich unter „Haus“ mit „Haus wechseln oder anlegen“ und mit einem Tipp auf den Namen am oberen Rand.</p>
  <p>Es gibt drei Wege. Der erste reicht für den Anfang.</p>
  <ol><li><b>In zwei Minuten:</b> „+ Neues Haus“ aufklappen, Baujahr, Länge, Tiefe und Geschosse eintragen, dann „Haus anlegen und rechnen“. U-Werte kommen pauschal aus dem Baujahr. Es entsteht ein Raum je Geschoss. Für einen Anbau das Häkchen setzen, eine Skizze zeigt seine Lage.</li>
  <li><b>Vorhandene Datei:</b> „Datei öffnen“ daneben nimmt YAML und JSON.</li>
  <li><b>Raum für Raum:</b> Ein ähnliches Beispielhaus kopieren und seine ${L("editor", "Gebäudedatei")} ändern. Das ist der Weg für Dachschrägen, einzelne Zimmer und genaue Schichten.</li></ol>
  <p>Das Haus steht danach unter „Meine Häuser“ und ist ausgewählt.</p>
  <p class="h-tip">Maße sind Außenmaße. So nehmen Sie sie auf: ${L("aufnehmen", "Haus ausmessen")}. Was in der Wand steckt: ${L("bauteile-erkennen", "Alte Bauteile erkennen")}.</p>`},
{id: "bypass", g: "wie", t: "Heizkörper an den Bypass eines Hahnblocks hängen", tool: "hb", at: "hf-box", open: ["hf-box"], k: "heizkreis einrohr einrohrventil steigleitung obergeschoss kreislauf anhängen verbinden", b: `
  <p>Ein Einrohr-Hahnblock lässt nur einen Teil des Wassers durch seinen Heizkörper. Der Rest läuft durch den Bypass weiter und kann zum Beispiel das nächste Geschoss versorgen.</p>
  <p><b>Das Wichtigste:</b> Im Formular ist die Reihenfolge das Rohr. Alles, was im selben Strang <em>nach</em> dem Hahnblock steht, hängt an seinem Bypass. In der Skizze kann man nichts anklicken oder ziehen, sie zeichnet nur mit.</p>
  <img class="h-schema" src="schema_hahnblock.svg" alt="Hydraulikschema: Im 1. Obergeschoss sitzt ein Heizkörper am Hahnblock, der Bypass speist zwei Heizkörper im 2. Obergeschoss">
  <p>Beispiel: Ein Heizkörper im 1. Obergeschoss sitzt am Hahnblock, der Bypass speist das 2. Obergeschoss.</p>
  <ol><li>Unter „Heizung“ den „Hydraulischen Abgleich“ öffnen und „Heizkörper und Stränge eintragen“ aufklappen.</li>
  <li>Stehen die Heizkörper schon in einem anderen Strang, dort mit ✕ löschen. Sonst zählen sie doppelt.</li>
  <li>Im Heizkreis der Heizkörper auf „Weiteren Strang anlegen“ klicken und ihm einen Namen geben, etwa „Hahnblock und 2. OG“.</li>
  <li>In der ersten Zeile den Raum im 1. OG wählen und „Anschluss“ auf „Hahnblock“ stellen. „Anteil Heizkörper“ und „kvs Hahnblock“ stehen im Datenblatt, voreingestellt sind übliche Werte.</li>
  <li>Mit „+ Heizkörper ans Ende“ die Heizkörper im 2. OG anfügen und bei jedem den Raum prüfen.</li>
  <li>„Übernehmen und rechnen“ klicken.</li></ol>
  <p>Hängen die Heizkörper schon richtig hintereinander in einem Strang, genügt es, beim ersten „Anschluss“ umzustellen.</p>
  <h4>Was nicht geht</h4>
  <ul><li>Ein <b>eigener Heizkreis</b> mit Pumpe oder Mischer am Bypass. Heizkreise beginnen immer am Gerät oder an der Weiche. Was am Bypass hängt, gehört zum selben Heizkreis.</li>
  <li>Ein Hahnblock als letzter im Strang. Dahinter muss mindestens ein Heizkörper kommen.</li>
  <li>Ein Hahnblock an einer Fußboden-, Wand- oder Deckenheizung oder in einem Strang mit Tichelmann-Rücklauf.</li></ul>
  <p class="h-tip">Hat Ihre Anlage zusätzlich eine Weiche, setzen Sie oben im Formular das Häkchen. Was sie tut, steht unter ${L("w-hydraulik", "Wie das Wasser fließt")}.</p>`},
{id: "einrohr", g: "wie", t: "Einrohrheizung eintragen und verstehen", tool: "hb", at: "hf-box", open: ["hf-box"], k: "einrohrring ring bypass spreizung letzte heizkörper kalt fertighaus", b: `
  <p>Bei einer Einrohrheizung hängen alle Heizkörper nacheinander an einem einzigen Rohr. Jeder gibt sein abgekühltes Wasser in dasselbe Rohr zurück, der nächste bekommt also kühleres.</p>
  <ol><li>Im Strang bei „Rücklauf“ <b>Einrohrring (nur ein Rohr)</b> wählen.</li>
  <li>Die Heizkörper in der Reihenfolge des Wassers eintragen, dazu die Länge des Rohrs vom letzten zurück zum Gerät.</li>
  <li>Am Heizkörper steht der Anteil des Wassers, der durch ihn fließt. Üblich sind 30 bis 50 %, im Zweifel 35 % lassen.</li></ol>
  <p><b>Lesen:</b> Mehr Spreizung heißt weniger Wasser und kältere letzte Räume, weniger Spreizung heißt viel mehr Pumpendruck. Zum Ansehen: das Beispielhaus „Fertighaus 1975“. Zum Unterschied der Bauarten: ${L("w-hydraulik", "Wie das Wasser fließt")}.</p>`},
{id: "heizkoerper", g: "wie", t: "Heizkörper und Stränge eintragen", tool: "hb", at: "hf-box", open: ["hf-box"], k: "formular heizkreis mischer weiche trennspeicher tichelmann fußbodenheizung rohr durchmesser kvs vorlauf rücklauf", b: `
  <p>Das Formular beschreibt Ihre Heizung so, wie das Wasser fließt. Hat das Haus noch keine Heizkörper, steht dort ein Vorschlag, den Sie ändern.</p>
  <ul><li><b>Heizkreis:</b> alles, was dieselbe Vorlauftemperatur bekommt. „Eigener Mischer“ ankreuzen, wenn er kühleres Wasser bekommt als die anderen, meist bei der Fußbodenheizung.</li>
  <li><b>Strang:</b> eine Leitung, an der Heizkörper hintereinander abzweigen. Tragen Sie sie in der Reihenfolge ein, in der das Wasser sie erreicht.</li>
  <li><b>Zeile:</b> eine Heizfläche mit Raum, Bauart und Größe. „Rohr davor“ ist die Länge seit der vorigen, „Rohr innen“ der Innendurchmesser. Schätzen ist erlaubt.</li></ul>
  <h4>Knöpfe</h4>
  <ul><li>↑ und ↓ verschieben die Zeile im Strang.</li><li>+ fügt darunter eine weitere Heizfläche ein, ✕ löscht sie.</li>
  <li>„Stränge für dieses Geschoss neu aufteilen“ passt die Stränge an, wenn das Gerät in einem anderen Geschoss stehen soll.</li>
  <li>„Neuer Vorschlag“ ersetzt alle Einträge durch geschätzte Plattenheizkörper.</li>
  <li>„Übernehmen und rechnen“ schreibt alles in die Gebäudedatei. Vorher ist nichts gespeichert. Aus einem Beispielhaus wird dabei ein eigenes Haus.</li></ul>
  <h4>Auswahlfelder</h4>
  <ul><li><b>Weiche oder Trennspeicher:</b> ankreuzen, wenn einer zwischen Gerät und Heizkreisen sitzt.</li>
  <li><b>Rücklauf:</b> im Zweifel „kehrt um“. Woran man Tichelmann erkennt, steht im Formular.</li>
  <li><b>Aufbau und Belag</b> bei der Fußbodenheizung: Daraus folgt, wie warm das Wasser sein muss. Teppich und Parkett brauchen wärmeres Wasser als Fliesen, eng verlegte Rohre kühleres. „Dünnschicht“ liegt auf dem alten Boden, „eingefräst“ in Nuten im alten Estrich, „Trockenbau“ hat Alubleche unter Trockenestrich. „Nicht bekannt“ rechnet mit 50 W/m² bei 35/28 °C. Zahlen dazu: ${L("w-flaeche", "Fußboden-, Wand- und Deckenheizung")}.</li>
  <li><b>Wand- und Deckenheizung:</b> Die Rohre liegen im Putz auf der Außenwand oder an der Decke des Raums. Liegen sie auf einer Innenwand, gehört in der Gebäudedatei <code>assembly: innenwand</code> dazu, also der Name dieser Wand. An einer ungedämmten Außenwand geht viel Wärme verloren.</li>
  <li><b>Anschluss:</b> fast immer „Zweirohr“. Zum Hahnblock siehe ${L("bypass", "Heizkörper an den Bypass hängen")}.</li></ul>
  <p class="h-tip">Ein Raum darf mehrere Heizkörper haben, dann hat er mehrere Zeilen. Typ und Leistung erkennen: ${L("w-heizkoerper", "Heizkörper, Vorlauf und Heizkurve")}. Rohr messen: ${L("werte-finden", "Wo steht welcher Wert?")}</p>`},
{id: "haeuser", g: "wie", t: "Häuser wechseln, umbenennen, kopieren, löschen", at: "haeuser", k: "auswahl laden verwalten meine häuser beispielhaus kopie name", b: `
  <p>Die Seite „Häuser“ öffnet sich unter „Haus“ mit „Haus wechseln oder anlegen“ und mit einem Tipp auf den Namen am oberen Rand.</p>
  <ul><li><b>Wechseln:</b> ein Haus antippen. Alles auf der Seite rechnet dann damit. Die Regler, die Heizung und das Klimajahr merkt sich das Hauslabor je Haus.</li>
  <li><b>Umbenennen, kopieren, sichern, löschen:</b> auf ⋯ neben dem Haus tippen. Eine Kopie bekommt auch Varianten, Raumtemperaturen und die Angaben in den Formularen mit. Löschen fragt noch einmal nach.</li>
  <li><b>Beispielhäuser</b> bleiben, wie sie sind. Zum Anpassen „Kopieren“ antippen, die Kopie steht dann unter „Meine Häuser“. Das rechnet etwa zehn Sekunden.</li></ul>`},
{id: "speichern", g: "wie", t: "Speichern, sichern, weitergeben", at: "haeuser", k: "daten datenschutz backup export gerät handy browser privat link pdf", b: `
  <p>Eigene Häuser speichert der Browser von selbst. Alles bleibt auf diesem Gerät. Niemand sonst sieht Ihr Haus. Auf einem anderen Gerät ist es deshalb auch nicht da, und wer die Browserdaten löscht, löscht das Haus mit.</p>
  <ul><li><b>Haus sichern oder mitnehmen:</b> unter „Haus“ auf „Als Datei sichern“ klicken. Die Datei heißt wie das Haus. Am anderen Gerät auf der Seite „Häuser“ mit „Datei öffnen“ laden. Neben jedem eigenen Haus steht, ob es seit der letzten Änderung gesichert ist.</li>
  <li><b>Regler, Varianten, eigene Raumtemperaturen, die Angaben in den Formularen und der Abgleich mit dem Verbrauch</b> stehen nicht in der Datei.</li>
  <li><b>Einstellung verschicken:</b> „Link kopieren“ bei den Varianten. Das geht nur mit Beispielhäusern.</li>
  <li><b>Ergebnisse als PDF:</b> der ${L("report", "Bericht")}.</li></ul>`},
// ---- top ---------------------------------------------------------------------------------------------------
{id: "regler", g: "oben", t: "Regler und Kennzahlen", at: "umbauen", k: "hausschnitt u-wert luftwechsel raumtemperatur vorlauf gas wärmepumpe klimajahr preis wärmerückgewinnung co2 heizlast heizwärme", b: `
  <p>Der Hausschnitt zeigt, wie viel Wärme am kältesten Tag durch welches Bauteil geht. Je dicker der Pfeil, desto mehr.</p>
  <h4>Einstellen</h4>
  <ul><li><b>Heizung und Klimajahr</b> stehen ganz oben unter „Haus“. Sie gelten für alle Kennzahlen, das Klimajahr auch für die Fragen. Wer die Heizung wechselt, stellt damit auch Abgleich, Warmwasser und kleine Hebel um. Dieselbe Auswahl steht unter „Heizung“, das Klimajahr auch bei „Wärme und Jahr“.</li>
  <li><b>Knöpfe</b> wie „Dach gedämmt“ stellen mehrere Regler auf einmal. „Bestand“ führt zurück.</li>
  <li><b>U-Werte:</b> kleiner heißt besser gedämmt. Wie viele Zentimeter Dämmung das sind, steht bei den ${L("bauteile", "Bauteilen")}.</li>
  <li><b>Luftwechsel:</b> wie oft je Stunde frische Luft das Haus füllt. Mit dem Häkchen für die Lüftungsanlage holt sie 80 % der Wärme zurück.</li>
  <li><b>Vorlauf bei Normkälte:</b> zählt nur für die Wärmepumpe. Je kühler das Heizwasser, desto weniger Strom.</li>
  <li><b>Leere Nachbarhäuser:</b> erscheint nur bei Reihenhäusern. Solange nebenan geheizt wird, verliert die Trennwand keine Wärme. Fahrplan und Fragen rechnen mit dem, was in der Gebäudedatei steht (<code>to: neighbour</code>, für ein leeres Haus mit <code>b_u: 0.7</code>).</li>
  <li><b>Preise:</b> stehen unter „Haus“ im Kasten „Energiepreise“ und gelten überall. Beim Gas zählt der Preis von der Rechnung. Er gilt je kWh Brennwert, die Seite rechnet ihn auf den Heizwert um. Strom hat zwei Preise: Haushaltsstrom für Pumpen und Geräte, Wärmepumpenstrom für die Wärmepumpe. Wer nur einen Vertrag hat, setzt das Häkchen „Ein Strompreis für Haushalt und Wärmepumpe“.</li>
  <li><b>„Diese Einstellung im Fahrplan rechnen“</b> übernimmt die Regler als Maßnahmen in den ${L("plan", "Sanierungsfahrplan")}.</li></ul>
  <h4>Ablesen</h4>
  <ul><li><b>Leiste am oberen Rand:</b> Sie nennt immer das geladene Haus und ob es im Bestand gezeigt wird oder die Regler geändert sind. Antippen führt zur Seite „Häuser“.</li>
  <li><b>Heizlast:</b> Leistung am kältesten Tag, danach richtet sich die Größe der Heizung.</li>
  <li><b>Heizwärme:</b> was die Räume in einem Jahr brauchen, ohne Warmwasser.</li>
  <li><b>Energiekosten und CO₂:</b> mit Warmwasser. Darunter steht der Unterschied zum Bestand.</li></ul>
  <p class="h-tip">Die Regler ändern nichts an Fahrplan und Fragen. Dort zählt die Gebäudedatei.</p>`},
{id: "hinweise", g: "oben", t: "Warnungen und Hinweise", at: "hw-title", k: "warnung schimmel asbest förderung gesetz pflicht denkmal balkenkopf fehler achtung problem", b: `
  <p>Das Hauslabor prüft das Haus und Ihre Einstellung auf typische Fallen beim Sanieren. Die Liste ändert sich mit jedem Regler. Ein Klick auf eine Zeile zeigt, was das Problem ist und was Sie tun können.</p>
  <ul><li><b>Achtung:</b> Es droht ein Schaden, oder ein Raum wird nicht warm.</li>
  <li><b>Vorher klären:</b> Das sollte geklärt sein, bevor Sie etwas beauftragen.</li>
  <li><b>Tipp:</b> spart Geld oder Ärger.</li></ul>
  <p>„Schon im Bestand“ heißt: Das gilt auch, wenn Sie nichts ändern. Einen neuen Aufbau aus der ${L("werkstatt", "Werkstatt")} prüft die Liste, sobald Sie ihn ins Haus übernehmen. Dämmen Sie dort innen, folgen die Hinweise zur Innendämmung.</p>
  <p class="h-tip">Mit <code>year: 1965</code> in der ${L("editor", "Gebäudedatei")} kennt die Prüfung das Baujahr und kann vor Asbest warnen. „Eigenes Haus anlegen“ trägt es selbst ein. Keine Liste ist vollständig, sie ersetzt keine Fachplanung.</p>`},
{id: "verluste", g: "oben", t: "Wohin die Wärme geht, Heizwärme je Monat", at: "t-bars", k: "balken transmission lüftung monat", b: `
  <p>Links steht für jedes Bauteil, wie viel Wärme es am kältesten Tag verliert, das größte zuerst. Dort lohnt sich der erste Blick. Rechts steht die Heizwärme je Monat in MWh.</p>
  <p>Beides folgt den Reglern unter „Umbauen“. Mit der Wärmepumpe steht unter den Monaten auch die Jahresarbeitszahl und ab welcher Arbeitszahl Strom so teuer ist wie Gas.</p>`},
{id: "jahr", g: "oben", t: "Das Jahr in Stunden und Behaglichkeit", at: "j-title", k: "simulation temperatur sommer behaglichkeitsfeld feuchte überhitzung", b: `
  <p>Hier ist das Haus Stunde für Stunde durch ein Jahr gerechnet, und zwar im Bestand.</p>
  <ul><li><b>Oben:</b> Heizwärme je Tag. Grau ist der Bestand, die rote Linie Ihre Einstellung.</li>
  <li><b>Darunter:</b> außen (blaues Band), Mittel der Räume (schwarz) und der wärmste Raum (rot). Über der gestrichelten Linie ist es nach DIN 4108-2 zu warm.</li>
  <li><b>Tabelle:</b> dasselbe Haus im kühlen, mittleren und milden Klimajahr.</li>
  <li><b>„Behaglichkeit aus Temperatur und Feuchte“</b> aufklappen: Je dunkler ein Kästchen, desto mehr Stunden. Im grünen Feld fühlen sich die meisten wohl. Warum, steht unter ${L("w-wohl", "Wann ein Raum behaglich ist")}.</li></ul>
  <p class="h-tip">Was Sonnenschutz und Nachtlüftung bringen, rechnet ${L("summer", "Sommerhitze")}. Jeden Raum einzeln zeigt ${L("comfort", "Behaglichkeit nach Raum und Zeit")}.</p>`},
{id: "varianten", g: "oben", t: "Varianten vergleichen", at: "v-name", k: "speichern laden link teilen", b: `
  <ol><li>Unter „Umbauen“ die Regler einstellen.</li><li>Einen Namen eintippen und auf „Einstellung speichern“ klicken.</li><li>Nächste Einstellung wählen und wieder speichern. Die Tabelle stellt alle nebeneinander.</li></ol>
  <p>„Laden“ stellt die Regler zurück, ✕ löscht die Variante. Varianten gehören zu dem Haus, das gerade gewählt ist. „Link kopieren“ verpackt die aktuelle Einstellung in einen Link, bei eigenen Häusern geht das nicht.</p>`},
{id: "kosten", g: "oben", t: "Kosten über die Jahre", at: "k-inv", k: "amortisation investition förderung co2-preis teuerung", b: `
  <p>Lohnt sich Ihre Einstellung? Grau ist der Bestand mit Gaskessel, rot Ihre Einstellung samt Investition. Wo Rot unter Grau fällt, hat sie sich bezahlt gemacht.</p>
  <ol><li>Unter „Umbauen“ die Regler einstellen, unter „Haus“ Heizung und Preise für Gas, Strom und CO₂.</li><li>Investition und Förderung eintragen.</li><li>Preissteigerung und Zahl der Jahre wählen.</li></ol>
  <p>Die Investition müssen Sie selbst eintragen, sie folgt nicht aus den Reglern. Kosten je Maßnahme schätzt der ${L("plan", "Sanierungsfahrplan")}.</p>`},
// ---- planning tools ------------------------------------------------------------------------------------------
{id: "planen", g: "planen", t: "So funktionieren die Fragen", at: "fragen", k: "werkzeuge python laden saniert heute", b: `
  <p>Frage antippen oder oben danach suchen. Angaben prüfen, dann den Knopf darunter drücken. Beim ersten Mal lädt die Seite Python, etwa 30 MB. Am Handy also besser im WLAN.</p>
  <ul><li><b>Gerechnet wird:</b> „Haus heute“ oder „Haus nach den Maßnahmen“. Die Zeile mit dem blauen Strich nennt Haus, Maßnahmen und Klimajahr und was hier nicht mitzählt. Über jedem Ergebnis und im Bericht steht dieselbe Zeile noch einmal, so wie sie beim Rechnen galt. Mit den Maßnahmen sind die Häkchen im ${L("plan", "Sanierungsfahrplan")} gemeint. So sehen Sie etwa, welche Wärmepumpe nach der Sanierung passt.</li>
  <li>Ändern Sie eine Angabe, bleibt das alte Ergebnis blass stehen, bis Sie neu rechnen.</li>
  <li>Ihre Angaben bleiben für jedes Haus in diesem Browser gespeichert, auch nach dem Neuladen. Die Ergebnisse rechnen Sie dann neu.</li>
  <li>Es zählt die Gebäudedatei, nicht die Regler. „Diese Einstellung im Fahrplan rechnen“ unter „Umbauen“ macht aus den Reglern und aus Bauteilen der Aufbau-Werkstatt Maßnahmen. Wählen Sie dann „nach den Maßnahmen“, rechnen auch die anderen Werkzeuge damit.</li></ul>`},
{id: "plan", g: "sanieren", t: "Sanierungsfahrplan", tool: "plan", k: "maßnahmen reihenfolge förderung isfp beg kfw kosten", b: `
  <p>Welche Maßnahme bringt was, was kostet sie, und in welcher Reihenfolge?</p>
  <ol><li>Maßnahmen anhaken, Zielwerte und Kosten prüfen. Die Kosten sind grobe Annahmen, Angebote sind besser.</li>
  <li>Eine denkmalgeschützte Fassade (<code>protected: true</code> in der Gebäudedatei) dämmt der Fahrplan mit Calciumsilikat von innen. Ob die Wand dahinter trocken bleibt, zeigt ${L("inner", "Innendämmung über Jahre")}. Kastenfenster lassen sich aufarbeiten statt tauschen. Zum Ansehen: das Beispielhaus „Stadthaus 1905“.</li>
  <li>Mit ↑ und ↓ sortieren und auf „Fahrplan rechnen“ klicken.</li>
  <li>Oder „Beste Reihenfolge suchen“: Das geht mit zwei bis sechs Maßnahmen und sortiert die Tabelle um.</li></ol>
  <p><b>Lesen:</b> Jede Zeile zeigt das Haus, nachdem auch dieser Schritt erledigt ist. Die farbige Tabelle nennt den Vorlauf, den jeder Raum braucht. Der höchste Wert einer Spalte bestimmt ihn für das ganze Haus. Braucht am Ende nur ein Raum viel mehr als die anderen, steht das darüber: Dort lohnt ein größerer Heizkörper.</p>
  <p>Gas- und Strompreis gelten überall auf der Seite, egal wo Sie sie ändern. Der CO₂-Preis steht unter „Haus“ bei „Energiepreise“. „Mit iSFP“ heißt, dass ein geförderter individueller Sanierungsfahrplan vorliegt.</p>
  <p class="h-tip">Hintergrund: ${L("w-massnahmen", "Welche Maßnahme, in welcher Reihenfolge?")} und ${L("w-geld", "Kosten und Förderung")}.</p>`},
{id: "heizung-pdf", g: "heizen", t: "Heizung als PDF", at: "heizen", k: "export drucken heizungsbauer angebot hydraulikschema strangschema ventilwerte pumpeneinstellung heizungsbericht", b: `
  <p>Nur die Heizung, ohne den Rest des Hauses, zum Beispiel für ein Angebot.</p>
  <ol><li>Unter „Heizung“ die Teile rechnen, die ins PDF sollen, etwa ${L("wpa", "Wärmepumpe auslegen")} oder ${L("wpv", "Wärmepumpen vergleichen")}.</li>
  <li>Unten bei „Heizung als PDF“ abwählen, was nicht hinein soll.</li>
  <li>Auf „Heizung als PDF“ klicken und im Druckdialog „Als PDF speichern“ wählen.</li></ol>
  <p>Hydraulikschema, ${L("hb", "hydraulischer Abgleich")} und Pumpeneinstellung sind immer dabei. Fehlt der Abgleich noch, rechnet die Seite ihn dabei. Hat sich eine Angabe geändert, fällt das veraltete Ergebnis heraus, bis Sie neu rechnen.</p>
  <p class="h-tip">Ohne eingetragene Heizkörper rechnet die Seite mit einem Vorschlag. Für Ventilwerte, die stimmen, ${L("heizkoerper", "tragen Sie Ihre ein")}.</p>`},
{id: "heat", g: "heizen", t: "Heizungen im Vergleich", tool: "heat", k: "gaskessel wärmepumpe hybrid pellets fernwärme heizungstausch kfw 458 förderung biotreppe co2-preis amortisation lohnt", b: `
  <p>Der alte Kessel muss raus. Was kostet welche neue Heizung in Ihrem Haus über die Jahre, und wie viel CO₂ verursacht sie?</p>
  <ol><li>Heizungen ankreuzen, die infrage kommen. Fernwärme nur, wenn es ein Netz gibt.</li>
  <li>Anschaffung, Wartung und Preise prüfen. Voreingestellt sind grobe Richtwerte für ein Einfamilienhaus, Angebote sind besser. Größere Heizkörper für die Wärmepumpe rechnet das Werkzeug selbst dazu.</li>
  <li>Angaben zur Förderung wählen und auf „Heizungen vergleichen“ klicken.</li></ol>
  <p><b>Lesen:</b> Im Balken ist hell die Anschaffung nach Förderung, kräftig der Betrieb. Im Liniendiagramm hat sich die teurere Heizung bezahlt gemacht, sobald ihre Linie die andere kreuzt. „Summe je nach CO₂-Preis“ zeigt die Spanne vom niedrigen bis zum hohen Szenario.</p>
  <ul><li><b>Gaskessel:</b> bekommt keine Förderung und muss ab 2029 einen wachsenden Anteil Biogas verbrennen.</li>
  <li><b>Gas-Hybrid:</b> Eine kleine Wärmepumpe heizt fast immer, der Kessel hilft bei Kälte. Die Heizkörper bleiben, wie sie sind.</li>
  <li><b>Antrag:</b> Klimabonus und Kostengrenze sinken ab Februar 2027 jedes halbe Jahr. Erst den Antrag stellen, dann den Auftrag fest erteilen.</li>
  <li><b>Wärmepumpe aus der EU:</b> Für andere soll die Förderung 2027 um 15 Punkte sinken. Gerechnet wird mit dem 1. Juli 2027, das ist erst ein Entwurf.</li></ul>
  <p>Mit „nach den Maßnahmen“ sehen Sie den Vergleich im sanierten Haus. Die Sanierung selbst ist in den Summen nicht enthalten.</p>
  <img class="h-schema" src="schema_hybrid.svg" alt="Hydraulikschema der Gas-Hybridheizung: Die Wärmepumpe wärmt den Rücklauf vor, der Gaskessel heizt nach">
  <p class="h-tip">Größe, Schall und Strom der Wärmepumpe: ${L("hp", "Wärmepumpe und PV")}. Hintergrund: ${L("w-kessel", "Gas, Hybrid, Pellets, Fernwärme")} und ${L("w-geld", "Kosten und Förderung")}.</p>`},
{id: "wpv", g: "heizen", t: "Wärmepumpen vergleichen", tool: "wpv", k: "bosch compress 5800i lambda lg nibe panasonic vaillant viessmann wolf datenblatt cop jahresarbeitszahl takten starts laufzeit pufferspeicher puffer heizwasser trennspeicher reihe warmwasserspeicher trinkwasser bivalenzpunkt heizstab eigene gerät yaml laden kennlinie hersteller", b: `
  <p>Wie viel Strom brauchen echte Geräte in diesem Haus, und welches ist zu klein oder zu groß?</p>
  <ol><li>„Geräte vergleichen“ klicken. Gezeigt werden mitgelieferte Geräte, deren Leistung und Vorlauf zum Haus passen, und alle eigenen. Reicht nur der Vorlauf nicht, steht das Gerät mit diesem Grund unter dem Ergebnis.</li>
  <li>In der Tabelle ein Gerät ansehen: Dann steht im Diagramm, wann seine Leistung reicht und wann es taktet.</li>
  <li>„Mit diesem Gerät auslegen“ trägt es bei ${L("wpa", "Wärmepumpe auslegen")} ein.</li></ol>
  <h4>Zwei Speicher, zwei Aufgaben</h4>
  <ul><li><b>Pufferspeicher (Heizwasser):</b> Wasser aus dem Heizkreis. Er macht die Läufe länger, wenn das Gerät taktet: Doppelt so viel Wasser heißt halb so viele Starts. Dafür verliert er etwas Wärme.</li>
  <li><b>Warmwasserspeicher (Trinkwasser):</b> Wasser für Dusche und Hähne. Auf das Takten beim Heizen hat er keinen Einfluss.</li>
  <li><b>In Reihe oder parallel:</b> Im Rücklauf kostet der Puffer kaum Strom. Als Trennspeicher mischt er oft Vor- und Rücklauf, dann muss die Wärmepumpe heißer laufen.</li>
  <li><b>Sternchen am Gerät:</b> Die kleinste Leistung ist geschätzt, die Starts sind dann nur ein Anhalt.</li></ul>
  <h4>Eigene Wärmepumpe laden</h4>
  <ul><li>„Eigene Wärmepumpe laden“ aufklappen. In der Vorlage die Werte aus dem Datenblatt eintragen oder eine Datei öffnen.</li>
  <li><b>Prüfpunkte:</b> A−7/W35 heißt −7 °C draußen und 35 °C Vorlauf. Dazu gehören der COP und die Leistung, bei der er gemessen ist. Drei bis fünf Punkte genügen.</li>
  <li><b>Größte Leistung:</b> mindestens ein Wert bei Kälte. Die Nennleistung im Prospekt ist oft kleiner.</li>
  <li>Was fehlt, nimmt die Rechnung an und sagt es.</li></ul>
  <h4>Lesen</h4>
  <ul><li><b>Viel Heizstab:</b> Das Gerät ist zu klein, oder der Vorlauf ist höher, als es kann. Dann helfen größere Heizkörper mehr als ein größeres Gerät.</li>
  <li><b>Taktet oft:</b> Die kleinste Leistung ist größer als der Bedarf an milden Tagen. Das kostet etwas Strom und Lebensdauer.</li>
  <li><b>Kühles, mittleres, mildes Jahr:</b> derselbe Vergleich in den drei Klimajahren. Die übrigen Zahlen gelten für das oben gewählte Jahr.</li></ul>
  <img class="h-schema" src="schema_speicher.svg" alt="Hydraulikschema: Wärmepumpe mit Warmwasserspeicher für Trinkwasser und Pufferspeicher für Heizwasser im Rücklauf">
  <p class="h-tip">Unterschiede unter 5 % sagen nichts. Woher die Werte kommen, steht bei jedem Gerät. Zu COP, Takten und Speichern: ${L("w-waermepumpe", "Wärmepumpe verstehen")}. Alle Schlüssel einer eigenen Datei: ${L("datei-waermepumpe", "Datei einer eigenen Wärmepumpe")}.</p>`},
{id: "wpa", g: "heizen", t: "Wärmepumpe auslegen", tool: "wpa", k: "altbau bestand heizkörper tauschen größere vorlauftemperatur 55 grad senken niedertemperatur rohre trennspeicher pufferspeicher weiche mischer gerätegröße minimal förderung jaz r290 propan", b: `
  <p>Welche Eingriffe an der alten Heizung sind für eine Wärmepumpe wirklich nötig, und welche lohnen sich?</p>
  <ol><li>Zuerst die ${L("heizkoerper", "Heizkörper und Stränge eintragen")}. Ohne sie rechnet das Werkzeug mit einem Vorschlag, und dann sagt die Liste wenig über Ihr Haus.</li>
  <li>„Auslegung suchen“ klicken. Die Felder dürfen bleiben, wie sie sind. Wer schon ein Gerät im Blick hat, wählt es bei „Gerät“ aus; den Vergleich dazu macht ${L("wpv", "Wärmepumpen vergleichen")}.</li>
  <li>In der Liste einen Umbau ansehen. Darunter steht, was zu tun ist, Raum für Raum.</li>
  <li>Sind die Rohre verbastelt? Dann „Auch andere Rohrwege prüfen“ anhaken. Vorlauf, Heizkörper und Rohre werden zusammen gesucht. Das ist experimentell und kann einige Minuten dauern.</li>
  <li>„Als eigenes Haus übernehmen“ legt ein neues Haus mit dem Umbau an, etwa „Mein Haus, WP 55 °C“. Es ist sofort ausgewählt und in diesem Browser gespeichert, das bisherige Haus bleibt. Ein Kasten nennt den nächsten Schritt: ${L("hb", "Hydraulischer Abgleich")} rechnet Ventile und Pumpe dazu.</li></ol>
  <h4>So wird gesucht</h4>
  <ul><li><b>Heizkörper:</b> Für jeden Vorlauf bekommt jeder Raum den billigsten Eingriff, mit dem er warm wird: nichts, Verkleidung ab, Typ 22 oder 33 am selben Platz, breiterer Heizkörper. Wo ein dickerer Typ vorgeschlagen ist, steht dabei, welcher längere Heizkörper dasselbe leistet.</li>
  <li><b>Rohre und Pumpe:</b> Jede Lösung wird abgeglichen. Zu enge Rohre werden ersetzt. Ein Trennspeicher kommt nur dazu, wenn das Wasser oder der Druck sonst nicht reicht.</li>
  <li><b>Auswahl:</b> Übrig bleibt, was keine andere Lösung in Kosten und Strom zugleich schlägt.</li></ul>
  <h4>Lesen</h4>
  <ul><li><b>Kleinster Eingriff:</b> der billigste Umbau, mit dem der gewünschte Vorlauf reicht.</li>
  <li><b>Auf Dauer am günstigsten:</b> Umbau und Heizstrom zusammen über die betrachteten Jahre, bei jedem Vorlauf, den das Gerät schafft. Oft ist das nur der Heizkörper im Raum, der alle anderen aufhält.</li>
  <li><b>Bad:</b> Es braucht 24 °C und hat wenig Platz für Heizkörper. Darum steht dort auch, wie viel ein elektrischer Zusatz leisten müsste.</li>
  <li><b>Umbau und Wärmepumpe:</b> Preis des Geräts und Förderung kommen aus ${L("heat", "Heizungen im Vergleich")}. Der Umbau zählt bei der KfW zusammen mit der Wärmepumpe, bis zur Kostengrenze. Liste und Diagramm zeigen nur den Umbau, ohne Zuschuss.</li></ul>
  <p class="h-tip">Mit „nach den Maßnahmen“ sehen Sie, wie viele Heizkörper nach dem Dämmen bleiben dürfen. Hintergrund: ${L("w-waermepumpe", "Wärmepumpe verstehen")}.</p>`},
{id: "topo", g: "heizen", t: "Rohre neu ordnen (experimentell)", tool: "topo", k: "topologie verrohrung strang umhängen hahnblock weiche ausbauen steigstrang durchbruch decke rohrnetz verbastelt umbau einrohr zweirohr rohrweg", b: `
  <p>Sind die Heizkörper ungünstig angeschlossen? Das Werkzeug sucht eine bessere Verrohrung, die möglichst viele alte Rohre weiter nutzt. Es ist ein Versuch: Nehmen Sie das Ergebnis als Idee für das Gespräch mit dem Heizungsbauer.</p>
  <ol><li>Zuerst die ${L("heizkoerper", "Heizkörper und Stränge eintragen")}, in der Reihenfolge der Rohre. Einen Hahnblock und eine Weiche auch.</li>
  <li>„Heizung heute“ und „Heizung danach“ wählen. Sind es verschiedene, zählen Preis des neuen Geräts, Förderung und Wartung mit. Sie stehen in ${L("heat", "Heizungen im Vergleich")}. Sind es gleiche, zählt nur der Umbau.</li>
  <li>Eintragen, was Sie wissen: Wo steht das Gerät, wo gehen Rohre durch die Decke, was kann die Pumpe? Was leer bleibt, nimmt die Rechnung an.</li>
  <li>„Bessere Verrohrung suchen“ klicken. Das dauert etwa eine Minute.</li>
  <li>„Womit gerechnet ist“ lesen. Dort steht jede Annahme. Passt eine nicht, oben den richtigen Wert eintragen und neu rechnen.</li></ol>
  <h4>So wird gesucht</h4>
  <ul><li><b>Schritte:</b> Strang teilen, zwei Strangenden tauschen, einen Heizkörper umhängen, einen Strang von hinten speisen, Hahnblock durch T-Stücke ersetzen, Weiche aus- oder einbauen.</li>
  <li><b>Rohrwege:</b> Alte Rohre kosten fast nichts, neue nach Länge. Ein neuer Durchbruch ist teuer, neben alten Rohren durch die Decke zu gehen ist billig.</li>
  <li><b>Prüfung:</b> Jeder Heizkörper muss sein Wasser bekommen, kein Rohr darf rauschen, und die Pumpe muss es schaffen. Zu enge Rohre werden ersetzt.</li></ul>
  <h4>Lesen</h4>
  <ul><li><b>Heute, hergerichtet, neu:</b> Die mittlere Spalte zeigt, was allein Abgleich, richtige Einstellung und die nötigsten Rohre bringen. Der Unterschied zur letzten Spalte ist der Nutzen der neuen Verrohrung. Kommt eine Wärmepumpe, zeigt die mittlere Spalte sie an den alten Rohren.</li>
  <li><b>Heizleistung:</b> Wärme, die am kältesten Tag in den Räumen ankommt, bei gleichem Vorlauf vorher und nachher.</li>
  <li><b>Vorlauf heute:</b> Ohne Ihre Angabe rechnet das Werkzeug, als wäre die Heizung heute schon richtig eingestellt. Meist ist sie heißer, dann ist die Ersparnis größer.</li></ul>
  <p class="h-tip">Oft lautet die Antwort: Die alte Verrohrung ist gut genug. Dann genügt der ${L("hb", "Hydraulische Abgleich")}. Welcher Vorlauf sich mit einer Wärmepumpe lohnt, sucht ${L("wpa", "Wärmepumpe auslegen")}, auf Wunsch zusammen mit den Rohrwegen.</p>`},
{id: "hb", g: "heizen", t: "Hydraulischer Abgleich", tool: "hb", k: "wärmepumpe gaskessel therme brennwert kondensation rücklauf volumenstrom spreizung ventil kv voreinstellung restförderhöhe strangschema pumpe innengerät heizungspumpe betriebsart proportionaldruck konstantdruck weiche überströmventil", b: `
  <p>Bekommt jeder Heizkörper das Wasser, das er braucht? Das Werkzeug rechnet Vorlauf, Volumenströme, Ventile und Pumpe zusammen, mit Wärmepumpe oder Gaskessel.</p>
  <ol><li>Hat das Haus noch keine Heizkörper, rechnet das Werkzeug mit einem Vorschlag. Für echte Einstellwerte ${L("heizkoerper", "Heizkörper und Stränge eintragen")}.</li>
  <li>Wärmeerzeuger wählen: Wärmepumpe oder Gas-Brennwertkessel. Nach „Wärmepumpe auslegen“ und „Als eigenes Haus übernehmen“ ist die ausgelegte Wärmepumpe schon eingetragen. Spreizung und Restförderhöhe springen auf übliche Werte.</li>
  <li>Wählen, wo das Gerät steht. So lassen sich Geschosse vergleichen, ohne das Haus zu ändern.</li>
  <li>Den Rest dürfen Sie leer lassen. Mindestvolumenstrom und Restförderhöhe stehen im Datenblatt.</li></ol>
  <h4>Lesen</h4>
  <ul><li><b>Marken oben:</b> Rot heißt, daran scheitert es. Die Liste darunter sagt, was hilft.</li>
  <li><b>Strangschema:</b> Unter jedem Heizkörper stehen Volumenstrom und Ventilwert k<sub>v</sub>. Dicke Linien sind dicke Rohre. Gelb heißt enges Rohr oder kritisches Ventil.</li>
  <li><b>„Einstellwerte aller Ventile“</b> aufklappen: Mit dem k<sub>v</sub>-Wert findet man in der Tabelle des Herstellers die Voreinstellung.</li>
  <li><b>Gaskessel:</b> Unter etwa 49 °C Rücklauf kondensiert Wasserdampf aus dem Abgas, das ist der Brennwert. Der Wirkungsgrad bezieht sich auf den Heizwert und darf deshalb über 100 % liegen.</li></ul>
  <h4>Heizungspumpe einstellen</h4>
  <ul><li><b>Betriebsart:</b> Heizkörper meist Δp-v, Fußbodenheizung und Hahnblock Δp-c. Die Pumpe einer Wärmepumpe hält einen festen Volumenstrom.</li>
  <li><b>Einstellen auf:</b> der Wert für Display oder Drehknopf. Bei Δp-v ist er höher als die Förderhöhe im Betrieb.</li>
  <li><b>„zeigt etwa … W“:</b> was eine neue Pumpe mit dieser Einstellung etwa anzeigt, von wenig Wasser bis zum kältesten Tag. Damit prüfen Sie die Einstellung, wenn das Display nur Watt zeigt.</li>
  <li><b>Pumpe von heute:</b> Tragen Sie Förderhöhe und Watt ein, dann zeigt das Werkzeug, was eine zu starke Pumpe an Rücklauf, Brennwert und Strom kostet.</li>
  <li><b>Spreizung:</b> Die Wärmepumpe will viel Wasser und kühlen Vorlauf, bis der Pumpenstrom überwiegt. Der Brennwertkessel will wenig Wasser und kühlen Rücklauf.</li>
  <li><b>Weiche:</b> Fördert der Kessel mehr als die Heizkreise, läuft heißes Wasser in den Rücklauf. Fördert die Wärmepumpe weniger, muss sie heißer laufen.</li></ul>
  <p class="h-tip">Ein Heizkörper am Hahnblock: ${L("bypass", "so geht es")}. Hintergrund: ${L("w-hydraulik", "Wie das Wasser fließt")}.</p>`},
{id: "hp", g: "heizen", t: "Wärmepumpe und PV", tool: "hp", k: "photovoltaik batterie schall nachbar heizstab bivalenzpunkt jahresarbeitszahl eigenverbrauch autarkie", b: `
  <p>Welche Größe passt, was hört der Nachbar, und wie viel Strom kommt vom Dach?</p>
  <ul><li><b>Leistung bei A2/W35:</b> leer lassen, dann schlägt die Rechnung eine vor.</li>
  <li><b>Schallleistung nachts:</b> steht im Datenblatt. Mit Abstand, Aufstellung und Gebiet wird daraus der Pegel am Nachbarfenster.</li>
  <li><b>Photovoltaik, Batterie, Haushaltsstrom:</b> 0 eintragen, was es nicht gibt.</li><li><b>Haushaltsstrom, ct/kWh:</b> derselbe Preis wie unter „Haus“. Hier gilt er auch für die Wärmepumpe, weil Haus und Wärmepumpe an einem Zähler hängen.</li></ul>
  <p><b>Lesen:</b> Unter dem Bivalenzpunkt reicht die Wärmepumpe nicht mehr allein, dann hilft der Heizstab. Ist der Vorlauf höher als 55 °C, lohnt sich ein Blick auf den Raum, der ihn bestimmt.</p>
  <p class="h-tip">Was sich an Heizkörpern und Rohren ändern muss, zeigt ${L("wpa", "Wärmepumpe auslegen")}. Hintergrund: ${L("w-waermepumpe", "Wärmepumpe verstehen")} und ${L("w-pv", "Solarstrom und Batterie")}.</p>`},
{id: "dhw", g: "heizen", t: "Warmwasser und Zirkulation", tool: "dhw", k: "zirkulationspumpe legionellen speicher boiler zeitschaltuhr taster warmhalteverlust trinkwasser hygiene dusche rohre dämmen w 551", b: `
  <p>Wie viel Wärme verlieren Speicher und Rohre, wie lange muss die Pumpe laufen, und ist das Wasser heiß genug?</p>
  <ul><li><b>Speicher:</b> Die Klasse steht auf dem Energielabel. Genauer ist der Warmhalteverlust aus dem Datenblatt. Aus kWh je 24 Stunden werden Watt, wenn man mit 42 malnimmt.</li>
  <li><b>Leitung bis zum fernsten Hahn:</b> der einfache Weg, meist bis zur Dusche ganz oben. Den Rückweg der Zirkulation ergänzt die Rechnung.</li>
  <li><b>Zirkulationspumpe:</b> Eine kleine Pumpe am Speicher, die warmes Wasser im Kreis führt. Kommt an jedem Hahn sofort warmes Wasser, haben Sie wahrscheinlich eine.</li>
  <li><b>Zeitschaltuhr:</b> Stunden antippen, in denen die Pumpe läuft.</li></ul>
  <h4>Lesen</h4>
  <ul><li><b>Wohin die Wärme geht:</b> Blau kommt am Hahn an, Rot geht unterwegs verloren.</li>
  <li><b>Die Leitung über den Tag:</b> Steht die Pumpe, kühlt das Wasser im Rohr aus. Im grauen Band zwischen 25 und 45 °C vermehren sich Legionellen.</li>
  <li><b>Hygiene:</b> Rot heißt, eine Regel ist verletzt. Sparen Sie an Laufzeit und Dämmung, nicht an den 60 °C im Speicher.</li>
  <li><b>Was spart wie viel:</b> Jede Maßnahme allein gegen heute, der blaue Balken alle zusammen, die sich in 30 Jahren bezahlt machen.</li></ul>
  <p>Gas- und Strompreise gelten überall auf der Seite. Zirkulationspumpe und Heizstab rechnen mit dem Haushaltsstrom. Verluste in beheizten Räumen zählen im Winter als Heizwärme.</p>
  <p class="h-tip">Hintergrund: ${L("w-wasser", "Warmwasser, Zirkulation und Legionellen")}. Einen Sparduschkopf rechnen die ${L("hebel", "Kleinen Hebel")}.</p>`},
{id: "night", g: "heizen", t: "Nachtabsenkung je Heizkreis", tool: "night", k: "nachtabschaltung heizkurve vorlauf offset uhrzeit zeitprogramm absenken abschalten wirtschaftlichkeit sparen", b: `
  <p>Was spart es, einen Heizkreis nachts kühler zu fahren oder abzuschalten, und wird es morgens rechtzeitig warm?</p>
  <ol><li>Wärmeerzeuger wählen und die Zeit eintragen, vorgegeben sind 22:30 bis 5:30 Uhr.</li>
  <li>Hat das Haus noch keine Heizkörper, rechnet das Werkzeug mit einem Vorschlag. Besser vorher ${L("heizkoerper", "Heizkörper und Stränge eintragen")}.</li>
  <li>Unter „Regelung und Preise“ steht, was Ihr Regler sonst noch kann: morgens den Vorlauf anheben und in sehr kalten Nächten durchheizen.</li></ol>
  <h4>Lesen</h4>
  <ul><li><b>Vorschlag:</b> die Stufe, die am meisten spart, ohne dass ein Raum zu kalt oder zu spät warm wird. Die Tabelle vergleicht alle Stufen bis zum Abschalten, auf Wunsch auch Ihren eigenen Wert.</li>
  <li><b>„10 K kühler“:</b> Die Heizkurve dieses Heizkreises liegt nachts 10 K tiefer. Wie kühl die Räume werden, folgt aus Haus und Heizkörpern. Am Regler heißt das oft Absenkbetrieb. Manche Regler stellen stattdessen die Raumtemperatur ein, dort entspricht 1 K im Raum je nach Steilheit 2 bis 3 K im Vorlauf.</li>
  <li><b>Kälteste Stunde:</b> die tiefste Raumtemperatur im ganzen Jahr. Unter 16 °C steigt das Schimmelrisiko.</li>
  <li><b>Wieder warm:</b> wann alle Räume dieses Heizkreises wieder so warm sind wie ohne Absenkung, meist und an kühlen Tagen.</li>
  <li><b>Fußbodenheizung:</b> Der Estrich heizt stundenlang nach. Darum sinkt die Temperatur kaum, und es wird wenig gespart.</li></ul>
  <p class="h-tip">Wird es morgens zu spät warm, das Ende der Absenkung vorziehen. Hintergrund: ${L("w-nacht", "Speichern, Auskühlen, Nachtabsenkung")}.</p>`},
{id: "cold", g: "heizen", t: "Auskühlen und Aufheizen", tool: "cold", k: "heizungsausfall frost nachtabsenkung zeitkonstante", b: `
  <p>Wie lange bleibt es warm, wenn die Heizung ausfällt? Und lohnt sich die Nachtabsenkung?</p>
  <ul><li><b>Draußen:</b> Temperatur Tag und Nacht, ohne Sonne.</li><li><b>Nachts absenken um, von, bis:</b> Ihre Nachtabsenkung.</li></ul>
  <p><b>Lesen:</b> Links steht, wann es sich nur noch wie 16 °C anfühlt und wo nach drei Tagen Frost droht. Rechts steht, wie viel mehr Leistung die Heizung morgens braucht.</p>
  <p>Für einen Kessel zählt in der Jahrestabelle die Zeile „Heizwärme“, für eine Wärmepumpe „Strom der Wärmepumpe“. Dort bleibt von der Ersparnis oft wenig übrig.</p>
  <p class="h-tip">Hintergrund: ${L("w-nacht", "Speichern, Auskühlen, Nachtabsenkung")}.</p>`},
{id: "summer", g: "sommer", t: "Sommerhitze", tool: "summer", k: "überhitzung sonnenschutz rollladen nachtlüftung kelvinstunden", b: `
  <p>Wie heiß werden die Zimmer im ganzen Jahr, und was bringen Sonnenschutz und offene Fenster in der Nacht?</p>
  <ul><li><b>Sonnenschutz:</b> Je kleiner F<sub>c</sub>, desto weniger Sonne kommt durch. Außen hilft viel mehr als innen.</li>
  <li><b>Luftwechsel nachts:</b> gekippt etwa 1 bis 2, quer gelüftet bis 5 je Stunde.</li></ul>
  <p><b>Lesen:</b> Vier Balken je Raum: wie es ist, mit Sonnenschutz, mit Nachtlüftung, mit beidem. Die Länge ist die Hitze im Jahr in Kelvinstunden. Reicht ein Balken über die senkrechte Linie, ist es nach DIN 4108-2 zu viel.</p>
  <p class="h-tip">Hintergrund: ${L("w-sommer", "Hitze im Sommer: was hilft")}.</p>`},
{id: "week", g: "sommer", t: "Hitzewoche im Zimmer", tool: "week", k: "hitzewelle wärmebilanz holzfaser lehm speichermasse", b: `
  <p>Ein paar heiße, klare Tage hintereinander: Wie warm wird ein Zimmer, woher kommt die Hitze, und was hilft?</p>
  <ul><li><b>Zimmer:</b> für Verlauf und Wärmebilanz. „Das wärmste“ sucht die Rechnung selbst.</li>
  <li><b>Höchste und tiefste Temperatur, heiße Tage:</b> das Wetter der Hitzewelle.</li><li><b>Sonnenschutz und Luftwechsel nachts:</b> wie bei der ${L("summer", "Sommerhitze")}.</li></ul>
  <p><b>Lesen:</b> Rote Balken bringen Wärme ins Zimmer, blaue tragen sie hinaus. „Was hilft wie viel“ zeigt, um wie viel Grad jede Maßnahme das Maximum senkt. Die Tabelle nennt auch die Temperatur um 23 Uhr, wenn man schlafen will.</p>
  <p class="h-tip">Hintergrund: ${L("w-sommer", "Hitze im Sommer: was hilft")}.</p>`},
{id: "comfort", g: "sommer", t: "Behaglichkeit nach Raum und Zeit", tool: "comfort", k: "pmv ppd wohlfühlen gefühlte temperatur feuchte lüften luftwechsel karte teppich grundriss", b: `
  <p>Wann und wo ist es wie behaglich? Bewertet wird jede Stunde des Jahres in jedem beheizten Raum.</p>
  <ul><li><b>Streifen je Raum:</b> von links nach rechts das Jahr, von unten nach oben die Uhrzeit. Blau ist zu kühl, Rot zu warm, Grau behaglich.</li>
  <li><b>Grundrisse:</b> das ganze Haus zu einem Zeitpunkt. Tag und Uhrzeit mit den Reglern wählen oder in einen Streifen tippen. „Tag abspielen“ läuft einmal durch 24 Stunden.</li>
  <li><b>Zeigen:</b> statt der Behaglichkeit auch die gefühlte Temperatur oder die Feuchte.</li></ul>
  <p><b>Bewertung:</b> der Behaglichkeitswert PMV nach DIN EN ISO 7730 für jemanden, der still sitzt und sich zwischen T-Shirt und Pullover passend anzieht. Bis 0,5 ist es behaglich, bis 0,7 noch behaglich. Kalte Wände und Fenster zählen mit: Bei 20 °C Luft und 17 °C Wänden fühlt es sich wie 18,5 °C an. Auch die Heizung strahlt: eine Fußbodenheizung mit gut der Hälfte ihrer Wärme, ein Heizkörper vom Typ 22 mit einem Siebtel. Fürs Schlafen unter der Decke gilt das nicht.</p>
  <p><b>Lüften:</b> Jeder Raum tauscht seine Luft gleichmäßig mit draußen, Tag und Nacht, das ganze Jahr. Stoßlüften, Luft von Raum zu Raum und Abluft in Bad und Küche fehlen. Offene Fenster in Sommernächten gibt es nur, wenn Sie sie eintragen.</p>
  <p class="h-tip">Hintergrund: ${L("w-wohl", "Wann ein Raum behaglich ist")}. Ob das Lüften gegen Schimmel reicht, sagt ${L("air", "Lüftungskonzept")}.</p>`},
{id: "mould", g: "feuchte", t: "Schimmel an Ecken", tool: "mould", k: "wärmebrücke laibung balkon frsi 12,6", b: `
  <p>An Ecken, Fensterlaibungen und Decken ist die Wand innen kälter als in der Fläche. Das Werkzeug rechnet dort die Temperatur bei 20 °C drinnen und −5 °C draußen.</p>
  <ul><li><b>Außenwand:</b> welcher Aufbau geprüft wird. Von der Wand müssen die Schichten bekannt sein, nicht nur der U-Wert.</li><li><b>Balkonplatte:</b> ankreuzen, wenn der Beton von innen nach außen durchläuft.</li></ul>
  <p><b>Lesen:</b> Unter 12,6 °C an der Oberfläche droht bei 50 % Raumfeuchte Schimmel. Das Band entlang der Innenseite zeigt es: grün ist trocken, ab Orange kann Schimmel wachsen, von Rot bis Violett schlägt sich Wasser nieder. Der Kreis markiert die kälteste Stelle, die schwarze Linie die Grenze im Bauteil.</p>
  <p class="h-tip">Die Anschlüsse sind typische Beispiele, nicht genau Ihre. Hintergrund: ${L("w-bruecken", "Wärmebrücken")}. Schimmel schon da? ${L("schimmel-finden", "Die Ursache finden")}.</p>`},
{id: "inner", g: "feuchte", t: "Innendämmung über Jahre", tool: "inner", k: "innendämmung schlagregen fassade austrocknen nass calciumsilikat kapillaraktiv dampfbremse holzfaser wufi delphin wta", b: `
  <p>Trocknet eine von innen gedämmte Wand, oder wird sie von Jahr zu Jahr nasser? Die ${L("werkstatt", "Werkstatt")} prüft nur Tauwasser. Hier zählen auch Regen, Sonne und das Wasser, das im Mauerwerk wandert.</p>
  <ul><li><b>Außenwand:</b> Von der Wand müssen die Schichten bekannt sein. Sonst eine Beispielwand nehmen, die Ihrer ähnelt.</li>
  <li><b>Fassade:</b> die wichtigste Angabe. Ein Glas Wasser an die Wand schütten hilft: Perlt es ab, ist der Putz wasserabweisend. Wird die Stelle sofort dunkel, saugt er.</li>
  <li><b>Lage und Niederschlag:</b> wie viel Schlagregen ankommt. Den Niederschlag Ihres Orts nennt der Deutsche Wetterdienst.</li>
  <li><b>Jahre nach dem Dämmen:</b> Fünf reichen meist. „Weitere Jahre rechnen“ macht dort weiter, wo die Rechnung aufgehört hat.</li></ul>
  <p><b>Lesen:</b> Rot ist die gedämmte Wand, Blau dieselbe Wand, wenn kein Regen an die Fassade kommt. Liegen beide weit auseinander, hilft zuerst ein Regenschutz.</p>
  <ul><li>Unter 80 % Feuchte hinter der Dämmung wächst kein Schimmel.</li><li>Zwischen 80 und 95 % dürfen dort nur mineralische Stoffe sein, kein Holz, Gips oder Tapete.</li><li>Über 95 % ist es zu nass.</li></ul>
  <p>Die Rechnung dauert am Rechner etwa eine Minute, am Handy mehrere. Bitte die Seite so lange offen lassen.</p>
  <p class="h-tip">Das ersetzt keine Fachplanung, vor allem nicht bei Holzbalken in der Außenwand. Hintergrund: ${L("w-innen", "Innendämmung: wann sie gut geht")}.</p>`},
{id: "roof", g: "feuchte", t: "Dach über Jahre", tool: "roof", k: "flachdach holzdach bitumen folie blech dampfbremse feuchtevariabel schalung holzfeuchte faulen glaser umkehrdiffusion wufi delphin wta simulation gründach solarmodule", b: `
  <p>Ein Holzdach unter Bitumen, Folie oder Blech lässt nach außen keinen Dampf hinaus. Was einmal drin ist, trocknet nur zum Raum hin. Hier sehen Sie, ob das Holz trocken bleibt.</p>
  <ul><li><b>Dach:</b> ein außen dichtes Dach Ihres Hauses oder ein Beispiel. Aus der ${L("werkstatt", "Werkstatt")} kommt ein eigener Aufbau mit dem Knopf „Dieses Dach über Jahre rechnen“.</li>
  <li><b>Dampfbremse:</b> die wichtigste Angabe. Eine feuchtevariable Bahn ist im Winter dicht und öffnet sich im Sommer. Der Name steht meist auf der Bahn.</li>
  <li><b>Farbe und Schatten:</b> Nur die Sonne auf der Bahn treibt das Wasser nach innen.</li>
  <li><b>Luftdichtheit:</b> Durch Lücken zieht warme Raumluft ins Dach. Ohne Messung „älter oder nicht geprüft“ wählen.</li></ul>
  <p><b>Lesen:</b> Rot sind übliche Annahmen, Blau ungünstige. Unter der gestrichelten Linie ist das Holz trocken genug: 20 % bei Vollholz, 18 % bei Platten.</p>
  <ul><li>Beide Kurven darunter: Das Dach bleibt trocken.</li><li>Nur die blaue darüber: Es geht, aber nur, wenn sorgfältig gebaut wird.</li><li>Die rote darüber: Der Aufbau ist zu nass.</li></ul>
  <p>Das ${L("werkstatt", "Glaser-Verfahren der Werkstatt")} kennt weder Sonne noch Lücken. Bei solchen Dächern kann es zu einem anderen Urteil kommen, und dann zählt diese Rechnung mehr.</p>
  <p>Die Rechnung dauert am Rechner ein bis zwei Minuten, am Handy länger. Bitte die Seite so lange offen lassen.</p>
  <p class="h-tip">Das ersetzt keinen Nachweis durch eine Fachplanung. Hintergrund: ${L("w-dach", "Dach dämmen")}.</p>`},
{id: "air", g: "feuchte", t: "Lüftungskonzept", tool: "air", k: "lüftung fenstertausch din 1946-6 feuchte schimmel personen windstark windschwach feuchteschutz nennlüftung zuluft abluft außenluftdurchlass", b: `
  <p>Neue Fenster machen das Haus dicht. Reicht die Luft durch die Fugen noch gegen Schimmel? Wenn nicht, zeigt das Werkzeug, wie viel Luft jedes Zimmer braucht.</p>
  <ul><li><b>Was wird gemacht?</b> Ab einem Drittel neuer Fenster oder abgedichteter Dachfläche ist das Konzept Pflicht, beim Neubau immer.</li>
  <li><b>Wind am Ort:</b> Windstark ist es an der Küste, im flachen Norden und auf Höhen, wenn der Wind im Jahresmittel stärker als 3,3 m/s weht. Im Zweifel windschwach lassen, das ist die sichere Seite.</li>
  <li><b>Wärmeschutz:</b> Hoch ist ein Haus, das so gut gedämmt ist wie ab 1995 vorgeschrieben. Ein Altbau, der nur neue Fenster bekommt, zählt als gering.</li>
  <li><b>Personen, Feuchte am Tag:</b> Leer gelassen rechnet das Werkzeug mit 2 kg je Person.</li>
  <li><b>Luftdichtheit n<sub>50</sub>:</b> steht aus der Gebäudedatei da, gilt also vor der Arbeit. Gefragt ist der Wert danach. Ohne Messung setzt die Norm im Altbau 2 an, im Neubau 1,5.</li></ul>
  <p><b>Lesen:</b> Zuerst steht da, ob die Fugen reichen. Der Grundriss zeigt die Luft je Raum: Blau strömt sie ein, rot wird sie abgesaugt. Liegt im ersten Bild eine farbige Linie über der gestrichelten, ist in diesem Monat Schimmel möglich. Rechts steht, wie viel Luft die Fugen bringen und wie viel nötig ist.</p>
  <p>Das Ergebnis ist eine Vorplanung. Das unterschriebene Konzept macht ein Fachbetrieb oder eine Energieberatung.</p>
  <p class="h-tip">Wie die Luft in jedem einzelnen Zimmer ist, zeigt ${L("luft", "Lüftung je Raum")}. Hintergrund: ${L("w-luft", "Lüften und Luftdichtheit")}.</p>`},
{id: "luft", g: "feuchte", t: "Lüftung je Raum", tool: "luft", k: "co2 schlafzimmer frische luft stoßlüften kippfenster abluft lüftungsanlage wärmerückgewinnung dezentral zentral tür müde kopfschmerzen", b: `
  <p>Nachts sind die Türen zu. Dann zählt nur die Luft, die ins Schlafzimmer selbst kommt. Hier vergleichen Sie sechs Arten zu lüften, Zimmer für Zimmer.</p>
  <ul><li><b>Luftdichtheit n<sub>50</sub>:</b> die wichtigste Angabe. Nach einem Fenstertausch einen kleineren Wert probieren.</li>
  <li><b>Türen nachts:</b> Eine offene Tür verteilt die Luft im Haus. Das hilft oft mehr als ein weiteres Mal Stoßlüften.</li>
  <li><b>Stufe der Lüftungsanlage:</b> Die Nennlüftung ist für alle Bewohner ausgelegt. Reduziert spart Wärme und Strom, die Luft ist aber schlechter.</li></ul>
  <p><b>Lesen:</b> Unter 1000 ppm CO₂ ist die Luft unbedenklich, über 2000 ppm inakzeptabel. Der Grundriss zeigt die Nacht, ein Tipp auf ein Zimmer zeigt seinen Tag. „Alles zusammen“ in der Tabelle verteilt die Anschaffung auf 20 Jahre.</p>
  <p>Die Gebäudedatei muss einzelne Räume mit Nutzung enthalten. Ein Haus aus der Schnelleingabe hat je Geschoss nur einen Raum, dafür geht das Werkzeug nicht.</p>
  <p class="h-tip">Hintergrund: ${L("w-luft", "Lüften und Luftdichtheit")}.</p>`},
{id: "cellar", g: "feuchte", t: "Keller lüften, ja oder nein?", tool: "cellar", k: "kellerlüftung taupunkt sommer kondenswasser tauwasser muffig entfeuchter hygrometer", b: `
  <p>Trocknet Lüften den Keller gerade, oder macht es ihn nasser? Die Antwort erscheint sofort beim Eintippen, auch am Handy im Keller.</p>
  <ol><li>Temperatur und Feuchte im Keller und draußen im Schatten messen. Ein Thermometer mit Feuchteanzeige für etwa 15 € genügt.</li>
  <li>Alle vier Werte unter „Jetzt“ eintragen. Wer die kälteste Wand messen kann, trägt sie mit ein.</li>
  <li>Für den Überblick übers Jahr die Angaben darunter prüfen und „Kellerjahr rechnen“ klicken.</li></ol>
  <p><b>Warum nicht einfach die Feuchte vergleichen?</b> Warme Luft enthält bei gleicher Prozentzahl viel mehr Wasser. 27 °C und 50 % draußen sind im 16 °C kühlen Keller fast 100 %. Entscheidend ist der Taupunkt: Lüften trocknet, wenn er draußen tiefer liegt als im Keller.</p>
  <h4>Lesen</h4>
  <ul><li><b>Tabelle nach Monat und Uhrzeit:</b> gelb trocknet, blau macht feucht. Nachts ist es etwas besser als mittags, der Monat zählt aber mehr.</li>
  <li><b>Bild:</b> Über der gestrichelten Linie kann an der kältesten Wand Schimmel wachsen.</li>
  <li><b>Wasser aus Wänden und Boden</b> kennt niemand genau. Probieren Sie einen kleinen und einen großen Wert. Bleibt die Reihenfolge der Gewohnheiten gleich, ist sie verlässlich.</li></ul>
  <p class="h-tip">Stehen Pfützen im Keller oder blüht Salz aus der Wand, hilft Lüften nicht. Dann muss die Abdichtung geprüft werden. Hintergrund: ${L("w-feuchte", "Luftfeuchte, Taupunkt und Schimmel")}.</p>`},
{id: "range", g: "messen", t: "Wie sicher ist die Heizlast?", tool: "range", k: "unsicherheit monte carlo blower door messen", b: `
  <p>U-Werte alter Bauteile sind geschätzt, also ist auch die Heizlast unsicher. Das Werkzeug rechnet sie 300-mal mit zufällig veränderten Werten.</p>
  <ul><li><b>Je Bauteil:</b> „geschätzt“, „Aufbau bekannt“ oder „gemessen“.</li><li><b>Luftdichtheit n<sub>50</sub>:</b> „gemessen“ heißt, es gab einen Blower-Door-Test.</li></ul>
  <p><b>Lesen:</b> Zwischen den blauen Linien liegen 90 von 100 Rechnungen. Die Balken daneben zeigen, welches Nachmessen die Spanne am stärksten verkleinert.</p>
  <p class="h-tip">Selbst messen: ${L("w-messen", "U-Wert und Haus vermessen")}. Hintergrund: ${L("w-rechnung", "Wie genau das Hauslabor ist")}.</p>`},
{id: "use", g: "messen", t: "Verbrauch abgleichen", tool: "use", k: "gasrechnung heizöl kalibrieren anpassen zurücknehmen faktor", b: `
  <p>Passt die Rechnung zu Ihrer Gasrechnung?</p>
  <ol><li>Verbrauch eines Jahres eintragen, am besten das Mittel aus drei Jahren, und die Einheit wählen.</li>
  <li>Ankreuzen, ob Warmwasser darin steckt, und „Rechnen“ klicken.</li>
  <li>Wenn Sie wollen: „Kosten und Heizwärme oben daran anpassen“.</li></ol>
  <p><b>Lesen:</b> Wo die rote Linie die gestrichelte trifft, stimmen Rechnung und Verbrauch überein. Darunter steht, um wie viel Grad die Räume dafür kühler oder wärmer sein müssten als in der Norm.</p>
  <p>Die Anpassung gilt nur für die Zahlen oben. Zurück geht es mit „Zurücknehmen“ unter den Kennzahlen. Der Fahrplan rechnet weiter ohne sie.</p>
  <p class="h-tip">Hintergrund: ${L("w-verbrauch", "Warum Verbrauch und Rechnung abweichen")}.</p>`},
{id: "data", g: "messen", t: "Eigene Messdaten auswerten", tool: "data", k: "logger csv sensor thermometer wärmeflussplatte home assistant dwd wetterdienst wärmezähler u-wert messen zeitkonstante spalten", b: `
  <p>Aus eigenen Messwerten folgt, wie gut eine Wand oder das ganze Haus wirklich ist. Zum Ausprobieren simuliert „Beispiel“ eine Messung in Ihrem Haus.</p>
  <ol><li>Wählen, was Sie wissen möchten.</li>
  <li>„Messdateien öffnen“: eine oder mehrere CSV-Dateien, zum Beispiel eine je Fühler. Die Zeiten bringt das Werkzeug zusammen.</li>
  <li>In der Tabelle prüfen, was jede Spalte misst. Die Seite rät nach dem Namen. Bei der Heizung auch die Einheit prüfen.</li>
  <li>Zeitraum eingrenzen, wenn etwas gestört hat, und „Auswerten“ klicken.</li></ol>
  <h4>U-Wert einer Wand</h4>
  <ul><li><b>Mit Wärmeflussplatte:</b> dazu ein Fühler auf jeder Seite der Wand. Das ist genau, die Platte gibt es auch zu leihen.</li>
  <li><b>Mit drei Thermometern:</b> Raumluft, Wandoberfläche innen, Außenluft. Das reicht für ungedämmte Wände, für gedämmte nicht.</li>
  <li>Am besten an einer Nordwand, nicht hinter Möbeln, Heizkörpern oder in Ecken. Die Fühler vorher nebeneinander legen und vergleichen.</li></ul>
  <h4>Das ganze Haus</h4>
  <ul><li><b>Raumtemperatur</b> aus einem oder mehreren Räumen und <b>Außentemperatur</b>.</li>
  <li><b>Heizleistung</b> vom Wärmezähler oder der Wärmepumpe. Gemeint ist die Wärme, nicht der Strom. Ein Gaszähler geht auch, gerechnet wird mit 90 % Nutzungsgrad.</li>
  <li><b>Sonnenstrahlung</b> macht es genauer. Stündliche Werte für Stationen in ganz Deutschland gibt es kostenlos beim <a href="https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/hourly/" target="_blank">Deutschen Wetterdienst</a>, auch die Außentemperatur. Die Zip-Datei entpacken und die Datei „produkt_…“ öffnen.</li>
  <li>Eine Nachtabsenkung während der Messung hilft, weil sie zeigt, wie viel das Haus speichert.</li></ul>
  <p><b>Lesen:</b> Rote Marken heißen, dass die Messung noch zu kurz oder zu unruhig ist. Neben jedem Ergebnis steht, was die Gebäudedatei annimmt.</p>
  <p class="h-tip">Die Dateien werden nicht gespeichert. „Mit diesem U-Wert rechnen“ stellt nur den Regler unter „Umbauen“. Der Kasten danach bietet an, die Einstellung als Variante zu speichern. Hintergrund: ${L("w-messen", "U-Wert und Haus selbst vermessen")}.</p>`},
{id: "report", g: "bericht", t: "Bericht drucken", tool: "report", k: "pdf drucken energieberater export", b: `
  <ol><li>Titel, Bearbeiter und Anmerkungen eintragen, wenn Sie mögen.</li>
  <li>„Fehlendes rechnen“ rechnet alle Werkzeuge mit den Angaben, die gerade dort stehen. Das dauert eine Weile. Den Verbrauch müssen Sie selbst eintragen.</li>
  <li>„Bericht drucken“ öffnet den Druckdialog. Dort lässt sich der Bericht als PDF speichern.</li></ol>
  <p>Der Bericht enthält Grundrisse, Bauteile, Heizlast je Raum und jedes gerechnete Werkzeug mit Erklärung. Die Regler unter „Umbauen“ wirken nur auf den Teil „Worauf zu achten ist“.</p>`},
{id: "hebel", g: "sanieren", t: "Kleine Hebel", tool: "hebel", k: "sparen ohne sanierung duschkopf rohre dämmen nachtabsenkung", b: `
  <p>Was bringt es, ohne große Sanierung: ein Grad weniger, Rohre dämmen, neue Pumpe, Duschkopf? Heizung, Personen, Rohrlängen und Preise eintragen, dann „Kleine Hebel rechnen“.</p>
  <p><b>Lesen:</b> Oben steht, was eine eingesparte Kilowattstunde am wenigsten kostet. Jeder Hebel ist allein gerechnet, der erste Satz nennt die Ersparnis aller zusammen.</p>
  <p class="h-tip">Hintergrund: ${L("w-massnahmen", "Welche Maßnahme, in welcher Reihenfolge?")} und ${L("w-wasser", "Warmwasser")}.</p>`},
// ---- plans, parts, radiators ---------------------------------------------------------------------------------
{id: "grundrisse", g: "haus", t: "Grundrisse", at: "plans", k: "raum fläche outline umriss schema norden", b: `
  <p>Je dunkler ein Raum, desto mehr Heizleistung braucht er je Quadratmeter. Blau sind Fenster, der Pfeil zeigt nach Norden, gestrichelt sind niedrigere Gebäudeteile.</p>
  <p>Ein Klick auf einen Raum öffnet die ${L("heizlast", "Rechnung seiner Heizlast")}.</p>
  <p>Steht „Schema“ am Geschoss, kennt die Datei keine Raumumrisse. Dann stimmen nur Fläche und Himmelsrichtung. Mit <code>outline</code> in der Gebäudedatei wird der Plan maßstäblich.</p>`},
{id: "dreid", g: "haus", t: "Das Haus in 3D", at: "v3-box", k: "drehen zoomen webgl modell heizkreis rohre vorlauf rücklauf strang", b: `
  <p>Steht neben der Hausauswahl. Gut, um zu prüfen, ob das Haus richtig eingegeben ist, und um zu sehen, wie das Wasser der Heizung durchs Haus läuft.</p>
  <ul><li><b>Drehen:</b> ziehen. Am Handy waagerecht mit einem Finger, kippen und vergrößern mit zweien. Mit der Tastatur gehen die Pfeiltasten, + und −.</li>
  <li><b>Färben</b> nach Heizlast, U-Wert (mit den Reglern unter „Umbauen“) oder Temperatur.</li><li><b>Heizkreis:</b> Das Haus wird gläsern. Rohre und Heizkörper haben die Farbe ihrer Wassertemperatur am kältesten Tag, rot ist heiß, blau kühler. Den Knopf gibt es nur, wenn Heizkreise in der Gebäudedatei stehen.</li>
  <li><b>Antippen</b> zeigt das Bauteil, beim Heizkreis Vorlauf, Rücklauf und Durchfluss des Heizkörpers. Sein Strang tritt hervor.</li>
  <li><b>Hineinsehen:</b> „Geschosse auseinanderziehen“ oder „Dachraum und Keller“ abwählen.</li></ul>
  <p>Fenster sitzen auf der richtigen Wand, aber gleichmäßig verteilt. Ein roter Hinweis nennt Wände, die nicht zusammenpassen, meist wegen einer falschen Himmelsrichtung.</p>
  <p>Der Heizkreis ist eine Skizze: Heizkörper hängen unter den Fenstern ihres Raums, die Rohre folgen der Reihenfolge der Stränge. Das Geschoss des Kessels oder der Inneneinheit steht als <code>generator</code> in der Gebäudedatei.</p>`},
{id: "heizlast", g: "haus", t: "Heizlast Raum für Raum", at: "hl-box", open: ["hl-box"], k: "din en 12831 raumtemperatur transmission normtemperatur", b: `
  <p>Die Tabelle zeigt für jeden Raum den Verlust durch Bauteile (Φ<sub>T</sub>) und mit der Luft (Φ<sub>V</sub>). Ein Klick auf eine Zeile zeigt die ganze Rechnung.</p>
  <p>In der Spalte θ können Sie jede Raumtemperatur ändern. Das wirkt auch auf Grundriss, 3D-Ansicht und ${L("heizflaechen", "Heizkörper")}, nicht auf die Kosten. „Normtemperaturen“ setzt alles zurück.</p>
  <p class="h-tip">Hintergrund: ${L("w-heizlast", "Heizlast und Heizwärme verstehen")}.</p>`},
{id: "bauteile", g: "haus", t: "Bauteile und Materialien", at: "parts", k: "schichten dämmdicke tauwasser oberfläche wand dach", b: `
  <p>Jede Karte zeigt einen Aufbau, innen links, außen rechts, maßstäblich. Senken Sie unter „Umbauen“ einen U-Wert, erscheint gestrichelt die Dämmung, die das ungefähr braucht.</p>
  <ul><li><b>Marken:</b> ob in der Wand Tauwasser ausfällt und wie warm die Oberfläche innen bei Kälte ist. Rot heißt Problem.</li>
  <li><b>„In der Werkstatt öffnen“</b> lädt den Aufbau in die ${L("werkstatt", "Aufbau-Werkstatt")}.</li></ul>
  <p class="h-tip">Hintergrund: ${L("w-uwert", "Der U-Wert")}. Alle Stoffe: ${L("materialien", "Materialien und Kennwerte")}.</p>`},
{id: "heizflaechen", g: "heizen", t: "Heizkörper und Heizkreise ansehen", at: "heizflaechen", k: "kritischer raum normleistung vorlauf reicht", b: `
  <p>Welchen Vorlauf braucht jeder Raum am kältesten Tag, und reichen seine Heizkörper beim eingestellten Vorlauf? Die Tabelle folgt den Reglern unter „Umbauen“.</p>
  <ul><li><b>Fett</b> steht der kritische Raum. Er bestimmt den Vorlauf für das ganze Haus, dort hilft ein größerer Heizkörper zuerst.</li>
  <li><b>„reicht“ oder Prozent:</b> 80 % heißt, der Raum bekommt nur vier Fünftel seiner Wärme.</li>
  <li><b>Schema:</b> Wasser je Heizkörper und Ventilwert k<sub>v</sub>, gerechnet für das Haus heute.</li></ul>
  <p>Die Tabelle fehlt, solange das Haus keine Heizkörper hat. „Hydraulischen Abgleich rechnen“ führt zum Werkzeug mit Volumenströmen, Ventilen und Pumpe. ${L("heizkoerper", "So tragen Sie welche ein")}.</p>`},
// ---- own input ------------------------------------------------------------------------------------------------
{id: "werkstatt", g: "selbst", t: "Aufbau-Werkstatt", at: "werkstatt", k: "schicht tauwasser schimmel feuchte dampfbremse glaser u-wert dämmung lattung ziegel phasenverschiebung sd-wert holzfeuchte trocknungsreserve trocknungsdauer umkehrdiffusion sommer flachdach blechdach bitumen kerndämmung einblasdämmung zweischalig", b: `
  <p>Zu finden unter „Haus“, unter „Umbauen“ und bei den Fragen zur Feuchte. Hier bauen Sie eine Wand oder ein Dach um und sehen sofort U-Wert, Tauwasser, Schimmelgefahr und Hitzeschutz.</p>
  <ol><li>Bauteil wählen. „Lage des Bauteils“ stimmt meist schon.</li>
  <li>Eine Vorlage antippen, etwa „16 cm außen“ oder „Mineralwolle innen“. Sie beginnt beim heutigen Aufbau. „Bestand“ holt ihn zurück. Die Vorlagen mit Gipskarton auf Lattung setzen eine Bekleidung vor den gezeigten Aufbau.</li>
  <li>Oder eine Schicht antippen, in der Liste oder im Bild. Dann Material und Dicke ändern, mit ↑ und ↓ verschieben oder entfernen.</li>
  <li>„+ Schicht innen“ und „+ Schicht außen“ hängen eine an. „+ Balkenlage außen“ ist für Sparren oder Ständer mit Dämmung dazwischen. Dort stehen auch Balkenbreite und Achsabstand in cm.</li>
  <li>„Ins Haus übernehmen“ stellt den Regler unter „Umbauen“ auf den neuen Wert. Der Kasten danach bietet an, die Einstellung als Variante zu speichern, um sie mit anderen zu vergleichen.</li></ol>
  <p><b>Lesen:</b> Das Bild zeigt den Schnitt mit dem Temperaturverlauf an einem kalten Tag. Tropfen stehen dort, wo Tauwasser ausfällt. Darunter steht, wie viel es ist und ob es im Sommer wieder trocknet. „Genauer“ zeigt Dampfdruck und Hitzeschutz.</p>
  <ul><li><b>Dampfwiderstand μ:</b> Jeder Baustoff hat zwei Werte, feucht und trocken. Gerechnet wird mit dem ungünstigeren. Bei Balkenlagen werden Gefach und Balken geprüft.</li>
  <li><b>Holz:</b> Das Tauwasser darf Holz nur um 5 % seiner Masse feuchter machen, OSB und andere Platten um 3 %.</li>
  <li><b>Trocknungsreserve</b> (nur bei Holz im Bauteil): So viel Wasser kann im Sommer zusätzlich trocknen, etwa aus einer undichten Stelle. Nötig sind 250 g/m² im Dach und 100 g/m² in Wänden und Decken.</li>
  <li><b>Umkehrdiffusion:</b> An heißen Tagen wandert Wasserdampf von außen nach innen. Eine dichte Folie hält ihn auf, dahinter kann es nass werden. Eine feuchtevariable Dampfbremse lässt ihn durch.</li>
  <li><b>Außen dichtes Dach:</b> Bei Holzdächern unter Bitumen, Folie oder Blech erscheint unter „Genauer“ eine Liste mit Regeln. Sind alle erfüllt, braucht das Dach keine Feuchtesimulation. Die Regeln stehen unter ${L("w-dach", "Dach dämmen")}.</li>
  <li><b>„Hohlraum füllen“</b> erscheint bei zweischaligen Wänden mit Luftschicht und bläst Dämmung hinein.</li></ul>
  <p class="h-tip">Fahrplan und Fragen kennen den neuen Aufbau nicht. Dafür muss er in die ${L("editor", "Gebäudedatei")}. Hintergrund: ${L("w-tauwasser", "Tauwasser und Glaser-Verfahren")}, ${L("w-innen", "Innendämmung")}, ${L("materialien", "alle Materialien")}.</p>`},
{id: "editor", g: "selbst", t: "Gebäudedatei bearbeiten", at: "editor", k: "yaml json format räume text herunterladen", b: `
  <p>Die Gebäudedatei beschreibt das ganze Haus als Text: Standort, Aufbauten, Räume mit Flächen, Heizung.</p>
  <ol><li>Im Feld steht die Datei des ausgewählten Hauses. Ein anderes wählen Sie unter ${L("haeuser", "Häuser")}.</li>
  <li>Text ändern. Einrückungen gehören zum Format, bitte Leerzeichen statt Tabulator.</li><li>„Rechnen“ klicken. Fehler und Hinweise stehen rot darunter. Klappt es, ist das eigene Haus aktualisiert. Bei einem Beispielhaus oder mit einem neuen Namen im Text entsteht ein weiteres eigenes Haus.</li></ol>
  <p>Farben helfen beim Lesen: Schlüssel blau, Zahlen rot, Texte grün, Kommentare grau. Sieht der Rest der Datei plötzlich anders aus, fehlt meist eine Klammer oder ein Anführungszeichen.</p>
  <p>„Text als Datei sichern“ sichert, was im Feld steht, „Ergebnis als JSON sichern“ das gerechnete Haus.</p>
  <p class="h-tip">Noch nicht gerechnete Änderungen bleiben beim Haus, bis Sie die Seite schließen. Jede Angabe ist erklärt, von der ${L("datei-start", "kleinsten Datei")} bis zum ${L("datei-beispiel", "vollständigen Beispiel")}.</p>`},
// ---- reference --------------------------------------------------------------------------------------------------
{id: "probleme", g: "rest", t: "Wenn etwas nicht klappt", k: "fehler hängt langsam leer geht nicht", b: `
  <ul><li><b>„Python ließ sich nicht laden“:</b> Es braucht einmal eine Internetverbindung zu cdn.jsdelivr.net. Verbindung prüfen, dann den Knopf noch einmal drücken.</li>
  <li><b>Die Seite steht einige Sekunden still:</b> Sie rechnet, das ist normal, am Handy dauert es länger.</li>
  <li><b>„Zu diesem Haus fehlt die Gebäudedatei“:</b> Das Haus stammt aus einer älteren Fassung oder aus <code>save_house</code>. YAML-Datei neu öffnen oder unter „Gebäudedatei“ rechnen.</li>
  <li><b>Das Ergebnis ist weg:</b> Eine Angabe, das Haus oder das Klimajahr hat sich geändert. Neu rechnen.</li>
  <li><b>Regler ändern, aber Fahrplan und Fragen bleiben gleich:</b> Das ist Absicht, siehe ${L("planen", "So funktionieren die Fragen")}.</li>
  <li><b>Eine Stelle von früher ist nicht zu finden:</b> Alles hat jetzt eine eigene Seite. Die Suche unter „Fragen“ und die Suche in dieser Hilfe führen hin, alte Links gehen weiter.</li>
  <li><b>Das eigene Haus fehlt:</b> Es liegt nur in dem Browser, in dem Sie es angelegt haben, siehe ${L("speichern", "Speichern")}.</li></ul>`},
{id: "begriffe", g: "rest", t: "Begriffe", k: "glossar abkürzung wörterbuch", b: ""},
...window.HILFE_WISSEN({L, NB, D: window.HILFE_DATEN}),
];
// terms, also the last page of the printed report
const WORDS = [["Arbeitszahl, Jahresarbeitszahl", "Wärme, die eine Wärmepumpe im Jahr je Kilowattstunde Strom liefert. Mehr ist besser."],
  ["A2/W35", "Prüfpunkt für Wärmepumpen: 2 °C Außenluft, 35 °C Heizwasser."],
  ["BEG, KfW 458, iSFP", "Bundesförderung für effiziente Gebäude, ihr Zuschuss für neue Heizungen und der geförderte individuelle Sanierungsfahrplan."],
  ["Bivalenzpunkt", "Außentemperatur, unter der die Wärmepumpe allein nicht mehr reicht."],
  ["Endenergie, Klasse", "Gekaufte Energie (Gas, Strom) je Jahr und Quadratmeter Wohnfläche. A+ ist die beste Klasse, H die schlechteste."],
  ["Gas-Hybrid", "Kleine Wärmepumpe und Gaskessel in einer Heizung. Die Wärmepumpe läuft fast immer, der Kessel hilft bei Kälte."],
  ["f<sub>Rsi</sub>", "Temperaturfaktor der kältesten Stelle: 1 heißt so warm wie der Raum, 0 so kalt wie draußen. Gefordert sind mindestens 0,70."],
  ["Heizlast", "Leistung, die das Haus am kältesten Tag der Norm braucht, um warm zu bleiben, in Kilowatt (kW)."],
  ["Heizstab", "Elektrische Zusatzheizung der Wärmepumpe."],
  ["Heizwärme", "Wärme, die die Räume in einem Jahr brauchen. 1 MWh sind 1.000 kWh."],
  ["Kastenfenster", "Zwei Fensterflügel hintereinander mit Luft dazwischen, üblich bis etwa 1930. Mit Wärmeschutzglas im inneren Flügel dämmen sie wie ein gutes neues Fenster."],
  ["Kelvinstunden (Kh)", "Maß für Überhitzung: Grad über der Grenztemperatur mal Stunden, übers Jahr addiert."],
  ["Kilowatt-Peak (kWp)", "Leistung einer Solaranlage bei voller Sonne."],
  ["Luftdichtheit n<sub>50</sub>", "Wie oft je Stunde die Luft im Haus bei 50 Pascal Druck durch Fugen wechselt. Neubau etwa 1, Altbau 5 bis 10."],
  ["Norm-Außentemperatur", "Kältester Tag, für den die Heizung ausgelegt wird, je nach Ort."],
  ["U-Wert", "Wärmeverlust eines Bauteils in Watt je Quadratmeter und Grad Unterschied, W/(m²K). Kleiner ist besser."],
  ["Vorlauftemperatur", "Temperatur des Heizwassers auf dem Weg zu den Heizkörpern. Unter 55 °C arbeitet eine Wärmepumpe gut."],
  ["Zeitkonstante", "Maß dafür, wie träge ein Haus auskühlt: Nach dieser Zeit sind rund zwei Drittel des Temperaturunterschieds verschwunden."],
  ["WLS 035", "Übliche Dämmstoffgüte, Wärmeleitfähigkeit 0,035 W/(mK)."],
  ["ψ (Psi)", "Zusätzlicher Wärmeverlust eines Anschlusses je Meter Länge, W/(mK). An Außenecken negativ, weil mit Außenmaßen gerechnet wird."]];
const MORE = [["Δp-c, Δp-v", "Betriebsarten einer Heizungspumpe. Δp-c hält den Druck konstant. Δp-v senkt ihn bis auf die Hälfte, wenn weniger Wasser fließt."],
  ["Überströmventil", "Öffnet bei hohem Druck einen kurzen Weg vom Vorlauf in den Rücklauf, damit das Gerät immer Wasser bekommt."],
  ["Heizkreis, Strang", "Ein Heizkreis bekommt überall dieselbe Vorlauftemperatur. Er teilt sich in Stränge, an denen die Heizkörper hintereinander abzweigen."],
  ["Hahnblock (Einrohr)", "Ventil, das einen Teil des Wassers durch den Heizkörper schickt und den Rest durch einen Bypass weiter."],
  ["Hydraulische Weiche", "Senkrechtes Rohr zwischen Gerät und Heizkreisen. Beide Seiten können verschieden viel Wasser fördern."],
  ["Hydraulischer Abgleich", "Ventile so einstellen, dass jeder Heizkörper genau so viel Wasser bekommt, wie er braucht."],
  ["k<sub>v</sub>, kvs", "Wie viel Wasser ein Ventil bei 1 bar Druckunterschied durchlässt, in m³/h. kvs gilt für das ganz offene Ventil."],
  ["Restförderhöhe", "Druck, den die Pumpe des Geräts noch für Rohre und Heizkörper übrig hat, in Metern Wassersäule."],
  ["Spreizung", "Unterschied zwischen Vorlauf und Rücklauf in Kelvin."],
  ["Tichelmann", "Rohrführung, bei der jeder Heizkörper gleich lange Wege hat, weil der Rücklauf in Fließrichtung des Vorlaufs weiterläuft."],
  ["Taupunkt", "Temperatur, bei der Luft kein Wasser mehr halten kann. Kühlere Oberflächen werden nass."],
  ["Relative Luftfeuchte", "Wie voll die Luft mit Wasserdampf ist, in Prozent. Kühlt Luft ab, steigt sie."],
  ["Tauwasser", "Wasser, das aus der Luft an einer kalten Stelle ausfällt, auf der Oberfläche oder im Bauteil."],
  ["μ (Mü)", "Wie viel stärker ein Stoff Wasserdampf bremst als eine gleich dicke Luftschicht."],
  ["s<sub>d</sub>-Wert", "Widerstand einer Schicht gegen Wasserdampf in Metern Luft: μ mal Dicke. Dampfbremsen haben 2 bis 100 m."],
  ["Dampfbremse, feuchtevariabel", "Bahn auf der warmen Seite der Dämmung. Die feuchtevariable ist im Winter dicht und öffnet sich im Sommer zum Trocknen."],
  ["Glaser-Verfahren", "Einfache Prüfung nach DIN 4108-3, ob im Winter Tauwasser im Bauteil ausfällt und im Sommer wieder trocknet."],
  ["Trocknungsreserve", "Wasser, das ein Holzbauteil im Jahr zusätzlich trocknen könnte, zum Beispiel aus einer undichten Stelle."],
  ["Umkehrdiffusion", "Wasserdampf wandert an heißen Tagen von außen nach innen."],
  ["Schlagregen", "Regen, den der Wind auf die Fassade drückt."],
  ["λ (Lambda)", "Wärmeleitfähigkeit eines Stoffs in W/(mK). Dämmstoffe haben 0,03 bis 0,05, Beton 2,3."],
  ["R-Wert", "Widerstand einer Schicht gegen Wärme: Dicke geteilt durch λ, in m²K/W. Größer ist besser."],
  ["b<sub>u</sub>", "Wie kalt es hinter einem Bauteil ist: 0 wie im Raum, 1 wie draußen. Keller etwa 0,5."],
  ["Phasenverschiebung", "Wie viele Stunden die Hitze des Mittags braucht, bis sie innen ankommt."],
  ["g-Wert", "Teil der Sonnenwärme, den ein Fenster durchlässt. 0,5 heißt die Hälfte."],
  ["F<sub>c</sub>", "Teil der Sonnenwärme, den ein Sonnenschutz noch durchlässt. Außen etwa 0,3, innen etwa 0,75."],
  ["Heizkurve", "Einstellung am Regler, die zu jeder Außentemperatur den Vorlauf festlegt."],
  ["Normleistung", "Leistung eines Heizkörpers bei 75 °C Vorlauf, 65 °C Rücklauf und 20 °C im Raum."],
  ["COP", "Wärme je Kilowattstunde Strom einer Wärmepumpe an einem Prüfpunkt."],
  ["Takten", "Ständiges An und Aus, weil das Gerät mehr leistet, als das Haus gerade braucht."],
  ["Pufferspeicher, Trennspeicher", "Behälter mit Heizwasser. Der Trennspeicher sitzt zwischen Gerät und Heizkreisen, sodass beide verschieden viel Wasser fördern können."],
  ["Mindestvolumenstrom", "Wasser, das immer durch die Wärmepumpe fließen muss, damit sie abtauen kann."],
  ["Mischer", "Ventil, das kühles Rücklaufwasser beimischt, meist für die Fußbodenheizung."],
  ["Brennwert", "Wärme eines Brennstoffs einschließlich der im Wasserdampf des Abgases. Ein Brennwertkessel nutzt sie, wenn der Rücklauf kühl ist."],
  ["Eigenverbrauch, Autarkie", "Teil des Solarstroms, der im Haus bleibt, und Teil des Bedarfs, den die Sonne deckt."],
  ["Kapitalwert", "Alle Ausgaben und Ersparnisse der Jahre, auf heute umgerechnet. Positiv heißt, es lohnt sich."],
  ["Ohnehin-Kosten", "Was auch ohne Energiesparen fällig wäre, etwa ein neuer Putz."],
  ["PMV, PPD", "Behaglichkeit als Zahl von −3 (kalt) bis +3 (heiß) und der Anteil der Unzufriedenen."],
  ["Gefühlte (operative) Temperatur", "Etwa die Mitte zwischen der Temperatur der Luft und der Oberflächen ringsum."],
  ["CO₂-Preis", "Abgabe auf Öl und Gas. 100 € je Tonne verteuern Gas um 2,4 ct je kWh."],
  ["Wärmerückgewinnung", "Teil der Wärme, den eine Lüftungsanlage aus der Abluft zurückholt, 75 bis 90 %."],
  ["Zirkulation", "Leitung und kleine Pumpe, die Warmwasser im Kreis führen, damit es am Hahn sofort warm kommt."],
  ["Fehlboden", "Füllung aus Schlacke, Lehm oder Sand zwischen den Balken alter Decken."],
  ["Kniestock", "Niedrige Wand unter der Dachschräge, auch Drempel."],
  ["Spitzboden", "Niedriger, meist kalter Raum ganz oben unter dem First."],
  ["Laibung", "Seitenfläche der Mauer am Fenster."],
  ["Energiesignatur", "Verbrauch, aufgetragen über der Außentemperatur. Zeigt Wärmeverlust und Heizgrenze eines Hauses."],
  ["Heizgrenze", "Außentemperatur, ab der nicht mehr geheizt werden muss. Altbau etwa 15 °C, gut gedämmt 10 bis 12 °C."],
  ["Prebound-Effekt", "Unsanierte Häuser verbrauchen meist weniger als gerechnet, weil sparsamer geheizt wird."]];
const plain = t => t.replace(/<[^>]*>/g, "");
const ALL = [...WORDS, ...MORE].sort((a, b) => plain(a[0]).localeCompare(plain(b[0]), "de"));
TOPICS.find(t => t.id === "begriffe").b = `<dl>${ALL.map(([w, t]) => `<dt>${w}</dt><dd>${t}</dd>`).join("")}</dl>`;

// which tool for which question, from the groups
const topicsOf = g => TOPICS.filter(t => t.g === g);
TOPICS.find(t => t.id === "planen").b += `<h4>Welches Werkzeug?</h4><ul>${TOOL_GROUPS.map(([g, t, q]) => `<li><b>${t}:</b> ${q}<br>${topicsOf(g).map(x => L(x.id, x.t)).join(", ")}</li>`).join("")}</ul>`;

// topics that contain every word of the query, hits in the title first
const fold = t => t.toLowerCase().replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue").replace(/ß/g, "ss");
for (const t of TOPICS) { t.head = fold(plain(t.t)); t.all = fold(`${plain(t.t)} ${t.k || ""} ${plain(t.b)}`); t.near = fold(`${plain(t.t)} ${t.k || ""}`); }
function search(q) {
  const w = fold(q).split(/\s+/).filter(Boolean), score = t => w.reduce((s, x) => s + (t.head.includes(x) ? 4 : t.near.includes(x) ? 2 : 0), 0);
  return TOPICS.filter(t => w.every(x => t.all.includes(x))).map((t, i) => ({t, i, s: score(t)})).sort((a, b) => b.s - a.s || a.i - b.i).map(x => x.t);
}
const link = t => `<li>${L(t.id, t.t)}</li>`;
// table of contents, or the hits of a search
function list(q = "") {
  if (q.trim()) { const r = search(q); return r.length ? `<ul class="h-list">${r.map(link).join("")}</ul>` : `<p>Nichts gefunden. Versuchen Sie ein kürzeres Wort.</p>`; }
  return GROUPS.map(([g, t], i) => `<details class="h-grp"${i ? "" : " open"}><summary>${t}</summary><ul class="h-list">${topicsOf(g).map(link).join("")}</ul></details>`).join("");
}
return {GROUPS, TOOL_GROUPS, TOPICS, WORDS, ALL, fold, list, get: id => TOPICS.find(t => t.id === id)};
})();
