// Hints for owners: what can go wrong with this house or with the measures set on the sliders, and what to do.
// A pure function of the house (hauslabor.house_data), the state of the sliders and the limits in data.js, so
// that it follows every slider at once and test/test_hauslabor_hinweise.py can run it with node. The physics
// stays in the library: moisture, heat loads and summer come with the house, the corner temperatures and the
// limits (with their sources in constants.py) with DATA.limits.
//
// hints(h, st, x): h house, st state, x = {limits, uNow: {construction: U}, cat: material key -> category,
//   layers: spec -> layers, rooms: [{name, tv}] supply temperature each room needs (degC), load: heat load as a
//   share of the present one}. Returns [{id, level, title, why, todo: [...], go: [[tool, label], ...], set}],
//   sorted; level "achtung" (damage or a cold room), "pruefen" (settle before ordering), "tipp";
//   set: caused by the sliders, not by the house as it is. Texts are plain text.
(() => {
"use strict";
const de = (x, d = 0) => x.toLocaleString("de-DE", {minimumFractionDigits: d, maximumFractionDigits: d}).replace("-", "−");
const list = a => a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " und " + a[a.length - 1];
const LEVELS = ["achtung", "pruefen", "tipp"];
const NAMES = {wand: "Außenwände", dach: "Dach oder oberste Decke", fenster: "Fenster", boden: "Boden oder Kellerdecke", tuer: "Haustür"};
const WEATHER = {W: "Westen", SW: "Südwesten", NW: "Nordwesten"};
const WET = ["schlacke", "huettenbims", "schlackenwolle", "faserzement"];     // old materials to have tested first

// temperature factor of an outside corner by the U-value of the wall, from [[U, f], ...] with rising U
function cornerFactor(table, U) {
  if (U <= table[0][0]) return table[0][1];
  for (let i = 1; i < table.length; i++) {
    const [a, fa] = table[i - 1], [b, fb] = table[i];
    if (U <= b) return fa + (fb - fa) * (U - a) / (b - a);
  }
  return table[table.length - 1][1];
}
// insulation on the room side of masonry or concrete
function insulatedInside(layers, cat) {
  const has = (l, ...c) => (l.parts || []).some(p => c.includes(cat(p.key)));
  const ins = layers.findIndex(l => l.d >= 0.01 && has(l, "Dämmstoffe"));
  return ins >= 0 && layers.slice(ins + 1).some(l => l.d >= 0.1 && has(l, "Mauerwerk", "Estrich und Beton"));
}

function hints(h, st, x) {
  const out = [], L = x.limits, over = st.over || {};
  const add = (id, level, set, title, why, todo, go = []) => out.push({id, level, set, title, why, todo, go});
  const all = (h.constructions || []).filter(c => c && c.U > 0), of = g => all.filter(c => c.group === g);
  const U = c => x.uNow[c.name] ?? c.U, label = c => c.label || c.name;
  const layersOf = c => (over[c.name] && over[c.name].spec && over[c.name].spec.layers ? x.layers(over[c.name].spec) : c.layers) || [];
  const better = c => U(c) < 0.97 * c.U && !(over[c.name] && over[c.name].measured);
  const did = g => all.length ? of(g).some(better) : !!h.groups[g] && st[g] < 0.97 * h.groups[g].U;
  const newWindows = did("fenster"), newWall = did("wand");
  const improved = Object.keys(NAMES).filter(did);
  const wp = st.heat === "wp";
  const elements = ((h.heatload && h.heatload.rooms) || []).flatMap(r => r.elements || []);

  // ---- cold corners, new windows ----
  const walls = of("wand").map(c => ({c, U: U(c), f: cornerFactor(L.corner, U(c))})).sort((a, b) => a.f - b.f);
  const cold = walls[0] && walls[0].f < L.f_rsi_min ? walls[0] : null;
  if (cold) {
    const at = `${label(cold.c)} (U ${de(cold.U, 2)}): An einer Außenecke sind es bei −5 °C draußen und 20 °C im Raum nur etwa ${de(20 - 25 * (1 - cold.f), 1)} °C. Unter ${de(L.theta_si_min, 1)} °C kann bei 50 % Luftfeuchte Schimmel wachsen.`;
    if (newWindows && !st.wrg) add("fenster-kalte-wand", "achtung", true, "Neue Fenster vor kalter Wand: Schimmelgefahr",
      at + " Alte Fenster lassen Luft durch und beschlagen zuerst. Neue sind dicht, dann bleibt die Feuchte im Raum und setzt sich an die Wand.",
      ["Vor dem Auftrag ein Lüftungskonzept nach DIN 1946-6 machen lassen. Es ist nötig, sobald mehr als ein Drittel der Fenster neu wird.", "Laibungen beim Einbau gleich mitdämmen.", "Besser die Wand zusammen mit den Fenstern dämmen."],
      [["air", "Lüftungskonzept"], ["mould", "Schimmel an Ecken"]]);
    else add("kalte-ecke", "achtung", false, "Kalte Außenecken: Schimmel möglich", at,
      ["Schränke und Vorhänge einige Zentimeter von Außenecken abrücken.", "Feuchte mit einem Hygrometer beobachten und im Winter unter 50 % halten.", "Auf Dauer hilft nur Dämmung."],
      [["mould", "Schimmel an Ecken"]]);
  }
  if (newWindows && !st.wrg && !cold) add("lueftungskonzept", "pruefen", true, "Neue Fenster: an die Lüftung denken",
    "Neue Fenster machen das Haus dichter. Werden mehr als ein Drittel erneuert, verlangt DIN 1946-6 ein Lüftungskonzept: Reicht die Luft durch Fugen, oder braucht es Lüfter?",
    ["Fensterbauer oder Energieberatung vor dem Auftrag nach dem Lüftungskonzept fragen."], [["air", "Lüftungskonzept"], ["luft", "Lüftung je Raum"]]);
  if (!st.wrg && st.n < 0.5 - 1e-6 && st.n < h.n - 1e-6) add("wenig-luft", "achtung", true, "Zu wenig frische Luft",
    `Ein Luftwechsel von ${de(st.n, 2)} je Stunde spart Wärme, führt aber Feuchte und CO₂ schlecht ab. Die Heizlastnorm rechnet für Wohnräume mit mindestens 0,5.`,
    ["Nicht am Lüften sparen, sondern eine Lüftungsanlage mit Wärmerückgewinnung prüfen."], [["air", "Lüftungskonzept"], ["luft", "Lüftung je Raum"]]);
  if (st.wrg && h.n50 > L.n50_ventilation) add("anlage-undicht", "pruefen", true, "Lüftungsanlage in undichtem Haus",
    `Die Datei nennt eine Luftdichtheit n50 von ${de(h.n50, 1)} je Stunde. Mit Lüftungsanlage sollten es höchstens ${de(L.n50_ventilation, 1)} sein: Was durch Fugen zieht, geht an der Wärmerückgewinnung vorbei. Die Zahlen oben sind dann zu günstig.`,
    ["Zuerst Fugen, Dachanschlüsse und Fenster abdichten.", "Mit einem Blower-Door-Test nachmessen, solange man noch herankommt."], [["air", "Lüftungskonzept"], ["luft", "Lüftung je Raum"]]);

  // ---- walls ----
  const inside = c => !!(over[c.name] && over[c.name].spec && insulatedInside(layersOf(c), x.cat));
  const inner = of("wand").filter(c => better(c) && (c.protected || inside(c)));
  if (inner.length) {
    const c = inner[0], sides = c.orientations || {}, wet = Object.keys(WEATHER).filter(o => sides[o] > 0);
    const joists = inner.some(q => q.joist_ends);
    if (joists) add("balkenkoepfe", "achtung", true, "Innendämmung: Balkenköpfe in Gefahr",
      `In dieser Wand (${label(c)}) liegen hölzerne Balkenköpfe. Hinter einer Innendämmung werden sie kälter und feuchter und können faulen. Das Hauslabor rechnet das nicht.`,
      ["Vor dem Auftrag eine Fachplanung mit Simulation der Balkenköpfe beauftragen (WTA-Merkblätter 6-4 und 8-14).", "Balkenköpfe vorher freilegen und auf Schäden prüfen lassen."]);
    add("innendaemmung", "pruefen", true, wet.length ? "Innendämmung an der Wetterseite" : "Innendämmung braucht Planung",
      (wet.length ? `Diese Wand zeigt nach ${list(wet.map(o => WEATHER[o]))}, also meist zum Schlagregen. ` : "") +
      "Hinter der Dämmung bleibt die alte Wand kalt. Regen, den die Fassade aufsaugt, trocknet dann schlechter.",
      ["Erst den Außenputz prüfen: Risse schließen, ein saugender Putz muss Wasser abweisen.", "Die Platten lückenlos ankleben, damit keine Raumluft dahinter strömt.",
        ...(joists ? [] : ["Bei Holzbalkendecken die Balkenköpfe in der Außenwand prüfen lassen."])], [["inner", "Innendämmung über Jahre"]]);
  }
  const monument = of("wand").filter(c => c.protected);
  if (monument.length && (newWindows || monument.some(better))) add("denkmal", "pruefen", true, "Denkmalschutz: zuerst fragen, dann planen",
    `Die Fassade (${label(monument[0])}) ist als geschützt eingetragen. ${newWindows ? "Neue Fenster brauchen dann meist eine Erlaubnis" : "Außen dämmen geht nicht, und auch Arbeiten innen können eine Erlaubnis brauchen"}.`,
    ["Früh mit der Denkmalbehörde sprechen, vor Angebot und Auftrag.", "Nach den leichteren Fördergrenzen für Baudenkmale fragen."]);
  if (newWall && !inner.length && !newWindows && h.groups.fenster && st.fenster > 2) add("fenster-mitdenken", "tipp", true, "Wand gedämmt, alte Fenster geblieben",
    `Die Fenster haben U ${de(st.fenster, 1)}. Wer sie später tauscht, muss an die fertige Dämmung heran, und sie sitzen dann tief in der Wand.`,
    ["Fenster und Fassade zusammen planen. Neue Fenster sitzen am besten vorn, in einer Ebene mit der Dämmung.", "Sonst wenigstens die Anschlüsse für den späteren Tausch vorbereiten."], [["plan", "Sanierungsfahrplan"]]);

  // ---- timber panel houses: moisture in the wall, pollutants ----
  const panel = of("wand").filter(c => c.light_frame);
  if (panel.some(better)) add("holztafel", panel.some(c => better(c) && inside(c)) ? "achtung" : "pruefen", true, "Holztafelwand dämmen: Das Holz muss trocken bleiben",
    `In dieser Wand (${label(panel[0])}) steckt ein Holzgerippe hinter einer Folie. Die Folie ist an Steckdosen, Stößen und Fenstern selten dicht. Dort zieht im Winter feuchte Raumluft hinein, und das kann das Holz faulen lassen. Dämmung außen hält das Holz warm und hilft, Dämmung innen macht es kälter.`,
    ["Vorher eine Platte öffnen und das Holz ansehen, vor allem unten an der Schwelle und unter den Fenstern.", "Außen Dämmung und Putz wählen, die Wasserdampf durchlassen, etwa Mineralwolle oder Holzfaser. Hartschaum schließt das Holz zwischen zwei dichten Schichten ein.",
      "Undichte Stellen innen abdichten und mit einem Blower-Door-Test prüfen."], [["#werkstatt", "Aufbau-Werkstatt"]]);
  if (panel.length && h.year && h.year < L.prefab_year) add("raumluft", "pruefen", false, "Älteres Fertighaus: Raumluft prüfen lassen",
    `In Fertighäusern der 1960er- bis 1980er-Jahre stecken oft Formaldehyd in den Spanplatten und Holzschutzmittel wie PCP im Holz (hier Baujahr ${h.year}). Muffiger Geruch ist ein typisches Zeichen für deren Abbauprodukte.`,
    ["Vor Kauf oder Sanierung Raumluft und Staub von einem unabhängigen Labor messen lassen.", "Erst messen, dann abdichten: In einem dichteren Haus sammeln sich Schadstoffe stärker an, wenn niemand mehr lüftet.", "Bei belasteten Häusern die Kosten der Sanierung mit Abriss und Neubau vergleichen."], [["air", "Lüftungskonzept"], ["luft", "Lüftung je Raum"]]);

  // ---- condensation in the components as they are, or as built in the workshop ----
  const wet = [], tight = [];
  for (const c of all) {
    const o = over[c.name];
    if (o ? !o.moisture : better(c)) continue;                  // changed by a slider: nobody knows how
    const mo = (o ? o.moisture : c.moisture) || {}, g = mo.glaser;
    if (!g) continue;
    if (!g.passed) wet.push({c, set: !!o, wood: (g.wood || []).find(w => !w.passed)});
    else if (mo.reserve && !mo.reserve.passed) tight.push({c, set: !!o, r: mo.reserve.reserve, min: mo.reserve.minimum});   // also without condensate
  }
  if (wet.length) add("tauwasser", "achtung", wet.some(w => w.set), `Zu viel Tauwasser: ${list(wet.map(w => label(w.c)))}`,
    "Nach dem Glaser-Verfahren (DIN 4108-3) sammelt sich im Winter mehr Wasser im Bauteil als erlaubt. Ist es seit Jahrzehnten trocken, ist das kein akuter Schaden. Es verträgt aber keine Änderung ohne Plan."
      + (wet.some(w => w.wood) ? (w => ` Holz darf dabei nur wenig feuchter werden: ${w.name} nimmt ${de(100 * w.rise, 1)} % seiner Masse an Wasser auf, erlaubt sind ${de(100 * w.limit)} %.`)(wet.find(w => w.wood).wood) : ""),
    ["Nachsehen: Flecken, muffiger Geruch, weiches Holz?", "Beim Dämmen innen eine luftdichte Dampfbremse einplanen und den neuen Aufbau in der Werkstatt prüfen."], [["#werkstatt", "Aufbau-Werkstatt"]]);
  if (tight.length) add("trocknungsreserve", "pruefen", tight.some(w => w.set), `Kaum Trocknungsreserve: ${list(tight.map(w => label(w.c)))}`,
    `Der Aufbau mit Holz besteht die Rechnung, kann im Sommer aber nur ${de(Math.max(0, 1000 * tight[0].r))} g/m² zusätzlich austrocknen. DIN 68800-2 verlangt ${de(1000 * tight[0].min)} g/m². Schon eine kleine undichte Stelle innen kann das Holz faulen lassen.`,
    ["Dampfsperre nicht durchbohren, auch nicht für Strahler oder Kabel.", "Das Holz alle paar Jahre an einer Öffnung auf Feuchte prüfen lassen.", "Bei der nächsten Abdichtung Dämmung obenauf legen, dann bleibt das Holz warm.", "Ist das Dach außen dicht (Bitumen, Folie, Blech): in der Werkstatt unter „Genauer“ die Regeln für dichte Dächer durchgehen."], [["#werkstatt", "Aufbau-Werkstatt"], ...(tight.some(w => w.c.tight) ? [["roof", "Dach über Jahre"]] : [])]);

  // ---- heating ----
  const need = (x.rooms || []).filter(r => r.tv !== null && isFinite(r.tv)), short = need.filter(r => r.tv > st.vl + 0.5).sort((a, b) => b.tv - a.tv);
  if (wp && short.length) add("vorlauf-zu-niedrig", "achtung", true, `Bei ${de(st.vl)} °C Vorlauf bleibt es am kältesten Tag zu kühl`,
    `${short.length > 3 ? `${short.length} Räume brauchen` : `${list(short.map(r => r.name))} ${short.length > 1 ? "brauchen" : "braucht"}`} wärmeres Wasser, am meisten ${short[0].name} mit ${de(short[0].tv)} °C.`,
    ["In diesen Räumen größere Heizkörper einplanen.", "Oder erst dämmen, dann reicht kühleres Wasser."], [["wpa", "Wärmepumpe auslegen"], ["hb", "Hydraulischer Abgleich"]]);
  else if (wp && st.vl > L.supply_heat_pump) {
    const tv = need.length ? Math.max(...need.map(r => r.tv)) : null;
    add("vorlauf-hoch", "pruefen", true, `${de(st.vl)} °C Vorlauf sind viel für eine Wärmepumpe`,
      `Je heißer das Heizwasser, desto mehr Strom. Als Richtwert gelten höchstens ${de(L.supply_heat_pump)} °C am kältesten Tag.`
      + (tv !== null && tv < st.vl - 2 ? ` Mit Ihrer Einstellung reichen den Heizkörpern schon ${de(Math.ceil(tv))} °C.` : ""),
      tv !== null && tv <= L.supply_heat_pump ? ["Den Vorlauf senken und die Heizkörper abgleichen lassen."] : ["Einzelne Heizkörper vergrößern oder zuerst dämmen."], [["wpa", "Wärmepumpe auslegen"], ["hb", "Hydraulischer Abgleich"], ["hp", "Wärmepumpe und PV"]]);
  }
  if (improved.length && x.load < 0.75) add("heizung-einstellen", "tipp", true, "Nach dem Dämmen die Heizung neu einstellen",
    `Die Heizlast sinkt um ${de(100 * (1 - x.load))} %. Bleibt die alte Heizkurve, läuft die Heizung zu heiß, und ein Teil der Ersparnis verpufft.`,
    ["Heizkurve senken und einen hydraulischen Abgleich machen lassen.", "Eine neue Heizung erst nach dem Dämmen auslegen, sonst wird sie zu groß."], [["hb", "Hydraulischer Abgleich"]]);

  const ring = ((h.heating && h.heating.circuits) || []).some(c => (c.rows || []).some(r => r.share));
  if (wp && ring) add("einrohr", "pruefen", true, "Einrohrheizung: Die letzten Heizkörper bekommen kühleres Wasser",
    "Alle Heizkörper eines Rings hängen nacheinander am selben Rohr. Eine Wärmepumpe möchte viel Wasser mit wenig Spreizung, doch dafür sind solche Ringe oft zu eng, und die Pumpe im Gerät ist zu schwach. Mit mehr Spreizung bleiben die letzten Räume kühl.",
    ["Im Abgleich mehrere Spreizungen vergleichen und auf den Pumpendruck achten.", "Zuerst dämmen und den Heizkörper am Ende des Rings vergrößern.", "Reicht das nicht, die Ringe teilen oder auf zwei Rohre umbauen lassen."], [["hb", "Hydraulischer Abgleich"], ["wpa", "Wärmepumpe auslegen"]]);

  // ---- summer ----
  const year = h.years && h.years[st.klima || "mittel"], o = year && year.overheating;
  if (o && o.Kh > o.limit) add("sommerhitze", "pruefen", false, `Im Sommer zu heiß: ${o.room}`,
    `Der Raum liegt ohne Sonnenschutz und ohne Nachtlüftung ${de(o.hours)} Stunden im Jahr über ${de(o.theta_limit)} °C. Gerechnet ist das Haus im Bestand. Dämmung allein hilft gegen Sonne durchs Fenster nicht.`,
    ["Außen liegenden Sonnenschutz einplanen, beim Fenstertausch ist die beste Gelegenheit.", "Nachts quer lüften."], [["summer", "Sommerhitze"]]);

  // ---- law, subsidy, old materials ----
  const law = improved.filter(g => !(g === "wand" && (inner.length || monument.length)) && st[g] > L.u_law[g] + 0.005);
  if (law.length) add("mindestwert", "pruefen", true, "Dämmung zu dünn fürs Gesetz",
    `Wer mehr als 10 % eines Bauteils erneuert, muss Höchstwerte einhalten (GModG § 36, Anlage 7): ${list(law.map(g => `${NAMES[g]} U ${de(L.u_law[g], 2)} (eingestellt ${de(st[g], 2)})`))}. Es gibt Ausnahmen, etwa wenn kein Platz für mehr Dämmung ist.`,
    ["Dicker dämmen. Die zusätzlichen Zentimeter kosten wenig, Gerüst und Lohn fallen ohnehin an."], [["plan", "Sanierungsfahrplan"]]);
  if (improved.length || wp) {
    const miss = improved.filter(g => !law.includes(g) && !(monument.length && (g === "wand" || g === "fenster")) && st[g] > L.u_grant[g] + 0.005);
    add("foerderung", "tipp", true, miss.length ? `Knapp an der Förderung vorbei: ${list(miss.map(g => NAMES[g]))}` : "Förderung: erst beantragen, dann anfangen",
      (miss.length ? `Zuschuss gibt es für ${list(miss.map(g => `${NAMES[g]} ab U ${de(L.u_grant[g], 2)} (eingestellt ${de(st[g], 2)})`))}. ` : "")
      + "Der Antrag muss gestellt sein, bevor die Arbeiten beginnen. Ein Vertrag, der schon vorher geschlossen wird, muss von der Förderzusage abhängig sein.",
      ["Die Bedingung „gilt nur mit Förderzusage“ in den Vertrag schreiben lassen.", "Für Dämmung und Fenster früh eine Energieeffizienz-Expertin oder einen Experten einbinden."], [["plan", "Sanierungsfahrplan"]]);
  }
  const touched = all.filter(better), old = touched.filter(c => (c.layers || []).some(l => (l.parts || []).some(p => WET.includes(p.key))));
  // cement boards hung in front of the wall: they go before new insulation
  const boards = touched.filter(c => c.group === "wand" && h.year && h.year <= L.asbestos_year && (c.cladding || []).some(l => /Faserzement/.test(l.name)));
  if (touched.length && (h.year && h.year <= L.asbestos_year || old.length)) add("schadstoffe", "pruefen", true, "Vor dem Öffnen auf Schadstoffe prüfen",
    (h.year && h.year <= L.asbestos_year ? `In Häusern, die vor Ende Oktober 1993 begonnen wurden (hier Baujahr ${h.year}), kann Asbest stecken, auch in Putz, Spachtelmasse und Fliesenkleber. ` : "")
    + (old.length ? `Hier liegen alte Schüttungen oder Platten: ${list(old.map(label))}. Sie können belastet sein.` : "")
    + (boards.length ? ` Außen hängen Faserzementplatten (${list(boards.map(label))}). Aus dieser Zeit sind sie fast immer Asbestzement und müssen vor dem Dämmen herunter.` : ""),
    [...(boards.length ? ["Asbestplatten nicht bohren, schleifen, brechen oder mit Hochdruck reinigen. Abnehmen darf sie nur ein Betrieb mit Sachkunde nach TRGS 519."] : []), "Vor dem Bohren, Schleifen oder Abreißen eine Probe untersuchen lassen.", "Der Firma vor Beginn das Baujahr und bekannte Schadstoffe schriftlich nennen. Das ist auch für Privatleute Pflicht (GefStoffV § 5a)."]);
  const attic = new Set(elements.filter(e => e.to === "unheated").map(e => e.construction.replace(/ \(\w+\)$/, "")));
  const top = of("dach").filter(c => attic.has(c.name) && U(c) > L.u_top_ceiling + 0.005);
  if (top.length) add("nachruestpflicht", "pruefen", false, `Dämmpflicht möglich: ${list(top.map(label))}`,
    `Eine Decke zum kalten Dachraum, die nicht einmal den Mindestwärmeschutz erreicht, muss gedämmt werden, auf U ${de(L.u_law.dach, 2)} (GModG § 35). Wer sein Ein- oder Zweifamilienhaus schon am 1. Februar 2002 selbst bewohnt hat, ist ausgenommen. Nach einem Eigentümerwechsel gelten zwei Jahre Frist.`,
    ["Beim Kauf oder Erbe gleich einplanen. Diese Dämmung ist billig und oft in Eigenleistung möglich."], [["hebel", "Kleine Hebel"]]);

  // ---- cellar, neighbours ----
  const cellar = of("boden").filter(c => attic.has(c.name));
  if (cellar.length) add("keller", "tipp", false, "Kalten Keller im Sommer nicht einfach lüften",
    "Warme Sommerluft bringt Wasser mit, das an kühlen Kellerwänden hängen bleibt." + (cellar.some(better) ? " Mit gedämmter Kellerdecke wird der Keller noch etwas kühler." : ""),
    ["Nur lüften, wenn die Luft draußen trockener ist, meist nachts und früh am Morgen."], [["cellar", "Keller lüften"]]);
  const party = elements.filter(e => e.to === "neighbour" && !(e.H > 0)), b = (h.neighbour && h.neighbour.b_empty) || 0.7, extra = party.reduce((a, e) => a + e.A * e.U * b * (20 - h.theta_e), 0);
  if (extra > 0 && !st.nb) add("nachbar", "tipp", false, "Leer stehendes Nachbarhaus kostet Wärme",
    `Die Rechnung nimmt an, dass nebenan geheizt wird. Steht dort alles leer und kalt, steigt die Heizlast um bis zu ${de(extra / 1000, 1)} kW.`,
    ["Beim Auslegen der Heizung mitdenken, wenn ein Leerstand absehbar ist."]);

  return out.sort((a, b) => LEVELS.indexOf(a.level) - LEVELS.indexOf(b.level) || b.set - a.set);
}

// ---- hydraulics: the pumps, the separator and the spread, from the answer of planning.heat_pump_circuits ----
// price: {heat, power} in EUR/kWh of the generator's energy (gas by its lower heating value) and of the pump's
function hydraulicHints(r, price) {
  const out = [], c = r.control, gas = r.source === "gas", t = c.today;
  const add = (id, level, set, title, why, todo) => out.push({id, level, set, title, why, todo, go: [["hb", "Hydraulischer Abgleich"]]});
  const rad = c.pumps.find(p => p.kind === "heizkoerper"), kwhNow = c.pumps.reduce((a, p) => a + p.kwh, 0), quality = gas ? "Wirkungsgrad" : "Arbeitszahl";
  const factor = x => gas ? `${de(100 * x, 1)} %` : de(x, 2), delta = (a, b) => Math.abs(a - b) >= (gas ? 0.002 : 0.015);

  const small = c.pumps.filter(p => !p.ok);
  if (small.length) add("pumpe-reicht-nicht", "achtung", true, "Keine übliche Heizungspumpe reicht",
    `${list(small.map(p => p.name === "Gerät" ? "Die Pumpe im Gerät" : `Die Pumpe für ${p.name}`))} müsste ${de(small[0].flow)} l/h bei ${de(small[0].head, 1)} m schaffen. Übliche Pumpen im Wohnhaus enden bei 6 bis 8 m und schaffen dort kaum noch Wasser.`,
    ["Eine größere Spreizung wählen, dann fließt weniger Wasser.", "Enge Rohre ersetzen oder den Heizkreis teilen."]);
  if (t && t.strong) add("pumpe-zu-stark", "pruefen", false, "Die Heizungspumpe ist zu stark eingestellt",
    `Eingestellt sind ${de(t.head, 1)} m, nötig etwa ${de(t.setting, 1)} m.` + (t.flow === undefined ? "" : ` Bei offenen Ventilen laufen damit ${de(t.flow)} statt ${de(r.flow_circuits)} l/h, und das Wasser kommt mit ${de(t.theta_r, 1)} statt ${de(t.theta_r_set, 1)} °C zurück.`
      + (gas && delta(t.factor, t.factor_set) ? ` Der Kessel nutzt den Brennwert schlechter: Der Wirkungsgrad sinkt von ${factor(t.factor_set)} auf ${factor(t.factor)}.` : "")
      + (t.valve > 20 ? ` Schließen Thermostate, stehen bis zu ${de(t.valve)} kPa an einem Ventil. Ab etwa 20 kPa kann es rauschen oder pfeifen.` : "")),
    [`Die Förderhöhe in kleinen Schritten senken${t.setting ? `, bis etwa ${de(t.setting, 1)} m` : ""}. Nach jedem Schritt ein bis zwei kalte Tage abwarten.`, "Vorher die Ventile abgleichen, sonst wird der fernste Heizkörper zuerst kalt."]);
  if (t && t.weak) add("pumpe-zu-schwach", "pruefen", false, "Die Heizungspumpe ist knapp eingestellt",
    `Eingestellt sind ${de(t.head, 1)} m, am kältesten Tag nötig sind etwa ${de(t.setting, 1)} m. Dann fehlt zuerst Wasser am Ende des längsten Strangs.`,
    ["Die Pumpe höher stellen, nicht den Vorlauf. Ein wärmerer Vorlauf kostet mehr als etwas Pumpenstrom."]);
  if (t && t.kwh && t.kwh > 3 * kwhNow && t.kwh > 150) add("pumpe-tauschen", "tipp", false, "Alte Pumpe tauschen",
    `Sie braucht rund ${de(t.kwh)} kWh Strom im Jahr, gut ausgewählte neue Pumpen zusammen etwa ${de(kwhNow)} kWh. Das spart rund ${de((t.kwh - kwhNow) * price.power)} € im Jahr, mehr als jede Einstellung an einer neuen Pumpe.`,
    ["Eine Hocheffizienzpumpe einbauen und beim selben Termin die Ventile abgleichen lassen."]);

  const s = c.separator, at = (row, x) => row[s.ratio.indexOf(x)];
  if (s && gas) add("weiche-ruecklauf", "pruefen", false, "Weiche: heißes Wasser läuft in den Rücklauf",
    `Fördert die Kesselpumpe mehr als die Heizkreise nehmen (hier ${de(s.flow)} l/h), fließt der Rest durch die Weiche zurück und wärmt den Rücklauf. Beim Doppelten sinkt der Wirkungsgrad von ${factor(at(s.open, 1))} auf ${factor(at(s.open, 2))}. Schließen im milden Wetter Thermostate, geschieht das auch bei richtig eingestellter Pumpe: Bei halbem Wasser sind es noch ${factor(at(s.half, 1))}.`,
    [`Die Kesselpumpe auf höchstens ${de(s.flow)} l/h einstellen. Etwas weniger schadet dem Kessel nicht, er muss dann nur wärmer laufen.`, "Besser eine Kesselpumpe, die sich nach Fühlern an der Weiche oder nach der Spreizung regelt.",
      "Den Vorlauffühler hinter die Weiche setzen, sonst merkt die Regelung zu kaltes Wasser in den Heizkreisen nicht.", "Beim nächsten Umbau prüfen, ob die Weiche überhaupt nötig ist."]);
  if (s && !gas) add("weiche-vorlauf", "pruefen", !r.separator_file, "Weiche oder Trennspeicher: beide Seiten aufeinander abstimmen",
    `Fördert die Wärmepumpe weniger als die Heizkreise nehmen (hier ${de(s.flow)} l/h), mischt sich Rücklauf in den Vorlauf. Sie muss dann heißer laufen: Bei 70 % des Wassers sinkt die Arbeitszahl von ${factor(at(s.open, 1))} auf ${factor(at(s.open, 0.7))}. Zu viel Wasser auf ihrer Seite wärmt dagegen den Rücklauf. Das kostet Pumpenstrom, und das Gerät taktet eher.`,
    [`Die Pumpe der Wärmepumpe auf mindestens ${de(Math.max(s.flow, r.flow_min))} l/h einstellen, aber nicht viel höher.`, "Mit Thermometern prüfen: Vor und hinter der Weiche soll der Vorlauf gleich warm sein."]);
  if (c.keep_open && c.keep_open.rooms) add("mindestwasser", c.keep_open.share > 0.5 ? "pruefen" : "tipp", true, "Wärmepumpe: genug Heizkörper offen lassen",
    `Ohne Weiche muss immer genug Wasser fließen, auch beim Abtauen: mindestens ${de(r.flow_min)} l/h, das sind ${de(100 * c.keep_open.share)} % von dem, was alle Heizkreise am kältesten Tag nehmen. Schließen zu viele Thermostate, schaltet das Gerät ab oder taktet.`,
    [`Diese Heizflächen zusammen reichen und sollten ganz offen bleiben: ${list(c.keep_open.rooms)}.`, "Die Raumtemperatur dort über die Heizkurve einstellen, nicht über Thermostate.", ...(c.keep_open.share > 0.7 ? ["Sind das zu viele Räume, hilft ein Überströmventil am Ende des Netzes oder ein Pufferspeicher im Rücklauf."] : [])]);

  const cost = x => x.energy * price.heat + x.pumps * price.power, rows = c.spreads.filter(x => x.ok), now = rows.find(x => Math.abs(x.spread - r.spread) < 0.05);
  // supply temperatures out of reach of the generator do not count
  const best = rows.filter(x => x.theta_v <= Math.max(gas ? 75 : 60, now ? now.theta_v : 0)).sort((a, b) => cost(a) - cost(b))[0];
  if (now && best && cost(now) - cost(best) > Math.max(10, 0.005 * cost(now))) add("spreizung", "tipp", true, `Mit ${de(best.spread)} K Spreizung läuft es günstiger`,
    `Eingestellt sind ${de(r.spread, r.spread % 1 ? 1 : 0)} K. Mit ${de(best.spread)} K sind ${de(best.theta_v, 1)} °C Vorlauf nötig und ${de(best.flow)} statt ${de(now.flow)} l/h. Wärme und Pumpenstrom kosten zusammen etwa ${de(cost(now) - cost(best))} € weniger im Jahr.`,
    ["Die Spreizung oben ändern und neu rechnen, dann passen auch Ventile und Pumpe dazu."]);
  if (gas && !s && rad) add("ueberstroemventil", "tipp", false, "Überströmventil: soll fast nie öffnen",
    "Viele Wandgeräte haben eines. Schließen Thermostate, öffnet es bei hohem Druck und schickt heißen Vorlauf direkt in den Rücklauf. Dann geht der Brennwert verloren.",
    ["Am Gerät Δp-v oder eine kleine Pumpenstufe wählen, wenn es das zulässt.", "Das Ventil erst knapp über der eingestellten Förderhöhe öffnen lassen."]);
  return out.sort((a, b) => LEVELS.indexOf(a.level) - LEVELS.indexOf(b.level));
}

// ---- renovation plan: the one room that keeps the supply temperature up at the end, from the steps of planning.plan_result ----
// {room, theta_v, rest: supply temperature the other rooms need, always: it is that room in every step}, or null
// if several rooms are close together or the water is cool anyway
const BRAKE_GAP = 3, BRAKE_FROM = 40;     // K, degC
function brakingRoom(steps) {
  const order = s => s.rooms.filter(q => q.theta_v !== null).sort((a, b) => b.theta_v - a.theta_v);
  const [top, next] = order(steps[steps.length - 1]);
  if (!next || top.theta_v < BRAKE_FROM || top.theta_v - next.theta_v < BRAKE_GAP) return null;
  return {room: top.name, theta_v: top.theta_v, rest: next.theta_v, always: steps.every(s => order(s)[0].name === top.name)};
}
window.HINTS = {hints, hydraulicHints, brakingRoom, cornerFactor, insulatedInside, LEVELS, NAME: {achtung: "Achtung", pruefen: "Vorher klären", tipp: "Tipp"}};
})();
