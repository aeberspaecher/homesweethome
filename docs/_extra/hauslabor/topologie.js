// "Rohre neu ordnen" of the Hauslabor, experimental: other ways to connect the radiators, on the pipes that are
// there. homesweethome.heating_topology searches (through browser.tool) and says what it had to assume; this file
// asks, compares before and after, and draws both. The panel itself is in werkzeuge.js.
(() => {
"use strict";
const {$, fmt, esc, python, pyPackage, pyStatus, kit, riserDiagram, floorName} = window.HL;
const {TOOLS, ask, invalidate, out, fig, badge, key, climate, renovated, hasCircuits, eur, adopt, deviceCosts, funding} = kit;
const val = id => $(id).value, numOf = id => { const v = $(id).valueAsNumber; return isFinite(v) ? v : null; };
const AMBER = "#c98a00", kwh = x => fmt(x) + " kWh", kw = x => fmt(x / 1000, 1) + " kW", m = x => fmt(x, 1) + " m";
const signed = (x, unit) => `${x > 0 ? "+" : x < 0 ? "−" : "±"}${fmt(Math.abs(x))} ${unit}`;
let now = null, pick = 0;

// ---- form: what depends on the house ------------------------------------------------------------------------
const UNKNOWN = "weiß ich nicht";
function houseForm() {
  const h = window.HL.house(), floors = h.floors || [], heat = h.heating || {};
  const levels = Array.isArray(heat.levels) && heat.levels.length ? heat.levels : floors.map(f => f.name);
  const rooms = f => (floors.find(x => x.name === f)?.rooms || []).map(r => r.name), at = heat.generator || levels[0];
  const options = names => `<option value="">${UNKNOWN}</option>` + names.map(n => `<option value="${esc(n)}">${esc(n)}</option>`).join("");
  $("tp-room").innerHTML = options(rooms(at));
  $("tp-room").closest("label").hidden = !rooms(at).length;
  $("tp-risers").innerHTML = levels.slice(1).filter(f => rooms(f).length).map(f =>
    `<label for="tp-r-${esc(f)}">Rohre kommen ins ${esc(floorName(f))} im Raum<select id="tp-r-${esc(f)}" data-riser="${esc(f)}">${options(rooms(f))}</select><small>dort, wo sie durch die Decke gehen</small></label>`).join("");
  $("tp-closed").innerHTML = floors.flatMap(f => f.rooms.map(r => `<label class="chk"><input type="checkbox" id="tp-x-${esc(r.name)}" data-closed="${esc(r.name)}"> ${esc(r.name)}</label>`)).join("");
  for (const id of ["tp-tv", "tp-now", "tp-pf", "tp-ph", "tp-q", "tp-pw"]) $(id).value = "";
  $("tp-old").value = window.HL.state().heat === "wp" ? "waermepumpe" : "gas";
  $("tp-src").value = "waermepumpe";
  source();
}
function source() { $("tp-q").closest("label").hidden = val("tp-src") === "gas"; }
window.HL.onTopologyHouse = houseForm;
window.HL.onTopologyForm = source;
$("tp-src").addEventListener("change", source);
$("t-topo").addEventListener("change", e => { if (e.target.closest(".ws-top, .hl-body") && !e.target.dataset.price) invalidate($("wpa-topo").checked ? ["topo", "wpa"] : ["topo"]); });

// ---- drawings -----------------------------------------------------------------------------------------------
function riser(r, source, circuits, separator, flow, touched) {
  const used = new Set([r.floor, ...circuits.flatMap(c => c.strands.flatMap(s => s.rows.map(t => t.floor)))]);
  return riserDiagram({source, levels: Object.fromEntries(Object.entries(r.levels).filter(([f]) => used.has(f))), floor: r.floor, separator_file: separator, flow_circuits: flow, circuits, pipes: touched.map(emitter => ({emitter})), tight: [], loud: [], short: []});
}
const LINE = {bleibt: ["var(--brick)", 3, ""], neu: [AMBER, 6, ""], tausch: [AMBER, 4, ' stroke-dasharray="10 5"'], still: ["var(--mute)", 2.5, ' stroke-dasharray="3 6"']};
// one storey seen from above: rooms, radiators and one line per pair of pipes
function plan(r, floor, pipes, label) {
  const rooms = r.plans[floor], all = Object.values(r.plans).flat().flatMap(q => q.poly), W = Math.max(...all.map(p => p[0])), H = Math.max(...all.map(p => p[1])), k = 400 / Math.max(W, H, 1);
  const X = x => (12 + x * k).toFixed(1), Y = y => (12 + (H - y) * k).toFixed(1);
  const shape = rooms.map(q => { const x = q.poly.map(p => p[0]), y = q.poly.map(p => p[1]), w = (Math.max(...x) - Math.min(...x)) * k, short = q.name.length * 7.4 > w - 8 ? q.name.slice(0, Math.max(3, Math.floor((w - 14) / 7.4))) + "." : q.name;
    return `<polygon points="${q.poly.map(p => `${X(p[0])},${Y(p[1])}`).join(" ")}" fill="var(--panel)" stroke="var(--mute)" stroke-width="1.5"/><text x="${+X(Math.min(...x)) + 7}" y="${+Y(Math.max(...y)) + 17}" font-size="13" fill="var(--mute)">${esc(short)}</text>`; }).join("");
  const order = ["still", "bleibt", "tausch", "neu"], marks = [];
  const lines = [...pipes].sort((a, b) => order.indexOf(a.state) - order.indexOf(b.state)).map(p => {
    const [c, w, dash] = LINE[p.state];
    p.points.forEach((q, i) => { const n = p.points[i + 1]; if (n && n[2] !== q[2] && (q[2] === floor || n[2] === floor)) marks.push(`<circle cx="${X(q[0])}" cy="${Y(q[1])}" r="6.5" fill="var(--panel)" stroke="${c}" stroke-width="3"/>`); });
    const parts = [];
    for (const q of p.points) if (q[2] === floor) parts.push(`${X(q[0])} ${Y(q[1])}`);
    return parts.length > 1 ? `<path d="M${parts.join("L")}" fill="none" stroke="${c}" stroke-width="${w}"${dash} stroke-linejoin="round"/>` : "";
  }).join("");
  const spots = Object.entries(r.places).filter(([, p]) => p[2] === floor).map(([n, p]) => n === "Gerät"
    ? `<rect x="${X(p[0]) - 23}" y="${Y(p[1]) - 11}" width="46" height="22" rx="4" fill="var(--ink)"/><text x="${X(p[0])}" y="${+Y(p[1]) + 5}" text-anchor="middle" font-size="13" font-weight="700" fill="var(--panel)">Gerät</text>`
    : `<rect x="${X(p[0]) - 6}" y="${Y(p[1]) - 6}" width="12" height="12" fill="var(--ink)"><title>${esc(n)}</title></rect>`).join("");
  return `<svg viewBox="0 0 ${(W * k + 24).toFixed(0)} ${(H * k + 24).toFixed(0)}" role="img" aria-label="${label}, ${esc(floorName(floor))}" style="width:100%;max-width:460px">${shape}${lines}${marks.join("")}${spots}</svg>`;
}
function plans(r, p) {
  const used = Object.keys(r.plans).filter(f => [...r.today.drawing, ...p.drawing].some(q => q.points.some(x => x[2] === f)));
  return used.map(f => `<h4>${esc(floorName(f))}</h4><div class="ws-res"><div><p class="note">Heute</p>${plan(r, f, r.today.drawing, "Rohre heute")}</div><div><p class="note">Neu</p>${plan(r, f, p.drawing, "Rohre nach dem Umbau")}</div></div>`).join("");
}

window.HL.topologyPlans = plans;

// ---- words and numbers --------------------------------------------------------------------------------------
const PROBLEM = {druck: "Pumpe im Gerät schafft den Druck nicht", menge: "zu wenig Wasser für das Gerät", zu_viel: "mehr Wasser, als die Gerätepumpe fördert", pumpe: "übliche Pumpe zu schwach"};
const FUEL = s => s.source === "gas" ? "Gas" : "Strom", DEVICE = {gas: "Gaskessel", waermepumpe: "Wärmepumpe"};
const spent = s => s.invest + (s.device ? s.device.paid : 0);
function verdict(r) {
  const p = r.proposals[0], K = r.keep;
  if (!p) return `Mit diesen Angaben hat die Suche keine andere Verrohrung gefunden, die funktioniert.${K ? " Die heutige kann bleiben." : " Auch die heutige hält nicht alle Grenzen ein. Oft hilft ein anderer Vorlauf oder ein höherer Höchstbetrag."}`;
  const b = p.benefit, dev = r.switched ? `Mit ${r.source === "gas" ? "dem neuen Gaskessel" : "der Wärmepumpe"}: ` : "";
  if (!p.worth) return `${dev}Die heutige Verrohrung ist schon gut. Die beste andere Lösung wäre über ${fmt(r.years)} Jahre ${eur(-b.against_keep)} teurer. Sie steht unten nur zum Vergleich.`;
  if (K) return `${dev}Eine andere Verrohrung lohnt sich: Über ${fmt(r.years)} Jahre ist sie ${eur(b.against_keep)} günstiger, als die alte herzurichten.`;
  return `Mit der heutigen Verrohrung${r.radiators.length ? " und diesen Heizkörpern" : ""} geht es ${r.switched ? `mit ${r.source === "gas" ? "dem neuen Gaskessel" : "der Wärmepumpe"} ` : "so "}nicht${r.why.length ? ` (${r.why.map(q => PROBLEM[q]).join(", ")})` : ""}. Dieser Umbau schafft es für ${eur(p.state.invest)}.`;
}
// what the work is good for, in sentences: money, heat, supply, pump
function benefits(r, p) {
  const b = p.benefit, s = p.state, t = r.today.state, K = r.keep, li = [];
  const dev = r.switched, D = s.device;
  const payback = b.payback === null ? "Durch die Ersparnis allein kommt das Geld nicht zurück." : b.payback > r.years ? `Die Ersparnis holt das erst nach ${fmt(b.payback)} Jahren herein.` : `Die Ersparnis holt das in ${fmt(b.payback, b.payback < 10 ? 1 : 0)} Jahren herein.`;
  const saves = x => x >= 0 ? `spart ${eur(x)}` : `kostet ${eur(-x)} mehr`;
  li.push(`<b>Kosten im Jahr:</b> Die Heizung ${saves(b.running)} im Jahr gegenüber heute (${eur(s.running)} statt ${eur(t.running)}). ${FUEL(s)}: ${eur(s.energy_cost)} statt ${eur(t.energy_cost)}${dev ? ` für ${FUEL(t)}` : ""}.${t.pumps === null ? "" : ` Pumpen: ${eur(s.pumps_cost)} statt ${eur(t.pumps_cost)}.`}`
    + (K && b.running - b.topology > 1 ? ` Davon bringt die neue Verrohrung ${eur(b.topology)}, der Rest käme auch mit der alten${dev ? ", durch das neue Gerät" + (r.radiators.length ? ", größere Heizkörper" : "") + " und den Abgleich" : r.radiators.length ? ", durch neue Heizkörper, Abgleich und richtige Einstellung" : ", allein durch Abgleich und richtige Einstellung"}.` : ""));
  li.push(`<b>Umbau:</b> ${eur(s.invest)}${p.items.heizkoerper ? `, davon ${eur(p.items.heizkoerper)} für Heizkörper` : ""}.${K ? ` Die alte Verrohrung herzurichten kostet ${eur(K.state.invest)}, ${Math.abs(b.invest_extra) < 1 ? "also gleich viel" : `also ${b.invest_extra > 0 ? `${eur(b.invest_extra)} weniger` : `${eur(-b.invest_extra)} mehr`}`}.` : ""} ${dev ? "" : payback}`);
  if (dev) li.push(`<b>Neues Gerät:</b> ${eur(D.invest)} für ${r.source === "gas" ? "den Gaskessel" : "die Wärmepumpe"}${D.subsidy ? `, davon zahlt die KfW mit dem Umbau zusammen ${eur(D.subsidy)}` : ""}. Umbau und Gerät kosten Sie also ${eur(spent(s))}. ${payback} Muss das alte Gerät ohnehin raus, spart das ${eur(r.renew)} für ein neues der alten Art, und nur der Unterschied zählt.`);
  li.push(b.heat > 50 ? `<b>Heizleistung:</b> Mit demselben ${fmt(s.theta_v)} °C warmen Wasser kommen am kältesten Tag ${kw(s.heat)} in den Räumen an, mit den Rohren und Heizkörpern von heute wären es ${kw(s.heat - b.heat)}. Nötig sind ${kw(r.phi_HL)}. Es kommen also ${kw(b.heat)} mehr an als heute.${!r.radiators.length ? "" : b.heat_topology > 50 ? ` Von diesem Mehr kommen ${kw(b.heat_topology)} von der neuen Verrohrung, der Rest von den größeren Heizkörpern.` : " Das liegt an den größeren Heizkörpern, nicht an den Rohren."}`
    : `<b>Heizleistung:</b> Sie bleibt gleich. Schon heute kommen bei ${fmt(s.theta_v)} °C die nötigen ${kw(s.heat)} an.`);
  li.push(Math.abs(b.supply) < 0.5 ? `<b>Vorlauf:</b> Er bleibt bei ${fmt(s.supply)} °C am kältesten Tag.` : `<b>Vorlauf:</b> Das Gerät macht am kältesten Tag ${fmt(s.supply)} °C statt ${fmt(t.supply)} °C, der Rücklauf hat ${fmt(s.back)} statt ${fmt(t.back)} °C.`);
  if (t.problems.length) li.push(`<b>Behobene Schwachstelle:</b> Heute: ${t.problems.map(q => PROBLEM[q]).join(", ")}.`);
  if (r.today.narrow.length) li.push(`<b>Leiser:</b> Heute sind die Rohre vor ${r.today.narrow.map(x => esc(x.emitter)).join(", ")} zu eng und können rauschen. Danach nicht mehr.`);
  return `<ul class="verdict">${li.map(x => `<li>${x}</li>`).join("")}</ul>`;
}
function compare(r, p) {
  const sw = r.switched, N = DEVICE[r.source], C = [[sw ? `Heute, ${DEVICE[r.today.state.source]}` : "Heute", r.today.state], ...(r.keep ? [[sw ? `${N}, alte Rohre` : "Alte Rohre, hergerichtet", r.keep.state]] : []), [sw ? `${N}, neue Rohre` : "Neue Verrohrung", p.state]];
  const row = (t, f) => `<tr><td>${t}</td>${C.map(([, s]) => `<td>${f(s)}</td>`).join("")}</tr>`;
  return `<div class="tbl"><table class="var plain"><thead><tr><th>Kältester Tag und Jahr</th>${C.map(([t]) => `<th>${t}</th>`).join("")}</tr></thead><tbody>
    ${row("Umbau", s => s.invest ? eur(s.invest) : "nichts")}${sw ? row("Neues Gerät", s => s.device.invest ? eur(s.device.invest) : "nichts") + row("Förderung", s => s.device.subsidy ? "−" + eur(s.device.subsidy) : "keine") + row("<b>Umbau und Gerät</b>", s => `<b>${eur(spent(s))}</b>`) : ""}${row("Vorlauf am Gerät", s => fmt(s.supply) + " °C")}${row("Rücklauf", s => fmt(s.back) + " °C")}
    ${row("Wärme in den Räumen", s => kw(s.heat))}${row("Wasser der Heizkörper", s => fmt(s.flow) + " l/h")}
    ${row(sw ? "Nutzungsgrad oder Arbeitszahl" : r.source === "gas" ? "Nutzungsgrad" : "Jahresarbeitszahl", s => s.source === "gas" ? fmt(100 * s.factor, 1) + " %" : fmt(s.factor, 2))}
    ${row(sw ? "Gas oder Strom im Jahr" : `${FUEL(p.state)} im Jahr`, s => `${kwh(s.energy)}, ${eur(s.energy_cost)}`)}${row("Pumpenstrom im Jahr", s => s.pumps === null ? "nicht zu rechnen" : `${kwh(s.pumps)}, ${eur(s.pumps_cost)}`)}
    ${row("<b>Kosten im Jahr</b>", s => `<b>${eur(s.running)}</b>`)}${sw ? row("Wartung im Jahr", s => eur(s.device.maintenance)) : ""}${row(sw ? `Alles zusammen in ${fmt(r.years)} Jahren` : `Umbau und ${fmt(r.years)} Jahre Betrieb`, s => eur(s.total))}</tbody></table></div>`;
}
const funds = (r, s) => !r.switched || r.source === "gas" || !s.device.subsidy || s.spf_total >= r.spf_min ? "" : `<p class="note"><b>Förderung prüfen:</b> Die KfW verlangt rechnerisch eine Jahresarbeitszahl von mindestens ${fmt(r.spf_min, 1)}. Hier sind es mit Warmwasser ${fmt(s.spf_total, 2)}, gerechnet mit einem mittleren Gerät. Viele heutige Geräte liegen darüber. Ohne Förderung kostet es ${eur(s.device.subsidy)} mehr.</p>`;
const chain = s => `<li><b>${esc(s.name)}</b>${s.ring ? " (Einrohrring)" : ""}: Gerät → ${s.emitters.map(esc).join(" → ")}</li>`;
function detail(r, i) {
  const p = r.proposals[i], b = p.benefit, s = p.state;
  const rooms = b.rooms.filter(q => q.after - q.before > 20);
  return `<div class="figs">${r.switched ? fig(eur(spent(s)), "Umbau und Gerät", s.device.subsidy ? "nach Förderung" : "ohne Förderung") : ""}${fig(eur(s.invest), "Umbau", `${m(p.new_length)} neue Rohre, ${fmt(100 * p.kept)} % der alten bleiben`)}${fig(signed(-b.running, "€"), "Kosten im Jahr", r.switched ? `gegenüber ${DEVICE[r.today.state.source]} heute` : "gegenüber heute")}${fig(signed(b.heat / 1000 > 0.05 ? b.heat : 0, "W"), "Heizleistung", `bei gleichem Vorlauf, ${fmt(s.theta_v)} °C`)}${fig(fmt(s.supply) + " °C", "Vorlauf am kältesten Tag", `heute ${fmt(r.today.state.supply)} °C`)}</div>
    <h4>Was bringt es?</h4>${benefits(r, p)}${compare(r, p)}${funds(r, s)}
    ${rooms.length ? `<h4>Heizleistung Raum für Raum</h4><div class="tbl"><table class="var plain"><thead><tr><th>Raum</th><th>nötig</th><th>heute</th><th>neu</th></tr></thead><tbody>${rooms.map(q => `<tr><td>${esc(q.room)}</td><td>${q.need === null ? "" : fmt(q.need) + " W"}</td><td>${fmt(q.before)} W</td><td>${fmt(q.after)} W</td></tr>`).join("")}</tbody></table></div><p class="note">Am kältesten Tag, beide mit ${fmt(s.theta_v)} °C Vorlauf. Räume ohne Unterschied fehlen.</p>` : ""}
    <h4>Das ändert sich</h4><ol class="verdict">${p.changes.map(c => `<li><b>${esc(c.title)}</b>${c.cost ? ` (${eur(c.cost)})` : ""}: ${esc(c.text)}</li>`).join("")}</ol>
    ${p.mixers.length ? `<p class="note">Den Mischer für ${p.mixers.map(esc).join(", ")} braucht es dann nicht mehr: Alles läuft mit fast derselben Temperatur.</p>` : ""}
    <h4>Strangschema heute</h4>${riser(r, r.today.state.source, r.today.circuits, r.separator_file, r.today.state.flow, [])}
    <h4>Strangschema neu</h4>${riser(r, r.source, p.circuits, p.change.separator, s.flow, p.touched)}
    <p class="legend">${key("var(--brick)", "Vorlauf")}${key("var(--cold)", "Rücklauf")}${key(AMBER, "neu oder dicker")}</p>
    <div class="ws-res"><div><p class="note">So fließt das Wasser heute:</p><ul class="verdict">${r.today.strands.map(chain).join("")}</ul></div><div><p class="note">Und so danach:</p><ul class="verdict">${p.strands.map(chain).join("")}</ul></div></div>
    <h3>Wo die Rohre laufen</h3>${plans(r, p)}
    <p class="legend">${key("var(--brick)", "bleibt")}${key(AMBER, "neu (dick) oder dickeres Rohr (gestrichelt)")}${key("var(--mute)", "stillgelegt (gepunktet)")}<span>○ geht durch die Decke</span><span>■ Heizkörper</span></p>
    <p class="note">Eine Linie steht für Vor- und Rücklauf. Die Lage ist eine Skizze, die Gebäudedatei kennt nur Raum und Reihenfolge.</p>
    <p><button type="button" data-net>Hydraulikschema mit Wassertemperaturen zeichnen</button></p><div id="topo-net"></div>
    <p><button type="button" data-save>Als eigenes Haus übernehmen</button></p><p class="note">Legt ein neues Haus mit der neuen Verrohrung${r.radiators.length ? " und den neuen Heizkörpern" : ""} an. Das jetzige bleibt erhalten.</p><p class="warn" id="topo-err" role="alert"></p>`;
}
function select(i) {
  pick = i;
  $("topo-detail").innerHTML = detail(now, i);
  for (const t of $("topo-list")?.querySelectorAll("tr[data-d]") || []) t.classList.toggle("sel", +t.dataset.d === i);
  for (const b of $("topo-list")?.querySelectorAll("button") || []) b.setAttribute("aria-pressed", String(+b.dataset.d === i));
  kit.readable($("topo-detail"));
}
const ORIGIN = {angenommen: "bad", angegeben: "ok"};
function assumptions(r) {
  const n = r.assumptions.filter(a => a.origin === "angenommen").length;
  return `<h3>Womit gerechnet ist</h3><p>${fmt(n)} von ${fmt(r.assumptions.length)} Werten sind angenommen. Was Sie oben eintragen, ersetzt die Annahme.</p>
    <div class="tbl"><table class="var plain"><thead><tr><th>Angabe</th><th style="text-align:left">Wert</th><th style="text-align:left">Herkunft</th><th style="text-align:left">Warum</th></tr></thead><tbody>${r.assumptions.map(a => `<tr><td>${esc(a.what)}</td><td style="text-align:left;white-space:normal;min-width:9em">${esc(a.value)}</td><td style="text-align:left"><span class="badge ${ORIGIN[a.origin] || ""}">${esc(a.origin)}</span></td><td style="text-align:left;white-space:normal;min-width:16em">${esc(a.why)}</td></tr>`).join("")}</tbody></table></div>`;
}

// what "Wärmepumpe auslegen" needs to look for other ways of the pipes as well
const riserRooms = () => Object.fromEntries([...$("tp-risers").querySelectorAll("[data-riser]")].filter(s => s.value).map(s => [s.dataset.riser, s.value]));
const closedRooms = () => [...$("tp-closed").querySelectorAll("input:checked")].map(x => x.dataset.closed);
window.HL.topologyOptions = () => ({room: val("tp-room") || null, risers: riserRooms(), closed: closedRooms(), max_work: numOf("tp-max") ?? 5000, costs: {durchbruch_neu: numOf("tp-lo") ?? 600}});

// ---- tool ---------------------------------------------------------------------------------------------------
TOOLS.topo = {title: "Rohre neu ordnen",
  async run() {
    const draft = hasCircuits() ? null : await window.HL.heatingDraft(), gas = val("tp-src") === "gas", was = val("tp-old"), other = was !== val("tp-src");
    const costs = Object.fromEntries([["rohr", "tp-ro", 120], ["durchbruch_neu", "tp-lo", 600]].filter(([, id, usual]) => numOf(id) !== null && numOf(id) !== usual).map(([k, id]) => [k, numOf(id)]));
    const r = await ask("heating_topology", {...climate(), ...renovated(), source: val("tp-src"), today_source: was, today_price: other ? window.HL.price(was === "gas" ? "gas" : "wp") : null, devices: {gas: deviceCosts("gas"), waermepumpe: deviceCosts("waermepumpe")}, funding: funding(), price: window.HL.price(gas ? "gas" : "wp"), household_price: window.HL.price("haus"), years: numOf("tp-y") ?? 20,
      theta: numOf("tp-tv"), theta_today: numOf("tp-now"), room: val("tp-room") || null, risers: riserRooms(), closed: closedRooms(),
      pump_flow: numOf("tp-pf"), pump_head: numOf("tp-ph"), flow_min: gas ? null : numOf("tp-q"), pump_power: numOf("tp-pw"), costs, max_work: numOf("tp-max") ?? 5000}, draft?.text);
    return {...r, drafted: !!draft, own: !!draft?.own, text: draft?.text ?? null};
  },
  verdict,
  draw(r) {
    now = r;
    const P = r.proposals;
    out("topo", `<p class="alt-note" role="note"><span><b>Experimentell.</b> Das ist eine Idee zum Durchdenken, keine Planung. Prüfen Sie Rohre und Decken vor Ort.</span></p>
      ${r.drafted ? `<p class="note"><b>Gerechnet mit ${r.own ? "den Angaben aus dem Formular" : "vorgeschlagenen Heizkörpern und Strängen"}.</b> In der Gebäudedatei stehen noch keine. Ob sich ein Umbau lohnt, zeigt die Suche erst mit Ihren Rohren.</p><p><button type="button" data-hk>Heizkörper eintragen</button></p>` : ""}
      <p class="verdict"><b>${verdict(r)}</b></p>
      ${r.keep && r.today.theta_need > r.today.state.theta_v + 0.5 ? `<p class="note">Mit ${fmt(r.today.state.theta_v)} °C Vorlauf wird es heute nicht überall warm, nötig wären ${fmt(r.today.theta_need)} °C.</p>` : ""}
      ${r.source === "waermepumpe" && (P[0] || r.keep || r.today).state.supply > 70 ? `<p class="note"><b>Zu heiß für die meisten Wärmepumpen:</b> ${fmt((P[0] || r.keep || r.today).state.supply)} °C. Tragen Sie oben einen gewünschten Vorlauf ein, etwa 55 °C. Dann tauscht die Rechnung zu kleine Heizkörper mit.</p>` : ""}
      ${r.source === "waermepumpe" ? `<p class="note">Welcher Vorlauf sich lohnt, sucht „Wärmepumpe auslegen“ zusammen mit Heizkörpern und Rohrwegen. <button type="button" class="mini" data-joint>Dort weiterrechnen</button></p>` : ""}
      ${P.length > 1 ? `<h4>Vorschläge</h4><div class="tbl" id="topo-list"><table class="var"><thead><tr><th>Umbau</th><th>kostet</th><th>neue Rohre</th><th>Kosten im Jahr</th><th>Summe ${fmt(r.years)} Jahre</th><th></th></tr></thead><tbody>${P.map((p, i) => `<tr data-d="${i}"><td style="min-width:11em">${p.tags.includes("guenstig") ? badge(true, "auf Dauer am günstigsten") : p.tags.includes("klein") ? badge(true, "kleinster Umbau") : "Zwischenlösung"}</td><td>${eur(p.state.invest)}</td><td>${m(p.new_length)}</td><td>${eur(p.state.running)}</td><td>${eur(p.state.total)}</td><td><button type="button" class="mini" data-d="${i}" aria-pressed="false">Ansehen</button></td></tr>`).join("")}</tbody></table></div>` : ""}
      <div id="topo-detail"></div>${assumptions(r)}
      <p class="note"><b>Was die Suche nicht kann:</b> Rohre, die sich unterwegs verzweigen, Heizkörper hinter einem Mischer und Heizkörper an einem neuen Platz. ${fmt(r.tried)} Verrohrungen sind verglichen, die beste von allen muss nicht dabei sein.</p>`);
    if (P.length) select(0);
  }};
$("t-topo").addEventListener("click", async e => {
  const line = e.target.closest("#topo-list [data-d]"), net = e.target.closest("[data-net]"), save = e.target.closest("[data-save]");
  if (e.target.closest("[data-hk]")) { $("hz-edit").click(); return; }
  if (e.target.closest("[data-joint]")) {
    if (!$("wpa-topo").checked) { $("wpa-topo").checked = true; $("wpa-topo").dispatchEvent(new Event("change", {bubbles: true})); }
    window.HL.openTool("wpa");
    return;
  }
  if (line) { select(+line.dataset.d); return; }
  if (!net && !save) return;
  const b = net || save, p = now.proposals[pick], r = now;
  b.disabled = true; $("topo-err").textContent = "";
  try {
    const text = r.text ?? await window.HL.houseText(), py = await python(), f = JSON.parse(py.design_file(text, JSON.stringify(p.change)));
    if (f.error) throw new Error(f.error);
    if (save) { await adopt(f.yaml, p, r); return; }
    pyStatus("Zeichne beide Hydraulikschemas …");
    await pyPackage("matplotlib");
    const draw = async (s, t) => "data:image/svg+xml," + encodeURIComponent((await ask("heating_schematic", {...renovated(), source: s.source, spread: s.spread, theta_v: s.theta_v}, t)).svg);
    const old = await draw(r.today.state, text), neu = await draw(p.state, f.yaml);
    if (r === now && p === now.proposals[pick]) $("topo-net").innerHTML = [["Heute", old], ["Neu", neu]].map(([t, u]) => `<h4>${t}</h4><div class="tbl"><img class="schema" style="min-width:680px" src="${u}" alt="Hydraulikschema ${t.toLowerCase()}, Rohre nach Wassertemperatur gefärbt"></div>`).join("");
  } catch (err) { if ($("topo-err")) $("topo-err").textContent = err.message; }
  finally { pyStatus(""); b.disabled = false; }
});
houseForm();
kit.recall();          // the first house was shown before this file was there
})();
