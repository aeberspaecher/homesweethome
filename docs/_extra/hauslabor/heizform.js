// Form for radiators and strands of the Hauslabor. It follows the pipe: every radiator is entered once, at
// its place on the strand. homesweethome.heating_form (through browser.heating_form) reads the building
// file into the form, drafts one for houses without heating, and writes the form back into the file.
(() => {
"use strict";
const {$, fmt, esc, python, paint, pyStatus, floorName, byLevel, riserDiagram} = window.HL;
let form = null, house = null, busy = false;

// kinds of emitters: how the spec of the file looks, and its fields [key, label, factor to the unit shown, min, max, step]
const HEIGHT = ["height", "Höhe, cm", 100, 30, 100, 1];
const KINDS = [
  ...["10", "11", "21", "22", "33"].map(t => ({key: "t" + t, label: `Typ ${t}`, short: "Typ " + t, make: () => ({type: +t, height: 0.6, length: 1}), is: s => String(s.type) === t,
    fields: [["height", "Höhe, cm", 100, 30, 90, 1], ["length", "Länge, cm", 100, 20, 400, 1]]})),
  ...[[0.11, "schmal, 11 cm tief"], [0.16, "mittel, 16 cm tief"], [0.22, "tief, 22 cm"]].map(([d, t]) => ({key: "g" + d, label: `Gliederheizkörper, ${t}`, short: "Glieder",
    make: () => ({kind: "gliederheizkoerper", height: 0.6, depth: d, sections: 12}), is: s => "sections" in s && Math.abs(s.depth - d) < 1e-6, fields: [HEIGHT, ["sections", "Glieder", 1, 1, 100, 1]]})),
  ...[["badheizkoerper", "Badheizkörper", 600], ["konvektor", "Konvektor", 1000], ["plattenheizkoerper", "Anderer Heizkörper, Leistung bekannt", 1500], ["gliederheizkoerper", "Gliederheizkörper, Leistung bekannt", 1500]]
    .map(([k, t, p]) => ({key: "n" + k, label: t, short: t.split(",")[0], make: () => ({kind: k, phi_n: p}), is: s => "phi_n" in s && (s.kind || "plattenheizkoerper") === k, fields: [["phi_n", "Normleistung, W", 1, 20, 20000, 10]]})),
  {key: "f", label: "Fußbodenheizung", short: "Fußboden", make: () => ({kind: "fussbodenheizung", area: 10, spacing: 0.15, system: "nass", covering: "fliesen"}), is: s => s.kind === "fussbodenheizung",
    fields: [["area", "Fläche, m²", 1, 0.5, 500, 0.5], ["spacing", "Rohrabstand, cm", 100, 5, 40, 1]]},
  ...[["w", "wandheizung", "Wandheizung", "Wand"], ["c", "deckenheizung", "Deckenheizung", "Decke"]].map(([key, kind, label, short]) => ({key, label, short,
    make: () => ({kind, area: 10, spacing: 0.1, system: "putz"}), is: s => s.kind === kind, fields: [["area", "Fläche, m²", 1, 0.5, 500, 0.5], ["spacing", "Rohrabstand, cm", 100, 5, 40, 1]]}))];
const SURFACES = ["f", "w", "c"], isSurface = s => SURFACES.includes(kindOf(s).key);
// build-up of a heated floor (constants.FLOOR_SYSTEMS, FLOOR_COVERINGS), instead of an output q assumed in the file
const SYSTEMS = [["", "nicht bekannt"], ["nass", "Nassestrich"], ["duennschicht", "Dünnschicht"], ["gefraest", "eingefräst"], ["trocken", "Trockenbau"]];
const PANELS = [["", "nicht bekannt"], ["putz", "im Putz auf der Wand"], ["putz_daemmung", "im Putz auf Innendämmung"], ["platte", "Platten mit Rohren"]];
const COVERINGS = [["ohne", "ohne Belag"], ["fliesen", "Fliesen"], ["vinyl", "Vinyl"], ["laminat", "Laminat"], ["parkett", "Parkett, 15 mm"], ["teppich", "Teppich"]];
const isFloor = s => s.kind === "fussbodenheizung";
const systemOf = s => s.system ?? (isFloor(s) ? ["covering", "screed", "insulation"].some(k => k in s) ? "nass" : "" : "q" in s ? "" : "putz");
const options = (list, v) => list.map(([k, t]) => `<option value="${k}"${k === v ? " selected" : ""}>${t}</option>`).join("");
const floorSelects = s => {
  const sys = systemOf(s), cov = s.covering ?? "fliesen";
  return `<label style="width:13em">Aufbau<select data-f="system">${options(isFloor(s) ? SYSTEMS : PANELS, sys)}</select></label>`
    + (sys && isFloor(s) ? `<label style="width:9em">Belag<select data-f="covering">${options(typeof cov === "number" ? [...COVERINGS, [cov, `R = ${fmt(cov, 2)} m²K/W`]] : COVERINGS, cov)}</select></label>` : "");
};
// what stands in front of a radiator (constants.EMITTER_INSTALLATION), a number in the file is a factor of its own
const INSTALLED = [["", "frei"], ["verkleidung_glieder", "Glieder, verkleidet"], ["verkleidung_glieder_offen", "Glieder, offene Verkleidung"], ["verkleidung_einreihig", "Typ 10, verkleidet"],
  ["verkleidung_einreihig_konvektor", "Typ 11, verkleidet"], ["verkleidung_mehrreihig", "Typ 21 bis 33, verkleidet"], ["moebel_vor_nische", "Möbel davor"], ["sessel", "Sessel davor"], ["gardine_duenn", "dünne Gardine davor"], ["nische_anstossend", "stößt oben an die Nische"]];
const installSelect = v => `<label style="width:11em">Einbau<select data-f="install">${(typeof v === "number" ? [...INSTALLED, [v, `Leistung ${fmt(100 * v)} %`]] : INSTALLED).map(([k, t]) => `<option value="${k}"${k === (v === "frei" ? "" : v ?? "") ? " selected" : ""}>${t}</option>`).join("")}</select></label>`;
const kindOf = s => KINDS.find(k => k.is(s)) || KINDS.find(k => k.key === "f");
const round = (x, n = 4) => typeof x === "number" && isFinite(x) ? +x.toFixed(n) : null;
const size = s => { const k = kindOf(s), n = v => fmt(100 * v);
  return k.key[0] === "t" ? `${k.short} ${n(s.height)}×${n(s.length)}` : k.key[0] === "g" ? `${fmt(s.sections)} Glieder` : SURFACES.includes(k.key) ? `${fmt(s.area)} m²${k.key === "f" ? "" : " " + k.short}` : `${fmt(s.phi_n)} W`; };

// help for the choice of the return: both strands side by side, pipes as thick as the water they carry
function returnPicture(tich) {
  const xs = [96, 166, 236, 306], w = [7, 5.5, 4, 2.5], line = (d, c, k) => `<path d="${d}" fill="none" stroke="var(--${c})" stroke-width="${k}"/>`;
  let g = "";
  xs.forEach((x, i) => {
    const from = i ? xs[i - 1] : 50;
    g += line(`M${from} 24H${x}`, "brick", w[i]) + line(`M${x} 24V44`, "brick", 2.5) + line(`M${x + 14} 62V84`, "cold", 2.5);
    if (!tich) g += line(`M${i ? from + 14 : 50} 84H${x + 14}`, "cold", w[i]);
    else if (i) g += line(`M${from + 14} 84H${x + 14}`, "cold", w[4 - i]);
    g += `<rect x="${x - 13}" y="44" width="40" height="18" fill="var(--panel)" stroke="var(--ink)" stroke-width="1.6"/><text x="${x + 7}" y="57.5" text-anchor="middle" font-size="12" fill="var(--ink)">${i + 1}</text>`;
  });
  if (tich) g += line("M320 84H338V104H50", "cold", w[0]) + `<text x="190" y="122" text-anchor="middle" font-size="12" fill="var(--mute)">drittes Rohr ohne Abzweig</text>`;
  return `<figure style="margin:0;flex:1 1 280px;max-width:420px"><svg viewBox="0 0 350 128" role="img" aria-label="${tich ? "Der Rücklauf beginnt am ersten Heizkörper, wird zum letzten hin dicker und läuft in einem dritten Rohr zurück" : "Vor- und Rücklauf enden beide am letzten Heizkörper und werden gemeinsam dünner"}">${g}<rect x="4" y="12" width="46" height="102" rx="4" fill="var(--panel)" stroke="var(--ink)" stroke-width="2"/><text x="27" y="67" text-anchor="middle" font-size="12" font-weight="600" fill="var(--ink)">Gerät</text></svg><figcaption class="note" style="margin-top:2px"><b>${tich ? "läuft weiter (Tichelmann)" : "kehrt um (üblich)"}</b></figcaption></figure>`;
}
const RETURN_HELP = `<details class="hl" id="hf-return" style="margin:12px 0"><summary>Kehrt der Rücklauf um oder läuft er weiter (Tichelmann)?</summary><div class="hl-body">
  <div style="display:flex;flex-wrap:wrap;gap:8px 24px">${returnPicture(false)}${returnPicture(true)}</div>
  <p>Im Zweifel ist „kehrt um“ richtig. So erkennen Sie Tichelmann, am besten im Keller oder im Schacht, wo die Rohre offen liegen:</p>
  <ul><li><b>Reihenfolge:</b> Der Rücklauf beginnt an dem Heizkörper, den der Vorlauf zuerst erreicht. Am letzten endet der Vorlauf, der Rücklauf geht weiter. Das ist das sichere Merkmal.</li>
  <li><b>Rohrdicke:</b> Vorn ist der Vorlauf dick und der Rücklauf dünn, hinten umgekehrt. Beim üblichen Strang sind beide Rohre an jeder Stelle gleich dick.</li>
  <li><b>Drittes Rohr:</b> Daneben läuft ein dickes Heizungsrohr ohne Abzweig zurück. Geht die Leitung als Ring um das Haus, fehlt es.</li>
  <li><b>Probe im Heizbetrieb:</b> Alle Ventile öffnen, dann den letzten Heizkörper schließen und warten. Werden dort beide Rohre kühl, kehrt der Rücklauf um. Bleibt der Rücklauf warm, läuft er weiter.</li></ul>
  <p>Hängen beide Anschlüsse eines Heizkörpers an demselben Rohr, ist es eine Einrohrheizung, nicht Tichelmann. Dafür „Einrohrring (nur ein Rohr)“ wählen.</p>
  <p class="note">Tichelmann macht die Wege gleich lang, nicht den Bedarf gleich groß. Ventile voreinstellen muss man meist trotzdem. Gerechnet wird mit einem dritten Rohr so lang wie der ganze Vorlauf. Endet Ihr Ring am Gerät, braucht die Pumpe etwas weniger, die Ventilwerte bleiben gleich. Mehr dazu in der Hilfe: <a href="hilfe.html#hilfe=w-hydraulik" data-hilfe="w-hydraulik">Wie das Wasser fließt</a>.</p></div></details>`;

$("hf-body").innerHTML = `<p class="note" style="margin-top:0">Gehen Sie vom Gerät aus das Rohr entlang und tragen Sie die Heizkörper in der Reihenfolge ein, in der das Wasser sie erreicht. Steht das Gerät mitten im Haus, beginnt dort meist ein Strang nach oben und einer nach unten.</p>
  <p class="verdict" id="hf-info"></p>
  <div class="ws-top"><label for="hf-gen">Wo steht das Gerät?<select id="hf-gen"></select><small>Kessel, Therme oder Innengerät</small></label></div>
  <label class="chk" style="display:flex;align-items:center;gap:8px;min-height:40px;margin:4px 0"><input type="checkbox" id="hf-sep" style="width:20px;margin:0"> Zwischen Gerät und Heizkreisen sitzt eine hydraulische Weiche oder ein Trennspeicher</label>
  <div class="ws-btns"><button type="button" id="hf-move">Stränge für dieses Geschoss neu aufteilen</button><button type="button" id="hf-draft">Neuer Vorschlag</button></div>
  ${RETURN_HELP}
  <div id="hf-circuits"></div>
  <div class="ws-btns"><button type="button" data-do="circuit">Weiteren Heizkreis anlegen</button></div>
  <p class="note" id="hf-rooms"></p>
  <h4>So liegt das Rohrnetz</h4><div id="hf-view"></div>
  <div class="ws-btns"><button type="button" class="go" id="hf-save">Übernehmen und rechnen</button></div>
  <p class="py-status"></p><p class="warn" id="hf-err" role="alert"></p>
  <p class="note">Das Formular schreibt Heizkörper und Stränge in die Gebäudedatei, alles andere darin bleibt. Kommentare gehen dabei verloren. Ein Beispielhaus wird zu Ihrem eigenen Haus. Rohrlängen darf man schätzen. Beim Durchmesser hilft es, das Rohr außen zu messen: Kupfer 15 mm hat innen 13, 18 mm hat 16, 22 mm hat 20, 28 mm hat 25 mm. Leistungen sind typische Katalogwerte; steht am Heizkörper eine Normleistung, ist sie genauer. Üblich ist der Zweirohranschluss. Beim Einrohr-Hahnblock fließt nur ein Teil des Wassers durch den Heizkörper, der Rest durch den Bypass, und beides speist die Heizkörper dahinter. Üblich sind 35 % und ein kvs-Wert um 1,6 m³/h; genauer steht es im Datenblatt des Ventils.</p>`;

const at = el => { const [c, s, r] = (el.closest("[data-at]")?.dataset.at || "").split(".").map(x => x === "" || x === undefined ? null : +x); return {c, s, r}; };
const circuit = p => form.circuits[p.c], strand = p => circuit(p).strands[p.s], row = p => strand(p).rows[p.r];
const input = (label, f, v, attrs, w = 6) => `<label style="width:${w}em">${label}<input type="number" data-f="${f}" value="${v ?? ""}" ${attrs} inputmode="decimal"></label>`;
const btn = (what, t, name, off = false) => `<button type="button" class="mini" data-do="${what}" aria-label="${name}" title="${name}"${off ? " disabled" : ""}>${t}</button>`;
// what a one-pipe block means for the rows behind it, said where it is chosen
const BY_HELP = `<button type="button" class="mini" data-hilfe="bypass">Hilfe</button>`;
const blockNote = (s, k) => !s.rows[k].onepipe ? "" : s.layout === "tichelmann" ? `<p class="warn">Ein Hahnblock geht nicht zusammen mit einem Tichelmann-Rücklauf. ${BY_HELP}</p>`
  : s.layout === "einrohr" ? "" : k === s.rows.length - 1 ? `<p class="warn">Hinter dem Hahnblock fehlt noch ein Heizkörper, den sein Bypass speist: „+ Heizkörper ans Ende“. ${BY_HELP}</p>`
  : `<p class="note hf-by">↳ Alles ab hier hängt am Bypass dieses Hahnblocks. ${BY_HELP}</p>`;

function rowHtml(x, at, n, ring) {
  const k = kindOf(x.spec), i = +at.split(".")[2];
  return `<div class="hf-row" data-at="${at}"><b class="hf-n">${i + 1}</b>
    <label style="width:10em">Raum<select data-f="room">${form.rooms.map(r => `<option${r.name === x.room ? " selected" : ""} value="${esc(r.name)}">${esc(r.name)}</option>`).join("")}</select></label>
    <label style="width:11em">Bauart<select data-f="kind">${KINDS.map(q => `<option value="${q.key}"${q === k ? " selected" : ""}>${q.label}</option>`).join("")}</select></label>
    ${k.fields.map(([f, t, u, lo, hi, st]) => input(t, "spec." + f, round((x.spec[f] ?? NaN) * u, 2), `min="${lo}" max="${hi}" step="any"`, 7)).join("")}
    ${isSurface(x.spec) ? floorSelects(x.spec) : installSelect(x.spec.installation)}
    ${input(i ? "Rohr davor, m" : "Rohr ab Gerät, m", "length", round(x.length, 2), 'min="0" max="200" step="any"', 8.5)}
    ${input("Rohr innen, mm", "d", round(x.d * 1000, 1), 'min="6" max="100" step="any"', 7.5)}
    ${isSurface(x.spec) || ring ? "" : `<label style="width:9.6em">Anschluss<select data-f="block"><option value="">Zweirohr</option><option value="1"${x.onepipe ? " selected" : ""}>Hahnblock</option></select></label>`}
    ${x.onepipe ? input("Anteil Heizkörper, %", "onepipe", round(100 * x.onepipe, 1), 'min="5" max="90" step="any"', 10) + input("kvs Hahnblock, m³/h", "kvs", round(x.kvs, 2), 'min="0.2" max="10" step="any"', 10) : ""}
    <span class="hf-b">${btn("up", "↑", "früher am Strang", !i)}${btn("down", "↓", "später am Strang", i === n - 1)}${btn("copy", "+", "darunter noch einen einfügen")}${btn("del", "✕", "Heizkörper löschen")}</span></div>`;
}
function draw() {
  $("hf-gen").innerHTML = byLevel(form.levels).map(f => `<option value="${esc(f)}"${f === form.generator ? " selected" : ""}>${esc(floorName(f))}</option>`).join("");
  $("hf-sep").checked = !!form.separator;
  $("hf-circuits").innerHTML = form.circuits.map((c, i) => `<fieldset class="hf-c" data-at="${i}"><legend>Heizkreis ${i + 1}</legend>
    <div class="hf-row"><label style="width:12em">Name<input type="text" data-f="name" maxlength="40" value="${esc(c.name)}"></label>${input("Vorlauf, °C", "theta_v", round(c.theta_v, 1), 'min="25" max="95" step="any"', 7)}${input("Rücklauf, °C", "theta_r", round(c.theta_r, 1), 'min="20" max="90" step="any"', 7)}
      <label class="chk"><input type="checkbox" data-f="mixed"${c.mixed ? " checked" : ""}> eigener Mischer</label>${form.circuits.length > 1 ? `<span class="hf-b">${btn("delcircuit", "✕", "Heizkreis löschen")}</span>` : ""}</div>
    ${c.strands.map((s, j) => `<div class="hf-s" data-at="${i}.${j}"><div class="hf-row"><label style="width:14em">Strang<input type="text" data-f="name" maxlength="40" value="${esc(s.name)}"></label>
        <label style="width:14em">Rücklauf<select data-f="layout"><option value="zweirohr">kehrt um (üblich)</option><option value="tichelmann"${s.layout === "tichelmann" ? " selected" : ""}>läuft weiter (Tichelmann)</option><option value="einrohr"${s.layout === "einrohr" ? " selected" : ""}>Einrohrring (nur ein Rohr)</option></select></label>${s.layout === "einrohr" ? input("Rohr zurück, m", "home", round(s.home ?? s.rows[0]?.length ?? 5, 2), 'min="0" max="200" step="any"', 8.5) : ""}<span class="hf-b">${btn("delstrand", "✕", "Strang löschen")}</span></div>
      ${s.rows.map((x, k) => rowHtml(x, `${i}.${j}.${k}`, s.rows.length, s.layout === "einrohr") + blockNote(s, k)).join("")}
      <button type="button" class="mini" data-do="row">+ Heizkörper ans Ende</button></div>`).join("")}
    <div class="ws-btns"><button type="button" data-do="strand">Weiteren Strang anlegen</button></div></fieldset>`).join("");
  preview();
}
function preview() {
  const rows = form.circuits.flatMap(c => c.strands.flatMap(s => s.rows)), floorOf = Object.fromEntries(form.rooms.map(r => [r.name, r.floor]));
  const miss = form.rooms.filter(r => !rows.some(x => x.room === r.name));
  $("hf-rooms").innerHTML = miss.length ? `Noch ohne Heizkörper: ${miss.map(r => `<b>${esc(r.name)}</b> (${fmt(r.phi)} W)`).join(", ")}. Das darf so bleiben, wenn der Raum wirklich keinen hat. Seine Wärme fehlt dann in der Rechnung.` : "Alle beheizten Räume haben eine Heizfläche.";
  $("hf-view").innerHTML = rows.length ? riserDiagram({levels: form.levels, floor: form.generator, separator_file: form.separator, pipes: [], tight: [], loud: [], short: [],
    circuits: form.circuits.map((c, i) => ({name: String(i), strands: c.strands.filter(s => s.rows.length).map((s, j) => ({name: s.name || String(j), layout: s.layout, rows: s.rows.map(x => ({
      emitter: x.room, floor: floorOf[x.room], d: 1000 * (x.d || 0.016), underfloor: isSurface(x.spec), onepipe: x.onepipe, sub: [size(x.spec), `${fmt(x.length || 0, 1)} m Rohr`, ...(x.onepipe ? [`Hahnblock`] : [])].slice(-2)}))}))}))}) : `<p class="note">Noch kein Heizkörper eingetragen.</p>`;
}

async function call(action, generator = "") {
  const text = await window.HL.houseText(), hb = await python();
  await paint();
  const r = JSON.parse(hb.heating_form(text, JSON.stringify(form), generator, action));
  if (r.error) throw new Error(r.error);
  r.from = r.generator;              // where the strands of the form begin
  return r;
}
async function work(f) {
  if (busy) return;
  busy = true; $("hf-err").textContent = "";
  for (const b of $("hf-body").querySelectorAll("button")) b.disabled = true;
  try { await f(); }
  catch (e) { $("hf-err").textContent = e.message; pyStatus(""); }
  finally { busy = false; for (const b of $("hf-body").querySelectorAll("button")) b.disabled = false; if (form) draw(); }
}
// the building file with the drafted radiators (or what the form shows by now), for a house that has none
window.HL.heatingDraft = async () => {
  const text = await window.HL.houseText(), hb = await python();
  const ask = (f, action) => { const r = JSON.parse(hb.heating_form(text, JSON.stringify(f), "", action)); if (r.error) throw new Error(r.error); return r; };
  const own = form && house === window.HL.house() ? form : null;
  return {text: ask(own || ask(null, "read"), "write").yaml, own: !!own};
};
const info = t => { $("hf-info").textContent = t; };
const draft = () => info("Das ist ein Vorschlag: Plattenheizkörper passend zur Heizlast, Rohre geschätzt. Bitte durch Ihre Heizkörper und Stränge ersetzen.");
const load = () => work(async () => {
  const h = window.HL.house();
  pyStatus("Lese die Heizung des Hauses …");
  form = await call("read"); pyStatus("");
  house = h;
  if (form.drafted) draft(); else info(form.loose.length ? `Aus der Gebäudedatei gelesen. ${form.loose.length} Heizflächen hängen dort an keinem Strang und fehlen hier: ${form.loose.map(x => x.room).join(", ")}.` : "Aus der Gebäudedatei gelesen.");
});
const refresh = () => { if ($("hf-box").open && window.HL.house() !== house && window.HL.hasSource()) return load(); };
$("hf-box").addEventListener("toggle", refresh);

$("hf-body").addEventListener("input", e => {
  const f = e.target.dataset.f, p = at(e.target);
  if (!f || !form || e.target.tagName === "SELECT" || e.target.type === "checkbox") return;
  const v = e.target.type === "number" ? round(e.target.valueAsNumber, 4) : e.target.value;
  const t = p.r !== null && p.r !== undefined ? row(p) : p.s !== null && p.s !== undefined ? strand(p) : circuit(p);
  if (f.startsWith("spec.")) { const k = kindOf(t.spec).fields.find(q => q[0] === f.slice(5)); t.spec[k[0]] = v === null ? null : round(v / k[2]); }
  else t[f] = v === null ? v : f === "d" ? round(v / 1000, 5) : f === "onepipe" ? round(v / 100) : v;
  preview();
});
$("hf-body").addEventListener("change", e => {
  const f = e.target.dataset.f, p = at(e.target);
  if (e.target.id === "hf-gen") { form.generator = e.target.value; preview(); return; }
  if (e.target.id === "hf-sep") { form.separator = e.target.checked; preview(); return; }
  if (!f || !form) return;
  if (f === "mixed") circuit(p).mixed = e.target.checked;
  else if (f === "layout") {
    const s = strand(p), was = s.layout;
    s.layout = e.target.value;
    // in a one-pipe ring every radiator hangs on a block; back to two pipes, none does
    if (s.layout === "einrohr") for (const x of s.rows) { if (!x.onepipe) Object.assign(x, {onepipe: 0.35, kvs: 1.6}); }
    else if (was === "einrohr") for (const x of s.rows) x.onepipe = 0;
    else if (!s.rows.some(x => x.onepipe)) { preview(); return; }
    draw(); $("hf-body").querySelector(`[data-at="${p.c}.${p.s}"] [data-f="layout"]`)?.focus();      // the note at the block changes
  }
  else if (f === "room") { row(p).room = e.target.value; row(p).name = ""; preview(); }
  else if (f === "block") { Object.assign(row(p), {onepipe: e.target.value ? 0.35 : 0, kvs: 1.6}); draw(); focus(p, "block"); }
  else if (f === "install") {
    const x = row(p).spec, v = e.target.value;
    if (!v) delete x.installation; else x.installation = isNaN(v) ? v : +v;
  }
  else if (f === "system") {
    const x = row(p).spec, v = e.target.value;
    if (v) { for (const k of ["q", "theta_v", "theta_r"]) delete x[k]; x.system = v; if (isFloor(x)) x.covering ??= "fliesen"; for (const k of ["screed", "plaster"]) delete x[k]; }
    else { for (const k of ["system", "covering", "screed", "plaster", "insulation"]) delete x[k]; x.q = 50; }
    draw(); focus(p, "system");
  }
  else if (f === "covering") { const v = e.target.value; row(p).spec.covering = isNaN(v) ? v : +v; }
  else if (f === "kind") { row(p).spec = KINDS.find(k => k.key === e.target.value).make(); if (isSurface(row(p).spec)) row(p).onepipe = 0; draw(); focus(p, "kind"); }
});
function focus(p, f) { $("hf-body").querySelector(`[data-at="${p.c}.${p.s}.${p.r}"] [data-f="${f}"]`)?.focus(); }
// the next room without radiator, else the one before
function nextRow(like, ring = false) {
  const used = new Set(form.circuits.flatMap(c => c.strands.flatMap(s => s.rows.map(x => x.room)))), r = form.rooms.find(q => !used.has(q.name));
  return {room: r ? r.name : like ? like.room : form.rooms[0].name, name: "", length: 4, d: like ? like.d : 0.016, ...(ring ? {onepipe: 0.35, kvs: 1.6} : {}),
    spec: like ? JSON.parse(JSON.stringify(like.spec)) : KINDS[3].make()};
}
$("hf-body").addEventListener("click", e => {
  const b = e.target.closest("[data-do]");
  if (!b || !form || busy) return;
  const p = at(b), what = b.dataset.do, rows = p.s !== null && p.s !== undefined ? strand(p).rows : null;
  let goal = null;
  if (what === "up" || what === "down") { const q = p.r + (what === "up" ? -1 : 1); [rows[p.r], rows[q]] = [rows[q], rows[p.r]]; goal = {...p, r: q}; }
  else if (what === "copy") { rows.splice(p.r + 1, 0, nextRow(rows[p.r], strand(p).layout === "einrohr")); goal = {...p, r: p.r + 1}; }
  else if (what === "row") { rows.push(nextRow(rows[rows.length - 1], strand(p).layout === "einrohr")); goal = {...p, r: rows.length - 1}; }
  else if (what === "del") rows.splice(p.r, 1);
  else if (what === "strand") circuit(p).strands.push({name: `Strang ${circuit(p).strands.length + 1}`, layout: "zweirohr", rows: [nextRow(null)]});
  else if (what === "delstrand") circuit(p).strands.splice(p.s, 1);
  else if (what === "delcircuit") form.circuits.splice(p.c, 1);
  else if (what === "circuit") form.circuits.push({name: form.circuits.some(c => c.name === "Fußbodenheizung") ? `Heizkreis ${form.circuits.length + 1}` : "Fußbodenheizung", theta_v: 40, theta_r: 33, mixed: true,
    strands: [{name: "Verteiler", layout: "zweirohr", rows: [{...nextRow(null), spec: KINDS.find(k => k.key === "f").make()}]}]});
  form.from = form.generator;        // whoever rebuilds the strands draws them from the chosen storey
  draw();
  if (goal) focus(goal, "room");
});
$("hf-move").addEventListener("click", () => work(async () => {
  // the strands still belong to the storey they were drawn for
  const to = $("hf-gen").value, from = form.from;
  if (to === from) { info(`Die Stränge beginnen schon im ${floorName(to)}.`); return; }
  form.generator = from;
  try { form = await call("reroute", to); } catch (e) { form.generator = to; throw e; }
  info(`Die Stränge sind im ${floorName(to)} aufgeteilt, die Rohre bleiben dieselben.${form.circuits.some(c => c.strands.some(s => s.rows.some(x => x.onepipe))) ? " Einrohrringe und Stränge mit Hahnblock behalten ihre Richtung und bekommen eine längere Zuleitung." : ""} Bitte prüfen, ob das bei Ihnen so ist.`);
}));
$("hf-draft").addEventListener("click", () => work(async () => { form = await call("suggest", $("hf-gen").value); draft(); }));
$("hf-save").addEventListener("click", () => work(async () => {
  for (const el of $("hf-circuits").querySelectorAll("input")) if (!el.checkValidity()) { el.reportValidity(); return; }
  const r = await call("write");
  const own = window.HL.house().own;
  if (!await window.HL.analyseText(r.yaml, {fresh: !own, rebuilt: true})) throw new Error($("ed-warn").textContent || "Das Haus ließ sich nicht rechnen.");
  house = window.HL.house();
  form = await call("read");
  info(`✓ ${own ? "Aktualisiert" : "Als eigenes Haus angelegt und ausgewählt"}: „${window.HL.houseName(house)}“. Es ist in diesem Browser gespeichert. Der Abgleich darunter rechnet schon mit Ihren Heizkörpern.`);
  window.HL.openTool("hb", true);
}));
// another house: its own heating; unsaved entries of the old one are gone, as in the editor
$("hz-edit").addEventListener("click", () => { window.HL.openTool("hb"); $("hf-box").open = true; $("hf-box").scrollIntoView({behavior: "smooth"}); });
window.HL.onHeatingHouse = () => { if (!busy) { form = null; house = null; info(""); $("hf-circuits").innerHTML = $("hf-view").innerHTML = $("hf-rooms").textContent = ""; refresh(); } };
})();
