// Planning tools of the Hauslabor: quick house, renovation roadmap, summer, thermal bridges, spread of
// the heat load, consumption, heat pump, ventilation and the printable report. The numbers come from
// homesweethome.planning through homesweethome.browser.tool (Pyodide); this file only asks and draws.
// index.html offers what is needed here as window.HL.
(() => {
"use strict";
const {$, fmt, esc, path, planFloors, floorSvg, floorTitle, python, pyPackage, paint, pyStatus, data: DATA} = window.HL;
// room for the unit above the axis
const axes = (W, Hh, x0, x1, y0, y1, xl, yl, L, B = 34) => window.HL.axes(W, Hh, x0, x1, y0, y1, xl, yl, L, B, yl ? 24 : 10);
const MON = "Jan Feb Mär Apr Mai Jun Jul Aug Sep Okt Nov Dez".split(" ");
const kwh = x => fmt(x) + " kWh";
const val = id => $(id).value;
const numOf = id => { const v = $(id).valueAsNumber; return isFinite(v) ? v : null; };
const field = (id, label, inner, hint = "") => `<label for="${id}">${label}${inner}${hint ? `<small>${hint}</small>` : ""}</label>`;
const number = (id, label, v, min, max, step, hint) => field(id, label, `<input type="number" id="${id}" value="${v}" min="${min}" max="${max}" step="${step}" inputmode="decimal">`, hint);
const select = (id, label, opts, sel, hint) => field(id, label, `<select id="${id}">${opts.map(([k, t]) => `<option value="${esc(k)}"${k === sel ? " selected" : ""}>${esc(t)}</option>`).join("")}</select>`, hint);
const check = (id, label, on) => `<label class="chk"><input type="checkbox" id="${id}"${on ? " checked" : ""}> ${label}</label>`;
const fig = (v, t, sub = "") => `<div class="fig"><b>${v}</b><span>${t}</span><small>${sub}</small></div>`;
const badge = (ok, t) => `<span class="badge ${ok ? "ok" : "bad"}">${t}</span>`;

// ---- asking the library --------------------------------------------------------
// text: another building file than that of the house
async function ask(name, params, text = null) {
  text ??= await window.HL.houseText();
  const hb = await python();
  await paint();
  const r = JSON.parse(hb.tool(name, text, JSON.stringify(params)));
  if (r.error) throw new Error(r.error);
  return r;
}

const TOOLS = {};            // id -> {title, run, draw}
let current = "plan", token = 0;
const results = {};          // id -> true once its output is valid for the present house
const answers = {};          // id -> the numbers behind that output, for the summary of the report
function out(id, html) { $("t-" + id + "-out").innerHTML = html; }
// a result that no longer fits the inputs stays, pale and with a note
function stale(id, on) {
  const box = $("t-" + id + "-out");
  let note = $("t-" + id + "-alt");
  if (!note) {
    if (!on) return;
    note = document.createElement("div");
    note.id = "t-" + id + "-alt"; note.className = "alt-note"; note.setAttribute("role", "status");
    note.innerHTML = `<span>Die Angaben haben sich geändert, dieses Ergebnis ist veraltet.</span><button type="button" class="go">Neu rechnen</button>`;
    note.lastChild.addEventListener("click", () => run(id));
    box.before(note);
  }
  note.hidden = !on;
  box.classList.toggle("alt", on);
}
// Wide drawings keep a readable text on narrow screens and scroll sideways instead.
function readable(box) {
  for (const svg of box.querySelectorAll("svg[viewBox]")) {
    const vb = svg.viewBox.baseVal, wide = svg.clientWidth || svg.getBoundingClientRect().width;
    if (vb.width < 400 || !wide || svg.closest(".tbl")) continue;
    const sizes = [...svg.querySelectorAll("text")].map(t => parseFloat(t.getAttribute("font-size"))).filter(x => x > 0);
    if (!sizes.length) continue;
    let frame = svg.parentElement.classList.contains("scrollx") ? svg.parentElement : null;
    const need = Math.min(...sizes) * (frame ? frame.clientWidth : wide) / vb.width < 10;
    if (need && !frame) {
      frame = document.createElement("div");
      frame.className = "scrollx";
      const tip = svg.nextElementSibling;
      svg.replaceWith(frame);
      frame.append(svg);
      if (tip && tip.classList.contains("readout")) { frame.classList.add("has-readout"); frame.append(tip); }
      const hint = document.createElement("p");
      hint.className = "scrollx-hint"; hint.textContent = "Zum Ansehen seitlich wischen.";
      frame.after(hint);
    }
    if (frame) { svg.style.minWidth = need ? Math.ceil(vb.width * 10.5 / Math.min(...sizes)) + "px" : ""; frame.nextElementSibling.hidden = !need; }
  }
}
addEventListener("resize", () => { const box = $("t-" + current + "-out"); if (box) readable(box); });
// bring a result (or the message why there is none) into view, unless the reader has moved on since the click
let moved = 0;
for (const e of ["wheel", "touchmove", "keydown"]) addEventListener(e, () => { moved = Date.now(); }, {passive: true});
function reveal(id, since) {
  const err = $("t-" + id + "-err"), el = err.textContent ? err : $("t-" + id + "-out"), box = el.getBoundingClientRect();
  if (id !== current || moved > since || !el.getClientRects().length) return;
  if (box.top < 88 || box.top > innerHeight - Math.min(box.height, 0.45 * innerHeight)) el.scrollIntoView({behavior: "smooth", block: "start"});
}
async function run(id) {
  const t = TOOLS[id], mine = token, since = Date.now(), conf = `<p class="conf">Gerechnet für: ${configText(id)}</p>`;
  $("t-" + id + "-err").textContent = "";
  pyStatus("Rechne: " + t.title + " …");
  const go = [...document.querySelectorAll("#werkzeuge button.go")];
  for (const b of go) b.disabled = true;
  try {
    const r = await t.run();
    if (mine !== token) return false;
    t.draw(r);
    $("t-" + id + "-out").insertAdjacentHTML("afterbegin", conf);
    stale(id, false);
    readable($("t-" + id + "-out"));
    answers[id] = r;
    results[id] = true;
    if (id === "hb") window.HL.drawHints();
    drawHeatingView();
    reveal(id, since);
    return true;
  } catch (e) {
    if (mine === token) { out(id, ""); stale(id, false); results[id] = false; drawHeatingView(); $("t-" + id + "-err").textContent = e.message; reveal(id, since); }
    return false;
  } finally {
    pyStatus("");
    for (const b of document.querySelectorAll("#werkzeuge button.go")) b.disabled = false;
  }
}

// ---- quick house -----------------------------------------------------------------
const COMP = DATA.catalogue.components, LAST = DATA.catalogue.age_classes;
const ageClass = y => LAST.findIndex(l => l === null || y <= l);
function compOptions(id, group, year, prefer) {
  const k = ageClass(year), rows = COMP.filter(c => c.group === group && c.values[k] !== null), old = $(id).value;
  $(id).innerHTML = rows.map(c => `<option value="${c.key}">${esc(c.name)} (U ${fmt(c.values[k], 2)})</option>`).join("");
  const want = [old, ...prefer].find(p => rows.some(c => c.key === p));
  if (want) $(id).value = want;
}
function quickOptions() {
  const y = numOf("q-year") || 1965;
  compOptions("q-wall", "aussenwand", y, y <= 1948 ? ["aw_vollziegel_dick"] : ["aw_hochlochziegel"]);
  compOptions("q-window", "fenster", Math.max(y, numOf("q-wyear") || y), ["fenster_holz"]);
  compOptions("q-roof", val("q-rkind") === "flachdach" ? "dach" : "oberste_decke", y, ["decke_holz", "dach_massiv"]);
  compOptions("q-floor", val("q-fkind") === "keller" ? "kellerdecke" : "boden", y, y <= 1948 ? ["kd_holz", "boden_ziegel"] : ["kd_beton", "boden_beton"]);
  annexOptions();
}
// The extension (Anbau): components follow the house until they are chosen by hand.
const SIDES = {N: ["Nordseite", ["W", "westlichen", "E", "östlichen"]], E: ["Ostseite", ["S", "südlichen", "N", "nördlichen"]],
               S: ["Südseite", ["W", "westlichen", "E", "östlichen"]], W: ["Westseite", ["S", "südlichen", "N", "nördlichen"]]};
const wallLength = side => numOf("NS".includes(side) ? "q-length" : "q-width") || 0;
function annexOptions() {
  const own = numOf("qa-year"), y = own || numOf("q-year") || 1965, wy = numOf("qa-wyear") || (own ? y : numOf("q-wyear") || y);
  const opts = (id, group, year, prefer) => { if (!$(id).dataset.chosen) $(id).value = ""; compOptions(id, group, year, prefer); };
  opts("qa-wall", "aussenwand", y, [val("q-wall"), "aw_hochlochziegel"]);
  opts("qa-window", "fenster", Math.max(y, wy), [val("q-window"), "fenster_holz"]);
  opts("qa-roof", val("qa-rkind") === "flachdach" ? "dach" : "oberste_decke", y, [val("q-roof"), "decke_holz", "dach_massiv"]);
  opts("qa-floor", val("qa-fkind") === "keller" ? "kellerdecke" : "boden", y, [val("q-floor"), "kd_beton", "boden_beton"]);
  $("qa-wins").placeholder = $("qa-rins").placeholder = own ? "0" : "wie Haus";
  $("qa-wyear").placeholder = own ? "wie Anbau" : "wie Haus";
  const side = val("qa-side"), [, [a, an, b, bn]] = SIDES[side], pos = val("qa-pos");
  $("qa-pos").innerHTML = [["mitte", "in der Mitte"], [a, `an der ${an} Ecke`], [b, `an der ${bn} Ecke`]].map(([k, v]) => `<option value="${k}"${k === pos ? " selected" : ""}>${v}</option>`).join("");
  $("qa-width").max = wallLength(side);
  $("qa-storeys").max = numOf("q-storeys") || 1;
  $("qa-box").hidden = !$("q-annex").checked;
  drawAnnex();
}
// plan and side view of house and extension, to the same scale
function drawAnnex() {
  const L = numOf("q-length"), B = numOf("q-width"), n = numOf("q-storeys"), w = numOf("qa-width"), d = numOf("qa-depth"), m = numOf("qa-storeys"), side = val("qa-side"), pos = val("qa-pos");
  const H = 2.9, along = wallLength(side);
  if (![L, B, n, w, d, m].every(v => v > 0) || w > along || m > n) { $("qa-sketch").innerHTML = ""; return; }
  const u = pos === "mitte" ? (along - w) / 2 : pos === SIDES[side][1][0] ? 0 : along - w;
  const [ax, ay, aw, ah] = {N: [u, B, w, d], S: [u, -d, w, d], E: [L, u, d, w], W: [-d, u, d, w]}[side];
  const x0 = Math.min(0, ax), x1 = Math.max(L, ax + aw), y0 = Math.min(0, ay), y1 = Math.max(B, ay + ah);
  const deep = "NS".includes(side) ? B : L, right = "NE".includes(side), sw = deep + d;
  const k = Math.min(230 / Math.max(x1 - x0, sw), 170 / Math.max(y1 - y0, n * H)), T = 22, gap = 60;
  const box = (x, y, bw, bh, f) => `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${(bw * k).toFixed(1)}" height="${(bh * k).toFixed(1)}" fill="var(--${f})" fill-opacity="${f === "brick" ? 0.3 : 0.12}" stroke="var(--ink)" stroke-width="1.5"/>`;
  const label = (x, y, t) => `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" text-anchor="middle" dominant-baseline="middle" font-size="12" fill="var(--ink)">${t}</text>`;
  const planW = (x1 - x0) * k, X = x => 4 + (x - x0) * k, Y = y => T + (y1 - y) * k, S = 4 + planW + gap;
  const base = T + Math.max((y1 - y0) * k, n * H * k), hx = S + (right ? 0 : d * k), axs = S + (right ? deep * k : 0);
  let floors = "";
  for (let i = 1; i < n; i++) floors += `<line x1="${hx}" x2="${hx + deep * k}" y1="${base - i * H * k}" y2="${base - i * H * k}" stroke="var(--mute)" stroke-dasharray="3 3"/>`;
  for (let i = 1; i < m; i++) floors += `<line x1="${axs}" x2="${axs + d * k}" y1="${base - i * H * k}" y2="${base - i * H * k}" stroke="var(--mute)" stroke-dasharray="3 3"/>`;
  $("qa-sketch").innerHTML = `<svg viewBox="0 0 ${(S + sw * k + 6).toFixed(0)} ${(base + 8).toFixed(0)}" style="width:100%;max-width:${(S + sw * k + 6).toFixed(0)}px" role="img" aria-label="Lageskizze: Anbau an der ${SIDES[side][0]}, ${m} von ${n} Geschossen">
    <text x="4" y="13" font-size="12" fill="var(--mute)">Von oben</text><text x="${S}" y="13" font-size="12" fill="var(--mute)">Von ${"NS".includes(side) ? "Osten" : "Süden"}</text>
    ${box(X(0), Y(B), L, B, "cold")}${box(X(ax), Y(ay + ah), aw, ah, "brick")}${label(X(L / 2), Y(B / 2), "Haus")}${label(X(ax + aw / 2), Y(ay + ah / 2), "Anbau")}
    <path d="M${X(x1) + 22} ${T + 34} v-28 m-6 9 l6 -9 l6 9" fill="none" stroke="var(--ink)" stroke-width="2"/>${label(X(x1) + 22, T + 46, "N")}
    ${box(hx, base - n * H * k, deep, n * H, "cold")}${box(axs, base - m * H * k, d, m * H, "brick")}${floors}<line x1="${S - 5}" x2="${S + sw * k + 5}" y1="${base}" y2="${base}" stroke="var(--ink)" stroke-width="2.5"/></svg>`;
}
$("quick-form").innerHTML = `<p class="note" style="margin-top:0">Ein Raum je Geschoss und im Anbau, U-Werte pauschal nach Baujahr (amtliche Regeln von 2020). Danach lässt sich das Haus in der Gebäudedatei verfeinern.</p>
  <div class="ws-top">
  ${field("q-name", "Name", `<input type="text" id="q-name" value="Mein Haus" maxlength="50">`)}
  ${number("q-year", "Baujahr", 1965, 1700, 2030, 1)}
  ${number("q-length", "Länge Süd- und Nordseite, m", 10, 3, 60, 0.1, "Außenmaß")}
  ${number("q-width", "Tiefe Ost- und Westseite, m", 9, 3, 60, 0.1, "Außenmaß")}
  ${number("q-storeys", "Beheizte Vollgeschosse", 2, 1, 6, 1)}
  ${number("q-share", "Fensteranteil der Fassade, %", 13, 2, 80, 1)}
  ${select("q-wall", "Außenwand", [])}
  ${number("q-wins", "Später gedämmt, cm", 0, 0, 40, 1, "außen, 0 = nie")}
  ${select("q-window", "Fenster", [])}
  ${field("q-wyear", "Fenster von (Jahr)", `<input type="number" id="q-wyear" min="1700" max="2030" step="1" placeholder="wie Haus">`)}
  ${select("q-rkind", "Oben", [["dachboden", "unbeheizter Dachboden"], ["flachdach", "Flachdach"]])}
  ${select("q-roof", "Decke oder Dach", [])}
  ${number("q-rins", "Oben später gedämmt, cm", 0, 0, 50, 1)}
  ${select("q-fkind", "Unten", [["keller", "unbeheizter Keller"], ["erdreich", "Erdreich"]])}
  ${select("q-floor", "Kellerdecke oder Boden", [])}
  ${number("q-te", "Norm-Außentemperatur, °C", -12, -24, 0, 0.1, "je Ort, DIN/TS 12831-1")}
  </div>
  ${check("q-annex", "Das Haus hat einen Anbau, gleich hoch oder niedriger", false)}
  <div id="qa-box" style="margin-top:10px" hidden><div class="ws-top">
  ${select("qa-side", "Steht an der", Object.entries(SIDES).map(([k, [t]]) => [k, t]), "N")}
  ${select("qa-pos", "Lage an dieser Seite", [["mitte", "in der Mitte"]], "mitte")}
  ${number("qa-width", "Breite an der Hauswand, m", 5, 1, 60, 0.1, "Außenmaß")}
  ${number("qa-depth", "Tiefe vom Haus weg, m", 4, 1, 60, 0.1, "Außenmaß")}
  ${number("qa-storeys", "Beheizte Geschosse im Anbau", 1, 1, 6, 1)}
  ${field("qa-year", "Baujahr des Anbaus", `<input type="number" id="qa-year" min="1700" max="2030" step="1" placeholder="wie Haus">`)}
  ${select("qa-wall", "Außenwand des Anbaus", [])}
  ${field("qa-wins", "Später gedämmt, cm", `<input type="number" id="qa-wins" min="0" max="40" step="1">`, "außen")}
  ${select("qa-window", "Fenster des Anbaus", [])}
  ${field("qa-wyear", "Fenster von (Jahr)", `<input type="number" id="qa-wyear" min="1700" max="2030" step="1">`)}
  ${select("qa-rkind", "Dach des Anbaus", [["flachdach", "Flach- oder Pultdach direkt über dem Raum"], ["dachboden", "unbeheizter Dachraum darüber"]])}
  ${select("qa-roof", "Decke oder Dach", [])}
  ${field("qa-rins", "Oben später gedämmt, cm", `<input type="number" id="qa-rins" min="0" max="50" step="1">`)}
  ${select("qa-fkind", "Unter dem Anbau", [["erdreich", "Erdreich"], ["keller", "unbeheizter Keller"]])}
  ${select("qa-floor", "Boden oder Kellerdecke", [])}
  </div><div id="qa-sketch"></div>
  <p class="note">Wo Anbau und Haus sich berühren, rechnet das Modell eine Wand zwischen zwei beheizten Räumen. Darüber bleibt die Hauswand Außenwand.</p></div>
  <p class="note">Ein ausgebautes Dachgeschoss mit Schrägen kennt diese Kurzform nicht. Dafür ist eine Kopie des Siedlungshauses 1928 der bessere Anfang, für ein Reihenhaus zwischen beheizten Nachbarn das Stadthaus 1905, für ein Haus aus Holztafeln das Fertighaus 1975.</p>
  <button type="button" id="q-go">Haus anlegen und rechnen</button><p class="py-status"></p><p class="warn" id="q-err"></p>`;
quickOptions();
for (const id of ["q-year", "q-wyear", "q-rkind", "q-fkind"]) $(id).addEventListener("change", quickOptions);
for (const id of ["qa-wall", "qa-window", "qa-roof", "qa-floor"]) $(id).addEventListener("change", () => { $(id).dataset.chosen = "1"; });
for (const id of ["q-annex", "q-wall", "q-window", "q-roof", "q-floor", "qa-side", "qa-pos", "qa-year", "qa-wyear", "qa-rkind", "qa-fkind"]) $(id).addEventListener("change", annexOptions);
for (const id of ["q-length", "q-width", "q-storeys", "qa-width", "qa-depth", "qa-storeys"]) $(id).addEventListener("input", annexOptions);
const cm = id => { const v = numOf(id); return v === null ? null : v / 100; };       // empty: null, the library decides
const annexParams = () => ({side: val("qa-side"), position: val("qa-pos"), width: numOf("qa-width"), depth: numOf("qa-depth"),
  storeys: numOf("qa-storeys"), year: numOf("qa-year"), wall: val("qa-wall"), wall_insulation: cm("qa-wins"), window: val("qa-window"),
  window_year: numOf("qa-wyear"), roof_kind: val("qa-rkind"), roof: val("qa-roof"), roof_insulation: cm("qa-rins"),
  floor_kind: val("qa-fkind"), floor: val("qa-floor")});
$("q-go").addEventListener("click", async () => {
  $("q-err").textContent = "";
  $("q-go").disabled = true;
  try {
    const annex = $("q-annex").checked;
    for (const el of $("quick-form").querySelectorAll("input")) if ((annex || !$("qa-box").contains(el)) && !el.checkValidity()) { el.reportValidity(); return; }
    const p = {name: val("q-name").trim() || "Mein Haus", year: numOf("q-year"), length: numOf("q-length"), width: numOf("q-width"),
      storeys: numOf("q-storeys"), window_share: numOf("q-share") / 100, wall: val("q-wall"), window: val("q-window"),
      window_year: numOf("q-wyear"), wall_insulation: numOf("q-wins") / 100, roof_insulation: numOf("q-rins") / 100,
      roof: val("q-roof"), roof_kind: val("q-rkind"), floor: val("q-floor"), floor_kind: val("q-fkind"), theta_e: numOf("q-te"),
      annex: annex ? annexParams() : null};
    const hb = await python();
    const r = JSON.parse(hb.quick_house(JSON.stringify(p)));
    if (r.error) throw new Error(r.error);
    if (await window.HL.analyseText(r.yaml, {fresh: true})) { $("quick-box").open = false; window.HL.guideHouse(window.HL.NEXT_PLAN); }
  } catch (e) { $("q-err").textContent = e.message; }
  finally { $("q-go").disabled = false; }
});

// ---- frame of the tools -------------------------------------------------------------
function panel(id, title, lede, form, button = "Rechnen", extra = "") {
  return `<div class="tool" id="t-${id}" role="tabpanel" aria-labelledby="tab-${id}" hidden><h3>${title}</h3><p class="lede">${lede}</p>${form}
    <div class="ws-btns"><button type="button" class="go" data-run="${id}">${button}</button>${extra}</div>
    <p class="warn" id="t-${id}-err" role="alert"></p><div id="t-${id}-out"></div></div>`;
}
const F_C = [["aussen_jalousie", "Raffstore außen (F_c 0,25)"], ["aussen_rollladen", "Rollladen außen (F_c 0,30)"],
             ["aussen_markise", "Markise (F_c 0,40)"], ["innen_jalousie", "Jalousie innen (F_c 0,75)"]];
// heatings to compare: key, name, investment and maintenance (heating_comparison.HEATINGS, a test keeps them equal)
const HEAT = [["gas", "Gaskessel", 13000, 280], ["waermepumpe", "Wärmepumpe", 30000, 150], ["hybrid", "Gas-Hybrid", 26000, 380], ["pellets", "Pellets", 35000, 450], ["fernwaerme", "Fernwärme", 12000, 100]];
// heat pumps shipped with the library: file in data/heat_pumps and name (a test keeps them equal)
const UNITS = [
  ["bosch_compress_5800i_04", "Bosch Compress 5800i AW, 4 OR-S"],
  ["bosch_compress_5800i_05", "Bosch Compress 5800i AW, 5 OR-S"],
  ["bosch_compress_5800i_07", "Bosch Compress 5800i AW, 7 OR-S"],
  ["bosch_compress_5800i_10", "Bosch Compress 5800i AW, 10 OR-T"],
  ["bosch_compress_5800i_12", "Bosch Compress 5800i AW, 12 OR-T"],
  ["lambda_eu13l", "Lambda EU13L"],
  ["lg_therma_v_r290_12", "LG Therma V R290 Monobloc, HM123HF"],
  ["nibe_s2125_16", "Nibe S2125-16"],
  ["panasonic_aquarea_l_9", "Panasonic Aquarea L, WH-WDG09LE5"],
  ["vaillant_arotherm_plus_12", "Vaillant aroTHERM plus VWL 125/8.1 A 400V"],
  ["viessmann_vitocal_250a_a10", "Viessmann Vitocal 250-A, Typ 251.A10"],
  ["wolf_cha_16", "Wolf CHA-Monoblock 16/20"]
];
// start of a file for an own unit; format of homesweethome.hvac.devices
const UNIT_FILE = `name: Meine Wärmepumpe
source: air            # air = Luft, ground = Sole
reference:
  title: Datenblatt, Ausgabe, Seite
supply_max: 70         # höchster Vorlauf, °C
source_min: -20        # kälteste Außenluft, °C
# Prüfpunkte: [Außenluft °C, Vorlauf °C, COP, Heizleistung dabei in kW]
points:
  - [-7, 35, 2.9, 8.0]
  - [2, 35, 4.3, 5.0]
  - [7, 35, 5.2, 4.0]
  - [-7, 55, 2.1, 7.5]
  - [7, 55, 3.1, 4.5]
# größte Heizleistung, je Vorlauf: {Außenluft: kW}
capacity_kW:
  35: {-7: 8.0, 2: 9.0, 7: 10.0}
  55: {-7: 7.5, 7: 9.5}
# kleinste Heizleistung (darf fehlen)
min_capacity_kW:
  35: {-7: 2.5, 7: 2.8}
`;
// One line per tool: key and title. Its group is that of the help topic with the same key (g in hilfe.js),
// the order here is the order within the group.
const LIST = [
  ["plan", "Sanierungsfahrplan"],
  ["hebel", "Kleine Hebel"],
  ["heat", "Heizungen im Vergleich"],
  ["wpv", "Wärmepumpen vergleichen"],
  ["wpa", "Wärmepumpe auslegen"],
  ["topo", "Rohre neu ordnen (experimentell)"],
  ["hb", "Hydraulischer Abgleich"],
  ["hp", "Wärmepumpe und PV"],
  ["dhw", "Warmwasser und Zirkulation"],
  ["night", "Nachtabsenkung je Heizkreis"],
  ["cold", "Auskühlen und Aufheizen"],
  ["summer", "Sommerhitze"],
  ["week", "Hitzewoche im Zimmer"],
  ["comfort", "Behaglichkeit"],
  ["mould", "Schimmel an Ecken"],
  ["inner", "Innendämmung über Jahre"],
  ["roof", "Dach über Jahre"],
  ["air", "Lüftungskonzept"],
  ["luft", "Lüftung je Raum"],
  ["cellar", "Keller lüften"],
  ["range", "Wie sicher ist die Heizlast?"],
  ["use", "Verbrauch abgleichen"],
  ["data", "Eigene Messdaten"],
  ["report", "Bericht"]
];
// the question a tool answers: its line in the list of questions and the heading of its page
const QUESTION = {plan: "Was lohnt sich, und in welcher Reihenfolge?", hebel: "Was spare ich ohne Umbau?", heat: "Welche Heizung passt?",
  wpv: "Welches Gerät braucht am wenigsten Strom?", wpa: "Was braucht mein Haus für eine Wärmepumpe?", hb: "Bekommt jeder Heizkörper genug Wasser?",
  topo: "Geht es mit anderen Rohrwegen besser?",
  hp: "Wärmepumpe mit PV: Größe, Schall, Strom?", dhw: "Was kostet mein Warmwasser?", night: "Lohnt sich die Nachtabsenkung?", cold: "Wie schnell kühlt das Haus aus?",
  summer: "Welche Zimmer werden zu heiß?", week: "Was hilft in einer Hitzewoche?", comfort: "Wann und wo ist es behaglich?",
  mould: "Schimmelt es in den Ecken?", inner: "Verträgt die Wand eine Innendämmung?", roof: "Bleibt mein dichtes Holzdach trocken?", air: "Reicht die Lüftung nach dem Fenstertausch?", luft: "Welche Lüftung hält jedes Zimmer frisch?",
  cellar: "Keller jetzt lüften?", range: "Wie genau ist die Heizlast bekannt?", use: "Passt die Rechnung zu meinem Verbrauch?",
  data: "Was sagen meine Messdaten?", report: "Bericht"};
const {TOOL_GROUPS, WORDS, get: topic, fold} = window.HILFE;          // groups and terms are in hilfe.js
const groupOf = k => topic(k).g, toolsIn = g => LIST.filter(([k]) => groupOf(k) === g).map(([k]) => k);
const titleOf = k => LIST.find(([x]) => x === k)[1];
const AS_IS = ["plan", "hebel", "use", "data", "dhw", "cellar"];          // tools that do not ask for the house after the measures
// a price of the common set (HL.cents), shown in every form that uses it: a change counts everywhere
const PRICE = {gas: ["Gas, ct/kWh", "wie auf der Rechnung, mit CO₂-Preis"], wp: ["Strom für die Wärmepumpe, ct/kWh", ""], haus: ["Haushaltsstrom, ct/kWh", ""]};
const priceField = (id, k, hint = PRICE[k][1]) => field(id, PRICE[k][0], `<input type="number" id="${id}" data-price="${k}" value="${window.HL.cents(k)}" min="1" max="100" step="0.1" inputmode="decimal">`, hint);
const PRICE_USERS = {gas: ["plan", "hebel", "heat", "dhw", "hb", "night", "topo", "luft"], wp: ["plan", "hebel", "heat", "dhw", "hb", "wpa", "wpv", "night", "topo", "luft"], haus: ["hebel", "hp", "hb", "dhw", "wpa", "night", "topo", "luft"]};
// the list under "Fragen"; what has its home in another view is found here only by searching
const qRow = (href, t, small) => `<a href="#${href}"><b>${t}</b><small>${small}</small></a>`;
function drawQuestions(q = "") {
  const words = fold(q).split(/\s+/).filter(Boolean), hit = t => words.every(w => fold(t).includes(w));
  const html = TOOL_GROUPS.filter(([g]) => g !== "bericht" && (words.length || !["sanieren", "heizen"].includes(g))).map(([g, name]) => {
    const rows = toolsIn(g).filter(k => hit(QUESTION[k] + " " + titleOf(k) + " " + topic(k).near)).map(k => qRow("t-" + k, QUESTION[k], titleOf(k)));
    if (g === "feuchte" && hit("Bleibt mein Aufbau trocken? " + topic("werkstatt").near)) rows.unshift(qRow("werkstatt", "Bleibt mein Aufbau trocken?", "Aufbau-Werkstatt"));
    return rows.length ? `<div><h3 class="lt">${name}</h3><div class="liste">${rows.join("")}</div></div>` : "";
  }).join("");
  const home = `<div><h3 class="lt">Heizen</h3><div class="liste">${qRow("heizen", "Fragen zur Heizung", "Abgleich, Pumpe, Wärmepumpe, Warmwasser")}</div></div>`;
  $("fragen-liste").innerHTML = html && !words.length ? html + home : html || `<p>Dazu gibt es keine Frage. Vielleicht hilft die <a href="hilfe.html" data-hilfe="">Hilfe</a>.</p>`;
}
drawQuestions();
$("frage-suche").addEventListener("input", e => drawQuestions(e.target.value));
$("panels").innerHTML =
  panel("plan", "Sanierungsfahrplan", "Maßnahmen anhaken, Kosten eintragen, in die Reihenfolge bringen. Jeder Schritt wird Raum für Raum gerechnet: Heizlast, nötiger Vorlauf, Verbrauch, Kosten und CO₂.",
    `<div class="tbl"><table class="var" id="m-table"></table></div>
     <p class="alt-note" id="m-from" role="status" hidden></p>
     <p class="note" style="margin-top:6px">Kosten sind grobe Annahmen für die Vollkosten. Bitte Angebote eintragen.</p>
     <p class="note" id="m-asbestos" hidden></p>
     <div class="ws-top" style="margin-top:12px">${number("m-gap", "Jahre zwischen zwei Schritten", 2, 1, 10, 1)}${number("m-hor", "Betrachtete Jahre", 20, 5, 40, 1)}
     ${priceField("m-gas", "gas")}${priceField("m-strom", "wp")}${check("m-sub", "Förderung einrechnen", true)}${check("m-isfp", "mit iSFP", false)}</div>`,
    "Fahrplan rechnen", `<button type="button" class="go" id="m-orders">Beste Reihenfolge suchen</button>`) +
  panel("hebel", "Kleine Hebel: was ohne Sanierung geht", "Was bringt es, ohne Gerüst und Kredit: ein Grad weniger, Nachtabsenkung, Rollläden, Pumpe, Decke selbst dämmen, Duschkopf, Rohre und Bodentreppe? Jeder Hebel wird allein gegen das Haus gerechnet und nach den Kosten einer eingesparten Kilowattstunde sortiert.",
    `<div class="ws-top">${select("lv-h", "Heizung", [["gas", "Gaskessel"], ["waermepumpe", "Wärmepumpe"]], "gas")}${number("lv-p", "Personen, die duschen", 3, 0, 20, 1)}
     ${number("lv-r", "Ungedämmte Heizungsrohre im Keller, m", 0, 0, 500, 1, "Vor- und Rücklauf zusammen")}${number("lv-z", "Ungedämmte Zirkulationsleitung, m", 0, 0, 500, 1, "läuft Tag und Nacht; 0: keine")}
     ${priceField("lv-gas", "gas")}${priceField("lv-strom", "wp")}${priceField("lv-haus", "haus", "für die Pumpe, wenn mit Gas geheizt wird")}</div>`,
    "Kleine Hebel rechnen") +
  panel("summer", "Sommerhitze", "Wie heiß werden die Zimmer, und was bringen Sonnenschutz und offene Fenster in der Nacht?",
    `<div class="ws-top">${select("su-f", "Sonnenschutz", F_C)}${number("su-n", "Luftwechsel nachts, 1/h", 2, 0.5, 10, 0.5, "gekippt etwa 1 bis 2, Querlüften bis 5")}</div>`) +
  panel("week", "Hitzewoche im Zimmer", "Ein paar heiße, klare Tage hintereinander: Wie warm wird das Zimmer, woher kommt die Hitze, und was hilft? Verglichen werden Sonnenschutz, offene Fenster in der Nacht, schwere Bauteile innen und Holzfaser im Dach.",
    `<div class="ws-top"><label for="we-r">Zimmer<select id="we-r"></select><small>für Verlauf und Wärmebilanz</small></label>
     ${number("we-p", "Höchste Temperatur am Tag, °C", 34, 26, 45, 1)}${number("we-l", "Tiefste in der Nacht, °C", 20, 10, 30, 1)}${number("we-d", "Heiße Tage", 5, 1, 14, 1)}
     ${select("we-f", "Sonnenschutz", F_C)}${number("we-n", "Luftwechsel nachts, 1/h", 2, 0.5, 10, 0.5, "gekippt etwa 1 bis 2, Querlüften bis 5")}</div>`) +
  panel("comfort", "Behaglichkeit nach Raum und Zeit", "Wann und wo ist es wie behaglich? Jede Stunde des Jahres in jedem Raum, aus Lufttemperatur, Wärme der Wände und Fenster und Feuchte.",
    `<div class="ws-top">${field("cm-n", "Luftwechsel, 1/h", `<input type="number" id="cm-n" min="0.05" max="20" step="any">`, "Fugen und normales Lüften, das ganze Jahr")}
     ${number("cm-v", "Fenster nachts offen, 1/h", 0, 0, 10, 0.5, "0: zu; gekippt etwa 1 bis 2, Querlüften bis 5")}
     ${select("cm-f", "Sonnenschutz", [["", "keiner"], ...F_C])}${number("cm-p", "Personen", 3, 0, 20, 1, "für die Feuchte")}</div>`) +
  panel("night", "Nachtabsenkung je Heizkreis", "Was spart es, nachts das Wasser eines Heizkreises kühler zu fahren oder ihn ganz abzuschalten? Jeder Heizkreis wird einzeln durch das ganze Jahr gerechnet, mit dem Aufheizen am Morgen.",
    `<div class="ws-top">${select("ns-src", "Wärmeerzeuger", [["gas", "Gas-Brennwertkessel"], ["waermepumpe", "Wärmepumpe"]], "gas")}
     ${field("ns-a", "Absenken von", `<input type="time" id="ns-a" value="22:30" required>`)}${field("ns-b", "bis", `<input type="time" id="ns-b" value="05:30" required>`)}
     ${field("ns-k", "Eigener Wert, K kühler", `<input type="number" id="ns-k" min="0.5" max="50" step="0.5" placeholder="nur die Stufen">`, "zusätzlich zu den Stufen 5 bis 20 K, bei Fußbodenheizung 2 bis 8 K")}</div>
     <details class="hl mehr"><summary>Regelung und Preise <span>· übliche Werte sind eingetragen</span></summary><div class="hl-body"><div class="ws-top">
     ${number("ns-boost", "Morgens Vorlauf anheben um, K", 10, 0, 20, 1, "zwei Stunden lang, damit es schneller warm wird. 0: nicht")}
     ${number("ns-cold", "Durchheizen unter, °C", -5, -25, 15, 1, "Tagesmittel draußen. In kälteren Nächten wird nicht abgesenkt")}
     ${field("ns-tv", "Vorlauf am kältesten Tag, °C", `<input type="number" id="ns-tv" min="28" max="90" step="0.5" placeholder="wie nötig">`, "leer: was der kritische Raum braucht")}
     ${number("ns-eur", "Kosten der Regelung, € je Heizkreis", 0, 0, 5000, 10, "0: Die vorhandene Regelung kann es schon")}
     ${priceField("ns-gas", "gas")}${priceField("ns-wp", "wp")}${priceField("ns-haus", "haus", "für die Pumpen")}</div></div></details>`) +
  panel("cold", "Auskühlen und Aufheizen", "Wie schnell wird das Haus kalt, wenn die Heizung ausfällt? Und lohnt es sich, sie nachts abzusenken, wenn sie morgens mehr leisten muss?",
    `<div class="ws-top">${number("co-t", "Draußen, °C", -5, -25, 10, 1, "Tag und Nacht gleich, trüb")}${number("co-k", "Nachts absenken um, K", 4, 0.5, 10, 0.5)}
     ${number("co-a", "von, Uhr", 22, 12, 23, 1)}${number("co-b", "bis, Uhr", 6, 1, 11, 1)}</div>`) +
  panel("mould", "Schimmel an Ecke, Laibung und Decke", "Die Werkstatt prüft die ungestörte Wand. Kälter ist es an Ecken und Anschlüssen. Hier rechnet die Bibliothek sie als zweidimensionales Temperaturfeld bei 20 °C innen und −5 °C außen.",
    `<div class="ws-top"><label for="mo-w">Außenwand<select id="mo-w"></select></label>${check("mo-b", "mit durchlaufender Balkonplatte", false)}</div>`) +
  panel("inner", "Innendämmung über mehrere Jahre", "Trocknet die Wand hinter einer Innendämmung, oder wird sie von Jahr zu Jahr nasser? Gerechnet wird Stunde für Stunde mit Schlagregen, Sonne und Raumluft. Das dauert am Rechner etwa eine Minute, am Handy mehrere.",
    `<div class="ws-top"><label for="in-w">Außenwand<select id="in-w"></select></label>
     ${select("in-s", "Dämmung innen", [["calciumsilikat", "Calciumsilikat, verputzt"], ["holzfaser", "Holzfaserplatte, verputzt"], ["mw_bremse", "Mineralwolle mit Dampfbremse"], ["mw_offen", "Mineralwolle ohne Dampfbremse"], ["eps", "Styropor mit Gipskarton"]])}
     ${number("in-d", "Dicke der Dämmung, cm", 6, 1, 30, 1, "üblich sind 4 bis 8")}
     ${select("in-f", "Fassade", [["", "wie in der Datei"], ["putz_dicht", "Putz, intakt und wasserabweisend"], ["putz_alt", "alter, saugender Putz"], ["sicht", "unverputztes Mauerwerk"]])}
     ${select("in-o", "Wand zeigt nach", [["", "Seite mit dem meisten Regen"], ["N", "Norden"], ["NE", "Nordosten"], ["E", "Osten"], ["SE", "Südosten"], ["S", "Süden"], ["SW", "Südwesten"], ["W", "Westen"], ["NW", "Nordwesten"]])}
     ${select("in-e", "Lage", [["geschuetzt", "geschützt, enge Bebauung"], ["normal", "üblich"], ["frei", "frei, dem Wind ausgesetzt"]], "normal", "halber, einfacher, doppelter Schlagregen")}
     ${number("in-r", "Niederschlag im Jahr, mm", 790, 0, 3000, 10, "Deutschland im Mittel 790")}
     ${select("in-l", "Feuchte im Raum", [["normal", "normal"], ["high", "hoch, viele Personen"]])}
     ${number("in-y", "Jahre nach dem Dämmen", 5, 2, 20, 1)}</div>`) +
  panel("roof", "Holzdach über mehrere Jahre", "Unter Bitumen, Folie oder Blech trocknet ein Holzdach nur nach innen. Bleibt das Holz trocken? Gerechnet wird Stunde für Stunde mit Sonne, Nachthimmel, Raumluft und kleinen Lücken, bis ein Jahr dem anderen gleicht. Das dauert am Rechner ein bis zwei Minuten, am Handy länger.",
    `<input type="hidden" id="rf-spec"><div class="ws-top"><label for="rf-w">Dach<select id="rf-w"></select></label>
     ${select("rf-r", "Dampfbremse innen", [["", "wie im Aufbau"], ["variabel", "feuchtevariabel"], ["fest", "fester Wert, sd-Wert 2 m"], ["folie", "PE-Folie"], ["alu", "Aluminium-Dampfsperre"], ["keine", "keine"]])}
     ${select("rf-c", "Farbe außen", [["0.8", "dunkel, etwa Bitumen"], ["0.6", "mittel, etwa grau"], ["0.3", "hell"]], "0.8")}
     ${select("rf-s", "Schatten auf dem Dach", [["0", "keiner"], ["0.5", "die halbe Zeit"], ["1", "immer, auch unter Solarmodulen oder Kies"]], "0")}
     ${number("rf-t", "Dachneigung, Grad", "", 0, 85, 1, "leer: wie in der Datei, Beispiele sind flach")}
     ${select("rf-o", "Dach zeigt nach", [["", "wie in der Datei"], ...Object.entries({N: "Norden", NE: "Nordosten", E: "Osten", SE: "Südosten", S: "Süden", SW: "Südwesten", W: "Westen", NW: "Nordwesten"})], "", "beim Flachdach ohne Bedeutung")}
     ${select("rf-q", "Luftdichtheit", [["vorgefertigt", "im Werk vorgefertigt"], ["neubau", "neu gebaut nach Norm"], ["unbekannt", "älter oder nicht geprüft"]], "neubau")}
     ${number("rf-h", "Höhe der beheizten Räume, m", 6, 2, 30, 0.5, "alle offen verbundenen Geschosse: je höher, desto mehr Luft drückt ins Dach")}
     ${select("rf-l", "Feuchte im Raum", [["normal", "normal"], ["high", "hoch, viele Personen"]])}</div>`) +
  panel("range", "Wie sicher ist die Heizlast?", "Alte Bauteile kennt niemand genau. Wählen Sie, wie gut Sie jedes kennen: Die Rechnung würfelt 300-mal und zeigt die Spanne und welches Nachmessen sich lohnt.",
    `<div class="ws-top" id="ra-in"></div>`) +
  panel("use", "Verbrauch abgleichen", "Passt das Modell zu Ihrer Rechnung? Alte Häuser brauchen meist deutlich weniger als berechnet, weil nicht jeder Raum 20 °C hat.",
    `<div class="ws-top">${number("us-q", "Verbrauch im Jahr", 30000, 1, 1000000, 1, "am besten das Mittel aus drei Jahren")}
     ${select("us-u", "Einheit", [["gas_kwh", "kWh Gas laut Rechnung"], ["gas_m3", "m³ Gas"], ["oel_l", "Liter Heizöl"]])}${check("us-w", "Warmwasser ist dabei", true)}</div>`) +
  panel("data", "Eigene Messdaten auswerten", "Alle anderen Werkzeuge rechnen mit angenommenen Werten. Mit eigenen Messungen sehen Sie, wie gut Wand oder Haus wirklich sind.", `<div id="md-form"></div>`, "Auswerten") +
  panel("heat", "Heizungen im Vergleich", "Der Kessel muss raus, was kommt hinein? Jede Heizung mit Anschaffung, Förderung, Energie, Wartung und CO₂ für dieses Haus.",
    `<div class="tbl"><table class="var" id="ht-table"><thead><tr><th>Heizung</th><th>Anschaffung, €</th><th>Wartung, €/Jahr</th></tr></thead><tbody>${HEAT.map(([k, t, inv, m]) => `<tr><td>${check("ht-on-" + k, t, true)}</td>
      <td><input type="number" id="ht-inv-${k}" value="${inv}" min="0" step="500" style="width:7em" aria-label="Anschaffung ${t}"></td><td><input type="number" id="ht-m-${k}" value="${m}" min="0" step="10" aria-label="Wartung ${t}"></td></tr>`).join("")}</tbody></table></div>
     <p class="note" style="margin-top:6px">Grobe Richtwerte für ein Einfamilienhaus, Anschaffung mit Einbau vor Förderung, Wartung mit Schornsteinfeger. Bitte Angebote eintragen. Fernwärme nur ankreuzen, wenn es ein Netz gibt.</p>
     <details class="hl mehr"><summary>Preise <span>· Gas, Strom, Pellets, Fernwärme</span></summary><div class="hl-body"><div class="ws-top">${priceField("ht-gas", "gas")}${priceField("ht-strom", "wp")}
     ${number("ht-pellets", "Pellets, ct/kWh", 9, 1, 100, 0.1, "9 ct sind rund 450 € je Tonne")}${number("ht-fern", "Fernwärme, ct/kWh", 15.6, 1, 100, 0.1, "mit Grundpreis")}
     ${number("ht-esc", "Energie wird teurer, % im Jahr", 0, -5, 15, 0.5, "über die Inflation hinaus")}${number("ht-y", "Betrachtete Jahre", 20, 1, 40, 1)}</div></div></details>
     <h4>Förderung (KfW 458)</h4><div class="ws-top">${select("ht-date", "Antrag", [["2027-01-15", "bis Januar 2027"], ["2027-03-01", "Februar bis Juni 2027"], ["2027-07-15", "Juli 2027"], ["2027-09-01", "August 2027 bis Januar 2028"], ["2028-03-01", "Februar bis Juli 2028"], ["2028-09-01", "August 2028 bis Januar 2029"], ["", "keine Förderung"]], "2027-03-01")}
     ${select("ht-inc", "Zu versteuerndes Einkommen im Haushalt", [["", "über 50.000 €"], ["50000", "40.001 bis 50.000 €"], ["40000", "30.001 bis 40.000 €"], ["30000", "bis 30.000 €"]], "", "mit einem Kind unter 18 Jahren 10.000 € abziehen")}
     ${check("ht-own", "Ich wohne selbst im Haus", true)}${check("ht-old", "Alte Heizung: Öl, oder Gas ab 20 Jahre", true)}${check("ht-eu", "Wärmepumpe aus der EU", true)}</div>
     <details class="hl mehr"><summary>Heizkörper für die Wärmepumpe <span>· höchster Vorlauf, Kosten</span></summary><div class="hl-body"><div class="ws-top">${number("ht-tv", "Vorlauf höchstens, °C", 55, 35, 60, 1, "Räume, die mehr brauchen, bekommen größere Heizkörper")}${number("ht-rad", "Größere Heizkörper, € je Raum", 900, 0, 10000, 50)}</div></div></details>`,
    "Heizungen vergleichen") +
  panel("hp", "Wärmepumpe und Photovoltaik", "Welche Größe passt, wie oft hilft der Heizstab, was hört der Nachbar, und wie viel Strom kommt vom Dach?",
    `<div class="ws-top">${field("hp-kw", "Leistung bei A2/W35, kW", `<input type="number" id="hp-kw" min="1" max="100" step="0.5" placeholder="Vorschlag">`, "leer: Vorschlag der Rechnung")}
     ${number("hp-lw", "Schallleistung nachts, dB(A)", 55, 30, 80, 1, "Datenblatt")}${number("hp-r", "Abstand zum Nachbarfenster, m", 6, 1, 100, 0.5)}
     ${select("hp-pl", "Aufstellung", [["frei", "frei"], ["Wand", "vor einer Wand"], ["Ecke", "in einer Ecke"]], "Wand")}
     ${select("hp-ge", "Gebiet", [["reines Wohngebiet", "reines Wohngebiet"], ["allgemeines Wohngebiet", "allgemeines Wohngebiet"], ["Mischgebiet", "Mischgebiet"]], "allgemeines Wohngebiet")}
     ${number("hp-pv", "Photovoltaik, kWp", 8, 0, 100, 0.5)}${number("hp-ti", "Dachneigung, °", 35, 0, 90, 5)}
     ${select("hp-az", "Ausrichtung", [["90", "Ost"], ["135", "Südost"], ["180", "Süd"], ["225", "Südwest"], ["270", "West"]], "180")}
     ${number("hp-ba", "Batterie, kWh", 0, 0, 100, 1)}${number("hp-hh", "Haushaltsstrom, kWh/Jahr", 3500, 0, 50000, 100)}
     ${priceField("hp-p", "haus", "ein Zähler für Haus und Wärmepumpe")}${number("hp-fi", "Einspeisung, ct/kWh", 8, 0, 50, 0.1, "Annahme")}</div>`) +
  panel("wpv", "Wärmepumpen vergleichen", "Echte Geräte im selben Haus, Stunde für Stunde durch dasselbe Jahr: Wie viel Strom braucht jedes, wann hilft der Heizstab, wie oft taktet es, und wo fehlt Wärme?",
    `<div class="ws-top">${field("wpv-tv", "Vorlauf am kältesten Tag, °C", `<input type="number" id="wpv-tv" min="25" max="80" step="1" placeholder="wie nötig">`, "leer: was die Heizkörper brauchen")}${number("wpv-hs", "Heizstab, kW", 9, 0, 30, 0.5, "0: keiner")}${priceField("wpv-p", "wp")}
     ${check("wpv-ww", "Warmwasser einrechnen", true)}${check("wpv-fit", "nur passende Geräte (Größe und Vorlauf)", true)}</div>
     <h4>Pufferspeicher (Heizwasser)</h4>
     <div class="ws-top">${number("wpv-buf", "Inhalt, Liter", 0, 0, 5000, 10, "0: keiner. Macht die Laufzeiten länger")}${select("wpv-par", "Einbau", [["", "in Reihe, im Rücklauf"], ["1", "parallel, als Trennspeicher"]], "")}${number("wpv-lift", "Zuschlag beim Vorlauf, K", 3, 0, 20, 0.5, "nur parallel, weil sich Vor- und Rücklauf mischen (Annahme)")}${field("wpv-water", "Heizwasser, das immer umläuft, Liter", `<input type="number" id="wpv-water" min="1" max="5000" step="10" placeholder="geschätzt">`, "ohne Puffer; leer: geschätzt, die Hälfte der Heizkörper gilt als offen")}${number("wpv-dt", "Schaltdifferenz, K", 5, 1, 20, 0.5, "so weit steigt das Wasser vom Einschalten bis zum Ausschalten")}</div>
     <h4>Warmwasserspeicher (Trinkwasser)</h4>
     <div class="ws-top" style="max-width:16em">${number("wpv-tank", "Inhalt, Liter", 300, 0, 5000, 10, "für Dusche und Hähne. 0: ohne Speicherverluste")}</div>
     <details class="hl mehr"><summary>Geräte auswählen <span>· alle sind angehakt</span></summary><div class="hl-body"><div class="ws-top">${UNITS.map(([k, t]) => check("wpv-on-" + k, t, true)).join("")}</div></div></details>
     <details class="hl mehr" id="wpv-box"><summary>Eigene Wärmepumpe laden <span id="wpv-hint">· aus einer YAML-Datei</span></summary><div class="hl-body">
       <p class="note">Werte aus dem Datenblatt in die Vorlage eintragen oder eine Datei öffnen. Dezimalzahlen mit Punkt. Das Gerät bleibt in diesem Browser gespeichert und steht auch bei „Wärmepumpe auslegen“ zur Wahl.</p>
       <div id="wpv-own"></div>
       <label for="wpv-yaml">Gerätedatei (YAML)</label><textarea id="wpv-yaml" rows="22" spellcheck="false" autocomplete="off"></textarea>
       <div class="ws-btns"><button type="button" class="go" id="wpv-add">Prüfen und hinzufügen</button><label class="mini" for="wpv-file" style="cursor:pointer">Datei öffnen <input type="file" id="wpv-file" accept=".yaml,.yml,.json,.txt"></label><button type="button" id="wpv-save">Als Datei sichern</button><button type="button" id="wpv-new">Vorlage einsetzen</button></div>
       <p id="wpv-msg" role="status"></p></div></details>`, "Geräte vergleichen") +
  panel("wpa", "Wärmepumpe auslegen: mit wenig Aufwand", "Was muss sich an der alten Heizung wirklich ändern, damit eine Wärmepumpe gut läuft? Gesucht werden die wenigsten Eingriffe an Heizkörpern, Rohren und Pumpe, und welcher davon sich auf Dauer lohnt.",
    `<div class="ws-top"><label for="wpa-unit">Gerät<select id="wpa-unit"></select><small>mit Gerät gelten dessen Leistung, Arbeitszahlen und höchster Vorlauf</small></label>${number("wpa-tv", "Gewünschter Vorlauf am kältesten Tag, °C", 55, 35, 75, 1, "Richtwert 55, kühler spart Strom")}${number("wpa-rad", "Neuer Heizkörper mit Einbau, €", 900, 0, 10000, 50, "mittlere Größe, 2 kW Normleistung")}${priceField("wpa-wp", "wp")}${priceField("wpa-haus", "haus", "für die Pumpen")}</div>
     <div class="ws-top">${check("wpa-topo", "Auch andere Rohrwege prüfen (experimentell)", false)}</div>
     <p class="note" id="wpa-topo-note" hidden>Vorlauf, Heizkörper und Rohre werden dann zusammen gesucht. Das dauert mehrmals so lange. Raum des Geräts, Deckendurchgänge und gesperrte Räume gelten wie bei <a href="#t-topo">Rohre neu ordnen</a>.</p>
     <details class="hl mehr"><summary>Gerät und weitere Kosten <span>· übliche Werte sind eingetragen</span></summary><div class="hl-body"><div class="ws-top">${field("wpa-kw", "Leistung bei A2/W35, kW", `<input type="number" id="wpa-kw" min="1" max="100" step="0.5" placeholder="Vorschlag">`, "leer: Vorschlag der Rechnung")}
     ${number("wpa-max", "Höchster Vorlauf des Geräts, °C", 70, 40, 80, 1, "Datenblatt; mit Propan (R290) meist 70 bis 75, sonst 55 bis 60")}${field("wpa-q", "Mindestvolumenstrom, l/h", `<input type="number" id="wpa-q" min="50" max="10000" step="10" placeholder="80 je kW">`, "Datenblatt")}${number("wpa-h", "Restförderhöhe der Pumpe, m", 4.6, 0.5, 15, 0.1, "Datenblatt")}
     ${number("wpa-an", "Anschluss versetzen, €", 300, 0, 10000, 50, "für breitere Heizkörper")}${number("wpa-ro", "Neue Rohre, € je m Weg", 120, 0, 2000, 10, "Vor- und Rücklauf, auf der Wand")}${number("wpa-sp", "Trennspeicher mit Pumpe, €", 2000, 0, 20000, 100)}${number("wpa-ab", "Hydraulischer Abgleich, €", 1000, 0, 10000, 50)}${number("wpa-y", "Betrachtete Jahre", 20, 1, 40, 1)}</div></div></details>`, "Auslegung suchen") +
  panel("topo", `Rohre neu ordnen <span class="badge bad" style="vertical-align:middle">experimentell</span>`, "Lassen sich die Heizkörper besser anschließen, mit möglichst vielen alten Rohren? Die Suche hängt Heizkörper um, teilt Stränge und prüft, ob es Hahnblock und Weiche noch braucht. Auf Wunsch rechnet sie den Wechsel auf eine Wärmepumpe mit. Das Geschoss wechseln neue Rohre am liebsten dort, wo schon welche durch die Decke gehen.",
    `<p class="note">Lassen Sie leer, was Sie nicht wissen. Dann nimmt die Rechnung einen üblichen Wert an und nennt ihn im Ergebnis.</p>
     <div class="ws-top">${select("tp-old", "Heizung heute", [["gas", "Gas-Brennwertkessel"], ["waermepumpe", "Wärmepumpe"]], "gas")}${select("tp-src", "Heizung danach", [["waermepumpe", "Wärmepumpe"], ["gas", "Gas-Brennwertkessel"]], "waermepumpe", "ist sie eine andere, zählen Gerätepreis und Förderung mit")}
     ${field("tp-tv", "Gewünschter Vorlauf, °C", `<input type="number" id="tp-tv" min="35" max="75" step="1" placeholder="Heizkörper bleiben">`, "am kältesten Tag; zu kleine Heizkörper werden dafür getauscht")}
     ${field("tp-now", "Vorlauf heute, °C", `<input type="number" id="tp-now" min="30" max="90" step="0.5" placeholder="unbekannt">`, "am kältesten Tag, abgelesen am Gerät oder aus der Heizkurve")}
     <label for="tp-room">Das Gerät steht im Raum<select id="tp-room"></select></label></div>
     <div class="ws-top" id="tp-risers"></div>
     <details class="hl mehr"><summary>Pumpe und Kosten <span>· übliche Werte sind eingetragen</span></summary><div class="hl-body"><div class="ws-top">${field("tp-pf", "Größte Wassermenge der Gerätepumpe, l/h", `<input type="number" id="tp-pf" min="50" max="10000" step="10" placeholder="unbekannt">`, "Datenblatt oder Anzeige am Gerät")}
     ${field("tp-ph", "Restförderhöhe der Gerätepumpe, m", `<input type="number" id="tp-ph" min="0.5" max="15" step="0.1" placeholder="unbekannt">`, "Datenblatt; 100 mbar sind 1 m")}${field("tp-q", "Mindestwassermenge, l/h", `<input type="number" id="tp-q" min="50" max="10000" step="10" placeholder="80 je kW">`, "Datenblatt der Wärmepumpe")}
     ${field("tp-pw", "Leistung aller Heizungspumpen heute, W", `<input type="number" id="tp-pw" min="1" max="1000" step="1" placeholder="unbekannt">`, "Display oder Typenschild")}
     ${number("tp-ro", "Neue Rohre, € je m Weg", 120, 0, 2000, 10, "Vor- und Rücklauf, auf der Wand")}${number("tp-lo", "Neuer Durchbruch in der Decke, €", 600, 0, 10000, 50)}${number("tp-max", "Höchstens für Rohrarbeiten, €", 5000, 0, 50000, 500, "ohne Abgleich und Heizkörper")}${number("tp-y", "Betrachtete Jahre", 20, 1, 40, 1)}
     ${priceField("tp-gas", "gas")}${priceField("tp-wp", "wp")}${priceField("tp-haus", "haus", "für die Pumpen")}</div></div></details>
     <details class="hl mehr"><summary>Räume ohne neue Rohre <span>· sonst darf jeder welche bekommen</span></summary><div class="hl-body"><p class="note">Zum Beispiel frisch renovierte Räume. Der eigene Heizkörper darin darf trotzdem angeschlossen werden.</p><div class="ws-top" id="tp-closed"></div></div></details>
     <p class="note">Preis und Wartung der Geräte und die Förderung kommen aus <a href="#t-heat">Heizungen im Vergleich</a>.</p>`, "Bessere Verrohrung suchen") +
  panel("hb", "Hydraulischer Abgleich", "Bekommt jeder Heizkörper das Wasser, das er braucht? Vorlauf, Volumenströme, Ventile und Pumpe zusammen, mit Wärmepumpe oder Gaskessel im Geschoss Ihrer Wahl.",
    `<details class="hl" id="hf-box"><summary>Heizkörper und Stränge eintragen <span id="hf-hint"></span></summary><div class="hl-body" id="hf-body"></div></details>
     <div class="ws-top">${select("hb-src", "Wärmeerzeuger", [["waermepumpe", "Wärmepumpe"], ["gas", "Gas-Brennwertkessel"]], "waermepumpe", "setzt übliche Werte ein")}
     <label for="hb-fl">Gerät steht im<select id="hb-fl"></select><small>Kessel, Therme oder Innengerät; die Stränge beginnen dort</small></label>
     ${field("hb-kw", "Leistung, kW", `<input type="number" id="hb-kw" min="1" max="100" step="0.5" placeholder="Vorschlag">`, "leer: Vorschlag der Rechnung")}
     ${number("hb-dt", "Gewünschte Spreizung, K", 7, 3, 30, 0.5, "Wärmepumpe meist 5 bis 8")}
     ${field("hb-tv", "Vorlauf am kältesten Tag, °C", `<input type="number" id="hb-tv" min="28" max="90" step="0.5" placeholder="wie nötig">`, "leer: was der kritische Raum braucht")}
     ${field("hb-q", "Mindestvolumenstrom, l/h", `<input type="number" id="hb-q" min="50" max="10000" step="10" placeholder="80 je kW">`, "Datenblatt der Wärmepumpe")}
     ${number("hb-h", "Restförderhöhe der Pumpe, m", 4.6, 0.5, 15, 0.1, "Datenblatt")}
     ${field("hb-l", "Leitung außen bis innen, m", `<input type="number" id="hb-l" min="0.5" max="100" step="0.5" placeholder="5 m + Höhe">`, "einfache Länge")}</div>
     <details class="hl mehr"><summary>Pumpe von heute und Preise <span>· zeigt, ob sie zu stark ist</span></summary><div class="hl-body"><div class="ws-top">${field("hb-ph", "Eingestellte Förderhöhe, m", `<input type="number" id="hb-ph" min="0.2" max="15" step="0.1" placeholder="unbekannt">`, "steht am Display oder Drehknopf der Heizkörperpumpe")}
     ${field("hb-pw", "Leistung der Pumpe, W", `<input type="number" id="hb-pw" min="1" max="500" step="1" placeholder="unbekannt">`, "Display oder Typenschild; ungeregelt oft 80, ältere geregelte 25 bis 60")}
     ${priceField("hb-gas", "gas")}${priceField("hb-wp", "wp")}${priceField("hb-haus", "haus", "für die Pumpen")}</div></div></details>`) +
  panel("dhw", "Warmwasser und Zirkulation", "Wie viel Wärme geht in Speicher und Rohren verloren, wie lange muss die Pumpe laufen, und ist das Wasser heiß genug gegen Legionellen?",
    `<div class="ws-top">${select("wa-h", "Warmwasser kommt von", [["gas", "Gaskessel"], ["waermepumpe", "Wärmepumpe"], ["strom", "Heizstab, direkt mit Strom"]], "gas")}
     ${number("wa-p", "Personen", 3, 0, 50, 1)}${number("wa-l", "Liter je Person und Tag", 45, 0, 300, 5, "bei 40 °C: sparsam 30, mit Badewanne 70")}
     ${number("wa-v", "Speicher, Liter", 300, 0, 2000, 10, "0: Durchlauferhitzer oder Kombitherme")}
     ${select("wa-k", "Zustand des Speichers", [["A", "sehr gut, Klasse A"], ["B", "gut, Klasse B"], ["C", "üblich, Klasse C"], ["D", "älter, etwa wie Klasse D"], ["E", "alt, etwa wie Klasse E"]], "C", "steht auf dem Energielabel")}
     ${field("wa-s", "Warmhalteverlust, W", `<input type="number" id="wa-s" min="0" max="1000" step="1" placeholder="nach Klasse">`, "Datenblatt; kWh je 24 h mal 42")}
     ${number("wa-t", "Temperatur im Speicher, °C", 60, 40, 80, 1)}${select("wa-o", "Der Speicher steht", [["keller", "im unbeheizten Keller"], ["wohnung", "in einem beheizten Raum"]], "keller")}
     </div><details class="hl mehr"><summary>Rohre und Preise <span>· Länge, Dämmung, Gas, Strom</span></summary><div class="hl-body"><div class="ws-top">${number("wa-m", "Leitung bis zum fernsten Hahn, m", 12, 1, 200, 1, "einfacher Weg")}${number("wa-mk", "davon im unbeheizten Keller, m", 6, 0, 200, 1)}
     ${select("wa-d", "Rohr, innen", [["0.013", "13 mm (Kupfer 15 × 1)"], ["0.016", "16 mm (Kupfer 18 × 1)"], ["0.02", "20 mm (Kupfer 22 × 1)"], ["0.025", "25 mm (Kupfer 28 × 1,5)"]], "0.016")}
     ${select("wa-i", "Dämmung der Rohre", [["0", "keine"], ["0.009", "dünn, etwa 9 mm"], ["", "wie vorgeschrieben (20 oder 30 mm)"], ["0.04", "dick, 40 mm"]], "0.009")}
     ${priceField("wa-gas", "gas")}${priceField("wa-strom", "wp")}${priceField("wa-haus", "haus", "für Zirkulationspumpe und Heizstab")}</div></div></details><div class="ws-top">${select("wa-z", "Zirkulationspumpe", [["24", "läuft rund um die Uhr"], ["16", "läuft von 6 bis 22 Uhr"], ["6", "läuft morgens und abends"], ["eigen", "läuft zu eigenen Zeiten"], ["taster", "läuft auf Knopfdruck"], ["keine", "gibt es nicht"]], "24")}
     ${number("wa-w", "Leistung der Pumpe, W", 15, 0, 200, 1, "neu 3 bis 8, alt 20 bis 60")}</div>
     <div id="wa-uhr"><h4 id="wa-uhr-t">Zeitschaltuhr: In diesen Stunden läuft die Pumpe</h4><div class="uhr" role="group" aria-labelledby="wa-uhr-t">${[...Array(24).keys()].map(h => `<button type="button" data-h="${h}" aria-pressed="true" aria-label="${h} bis ${h + 1} Uhr">${h}</button>`).join("")}</div></div>`) +
  panel("air", "Lüftungskonzept nach dem Fenstertausch", "Neue Fenster machen das Haus dicht. Reichen die Fugen noch, damit es nicht schimmelt? Und wenn nicht: Wie viel Luft braucht welches Zimmer? So rechnet DIN 1946-6.",
    `<div class="ws-top">${select("ai-r", "Was wird gemacht?", [["fenster", "neue Fenster, mehr als ein Drittel"], ["dach", "Dach abdichten, mehr als ein Drittel"], ["neubau", "Neubau"], ["nichts", "weniger oder nichts davon"]], "fenster")}${number("ai-p", "Personen", 3, 1, 20, 1)}
     ${select("ai-w", "Wind am Ort", [["schwach", "windschwach"], ["stark", "windstark"]], "schwach")}${select("ai-i", "Wärmeschutz des Hauses", [["", "aus der Gebäudedatei"], ["hoch", "hoch, wie ab 1995 gebaut"], ["gering", "gering, auch nur mit neuen Fenstern"]], "")}${field("ai-m", "Feuchte am Tag, kg", `<input type="number" id="ai-m" min="0" max="60" step="0.5" placeholder="2 je Person">`, "Atmen, Kochen, Duschen, Wäsche")}
     ${field("ai-n", "Luftdichtheit n<sub>50</sub>, 1/h", `<input type="number" id="ai-n" min="0.2" max="20" step="0.1">`, "so, wie es nach der Arbeit ist; ohne Messung 2")}</div>`) +
  panel("luft", "Lüftung Raum für Raum", "Nachts sitzen alle hinter geschlossenen Türen, und die Luft im Rest des Hauses hilft ihnen nicht. Hier sehen Sie CO₂ und Feuchte in jedem Zimmer über einen Januartag, für sechs Arten zu lüften, mit Wärme, Strom und Kosten.",
    `<div class="ws-top">${number("lu-p", "Personen", 3, 1, 12, 1, "zwei im ersten Schlafzimmer, die anderen in den Kinderzimmern")}${field("lu-n", "Luftdichtheit n<sub>50</sub>, 1/h", `<input type="number" id="lu-n" min="0.2" max="20" step="0.1">`, "dicht 1 bis 3, Altbau 5 bis 10")}
     ${select("lu-t", "Türen der Schlafzimmer nachts", [["zu", "geschlossen"], ["offen", "offen"]], "zu")}
     ${select("lu-a", "Stoßlüften am Tag", [["1", "einmal"], ["2", "zweimal"], ["3", "dreimal"], ["4", "viermal"]], "2")}${number("lu-d", "Dauer je Mal, Minuten", 10, 1, 60, 1, "alle Fenster ganz offen")}
     ${select("lu-s", "Stufe der Lüftungsanlage", [["RL", "reduziert (70 %)"], ["NL", "Nennlüftung"], ["IL", "intensiv (130 %)"]], "NL")}
     ${field("lu-m", "Feuchte am Tag, kg", `<input type="number" id="lu-m" min="0" max="60" step="0.5" placeholder="2 je Person">`, "Atmen, Kochen, Duschen, Wäsche")}
     ${select("lu-h", "Heizung", [["gas", "Gaskessel"], ["waermepumpe", "Wärmepumpe"]], "gas")}${priceField("lu-gas", "gas")}${priceField("lu-strom", "wp")}${priceField("lu-haus", "haus", "für die Ventilatoren")}</div>`) +
  panel("cellar", "Keller lüften, ja oder nein?", "Im Sommer holt offenes Lüften oft Wasser in den Keller, statt ihn zu trocknen: Warme Luft bringt viel Wasser mit und kühlt an den Wänden ab. Vier Messwerte genügen für die Antwort.",
    `<h4>Jetzt</h4><div class="ws-top now">${number("ce-ti", "Keller, °C", 16, -5, 35, 0.5)}${number("ce-pi", "Feuchte im Keller, %", 75, 5, 100, 1)}
     ${number("ce-te", "Draußen, °C", 27, -25, 45, 0.5, "im Schatten")}${number("ce-pe", "Feuchte draußen, %", 50, 5, 100, 1, "Thermometer oder Wetterbericht")}
     ${field("ce-tw", "Kälteste Kellerwand, °C", `<input type="number" id="ce-tw" min="-10" max="35" step="0.5" placeholder="2 unter der Luft">`, "Infrarotthermometer, sonst leer")}</div>
     <div id="ce-now" aria-live="polite"></div>
     <h4 style="margin-top:26px">Übers ganze Jahr</h4><p class="note" style="margin-top:0">Wann trocknet Lüften in Ihrem Klimajahr, und welche Gewohnheit hält den Keller am trockensten?</p>
     <div class="ws-top">${number("ce-w", "Keller im Winter, °C", 9, -5, 25, 0.5, "kälteste Zeit")}${number("ce-s", "Keller im Sommer, °C", 17, 0, 30, 0.5, "wärmste Zeit")}
     ${field("ce-a", "Kellerfläche, m²", `<input type="number" id="ce-a" min="1" max="2000" step="1" placeholder="aus dem Haus">`, "leer: Fläche der Kellerdecke")}
     ${number("ce-g", "Wasser aus Wänden und Boden, l am Tag", 1, 0, 50, 0.1, "geschätzt: trocken unter 0,3, feuchter Altbau 1 bis 5")}
     ${number("ce-n", "Luftwechsel bei offenem Fenster, 1/h", 2, 0.1, 20, 0.1, "ein Kippfenster etwa 0,5, quer gelüftet 2 bis 5")}</div>`,
    "Kellerjahr rechnen") +
  `<div class="tool" id="t-report" hidden><h3>Druckbarer Bericht</h3>
    <p class="lede">Haus, Grundrisse, Bauteile und alle gerechneten Werkzeuge auf wenigen Seiten. Im Druckdialog lässt sich der Bericht als PDF speichern.</p>
    <div class="ws-top">${field("re-t", "Titel", `<input type="text" id="re-t" maxlength="80" placeholder="Name des Hauses">`)}${field("re-b", "Bearbeitet von", `<input type="text" id="re-b" maxlength="80">`)}</div>
    ${field("re-n", "Anmerkungen", `<textarea id="re-n" style="min-height:90px;font:inherit;margin-top:4px"></textarea>`)}
    <p class="note" id="re-list"></p>
    <div class="ws-btns"><button type="button" class="go" id="re-all">Fehlendes rechnen</button><button type="button" class="go" id="re-print">Bericht drucken</button></div>
    <p class="warn" id="t-report-err" role="alert"></p></div>`;

function show(id) {
  current = id;
  $("frage").textContent = QUESTION[id];
  for (const [k] of LIST) $("t-" + k).hidden = k !== id;
  $("zu-box").hidden = AS_IS.includes(id) || id === "report";
  drawConfig();
  if (id === "report") reportList();
  else readable($("t-" + id + "-out"));
}
$("panels").addEventListener("click", e => { const b = e.target.closest("[data-run]"); if (b) run(b.dataset.run); });

// state of the house for the tools: today, or after the ticked measures of the roadmap
const renovated = () => val("zu") === "saniert" ? {renovated: measureSpecs()} : {};
const climate = () => ({climate: window.HL.state().klima || "mittel"});
const GLASS = {dreifach: "3-fach-Glas", zweifach: "2-fach-Glas", dreifach_passiv: "Passivhausfenster", kasten_saniert: "Kastenfenster aufgearbeitet"};
const goalText = m => esc(m.label) + (m.glazing ? ` (${GLASS[m.glazing]})` : m.U_new != null ? ` (U ${fmt(m.U_new, 2)})` : m.n50_new != null ? ` (n<sub>50</sub> ${fmt(m.n50_new, 1)})` : m.theta_v != null ? ` (${fmt(m.theta_v)} °C)` : "");
// what a tool computes with: house, state and climate year, as shown above its button, on its result and in the report
const NO_CLIMATE = ["week", "mould", "range", "data"];
function configText(id) {
  const all = measureSpecs().map(goalText).join(", ");
  const state = id === "plan" ? (all ? `heute mit ${hasPump() ? "Wärmepumpe" : "Gaskessel"}, dann Schritt für Schritt: ${all}` : "heute, im Fahrplan ist keine Maßnahme angehakt")
    : id === "dhw" ? "Maßnahmen am Haus spielen für das Warmwasser keine Rolle"
    : id === "cellar" ? "Keller mit den Angaben hier, Maßnahmen am Haus zählen nicht"
    : id === "data" ? "Ihre Messdaten, verglichen mit dem Haus heute"
    : AS_IS.includes(id) || val("zu") !== "saniert" ? "heute, ohne Maßnahmen"
    : all ? `nach den Maßnahmen ${all}` : "heute, denn im Fahrplan ist keine Maßnahme angehakt";
  const kl = window.HL.state().klima || "mittel";
  const unit = id === "hb" ? `. Wärmeerzeuger: ${val("hb-src") === "gas" ? "Gas-Brennwertkessel" : "Wärmepumpe"}` : "";
  return `<b>${esc(window.HL.houseName(window.HL.house()))}</b>, ${state}${unit}${NO_CLIMATE.includes(id) ? "" : `. Klimajahr ${window.HL.CLIMATE[kl]}`}.`;
}
// the line above the form: follows every input, and says what does not count here
function drawConfig() {
  const id = current, box = $("rechnet");
  box.hidden = id === "report";
  if (id === "report" || !id) return;
  const not = [window.HL.adjusted() && "die Regler unter „Umbauen“", window.HL.ownTemps() && "die geänderten Raumtemperaturen aus „Heizlast Raum für Raum“"].filter(Boolean);
  let html = `Gerechnet wird: ${configText(id)}${not.length ? `<small>Hier zählen nicht mit: ${not.join(" und ")}.</small>` : ""}${!AS_IS.includes(id) && val("zu") === "saniert" ? ` <button type="button" data-go="plan">Maßnahmen ändern</button>` : ""}`;
  const odd = id === "hb" && val("hb-src") === "gas" && (hasPump() || pumpPlanned()) ? `<small>Gewählt ist ein Gaskessel, zu diesem Haus gehört aber eine Wärmepumpe.</small><button type="button" data-pump>Mit Wärmepumpe rechnen</button>` : "";
  html += odd;
  if (html !== drawnConfig) box.innerHTML = drawnConfig = html;
}
let drawnConfig = "";
$("rechnet").addEventListener("click", e => { if (e.target.closest("[data-pump]")) { $("hb-src").value = "waermepumpe"; $("hb-src").dispatchEvent(new Event("change", {bubbles: true})); } });
window.HL.onTemps = () => drawConfig();
// away: the house is another one, its results go; otherwise they stay, marked as outdated
function invalidate(ids = LIST.map(([k]) => k), away = false) {
  token++;
  for (const k of ids) if (TOOLS[k]) {
    results[k] = false;
    $("t-" + k + "-err").textContent = "";
    if (away) out(k, "");
    stale(k, !away && !!$("t-" + k + "-out").innerHTML);
  }
  if (ids.includes("hb")) window.HL.drawHints();
  drawConfig();
  drawHeatingView();
}
$("zu").addEventListener("change", () => pumpFollows());
$("zu").addEventListener("change", () => invalidate(["summer", "week", "comfort", "cold", "mould", "inner", "roof", "range", "heat", "hp", "wpv", "wpa", "topo", "hb", "air", "luft"]));

// ---- roadmap ---------------------------------------------------------------------------
let ms = [];
const measureSpecs = () => ms.filter(m => m.on);
function drawMeasures() {
  $("m-table").innerHTML = `<thead><tr><th>Maßnahme</th><th>Fläche</th><th>heute</th><th>Ziel</th><th>Kosten, €</th><th>Reihenfolge</th></tr></thead><tbody>` + ms.map((m, i) => {
    const goal = m.glazing ? `<select data-m="glazing" data-i="${i}" aria-label="Verglasung">${[...(m.box ? [["kasten_saniert", "Kastenfenster aufarbeiten"]] : []), ["dreifach", "3-fach-Glas"], ["zweifach", "2-fach-Glas"], ["dreifach_passiv", "Passivhausfenster"]].map(([k, t]) => `<option value="${k}"${k === m.glazing ? " selected" : ""}>${t}</option>`).join("")}</select>`
      : m.U_new != null ? `U <input type="number" data-m="U_new" data-i="${i}" value="${m.U_new}" min="0.08" max="3" step="0.01" aria-label="Ziel-U-Wert ${esc(m.label)}">`
      : m.n50_new != null ? `n<sub>50</sub> <input type="number" data-m="n50_new" data-i="${i}" value="${m.n50_new}" min="0.3" max="20" step="0.5" aria-label="Ziel n50">`
      : m.theta_v != null ? `<input type="number" data-m="theta_v" data-i="${i}" value="${m.theta_v}" min="35" max="70" step="1" aria-label="Ziel Vorlauf"> °C Vorlauf` : "";
    const now = m.U != null ? "U " + fmt(m.U, 2) : m.n50 != null ? `n<sub>50</sub> ${fmt(m.n50, 1)}` : "";
    return `<tr${m.on ? "" : ' class="off"'}><td class="first"><label class="chk"><input type="checkbox" data-m="on" data-i="${i}"${m.on ? " checked" : ""}> ${esc(m.label)}</label></td>
      <td class="now">${m.area ? fmt(m.area) + " m²" : ""}</td><td class="now">${now ? `<span class="heute">heute </span>${now}` : ""}</td><td class="goal" data-l="Ziel">${goal}</td>
      <td class="eur" data-l="Kosten, €"><input type="number" data-m="cost" data-i="${i}" value="${m.cost}" min="0" step="500" style="width:7em" aria-label="Kosten ${esc(m.label)}"></td>
      <td class="sort"><button type="button" class="mini" data-m="up" data-i="${i}" aria-label="${esc(m.label)} früher">↑</button> <button type="button" class="mini" data-m="down" data-i="${i}" aria-label="${esc(m.label)} später">↓</button></td></tr>`;
  }).join("") + "</tbody>";
  const boards = ms.find(m => m.asbestos);
  $("m-asbestos").hidden = !boards;
  if (boards) $("m-asbestos").textContent = `Vor der Wand hängen vermutlich Asbestzementplatten. Für „${boards.label}“ sind deshalb ${fmt(boards.asbestos)} € für Abbau und Entsorgung voreingestellt, ohne Gerüst und neue Fassade. Je nach Aufwand sind es etwa ${boards.asbestos_range.map(x => fmt(x)).join(" bis ")} €.`;
}
$("m-table").addEventListener("change", e => {
  const k = e.target.dataset.m, m = ms[+e.target.dataset.i];
  if (!k || !m) return;
  if (k === "on") { m.on = e.target.checked; if (m.key === "waermepumpe") pumpFollows(); }
  else if (k === "glazing") m.glazing = e.target.value;
  else if (isFinite(e.target.valueAsNumber) && e.target.checkValidity()) m[k] = e.target.valueAsNumber;
  $("m-from").hidden = true;
  drawMeasures(); measuresChanged(); keep();
});
$("m-table").addEventListener("click", e => {
  const b = e.target.closest("button[data-m]");
  if (!b) return;
  const i = +b.dataset.i, j = b.dataset.m === "up" ? i - 1 : i + 1;
  if (j < 0 || j >= ms.length) return;
  [ms[i], ms[j]] = [ms[j], ms[i]];
  $("m-from").hidden = true;
  drawMeasures(); invalidate(["plan"]); keep();
  $("m-table").querySelector(`button[data-m="${b.dataset.m}"][data-i="${j}"]`)?.focus();
});
function measuresChanged() { invalidate(val("zu") === "saniert" ? ["plan", "summer", "week", "comfort", "cold", "mould", "inner", "roof", "range", "heat", "hp", "wpv", "wpa", "topo", "hb", "air", "luft"] : ["plan"]); }
for (const id of ["m-gap", "m-hor", "m-sub", "m-isfp"]) $(id).addEventListener("change", () => invalidate(["plan"]));

const plannerParams = () => {
  // sorted by key: the planner and its results are kept for every order of the same measures
  const measures = [...measureSpecs()].sort((a, b) => a.key < b.key ? -1 : 1);
  return {measures, climate: window.HL.state().klima || "mittel", gas: window.HL.price("gas"), electricity: window.HL.price("wp"),
          subsidy: $("m-sub").checked, isfp: $("m-isfp").checked, heating: hasPump() ? "waermepumpe" : "gas"};
};
const horizon = () => ({years_between: numOf("m-gap") || 2, horizon: numOf("m-hor") || 20, scenario: val("k-szen")});
async function evaluateStates(planner, states) {
  for (let i = 0; i < states.length; i++) {
    pyStatus(`Rechne Zustand ${i + 1} von ${states.length} …`);
    await ask("plan_state", {planner, done: states[i]});
  }
}
TOOLS.plan = {title: "Sanierungsfahrplan",
  async run() {
    const order = measureSpecs().map(m => m.label), planner = plannerParams(), hz = horizon();
    if (!order.length) throw new Error("Bitte mindestens eine Maßnahme anhaken.");
    await evaluateStates(planner, order.map((_, i) => order.slice(0, i + 1)));
    return ask("plan", {planner, order, horizon: hz});
  },
  draw(r) {
    const st = r.steps, n = st.length, last = st[n - 1], first = st[0], N = r.years.length - 1;
    const W = 640, Hh = 270, max = 1.12 * Math.max(...r.cost, ...r.cost0) / 1000;
    const a = axes(W, Hh, 0, N, 0, max, "Jahre ab 2027", "Tsd. €", 50);
    const line = (ys, c) => `<path d="${path(r.years, ys.map(v => v / 1000), a.X, a.Y)}" fill="none" stroke="${c}" stroke-width="3"/>`;
    const bars = (key, unit, k, d) => {
      const m = Math.max(...st.map(s => s[key])) || 1;
      return st.map((s, i) => `<div class="bar"><span>${i ? i + ". " : ""}${esc(s.measure)}</span><i style="width:${100 * s[key] / m}%"></i><em>${fmt(s[key] / k, d)} ${unit}</em></div>`).join("");
    };
    const rooms = first.rooms.filter(q => q.theta_v !== null);
    const tvs = st.flatMap(s => s.rooms.map(q => q.theta_v).filter(v => v !== null)), lo = Math.min(...tvs, 35), hi = Math.max(...tvs);
    const heat = t => { const f = (t - lo) / Math.max(hi - lo, 1), p = [251, 227, 214], q = [181, 69, 43]; return `background:rgb(${p.map((v, i) => Math.round(v + (q[i] - v) * f))});color:${f > 0.6 ? "#fff" : "#1d1a17"}`; };
    const invest = Object.values(r.notes).reduce((s, x) => s + x.cost, 0), grant = Object.values(r.notes).reduce((s, x) => s + x.subsidy, 0);
    const diff = r.cost0[N] - r.cost[N], cross = r.years.find((y, i) => i > 0 && r.cost[i] <= r.cost0[i] && r.cost.slice(i).every((c, j) => c <= r.cost0[i + j]));
    const gap = horizon().years_between, brake = window.HINTS.brakingRoom(st);
    const how = s => { const x = r.notes[s.measure]; if (!x) return ""; const p = [];
      if (x.d > 0.001) p.push(`rund ${fmt(100 * x.d)} cm Dämmung (WLS 035)`); if (x.U) p.push(`U ${fmt(x.U, 2)}`);
      if (x.rooms) p.push(Object.keys(x.rooms).length ? Object.entries(x.rooms).map(([k, f]) => `${k} × ${fmt(f, 1)}`).join(", ") : "kein Raum braucht einen größeren"); return p.join(", "); };
    out("plan", `<div class="figs">${fig(fmt(last.phi_HL / 1000, 1) + " kW", "Heizlast am Ende", "heute " + fmt(first.phi_HL / 1000, 1))}${fig(fmt(last.theta_v) + " °C", "nötiger Vorlauf", "heute " + fmt(first.theta_v))}
      ${fig(fmt(last.cost) + " €", "Energie im Jahr", "heute " + fmt(first.cost))}${fig(fmt(last.co2, 1) + " t", "CO₂ im Jahr", "heute " + fmt(first.co2, 1))}</div>
      <div class="tbl" style="margin-top:14px"><table class="var"><tr><th>Schritt</th><th style="text-align:left">Ausführung</th><th>Heizlast</th><th>Vorlauf</th><th>Heizwärme im Jahr</th><th>Arbeitszahl</th><th>Endenergie im Jahr (Klasse)</th><th>Energie im Jahr</th><th>CO₂ im Jahr</th></tr>
      ${st.map((s, i) => `<tr><td>${i ? i + ". " : ""}${esc(s.measure)}</td><td style="text-align:left;white-space:normal">${esc(how(s))}</td><td>${fmt(s.phi_HL / 1000, 1)} kW</td><td>${fmt(s.theta_v)} °C</td><td>${fmt(s.Q_h / 1000, 1)} MWh</td>
        <td>${s.spf ? fmt(s.spf, 2) : ""}</td><td>${fmt(s.final_specific)} kWh/m² (${s.class})</td><td>${fmt(s.cost)} €</td><td>${fmt(s.co2, 1)} t</td></tr>`).join("")}</table></div>
      <div class="keep"><h4>Was die Maßnahmen kosten</h4><div class="tbl"><table class="var"><tr><th>Maßnahme</th><th>Beginn</th><th>Fläche</th><th>Kosten</th><th>je m²</th>${grant ? "<th>Förderung</th><th>Eigenanteil</th>" : ""}<th>spart an Energie</th></tr>
      ${st.slice(1).map((s, i) => { const x = r.notes[s.measure], area = (ms.find(m => m.on && m.label === s.measure) || {}).area, save = st[i].cost - s.cost;
        return `<tr><td>${i + 1}. ${esc(s.measure)}</td><td>${2027 + i * gap}</td><td>${area ? fmt(area) + " m²" : ""}</td><td>${fmt(x.cost)} €</td><td>${area ? fmt(x.cost / area) + " €" : ""}</td>${grant ? `<td>${fmt(x.subsidy)} €</td><td>${fmt(x.cost - x.subsidy)} €</td>` : ""}<td>${fmt(save)} €/Jahr</td></tr>`; }).join("")}
      <tr class="sum"><td>Summe</td><td></td><td></td><td>${fmt(invest)} €</td><td></td>${grant ? `<td>${fmt(grant)} €</td><td>${fmt(invest - grant)} €</td>` : ""}<td>${fmt(first.cost - last.cost)} €/Jahr</td></tr></table></div></div>
      <p class="note">Die Kosten sind die Eingaben aus der Maßnahmenliste, voreingestellt sind grobe Annahmen für die Vollkosten. Was ein Schritt spart, hängt von der Reihenfolge ab.</p>
      <div class="ws-res"><div><h4>Heizlast nach jedem Schritt</h4>${bars("phi_HL", "kW", 1000, 1)}</div>
      <div><h4>Investition und Energie über die Jahre aufsummiert</h4><svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Kumulierte Kosten mit und ohne Fahrplan">${a.g}${line(r.cost0, "var(--mute)")}${line(r.cost, "var(--brick)")}
        <text x="60" y="26" font-size="13" fill="var(--mute)">ohne Maßnahmen, ${hasPump() ? "Wärmepumpe" : "Gas"}: ${fmt(r.cost0[N] / 1000)} Tsd. €</text><text x="60" y="44" font-size="13" font-weight="600" fill="var(--brick)">Fahrplan mit Investition: ${fmt(r.cost[N] / 1000)} Tsd. €</text></svg></div></div>
      <p class="verdict">${cross ? `Nach ${cross} Jahren ist der Fahrplan günstiger als nichts zu tun.` : `Investition und Energie zusammen kosten in ${N} Jahren ${fmt(-diff)} € mehr, als nichts zu tun.`} Die Maßnahmen kosten ${fmt(invest)} €${grant ? `, davon trägt die Förderung ${fmt(grant)} €` : ""}. Über ${N} Jahre entstehen ${fmt(r.co20[N] - r.co2[N])} t CO₂ weniger.</p>
      ${brake ? `<p class="verdict"><b>Ein Raum bremst: ${esc(brake.room)}.</b> Am Ende braucht er ${fmt(brake.theta_v)} °C Vorlauf${brake.always ? ", und in jedem Schritt mehr als alle anderen" : ""}, alle anderen Räume kommen mit ${fmt(brake.rest)} °C aus. Ein größerer Heizkörper nur dort senkt den Vorlauf im ganzen Haus. Mit einer Wärmepumpe spart das Strom. Welcher Heizkörper passt, zeigt „Wärmepumpe auslegen“ für das Haus nach den Maßnahmen. <button type="button" data-go="wpa" data-state="saniert">Wärmepumpe auslegen</button></p>` : ""}
      <h4>Welche Vorlauftemperatur jeder Raum braucht, in °C, heute und nach jedem Schritt</h4><div class="tbl"><table class="var heat"><tr><th>Raum</th>${st.map((s, i) => `<th class="up"><span>${i ? `${i}. ${esc(s.measure)}` : "heute"}</span></th>`).join("")}</tr>
      ${rooms.map(q => `<tr><td>${esc(q.name)}</td>${st.map(s => { const v = (s.rooms.find(x => x.name === q.name) || {}).theta_v; return v === null || v === undefined ? "<td></td>" : `<td style="${heat(v)}">${fmt(v)}</td>`; }).join("")}</tr>`).join("")}</table></div>
      <p class="note">Jede Spalte zeigt das Haus, nachdem auch diese Maßnahme erledigt ist. Der höchste Wert einer Spalte bestimmt den Vorlauf im ganzen Haus, Räume mit eigenem gemischtem Kreis fehlen. Steht dort nur die Raumtemperatur, braucht der Raum rechnerisch keinen Heizkörper mehr. Ohne Heizkörper in der Gebäudedatei gelten solche, die heute für 70/55 °C passen. Die Wärmepumpe wird in jedem Zustand neu ausgelegt. Preise ohne Teuerung, CO₂-Preis nach dem gewählten Szenario. ${grant ? "Förderung: BEG-Einzelmaßnahmen 15 %, Heizung nach KfW 458 für Selbstnutzer mit altem fossilem Kessel, ohne Einkommensbonus, Richtlinien vom Juli 2026, Antrag im Dezember 2026. Ab Februar 2027 sinken die Heizungssätze halbjährlich, ein später Schritt bekommt also weniger. Ob die technischen Mindestanforderungen erfüllt sind, ist hier nicht geprüft." : ""}</p><div id="m-best"></div>`);
  }};
$("m-orders").addEventListener("click", async () => {
  const labels = measureSpecs().map(m => m.label);
  $("t-plan-err").textContent = "";
  if (labels.length < 2 || labels.length > 6) { $("t-plan-err").textContent = "Der Vergleich geht mit zwei bis sechs Maßnahmen."; return; }
  const planner = plannerParams(), hz = horizon();
  const mine = token, go = [...document.querySelectorAll("#werkzeuge button.go")];
  go.forEach(b => { b.disabled = true; });
  try {
    await evaluateStates(planner, [...Array(1 << labels.length).keys()].map(k => labels.filter((_, i) => k >> i & 1)));
    const r = await ask("orders", {planner, horizon: hz});
    if (mine !== token) return;
    const rank = r.best[0].order;
    const slots = ms.map((m, i) => m.on ? i : -1).filter(i => i >= 0), chosen = rank.map(l => ms.find(m => m.on && m.label === l));
    slots.forEach((i, k) => { ms[i] = chosen[k]; });
    drawMeasures(); keep();
    if (await run("plan")) $("m-best").innerHTML = `<h4>Reihenfolgen im Vergleich</h4><p class="verdict">Von ${fmt(r.n)} Reihenfolgen ist diese über ${numOf("m-hor")} Jahre die günstigste. Sie steht jetzt in der Tabelle.</p>
      <div class="tbl"><table class="var"><tr><th>Reihenfolge</th><th>Kosten gesamt</th><th>CO₂ gesamt</th></tr>${[...r.best, r.worst].map((x, i) => `<tr><td>${i === r.best.length ? "ungünstigste: " : ""}${x.order.map(esc).join(", ")}</td><td>${fmt(x.cost / 1000, 1)} Tsd. €</td><td>${fmt(x.co2)} t</td></tr>`).join("")}</table></div>
      <p class="note">Liegen die Summen nah beieinander, entscheidet besser, was ohnehin fällig ist und was zusammen gehört: Fenster vor oder mit der Fassade, ein Gerüst für Dach und Wand.</p>`;
  } catch (e) { if (mine === token) $("t-plan-err").textContent = e.message; }
  finally { pyStatus(""); go.forEach(b => { b.disabled = false; }); }
});

// ---- summer ------------------------------------------------------------------------------
TOOLS.summer = {title: "Sommerhitze",
  run: () => ask("summer", {...climate(), ...renovated(), shading: val("su-f"), night_ventilation: numOf("su-n") ?? 2}),
  draw(r) {
    const max = Math.max(r.limit * 1.1, ...r.cases.flatMap(c => c.Kh)), col = ["var(--brick)", "#d99a3d", "var(--cold)", "#4c8a5c"];
    const rows = r.rooms.map((q, i) => ({q, v: r.cases.map(c => c.Kh[i])})).sort((x, y) => y.v[0] - x.v[0]);
    const w = r.week, W = 640, Hh = 260, xs = w.theta_e.map((_, i) => i / 24);
    const lo = Math.floor(Math.min(...w.theta_e, ...w.after) - 1), hi = Math.ceil(Math.max(...w.before, ...w.theta_e) + 1), a = axes(W, Hh, 0, 7, lo, hi, "Tage der heißesten Woche", "°C", 40);
    const over = c => c.Kh.filter(v => v > r.limit).length;
    out("summer", `<p class="verdict">${over(r.cases[0]) ? `${over(r.cases[0])} von ${r.rooms.length} Räumen liegen über dem Anforderungswert von ${fmt(r.limit)} Kelvinstunden. Mit Sonnenschutz und Nachtlüftung ${over(r.cases[3]) ? (over(r.cases[3]) === 1 ? "bleibt einer darüber" : `bleiben ${over(r.cases[3])} darüber`) : "keiner mehr"}.` : `Kein Raum überschreitet den Anforderungswert von ${fmt(r.limit)} Kelvinstunden.`} Am wärmsten: ${esc(r.worst)}.${(window.HL.house().constructions || []).some(c => c.group === "wand" && c.layers) ? "" : " Von den Wänden ist hier nur der U-Wert bekannt. Schwere Wände speichern Wärme und dämpfen die Hitze, die Rechnung liegt deshalb zu hoch."}</p>
      <div class="ws-res"><div><h4>Übertemperatur im Jahr, Kelvinstunden über ${fmt(r.theta_limit)} °C</h4>
      <p class="legend">${r.cases.map((c, i) => `<span><i style="background:${col[i]}"></i>${esc(c.label)}</span>`).join("")}</p>
      <div class="multi head"><span>Raum</span><b></b><em>wie es ist → beides</em></div>
      ${rows.map(x => `<div class="multi"><span>${esc(x.q)}</span><div style="--lim:${100 * r.limit / max}%">${x.v.map((v, i) => `<i style="width:${100 * v / max}%;background:${col[i]}"></i>`).join("")}</div><em>${fmt(x.v[0])} → ${fmt(x.v[3])}</em></div>`).join("")}
      <p class="note">Senkrechte Linie: ${fmt(r.limit)} Kh/a, DIN 4108-2 für Wohngebäude, Region ${r.region}.</p></div>
      <div><h4>${esc(r.worst)} in der heißesten Woche</h4><svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Temperaturen in der heißesten Woche">${a.g}
      <path d="${path(xs, w.theta_e, a.X, a.Y)}" fill="none" stroke="var(--mute)" stroke-width="1.5"/><path d="${path(xs, w.before, a.X, a.Y)}" fill="none" stroke="${col[0]}" stroke-width="2.5"/><path d="${path(xs, w.after, a.X, a.Y)}" fill="none" stroke="${col[3]}" stroke-width="2.5"/></svg>
      <p class="legend"><span><i style="background:${col[0]}"></i>wie es ist</span><span><i style="background:${col[3]}"></i>mit beidem</span><span><i style="background:var(--mute)"></i>außen</span></p></div></div>
      <p class="note">Stundensimulation mit einem synthetischen Klimajahr. Der Sonnenschutz schließt ab 200 W/m² auf dem Fenster, die Fenster sind von 23 bis 6 Uhr offen, solange es drinnen über 23 °C und draußen kühler ist. Ein Hinweis, kein Nachweis nach DIN 4108-2. Bauteile, von denen nur der U-Wert bekannt ist, speichern hier keine Wärme.</p>`);
  }};

// ---- heat wave, outage and setback -----------------------------------------------------------
// Pointer readout for a line chart: a vertical line and the values of all series at the nearest point.
function readout(svg, a, xs, series, when, unit) {
  if (!svg) return;
  const NS = "http://www.w3.org/2000/svg", line = document.createElementNS(NS, "line"), tip = document.createElement("div"), vb = svg.viewBox.baseVal;
  for (const [k, v] of Object.entries({y1: 24, y2: vb.height - 34, stroke: "var(--ink)", "stroke-width": 1, visibility: "hidden"})) line.setAttribute(k, v);
  svg.append(line);
  tip.className = "readout"; tip.hidden = true;
  svg.parentElement.classList.add("has-readout");
  svg.after(tip);
  const off = () => { tip.hidden = true; line.setAttribute("visibility", "hidden"); };
  svg.addEventListener("pointermove", e => {
    const box = svg.getBoundingClientRect(), x = (e.clientX - box.left) * vb.width / box.width;
    let i = 0;
    xs.forEach((v, k) => { if (Math.abs(a.X(v) - x) < Math.abs(a.X(xs[i]) - x)) i = k; });
    const X = a.X(xs[i]);
    line.setAttribute("x1", X); line.setAttribute("x2", X); line.setAttribute("visibility", "visible");
    tip.innerHTML = `<b>${when(i)}</b>${series.map(q => `<span><i style="background:${q.c}"></i>${esc(q.t)} ${fmt(q.v[i], 1)} ${unit}</span>`).join("")}`;
    tip.hidden = false;
    tip.style.top = box.top - svg.parentElement.getBoundingClientRect().top + 4 + "px";
    const w = tip.offsetWidth, px = X * box.width / vb.width;
    tip.style.left = Math.max(0, Math.min(box.width - w, px < box.width / 2 ? px + 12 : px - w - 12)) + "px";
  });
  svg.addEventListener("pointerleave", off);
}
const curve = (a, xs, v, c, w = 2.5, d = "") => `<path d="${path(xs, v, a.X, a.Y)}" fill="none" stroke="${c}" stroke-width="${w}" ${d}/>`;
const key = (c, t) => `<span><i style="background:${c}"></i>${t}</span>`;
const hrs = h => h < 1 ? "einer Stunde" : h < 36 ? `${fmt(h)} Stunde${Math.round(h) === 1 ? "" : "n"}` : `${fmt(h / 24, 1)} Tagen`;
const list = a => a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " und " + a[a.length - 1];
TOOLS.week = {title: "Hitzewoche im Zimmer",
  run: () => ask("heat_week", {...renovated(), room: val("we-r") || null, peak: numOf("we-p") ?? 34, night: numOf("we-l") ?? 20, days: numOf("we-d") ?? 5,
    shading: val("we-f"), night_ventilation: numOf("we-n") ?? 2}),
  draw(r) {
    const i = r.rooms.indexOf(r.room), by = Object.fromEntries(r.cases.map(c => [c.key, c])), base = by.base, all = by.all;
    const gain = r.cases.filter(c => !["base", "all"].includes(c.key)).map(c => ({...c, d: base.max[i] - c.max[i]})).sort((x, y) => y.d - x.d), top = gain[0];
    const W = 640, Hh = 290, xs = r.theta_e.map((_, k) => k / 24), vs = [...r.theta_e, ...base.theta, ...all.theta];
    const a = axes(W, Hh, 0, xs.length / 24, Math.floor(Math.min(...vs) - 1), Math.ceil(Math.max(...vs) + 1), "Tage", "°C", 40);
    const zone = `<rect x="${a.X(r.hot[0] / 24)}" y="24" width="${a.X(r.hot[1] / 24) - a.X(r.hot[0] / 24)}" height="${Hh - 58}" fill="var(--brick)" opacity="0.08"/><text x="${a.X(r.hot[0] / 24) + 6}" y="37" font-size="12" fill="var(--mute)">heiße Tage</text>`;
    const B = r.balance.filter(b => Math.abs(b.base) >= 0.05 || Math.abs(b.all) >= 0.05), m = Math.max(...B.map(b => Math.abs(b.base)), 0.1);
    const neg = Math.max(0, ...B.map(b => -b.base)), span = m + neg || 1, zero = 100 * neg / span;
    const bar = b => `<div class="bal"><span>${esc(b.label)}</span><div style="--zero:${zero}%"><i style="left:${b.base < 0 ? zero + 100 * b.base / span : zero}%;width:${100 * Math.abs(b.base) / span}%;background:var(--${b.base < 0 ? "cold" : "brick"})"></i></div><em>${fmt(b.base, 1)} → ${fmt(b.all, 1)}</em></div>`;
    const dach = r.balance.find(b => b.key === "dach").base, sonne = r.balance.find(b => b.key === "sonne").base;
    const source = sonne > 0.05 && sonne > 2 * Math.max(dach, 0) ? `Die Hitze kommt hier vor allem durch die Fenster: ${fmt(sonne, 1)} kWh Sonne an jedem heißen Tag${r.roof ? `, durch Dach und Decke ${dach > 0.05 ? `${fmt(dach, 1)} kWh` : dach < -0.05 ? "geht über den Tag gerechnet sogar Wärme hinaus" : "so gut wie nichts"}` : ""}.`
      : dach > 0.05 ? `Durch das Dach kommen ${fmt(dach, 1)} kWh an jedem heißen Tag, durch die Fenster ${fmt(sonne, 1)} kWh. Hier zählt das Dach also mit.` : "";
    const order = [...r.rooms.keys()].sort((x, y) => base.max[y] - base.max[x]);
    out("week", `<p class="verdict"><b>${esc(r.room)}: bis ${fmt(base.max[i], 1)} °C</b>, um 23 Uhr noch ${fmt(base.bed[i], 1)} °C. ${top.d >= 0.3 ? `Am meisten hilft ${{shading: "der Sonnenschutz", night: "das Lüften in der Nacht", heavy: "mehr Masse innen", fibre: "Holzfaser im Dach"}[top.key]} (${fmt(top.d, 1)} Grad weniger)` : "Einzeln hilft hier keine Maßnahme spürbar"}, alles zusammen senkt das Maximum auf ${fmt(all.max[i], 1)} °C. ${source}</p>
      <div class="ws-res"><div><h4>${esc(r.room)}: gefühlte Temperatur</h4><svg id="we-svg" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Temperaturverlauf in der Hitzewoche">${zone}${a.g}${curve(a, xs, r.theta_e, "var(--mute)", 1.5)}${curve(a, xs, base.theta, "var(--brick)")}${curve(a, xs, all.theta, "var(--cold)")}</svg>
      <p class="legend">${key("var(--brick)", "wie es ist")}${key("var(--cold)", "alles zusammen")}${key("var(--mute)", "außen")}</p>
      <h4>Höchster Wert: Was hilft wie viel?</h4>${gain.map(c => `<div class="bar"><span>${esc(c.label)}</span><i style="width:${100 * Math.max(c.d, 0) / Math.max(base.max[i] - all.max[i], 0.1)}%"></i><em>−${fmt(Math.max(c.d, 0), 1)} Grad</em></div>`).join("")}<div class="bar"><span>${esc(all.label)}</span><i class="v" style="width:100%"></i><em>−${fmt(base.max[i] - all.max[i], 1)} Grad</em></div></div>
      <div><h4>${esc(r.room)}: Wärme je heißem Tag, kWh</h4><div class="bal head"><span>hinein (+) und hinaus (−)</span><b></b><em>wie es ist → alles</em></div>${B.map(bar).join("")}
      <p class="note">Was übrig bleibt, speichern Luft und Innenbauteile: Der Raum wird von Tag zu Tag wärmer.</p></div></div>
      <h4>Alle Zimmer: höchster Wert in °C, letzte Spalten um 23 Uhr</h4><div class="tbl"><table class="var plain"><thead><tr><th>Raum</th>${r.cases.map(c => `<th>${esc(c.label)}</th>`).join("")}<th>23 Uhr, wie es ist</th><th>23 Uhr, alles</th></tr></thead><tbody>
      ${order.map(k => `<tr${k === i ? ' class="sel"' : ""}><td>${esc(r.rooms[k])}</td>${r.cases.map(c => `<td>${fmt(c.max[k], 1)}</td>`).join("")}<td>${fmt(base.bed[k], 1)}</td><td>${fmt(all.bed[k], 1)}</td></tr>`).join("")}</tbody></table></div>
      <p class="note">Drei gewöhnliche Wochen mit 13 bis 24 °C, dann ${r.days === 1 ? "ein klarer Tag" : `${r.days} klare Tage`} mit ${fmt(r.night)} bis ${fmt(r.peak)} °C, Mitte Juli, ohne Kühlung und ohne Schatten durch Bäume oder Nachbarhäuser. Fenster offen von 23 bis 6 Uhr, solange es draußen kühler ist. Der Sonnenschutz schließt ab 200 W/m². 3 cm Lehm auf 2,5 m² Wand und Decke je m² Boden.${by.fibre ? " Holzfaser ersetzt die Dämmung im Dach bei gleicher Dicke und gleichem Dämmwert, der Unterschied kommt also nur vom Speichern." : " Holzfaser im Dach fehlt im Vergleich, weil die Datei dort keine Dämmschicht nennt."} Bauteile, von denen nur der U-Wert bekannt ist, speichern hier keine Wärme.</p>`);
    readout($("we-svg"), a, xs, [{t: "wie es ist", v: base.theta, c: "var(--brick)"}, {t: "alles", v: all.theta, c: "var(--cold)"}, {t: "außen", v: r.theta_e, c: "var(--mute)"}], k => `Tag ${Math.floor(k / 24) + 1}, ${k % 24} Uhr`, "°C");
  }};
TOOLS.cold = {title: "Auskühlen und Aufheizen",
  run: () => ask("cooling_down", {...climate(), ...renovated(), theta_e: numOf("co-t") ?? -5, setback: numOf("co-k") ?? 4, start: numOf("co-a") ?? 22, end: numOf("co-b") ?? 6}),
  draw(r) {
    const o = r.outage, n = r.night, y = r.year, W = 640, Hh = 280, xs = o.mean.map((_, k) => k / 24), T0 = o.mean[0];
    const a = axes(W, Hh, 0, xs[xs.length - 1], Math.floor(Math.min(0, ...o.coldest) - 1), Math.ceil(Math.max(...o.warmest, ...o.mean) + 1), "Tage nach dem Ausfall", "°C", 40);
    const limit = `<line x1="${a.X(0)}" x2="${a.X(xs[xs.length - 1])}" y1="${a.Y(16)}" y2="${a.Y(16)}" stroke="var(--ink)" stroke-dasharray="6 4"/><text x="${a.X(xs[xs.length - 1])}" y="${a.Y(16) - 5}" text-anchor="end" font-size="12" fill="var(--ink)">16 °C</text>`;
    const frost = o.after.filter(q => q.h72 < 3).map(q => q.name), cold = o.after.find(q => q.name === o.room_cold);
    const hx = n.hour.flatMap(h => [h, h + 1]), step = v => v.flatMap(q => [q, q]), pmax = 1.1 * Math.max(...n.power, n.power0);
    const c = axes(W, Hh, 12, 36, 0, pmax, "Uhrzeit", "kW", 40);
    c.g = c.g.replace(/<text x="[^"]*" y="[^"]*" text-anchor="middle"[^>]*>[^<]*<\/text>/g, "") + [12, 16, 20, 24, 28, 32, 36].map(h => `<text x="${c.X(h)}" y="${Hh - 18}" text-anchor="middle" font-size="12" fill="var(--mute)">${h % 24}</text>`).join("");
    const sQ = 100 * (1 - y.Q / y.Q0), sW = 100 * (1 - y.W / y.W0), ex = r.reheat.map(q => q.extra), em = Math.max(...ex.filter(v => v !== null), 0.1), two = r.reheat.find(q => q.hours === 2), K = fmt(r.setback, r.setback % 1 ? 1 : 0);
    const save = (t, s0, s, p) => `<tr><td>${t}</td><td>${kwh(s0)}</td><td>${kwh(s)}</td><td>${p >= 0 ? "−" : "+"}${fmt(Math.abs(p), 1)} %</td></tr>`;
    out("cold", `<p class="verdict">${o.hours16 === null ? `Ohne Heizung bleibt das Haus bei ${fmt(r.theta_e)} °C draußen zehn Tage über 16 °C.` : `Ohne Heizung fühlt es sich bei ${fmt(r.theta_e)} °C draußen <b>nach rund ${hrs(o.hours16)}</b> nur noch wie 16 °C an${o.hours12 === null ? "" : `, nach ${hrs(o.hours12)} wie 12 °C`}.`} ${frost.length ? `Nach drei Tagen droht Frost${frost.length === o.after.length ? " im ganzen Haus" : `: ${esc(list(frost))}`}. Dort zuerst das Wasser ablassen.` : `Auch der kälteste Raum (${esc(o.room_cold)}) hat nach drei Tagen noch ${fmt(cold.h72)} °C.`}
      Nachts ${K} K abzusenken spart im Jahr ${fmt(sQ)} % Wärme, mit einer Wärmepumpe ${sW > 0.5 ? `aber nur ${fmt(sW)} % Strom` : "aber keinen Strom"}, weil sie morgens heißeres Wasser machen muss. Was die Regelung Ihrer Heizkreise wirklich kann, rechnet <a href="#t-night">Nachtabsenkung je Heizkreis</a>.</p>
      <div class="ws-res"><div><h4>Heizung fällt aus: gefühlte Temperatur</h4><svg id="co-out" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Auskühlen nach einem Heizungsausfall">${a.g}${limit}${curve(a, xs, o.warmest, "#d99a3d", 2)}${curve(a, xs, o.coldest, "var(--cold)", 2)}${curve(a, xs, o.mean, "var(--brick)", 3)}</svg>
      <p class="legend">${key("#d99a3d", esc(o.room_warm))}${key("var(--brick)", "Mittel des Hauses")}${key("var(--cold)", esc(o.room_cold))}</p>
      <p class="note">Zeitkonstante rund ${fmt(o.tau)} Stunden. Je größer sie ist, desto träger kühlt das Haus aus. Die Wärme von Personen und Geräten läuft weiter.</p></div>
      <div><h4>Nachtabsenkung bei ${fmt(r.theta_e)} °C: Heizleistung</h4><svg id="co-night" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Heizleistung mit und ohne Nachtabsenkung">${c.g}${curve(c, [12, 36], [n.power0, n.power0], "var(--mute)", 2)}${curve(c, hx, step(n.power), "var(--brick)")}</svg>
      <p class="legend">${key("var(--brick)", `${K} K Absenkung von ${r.start} bis ${r.end} Uhr`)}${key("var(--mute)", "ohne Absenkung")}</p>
      <p class="note">Die Raumluft fällt im Mittel auf ${fmt(n.lowest, 1)} °C. An diesem Tag spart das ${fmt(100 * n.saving, 1)} % Wärme. Die Spitze am Morgen gilt für eine Heizung, die in einer Stunde beliebig viel leisten kann.</p></div></div>
      <div class="ws-res"><div><h4>Zusätzliche Leistung, damit es morgens wieder warm ist</h4>${r.reheat.map(q => `<div class="bar"><span>nach ${q.hours} ${q.hours === 1 ? "Stunde" : "Stunden"}</span><i style="width:${q.extra === null ? 100 : 100 * q.extra / em}%"></i><em>${q.extra === null ? "zu viel" : `+${fmt(q.extra, 1)} kW`}</em></div>`).join("")}
      <p class="note">Zum Vergleich: Ohne Absenkung genügen bei ${fmt(r.theta_e)} °C ${fmt(n.power0, 1)} kW.${two.factor ? ` In zwei Stunden aufzuheizen braucht das ${fmt(two.factor, 1)}-Fache.` : ""}</p></div>
      <div><h4>Absenkung im ganzen Jahr</h4><div class="tbl"><table class="var plain"><thead><tr><th></th><th>ohne</th><th>mit</th><th>Unterschied</th></tr></thead><tbody>${save("Heizwärme", y.Q0, y.Q, sQ)}${save("Strom der Wärmepumpe", y.W0, y.W, sW)}<tr><td>Jahresarbeitszahl</td><td>${fmt(y.spf0, 2)}</td><td>${fmt(y.spf, 2)}</td><td></td></tr></tbody></table></div>
      <p class="note">Mit einem Gas- oder Ölkessel zählt die erste Zeile. Bei einer Wärmepumpe lohnt es sich, weniger Kelvin zu versuchen und die Zeilen zu vergleichen.</p></div></div>
      <p class="note">Im Jahr bekommt jeder Raum morgens höchstens das ${fmt(y.boost, 1)}-Fache der Leistung, die er an diesem Tag im Mittel braucht. Wärmepumpe mit ${fmt(y.hp, 1)} kW, Vorlauf am kältesten Tag ${fmt(y.theta_v)} °C, gleitend nach der Leistung jeder Stunde. „Gefühlt“ ist das Mittel aus Luft und Innenbauteilen. Bauteile, von denen nur der U-Wert bekannt ist, speichern hier keine Wärme, dann kühlt das Haus in Wirklichkeit langsamer aus.</p>`);
    readout($("co-out"), a, xs, [{t: o.room_warm, v: o.warmest, c: "#d99a3d"}, {t: "Mittel", v: o.mean, c: "var(--brick)"}, {t: o.room_cold, v: o.coldest, c: "var(--cold)"}], k => `nach ${k} Stunden`, "°C");
    readout($("co-night"), c, n.hour.map(h => h + 0.5), [{t: "mit Absenkung", v: n.power, c: "var(--brick)"}, {t: "ohne", v: n.power.map(() => n.power0), c: "var(--mute)"}], k => `${n.hour[k] % 24} bis ${(n.hour[k] + 1) % 24} Uhr`, "kW");
  }};

// ---- night setback of every heating circuit ----
const clockText = h => { const m = Math.round(60 * h) % 1440; return `${Math.floor(m / 60)}:${String(m % 60).padStart(2, "0")}`; };
const kelvin = v => fmt(v, v % 1 ? 1 : 0);
const nightName = q => q.offset === null ? "ganz aus" : `${kelvin(q.offset)} K kühler`;
const signed = v => `${v > 0 ? "" : v < 0 ? "−" : ""}${fmt(Math.abs(v))}`;
const warmBy = (r, late) => late >= 18 ? "nicht bis zum Abend" : late < 0.75 ? "gleich" : clockText(r.end + late);
// why the rooms do not bear a setback
const nightWhy = (r, q) => [q.low < r.room_min && `im Raum ${esc(q.low_room)} sinkt die Temperatur bis auf ${fmt(q.low, 1)} °C`, q.late_often > r.late_max && (q.late_often >= 18 ? "in kalten Nächten holt das Haus die Wärme bis zum Abend nicht auf" : `an kühlen Tagen ist es erst um ${clockText(r.end + q.late_often)} Uhr wieder warm`)].filter(Boolean).join(", und ");
function nightVerdict(r, c) {
  const best = c.best === null ? null : c.rows[c.best], off = c.rows[c.rows.length - 1], good = c.rows.filter(q => q.ok).reduce((a, q) => Math.max(a, q.saving), 0);
  const first = best ? `<b>${esc(c.name)}: ${best.offset === null ? "nachts ganz abschalten" : `nachts ${kelvin(best.offset)} K weniger Vorlauf`}.</b> Das spart <b>${fmt(best.saving)} € im Jahr</b> (${fmt(100 * best.share, 1)} %). Die Räume kühlen im Mittel um ${fmt(best.drop, 1)} K aus und sind ${best.late_often < 0.75 ? "gleich wieder warm" : `auch an kühlen Tagen spätestens um ${clockText(r.end + best.late_often)} Uhr wieder warm`}.`
    : `<b>${esc(c.name)}: durchheizen.</b> Absenken lohnt sich hier kaum${good >= 1 ? `, ohne Einbußen beim Wohnen sind höchstens ${fmt(good)} € im Jahr drin` : ""}.`;
  return `<li>${first}${off.ok || best === off ? "" : ` Ganz abschalten ${off.saving >= 1 ? `spart rechnerisch ${fmt(off.saving)} €, aber` : "spart nichts, und"} ${nightWhy(r, off)}.`}</li>`;
}
function nightChart(c) {
  const show = [[c.base, "var(--mute)", "ohne Absenkung"], ...[c.best ?? Math.max(c.rows.findIndex(q => !q.ok), 0), c.rows.length - 1].filter((v, i, a) => a.indexOf(v) === i).map((k, i) => [c.rows[k].night, i || c.rows[k].offset === null ? "var(--cold)" : "var(--brick)", nightName(c.rows[k])])].filter(q => q[0]);
  if (show.length < 2) return null;
  const W = 400, Hh = 260, vs = show.flatMap(q => q[0].theta), xs = c.hour.map(h => h + 1), a = axes(W, Hh, 12, 36, Math.floor(Math.min(...vs) - 0.5), Math.ceil(Math.max(...vs) + 0.5), "Uhrzeit", "°C", 40);
  a.g = a.g.replace(/<text x="[^"]*" y="[^"]*" text-anchor="middle"[^>]*>[^<]*<\/text>/g, "") + [12, 16, 20, 24, 28, 32, 36].map(h => `<text x="${a.X(h)}" y="${Hh - 18}" text-anchor="middle" font-size="12" fill="var(--mute)">${h % 24}</text>`).join("");
  return {a, xs, show, W, Hh};
}
TOOLS.night = {title: "Nachtabsenkung je Heizkreis",
  async run() {
    if (!val("ns-a") || !val("ns-b")) throw new Error("Bitte beide Uhrzeiten eintragen, zum Beispiel 22:30 und 5:30.");
    const draft = hasCircuits() ? null : await window.HL.heatingDraft(), price = window.HL.price;
    const r = await ask("night_setback", {...climate(), ...renovated(), source: val("ns-src"), start: val("ns-a"), end: val("ns-b"), offset: numOf("ns-k"), boost: numOf("ns-boost") ?? 10, cold_limit: numOf("ns-cold") ?? -5,
      theta_v: numOf("ns-tv"), cost: numOf("ns-eur") ?? 0, gas: window.HL.cents("gas") / 100, electricity: price("wp"), household_price: price("haus")}, draft?.text);
    return {...r, drafted: !!draft, own: !!draft?.own, invest: numOf("ns-eur") ?? 0};
  },
  draw(r) {
    const gas = r.source === "gas", b = r.base, span = (a, x) => { const h = Math.max(a.X(x[0]), 0); return `<rect x="${h}" y="24" width="${a.X(x[1]) - h}" height="202" fill="var(--cold)" opacity="0.08"/>`; };
    const at = h => h < 12 ? h + 24 : h, window_ = [at(r.start), at(r.end)], charts = r.circuits.map(nightChart), sum = r.together;
    const table = c => `<div class="tbl"><table class="var plain"><thead><tr><th>Vorlauf nachts</th><th>Ersparnis, €/Jahr</th><th>Anteil</th><th>${gas ? "Gas" : "Strom"}, kWh</th><th>Pumpe, kWh</th>${gas ? "" : "<th>Jahresarbeitszahl</th>"}<th>kälteste Stunde</th><th>wieder warm, meist</th><th>an kühlen Tagen</th>${r.invest ? "<th>bezahlt nach</th>" : ""}<th style="text-align:left">Urteil</th></tr></thead><tbody>
      ${c.rows.map((q, i) => `<tr${i === c.best ? ' class="sel"' : ""}><td>${nightName(q)}</td><td>${signed(q.saving)}</td><td>${fmt(Math.abs(q.share) < 0.0005 ? 0 : 100 * q.share, 1)} %</td><td>${signed(q.energy)}</td><td>${signed(q.pumps)}</td>${gas ? "" : `<td>${fmt(q.factor, 2)}</td>`}<td>${fmt(q.low, 1)} °C</td><td>${warmBy(r, q.late)}</td><td>${warmBy(r, q.late_often)}</td>${r.invest ? `<td>${q.payback === null ? "nie" : q.payback > 50 ? "über 50 Jahren" : fmt(q.payback, 1) + " Jahren"}</td>` : ""}<td style="text-align:left">${i === c.best ? badge(true, "Vorschlag") : q.ok ? (q.saving >= 1 ? "möglich" : "bringt nichts") : badge(false, q.low < r.room_min ? "zu kalt" : "zu spät warm")}</td></tr>`).join("")}</tbody></table></div>`;
    out("night", `${r.drafted ? `<p class="note">Gerechnet mit ${r.own ? "den Angaben aus dem Formular" : "vorgeschlagenen Heizkörpern, noch nicht mit Ihren"}. <a href="#hf-box">Heizkörper und Stränge eintragen</a></p>` : ""}
      <h4>Vorschlag</h4><ul class="verdict">${r.circuits.map(c => nightVerdict(r, c)).join("")}${sum ? `<li>Zusammen sparen die Vorschläge ${fmt(sum.saving)} € im Jahr (${fmt(100 * sum.share, 1)} %).</li>` : ""}</ul>
      <div class="figs">${fig(fmt(b.cost) + " €", "Heizkosten im Jahr", "ohne Absenkung, mit Pumpen")}${fig(`${clockText(r.start)} bis ${clockText(r.end)}`, "abgesenkt", `in ${r.nights} Nächten im Jahr`)}${fig(fmt(r.theta_v) + " °C", "Vorlauf am kältesten Tag")}${fig(fmt(r.tau) + " h", "Zeitkonstante des Hauses", "je größer, desto weniger bringt Absenken")}</div>
      ${r.circuits.map((c, i) => `<h4>${esc(c.name)} <small>(${fmt(c.theta_v)} °C: ${c.rooms.map(esc).join(", ")})</small></h4>${table(c)}${charts[i] ? `<div class="ws-res"><div><h4>Raumluft in einer Winternacht</h4><svg id="ns-svg-${i}" viewBox="0 0 400 260" role="img" aria-label="Raumluft über eine Winternacht, ${esc(c.name)}">${span(charts[i].a, window_)}${charts[i].a.g}${charts[i].show.map(q => curve(charts[i].a, charts[i].xs, q[0].theta, q[1])).join("")}</svg><p class="legend">${charts[i].show.map(q => key(q[1], q[2])).join("")}</p></div></div>` : ""}`).join("")}
      <p class="note">Mittel der Räume am Heizkreis über alle Nächte mit Absenkung von Dezember bis Februar. Blau hinterlegt ist die Zeit der Absenkung.</p>
      <p class="note"><b>So ist gerechnet:</b> Die anderen Heizkreise laufen weiter wie gewohnt. ${r.boost ? `Nach der Absenkung ist der Vorlauf zwei Stunden lang um bis zu ${fmt(r.boost)} K höher.` : "Der Vorlauf wird morgens nicht angehoben."} Liegt das Tagesmittel draußen unter ${fmt(r.cold_limit)} °C, wird durchgeheizt. ${gas ? "Beim Kessel zählen der Wärmeverlust des Hauses und der Rücklauf." : "Bei der Wärmepumpe zählt auch die Arbeitszahl: Nachts mit kühlerem Wasser ist sie besser, morgens mit heißerem schlechter."} „Wieder warm“ heißt: Jeder Raum am Heizkreis ist höchstens 0,5 K kühler als ohne Absenkung. Vorgeschlagen wird, was am meisten spart, alle Räume über ${fmt(r.room_min)} °C hält und sie in neun von zehn Nächten spätestens ${fmt(r.late_max)} Stunden nach dem Ende wieder warm hat.</p>
      <p class="note">Die Heizkurve ist genau so hoch angenommen, wie die Räume sie brauchen, und die Ventile sind abgeglichen. Ist Ihr Vorlauf höher, tragen Sie ihn oben ein. ${gas ? "" : "Eine zu hohe Heizkurve kostet bei der Wärmepumpe oft mehr, als die Absenkung spart. Dann zuerst die Heizkurve senken."} Thermostate, die nachts von selbst herunterregeln, sind nicht dabei.</p>`);
    charts.forEach((h, i) => h && readout($("ns-svg-" + i), h.a, h.xs, h.show.map(q => ({t: q[2], v: q[0].theta, c: q[1]})), k => `${(h.xs[k]) % 24} Uhr`, "°C"));
  }};

// ---- comfort by room and hour -----------------------------------------------------------------
// Colours of the predicted mean vote: blue too cool, grey comfortable, red too warm. The same in light and
// dark mode, like the floor plans, whose text is dark on light fills.
const VOTE = [["kalt", "#12365a", 1], ["kühl", "#2f6fa8", 1], ["etwas kühl", "#7fb0d9", 0], ["noch behaglich, eher kühl", "#c9deee", 0], ["behaglich", "#efece7", 0],
              ["noch behaglich, eher warm", "#f8d9c4", 0], ["etwas warm", "#e99b72", 0], ["warm", "#c94f2c", 1], ["heiß", "#7a1c10", 1]];
const ramp = stops => t => {          // 0..1 -> colour between the stops
  const x = Math.max(0, Math.min(1, t)) * (stops.length - 1), i = Math.min(Math.floor(x), stops.length - 2);
  return stops[i].map((v, j) => Math.round(v + (stops[i + 1][j] - v) * (x - i)));
};
const WARMTH = ramp([[253, 240, 230], [233, 155, 114], [181, 69, 43], [94, 20, 10]]), DAMP = ramp([[239, 244, 248], [127, 176, 217], [47, 111, 168], [12, 40, 68]]);
const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)), VOTE_RGB = VOTE.map(v => rgb(v[1]));
const DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31], MONTH = "Januar Februar März April Mai Juni Juli August September Oktober November Dezember".split(" ");
const monthOf = d => { let m = 0; while (d >= DAYS[m]) d -= DAYS[m++]; return [m, d + 1]; };
const whenText = k => { const [m, d] = monthOf(Math.floor(k / 24)); return `${d}. ${MONTH[m]}, ${k % 24} Uhr`; };
const int16 = t => { const b = Uint8Array.from(atob(t), c => c.charCodeAt(0)), v = new DataView(b.buffer), out = new Int16Array(b.length / 2); for (let i = 0; i < out.length; i++) out[i] = v.getInt16(2 * i, true); return out; };
const pct = x => x > 0 && x < 0.005 ? "unter 1 %" : fmt(100 * x) + " %";
let cf = null, cmTimer = null;       // the comfort map on the page: result, numbers, chosen room, hour and view
const cmStop = () => { clearInterval(cmTimer); cmTimer = null; if ($("cm-play")) $("cm-play").textContent = "Tag abspielen"; };
function comfortData(r) {
  const x = int16(r.data), n = r.hours, N = r.rooms.length, out = int16(r.outside);
  const at = (s, i, k) => x[(r.series.indexOf(s) * N + i) * n + k] / r.scale[s];
  return {n, N, pmv: (i, k) => at("pmv", i, k), air: (i, k) => at("air", i, k), radiant: (i, k) => at("radiant", i, k), rh: (i, k) => at("rh", i, k),
          op: (i, k) => (at("air", i, k) + at("radiant", i, k)) / 2, outside: k => out[k] / r.scale.air};
}
// class of a vote, 0 (cold) to 8 (hot), 4 is comfortable
const voteClass = (v, lim) => { const a = Math.abs(v), c = lim.filter(l => a > l).length; return 4 + (v < 0 ? -c : c); };
const VIEWS = {
  vote: {t: "Behaglichkeit", c: (i, k) => VOTE_RGB[voteClass(cf.d.pmv(i, k), cf.r.limits)], v: (i, k) => VOTE[voteClass(cf.d.pmv(i, k), cf.r.limits)][0].replace("noch behaglich, ", "noch gut, "),
         key: () => VOTE.map(v => key(v[1], v[0])).join("")},
  op: {t: "Gefühlte Temperatur", c: (i, k) => WARMTH((cf.d.op(i, k) - 16) / 16), v: (i, k) => fmt(cf.d.op(i, k), 1) + " °C", key: () => [16, 20, 24, 28, 32].map(t => key(`rgb(${WARMTH((t - 16) / 16)})`, t + " °C")).join("")},
  rh: {t: "Raumfeuchte", c: (i, k) => DAMP((cf.d.rh(i, k) - 0.2) / 0.6), v: (i, k) => fmt(100 * cf.d.rh(i, k)) + " %", key: () => [20, 35, 50, 65, 80].map(t => key(`rgb(${DAMP((t - 20) / 60)})`, t + " %")).join("")},
};
// a year as a picture: a column per day, a row per hour, midnight at the bottom
function carpet(i) {
  const c = document.createElement("canvas"), D = cf.d.n / 24;
  c.width = D; c.height = 24;
  const g = c.getContext("2d"), im = g.createImageData(D, 24), col = VIEWS[cf.view].c;
  for (let d = 0; d < D; d++) for (let h = 0; h < 24; h++) {
    const q = col(i, 24 * d + h), o = 4 * ((23 - h) * D + d);
    im.data[o] = q[0]; im.data[o + 1] = q[1]; im.data[o + 2] = q[2]; im.data[o + 3] = 255;
  }
  g.putImageData(im, 0, 0);
  return c.toDataURL();
}
function comfortText(r) {
  const h = r.house, d = comfortData(r), top = q => r.rooms.reduce((a, b) => b.share[q] > a.share[q] ? b : a), hot = top("warm"), cold = top("cold");
  const months = test => { const i = r.rooms.indexOf(test.room), s = Array(12).fill(0); for (let k = 0; k < d.n; k++) if (test.f(d.pmv(i, k))) s[monthOf(Math.floor(k / 24))[0]]++; const a = s.reduce((x, y) => x + y, 0), m = s.indexOf(Math.max(...s)); return a ? `, vor allem im ${MONTH[m]}` : ""; };
  const lim = r.limits[1], t = [`Über das Jahr und alle Räume ist es in ${pct(h.good)} der Stunden behaglich, in ${pct(h.fair)} noch behaglich, ${h.cold ? `in ${pct(h.cold)}` : "nie"} zu kühl und ${h.warm ? `in ${pct(h.warm)}` : "nie"} zu warm.`];
  t.push(hot.share.warm > 0 ? `Am häufigsten zu warm: ${esc(hot.name)} (${pct(hot.share.warm)}${months({room: hot, f: v => v > lim})}).` : "");
  if (cold.share.cold > 0) t.push(`Am häufigsten zu kühl: ${esc(cold.name)} (${pct(cold.share.cold)}${months({room: cold, f: v => v < -lim})}).`);
  // January, in the room that feels coldest: how much colder than the air the surfaces are
  const jan = r.rooms.map((_, i) => { let a = 0, s = 0; for (let k = 0; k < 744; k++) { a += d.air(i, k); s += d.radiant(i, k); } return [a / 744, s / 744]; });
  const w = jan.reduce((a, q, i) => q[0] + q[1] < jan[a][0] + jan[a][1] ? i : a, 0);
  if (jan[w][0] - jan[w][1] > 1) t.push(`Im Winter ziehen kalte Flächen das Gefühl nach unten, am stärksten im Raum ${esc(r.rooms[w].name)}: Im Januar ist die Luft ${fmt(jan[w][0], 1)} °C warm, Wände, Fenster und Decken sind es im Mittel nur ${fmt(jan[w][1], 1)} °C.`);
  // the warm floor radiates: without it the surfaces would be cooler
  const floors = r.rooms.filter(q => q.heating.floor > 0 && q.heating.rise >= 0.1), warm = floors.reduce((a, q) => !a || q.heating.rise > a.heating.rise ? q : a, null);
  if (warm) t.push(`Die warmen Flächen helfen: Im Raum ${esc(warm.name)} heben die Heizflächen die mittlere Strahlungstemperatur bei Frost um rund ${fmt(warm.heating.rise, 1)} K.${r.floor_loss >= 10 ? ` Dafür gehen im Jahr etwa ${fmt(10 * Math.round(r.floor_loss / 10))} kWh zusätzlich hinter den Rohren verloren, in Keller, Erdreich oder nach draußen.` : ""}`);
  return t.filter(Boolean).join(" ");
}
function airingText(r) {
  const f = F_C.find(([k]) => k === r.shading);
  return `Jeder Raum tauscht ${fmt(r.air_change, 2)}-mal je Stunde seine Luft mit draußen, Tag und Nacht, im Sommer wie im Winter. Das steht für Fugen und normales Fensterlüften zusammen. ${r.night_ventilation ? `Dazu sind von 23 bis 6 Uhr die Fenster offen (${fmt(r.night_ventilation, 1)}-mal je Stunde), wo es über 23 °C warm und draußen kühler ist.` : "Zusätzlich geöffnet werden die Fenster nie, auch nicht in heißen Nächten. Wer im Sommer lüftet, hat es also kühler als hier gezeigt."}
    Einzelnes Stoßlüften, Luft von Raum zu Raum und Abluft in Bad und Küche fehlen. ${r.moisture ? `Die Feuchte kommt von ${fmt(r.persons)} ${r.persons === 1 ? "Person" : "Personen"} (${fmt(r.moisture, 1)} kg Wasser am Tag, nach Fläche verteilt).` : "Bewohner geben hier keine Feuchte ab."} ${f ? `Sonnenschutz: ${f[1].replace(/ \(.*/, "")}, zu ab 200 W/m² auf dem Fenster.` : "Sonnenschutz: keiner."}`;
}
const MAP = {W: 640, H: 268, L: 34, R: 8, T: 22, B: 26};
function drawCarpets() {
  const r = cf.r, {W, H, L, R, T, B} = MAP, w = W - L - R, h = H - T - B;
  cf.img = r.rooms.map((_, i) => carpet(i));
  $("cm-key").innerHTML = VIEWS[cf.view].key();
  $("cm-strips").innerHTML = `<div class="cm-grid head"><span>Raum</span><div class="cm-mon">${MON.map(m => `<span>${m}</span>`).join("")}</div><em>zu kühl · zu warm</em></div>`
    + r.rooms.map((q, i) => `<div class="cm-grid"><span data-name="${i}">${esc(q.name)}</span><div class="cm-strip" data-strip="${i}"><img src="${cf.img[i]}" alt="${esc(q.name)}: ${VIEWS[cf.view].t} über das Jahr"><i></i></div><em>${pct(q.share.cold)} · ${pct(q.share.warm)}</em></div>`).join("");
  let g = "", d = 0;
  DAYS.forEach((n, m) => { const x = L + w * d / 365; g += `<text x="${x + w * n / 730}" y="${H - 8}" text-anchor="middle" font-size="12" fill="var(--mute)">${MON[m]}</text>${m ? `<path d="M${x} ${T + h}v5" stroke="var(--mute)"/>` : ""}`; d += n; });
  for (const t of [0, 6, 12, 18, 24]) g += `<text x="${L - 6}" y="${T + h * (1 - t / 24) + 4}" text-anchor="end" font-size="12" fill="var(--mute)">${t}</text>`;
  $("cm-map").innerHTML = `<image id="cm-img" x="${L}" y="${T}" width="${w}" height="${h}" preserveAspectRatio="none" style="image-rendering:pixelated"/>${g}<text x="4" y="12" font-size="12" fill="var(--mute)">Uhr</text><path id="cm-cross" fill="none" stroke="#1d1a17" stroke-width="1.5"/><circle id="cm-dot" r="5" fill="none" stroke="#1d1a17" stroke-width="2.5"/>`;
  drawMoment();
}
function drawMoment() {
  const {r, d, k, room, view} = cf, V = VIEWS[view], {W, H, L, R, T, B} = MAP, w = W - L - R, h = H - T - B, day = Math.floor(k / 24), hr = k % 24;
  $("cm-day").value = day; $("cm-hour").value = hr; $("cm-room").value = room;
  $("cm-day-o").textContent = whenText(k).split(",")[0]; $("cm-hour-o").textContent = hr + " Uhr";
  $("cm-day").setAttribute("aria-valuetext", $("cm-day-o").textContent); $("cm-hour").setAttribute("aria-valuetext", $("cm-hour-o").textContent);
  $("cm-when").textContent = `${whenText(k)}, draußen ${fmt(d.outside(k), 1)} °C`;
  const index = name => r.rooms.findIndex(q => q.name === name);
  $("cm-plans").innerHTML = cf.floors.map(f => `<div><h3>${floorTitle(f.name)}</h3>${floorSvg(f, q => {
    const i = index(q.name);
    if (i < 0) return {fill: "#dddddd", ink: "#1d1a17", title: q.name + ": unbeheizt, nicht bewertet", short: "", lines: [[12, 400, "unbeheizt"]]};
    const c = V.c(i, k), dark = 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2] < 140, main = V.v(i, k), op = fmt(d.op(i, k), 1) + " °C";
    return {fill: `rgb(${c})`, ink: dark ? "#fff" : "#1d1a17", title: `${q.name}: ${main}, gefühlt ${op}`, short: view === "rh" ? main : fmt(d.op(i, k), 1) + "°", mark: i === room,
            lines: view === "vote" ? [[14, 800, op]] : [[14, 800, main]]};
  }, `Grundriss ${f.name}: ${V.t}`)}</div>`).join("");
  for (const el of $("cm-strips").querySelectorAll("[data-strip]")) el.querySelector("i").style.left = 100 * (day + 0.5) / 365 + "%";
  for (const el of $("cm-strips").querySelectorAll("[data-name]")) el.classList.toggle("on", +el.dataset.name === room);
  $("cm-img").setAttribute("href", cf.img[room]);
  const x = L + w * (day + 0.5) / 365, y = T + h * (1 - (hr + 0.5) / 24);
  $("cm-cross").setAttribute("d", `M${x} ${T}V${y - 6}M${x} ${y + 6}V${T + h}`);
  $("cm-dot").setAttribute("cx", x); $("cm-dot").setAttribute("cy", y);
  $("cm-title").textContent = `${r.rooms[room].name}: jede Stunde des Jahres`;
  const p = d.pmv(room, k), ppd = 100 - 95 * Math.exp(-0.03353 * p ** 4 - 0.2179 * p ** 2), a = d.air(room, k), s = d.radiant(room, k);
  $("cm-now").innerHTML = `<b>${esc(r.rooms[room].name)}, ${whenText(k)}: ${VOTE[voteClass(p, r.limits)][0]}.</b> Luft ${fmt(a, 1)} °C, Flächen ringsum ${fmt(s, 1)} °C, das fühlt sich an wie ${fmt((a + s) / 2, 1)} °C. Feuchte ${fmt(100 * d.rh(room, k))} %. Nach der Norm wären etwa ${fmt(ppd)} von 100 Menschen unzufrieden${p === 0 ? ", weniger geht nicht" : Math.abs(p) > r.limits[0] ? p < 0 ? ", auch im Pullover" : ", auch im T-Shirt" : ""}.`;
}
// the hour in which some room is furthest from comfort, on the cold (-1) or the warm side (1)
function extreme(sign) {
  let best = [-Infinity, 0, 0];
  for (let i = 0; i < cf.d.N; i++) for (let k = 0; k < cf.d.n; k++) { const v = sign * (cf.d.op(i, k) - 22) + 100 * sign * cf.d.pmv(i, k); if (v > best[0]) best = [v, i, k]; }
  [, cf.room, cf.k] = best;
}
TOOLS.comfort = {title: "Behaglichkeit",
  run: () => ask("comfort_year", {...climate(), ...renovated(), air_change: numOf("cm-n"), night_ventilation: numOf("cm-v") ?? 0, shading: val("cm-f") || null, persons: numOf("cm-p") ?? 3}),
  draw(r) {
    cmStop();
    cf = {r, d: comfortData(r), floors: planFloors(window.HL.house()), view: cf ? cf.view : "vote", room: 0, k: 0};
    extreme(r.house.warm >= r.house.cold ? 1 : -1);
    const range = (id, label, max) => `<label for="${id}">${label}: <span id="${id}-o"></span><input type="range" id="${id}" min="0" max="${max}" step="1"></label>`;
    out("comfort", `<p class="verdict">${comfortText(r)}</p>
      <div class="ws-btns cm-ctl"><label for="cm-view">Zeigen<select id="cm-view">${Object.entries(VIEWS).map(([k, v]) => `<option value="${k}"${k === cf.view ? " selected" : ""}>${v.t}</option>`).join("")}</select></label>
      <label for="cm-room">Raum<select id="cm-room">${r.rooms.map((q, i) => `<option value="${i}">${esc(q.name)}</option>`).join("")}</select></label>
      ${range("cm-day", "Tag", 364)}${range("cm-hour", "Uhrzeit", 23)}</div>
      <div class="ws-btns"><button type="button" id="cm-play">Tag abspielen</button><button type="button" id="cm-cold">Kühlster Moment</button><button type="button" id="cm-warm">Wärmster Moment</button></div>
      <p class="legend" id="cm-key"></p>
      ${cf.floors.length ? `<h4>Wo: das Haus am <span id="cm-when"></span></h4><div class="plans" id="cm-plans"></div>` : `<h4>Zeitpunkt: <span id="cm-when"></span></h4><div id="cm-plans"></div>`}
      <div class="ws-res"><div><h4 id="cm-title"></h4><svg id="cm-map" viewBox="0 0 ${MAP.W} ${MAP.H}" role="img" aria-label="Ein Jahr in einem Raum: Tage von links nach rechts, Uhrzeit von unten nach oben"></svg></div>
      <div><h4>Zu diesem Zeitpunkt</h4><p class="verdict cm-now" id="cm-now"></p>
      <h4>So ist das Lüften angenommen</h4><p class="note" style="margin-top:0">${airingText(r)}</p></div></div>
      <h4>Wann: alle Räume, Januar bis Dezember, unten Mitternacht, oben 23 Uhr</h4><div id="cm-strips"></div>
      <p class="note">Stundensimulation mit einem synthetischen Klimajahr, Uhrzeit ohne Sommerzeit, Heizung ohne Nachtabsenkung. Die Strahlung von Heizkörpern und Fußbodenheizung zählt mit${r.emitters ? "" : " (die Datei nennt keine, angenommen sind Plattenheizkörper Typ 22)"}. Bewertet nach DIN EN ISO 7730 (PMV) für jemanden, der mitten im Raum still sitzt und sich zwischen T-Shirt (0,5 clo) und Pullover (1,0 clo) passend anzieht. Behaglich heißt höchstens 10 % Unzufriedene, noch behaglich höchstens 15 %. Direkt am Fenster kann es kühler sein und ziehen, unter der Bettdecke gilt die Bewertung nicht. „Gefühlt“ ist das Mittel aus Luft und Flächen. Die Feuchte folgt hier aus Luftwechsel und Bewohnern, im Abschnitt „Das Jahr in Stunden“ aus einer Feuchteklasse, deshalb weichen beide voneinander ab. Bauteile, von denen nur der U-Wert bekannt ist, speichern keine Wärme.</p>`);
    drawCarpets();
    const set = (k, room = cf.room) => { cmStop(); cf.k = k; cf.room = room; drawMoment(); };
    $("cm-view").addEventListener("change", e => { cf.view = e.target.value; drawCarpets(); });
    $("cm-room").addEventListener("change", e => { cf.room = +e.target.value; drawMoment(); });
    $("cm-day").addEventListener("input", e => set(24 * e.target.valueAsNumber + cf.k % 24));
    $("cm-hour").addEventListener("input", e => set(24 * Math.floor(cf.k / 24) + e.target.valueAsNumber));
    for (const [id, sign] of [["cm-cold", -1], ["cm-warm", 1]]) $(id).addEventListener("click", () => { cmStop(); extreme(sign); drawMoment(); });
    $("cm-play").addEventListener("click", () => {
      if (cmTimer) { cmStop(); return; }
      const day = 24 * Math.floor(cf.k / 24);
      cf.k = day; drawMoment();
      $("cm-play").textContent = "Anhalten";
      cmTimer = setInterval(() => { if (!$("cm-play") || cf.k >= day + 23) { cmStop(); return; } cf.k++; drawMoment(); }, 400);
    });
    const hourAt = (e, box, x0, x1, y0, y1) => {
      const u = (e.clientX - box.left) / box.width, v = (e.clientY - box.top) / box.height, lim = (q, n) => Math.max(0, Math.min(n - 1, Math.floor(q * n)));
      return 24 * lim((u - x0) / (x1 - x0), 365) + lim(1 - (v - y0) / (y1 - y0), 24);
    };
    $("cm-map").addEventListener("click", e => set(hourAt(e, $("cm-map").getBoundingClientRect(), MAP.L / MAP.W, 1 - MAP.R / MAP.W, MAP.T / MAP.H, 1 - MAP.B / MAP.H)));
    $("cm-strips").addEventListener("click", e => { const s = e.target.closest("[data-strip]"); if (s) set(hourAt(e, s.getBoundingClientRect(), 0, 1, 0, 1), +s.dataset.strip); });
    $("cm-plans").addEventListener("click", e => { const p = e.target.closest("[data-room]"), i = p ? r.rooms.findIndex(q => q.name === p.dataset.room) : -1; if (i >= 0) set(cf.k, i); });
    // the value under the pointer, without choosing it
    const tip = document.createElement("div");
    tip.className = "readout"; tip.hidden = true;
    $("cm-map").parentElement.classList.add("has-readout");
    $("cm-map").after(tip);
    $("cm-map").addEventListener("pointermove", e => {
      const box = $("cm-map").getBoundingClientRect(), k = hourAt(e, box, MAP.L / MAP.W, 1 - MAP.R / MAP.W, MAP.T / MAP.H, 1 - MAP.B / MAP.H), x = e.clientX - box.left;
      tip.innerHTML = `<b>${whenText(k)}</b><span><i style="background:rgb(${VIEWS[cf.view].c(cf.room, k)})"></i>${VIEWS[cf.view].v(cf.room, k)}</span><span>gefühlt ${fmt(cf.d.op(cf.room, k), 1)} °C, draußen ${fmt(cf.d.outside(k), 1)} °C</span>`;
      tip.hidden = false;
      tip.style.top = box.top - $("cm-map").parentElement.getBoundingClientRect().top + 26 + "px";
      tip.style.left = Math.max(0, Math.min(box.width - tip.offsetWidth, x < box.width / 2 ? x + 14 : x - tip.offsetWidth - 14)) + "px";
    });
    $("cm-map").addEventListener("pointerleave", () => { tip.hidden = true; });
  }};

// time shift and damping in the assembly workshop; before: the same component as it is in the house
window.HL.drawDynamic = (r, before) => {
  const d = r && r.dynamic, box = $("ws-dyn");
  box.hidden = !d;
  if (!d) { box.innerHTML = ""; return; }
  const W = 520, Hh = 260, q = d.day, was = (k, f, u) => before && Math.abs(before[k] - d[k]) > 0.005 * Math.abs(d[k]) ? `Bestand ${f(before[k])}${u}` : "", hot = Math.max(...q.outside);
  const a = axes(W, Hh, 0, 24, 10, hot + 5, "Uhrzeit", "°C", 40), one = v => fmt(v, 1), f = Math.max(q.heat, 1);
  const roof = hot > 50, clock = h => `${Math.floor(h)}:${String(Math.floor(h % 1 * 60 / 30) * 30).padStart(2, "0")} Uhr`;
  box.innerHTML = `<h3>Im Sommer: Phasenverschiebung und Dämpfung</h3><div class="figs">${fig(one(d.shift) + " h", "Phasenverschiebung", was("shift", one, " h"))}${fig(fmt(100 * d.tav, 1) + " %", "der Schwankung außen kommt innen an", was("tav", v => fmt(100 * v, 1), " %"))}${fig(fmt(d.kappa_i) + " kJ/m²K", "Speicher zum Raum hin", was("kappa_i", v => fmt(v), ""))}</div>
    <div class="ws-res"><div><h4>Heißer Tag: Oberfläche außen und innen</h4><svg id="ws-day" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Oberflächentemperatur außen und innen an einem heißen Tag">${a.g}${curve(a, q.hour, q.outside, "var(--brick)")}${curve(a, q.hour, q.inside, "var(--cold)")}</svg>
    <p class="legend">${key("var(--brick)", roof ? "Dachfläche außen" : "Oberfläche außen")}${key("var(--cold)", "Oberfläche innen")}</p></div>
    <div>${d.compare.length ? `<h4>Derselbe Aufbau mit anderer Dämmung, gleiche Dicke</h4><div class="tbl"><table class="var plain"><thead><tr><th>Dämmung</th><th>U-Wert</th><th>Verschiebung</th><th>kommt an</th><th>Spitze, W/m²</th></tr></thead><tbody>${d.compare.map(c => `<tr><td>${esc(c.name)}</td><td>${fmt(c.U, 2)}</td><td>${one(c.shift)} h</td><td>${fmt(100 * c.tav, 1)} %</td><td>${one(c.peak)}</td></tr>`).join("")}</tbody></table></div>` : ""}
    <p class="note">${q.heat > 0 ? `An so einem Tag kommen durch 1 m² dieses Bauteils ${fmt(q.heat)} Wh in den Raum, am meisten gegen ${clock(q.peak_hour)} (${one(q.peak)} W/m²). Durch 1 m² Westfenster ohne Sonnenschutz sind es rund ${fmt(d.window, 0)} Wh, etwa ${fmt(d.window / f)}-mal so viel.` : ""} Die Phasenverschiebung sagt, wann die Hitze ankommt, nicht wie viel. Die Tagesmenge hängt nur am U-Wert. Was das im Zimmer ausmacht, zeigt das Werkzeug <button type="button" class="mini" id="ws-week">Hitzewoche im Zimmer</button></p></div></div>
    <p class="note">DIN EN ISO 13786, Tagesgang. Annahme: Außenfläche ${fmt(Math.min(...q.outside))} bis ${fmt(hot)} °C, Raum ${fmt(q.theta_i)} °C. Balken und Dämmung daneben zählen nach ihrer Fläche. Eine Lüftungsebene mit Eindeckung davor macht den Tag milder als hier.</p>`;
  readout($("ws-day"), a, q.hour, [{t: "außen", v: q.outside, c: "var(--brick)"}, {t: "innen", v: q.inside, c: "var(--cold)"}], k => clock(q.hour[k] % 24), "°C");
  $("ws-week").addEventListener("click", () => go("week"));
};

// ---- interior insulation over the years ------------------------------------------------------------
const WAY = {N: "Norden", NE: "Nordosten", E: "Osten", SE: "Südosten", S: "Süden", SW: "Südwesten", W: "Westen", NW: "Nordwesten"};
// relative humidity through the wall: layers to scale, range of the last year, the highest values as a line
function humidityProfile(p, lim) {
  const W = 640, Hh = 300, D = p.layers.reduce((s, l) => s + l.d, 0), a = axes(W, Hh, 0, 100 * D, 0, 100, "cm von innen", "%", 40), up = p.hi.map(v => 100 * v), lo = p.lo.map(v => 100 * v), xs = p.x.map(v => 100 * v);
  let x = 0, bands = "", tags = "";
  for (const l of p.layers) {
    const X = a.X(100 * x), w = a.X(100 * (x + l.d)) - X, name = l.name.split(" (")[0];
    bands += `<rect x="${X}" y="${a.Y(100)}" width="${w}" height="${a.Y(0) - a.Y(100)}" fill="${l.colour}" fill-opacity="0.35" stroke="var(--mute)" stroke-width="0.7"><title>${esc(l.name)}, ${fmt(1000 * l.d)} mm</title></rect>`;
    if (w > 34) tags += `<text x="${X + w / 2}" y="${a.Y(6)}" text-anchor="${w > 8 * name.length ? "middle" : "start"}" ${w > 8 * name.length ? "" : `transform="rotate(-90 ${X + w / 2} ${a.Y(6)})"`} font-size="13" font-weight="600" fill="var(--ink)">${esc(name)}</text>`;
    x += l.d;
  }
  const area = path(xs, up, a.X, a.Y) + "L" + path([...xs].reverse(), [...lo].reverse(), a.X, a.Y).slice(1) + "Z";
  const n = p.layers.filter(l => l.new).reduce((s, l) => s + l.d, 0), cut = a.X(100 * n);
  return `<svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Relative Feuchte in der Wand im letzten Jahr, innen links">${bands}${a.g}<path d="${area}" fill="var(--cold)" fill-opacity="0.3"/>${curve(a, xs, up, "var(--cold)", 3)}
    <line x1="${a.X(0)}" x2="${a.X(100 * D)}" y1="${a.Y(100 * lim)}" y2="${a.Y(100 * lim)}" stroke="var(--ink)" stroke-dasharray="6 4"/><line x1="${cut}" x2="${cut}" y1="${a.Y(100)}" y2="${a.Y(0)}" stroke="var(--brick)" stroke-width="3"/>${tags}</svg>`;
}
TOOLS.inner = {title: "Innendämmung über Jahre",
  async run() {
    const years = numOf("in-y") ?? 5, p = {wall: val("in-w") || null, system: val("in-s"), thickness: (numOf("in-d") ?? 6) / 100, facade: val("in-f") || null, orientation: val("in-o") || null,
      exposure: val("in-e"), rain: numOf("in-r") ?? 790, load: val("in-l"), ...climate(), ...renovated()};
    if (!(years >= 2 && years <= 20)) throw new Error("Bitte 2 bis 20 Jahre wählen.");
    const mine = token, step = async (kind, year, t) => {
      pyStatus(t);
      const r = await ask("interior_year", {run: p, case: kind, year});
      if (mine !== token) throw new Error("");          // an input changed: the result would be dropped anyway
      return r;
    };
    // the wall as it is until a year repeats itself, then both cases with insulation; computed years are kept
    let r = {settled: false};
    for (let n = 1; !r.settled; n++) r = await step("heute", n, `Wand ohne Dämmung, Jahr ${n}: Wie feucht ist sie heute? …`);
    for (let n = 1; n <= years; n++) for (const [i, k] of ["innen", "trocken"].entries())
      if (r.years[k] < n) r = await step(k, n, `Mit Innendämmung: Rechnung ${2 * (n - 1) + i + 1} von ${2 * years} …`);
    return ask("interior", {run: p});
  },
  draw(r) {
    const c = r.cases, q = c.innen, dry = c.trocken, N = r.years, pc = v => fmt(100 * v), W = 640, Hh = 280, xs = q.phi.map((_, i) => (7 * i + 3.5) / 365), x0 = c.heute.phi.map((_, i) => (7 * i + 3.5) / 365 - 1);
    const col = {heute: "var(--mute)", innen: "var(--brick)", trocken: "var(--cold)"};
    const chart = (id, key, y0, y1, unit, k, extra, label) => {
      const a = axes(W, Hh, -1, N, y0, y1, "Jahre nach dem Dämmen", unit, 40), v = z => z.map(t => k * t), again = [...Array(N).keys()].map(n => curve(a, x0.map(t => t + 1 + n), v(c.heute[key]), col.heute, 1.5, 'stroke-dasharray="3 4"')).join("");
      const html = `<svg id="${id}" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="${label}">${a.g}${extra(a)}<line x1="${a.X(0)}" x2="${a.X(0)}" y1="${a.Y(y1)}" y2="${a.Y(y0)}" stroke="var(--ink)" stroke-width="1"/>${again}${curve(a, x0, v(c.heute[key]), col.heute, 2.5)}${curve(a, xs, v(dry[key]), col.trocken)}${curve(a, xs, v(q[key]), col.innen)}</svg>`;
      return [html, () => readout($(id), a, xs, [{t: "gedämmt", v: v(q[key]), c: col.innen}, {t: "gedämmt, Fassade trocken", v: v(dry[key]), c: col.trocken}], i => `Jahr ${Math.floor(xs[i]) + 1}, ${MON[Math.min(11, Math.floor(xs[i] % 1 * 12))]}`, unit)];
    };
    const line = (a, y, t) => `<line x1="${a.X(-1)}" x2="${a.X(N)}" y1="${a.Y(y)}" y2="${a.Y(y)}" stroke="var(--ink)" stroke-dasharray="6 4"/><text x="${a.X(-1) + 4}" y="${a.Y(y) - 4}" font-size="12" fill="var(--ink)">${t}</text>`;
    const low = Math.floor(10 * Math.min(...q.phi, ...dry.phi, ...c.heute.phi)) * 10, top = 1.1 * Math.max(...q.water, ...dry.water, ...c.heute.water);
    const [f1, r1] = chart("in-phi", "phi", Math.min(low, 70), 100, "%", 100, a => line(a, 100 * r.limits[0], "80 %") + line(a, 100 * r.limits[1], "95 %"), "Relative Feuchte hinter der Dämmung über die Jahre");
    const [f2, r2] = chart("in-wat", "water", 0, top, "kg/m²", 1, () => "", "Wasser in der Wand über die Jahre");
    const word = {kritisch: "Zu nass", offen: "Noch nicht entschieden", bedingt: "Geht nur mit dem richtigen Material", gut: "Bleibt trocken genug"}[r.verdict];
    const trend = {nasser: `Die Wand wird noch nasser: Im letzten Jahr kamen im Mittel ${fmt(q.change, 1)} kg Wasser je m² dazu.`, gleich: "Der Wassergehalt hat sich eingependelt, ein Jahr gleicht dem anderen.", trockener: `Die Wand trocknet noch: Im letzten Jahr nahm das Wasser im Mittel um ${fmt(-q.change, 1)} kg je m² ab.`}[q.trend] || "";
    const what = {kritisch: `Hinter der Dämmung steigt die Feuchte im letzten Jahr bis auf ${pc(q.phi_max)} %, üblich ist eine Grenze von 95 %.`, offen: `Hinter der Dämmung sind es im letzten Jahr bis zu ${pc(q.phi_max)} %. Rechnen Sie weitere Jahre, bis sich die Kurve einpendelt.`,
      bedingt: `Hinter der Dämmung liegt die Feuchte an ${fmt(q.days_safe)} Tagen im Jahr über 80 %, höchstens bei ${pc(q.phi_max)} %. Rein mineralische Schichten halten das aus. Holz, Gips, Tapete und organische Kleber müssen dort weg.`, gut: `Hinter der Dämmung bleibt die Feuchte mit höchstens ${pc(q.phi_max)} % unter 80 %.`}[r.verdict];
    const rain = q.phi_max - dry.phi_max, cause = r.driving_rain < 1 ? "" : q.level === 2 && dry.level < 2 || rain > 0.05 || q.trend === "nasser" && dry.trend !== "nasser"
      ? `<b>Der Regen ist die Hauptsache:</b> Käme keiner an die Wand, wären es höchstens ${pc(dry.phi_max)} %${dry.level < 2 && q.level === 2 ? ", und die Dämmung ginge" : ""}. Zuerst also die Fassade schützen, dann dämmen.`
      : rain > 0.02 ? `Der Regen trägt dazu bei: Käme keiner an die Wand, wären es höchstens ${pc(dry.phi_max)} %, und die Wand enthielte im Mittel ${fmt(dry.water_mean)} statt ${fmt(q.water_mean)} kg Wasser je m².`
      : dry.level === 2 ? "Auch ohne Regen wäre es zu nass: Das Wasser kommt aus der Raumluft. Eine Dampfbremse oder eine saugende Dämmplatte hilft." : "Der Regen spielt an dieser Wand kaum eine Rolle, die Feuchte kommt vor allem aus der Raumluft.";
    const row = (t, k) => `<tr><td>${t}</td><td>${fmt(c[k].U, 2)}</td><td>${pc(c[k].phi_max)} %</td><td>${fmt(c[k].days_safe)}</td><td>${fmt(c[k].days_limit)}</td><td>${fmt(c[k].water_mean, 1)}</td></tr>`;
    const legend = `<p class="legend">${key(col.innen, "gedämmt")}${key(col.trocken, "gedämmt, Fassade trocken")}${key(col.heute, "ohne Dämmung")}</p>`;
    out("inner", `<p class="verdict"><b>${word}.</b> ${what} ${trend}</p><p class="verdict">${cause}</p>
      <div class="ws-res"><div><h4>Feuchte an der alten Wand, hinter der Dämmung</h4>${f1}${legend}</div><div><h4>Wasser in der ganzen Wand, kg je m²</h4>${f2}${legend}</div></div>
      <div class="ws-res"><div><h4>Feuchte in der gedämmten Wand im letzten Jahr</h4>${humidityProfile(q.profile, r.limits[1])}<p class="legend">${key("var(--cold)", "höchster Wert, Fläche: übers Jahr")}${key("var(--brick)", "hier beginnt die alte Wand")}</p></div>
      <div><h4>Das letzte Jahr in Zahlen</h4><div class="tbl"><table class="var plain"><thead><tr><th></th><th>U-Wert</th><th>höchste Feuchte</th><th>Tage über 80 %</th><th>Tage über 95 %</th><th>Wasser, kg/m²</th></tr></thead><tbody>${row("ohne Dämmung", "heute")}${row("gedämmt", "innen")}${row("gedämmt, Fassade trocken", "trocken")}</tbody></table></div>
      ${q.days_frost ? `<p class="note">An ${fmt(q.days_frost)} Tagen ist die alte Wand hinter der Dämmung nass und kälter als 0 °C. Dort droht Frostschaden.</p>` : ""}
      ${N < 20 ? `<div class="ws-btns"><button type="button" class="go" id="in-more">Weitere ${Math.min(5, 20 - N)} Jahre rechnen</button></div>` : ""}</div></div>
      <p class="note">${esc(r.label)}, Fassade: ${esc(r.facade)}, nach ${WAY[r.orientation]}, ${fmt(r.driving_rain)} kg Schlagregen je m² und Jahr. Die ungedämmte Wand ist zuerst so lange gerechnet, bis sich ihr Jahr wiederholt, dann kommt die Dämmung darauf. ${r.notes.length ? `Annahme: ${r.notes.map(esc).join("; ")}. ` : ""}Die Saugfähigkeit des Putzes ist angenommen, Mauerwerk streut stark.</p>
      <p class="note">Modell nach DIN EN 15026 mit einem durchschnittlichen Jahr, das sich wiederholt. Nicht dabei: Risse, undichte Fugen, Balkenköpfe, einbindende Wände, Luft hinter der Dämmung und Frost. Liegen Holzbalken in der Wand oder ist das Ergebnis nicht klar gut, gehört eine Fachplanung nach WTA-Merkblatt 6-5 dazu.</p>`);
    r1(); r2();
    $("in-more")?.addEventListener("click", () => { $("in-y").value = Math.min(20, N + 5); run("inner"); });
  }};

TOOLS.roof = {title: "Dach über Jahre",
  async run() {
    const w = val("rf-w"), house = !w || !(w === "werkstatt" || w.startsWith("beispiel_"));
    const p = {...(w === "werkstatt" ? {spec: JSON.parse(val("rf-spec") || "null")} : {roof: w || null}), retarder: val("rf-r") || null, absorptance: +val("rf-c"), shade: +val("rf-s"),
      tilt: numOf("rf-t"), orientation: val("rf-o") || null, leak_class: val("rf-q"), height: numOf("rf-h") ?? 6, load: val("rf-l"), ...climate(), ...(house ? renovated() : {})};
    const mine = token, name = {mittel: "Übliche Annahmen", unguenstig: "Ungünstige Annahmen"};
    // the unfavourable case only decides whether a dry roof has a reserve
    for (const k of ["mittel", "unguenstig"]) {
      let r = {years: 0};
      while (!r.done) {
        pyStatus(`${name[k]}, Jahr ${r.years + 1} …`);
        r = await ask("roof_year", {run: p, case: k});
        if (mine !== token) throw new Error("");          // an input changed: the result would be dropped anyway
      }
      if (r.state !== "trocken") break;
    }
    return ask("roof", {run: p});
  },
  draw(r) {
    const m = r.cases.mittel, b = r.cases.unguenstig, N = Math.max(m.years, b ? b.years : 0), W = 640, Hh = 280, pc = (v, k = 1) => fmt(100 * v, k), lim = 100 * r.limit;
    const n = Math.floor(365 * N / 7), xs = [...Array(n).keys()].map(i => (7 * i + 3.5) / 365), col = {m: "var(--brick)", b: "var(--cold)"};
    // a settled roof repeats its last year: fill up the shorter curve
    const full = (v, k) => { const z = v.map(t => k * t); while (z.length < n) z.push(z[z.length - 52]); return z; };
    const chart = (id, q, y0, y1, unit, k, extra, label) => {
      const a = axes(W, Hh, 0, N, y0, y1, "Jahre", unit, 40), vm = full(m[q], k), vb = b && full(b[q], k);
      return [`<svg id="${id}" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="${label}">${a.g}${extra(a)}${vb ? curve(a, xs, vb, col.b) : ""}${curve(a, xs, vm, col.m)}</svg>`,
        () => readout($(id), a, xs, [{t: "üblich", v: vm, c: col.m}, ...(vb ? [{t: "ungünstig", v: vb, c: col.b}] : [])], i => `Jahr ${Math.floor(xs[i]) + 1}, ${MON[Math.min(11, Math.floor(xs[i] % 1 * 12))]}`, unit)];
    };
    const all = [...m.u, ...(b ? b.u : [])], water = [...m.water, ...(b ? b.water : [])];
    const [f1, r1] = chart("rf-u", "u", Math.max(0, Math.floor(20 * Math.min(...all)) * 5), Math.max(lim + 4, 104 * Math.max(...all)), "%", 100,
      a => `<line x1="${a.X(0)}" x2="${a.X(N)}" y1="${a.Y(lim)}" y2="${a.Y(lim)}" stroke="var(--ink)" stroke-dasharray="6 4"/><text x="${a.X(0) + 4}" y="${a.Y(lim) - 5}" font-size="12" fill="var(--ink)">Grenze ${fmt(lim)} %</text>`, "Holzfeuchte über die Jahre");
    const [f2, r2] = chart("rf-wat", "water", 0, 1.1 * Math.max(...water), "kg/m²", 1, () => "", "Wasser im ganzen Dach über die Jahre");
    const word = {gut: "Bleibt trocken", knapp: "Geht, aber ohne Reserve", steigt: "Wird jedes Jahr nasser", nass: "Zu nass"}[r.verdict];
    // what is wrong with a wet case: too much water in the board, or rot next to the insulation
    const bad = c => (c.u_max > r.limit ? `Das Holz wird bis ${pc(c.u_max)} % feucht, erlaubt sind ${fmt(lim)} %.${c.decay_days ? ` An ${fmt(c.decay_days)} Tagen im Jahr kann es zur Dämmung hin faulen.` : ""}`
      : `Zur Dämmung hin ist das Holz an ${fmt(c.decay_days)} Tagen im Jahr so feucht, dass es faulen kann. Im Mittel über die Dicke sind es bis ${pc(c.u_max)} %, erlaubt sind ${fmt(lim)} %.`) + (c.rising && !c.settled ? " Und es wird jedes Jahr nasser." : "");
    const what = {gut: `Das Holz wird höchstens ${pc(m.u_max)} % feucht, mit ungünstigen Annahmen ${b ? pc(b.u_max) : ""} %. Erlaubt sind ${fmt(lim)} %.`,
      knapp: `Mit üblichen Annahmen wird das Holz höchstens ${pc(m.u_max)} % feucht, erlaubt sind ${fmt(lim)} %. ${b && b.state === "steigt" ? "Mit ungünstigen wird es von Jahr zu Jahr nasser." : b ? `Mit ungünstigen reicht es nicht: ${bad(b)}` : ""} Es kommt also darauf an, wie gut gebaut wird.`,
      steigt: `Nach ${N} Jahren sind es ${pc(m.u_max)} %, erlaubt sind ${fmt(lim)} %. Das Dach nimmt aber jedes Jahr mehr Wasser auf, als es abgibt.`,
      nass: bad(m)}[r.verdict];
    const g = r.glaser, gr = v => fmt(1000 * v), ok = r.verdict === "gut";
    const old = `${g.mass > 0 ? `${gr(g.mass)} g Tauwasser je m² im Winter, ${gr(g.evaporation)} g können im Sommer verdunsten` : "kein Tauwasser"}`;
    const compare = g.passed === ok ? `Das Glaser-Verfahren kommt zum selben Urteil (${old}), aber ohne Sonne und ohne Lücken.`
      : g.passed ? `<b>Das Glaser-Verfahren gibt dieses Dach frei:</b> ${old}. Es kennt weder die Luft, die durch Lücken zieht, noch Farbe und Schatten. Für außen dichte Holzdächer ist es kein Nachweis.`
      : `Das Glaser-Verfahren lehnt dieses Dach ab: ${old}. Es kennt die Sonne nicht, die das Dach nach innen trocknet.`;
    const tries = ok ? [] : [r.variable ? null : ["Feuchtevariable Dampfbremse: Im Winter hält sie den Dampf auf, im Sommer lässt sie ihn zurück in den Raum.", "rf-r", "variabel"],
      +val("rf-c") < 0.75 ? ["Dunkle Bahn: Die Sonne heizt sie auf und drückt das Wasser nach innen.", "rf-c", "0.8"] : null,
      +val("rf-s") > 0 ? ["Kein Schatten, keine Solarmodule, kein Kies.", "rf-s", "0"] : null,
      ["Einen Teil der Dämmung auf die Schalung legen, dann bleibt das Holz warm.", "rf-w", "beispiel_aufdach"]].filter(q => q && val(q[1]) !== q[2]);
    const row = (t, c) => `<tr><td>${t}</td><td>${pc(c.u_max)} %</td><td>${c.decay_days === null ? "" : fmt(c.decay_days)}</td><td>${fmt(c.years)}</td><td>${c.settled ? "gleich" : c.rising ? "nasser" : "trockener"}</td></tr>`;
    const legend = `<p class="legend">${key(col.m, "übliche Annahmen")}${b ? key(col.b, "ungünstige Annahmen") : ""}</p>`;
    out("roof", `<p class="verdict"><b>${word}.</b> ${what}</p><p class="verdict">${compare}</p>
      <div class="ws-res"><div><h4>Holzfeuchte, ${esc(r.wood)}</h4>${f1}${legend}</div><div><h4>Wasser im ganzen Dach, kg je m²</h4>${f2}${legend}</div></div>
      ${tries.length ? `<h4>Was hilft</h4><ul class="regeln" id="rf-try">${tries.map(([t, id, v]) => `<li><b>·</b><span>${t} <button type="button" data-id="${id}" data-v="${v}">${id === "rf-w" ? "Beispiel rechnen" : "Damit rechnen"}</button></span></li>`).join("")}</ul>` : ""}
      <h4>Das letzte Jahr in Zahlen</h4><div class="tbl"><table class="var plain"><thead><tr><th>Annahmen</th><th>höchste Holzfeuchte</th><th>Tage mit Fäulnisgefahr</th><th>gerechnete Jahre</th><th>zum Vorjahr</th></tr></thead><tbody>${row("üblich", m)}${b ? row("ungünstig", b) : ""}</tbody></table></div>
      <p class="note">${esc(r.label)}, ${r.tilt < 5 ? "ohne nennenswerte Neigung" : `${fmt(r.tilt)}° nach ${WAY[r.orientation]} geneigt`}. Von innen: ${r.layers.map(l => `${esc(l.name)}${l.d >= 0.001 ? ` ${fmt(100 * l.d, 1)} cm` : ""}`).join(", ")}. ${b ? "Ungünstig heißt: Bahn etwas heller, Luftdichtheit eine Stufe schlechter, feuchtevariable Dampfbremse an der Grenze ihrer Toleranz. " : "Ungünstige Annahmen sind nicht mehr gerechnet, weil schon die üblichen nicht reichen. "}${r.notes.length ? `Annahme: ${r.notes.map(esc).join("; ")}.` : ""}</p>
      <p class="note">Modell nach DIN EN 15026 mit einem durchschnittlichen Jahr, das sich wiederholt. Alle Schichten beginnen mit 80 % Feuchte. Gerechnet ist nur der Schnitt zwischen den Sparren. Nicht dabei: die Sparren selbst, große einzelne Lücken, Regen durch Schäden, Schnee und nass eingebautes Holz. Das ersetzt keinen Nachweis durch eine Fachplanung.</p>`);
    r1(); r2();
    $("rf-try")?.addEventListener("click", e => {
      const q = e.target.closest("button[data-id]");
      if (!q) return;
      $(q.dataset.id).value = q.dataset.v;
      if (q.dataset.id === "rf-w") $("rf-r").value = "";          // the example with its own retarder
      $(q.dataset.id).dispatchEvent(new Event("change", {bubbles: true}));
      run("roof");
    });
  }};
// the assembly of the workshop as it stands there, with the answers given to the rules for tight roofs
window.HL.roofFromWorkshop = (spec, a) => {
  $("rf-spec").value = JSON.stringify(spec);
  $("rf-w").value = "werkstatt"; $("rf-r").value = "";
  $("rf-t").value = a.pitch ?? 0; $("rf-o").value = a.orientation || "";
  if (a.dark !== null) $("rf-c").value = a.dark ? "0.8" : "0.3";
  if (a.shaded !== null || a.covered !== null) $("rf-s").value = a.shaded || a.covered ? "1" : "0";
  roofForm(); invalidate(["roof"]); keep();
  window.HL.openTool("roof");
};
const roofForm = () => { const o = $("rf-w").querySelector('[value="werkstatt"]'); if (o) { o.disabled = o.hidden = !val("rf-spec"); if (o.disabled && val("rf-w") === "werkstatt") $("rf-w").selectedIndex = 0; } };

// ---- thermal bridges -----------------------------------------------------------------------
const mix = (stops, t) => {
  let s = 0; while (s < stops.length - 2 && t > stops[s + 1][0]) s++;
  const a = stops[s], b = stops[s + 1], u = Math.min(1, Math.max(0, (t - a[0]) / (b[0] - a[0])));
  return [1, 2, 3].map(c => Math.round(a[c] + (b[c] - a[c]) * u));
};
// mould risk of a surface by its temperature, from wet to dry; the kinks are the dew point and the mould limit
const RISK = r => [[5, 58, 16, 64], [r.theta_dew, 192, 40, 45], [r.theta_mould, 246, 196, 60], [15, 122, 184, 120], [18, 38, 122, 92]];
const riskScale = r => {
  const at = t => `${((t - 5) / 13 * 100).toFixed(1)}%`;
  return `<div class="tscale risk"><i style="background:linear-gradient(90deg,${RISK(r).map(q => `rgb(${q.slice(1)}) ${at(q[0])}`).join(",")})"></i>
    <div><span style="left:0">5 °C</span><span style="left:${at(r.theta_dew)}">${fmt(r.theta_dew, 1)} °C<br>Tauwasser</span><span style="left:${at(r.theta_mould)}">${fmt(r.theta_mould, 1)} °C<br>Schimmel</span><span style="left:100%">18 °C<br>trocken</span></div></div>`;
};
// the cells beside the body take the mean of their neighbours in it, so that the colours reach its edge
function spread(theta) {
  return theta.map((row, j) => row.map((t, i) => {
    if (t !== null) return t;
    const q = [];
    for (let b = -1; b < 2; b++) for (let a = -1; a < 2; a++) { const v = theta[j + b]?.[i + a]; if (v != null) q.push(v); }
    return q.length ? q.reduce((x, y) => x + y) / q.length : null;
  }));
}
let fieldNo = 0;
function fieldSvg(d, r) {
  const f = {...d.field, theta: spread(spread(d.field.theta))}, id = "feld" + ++fieldNo, ny = f.theta.length, nx = f.theta[0].length, [x0, y0, x1, y1] = f.view, k = 300 / Math.max(x1 - x0, y1 - y0);
  const cv = document.createElement("canvas"); cv.width = nx; cv.height = ny;
  const g = cv.getContext("2d"), im = g.createImageData(nx, ny), stops = [[-5, 31, 78, 121], [4, 127, 176, 222], [12.6, 245, 240, 232], [16, 240, 180, 138], [20, 181, 69, 43]];
  f.theta.forEach((row, j) => row.forEach((t, i) => {
    if (t === null) return;
    im.data.set([...mix(stops, t), 255], 4 * (j * nx + i));
  }));
  g.putImageData(im, 0, 0);
  const W = (x1 - x0) * k, Hh = (y1 - y0) * k, X = x => (x - x0) * k, Y = y => (y1 - y) * k;
  // isotherms between neighbouring grid values
  const cx = W / nx, cy = Hh / ny, iso = T => {
    let p = "";
    for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) {
      const q = [f.theta[j][i], f.theta[j][i + 1], f.theta[j + 1][i + 1], f.theta[j + 1][i]];
      if (q.some(v => v === null)) continue;
      const c = [[i, j], [i + 1, j], [i + 1, j + 1], [i, j + 1]], pts = [];
      for (let e = 0; e < 4; e++) { const a = q[e], b = q[(e + 1) % 4]; if ((a < T) !== (b < T)) { const u = (T - a) / (b - a), s = c[e], t = c[(e + 1) % 4]; pts.push([(s[0] + (t[0] - s[0]) * u + 0.5) * cx, (s[1] + (t[1] - s[1]) * u + 0.5) * cy]); } }
      if (pts.length >= 2) p += `M${pts[0].map(v => v.toFixed(1)).join(" ")}L${pts[1].map(v => v.toFixed(1)).join(" ")}`;
    }
    return p;
  };
  const thin = [-2.5, 0, 2.5, 5, 7.5, 10, 15, 17.5].map(iso).join("");
  // the inner surface as a band on its room side, coloured by the mould risk
  const B = 11, band = f.surface.map(q => {
    const [ax, ay] = [X(q.start[0]), Y(q.start[1])], [ex, ey] = [X(q.end[0]), Y(q.end[1])], [nx, ny] = [q.room[0] * B, -q.room[1] * B], n = q.theta.length - 1;
    const P = (u, v) => `${(ax + (ex - ax) * u + nx * v).toFixed(2)} ${(ay + (ey - ay) * u + ny * v).toFixed(2)}`;
    return q.theta.slice(1).map((t, i) => {
      const c = `rgb(${mix(RISK(r), (t + q.theta[i]) / 2)})`;
      return `<path d="M${P(i / n, 0)}L${P((i + 1) / n, 0)}L${P((i + 1) / n, 1)}L${P(i / n, 1)}Z" fill="${c}" stroke="${c}" stroke-width="0.4"/>`;
    }).join("");
  }).join("");
  const air = f.air.map(r => `<rect x="${X(r.rect[0])}" y="${Y(r.rect[3])}" width="${(r.rect[2] - r.rect[0]) * k}" height="${(r.rect[3] - r.rect[1]) * k}" fill="${r.side === "innen" ? "#fbe3d6" : "#d8e6f2"}"/>`).join("");
  const tags = f.tags.map(t => `<text x="${X(t.x)}" y="${Y(t.y)}" text-anchor="middle" dominant-baseline="central" font-size="12.5" font-weight="600" fill="#1d1a17" stroke="#fff" stroke-width="3" stroke-opacity="0.75" paint-order="stroke"${t.vertical ? ` transform="rotate(-90 ${X(t.x)} ${Y(t.y)})"` : ""}>${esc(t.text)}</text>`).join("");
  const cold = `<circle cx="${X(f.coldest[0])}" cy="${Y(f.coldest[1])}" r="5.5" fill="#fff" stroke="#1d1a17" stroke-width="2.5"/>`;
  return `<svg viewBox="-2 -2 ${W + 4} ${Hh + 4}" role="img" aria-label="Temperaturfeld ${esc(d.name)}, innen und außen beschriftet"><defs><clipPath id="${id}">${f.rects.map(q => `<rect x="${X(q.rect[0])}" y="${Y(q.rect[3])}" width="${(q.rect[2] - q.rect[0]) * k}" height="${(q.rect[3] - q.rect[1]) * k}"/>`).join("")}</clipPath></defs>
    ${air}<g clip-path="url(#${id})"><image href="${cv.toDataURL()}" width="${W}" height="${Hh}" preserveAspectRatio="none"/><path d="${thin}" stroke="#fff" stroke-opacity="0.7" stroke-width="0.9" fill="none"/></g>
    ${f.rects.map(r => `<rect x="${X(r.rect[0])}" y="${Y(r.rect[3])}" width="${(r.rect[2] - r.rect[0]) * k}" height="${(r.rect[3] - r.rect[1]) * k}" fill="none" stroke="#1d1a17" stroke-width="0.7"><title>${esc(r.name)}</title></rect>`).join("")}
    <path d="${iso(r.theta_mould)}" clip-path="url(#${id})" stroke="#1d1a17" stroke-width="2" fill="none"/><g shape-rendering="crispEdges">${band}</g>${cold}${tags}</svg>`;
}
const CUT = {"Außenecke": "Von oben gesehen: zwei Außenwände treffen sich.", "Fensterlaibung": "Von oben gesehen: links der Raum, rechts draußen.",
  "Geschossdecke (Beton)": "Von der Seite gesehen: die Decke liegt in der Außenwand auf.", "Durchlaufende Balkonplatte": "Von der Seite gesehen: die Decke läuft durch die Wand nach draußen."};
TOOLS.mould = {title: "Schimmel an Ecken",
  run: () => ask("cold_corners", {...renovated(), wall: val("mo-w") || null, balcony: $("mo-b").checked}),
  draw(r) {
    const bad = r.details.filter(d => !d.ok);
    out("mould", `<p class="verdict">${bad.length ? `${bad.length} von ${r.details.length} Anschlüssen ${bad.length === 1 ? "ist" : "sind"} bei −5 °C kälter als 12,6 °C. Dort droht bei 50 % Raumfeuchte Schimmel.` : "Alle Anschlüsse bleiben über 12,6 °C und erfüllen DIN 4108-2."}</p>
      <p class="legend">Innenseite: Schimmelrisiko bei 50 % Raumfeuchte</p>${riskScale(r)}
      <p class="legend">Im Bauteil: Temperatur, eine weiße Linie alle 2,5 °C</p><div class="tscale"><i></i><div><span>−5 °C</span><span style="left:36%">4 °C</span><span style="left:70.4%">12,6 °C</span><span style="left:100%">20 °C</span></div></div>
      <p class="legend"><span><svg viewBox="0 0 22 10" style="display:inline-block;width:22px;height:10px;margin-right:6px"><path d="M0 5h22" stroke="var(--ink)" stroke-width="2"/></svg>Grenze 12,6 °C</span><span><svg viewBox="0 0 12 12" style="display:inline-block;width:12px;height:12px;margin-right:6px"><circle cx="6" cy="6" r="4.5" fill="#fff" stroke="#1d1a17" stroke-width="2"/></svg>kälteste Stelle der Innenseite</span><span><i style="background:#fbe3d6"></i>Raumluft innen</span><span><i style="background:#d8e6f2"></i>Außenluft</span></p>
      <div class="parts">${r.details.map(d => `<div class="part"><h3>${esc(d.name)}</h3><p class="u">${CUT[d.name] || ""}</p>${fieldSvg(d, r)}<div class="badges">${badge(d.ok, `${fmt(d.theta_si, 1)} °C an der kältesten Stelle`)}<span class="badge">${fmt(r.theta_wall, 1)} °C mitten auf der Wand</span><span class="badge">f<sub>Rsi</sub> ${fmt(d.f_rsi, 2)}</span><span class="badge">ψ ${fmt(d.psi, 2)} W/mK</span></div>
      <p class="u" style="margin-top:8px">${d.ok ? "" : `Ohne Umbau hilft trockene Luft: höchstens ${fmt(100 * d.rh_max)} % Raumfeuchte bei −5 °C draußen. ${esc(d.advice)}`}</p></div>`).join("")}</div>
      <p class="note">${esc(r.label)} mit U ${fmt(r.U, 2)}. Schimmel droht, wo die Innenseite kälter ist als 12,6 °C, also wo das Band entlang der Innenseite orange, rot oder violett ist. Die schwarze Kurve zeigt die Grenze im Bauteil. Fehlt sie, ist der ganze gezeigte Ausschnitt kälter oder wärmer. Typische Anschlüsse ohne Dämmung der Laibung und mit Betondecke, also Lehrmodelle mit der richtigen Größenordnung, kein Nachweis Ihres Anschlusses. Eine Holzbalkendecke ist günstiger als die Betondecke.</p>`);
  }};

// ---- spread of the heat load -----------------------------------------------------------------
const KNOW = [["geschätzt", "geschätzt"], ["Aufbau bekannt", "Aufbau bekannt"], ["gemessen", "gemessen"]];
function rangeInputs() {
  const cs = (window.HL.house().constructions || []);
  $("ra-in").innerHTML = cs.map((c, i) => select("ra-" + i, `${esc(c.label || c.name)} (U ${fmt(c.U, 2)})`, KNOW)).join("") + select("ra-n50", "Luftdichtheit n50", [["geschätzt", "geschätzt"], ["gemessen", "gemessen (Blower Door)"]]);
  $("ra-in").onchange = () => invalidate(["range"]);
}
TOOLS.range = {title: "Spanne der Heizlast",
  run() {
    const know = {n50: val("ra-n50")};
    (window.HL.house().constructions || []).forEach((c, i) => { know[c.name] = val("ra-" + i); });
    return ask("heat_load_range", {...renovated(), knowledge: know});
  },
  draw(r) {
    const W = 640, Hh = 250, e = r.hist.edges.map(v => v / 1000), m = Math.max(...r.hist.counts), a = axes(W, Hh, e[0], e[e.length - 1], 0, m * 1.15, "Heizlast in kW", "", 20);
    a.g = a.g.replace(/<text[^>]*text-anchor="end"[^>]*>[^<]*<\/text>/g, "");
    const width = r.p95 - r.p5, best = r.inputs.filter(x => x.knowledge !== "gemessen");
    const x = (v, c, t, y) => `<line x1="${a.X(v / 1000)}" x2="${a.X(v / 1000)}" y1="${y}" y2="${Hh - 34}" stroke="${c}" stroke-width="2" stroke-dasharray="4 3"/><text x="${a.X(v / 1000) + 4}" y="${y + 10}" font-size="13" fill="${c}">${t}</text>`;
    const gain = v => Math.max(0, width - v);
    out("range", `<p class="verdict">Mit 90 % Sicherheit liegt die Heizlast zwischen <b>${fmt(r.p5 / 1000, 1)} und ${fmt(r.p95 / 1000, 1)} kW</b>, gerechnet sind ${fmt(r.nominal / 1000, 1)} kW. ${best.length && gain(best[0].width) > 0.1 * width ? `Am meisten bringt es, „${esc(best[0].label)}“ genauer zu kennen: Dann schrumpft die Spanne von ${fmt(width / 1000, 1)} auf ${fmt(best[0].width / 1000, 1)} kW.` : "Kein einzelnes Nachmessen verkleinert die Spanne noch deutlich."}</p>
      <div class="ws-res"><div><h4>Verteilung der Heizlast aus ${r.n} Rechnungen</h4><svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Verteilung der Heizlast">${a.g}${r.hist.counts.map((c, i) => `<rect x="${a.X(e[i]) + 1}" y="${a.Y(c)}" width="${Math.max(a.X(e[i + 1]) - a.X(e[i]) - 2, 1)}" height="${a.Y(0) - a.Y(c)}" fill="var(--brick)" opacity="0.75"/>`).join("")}${x(r.p5, "var(--cold)", "5 %", 12)}${x(r.nominal, "var(--ink)", "gerechnet", 12)}${x(r.p95, "var(--cold)", "95 %", 12)}</svg></div>
      <div><h4>So viele kW schmaler wird die Spanne, wenn dieser Wert gemessen ist</h4>${best.map(q => `<div class="bar"><span>${esc(q.label)}</span><i style="width:${100 * gain(q.width) / width}%"></i><em>${fmt(gain(q.width) / 1000, 1)} kW</em></div>`).join("")}</div></div>
      <p class="note">Annahmen für die Streuung der U-Werte: geschätzt 20 %, Aufbau bekannt 10 %, gemessen 5 %. n<sub>50</sub> geschätzt 35 %, Wärmebrückenzuschlag zwischen dem halben und dem anderthalbfachen Wert. Bringt die Luftdichtheit nichts, dann überwiegt in der Norm der Mindestluftwechsel. U-Werte lassen sich in ein paar Winterwochen selbst messen, <a href="hilfe.html#hilfe=w-messen" data-hilfe="w-messen">so geht es</a>.</p>`);
  }};

// ---- consumption --------------------------------------------------------------------------------
let useFactor = null;
TOOLS.use = {title: "Verbrauch abgleichen",
  run: () => ask("consumption_check", {...climate(), amount: numOf("us-q"), unit: val("us-u"), hot_water: $("us-w").checked}),
  draw(r) {
    useFactor = r.factor;
    const d = Math.round(100 * (r.ratio - 1)), max = Math.max(...r.curve.final) * 1.1 / 1000, W = 640, Hh = 250;
    const a = axes(W, Hh, r.curve.shift[0], r.curve.shift[r.curve.shift.length - 1], 0, max, "Abweichung der Raumtemperatur von der Norm, °C", "MWh im Jahr", 46), y = a.Y(r.measured / 1000);
    const t = r.theta_shift;
    const why = Math.abs(d) <= 10 ? "Das Modell passt gut zu Ihrem Verbrauch."
      : d < 0 ? `Der Verbrauch liegt ${-d} % unter der Rechnung. Das ist bei Altbauten üblich (Prebound-Effekt): kühle Schlafzimmer, Nachtabsenkung, bessere Wände als angenommen. ${t !== null ? `Rechnerisch entspräche das Räumen, die im Mittel ${fmt(-t, 1)} °C kühler sind als in der Norm.` : "So kühl ist kaum ein Haus. Vermutlich sind auch U-Werte zu schlecht oder beheizte Flächen zu groß angesetzt."}`
      : `Der Verbrauch liegt ${d} % über der Rechnung. Dann lohnt die Suche: vergessener Anbau, zu gute U-Werte, viel Warmwasser, wärmere Räume${t !== null ? ` (rechnerisch ${fmt(t, 1)} °C)` : ""} oder ein schlecht eingestellter Kessel.`;
    out("use", `<div class="figs">${fig(fmt(r.measured / 1000, 1) + " MWh", "gemessen (Heizwert)")}${fig(fmt(r.calculated / 1000, 1) + " MWh", "gerechnet")}${fig((d > 0 ? "+" : d < 0 ? "−" : "") + fmt(Math.abs(d)) + " %", "Abweichung")}</div>
      <p class="verdict">${why}</p><svg style="max-width:640px" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Verbrauch über der Raumtemperatur">${a.g}<path d="${path(r.curve.shift, r.curve.final.map(v => v / 1000), a.X, a.Y)}" fill="none" stroke="var(--brick)" stroke-width="3"/>
      <line x1="${a.X(r.curve.shift[0])}" x2="${W - 10}" y1="${y}" y2="${y}" stroke="var(--cold)" stroke-width="2" stroke-dasharray="6 4"/><text x="${W - 14}" y="${y + 16}" text-anchor="end" font-size="13" fill="var(--cold)">gemessener Verbrauch</text></svg>
      <div class="ws-btns"><button type="button" id="us-apply">Kosten und Heizwärme oben daran anpassen</button></div>
      <p class="note">Heizkessel mit 90 % Jahresnutzungsgrad, Warmwasser pauschal 12,5 kWh je m². 1 kWh auf der Gasrechnung sind 0,90 kWh Heizwert, 1 m³ Gas rund 10,3 kWh laut Rechnung, 1 Liter Öl rund 10 kWh. Das Klimajahr ist synthetisch, ein milder oder strenger Winter verschiebt den Vergleich leicht um 10 %. Der Fahrplan rechnet weiter mit dem Bedarf ohne Abgleich und zeigt deshalb bei sparsamen Bewohnern zu große Ersparnisse.</p>`);
    $("us-apply").addEventListener("click", () => { window.HL.setFactor(useFactor); $("us-apply").textContent = "Angepasst"; });
  }};

// ---- heatings side by side --------------------------------------------------------------------------
const HEAT_THE = {gas: "der Gaskessel", waermepumpe: "die Wärmepumpe", hybrid: "die Gas-Hybridheizung", pellets: "die Pelletheizung", fernwaerme: "die Fernwärme"};
const heatColour = k => `var(--h-${k})`;
TOOLS.heat = {title: "Heizungen im Vergleich",
  run: () => {
    const systems = {}, ct = (id, d) => (numOf(id) ?? d) / 100;
    for (const [k, , inv, m] of HEAT) if ($("ht-on-" + k).checked) systems[k] = {invest: numOf("ht-inv-" + k) ?? inv, maintenance: numOf("ht-m-" + k) ?? m};
    return ask("compare_heating", {...climate(), ...renovated(), systems, prices: {gas: window.HL.cents("gas") / 100, strom: window.HL.price("wp"), pellets: ct("ht-pellets", 9), fernwaerme: ct("ht-fern", 15.6)},
      escalation: ct("ht-esc", 0), years: numOf("ht-y") || 20, scenario: val("k-szen"), theta_max: numOf("ht-tv") ?? 55, radiator: numOf("ht-rad") ?? 900,
      ...funding()});
  },
  draw(r) {
    const S = [...r.systems].sort((a, b) => a.total - b.total), n = r.years.length, by = Object.fromEntries(S.map(s => [s.key, s])), wp = by.waermepumpe, hy = by.hybrid, eur = v => fmt(v) + " €";
    const the = s => HEAT_THE[s.key], The = s => the(s)[0].toUpperCase() + the(s).slice(1), about = v => `rund ${fmt(Math.round(v / 1000))}.000 €`;      // guide values: thousands are enough in the text
    const max = Math.max(...S.map(s => s.total)), cm = Math.max(...S.map(s => s.co2), 0.1), top = 1.08 * max / 1000, W = 640, Hh = 300;
    const xs = [...Array(n + 1).keys()], a = axes(W, Hh, 0, n, 0, top, `Jahre ab ${r.years[0]}`, "Tsd. €", 50);
    const close = S.length > 1 && S[1].total - S[0].total < 0.05 * S[0].total, last = S[S.length - 1], k = wp ? Object.keys(wp.rooms).length : 0;
    const say = [S.length === 1 ? `${The(S[0])} kostet über ${n} Jahre ${about(S[0].total)}.`
      : close ? `${The(S[0])} und ${the(S[1])} liegen über ${n} Jahre fast gleichauf (${about(S[0].total)} und ${about(S[1].total)}). So kleine Unterschiede sagen bei geschätzten Preisen nichts.`
      : `Am günstigsten über ${n} Jahre ist ${the(S[0])} mit ${about(S[0].total)}. Danach kommt ${the(S[1])} mit ${about(S[1].total)}${S.length > 2 ? `, am teuersten ist ${the(last)} mit ${about(last.total)}` : ""}.`];
    if (wp && by.gas) say.push(r.break_even === null ? "Der Gaskessel bleibt auch bei geschenktem Strom günstiger als die Wärmepumpe."
      : `Wärmepumpe und Gaskessel kosten gleich viel, wenn der Strom für die Wärmepumpe ${fmt(100 * r.break_even)} ct/kWh kostet. Eingetragen sind ${fmt(100 * r.prices.strom, 1)} ct.`);
    if (wp) say.push(k ? `Für höchstens ${fmt(r.theta_max)} °C Vorlauf ${k === 1 ? "braucht ein Raum einen größeren" : `brauchen ${k} Räume größere`} Heizkörper${k > 4 ? "" : `: ${Object.entries(wp.rooms).map(([q, f]) => `${esc(q)} (× ${fmt(f, 1)})`).join(", ")}`}.` : `Die Heizkörper reichen für die Wärmepumpe, nötig sind ${fmt(wp.theta_v)} °C Vorlauf.`);
    const fuel = {gas: "Gas", strom: "Strom", pellets: "Pellets", fernwaerme: "Fernwärme"}, schema = (f, t, alt) => `<div><h4>${t} (Beispielschema)</h4><img class="schema" src="${f}" alt="${alt}"></div>`;
    out("heat", `<p class="verdict">${say.join(" ")}</p>
      <div class="ws-res"><div><h4>Kosten über ${n} Jahre, Tausend €</h4><p class="legend">Heller Teil: Anschaffung nach Förderung. Kräftiger Teil: Energie und Wartung.</p>
      ${S.map(s => `<div class="stack"><span>${s.label}</span><div title="${s.label}: Anschaffung ${eur(s.net)}, Betrieb ${eur(s.total - s.net)}"><i style="width:${100 * s.net / max}%;background:${heatColour(s.key)}"></i><i style="width:${100 * (s.total - s.net) / max}%;background:${heatColour(s.key)}"></i></div><em>${fmt(s.total / 1000)}</em></div>`).join("")}
      <h4>CO₂ über ${n} Jahre, Tonnen</h4>${S.map(s => `<div class="stack"><span>${s.label}</span><div title="${s.label}: ${fmt(s.co2)} t CO₂"><i style="width:${100 * s.co2 / cm}%;background:${heatColour(s.key)};opacity:1;border-radius:0 4px 4px 0"></i></div><em>${fmt(s.co2)}</em></div>`).join("")}</div>
      <div><h4>Aufsummierte Kosten Jahr für Jahr</h4><svg id="ht-chart" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Aufsummierte Kosten der Heizungen über die Jahre">${a.g}${S.map(s => curve(a, xs, s.cumulative.map(v => v / 1000), heatColour(s.key), 2.5)).join("")}</svg>
      <p class="legend">${S.map(s => key(heatColour(s.key), s.label)).join("")}</p>${S.length > 1 ? `<p class="note">Wo sich zwei Linien kreuzen, hat die teurere Anschaffung sich bezahlt gemacht.</p>` : ""}</div></div>
      <div class="tbl"><table class="var plain"><thead><tr><th>Heizung</th><th>Anschaffung</th><th>Förderung</th><th>selbst zu zahlen</th><th>Energie im 1. Jahr</th><th>Energie im letzten Jahr</th><th>Wartung im Jahr</th><th>Summe ${n} Jahre</th><th>Summe je nach CO₂-Preis</th><th>CO₂</th></tr></thead><tbody>
      ${S.map(s => `<tr><td>${s.label}${s.extra ? "<br><small>mit größeren Heizkörpern</small>" : ""}</td><td>${eur(s.invest + s.extra)}</td><td>${s.subsidy ? eur(s.subsidy) : "keine"}</td><td>${eur(s.net)}</td><td>${eur(s.energy_cost[0])}</td><td>${eur(s.energy_cost[1])}</td><td>${eur(s.maintenance)}</td><td><b>${eur(s.total)}</b></td>
        <td>${s.range[1] - s.range[0] > 1 ? `${fmt(s.range[0] / 1000)} bis ${fmt(s.range[1] / 1000)} Tsd. €` : "gleich"}</td><td>${fmt(s.co2)} t</td></tr>`).join("")}</tbody></table></div>
      <h4>Was die Heizungen im Jahr verbrauchen</h4><div class="tbl"><table class="var plain"><thead><tr><th>Heizung</th><th style="text-align:left">Verbrauch</th><th style="text-align:left">Auslegung</th></tr></thead><tbody>
      ${S.map(s => `<tr><td>${s.label}</td><td style="text-align:left">${Object.entries(s.energy).map(([q, v]) => `${kwh(v)} ${fuel[q]}`).join(", ")}</td><td style="text-align:left;white-space:normal">${s.power ? `Wärmepumpe ${fmt(s.power, 1)} kW, Jahresarbeitszahl ${fmt(s.spf, 1)}, Vorlauf ${fmt(s.theta_v)} °C${s.key === "hybrid" ? `. Sie deckt ${fmt(100 * s.share)} % der Heizwärme, den Rest der Gaskessel` : ""}` : `Heizlast ${fmt(r.phi_HL / 1000, 1)} kW`}</td></tr>`).join("")}</tbody></table></div>
      ${wp || hy ? `<div class="ws-res">${wp ? schema("schema_wp.svg", "Wärmepumpe allein", "Hydraulikschema: Wärmepumpe mit Heizkörpern und Fußbodenheizung, Rohre nach Wassertemperatur gefärbt") : ""}${hy ? schema("schema_hybrid.svg", "Gas-Hybrid: Die Wärmepumpe wärmt vor, der Kessel heizt nach", "Hydraulikschema: kleine Wärmepumpe und Gaskessel hintereinander vor den Heizkörpern, Rohre nach Wassertemperatur gefärbt") : ""}</div>` : ""}
      <p class="note">${val("zu") === "saniert" ? "Die Kosten der Maßnahmen sind nicht dabei. " : ""}Heizwärme ${kwh(r.Q_h)}, Warmwasser pauschal ${kwh(r.Q_w)} im Jahr. Der Verbrauch ist gerechnet, sparsame Bewohner brauchen oft weniger, dann rücken die Heizungen zusammen. Summen ohne Zins, für alle dieselbe Laufzeit. CO₂-Preis nach dem Szenario unter „Kosten über die Jahre“ (${esc($("k-szen").selectedOptions[0].text)}).
      Ein neuer Gaskessel muss ab 2029 einen steigenden Anteil Biogas verbrennen (GModG § 43), angenommen sind dafür 6 ct/kWh Aufpreis. Strom und Fernwärme werden bis 2045 sauberer (Annahme).
      ${val("ht-date") ? `Förderung nach dem KfW-Merkblatt 458 (Stand September 2026) für eine Wohnung, auf höchstens ${eur(r.cap)} Kosten, beim Hybrid nur für den Teil der Wärmepumpe. Ab 2027 bekommen Wärmepumpen von außerhalb der EU 15 Punkte weniger. Der 1. Juli 2027 dafür ist erst ein Entwurf.` : "Ohne Förderung gerechnet."} Mehr in der Hilfe: <a href="hilfe.html#hilfe=w-kessel" data-hilfe="w-kessel">Gas, Hybrid, Pellets, Fernwärme</a> und <a href="hilfe.html#hilfe=w-geld" data-hilfe="w-geld">Kosten und Förderung</a>.</p>`);
    readout($("ht-chart"), a, xs, S.map(s => ({t: s.label, v: s.cumulative.map(v => v / 1000), c: heatColour(s.key)})), i => i ? `nach ${i} ${i === 1 ? "Jahr" : "Jahren"}` : "Anschaffung", "Tsd. €");
  }};

// ---- heat pump and photovoltaics -------------------------------------------------------------------
TOOLS.hp = {title: "Wärmepumpe und PV",
  run: () => ask("heat_pump_check", {...climate(), ...renovated(), power: numOf("hp-kw"), L_W: numOf("hp-lw"), distance: numOf("hp-r"), place: val("hp-pl"), area_type: val("hp-ge"),
    kWp: numOf("hp-pv") || 0, tilt: numOf("hp-ti") ?? 35, azimuth: +val("hp-az"), battery: numOf("hp-ba") || 0, household: numOf("hp-hh") || 0, price: window.HL.price("haus"), feed_in: (numOf("hp-fi") ?? 8) / 100}),
  draw(r) {
    const l = r.line, W = 640, Hh = 260, ym = 1.15 * Math.max(...l.demand, r.power * 1.3), a = axes(W, Hh, l.theta_e[0], 15, 0, ym, "Außentemperatur, °C", "kW", 40);
    const cut = l.capacity.map(v => Math.min(v, ym)), sz = r.sizes, b = axes(W, Hh, sz.kW[0], sz.kW[sz.kW.length - 1], 0, 4.5, "Leistung der Wärmepumpe bei A2/W35, kW", "kWh Wärme je kWh Strom", 40),
      hs = axes(W, Hh, sz.kW[0], sz.kW[sz.kW.length - 1], 0, Math.max(5, 110 * Math.max(...sz.backup)), "Leistung der Wärmepumpe bei A2/W35, kW", "% der Heizwärme", 40);
    const mark = c => r.power >= sz.kW[0] && r.power <= sz.kW[sz.kW.length - 1] ? `<line x1="${c.X(r.power)}" x2="${c.X(r.power)}" y1="24" y2="${Hh - 34}" stroke="var(--ink)" stroke-dasharray="4 3"/><text x="${c.X(r.power) + 5}" y="36" font-size="13" fill="var(--ink)">${numOf("hp-kw") ? "Ihre Leistung" : "Vorschlag"} ${fmt(r.power, 1)} kW</text>` : "";
    const s = r.sound, okS = s.level <= s.night, p = r.pv, mm = Math.max(...p.gen_month, ...p.load_month, 1), bw = (W - 50) / 12, my = v => 200 - v / mm * 180;
    const dot = r.bivalence === null ? "" : (() => { const q = r.phi_HL / 1000 * (15 - r.bivalence) / (15 - l.theta_e[3]); return `<circle cx="${a.X(r.bivalence)}" cy="${a.Y(q)}" r="6" fill="var(--ink)"/><text x="${a.X(r.bivalence)}" y="${a.Y(q) - 30}" text-anchor="middle" font-size="13" fill="var(--ink)" stroke="var(--panel)" stroke-width="4" paint-order="stroke">Bivalenzpunkt ${fmt(r.bivalence, 1)} °C</text>`; })();
    out("hp", `<div class="figs">${fig(fmt(r.power, 1) + " kW", numOf("hp-kw") ? "Ihre Leistung" : "Vorschlag Leistung", `Heizlast ${fmt(r.phi_HL / 1000, 1)} kW`)}${fig(fmt(r.spf_total, 2), "Jahresarbeitszahl", "mit Warmwasser")}${fig(fmt(100 * r.backup_share, 1) + " %", "der Wärme vom Heizstab")}${fig(fmt(r.theta_v) + " °C", "Vorlauf am kältesten Tag", "bestimmt vom Raum " + esc(r.room))}</div>
      <p class="verdict">${r.theta_v > 60 ? "Der Vorlauf ist für eine Wärmepumpe hoch. Größere Heizkörper im genannten Raum oder eine bessere Hülle senken ihn." : r.theta_v > 55 ? "Der Vorlauf liegt an der oberen Grenze. Jedes Kelvin weniger spart etwa 2 % Strom." : "Der Vorlauf passt gut zu einer Wärmepumpe."} Am Nachbarfenster kommen ${fmt(s.level)} dB(A) an, nachts erlaubt sind ${fmt(s.night)} (${esc(s.area_type)}). ${okS ? "Das reicht." : `Zu laut: nötig wären ${fmt(s.min_distance, 1)} m Abstand oder ein leiseres Gerät.`}</p>
      <div class="ws-res"><div><h4>Bedarf und Leistung</h4><svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Wärmebedarf und Leistung der Wärmepumpe">${a.g}<path d="${path(l.theta_e, l.demand, a.X, a.Y)}" fill="none" stroke="var(--brick)" stroke-width="3"/><path d="${path(l.theta_e, cut, a.X, a.Y)}" fill="none" stroke="var(--cold)" stroke-width="3"/>${dot}</svg>
      <p class="legend"><span><i style="background:var(--brick)"></i>Wärmebedarf des Hauses</span><span><i style="background:var(--cold)"></i>Leistung der Wärmepumpe</span></p></div>
      <div><h4>Arbeitszahl beim Heizen je nach Größe des Geräts</h4><svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Arbeitszahl über der Gerätegröße">${b.g}<path d="${path(sz.kW, sz.spf, b.X, b.Y)}" fill="none" stroke="var(--cold)" stroke-width="3"/>${mark(b)}</svg></div>
      <div><h4>Anteil des Heizstabs an der Wärme je nach Größe des Geräts</h4><svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Anteil des Heizstabs über der Gerätegröße">${hs.g}<path d="${path(sz.kW, sz.backup.map(v => 100 * v), hs.X, hs.Y)}" fill="none" stroke="var(--brick)" stroke-width="3"/>${mark(hs)}</svg></div>
      <div><h4>Strombedarf und Solarertrag je Monat, kWh</h4><svg viewBox="0 0 ${W} 226" role="img" aria-label="Strombedarf und Solarertrag je Monat">${MON.map((m, i) => { const x = 40 + i * bw; return `<rect x="${x + 2}" y="${my(p.load_month[i])}" width="${bw / 2 - 3}" height="${200 - my(p.load_month[i])}" fill="var(--cold)"/><rect x="${x + bw / 2}" y="${my(p.gen_month[i])}" width="${bw / 2 - 3}" height="${200 - my(p.gen_month[i])}" fill="#d99a3d"/><text x="${x + bw / 2}" y="218" text-anchor="middle" font-size="13" fill="var(--mute)">${m}</text>`; }).join("")}<text x="0" y="24" font-size="12" fill="var(--mute)">${fmt(mm)}</text><text x="0" y="200" font-size="12" fill="var(--mute)">kWh</text></svg>
      <p class="legend"><span><i style="background:var(--cold)"></i>Bedarf ${kwh(p.demand)}</span><span><i style="background:#d99a3d"></i>Solarertrag ${kwh(p.generation)}</span></p></div>
      <div><h4>So ist die Anlage gedacht (Beispielschema)</h4><img class="schema" src="schema_wp.svg" alt="Hydraulikschema: Wärmepumpe mit Heizkörpern und Fußbodenheizung, Rohre nach Wassertemperatur gefärbt"></div></div>
      <p class="verdict">${p.generation ? `Die Photovoltaik deckt ${fmt(100 * p.autarky)} % des Strombedarfs, ${fmt(100 * p.self_consumption)} % ihres Ertrags bleiben im Haus. Die Stromrechnung mit Haushalt und Wärmepumpe sinkt von ${fmt(p.cost_without)} auf ${fmt(p.cost)} € im Jahr.` : `Haushalt und Wärmepumpe brauchen ${kwh(p.demand)} Strom, das kostet ${fmt(p.cost)} € im Jahr.`}</p>
      <p class="note">Luft-Wasser-Wärmepumpe mit Gütegrad 0,45, kleinste Stufe 30 % der Leistung, höchstens 60 °C Vorlauf, darüber heizt der Heizstab. Der Vorschlag für die Leistung ist in allen Werkzeugen derselbe und gilt für höchstens ${DATA.limits.supply_heat_pump} °C Vorlauf. Braucht das Haus mehr, helfen Heizkörper oder Dämmung, nicht ein größeres Gerät. Heizstrom ${kwh(r.W_heat)}, Warmwasser ${kwh(r.W_dhw)}. In ${fmt(100 * r.cycling_share)} % der Heizstunden taktet das Gerät. Schall als Punktquelle ohne Zuschlag für Töne und ohne andere Quellen, der Schallrechner der Länder ist strenger. Das Schema ist ein Beispiel mit eigenen Zahlen und zeigt nicht dieses Haus.</p>`);
  }};

// ---- heat pump and hydraulic balancing ------------------------------------------------------------------
const FLOOR_IN = {KG: "Keller", EG: "Erdgeschoss", OG: "Obergeschoss", DG: "Dachgeschoss"};
const floorName = f => FLOOR_IN[f] || (f === "0" ? "Erdgeschoss" : /^\d+$/.test(f) ? f + ". Obergeschoss" : f) || "Haus";
// storeys from bottom to top (objects would put names like "0" and "1" first)
const byLevel = z => Object.keys(z).sort((a, b) => z[a] - z[b]);
// storeys of the present house; "" keeps the one of the file
function floorOptions() {
  const h = window.HL.house(), g = h.heating && Array.isArray(h.heating.levels) ? h.heating.levels : [], old = val("hb-fl"), file = h.heating && h.heating.generator;
  $("hb-fl").innerHTML = `<option value="">${file ? `${esc(floorName(file))} (Gebäudedatei)` : "wie im Vorschlag"}</option>` + g.filter(f => f !== file).map(f => `<option value="${esc(f)}">${esc(floorName(f))}</option>`).join("");
  if (g.includes(old)) $("hb-fl").value = old;
}
// section through the house: storeys, unit, risers and emitters in the order of the water
function riserDiagram(r) {
  const gas = r.source === "gas";
  const F = byLevel(r.levels).reverse(), RH = 118, dx = 104, x0 = 172, yOf = f => 30 + F.indexOf(f) * RH;
  const list = r.circuits.flatMap(c => c.strands.map(s => ({c, s, base: s.name.replace(/ (auf|ab)wärts$/, "")})));
  let x = x0, body = "", last = null, start = x0, wide = 0;
  const yu = yOf(r.floor), pipe = (d, col, w) => `<path d="${d}" fill="none" stroke="${col}" stroke-width="${w}"/>`, bad = new Set(r.pipes.map(p => p.emitter));
  const flag = new Set([...r.tight, ...r.loud, ...r.short]);
  let trunk = x0, taken = new Set();
  for (const {c, s, base} of list) {
    const key = c.name + "|" + base;
    const fl = new Set(s.rows.map(t => t.floor));
    if (key !== last || [...fl].some(f => taken.has(f))) { x = start = last === null ? x0 : wide + 34; last = key; taken = fl; }
    else { x = start; for (const f of fl) taken.add(f); }        // up and down share their columns
    let px = start - 26, py = yu, prev = r.floor;
    trunk = Math.max(trunk, px);
    // Tichelmann: the return begins at the first radiator and comes home from the last one in a third pipe
    // one-pipe ring: no return along the way, the same pipe comes home from the last radiator
    const tich = s.layout === "tichelmann" && s.rows.length > 1, ring = s.layout === "einrohr";
    let home = `M${px + 8} ${yu + 1}`;
    // from the main pipe down to the feed of this storey, or straight into the riser
    if (s.rows.length && s.rows[0].floor === r.floor) body += pipe(`M${px} ${yu - 5}V${yu + 12}`, "var(--brick)", 3) + pipe(`M${px + 8} ${yu + 1}V${yu + 22}`, "var(--cold)", 3);
    s.rows.forEach((t, i) => {
      const y = yOf(t.floor), w = Math.max(1.5, t.d / 5), col = bad.has(t.emitter) ? "#c98a00" : "var(--brick)";
      if (i) x += dx;
      // supply on top, return below, both along the ceiling line of the storey
      const cx = x + 30, wr = tich && i ? Math.max(1.5, s.rows[s.rows.length - i].d / 5) : w;     // the Tichelmann return grows
      if (t.floor !== prev) { const rx = i ? cx - dx / 2 - 6 : px; body += pipe(`M${px} ${i ? py + 12 : yu - 5}H${rx}V${y + 12}H${cx - 8}`, col, w) + (ring || tich && !i ? "" : pipe(`M${px + (i ? 16 : 8)} ${i ? py + 22 : yu + 1}H${rx + 8}V${y + 22}H${cx + 8}`, "var(--cold)", wr)); if (tich || ring) home += `${i ? `H${rx + 16}` : ""}V${y + 30}`; }
      else { body += pipe(`M${px} ${y + 12}H${cx - 8}`, col, w) + (ring || tich && !i ? "" : pipe(`M${px + (i ? 16 : 8)} ${y + 22}H${cx + 8}`, "var(--cold)", wr)); if ((tich || ring) && !i) home += `V${y + 30}`; }
      // the radiator on a one-pipe block gives its water back to the supply, which goes on behind it
      body += t.onepipe ? pipe(`M${cx - 8} ${y + 36}V${y + 12}H${cx + 8}V${y + 36}`, "var(--brick)", 2.5) + `<circle cx="${cx}" cy="${y + 12}" r="4.5" fill="var(--panel)" stroke="var(--brick)" stroke-width="2"/>`
        : pipe(`M${cx - 8} ${y + 12}V${y + 36}`, "var(--brick)", 2) + pipe(`M${cx + 8} ${y + 22}V${y + 36}`, "var(--cold)", 2);
      const st = flag.has(t.emitter) ? "#c98a00" : "var(--ink)";
      body += t.underfloor ? `<rect x="${cx - 24}" y="${y + 36}" width="48" height="18" fill="var(--panel)" stroke="${st}" stroke-width="1.6"/><path d="M${cx - 18} ${y + 50}v-9h9v9h9v-9h9v9h9v-9" fill="none" stroke="var(--brick)" stroke-width="1.5"/>`
        : `<rect x="${cx - 24}" y="${y + 36}" width="48" height="18" fill="var(--panel)" stroke="${st}" stroke-width="1.6"/>` + [-12, 0, 12].map(k => `<path d="M${cx + k} ${y + 36}v18" stroke="${st}"/>`).join("");
      body += `<text x="${cx}" y="${y + 68}" text-anchor="middle" font-size="11.5" font-weight="600" fill="var(--ink)">${esc(t.emitter.replace(/^Zimmer /, "").replace(/ Heizkörper$/, " HK"))}</text>
        ${t.sub ? t.sub.map((z, q) => `<text x="${cx}" y="${y + 82 + 14 * q}" text-anchor="middle" font-size="11.5" fill="var(--mute)">${esc(z)}</text>`).join("") : `<text x="${cx}" y="${y + 82}" text-anchor="middle" font-size="11.5" fill="var(--mute)">${fmt(t.flow)} l/h</text>${t.onepipe ? `<text x="${cx}" y="${y + 96}" text-anchor="middle" font-size="11.5" fill="var(--mute)">Hahnblock ${fmt(100 * t.onepipe)} %</text>` : `<text x="${cx}" y="${y + 96}" text-anchor="middle" font-size="11.5" fill="var(--mute)">k<tspan font-size="8.5" dy="2">v</tspan><tspan dy="-2"> ${t.flow ? fmt(t.kv, 2) : "zu"}</tspan></text>`}`}`;
      if (tich && i === s.rows.length - 1) body = pipe(`${home}H${cx + 8}V${y + 22}`, "var(--cold)", Math.max(1.5, s.rows[0].d / 5)) + body;
      if (ring && i === s.rows.length - 1) body = pipe(`${home}H${cx + 32}V${y + 12}H${cx + 8}`, "var(--cold)", w) + body;
      px = cx - 8; py = y; prev = t.floor; wide = Math.max(wide, x + dx);
    });
  }
  const W = Math.max(wide, 420) + 8, Hh = F.length * RH + 24;
  const bands = F.map((f, i) => `<rect x="0" y="${20 + i * RH}" width="${W}" height="${RH}" fill="${i % 2 ? "transparent" : "var(--ink)"}" fill-opacity="0.035"/><path d="M0 ${20 + (i + 1) * RH}H${W}" stroke="var(--mute)" stroke-width="${f === "KG" ? 1 : 2}" stroke-opacity="0.5"/><text x="8" y="${20 + (i + 1) * RH - 8}" font-size="12.5" fill="var(--mute)">${esc(floorName(f))}</text>`).join("");
  const unit = pipe(`M102 ${yu + 24}H112V${yu - 5}H${trunk}`, "var(--brick)", 3) + pipe(`M102 ${yu + 34}H120V${yu + 1}H${trunk + 8}`, "var(--cold)", 3)
    + (r.separator_file ? `<rect x="106" y="${yu - 9}" width="9" height="52" rx="4" fill="var(--panel)" stroke="var(--ink)" stroke-width="1.8"/><text x="128" y="${yu + 58}" text-anchor="middle" font-size="11" fill="var(--mute)">Weiche</text>` : "")
    + `<rect x="36" y="${yu + 2}" width="66" height="58" rx="4" fill="var(--panel)" stroke="var(--ink)" stroke-width="2"/><text x="69" y="${yu + 27}" text-anchor="middle" font-size="12" font-weight="600" fill="var(--ink)">${gas ? "Gas-" : "Innen-"}</text><text x="69" y="${yu + 42}" text-anchor="middle" font-size="12" font-weight="600" fill="var(--ink)">${gas ? "kessel" : "gerät"}</text><text x="69" y="${yu + 76}" text-anchor="middle" font-size="11.5" fill="var(--mute)">${r.flow_circuits === undefined ? "" : fmt(r.flow_circuits) + " l/h"}</text>`;
  return `<div class="tbl"><svg viewBox="0 0 ${W} ${Hh}" style="width:${W}px;max-width:none" role="img" aria-label="Strangschema: ${gas ? "Kessel" : "Innengerät"} im ${esc(floorName(r.floor))}, Heizkörper in der Reihenfolge des Wassers">${bands}${unit}${body}</svg></div>`;
}
// usual values of both generators; what the user typed stays unless it was the usual value of the other one
const HB = {waermepumpe: {dt: "7", h: "4.6", dtHint: "Wärmepumpe meist 5 bis 8", q: "80 je kW", qHint: "Datenblatt der Wärmepumpe", kw: "leer: Vorschlag der Rechnung"},
  gas: {dt: "15", h: "2.5", dtHint: "Heizkörper meist 10 bis 20", q: "keiner", qHint: "nur falls das Datenblatt einen nennt", kw: "leer: Heizlast"}};
function hbSource() {
  const gas = val("hb-src") === "gas", now = HB[gas ? "gas" : "waermepumpe"], old = HB[gas ? "waermepumpe" : "gas"];
  if (val("hb-dt") === old.dt) $("hb-dt").value = now.dt;
  if (val("hb-h") === old.h) $("hb-h").value = now.h;
  const hint = (id, t) => { $(id).parentElement.querySelector("small").textContent = t; };
  hint("hb-dt", now.dtHint); hint("hb-q", now.qHint); hint("hb-kw", now.kw);
  $("hb-q").placeholder = now.q;
  $("hb-l").parentElement.style.display = gas ? "none" : "";
}
$("hb-src").addEventListener("change", hbSource);
// a house whose heat pump was designed and taken over here ("Wärmepumpe auslegen")
const hasPump = () => window.HL.house().start?.heat === "wp";
const pumpPlanned = () => val("zu") === "saniert" && ms.some(m => m.on && m.key === "waermepumpe");
// The forms follow the heat pump of the house: generator, hot water and small levers. The flow
// temperature stays empty (what the rooms need). unit: the unit of the design (power, spread, least flow, head), empty fields are the usual values.
function pumpForms(unit = {}) {
  $("lu-h").value = $("ns-src").value = $("hb-src").value = $("wa-h").value = $("lv-h").value = "waermepumpe";
  hbSource();
  for (const [id, v] of [["hb-tv"], ["hb-kw", unit.power], ["hb-q", unit.flow_min], ["hb-ph"], ["hb-pw"]]) $(id).value = v ?? "";
  $("hb-dt").value = unit.spread ?? HB.waermepumpe.dt; $("hb-h").value = unit.head ?? HB.waermepumpe.h;
}
// another heating chosen for the house: the forms that ask for it follow
window.HL.onHeat = () => {
  const v = window.HL.state().heat === "wp" ? "waermepumpe" : "gas";
  for (const id of ["hb-src", "wa-h", "lv-h", "lu-h", "ns-src"]) if (val(id) !== v) { $(id).value = v; $(id).dispatchEvent(new Event("change", {bubbles: true})); }
};
// the roadmap or the user turned to a heat pump: the balancing goes with it
function pumpFollows() { if (pumpPlanned() && val("hb-src") === "gas") { $("hb-src").value = "waermepumpe"; hbSource(); } }
// what the supply temperature does to the return: less water, colder return
function returnCurve(r) {
  const c = r.curve, W = 640, Hh = 250, n = c.theta_v.length - 1, lo = Math.min(...c.theta_r, r.boiler.dew) - 4, hi = Math.max(...c.theta_r, r.boiler.dew) + 4;
  const a = axes(W, Hh, c.theta_v[0], c.theta_v[n], lo, hi, "Vorlauf am kältesten Tag, °C", "Rücklauf, °C", 52);
  return `<div><h4>Rücklauf über dem Vorlauf</h4><svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Rücklauf zum Kessel über dem Vorlauf">${a.g}<path d="${path(c.theta_v, c.theta_r, a.X, a.Y)}" fill="none" stroke="var(--cold)" stroke-width="3"/><line x1="${a.X(c.theta_v[0])}" x2="${W - 10}" y1="${a.Y(r.boiler.dew)}" y2="${a.Y(r.boiler.dew)}" stroke="var(--brick)" stroke-width="2" stroke-dasharray="6 4"/><text x="${W - 14}" y="${a.Y(r.boiler.dew) + 16}" text-anchor="end" font-size="13" fill="var(--brick)">darunter Brennwert</text></svg>
    <p class="note">Anders als bei der Wärmepumpe schadet etwas mehr Vorlauf dem Kessel kaum: Mit abgeglichenen Ventilen fließt dann weniger Wasser, und es kommt kühler zurück.</p></div>`;
}
// ---- pumps, spread and separator ----
const hbPrice = r => ({heat: window.HL.price(r.source === "gas" ? "gas" : "wp"), power: window.HL.price("haus")});
// the serious ones also stand among the hints of the house; with suggested radiators they say nothing about it
window.HL.toolHints = () => results.hb && !answers.hb.drafted ? window.HINTS.hydraulicHints(answers.hb, hbPrice(answers.hb)).filter(q => q.level !== "tipp") : [];
const PUMP_MODE = {proportional: "Δp-v, variabler Druck", constant: "Δp-c, konstanter Druck", flow: "fester Volumenstrom"};
const PUMP_WHY = {heizkoerper: "Schließen Thermostate, senkt die Pumpe den Druck mit. Das hält die Ventile leise.", fussboden: "Der Druck fällt fast nur in den Fußbodenschleifen ab. Er soll gleich bleiben, wenn andere Räume schließen.",
  einrohr: "Hinter dem Hahnblock muss immer Wasser ankommen. Darum soll der Druck nicht sinken.", geraet: "Die Wärmepumpe braucht jederzeit ihren Mindestvolumenstrom. Ihre Regelung hält Menge oder Spreizung selbst."};
// what the display of a pump shows: least water to all of it
const watts = p => { const a = fmt(p.power_low), b = fmt(p.power); return a === b ? `etwa ${b} W` : `etwa ${a} bis ${b} W`; };
const pumpName = p => p.name === "Gerät" ? "Pumpe im Gerät" : p.name;
// curves of a pump and of the pipes, with the operating points at full flow and at part load
function pumpChart(p) {
  const W = 560, Hh = 250, k = p.head / (p.flow * p.flow), top = Math.max(1.08 * p.size, 1.1 * p.head), end = Math.max(p.curve.flow[p.curve.flow.length - 1], 1.1 * p.flow);
  const a = axes(W, Hh, 0, end, 0, top, "Volumenstrom, l/h", "Förderhöhe, m", 40), low = p.points[p.points.length - 1];
  const pipes = pt => { const kk = pt.head / (pt.flow * pt.flow), q = [...Array(41).keys()].map(i => i / 40 * Math.min(end, Math.sqrt(top / kk))); return [q, q.map(x => kk * x * x)]; };
  const full = pipes(p.points[0]), part = pipes(low), pts = p.mode === "flow" ? p.points.slice(0, 1) : p.points;
  return `<svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Kennlinien von Pumpe und Rohrnetz: ${esc(pumpName(p))}">${a.g}${curve(a, p.curve.flow, p.curve.max, "var(--mute)", 1.5)}${curve(a, ...full, "var(--cold)", 2.5)}${p.mode === "flow" ? "" : curve(a, ...part, "var(--cold)", 2, 'stroke-dasharray="6 4"') + curve(a, p.curve.flow, p.curve.control, "var(--brick)", 3)}
    ${pts.map((q, i) => `<circle cx="${a.X(q.flow)}" cy="${a.Y(q.head)}" r="${i ? 4 : 6}" fill="var(--brick)" stroke="var(--panel)" stroke-width="1.5"/>${i && i < pts.length - 1 ? "" : `<text x="${a.X(q.flow) + 9}" y="${a.Y(q.head) + 18}" font-size="13" font-weight="600" fill="var(--brick)">${fmt(q.power)} W</text>`}`).join("")}</svg>
    <p class="legend">${key("var(--mute)", `größte Leistung einer ${fmt(p.size)}-m-Pumpe`)}${p.mode === "flow" ? "" : key("var(--brick)", "so eingestellt")}${key("var(--cold)", p.mode === "flow" ? "Rohrnetz" : "Rohrnetz, gestrichelt bei einem Viertel des Wassers")}</p>`;
}
// yearly cost of heat and pump over the spread
function spreadChart(r) {
  const pr = hbPrice(r), rows = r.control.spreads.filter(x => x.ok), W = 560, Hh = 250, gas = r.source === "gas";
  if (rows.length < 3) return "";
  const xs = rows.map(x => x.spread), y = rows.map(x => x.energy * pr.heat + x.pumps * pr.power), lo = Math.min(...y), hi = Math.max(...y), pad = Math.max(0.15 * (hi - lo), 5);
  const a = axes(W, Hh, xs[0], xs[xs.length - 1], lo - pad, hi + pad, "Spreizung, K", "€ im Jahr", 52), i = xs.findIndex(x => Math.abs(x - r.spread) < 0.05), max = gas ? 75 : 60, hot = rows.filter(x => x.theta_v > max);
  return `<div><h4>Energiekosten über der Spreizung</h4><svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Kosten für Wärme und Pumpenstrom über der Spreizung">${a.g}${curve(a, xs, y, "var(--brick)", 3)}${xs.map((x, j) => `<circle cx="${a.X(x)}" cy="${a.Y(y[j])}" r="${j === i ? 6.5 : 3.5}" fill="${j === i ? "var(--brick)" : "var(--panel)"}" stroke="var(--brick)" stroke-width="2"/>`).join("")}</svg>
    <p class="note">${gas ? "Beim Brennwertkessel zählt der Rücklauf. Mehr Spreizung heißt weniger Wasser und kühleren Rücklauf, dafür wärmeren Vorlauf." : "Weniger Spreizung erlaubt kühleren Vorlauf, das hebt die Arbeitszahl. Zugleich steigt der Pumpenstrom steil an."} Der volle Punkt ist Ihre Einstellung. Zwischen bestem und schlechtestem Punkt liegen ${fmt(hi - lo)} € im Jahr.${hot.length ? ` ${hot.length === rows.length ? "Alle Punkte brauchen" : `Ab ${fmt(hot[0].spread)} K braucht es`} mehr als ${max} °C Vorlauf.` : ""}${rows.length < r.control.spreads.length ? " Fehlende Werte schafft die Pumpe nicht." : ""}</p></div>`;
}
// efficiency over the water of the generator side of a separator
function separatorChart(r) {
  const s = r.control.separator, W = 560, Hh = 250, gas = r.source === "gas";
  if (!s) return "";
  const u = gas ? 100 : 1, q = s.ratio.map(x => x * s.flow), all = [...s.open, ...s.half].map(x => x * u), pad = gas ? 0.5 : 0.05, a = axes(W, Hh, q[0], q[q.length - 1], Math.min(...all) - pad, Math.max(...all) + pad, `Wasser auf der Seite ${gas ? "des Kessels" : "der Wärmepumpe"}, l/h`, gas ? "Wirkungsgrad, %" : "Arbeitszahl", 52);
  return `<div><h4>Was die Weiche mit ${gas ? "dem Brennwert" : "der Arbeitszahl"} macht</h4><svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="${gas ? "Wirkungsgrad" : "Arbeitszahl"} über dem Volumenstrom vor der Weiche">${a.g}<line x1="${a.X(s.flow)}" x2="${a.X(s.flow)}" y1="24" y2="${Hh - 34}" stroke="var(--mute)" stroke-dasharray="3 4"/>${curve(a, q, s.open.map(x => x * u), "var(--brick)", 3)}${gas ? curve(a, q, s.half.map(x => x * u), "var(--brick)", 2.5, 'stroke-dasharray="6 4"') : ""}</svg>
    <p class="note">Die senkrechte Linie zeigt, was die Heizkreise nehmen. ${gas ? "Rechts davon läuft heißes Wasser ungenutzt durch die Weiche zurück, und der Kessel kondensiert weniger. Gestrichelt: Die Thermostate lassen nur das halbe Wasser durch." : "Links davon mischt sich Rücklauf in den Vorlauf, und die Wärmepumpe muss heißer laufen. Rechts davon bleibt die Arbeitszahl in dieser Rechnung gleich, es kostet aber Pumpenstrom."}</p></div>`;
}
function pumpSection(r) {
  const c = r.control, pr = hbPrice(r), ps = c.pumps, kwhAll = ps.reduce((a, p) => a + p.kwh, 0), main = ps.filter(p => p.circuits.length).sort((a, b) => b.flow - a.flow)[0] || ps[0], hs = window.HINTS.hydraulicHints(r, pr), quiet = ps.find(p => p.valve);
  return `<h4>Heizungspumpe richtig einstellen</h4>
    <div class="tbl"><table class="var"><tr><th>Pumpe</th><th style="text-align:left">Betriebsart</th><th>einstellen auf</th><th>fördert</th><th>Strom im Jahr</th></tr>${ps.map(p => `<tr><td>${esc(pumpName(p))}</td><td style="text-align:left">${PUMP_MODE[p.mode]}</td><td><b>${!p.ok ? "zu schwach" : p.mode === "flow" ? `${fmt(p.flow)} l/h` : `${fmt(p.setting, 1)} m`}</b>${p.ok ? `<br><small>zeigt ${watts(p)}</small>` : ""}</td><td>${fmt(p.flow)} l/h bei ${fmt(p.head, 1)} m</td><td>${p.ok ? `${fmt(p.kwh)} kWh, ${fmt(p.kwh * pr.power)} €` : "–"}</td></tr>`).join("")}</table></div>
    <ul class="verdict">${[...new Set(ps.map(p => p.kind))].map(k => `<li><b>${{heizkoerper: "Heizkörper", fussboden: "Flächenheizung", einrohr: "Hahnblock", geraet: "Wärmepumpe"}[k]}:</b> ${PUMP_WHY[k]}</li>`).join("")}${quiet && quiet.valve.own < quiet.valve.constant - 0.5 ? `<li>Nehmen die Heizkörper nur ein Viertel des Wassers, bleiben mit Δp-v höchstens ${fmt(quiet.valve.own, 1)} kPa an einem Ventil, mit konstantem Druck ${fmt(quiet.valve.constant, 1)} kPa.</li>` : ""}</ul>
    <div class="ws-res"><div><h4>Kennlinien: ${esc(pumpName(main))}</h4>${main.ok ? pumpChart(main) : `<p class="note">Keine übliche Pumpe erreicht diesen Punkt.</p>`}${ps.some(p => p.mode === "proportional") ? `<p class="note">Bei Δp-v gilt der Einstellwert dort, wo die Regelkurve die größte Leistung der Pumpe trifft. Darum ist er höher als die Förderhöhe im Betrieb. Bei einer anderen Pumpengröße verschiebt er sich etwas.</p>` : ""}</div>${spreadChart(r)}${separatorChart(r)}</div>
    <p class="note">Viele Pumpen zeigen ihre Leistung in Watt. Der kleine Wert gilt, wenn die Heizkreise nur ein Viertel des Wassers nehmen, der große am kältesten Tag bei offenen Ventilen. Geschätzt für eine neue Hocheffizienzpumpe, ältere brauchen für dieselbe Förderhöhe mehr. Eingestellt wird nach Metern, die Watt dienen zum Vergleichen: Zeigt eine neue Pumpe bei offenen Ventilen deutlich mehr an, ist sie wohl zu stark eingestellt.</p>
    ${hs.map(q => `<details class="hw ${q.level}"${q.level === "tipp" ? "" : " open"} style="margin-top:10px"><summary>${esc(q.title)}<br><small>${window.HINTS.NAME[q.level]}</small></summary><div>${window.HL.hintBody(q)}</div></details>`).join("")}
    <p class="note">Strom für ${fmt(c.hours)} Heizstunden mit dem Lastprofil der EU-Verordnung 641/2009 (44 % der Zeit nur ein Viertel des Wassers) und neuen Pumpen, zusammen ${fmt(kwhAll)} kWh. ${r.source === "gas" ? "Der Wirkungsgrad ist eine Obergrenze ohne Bereitschaftsverluste." : "Die Arbeitszahl folgt hier nur dem Vorlauf, ohne Heizstab, Takten und Warmwasser."} Im Sommer soll die Regelung die Heizkreispumpen abschalten. Wird nach dem Einstellen ein Raum nicht warm, zuerst entlüften und das Ventil prüfen, dann die Pumpe um 0,2 bis 0,3 m höher stellen.</p>`;
}
TOOLS.hb = {title: "Hydraulischer Abgleich",
  async run() {
    // no radiators in the file: calculate with the draft of the form instead of stopping
    const draft = hasCircuits() ? null : await window.HL.heatingDraft();
    const r = await ask("heat_pump_circuits", {...climate(), ...renovated(), source: val("hb-src"), floor: val("hb-fl") || null, power: numOf("hb-kw"), spread: numOf("hb-dt") ?? 7, theta_v: numOf("hb-tv"),
    flow_min: numOf("hb-q"), head: numOf("hb-h"), line_length: val("hb-src") === "gas" ? null : numOf("hb-l"), pump_head: numOf("hb-ph"), pump_power: numOf("hb-pw")}, draft?.text);
    return {...r, drafted: !!draft, own: !!draft?.own, text: draft?.text ?? null};
  },
  draw(r) {
    const gas = r.source === "gas", b = r.boiler, dev = gas ? "der Kessel" : "die Wärmepumpe", okT = r.theta_v <= (gas ? 75 : 60);
    const much = gas && !r.separator_file && r.flow_circuits > r.flow_max, okQ = (!r.separator || r.separator_file) && !much, okP = r.dp_needed <= r.dp_available, names = a => a.map(esc).join(", ");
    const c = r.curve, W = 640, Hh = 250, ym = 1.15 * Math.max(...c.flow, r.flow_min), a = axes(W, Hh, c.theta_v[0], c.theta_v[c.theta_v.length - 1], 0, ym, "Vorlauf am kältesten Tag, °C", "l/h", 52);
    const here = r.floors.find(f => f.floor === r.floor), best = r.floors.reduce((p, q) => q.head < p.head ? q : p), high = r.floors.reduce((p, q) => q.head > p.head ? q : p);
    const up = r.circuits.flatMap(k => k.strands.flatMap(s => s.rows)).filter(t => t.flow > 0), bu = up.reduce((m, t) => Math.max(m, Math.abs(t.buoyancy)), 0);
    const todo = [];
    const rings = r.circuits.flatMap(k => k.strands.filter(s => s.ring).map(s => ({s, tv: k.theta_v}))), onlyRings = rings.length > 0 && r.circuits.every(k => k.strands.every(s => s.ring));
    const all = r.circuits.flatMap(k => k.strands.filter(s => !s.ring).map(s => s.rows)), blocks = all.flatMap(rows => rows.map((t, i) => ({t, rest: rows.slice(i + 1)})).filter(x => x.t.onepipe));
    if (r.separator_file) todo.push(`Die Weiche trennt das Gerät von den Heizkreisen. Diese nehmen ${fmt(r.flow_circuits)} l/h, und so viel muss auch das Gerät fördern. ${r.theta_mixed < r.theta_v - 0.15 ? `Läuft es nur mit ${gas && !r.flow_min ? "der Nennumlaufmenge (20 K Spreizung)" : "seinem Mindestvolumenstrom"} von ${fmt(r.flow_unit)} l/h, mischt sich Rücklauf in den Vorlauf: Hinter der Weiche bleiben ${fmt(r.theta_mixed, 1)} statt ${fmt(r.theta_v, 1)} °C.` : `${gas && !r.flow_min ? "Seine Nennumlaufmenge" : "Sein Mindestvolumenstrom"} von ${fmt(r.flow_unit)} l/h reicht dafür.`}`);
    for (const {s, tv} of rings) {
      const last = s.rows[s.rows.length - 1];
      todo.push(`${esc(s.name)} ist ein Einrohrring: Alle Heizkörper hängen nacheinander am selben Wasser, ${fmt(s.ring.flow)} l/h. Es startet mit ${fmt(tv, 1)} °C, bei ${esc(last.emitter)} am Ende kommen noch ${fmt(last.theta_v, 1)} °C an, zurück gehen ${fmt(s.ring.theta_r, 1)} °C. Der Ring braucht ${fmt(s.ring.dp)} kPa Druck.`);
    }
    if (rings.length) todo.push(`Bei einer Einrohrheizung zählt die Spreizung doppelt: Weniger Spreizung hält die letzten Räume warm, braucht aber mehr Wasser und viel mehr Pumpendruck. Oft hilft am meisten ein größerer Heizkörper am Ende des Rings.`);
    for (const {t, rest} of blocks) {
      const hot = rest.filter(q => q.phi_out > 1.05 * q.phi + 5), tv = rest[0].theta_v;
      todo.push(`Am Hahnblock von ${esc(t.emitter)} fließen höchstens ${fmt(100 * t.onepipe)} % des Wassers durch den Heizkörper. Dahinter kommen nur noch ${fmt(tv, 1)} °C an.${hot.length ? ` Damit ${esc(t.emitter)} warm wird, muss mehr Wasser durch den Strang, als die Räume dahinter brauchen. ${names(hot.map(q => q.emitter))} geben dann mehr Wärme ab als nötig. Schließen dort die Thermostate, wird es in ${esc(t.emitter)} zu kalt.` : ""}`);
    }
    if (gas) todo.push(r.theta_r_hp <= b.dew ? `Der Rücklauf ist selbst am kältesten Tag mit ${fmt(r.theta_r_hp, 1)} °C kühl genug für den Brennwert. Unter etwa ${fmt(b.dew)} °C kondensiert Wasserdampf aus dem Abgas und gibt seine Wärme ab.`
      : b.theta_e === null ? `Mit ${fmt(r.theta_r_hp, 1)} °C ist der Rücklauf den ganzen Winter zu warm für den Brennwert. Dafür müsste er unter etwa ${fmt(b.dew)} °C liegen. Größere Heizkörper oder eine gedämmte Hülle senken ihn.`
      : `Am kältesten Tag ist der Rücklauf mit ${fmt(r.theta_r_hp, 1)} °C zu warm für den Brennwert, er müsste unter etwa ${fmt(b.dew)} °C liegen. Ab ${fmt(b.theta_e)} °C draußen reicht es. ${b.condensing > 0.95 ? "Fast die ganze Wärme des Jahres fällt" : `Rund ${fmt(100 * b.condensing)} % der Wärme des Jahres fallen`} also mit Kondensation an. Je kühler der Rücklauf, desto mehr bringt sie.`);
    if (much) todo.push(`Die Heizkreise nehmen ${fmt(r.flow_circuits)} l/h. Durch ein Wandgerät dieser Größe passen etwa ${fmt(r.flow_max)} l/h. Mit mehr Spreizung oder etwas mehr Vorlauf sinkt die Menge und auch der Rücklauf. Eine Weiche ginge auch, sie kann aber den Rücklauf anheben.`);
    else if (!okQ) todo.push(`Die Heizkreise nehmen am kältesten Tag nur ${fmt(r.flow_circuits)} l/h, ${dev} braucht mindestens ${fmt(r.flow_min)} l/h. Dafür gibt es drei Wege: einen Trennspeicher oder eine hydraulische Weiche, einige Ventile weiter offen als für den Raum nötig, oder größere Heizkörper und dafür weniger Vorlauf.`);
    else if (gas && !r.separator_file && !r.flow_min) todo.push(`Durch den Kessel fließen am kältesten Tag ${fmt(r.flow_circuits)} l/h, bis etwa ${fmt(r.flow_max)} l/h kommt er ohne Weiche aus. Schließen viele Thermostate, hält bei Wandgeräten meist ein eingebautes Überströmventil das Wasser in Bewegung. Steht im Datenblatt ein Mindestvolumenstrom, oben eintragen.`);
    else if (!r.separator_file) todo.push(`Das Wasser reicht am kältesten Tag: ${fmt(r.flow_circuits)} l/h bei mindestens ${fmt(r.flow_min)} l/h. ${onlyRings ? "In den Einrohrringen fließt es auch weiter, wenn Thermostate schließen." : "Schließen Thermostatventile, wird es weniger. Deshalb sollten genug Heizkörper immer offen bleiben."}`);
    if (gas && r.spread_circuits > r.spread + 1) todo.push(`Rechnerisch kühlt das Wasser um ${fmt(r.spread_circuits, 1)} K ab, mehr als die gewünschten ${fmt(r.spread, 1)} K. Dem Brennwert hilft das. Manche Kessel begrenzen die Spreizung, die Grenze steht im Datenblatt.`);
    else if (okQ && !gas && r.spread_circuits > r.spread + 1) todo.push(`Rechnerisch kühlt das Wasser um ${fmt(r.spread_circuits, 1)} K ab, gewünscht sind ${fmt(r.spread, 1)} K. Heizkörper mit Reserve brauchen wenig Wasser. Ob das Gerät diese Spreizung mitmacht, steht im Datenblatt. Für ${fmt(r.spread, 1)} K wären es ${fmt(r.flow_design)} l/h.`);
    if (!okP) todo.push(`Die Pumpe des Geräts schafft ${fmt(r.dp_available)} kPa, nötig sind ${fmt(r.dp_needed)} kPa. Dann helfen ${gas ? "eine Weiche" : "ein Trennspeicher"} mit eigener Heizkreispumpe, dickere Rohre oder ${rings.length ? "mehr Spreizung und dafür wärmerer Vorlauf" : "etwas mehr Vorlauf"}.`);
    if (r.pipes.length) { const p = r.pipes.reduce((m, q) => q.R > m.R ? q : m); todo.push(`Eng sind ${r.pipes.length} Rohrstücke, am engsten das vor ${esc(p.emitter)} (${fmt(p.d)} mm innen, ${fmt(p.flow)} l/h, ${fmt(p.R)} Pa je Meter). Üblich sind höchstens 150 Pa je Meter.`); }
    if (r.loud.length) todo.push(`Diese Ventile müssen mehr als 20 kPa abbauen und könnten pfeifen: ${names(r.loud)}. Ein Differenzdruckregler am Strang oder Ventile mit eigenem Durchflussregler beheben das.`);
    if (r.tight.length) todo.push(`Kaum einstellbar, weil fast kein Wasser nötig ist: ${names(r.tight)}.`);
    if (r.short.length) todo.push(`Bei diesem Vorlauf zu klein: ${names(r.short)}.`);
    if (r.cold_rooms.length) todo.push(`Ohne Heizkörper: ${r.cold_rooms.map(x => `${esc(x.room)} (${fmt(x.phi)} W)`).join(", ")}. Diese Wärme fehlt in der Rechnung, sie müsste aus den Nachbarräumen kommen.`);
    if (!okT) todo.push(`${fmt(r.theta_v)} °C Vorlauf sind ${gas ? "auch für einen Brennwertkessel viel" : "für die meisten Wärmepumpen zu viel"}. Erst Hülle oder Heizkörper verbessern, zuerst in ${esc(r.room)}.`);
    const where = r.floors.length < 2 ? "" : (high.head - best.head < 0.15 ? `In diesem Haus macht das Geschoss für die Heizkreise wenig aus.` : `Am wenigsten Druck brauchen die Heizkreise mit dem Gerät im ${esc(floorName(best.floor))} (${fmt(best.head, 1)} m), am meisten im ${esc(floorName(high.floor))} (${fmt(high.head, 1)} m).`);
    out("hb", `${r.drafted ? `<p class="note"><b>Gerechnet mit ${r.own ? "den Angaben aus dem Formular" : "vorgeschlagenen Heizkörpern"}.</b> In der Gebäudedatei stehen noch keine. ${r.own ? "Speichern Sie sie im Formular, dann gehören sie zum Haus." : "Tragen Sie Ihre eigenen im Formular „Heizkörper und Stränge“ ein, dann gelten die Einstellwerte für Ihr Haus."}</p><p><button type="button" id="hb-form">Heizkörper eintragen</button></p>` : ""}<div class="figs">${fig(fmt(r.theta_v, 1) + " °C", "Vorlauf am kältesten Tag", r.theta_v > r.theta_need + 0.05 ? `nötig wären ${fmt(r.theta_need, 1)} °C (${esc(r.room)})` : r.theta_v < r.theta_need - 0.05 ? `zu wenig, ${esc(r.room)} braucht ${fmt(r.theta_need, 1)} °C` : "bestimmt vom Raum " + esc(r.room))}${fig(fmt(r.theta_r_hp, 1) + " °C", `Rücklauf ${gas ? "zum Kessel" : "zur Wärmepumpe"}`, gas ? `Brennwert unter ${fmt(b.dew)} °C` : r.separator && r.flow_min > r.flow_circuits ? `mit ${r.separator_file ? "Weiche" : "Trennspeicher"} gemischt` : "")}${fig(fmt(r.flow_circuits) + " l/h", "nehmen die Heizkreise", gas ? `Kessel mit ${fmt(r.power, 1)} kW: höchstens etwa ${fmt(r.flow_max)} l/h` : `Wärmepumpe mit ${fmt(r.power, 1)} kW: mindestens ${fmt(r.flow_min)} l/h`)}${fig(fmt(r.dp_needed) + " kPa", `muss ${gas ? "seine" : "ihre"} Pumpe schaffen`, `verfügbar ${fmt(r.dp_available)} kPa`)}${gas ? fig(fmt(100 * b.eta_year) + " %", "Wirkungsgrad übers Jahr", `Obergrenze, bezogen auf den Heizwert`) : ""}</div>
      <p>${badge(okQ, much ? "zu viel Wasser für den Kessel" : okQ ? "Volumenstrom passt" : "zu wenig Volumenstrom")} ${badge(okP, okP ? "Pumpe reicht" : "Pumpe zu schwach")} ${badge(okT, okT ? "Vorlauf möglich" : "Vorlauf zu hoch")} ${badge(!r.pipes.length, r.pipes.length ? "Rohre eng" : "Rohre weit genug")}${gas ? " " + badge(b.condensing >= 0.5, r.theta_r_hp <= b.dew ? "Brennwert den ganzen Winter" : b.condensing > 0.95 ? "Brennwert außer an sehr kalten Tagen" : b.condensing > 0 ? `Brennwert für ${fmt(100 * b.condensing)} % der Wärme` : "kein Brennwert") : ""}</p>
      <ul class="verdict">${todo.map(t => `<li>${t}</li>`).join("")}</ul>
      <h4>Strangschema mit dem ${gas ? "Kessel" : "Innengerät"} im ${esc(floorName(r.floor))}</h4>${riserDiagram(r)}
      <p class="legend"><span><i style="background:var(--brick)"></i>Vorlauf</span><span><i style="background:var(--cold)"></i>Rücklauf</span><span><i style="background:#c98a00"></i>enges Rohr oder kritisches Ventil</span></p>
      ${pumpSection(r)}
      <div class="ws-res" style="margin-top:22px">${gas ? returnCurve(r) : `<div><h4>Wasser der Heizkreise über dem Vorlauf</h4><svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Volumenstrom der Heizkreise über dem Vorlauf">${a.g}<path d="${path(c.theta_v, c.flow, a.X, a.Y)}" fill="none" stroke="var(--cold)" stroke-width="3"/><line x1="${a.X(c.theta_v[0])}" x2="${W - 10}" y1="${a.Y(r.flow_min)}" y2="${a.Y(r.flow_min)}" stroke="var(--brick)" stroke-width="2" stroke-dasharray="6 4"/><text x="${W - 14}" y="${a.Y(r.flow_min) - 7}" text-anchor="end" font-size="13" fill="var(--brick)">braucht die Wärmepumpe</text></svg></div>`}
      <div><h4>Wo ${gas ? "der Kessel" : "das Innengerät"} steht</h4><div class="tbl"><table class="var"><tr><th>Geschoss</th><th>Heizkreise</th><th>Pumpe gesamt</th><th>engstes Rohr</th>${gas ? "" : "<th>Leitung außen</th>"}</tr>${r.floors.map(f => `<tr${f.floor === r.floor ? ' style="font-weight:600"' : ""}><td>${esc(floorName(f.floor))}</td><td>${fmt(f.head, 1)} m</td><td>${fmt(f.dp_needed)} kPa</td><td>${fmt(f.R)} Pa/m</td>${gas ? "" : `<td>${fmt(f.line_length, 1)} m</td>`}</tr>`).join("")}</table></div>
      <p class="note">${where} Die Höhe selbst kostet die Pumpe nichts, weil der Kreis geschlossen ist: Das Wasser im Rücklauf wiegt fast so viel wie das im Vorlauf. Es zählen die Wege${gas ? " und die Rohre am neuen Anschluss" : ", die Rohre am neuen Anschluss und die Leitung zum Außengerät"}. Der Auftrieb des warmen Wassers beträgt hier höchstens ${fmt(bu)} Pa, an den Ventilen fallen mindestens 5.000 Pa ab.</p></div></div>
      <details class="ventile"><summary>Einstellwerte aller Ventile</summary><div class="tbl"><table class="var"><tr><th>Heizkörper</th><th style="text-align:left">Strang</th><th>Wärme</th><th>Rücklauf</th><th>Volumenstrom</th><th>am Ventil</th><th>k<sub>v</sub>, m³/h</th></tr>${r.circuits.flatMap(k => k.strands.flatMap(s => s.rows.map(t => `<tr><td>${esc(t.emitter)}</td><td style="text-align:left">${esc(s.name)}</td><td>${fmt(t.phi)} W</td><td>${fmt(t.theta_r, 1)} °C</td><td>${fmt(t.flow)} l/h</td><td>${fmt(t.dp_valve, 1)} kPa</td><td>${t.onepipe ? "Hahnblock" : fmt(t.kv, 3)}</td></tr>`))).join("")}</table></div>
      <p class="note">${r.circuits.map(k => `${esc(k.name)}: ${fmt(k.theta_v, 1)} °C, ${fmt(k.flow)} l/h, ${fmt(k.head, 1)} m${k.mixed ? ", eigene Pumpe hinter dem Mischer" : ""}`).join("; ")}. Die Voreinstellung steht in der Tabelle des Ventilherstellers beim k<sub>v</sub>-Wert.</p></details>
      <p class="note">${here && r.floor !== r.floor_file ? `In der Gebäudedatei beginnen die Stränge im ${esc(floorName(r.floor_file))}. Für das ${esc(floorName(r.floor))} bleiben die Rohre liegen, das Gerät wird dort an die Stränge angeschlossen.` : r.drafted ? "Die Lage der Stränge ist ein Vorschlag." : "Die Stränge stehen so in der Gebäudedatei."} Abgleich nach Verfahren B für den kältesten Tag. Vordruck ${fmt(r.pressure.precharge, 1)} bar, kalt füllen auf ${fmt(r.pressure.fill, 1)} bar. ${gas ? "Der Wirkungsgrad gilt für gleitenden Vorlauf nach Heizkurve und abgeglichene Ventile, ohne Bereitschaftsverluste und Warmwasser; in der Praxis sind es meist 2 bis 4 Prozentpunkte weniger. Vorplanung mit typischen Werten: Warmwasser, Abgasweg und Kondensat prüft der Fachbetrieb." : `Leitung nach außen mit ${fmt(r.line_d)} mm innen, nur bei Monoblock-Geräten fließt dort Heizwasser. Vorplanung mit typischen Werten: Warmwasser, Abtauvolumen und Kondensat prüft der Fachbetrieb.`}</p>`);
  }};

// ---- a heat pump with little work ------------------------------------------------------------------------
const eur = x => fmt(x) + " €", plural = (n, one, many) => `${fmt(n)} ${n === 1 ? one : many}`;
const TODO = {frei: "frei räumen", tausch: "tauschen, gleicher Platz", breiter: "tauschen, breiter", staerker: "tauschen, stärker"};
const work = d => d.rooms.flatMap(q => q.emitters.filter(e => e.action !== "bleibt").map(e => ({...e, room: q.room})));
// price of a new heating and its subsidy as entered in "Heizungen im Vergleich"
const deviceCosts = k => Object.fromEntries([["invest", numOf("ht-inv-" + k)], ["maintenance", numOf("ht-m-" + k)]].filter(([, v]) => v !== null));
const funding = () => ({subsidy: val("ht-date") !== "", date: val("ht-date") || "2027-03-01", taxable_income: val("ht-inc") ? +val("ht-inc") : null, owner_occupier: $("ht-own").checked, replaces_fossil: $("ht-old").checked, eu_heat_pump: $("ht-eu").checked});
// what a design asks for, in a few words
const wayWords = t => [t.changes.some(c => c.kind === "hahnblock") && "Hahnblock ausbauen", t.changes.some(c => c.kind === "weiche") && "Weiche ändern", t.new_length && `${fmt(t.new_length)} m andere Rohrwege`, !t.changes.some(c => c.kind !== "still") && "Rohre umhängen"].filter(Boolean);
function effort(d) {
  const w = work(d), n = w.filter(e => e.action !== "frei").length, m = d.pipes.reduce((a, p) => a + p.length, 0);
  const t = [n && `${plural(n, "Heizkörper", "Heizkörper")} tauschen`, w.length > n && `${fmt(w.length - n)} frei räumen`, m && `${fmt(m)} m ${d.topology ? "dickere" : "neue"} Rohre`, ...(d.topology ? wayWords(d.topology) : []), ["menge", "druck"].includes(d.separator) && "Trennspeicher"].filter(Boolean);
  return t.length ? t.join(", ") : "nur abgleichen";
}
const wpaMark = (d, r) => d.tags.map(t => `<span class="badge ok" style="display:inline-block">${t === "klein" ? `kleinster Eingriff für ${fmt(r.theta_max)} °C` : "auf Dauer am günstigsten"}</span>`).join(" ");
// extra investment against saved electricity, over the supply temperature
function effortChart(r) {
  const D = [...r.designs].sort((a, b) => b.theta_v - a.theta_v), base = r.designs[0], W = 640, Hh = 260;
  if (D.length < 3) return "";
  const xs = D.map(d => d.theta_v), extra = D.map(d => d.invest - base.invest), saved = D.map(d => (base.running - d.running) * r.years), lo = Math.min(0, ...saved), a = axes(W, Hh, Math.floor(xs[xs.length - 1]), Math.ceil(xs[0]), lo, 1.12 * Math.max(...extra, ...saved, 1), "Vorlauf am kältesten Tag, °C", "€", 58);
  const dots = (v, c) => v.map((y, i) => `<circle cx="${a.X(xs[i])}" cy="${a.Y(y)}" r="${D[i].tags.length ? 6 : 3.5}" fill="${c}"/>`).join("");
  return `<div><h4>Lohnt sich kühleres Wasser?</h4><svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Mehrkosten und gesparter Strom über dem Vorlauf">${a.g}${curve(a, xs, extra, "var(--brick)", 3)}${curve(a, xs, saved, "var(--cold)", 3)}${dots(extra, "var(--brick)")}${dots(saved, "var(--cold)")}</svg>
    <p class="legend">${key("var(--brick)", "kostet mehr als die kleinste Lösung")}${key("var(--cold)", `spart in ${fmt(r.years)} Jahren Strom`)}</p>
    <p class="note">Liegt die rote Linie über der blauen, holt der gesparte Strom die Kosten in dieser Zeit nicht herein. Große Punkte sind die beiden Vorschläge.</p></div>`;
}
const wpaDiagram = (r, d) => {
  const w = Object.fromEntries(work(d).map(e => [e.name, e])), short = t => t.replace(/ × /, "×").replace(/ mm/, "").replace("mindestens", "mind.").replace(/ \(75.*$/, "");
  return riserDiagram({source: "waermepumpe", levels: r.levels, floor: d.floor, separator_file: !!d.separator, flow_circuits: d.flow_circuits, pipes: [...d.pipes, ...(d.topology ? d.topology.touched : []).map(emitter => ({emitter}))], tight: Object.keys(w), loud: [], short: [],
    circuits: d.circuits.map(c => ({...c, strands: c.strands.map(s => ({...s, rows: s.rows.map(t => w[t.emitter] ? {...t, sub: [short(w[t.emitter].new), `${fmt(t.flow)} l/h`]} : t)}))}))});
};
function wpaDetail(r, i) {
  const d = r.designs[i], w = work(d), li = [], names = a => a.map(esc).join(", "), swap = w.filter(e => e.action !== "frei"), free = w.filter(e => e.action === "frei"), bath = d.rooms.find(q => q.gap);
  if (free.length) li.push(`<b>Frei räumen, kostet nichts:</b> Verkleidung oder Möbel weg bei ${names(free.map(e => e.name))}.`);
  if (swap.length) li.push(`<b>${plural(swap.length, "Heizkörper", "Heizkörper")} tauschen</b> (${eur(d.items.heizkoerper)}): ${swap.map(e => `${esc(e.name)} gegen ${esc(e.new)}`).join("; ")}.`);
  const long = swap.filter(e => e.longer);
  if (long.length) li.push(`<b>Statt des dickeren Typs geht auch ein längerer Heizkörper,</b> wenn an der Wand Platz ist: ${long.map(e => `${esc(e.name)} mit ${esc(e.longer.new)} (${eur(e.longer.cost)} statt ${eur(e.cost)})`).join("; ")}. Er leistet mindestens so viel; der versetzte Anschluss ist eingerechnet.`);
  if (!swap.length) li.push(`<b>Alle Heizkörper bleiben.</b> ${d.theta_v > r.theta_max + 0.5 ? "Dafür braucht es wärmeres Wasser als gewünscht." : "Sie sind groß genug."}`);
  if (bath) li.push(`<b>Im ${esc(bath.room)} geht es auch elektrisch:</b> Bleibt dort der alte Heizkörper, fehlen am kältesten Tag ${fmt(bath.gap)} W. Ein Heizstab im Handtuchheizkörper oder eine Infrarotheizung kann das übernehmen und läuft nur an kalten Tagen.`);
  if (d.topology) li.push(`<b>Heizkörper anders anschließen</b> (${eur(d.topology.cost)}, experimentell), ${fmt(100 * d.topology.kept)} % der alten Rohre bleiben:<ul>${d.topology.changes.map(c => `<li><b>${esc(c.title)}</b>${c.cost ? ` (${eur(c.cost)})` : ""}: ${esc(c.text)}</li>`).join("")}</ul>`);
  li.push(d.pipes.length ? `<b>Engstellen im Rohrnetz beseitigen</b> (${eur(d.items.rohr)}): ${d.pipes.map(p => `vor ${esc(p.emitter)} ${fmt(p.length, 1)} m mit ${fmt(p.new)} statt ${fmt(p.old)} mm innen`).join("; ")}.`
    : `<b>Die ${d.topology ? "übrigen " : ""}Rohre bleiben.</b>${d.narrow.length ? ` Etwas eng, aber noch leise genug: vor ${names(d.narrow.map(p => p.emitter))}.` : ""}`);
  if (d.separator === "vorhanden" && !d.topology?.changes.some(c => c.kind === "weiche")) li.push(`<b>Die Weiche bleibt.</b> Das Gerät muss mindestens die ${fmt(d.flow_circuits)} l/h der Heizkreise fördern, sonst mischt sich Rücklauf in den Vorlauf.`);
  else if (d.separator && d.separator !== "vorhanden") li.push(`<b>Trennspeicher mit eigener Heizkreispumpe</b> (${eur(d.items.speicher)}): ${d.separator === "menge" ? `Die Heizkreise nehmen ${fmt(d.flow_circuits)} l/h, das Gerät braucht mindestens ${fmt(d.flow_min)} l/h.` : "Die Pumpe im Gerät schafft den Druckverlust der Heizkreise nicht."}`);
  else if (!d.separator) li.push(`<b>Keine Weiche, kein Trennspeicher.</b> Das Gerät braucht mindestens ${fmt(d.flow_min)} l/h, die Heizkreise nehmen ${fmt(d.flow_circuits)} l/h.${!d.keep_open ? "" : d.keep_open.length > d.rooms.flatMap(q => q.emitters).length / 2 ? ` Schließen Thermostate, wird es knapp: Fast alle müssten weit offen bleiben. Soll jeder Raum einzeln geregelt werden, gehört doch ein Trennspeicher dazu (etwa ${eur(r.costs.speicher)}).` : ` Damit es auch bei mildem Wetter reicht, bleiben diese Heizkörper ohne Thermostat offen: ${names(d.keep_open)}.`}`);
  for (const m of d.mixers) li.push(m.needed ? `<b>Mischer für ${esc(m.name)} bleibt.</b> Dort sind höchstens ${fmt(m.theta_v)} °C erlaubt.` : `<b>Den Mischer für ${esc(m.name)} braucht es nicht mehr:</b> Alles läuft mit fast derselben Temperatur.`);
  if (!d.mixers.length) li.push("<b>Kein Mischer:</b> Alle Heizflächen bekommen dasselbe Wasser.");
  if (d.controllers.length) li.push(`<b>Differenzdruckregler</b> (${eur(d.items.druckregler)}) an ${names(d.controllers)}, sonst können Ventile pfeifen.`);
  li.push(`<b>Hydraulischer Abgleich</b> (${eur(d.items.abgleich)}), Pflicht für die Förderung. Ventilwerte und Pumpeneinstellung rechnet nach dem Übernehmen das Werkzeug „Hydraulischer Abgleich“.`);
  if (d.tight.length) li.push(`Kaum einstellbar, weil fast kein Wasser nötig ist: ${names(d.tight)}.`);
  const weak = d.spf_total < r.spf_min;
  return `<h4>Das ist zu tun: ${effort(d)} ${wpaMark(d, r)}</h4>
    <div class="figs">${fig(eur(d.invest), "Umbau ohne Wärmepumpe", "vor Förderung")}${fig(fmt(d.theta_v) + " °C", "Vorlauf am kältesten Tag", "bestimmt vom Raum " + esc(d.room))}${fig(fmt(d.spf_total, 1), "Jahresarbeitszahl", "mit Warmwasser")}${fig(eur(d.running), "Heizstrom im Jahr", `${eur(d.total)} in ${fmt(r.years)} Jahren mit Umbau`)}${fig(eur(d.device.net), "Umbau und Wärmepumpe", d.device.subsidy ? `nach ${eur(d.device.subsidy)} Förderung` : "ohne Förderung")}</div>
    <p class="note">Die Wärmepumpe selbst ist mit ${eur(d.device.invest)} angesetzt. Preis und Förderung stehen in <a href="#t-heat">Heizungen im Vergleich</a>.</p>
    <ul class="verdict">${li.map(t => `<li>${t}</li>`).join("")}</ul>
    ${weak ? `<p class="note"><b>Förderung prüfen:</b> Die KfW verlangt rechnerisch eine Jahresarbeitszahl von mindestens ${fmt(r.spf_min, 1)}. Hier sind es ${fmt(d.spf_total, 2)}, gerechnet mit ${r.unit ? "den Prüfwerten des Geräts" : "einem mittleren Gerät und vorsichtigem Gütegrad. Viele heutige Geräte liegen darüber"}. Das zeigt der JAZ-Rechner des Bundesverbands Wärmepumpe mit den Daten des Geräts.</p>` : ""}
    <h4>Strangschema nach dem Umbau</h4>${wpaDiagram(r, d)}
    <p class="legend">${key("var(--brick)", "Vorlauf")}${key("var(--cold)", "Rücklauf")}${key("#c98a00", "hier ändert sich etwas")}</p>${d.topology?.changes.some(c => ["neu", "still"].includes(c.kind)) ? window.HL.topologyPlans({...r.topology, levels: r.levels}, d.topology) : ""}
    <div class="ws-res"><div><h4>Raum für Raum</h4><div class="tbl"><table class="var"><tr><th>Raum</th><th>Heizlast</th><th>braucht heute</th><th>nachher</th><th style="text-align:left">Eingriff</th></tr>${d.rooms.map(q => { const c = q.emitters.filter(e => e.action !== "bleibt"); return `<tr><td>${esc(q.room)}</td><td>${fmt(q.phi)} W</td><td>${fmt(q.theta_before)} °C</td><td>${fmt(q.theta_after)} °C</td><td style="text-align:left;white-space:normal">${c.length ? c.map(e => `${esc(e.name)}: ${TODO[e.action]}${e.action === "frei" ? "" : `, ${esc(e.new)}${e.longer ? `, oder länger: ${esc(e.longer.new)}` : ""}`}`).join("<br>") : "bleibt"}</td></tr>`; }).join("")}</table></div></div>
    <div><h4>So wird das Gerät eingestellt</h4><div class="tbl"><table class="var"><tr><th>Draußen</th>${d.curve.theta_e.map(t => `<td>${fmt(t)} °C</td>`).join("")}</tr><tr><th>Vorlauf</th>${d.curve.theta_v.map(t => `<td><b>${fmt(t)} °C</b></td>`).join("")}</tr></table></div>
      <p class="note">Das ist die Heizkurve. Spreizung ${fmt(d.spread)} K, das Gerät fördert ${fmt(d.pump.flow)} l/h${d.pump.head === null ? "" : ` gegen ${fmt(d.pump.head, 1)} m`}.${d.circuit_pumps.map(p => ` Pumpe ${esc(p.name)}: ${fmt(p.flow)} l/h bei ${fmt(p.head, 1)} m.`).join("")} Der Heizstab liefert ${fmt(100 * d.backup_share, 1)} % der Heizwärme.</p></div></div>
    <p><button type="button" id="wpa-save" data-i="${i}">Als eigenes Haus übernehmen</button></p><p class="note">Legt ein neues Haus mit den neuen Heizkörpern, Rohren${d.separator ? ", dem Speicher" : ""} und dem neuen Vorlauf an, wählt es aus und speichert es in diesem Browser. Das jetzige Haus bleibt erhalten.${val("zu") === "saniert" ? " Die Dämmmaßnahmen stehen nicht in der Datei, ohne sie sind die Heizkörper zu klein." : ""}</p><p class="warn" id="wpa-err" role="alert"></p>`;
}
let wpaNow = null;
// what other ways of the pipes bring for the two designs that matter
function wayText(r) {
  const t = r.topology, say = (g, what) => !g || !g.other || g.total < 1 ? "" : ` ${what} spart ${g.invest >= 0 ? `${eur(g.invest)} beim Umbau` : `im Betrieb, der Umbau kostet aber ${eur(-g.invest)} mehr`}${g.running >= 0 ? ` und ${eur(g.running)} im Jahr` : ` und kostet ${eur(-g.running)} im Jahr mehr`}, zusammen ${eur(g.total)} in ${fmt(r.years)} Jahren.`;
  const c = say(t.cheap, "Für die auf Dauer günstigste Lösung sind andere Rohrwege besser. Das"), s = say(t.small, `Auch für ${fmt(r.theta_max)} °C sind andere Rohrwege besser. Das`), first = !t.cheap && r.designs.some(d => d.tags.includes("guenstig") && d.topology) || !t.small && r.designs.some(d => d.tags.includes("klein") && d.topology);
  return `<b>Andere Rohrwege (experimentell):</b>${c}${c ? s : s.replace("Auch für", "Für")}${first ? " Erst andere Rohrwege machen das möglich." : ""}${c || s || first ? "" : " Sie bringen hier nichts, die heutigen sind gut genug."} ${fmt(t.tried)} Verrohrungen sind verglichen.`;
}
function wpaSelect(i) {
  $("wpa-detail").innerHTML = wpaDetail(wpaNow, i);
  for (const b of $("wpa-list").querySelectorAll("button")) b.setAttribute("aria-pressed", String(+b.dataset.d === i));
  for (const t of $("wpa-list").querySelectorAll("tr[data-d]")) t.classList.toggle("sel", +t.dataset.d === i);
  readable($("wpa-detail"));
}
function wpaText(r) {
  const D = r.designs, c = D.find(d => d.tags.includes("guenstig")), s = D.find(d => d.tags.includes("klein"));
  const today = `Heute brauchen die Heizkörper am kältesten Tag ${fmt(r.theta_today)} °C, bestimmt vom Raum ${esc(r.room_today)}.`;
  const none = r.limit.room ? `${fmt(r.theta_max)} °C sind mit größeren Heizkörpern am selben Platz nicht zu schaffen, es scheitert am Raum ${esc(r.limit.room)}. Dort hilft ein zusätzlicher Heizkörper oder erst zu dämmen.` : `${fmt(r.theta_max)} °C sind mit diesen Heizflächen nicht zu schaffen.`;
  if (!s) return `${today} ${none}${c ? ` Am günstigsten ist auf Dauer: ${effort(c)}, bei ${fmt(c.theta_v)} °C Vorlauf.` : ` Kälter als ${fmt(Math.min(...D.map(d => d.theta_v)))} °C geht es nicht, das ist für dieses Gerät zu heiß.`}`;
  if (s === c) return `${today} Für ${fmt(r.theta_max)} °C genügt: ${effort(s)}. Das kostet ${eur(s.invest)} und ist zugleich auf Dauer am günstigsten.`;
  const more = s.invest - c.invest, less = c.running - s.running;
  return `${today} Auf Dauer am günstigsten ist: ${effort(c)} (${eur(c.invest)}), bei ${fmt(c.theta_v)} °C Vorlauf. ${more > 0 ? `Für ${fmt(r.theta_max)} °C kostet der Umbau ${eur(more)} mehr und spart ${eur(less)} Strom im Jahr${less > 0 && more / less > r.years ? `. Das rechnet sich in ${fmt(r.years)} Jahren nicht` : ""}.` : `Für ${fmt(r.theta_max)} °C genügt schon ein Umbau für ${eur(s.invest)}: ${effort(s)}.`}${c.spf_total < r.spf_min ? ` Achtung: Für die Förderung könnte die Jahresarbeitszahl hier zu klein sein (${fmt(c.spf_total, 2)} statt ${fmt(r.spf_min, 2)}).` : ""}`;
}
// ---- products: shipped and own heat pumps ----------------------------------------------------------------
const OWN = "hauslabor-waermepumpen";
let own = (() => { try { const a = JSON.parse(localStorage.getItem(OWN)); return Array.isArray(a) ? a.filter(u => u && typeof u.name === "string" && typeof u.yaml === "string") : []; } catch (e) { return []; } })();
// the value of a choice as the library wants it; null: no product
const unitOf = v => v.startsWith("eigen:") ? (u => u ? {yaml: u.yaml} : null)(own.find(u => "eigen:" + u.name === v)) : v ? {name: v} : null;
function unitForm() {
  const f = !!val("wpa-unit");
  for (const id of ["wpa-kw", "wpa-max"]) $(id).disabled = f;
  $("wpa-topo-note").hidden = !$("wpa-topo").checked;
}
function drawUnits() {
  const old = val("wpa-unit"), opt = ([k, t]) => `<option value="${esc(k)}">${esc(t)}</option>`;
  $("wpa-unit").innerHTML = opt(["", "mittleres Gerät, passende Größe"]) + (own.length ? `<optgroup label="Eigene">${own.map(u => opt(["eigen:" + u.name, u.name])).join("")}</optgroup>` : "") + `<optgroup label="Mitgeliefert">${UNITS.map(opt).join("")}</optgroup>`;
  $("wpa-unit").value = [...$("wpa-unit").options].some(o => o.value === old) ? old : "";
  $("wpv-own").innerHTML = own.map((u, i) => `<p>${esc(u.name)} <button type="button" class="mini" data-edit="${i}">bearbeiten</button> <button type="button" class="mini" data-del="${i}" aria-label="${esc(u.name)} entfernen">entfernen</button></p>`).join("");
  $("wpv-hint").textContent = own.length ? `· ${own.length} geladen, werden immer mitverglichen` : "· aus einer YAML-Datei";
  unitForm();
}
function saveUnits() {
  let ok = true;
  try { localStorage.setItem(OWN, JSON.stringify(own)); } catch (e) { ok = false; }
  drawUnits(); invalidate(["wpv", "wpa"]); keep();
  return ok;
}
const unitMsg = (t, bad = false) => { $("wpv-msg").className = bad ? "warn" : "note"; $("wpv-msg").textContent = t; };
$("wpv-yaml").value = UNIT_FILE;
drawUnits();
$("wpa-unit").addEventListener("change", unitForm);
$("wpv-new").addEventListener("click", () => { $("wpv-yaml").value = UNIT_FILE; unitMsg(""); });
$("wpv-file").addEventListener("change", async e => {
  const f = e.target.files[0];
  e.target.value = "";
  if (!f) return;
  if (f.size > 200000) { unitMsg("Die Datei ist zu groß für eine Gerätedatei.", true); return; }
  $("wpv-yaml").value = await f.text();
  $("wpv-add").click();
});
$("wpv-save").addEventListener("click", () => {
  const a = document.createElement("a"), name = (/^name:\s*(.+)$/m.exec(val("wpv-yaml")) || [])[1] || "waermepumpe";
  a.href = URL.createObjectURL(new Blob([val("wpv-yaml")], {type: "text/yaml"}));
  a.download = name.toLowerCase().replace(/[^a-z0-9äöüß]+/g, "_").replace(/^_|_$/g, "") + ".yaml";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
});
$("wpv-add").addEventListener("click", async () => {
  const text = val("wpv-yaml"), b = $("wpv-add");
  b.disabled = true; unitMsg("Prüfe die Datei …");
  try {
    const py = await python(), r = JSON.parse(py.heat_pump_file(text));
    if (r.error) throw new Error(r.error);
    const i = own.findIndex(u => u.name === r.name), u = {name: r.name, yaml: text};
    if (i < 0) own.push(u); else own[i] = u;
    const kept = saveUnits();
    unitMsg(`${r.name} ist ${i < 0 ? "hinzugefügt" : "ersetzt"}: ${fmt(r.power, 1)} kW bei A2/W35, ${fmt(r.cold, 1)} kW bei A−7/W55, höchstens ${fmt(r.supply_max)} °C Vorlauf.${r.assumptions.length ? ` Angenommen, weil es in der Datei fehlt: ${r.assumptions.join("; ")}.` : ""}${kept ? "" : " Der Browser konnte es nicht speichern, es gilt nur bis zum Schließen der Seite."}`);
  } catch (e) { unitMsg(e.message, true); }
  finally { pyStatus(""); b.disabled = false; }
});
$("wpv-own").addEventListener("click", e => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.edit) { $("wpv-yaml").value = own[+b.dataset.edit].yaml; unitMsg(""); $("wpv-yaml").focus(); return; }
  const [u] = own.splice(+b.dataset.del, 1);
  $("wpv-yaml").value = u.yaml;          // still there to add it again
  saveUnits(); unitMsg(`${u.name} ist entfernt. Der Text steht noch im Feld.`);
});
const biv = u => u.bivalence === null ? "keiner" : u.bivalence === "nie" ? "immer" : fmt(u.bivalence, 1) + " °C";
const YEARS = [["kalt", "kühl"], ["mittel", "mittel"], ["warm", "mild"]];
let wpvNow = null;
function wpvText(r) {
  const full = r.units.filter(u => u.unmet < 1), a = full[0], z = full[full.length - 1], short = r.units.filter(u => u.unmet >= 1);
  const hot = short.filter(u => u.too_hot_hours), miss = short.length ? ` An den kältesten Tagen fehlt Wärme mit ${short.map(u => esc(u.name)).join("; ")}.${hot.length ? ` ${hot.length === short.length ? "Der Grund ist" : "Ein Grund ist"} der Vorlauf: Nötig sind ${fmt(r.theta_v)} °C, ${hot.length === 1 ? "das Gerät schafft" : "die Geräte schaffen"} höchstens ${[...new Set(hot.map(u => fmt(u.supply_max)))].join(" oder ")} °C. Größere Heizkörper lösen das.` : ""}` : "";
  if (!a) return `Keines der Geräte deckt mit ${fmt(r.backup, 1)} kW Heizstab den ganzen Bedarf bei ${fmt(r.theta_v)} °C Vorlauf.`;
  const d = z.W - a.W;
  return (full.length === 1 ? `${esc(a.name)} braucht ${kwh(a.W)} Strom im Jahr.` : `${short.length ? "Von den Geräten, die immer reichen, braucht" : "Am wenigsten Strom braucht"} ${esc(a.name)} ${short.length ? "am wenigsten Strom, " : "mit "}${kwh(a.W)} im Jahr, am meisten ${esc(z.name)} mit ${kwh(z.W)}. Das sind ${eur(z.cost - a.cost)} im Jahr${d < 0.05 * a.W ? ", also kein echter Unterschied" : ""}.`) + miss;
}
// electricity of each unit, split up
function wpvBars(r) {
  const W = 640, rowH = 44, Hh = r.units.length * rowH + 6, m = Math.max(...r.units.map(u => u.W)), X = v => v / m * (W - 110);
  return `<svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Strom im Jahr je Gerät">${r.units.map((u, i) => { let x = 0; const y = i * rowH; return `<text x="0" y="${y + 15}" font-size="14" fill="var(--ink)">${esc(u.name)}</text>` + [[u.W_heat, "var(--cold)"], [u.W_backup, "var(--brick)"], [u.W_dhw, "#d99a3d"]].map(([v, c]) => { const t = `<rect x="${x}" y="${y + 21}" width="${X(v)}" height="14" fill="${c}"/>`; x += X(v); return t; }).join("") + `<text x="${x + 6}" y="${y + 33}" font-size="13" fill="var(--mute)">${kwh(u.W)}</text>`; }).join("")}</svg>
    <p class="legend">${key("var(--cold)", "Wärmepumpe, Heizen")}${key("var(--brick)", "Heizstab")}${r.Q_w ? key("#d99a3d", "Warmwasser") : ""}</p>`;
}
function wpvDetail(r, i) {
  const u = r.units[i], l = r.line, W = 640, Hh = 270, x = l.theta_e, ok = u.capacity.map((v, j) => v === null ? -1 : j).filter(j => j >= 0), a = axes(W, Hh, x[0], 15, 0, 1.12 * Math.max(...l.demand, ...u.capacity.filter(v => v !== null)), "Außentemperatur, °C", "kW", 40);
  const at = q => ok.map(j => q[j]), xs = at(x), band = ok.length > 1 ? `<path d="${path(xs, at(u.capacity), a.X, a.Y)} L${[...ok].reverse().map(j => `${a.X(x[j])} ${a.Y(u.minimum[j])}`).join(" L")} Z" fill="var(--cold)" opacity=".16"/>${curve(a, xs, at(u.capacity), "var(--cold)", 3)}${curve(a, xs, at(u.minimum), "var(--cold)", 2, 'stroke-dasharray="6 4"')}` : "";
  const src = u.reference, link = src.url && /^https?:\/\//.test(src.url) ? `<a href="${esc(src.url)}" rel="noopener" target="_blank">${esc(src.title || src.url)}</a>` : esc(src.title || "keine Angabe");
  return `<h4>${esc(u.name)}: Leistung und Bedarf</h4><svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Wärmebedarf, größte und kleinste Leistung über der Außentemperatur">${a.g}${band}${curve(a, x, l.demand, "var(--brick)", 3)}</svg>
    <p class="legend">${key("var(--brick)", "Bedarf des Hauses")}${key("var(--cold)", "größte und (gestrichelt) kleinste Leistung beim nötigen Vorlauf")}</p>
    <p class="note">Liegt der Bedarf über dem blauen Band, hilft der Heizstab. Liegt er darunter, schaltet das Gerät ein und aus.${ok.length && ok[0] > 0 ? ` Unter ${fmt(x[ok[0]])} °C schafft das Gerät den Vorlauf nicht, dann heizt nur der Heizstab.` : ""}${u.backup_need > 0 ? ` Am kältesten Tag fehlen bis zu ${fmt(u.backup_need, 1)} kW.` : ""}</p>
    <p class="note"><b>Quelle:</b> ${link}.${u.assumptions.length ? ` <b>Angenommen:</b> ${u.assumptions.map(esc).join("; ")}.` : ""}</p>
    <p><button type="button" id="wpv-use" data-unit="${esc(u.key || "eigen:" + own[u.own]?.name)}">Mit diesem Gerät auslegen</button></p>`;
}
// starts in a year over the size of the buffer
function wpvStarts(r, i) {
  const u = r.units[i], q = u.heating.sizes, v = r.storage.sizes, W = 640, rowH = 30, m = Math.max(...q.map(x => x.starts), 1), X = n => n / m * 300;
  return `<h4>${esc(u.name)}: Starts zum Heizen je nach Pufferspeicher</h4><svg viewBox="0 0 ${W} ${v.length * rowH + 4}" role="img" aria-label="Starts im Jahr über der Größe des Pufferspeichers">${v.map((l, k) => { const y = k * rowH, now = l === r.storage.buffer; return `<text x="88" y="${y + 19}" text-anchor="end" font-size="14" fill="var(--ink)"${now ? ' font-weight="700"' : ""}>${l ? fmt(l) + " l" : "ohne"}</text><rect x="98" y="${y + 6}" width="${X(q[k].starts)}" height="17" fill="var(${now ? "--brick" : "--cold"})"/><text x="${104 + X(q[k].starts)}" y="${y + 19}" font-size="13" fill="var(--mute)">${fmt(q[k].starts)} Starts, ${kwh(q[k].W)} Strom</text>`; }).join("")}</svg>
    <p class="legend">${key("var(--brick)", "Ihre Eingabe")}${key("var(--cold)", "andere Größen")}</p>`;
}
const minutes = v => v === null ? "taktet nie" : fmt(v) + " min";
function wpvStore(r) {
  const s = r.storage, short = r.units.filter(u => u.heating.short_share > 0), all = s.water + s.buffer;
  const guess = r.units.some(u => u.minimum_assumed);
  return `<h3>Pufferspeicher (Heizwasser) und Takten</h3>
    <p>Ständig laufen ${fmt(all)} l Heizwasser um${s.buffer ? `, davon ${fmt(s.buffer)} l im Puffer. Der Puffer verliert ${kwh(s.buffer_loss)} Wärme im Jahr` : ", ein Puffer ist nicht dabei"}. ${short.length ? `Mit ${short.map(u => esc(u.name)).join("; ")} dauern manche Läufe weniger als ${fmt(s.run_short)} Minuten. Mehr Wasser hilft hier.` : `Kein Gerät läuft kürzer als ${fmt(s.run_short)} Minuten.`}</p>
    <div class="tbl"><table class="var"><thead><tr><th>Gerät</th><th>Starts im Jahr</th><th>je Heiztag</th><th>Laufzeit im Mittel</th><th>kürzeste Laufzeit</th><th>Puffer für ${fmt(s.run_good)} min</th></tr></thead><tbody>${r.units.map(u => `<tr><td style="min-width:11em">${esc(u.name)}${u.minimum_assumed ? " *" : ""}</td><td>${fmt(u.heating.starts)}</td><td>${fmt(u.heating.per_day, 1)}</td><td>${minutes(u.heating.run)}</td><td>${minutes(u.heating.run_shortest)}</td><td>${u.heating.buffer_good ? fmt(u.heating.buffer_good) + " l" : "keiner"}</td></tr>`).join("")}</tbody></table></div>
    ${guess ? `<p class="note"><b>* geschätzt:</b> Der Hersteller nennt die kleinste Leistung nicht, angenommen sind 30 % der größten. Starts und Laufzeiten sind hier nur ein Anhalt.</p>` : ""}
    <div id="wpv-starts"></div>
    <p class="note">Gezählt sind nur Starts zum Heizen. Laufzeiten gelten für die Stunden, in denen das Gerät taktet. Heizkörper, Estrich und Regler bremsen zusätzlich, in Wirklichkeit sind es also meist weniger Starts. Läufe unter ${fmt(s.run_short)} Minuten kosten spürbar Arbeitszahl, das ist im Strom nicht enthalten. <b>Zum Abtauen</b> verlangen viele Hersteller unabhängig davon einen Puffer oder eine Mindestmenge Wasser. Dafür gilt die Planungsunterlage des Geräts.</p>
    ${s.tank ? `<h3>Warmwasserspeicher (Trinkwasser)</h3>
    <p>Der Speicher mit ${fmt(s.tank)} l verliert ${kwh(r.units[0].tank.loss)} Wärme im Jahr, das steckt im Strom für Warmwasser. Geladen wird er im Mittel ${fmt(r.units[0].tank.per_day, 1)}-mal am Tag, jedes Mal mit ${fmt(r.units[0].tank.charge, 1)} kWh. So lange bekommen die Räume keine Wärme:</p>
    <div class="tbl"><table class="var"><thead><tr><th>Gerät</th><th>Dauer einer Ladung</th><th>Strom für Warmwasser</th></tr></thead><tbody>${r.units.map(u => `<tr><td style="min-width:11em">${esc(u.name)}</td><td>${fmt(u.tank.minutes)} min</td><td>${kwh(u.W_dhw)}</td></tr>`).join("")}</tbody></table></div>
    <p class="note">Angenommen: 55 °C, Klasse C, neu geladen wird, wenn 30 % der Wärme gezapft sind. Auf das Takten beim Heizen hat dieser Speicher keinen Einfluss.</p>` : ""}`;
}
function wpvSelect(i) {
  $("wpv-starts").innerHTML = wpvStarts(wpvNow, i); readable($("wpv-starts"));
  $("wpv-detail").innerHTML = wpvDetail(wpvNow, i);
  for (const b of $("wpv-list").querySelectorAll("button")) b.setAttribute("aria-pressed", String(+b.dataset.d === i));
  for (const t of $("wpv-list").querySelectorAll("tr[data-d]")) t.classList.toggle("sel", +t.dataset.d === i);
  readable($("wpv-detail"));
}
TOOLS.wpv = {title: "Wärmepumpen vergleichen",
  run: () => ask("heat_pump_units", {...climate(), ...renovated(), units: UNITS.map(([k]) => k).filter(k => $("wpv-on-" + k).checked), own: own.map(u => u.yaml), theta_v: numOf("wpv-tv"), backup: numOf("wpv-hs") ?? 9, price: window.HL.price("wp"), hot_water: $("wpv-ww").checked, fitting: $("wpv-fit").checked, buffer: numOf("wpv-buf") ?? 0, parallel: val("wpv-par") === "1", lift: numOf("wpv-lift") ?? 0, water: numOf("wpv-water"), hysteresis: numOf("wpv-dt") ?? 5, tank: $("wpv-ww").checked ? numOf("wpv-tank") ?? 0 : 0}),
  draw(r) {
    wpvNow = r;
    out("wpv", `<div class="figs">${fig(fmt(r.phi_HL / 1000, 1) + " kW", "Heizlast", `bei ${fmt(r.theta_e)} °C draußen`)}${fig(fmt(r.theta_v) + " °C", "Vorlauf am kältesten Tag", r.room ? "bestimmt vom Raum " + esc(r.room) : "Ihre Vorgabe")}${fig(kwh(r.Q_h + r.Q_w), "Wärme im Jahr", r.Q_w ? "mit Warmwasser" : "nur Heizen")}</div>
      <p class="verdict">${wpvText(r)}</p>
      <p class="note"><b>Keine Rangliste:</b> Die Werte kommen vom Prüfstand, und Unterschiede unter 5 % sagen nichts. Schall, Preis und Service stehen nicht in der Rechnung.</p>
      ${r.too_cool.length ? `<p class="note"><b>Nicht im Vergleich, weil der Vorlauf nicht reicht:</b> ${r.too_cool.map(u => `${esc(u.name)} (höchstens ${fmt(u.supply_max)} °C)`).join("; ")}. Am kältesten Tag sind ${fmt(r.theta_v)} °C nötig. Von der Größe her passen diese Geräte. Größere Heizkörper senken den Vorlauf, dann kommen sie wieder infrage.</p>` : ""}
      <div class="ws-res"><div><h4>Strom im Jahr</h4>${wpvBars(r)}</div><div id="wpv-detail"></div></div>
      <h4>Alle Zahlen</h4><div class="tbl" id="wpv-list"><table class="var"><thead><tr><th>Gerät</th><th>Strom</th><th>Kosten</th><th>Arbeitszahl</th><th>Heizstab</th><th>Bivalenzpunkt</th><th>taktet</th><th>ungedeckt</th><th></th></tr></thead><tbody>${r.units.map((u, i) => `<tr data-d="${i}"><td style="min-width:11em">${esc(u.name)}${u.own === undefined ? "" : " (eigenes)"}</td><td>${kwh(u.W)}</td><td>${eur(u.cost)}</td><td>${fmt(u.spf_total, 2)}</td><td>${kwh(u.W_backup)}</td><td>${biv(u)}</td><td>${fmt(100 * u.cycling_share)} %</td><td>${u.unmet < 1 ? "nichts" : kwh(u.unmet)}</td><td><button type="button" class="mini" data-d="${i}" aria-pressed="false" aria-label="${esc(u.name)} ansehen">ansehen</button></td></tr>`).join("")}</tbody></table></div>
      <p class="note">Unter dem Bivalenzpunkt reicht das Gerät nicht mehr allein. „Taktet“ ist der Anteil der Heizstunden, in denen das Haus weniger braucht als die kleinste Leistung. „Ungedeckt“ ist Wärme, die auch der Heizstab nicht mehr schafft.</p>
      <h4>Strom in einem kühlen, mittleren und milden Jahr</h4><div class="tbl"><table class="var"><thead><tr><th>Gerät</th>${YEARS.map(([k, t]) => `<th>${t} (${fmt(DATA.climates[k].theta_mean, 1)} °C)</th>`).join("")}</tr></thead><tbody>${r.units.map(u => `<tr><td style="min-width:11em">${esc(u.name)}</td>${YEARS.map(([k]) => `<td>${kwh(u.years[k])}</td>`).join("")}</tr>`).join("")}</tbody></table></div>
      ${wpvStore(r)}
      ${r.left_out.length ? `<p class="note"><b>Nicht gezeigt, weil zu klein oder zu groß:</b> ${r.left_out.map(esc).join("; ")}. Häkchen „nur passende Geräte“ entfernen, um sie zu sehen.</p>` : ""}
      <div class="ws-res"><div><h4>So ist die Anlage gedacht (Beispielschema)</h4><img class="schema" src="schema_speicher.svg" alt="Hydraulikschema: Wärmepumpe mit Umschaltventil, Warmwasserspeicher für Trinkwasser, Heizkörpern und Pufferspeicher für Heizwasser im Rücklauf, Rohre nach Wassertemperatur gefärbt"></div></div>
      <p class="note">Gezeichnet ist der Heizbetrieb mit beiden Speichern. Das Heizwasser fließt durch den Puffer. Durch die Wendel im Warmwasserspeicher fließt es nur beim Laden, mit dem Trinkwasser mischt es sich nie.</p>
      <p class="note"><b>Woher die Werte kommen:</b> aus Datenblättern und vom Prüfstand, im Alltag sind sie schlechter. Die anderen Werkzeuge rechnen ohne gewähltes Gerät mit einem mittleren und vorsichtigen, ihre Jahresarbeitszahl ist deshalb kleiner. Die Hersteller geben verschieden viele Punkte an, dazwischen wird geschätzt. Mehr in der Hilfe: <a href="hilfe.html#hilfe=w-waermepumpe" data-hilfe="w-waermepumpe">Wärmepumpe verstehen</a>.</p>`);
    wpvSelect(0);
  }};
$("t-wpv").addEventListener("click", e => {
  const line = e.target.closest("#wpv-list [data-d]"), use = e.target.closest("#wpv-use");
  if (line) wpvSelect(+line.dataset.d);
  if (!use) return;
  $("wpa-unit").value = use.dataset.unit;
  $("wpa-unit").dispatchEvent(new Event("change", {bubbles: true}));
  window.HL.openTool("wpa");
});
TOOLS.wpa = {title: "Wärmepumpe auslegen",
  async run() {
    const draft = hasCircuits() ? null : await window.HL.heatingDraft();
    const costs = Object.fromEntries([["heizkoerper", "wpa-rad"], ["anschluss", "wpa-an"], ["rohr", "wpa-ro"], ["speicher", "wpa-sp"], ["abgleich", "wpa-ab"]].filter(([, id]) => numOf(id) !== null).map(([k, id]) => [k, numOf(id)]));
    const r = await ask("heat_pump_design", {...climate(), ...renovated(), theta_max: numOf("wpa-tv") ?? 55, theta_hp: numOf("wpa-max") ?? 70, price: window.HL.price("wp"), household_price: window.HL.price("haus"), years: numOf("wpa-y") ?? 20, power: numOf("wpa-kw"), head: numOf("wpa-h"), flow_min: numOf("wpa-q"), unit: unitOf(val("wpa-unit")), costs, device: {...deviceCosts("waermepumpe"), ...funding()}, topology: $("wpa-topo").checked ? window.HL.topologyOptions?.() ?? {} : null}, draft?.text);
    return {...r, drafted: !!draft, own: !!draft?.own, text: draft?.text ?? null};
  },
  draw(r) {
    wpaNow = r;
    const D = r.designs, pick = Math.max(0, D.findIndex(d => d.tags.includes("guenstig")));
    out("wpa", `${r.drafted ? `<p class="note"><b>Gerechnet mit ${r.own ? "den Angaben aus dem Formular" : "vorgeschlagenen Heizkörpern"}.</b> In der Gebäudedatei stehen noch keine. Was wirklich zu tauschen ist, zeigt die Suche erst mit Ihren Heizkörpern.</p><p><button type="button" data-hk>Heizkörper eintragen</button></p>` : ""}
      <p class="verdict"><b>${wpaText(r)}</b></p>${r.topology ? `<p class="verdict">${wayText(r)}</p>` : ""}
      ${r.cold_rooms.length ? `<p class="note">Ohne Heizkörper: ${r.cold_rooms.map(x => `${esc(x.room)} (${fmt(x.phi)} W)`).join(", ")}. Diese Wärme fehlt in der Rechnung.</p>` : ""}
      <div class="figs">${fig(fmt(r.power, 1) + " kW", r.unit ? "größte Leistung bei A2/W35" : numOf("wpa-kw") ? "Ihre Leistung" : "Vorschlag Leistung", `${r.unit ? esc(r.unit) + ", " : ""}Heizlast ${fmt(r.phi_HL / 1000, 1)} kW`)}${fig(fmt(r.theta_today) + " °C", "Vorlauf mit den Heizkörpern von heute", "bestimmt vom Raum " + esc(r.room_today))}</div>
      <h4>Vom kleinsten zum größten Umbau</h4><div class="tbl" id="wpa-list"><table class="var"><thead><tr><th>Umbau</th><th>Vorlauf</th><th>kostet</th><th>Strom im Jahr</th><th>Summe ${fmt(r.years)} Jahre</th><th></th></tr></thead><tbody>${D.map((d, i) => `<tr data-d="${i}"><td style="min-width:11em">${effort(d)}${d.tags.length ? `<br>${wpaMark(d, r)}` : ""}</td><td>${fmt(d.theta_v)} °C</td><td>${eur(d.invest)}</td><td>${eur(d.running)}</td><td>${eur(d.total)}</td><td><button type="button" class="mini" data-d="${i}" aria-pressed="false" aria-label="Umbau mit ${fmt(d.theta_v)} °C Vorlauf ansehen">ansehen</button></td></tr>`).join("")}</tbody></table></div><div class="ws-res" style="margin-top:14px">${effortChart(r)}</div>
      <div id="wpa-detail"></div>
      <p class="note"><b>Was die Rechnung nicht weiß:</b> Kosten sind grobe Richtwerte, bitte Angebote eintragen. Die Rohre stimmen nur so gut wie die Angaben im Formular, in alten Häusern kennt sie oft niemand genau. ${r.unit ? `Gerechnet ist mit den Prüfwerten von ${esc(r.unit)}, im Alltag sind sie selten ganz zu erreichen.` : "Gerechnet ist ein mittleres Gerät mit Gütegrad 0,45."} Die Heizlast ist die nach Norm, viele alte Häuser brauchen weniger, dann reicht auch kühleres Wasser. Aufstellort, Schall, Elektroanschluss und Warmwasser fehlen. Die verbindliche Auslegung macht der Fachbetrieb.</p>`);
    wpaSelect(pick);
  }};
$("t-wpa").addEventListener("click", async e => {
  if (e.target.closest("[data-hk]")) { $("hz-edit").click(); return; }
  const line = e.target.closest("#wpa-list [data-d]");
  if (line) { wpaSelect(+line.dataset.d); return; }
  const b = e.target.closest("#wpa-save");
  if (!b) return;
  b.disabled = true; $("wpa-err").textContent = "";
  try {
    const text = wpaNow.text ?? await window.HL.houseText(), py = await python();
    pyStatus("Schreibe den Umbau in die Gebäudedatei …");
    const r = JSON.parse(py.design_file(text, JSON.stringify(wpaNow.designs[+b.dataset.i].change)));
    if (r.error) throw new Error(r.error);
    const d = wpaNow.designs[+b.dataset.i], bare = window.HL.houseName(window.HL.house()).replace(/, WP \d+ °C( \(\d+\))?$/, ""), end = `, WP ${fmt(d.theta_v)} °C`;
    const weak = val("zu") === "saniert", unit = {power: wpaNow.power, spread: d.spread, flow_min: numOf("wpa-q"), head: numOf("wpa-h")};
    if (!await window.HL.analyseText(r.yaml, {fresh: true, rebuilt: true, name: bare.slice(0, 56 - end.length).trim() + end, start: {heat: "wp", vl: d.theta_v}})) throw new Error($("ed-warn").textContent || "Das Haus ließ sich nicht rechnen.");
    pumpForms(unit); keep(); drawConfig();
    window.HL.guideHouse({go: "hb", run: true, label: "Hydraulischen Abgleich rechnen", why: "Der hydraulische Abgleich rechnet die Ventilwerte und die Pumpeneinstellung für den Umbau. Für die Förderung ist er Pflicht."},
      `Eingetragen sind die neuen Heizkörper und Rohre, ${fmt(d.theta_v)} °C Vorlauf und die Wärmepumpe als Heizung.${weak ? " Die Dämmmaßnahmen stehen nicht in der Datei, ohne sie sind die Heizkörper zu klein." : ""}`);
  } catch (err) { if ($("wpa-err")) $("wpa-err").textContent = err.message; }
  finally { pyStatus(""); b.disabled = false; }
});

// a proposal of "Rohre neu ordnen" as a house of its own
async function adoptTopology(yaml, p, r) {
  const bare = window.HL.houseName(window.HL.house()).replace(/, neue Rohre( \(\d+\))?$/, ""), end = ", neue Rohre", pump = r.source === "waermepumpe";
  const unit = {power: r.power, spread: p.state.spread, flow_min: numOf("tp-q"), head: numOf("tp-ph")};
  if (!await window.HL.analyseText(yaml, {fresh: true, rebuilt: true, name: bare.slice(0, 56 - end.length).trim() + end, ...(pump ? {start: {heat: "wp", vl: p.state.theta_v}} : {})})) throw new Error($("ed-warn").textContent || "Das Haus ließ sich nicht rechnen.");
  if (pump) { pumpForms(unit); keep(); drawConfig(); }
  window.HL.guideHouse({go: "hb", run: true, label: "Hydraulischen Abgleich rechnen", why: "Der hydraulische Abgleich rechnet Ventilwerte und Pumpeneinstellung für die neue Verrohrung."},
    `Eingetragen sind die neuen Stränge${r.radiators.length ? ", die neuen Heizkörper" : ""} und ${fmt(p.state.theta_v)} °C Vorlauf.`);
}

// ---- hot water and circulation ---------------------------------------------------------------------------
const PUMP_HOURS = {24: [...Array(24).keys()], 16: [...Array(16).keys()].map(h => h + 6), 6: [6, 7, 8, 18, 19, 20]};
const clockButtons = [...$("wa-uhr").querySelectorAll("[data-h]")], pumpHours = () => clockButtons.filter(b => b.getAttribute("aria-pressed") === "true").map(b => +b.dataset.h);
function pumpForm() {
  const z = val("wa-z"), h = PUMP_HOURS[z];
  if (h) for (const b of clockButtons) b.setAttribute("aria-pressed", String(h.includes(+b.dataset.h)));
  $("wa-uhr").hidden = z === "taster" || z === "keine";
  $("wa-uhr").classList.toggle("eigen", z === "eigen");      // phones show the clock only for own times
  $("wa-w").closest("label").hidden = z === "keine";
}
$("wa-z").addEventListener("change", pumpForm);
$("wa-uhr").addEventListener("click", e => {
  const b = e.target.closest("[data-h]");
  if (!b) return;
  b.setAttribute("aria-pressed", String(b.getAttribute("aria-pressed") !== "true"));
  $("wa-z").value = "eigen";
  invalidate(["dhw"]);
});
for (const box of $("t-dhw").querySelectorAll(".ws-top")) box.addEventListener("change", () => invalidate(["dhw"]));
// a house on the ground has no cellar for tank and pipes
function cellarDefaults(h) {
  const cellar = (h.constructions || []).some(c => c.group === "boden" && /keller/i.test(`${c.label} ${c.name}`));
  $("wa-o").value = cellar ? "keller" : "wohnung";
  $("wa-mk").value = cellar ? Math.min(6, numOf("wa-m") ?? 6) : 0;
}
pumpForm();
TOOLS.dhw = {title: "Warmwasser und Zirkulation",
  run: () => ask("hot_water", {...climate(), heating: val("wa-h"), persons: numOf("wa-p") ?? 3, litres: numOf("wa-l") ?? 45, volume: numOf("wa-v") ?? 0, energy_class: val("wa-k"),
    standing_loss: numOf("wa-s"), theta_store: numOf("wa-t") ?? 60, store_in_cellar: val("wa-o") === "keller", length: numOf("wa-m") ?? 12, cellar_length: numOf("wa-mk") ?? 0,
    diameter: +val("wa-d"), insulation: val("wa-i") === "" ? null : +val("wa-i"), pump: ["taster", "keine"].includes(val("wa-z")) ? val("wa-z") : "stunden", hours: pumpHours(),
    pump_power: numOf("wa-w") ?? 15, gas: window.HL.price("gas"), electricity: window.HL.price("wp"), household_price: window.HL.price("haus")}),
  draw(r) {
    const h = r.hygiene, d = r.day, loop = r.circulation !== "keine", lost = r.heat - r.useful, T = h.theta_store, tank = r.standing_loss > 0;
    const best = r.levers.find(x => x.euro > 0), all = r.together, W = 640, Hh = 290, hi = Math.ceil(T / 10) * 10 + 5;
    const parts = [["kommt am Hahn an", r.useful, "var(--cold)"], ["verliert der Speicher", r.store], ["verlieren Rohre im Keller", r.pipe_cellar], ["verlieren Rohre in der Wohnung", r.pipe_heated]].filter(p => p[1] > 0), pm = Math.max(...parts.map(p => p[1]), 1);
    const a = axes(W, Hh, 0, 24, 10, hi, "Uhrzeit", "°C", 40);
    const zone = `<rect x="${a.X(0)}" y="${a.Y(45)}" width="${a.X(24) - a.X(0)}" height="${a.Y(25) - a.Y(45)}" fill="var(--mute)" opacity="0.16"/><text x="${a.X(7)}" y="${a.Y(25) - 6}" font-size="12" fill="var(--ink)" stroke="var(--panel)" stroke-width="4" paint-order="stroke">25 bis 45 °C: Hier vermehren sich Legionellen</text>`;
    a.g = a.g.replace(/<text x="[^"]*" y="[^"]*" text-anchor="middle"[^>]*>[^<]*<\/text>/g, "") + [0, 6, 12, 18, 24].map(t => `<text x="${a.X(t)}" y="${Hh - 18}" text-anchor="middle" font-size="12" fill="var(--mute)">${t}</text>`).join("") + `<text x="${W / 2}" y="${Hh - 4}" text-anchor="middle" font-size="12" fill="var(--mute)">Uhrzeit</text>`;
    // runs of the pump as bars along the upper edge
    let runs = "", from = null;
    [...d.pump, false].forEach((on, i) => {
      const x = i / 12;
      if (on && from === null) from = x;
      if (!on && from !== null) { runs += `<rect x="${a.X(from).toFixed(1)}" y="${a.Y(hi) + 2}" width="${Math.max(a.X(x) - a.X(from), 3).toFixed(1)}" height="7" fill="#d99a3d"/>`; from = null; }
    });
    const luke = Math.max(...Object.values(h.lukewarm)), one = v => fmt(v, v % 1 ? 1 : 0), marks = [], say = [];
    marks.push(badge(h.storage_ok, `${fmt(T)} °C ${tank ? "im Speicher" : "am Austritt"}`));
    if (!h.storage_ok) say.push(`${fmt(T)} °C sind zu wenig. ${h.large ? "Vorgeschrieben" : "Empfohlen"} sind mindestens ${fmt(h.required_storage)} °C${loop && !h.large ? ", weil das Wasser im Kreis läuft und dabei abkühlt" : ""}.${r.raise ? ` Das kostet ${fmt(-r.raise.euro)} € mehr im Jahr. Hier zu sparen lohnt das Risiko nicht.` : ""}`);
    else if (T < 60) say.push(`${fmt(T)} °C reichen nur, weil die Leitung kurz ist und keine Zirkulation daran hängt. Wer sichergehen will, stellt 60 °C ein.`);
    if (loop) {
      marks.push(badge(h.return_ok, `Rücklauf ${fmt(h.theta_return)} °C`));
      if (h.storage_ok && !h.return_ok) say.push("Im Rücklauf der Zirkulation sollten mindestens 55 °C ankommen.");
      marks.push(h.off_ok || h.large ? badge(h.off_ok, `Pumpe steht ${one(h.off_hours)} h am Tag`) : `<span class="badge">Pumpe steht ${one(h.off_hours)} h am Tag</span>`);
      if (!h.off_ok) say.push(h.large ? `In einer großen Anlage darf die Pumpe höchstens 8 Stunden am Tag stehen.` : `Die Regel „höchstens 8 Stunden Pause“ gilt für große Anlagen. In Ihrer kleinen ist eine längere Pause vertretbar, solange täglich warmes Wasser fließt.`);
    }
    marks.push(h.large ? badge(false, "zählt als große Anlage") : badge(true, "kleine Anlage"));
    say.push(`Die Leitung bis zum fernsten Hahn fasst ${fmt(h.pipe_litres, 1)} l. ${h.large ? `Über 3 l in der Leitung oder 400 l im Speicher gelten die strengeren Regeln für große Anlagen: 60 °C am Speicher, 55 °C im Rücklauf, höchstens 8 Stunden Pumpenpause.${loop ? "" : h.pipe_litres > 3 ? " Zu einer so langen Leitung gehört eine Zirkulation, oder ein eigener Durchlauferhitzer am fernsten Hahn." : ""} In einem Ein- oder Zweifamilienhaus gibt es keine Prüfpflicht, die Temperaturen gelten trotzdem. In vermieteten größeren Häusern kommt die Untersuchung auf Legionellen dazu.` : "Bis 3 l in der Leitung und 400 l im Speicher ist die Anlage klein. Dann geht es auch ohne Zirkulation."}`);
    if (luke >= 1) say.push(`Zwischen den Zapfungen ist die Leitung rund ${fmt(luke)} Stunden am Tag lauwarm. Jede Zapfung spült sie. Nach dem Urlaub das Wasser an jedem Hahn erst heiß ablaufen lassen.`);
    const bm = Math.max(...r.levers.map(x => x.euro), all ? all.euro : 0, 1), row = (x, cls = "") => `<tr${cls}><td>${esc(x.label)}${x.parts ? `<br><small>${esc(list(x.parts))}</small>` : ""}</td><td>${kwh(x.final)}</td><td>${fmt(x.euro)}</td><td>${x.invest ? fmt(x.invest) + " €" : "nichts"}</td><td>${!x.invest ? "sofort" : x.payback === null || x.payback > 50 ? "über 50 Jahre" : fmt(x.payback, 1) + " Jahre"}</td></tr>`;
    const bar = (x, c = "") => `<div class="bar"><span>${esc(x.label)}</span><i${c} style="width:${100 * Math.max(x.euro, 0) / bm}%"></i><em>${fmt(x.euro)} €</em></div>`, off = r.levers.find(x => x.key === "pump_off");
    out("dhw", `<p class="verdict">${r.useful ? `<b>Von 100 kWh Wärme für das Warmwasser kommen ${fmt(100 * r.efficiency)} am Hahn an.</b> ` : ""}Speicher und Rohre verlieren ${kwh(lost)} im Jahr.${best ? ` Am meisten spart: ${esc(best.label)} (${fmt(best.euro)} € im Jahr).` : " Hier ist nicht mehr viel zu holen."}${h.storage_ok ? "" : " <b>Das Wasser ist aber nicht heiß genug gegen Legionellen.</b>"}</p>
      <div class="figs">${fig(fmt(r.cost) + " €", "kostet das Warmwasser im Jahr", loop ? `davon Strom der Pumpe ${kwh(r.pump_energy)}` : "")}${fig(kwh(lost), "Verlust im Jahr", r.gain ? `davon heizen ${kwh(r.gain)} im Winter mit` : "")}${loop ? fig(one(r.hours) + " h", "läuft die Pumpe am Tag", `nötig sind ${fmt(r.flow)} l/h`) : fig(fmt(r.waste / 1000, 1) + " m³", "laufen im Jahr kalt ab", "bis das Wasser warm ist")}${fig(fmt(r.wait) + " s", loop ? "Wartezeit ohne Pumpe" : "Wartezeit am fernsten Hahn", "wenn die Leitung kalt ist")}</div>
      <div class="ws-res"><div><h4>Wohin die Wärme geht, kWh im Jahr</h4>${parts.map(([t, v, c]) => `<div class="bar"><span>${t}</span><i style="width:${100 * v / pm}%${c ? `;background:${c}` : ""}"></i><em>${fmt(v)}</em></div>`).join("")}
      <h4>Hygiene</h4><p>${marks.join(" ")}</p><ul class="verdict">${say.map(t => `<li>${t}</li>`).join("")}</ul></div>
      <div><h4>Die Leitung über den Tag</h4><svg id="wa-svg" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Temperatur in der Warmwasserleitung über den Tag">${a.g}${runs}${d.return ? curve(a, d.hour, d.return, "var(--cold)", 2) : ""}${curve(a, d.hour, d.supply, "var(--brick)")}${zone}</svg>
      <p class="legend">${key("var(--brick)", "Leitung zum Hahn")}${d.return ? key("var(--cold)", "Rücklauf der Zirkulation") + key("#d99a3d", "Pumpe läuft") : ""}</p>
      <p class="note">Mittel über die ganze Länge. Neunmal am Tag wird gezapft, dann ist die Leitung heiß. Dazwischen kühlt sie aus.</p></div></div>
      ${r.levers.length ? `<div class="ws-res"><div><h4>Was spart wie viel? Euro im Jahr</h4>${r.levers.map(x => bar(x)).join("")}${all ? bar(all, ' class="v"') : ""}</div>
      <div><h4>So ist die Anlage gedacht (Beispielschema)</h4><img class="schema" src="schema_warmwasser.svg" alt="Hydraulikschema: Speicher, Warmwasserleitung zu Küche und Bad, Zirkulation mit Pumpe zurück zum Speicher"></div></div>
      <div class="tbl"><table class="var plain"><thead><tr><th>Maßnahme</th><th>spart im Jahr</th><th>€ im Jahr</th><th>Kosten</th><th>Amortisation</th></tr></thead><tbody>${r.levers.map(x => row(x)).join("")}${all ? row(all, ' class="sel"') : ""}</tbody></table></div>
      ${off ? `<p class="note">Ohne Zirkulation dauert es am fernsten Hahn rund ${fmt(r.wait)} Sekunden, bis das Wasser warm ist, und im Jahr laufen bis zu ${fmt(off.waste / 1000)} m³ ungenutzt ab. Das Wasser selbst ist nicht mitgerechnet. Die stillgelegte Leitung muss am Abzweig abgetrennt werden, sonst steht darin Wasser.</p>` : ""}` : `<h4>So ist die Anlage gedacht (Beispielschema)</h4><img class="schema" style="max-width:640px" src="schema_warmwasser.svg" alt="Hydraulikschema: Speicher, Warmwasserleitung zu Küche und Bad, Zirkulation mit Pumpe zurück zum Speicher">`}
      <p class="note">Die Sanierung der Hülle ändert daran nichts, deshalb gilt die Rechnung für das Haus heute und danach. Jede Maßnahme ist allein gerechnet, „Zusammen“ alle, die sich in 30 Jahren bezahlt machen${all && r.levers.some(x => x.key === "pump_off") ? ", die Zirkulation bleibt dabei erhalten" : ""}. Kosten sind grobe Annahmen, Rohre in Eigenleistung. Preise für Gas und Strom kommen aus den „Angaben“ zum Haus. Verluste in beheizten Räumen zählen an Tagen unter 15 °C als Heizwärme und sind bei Kosten und Ersparnis abgezogen. ${{gas: "Kessel mit 90 % Wirkungsgrad.", waermepumpe: "Wärmepumpe mit 5 K mehr Vorlauf als Speichertemperatur, Heizwärme bei 45 °C.", strom: "Heizstab, jede kWh Wärme braucht 1 kWh Strom."}[r.heating]} Keller 15 °C, Rücklauf 5 K kühler als der Speicher in einem Rohr von 13 mm. Abzweige zu den anderen Hähnen fehlen. ${tank ? `Warmhalteverlust des Speichers ${fmt(r.standing_loss)} W bei 45 K Unterschied${numOf("wa-s") === null ? ", der schlechteste Wert der Klasse" : ""}. ` : ""}Temperaturen nach DVGW W 551. Mehr in der Hilfe: <a href="hilfe.html#hilfe=w-wasser" data-hilfe="w-wasser">Warmwasser, Zirkulation und Legionellen</a>.</p>`);
    readout($("wa-svg"), a, d.hour, [{t: "zum Hahn", v: d.supply, c: "var(--brick)"}, ...(d.return ? [{t: "Rücklauf", v: d.return, c: "var(--cold)"}] : [])],
      k => `${Math.floor(k / 12)}:${String(k % 12 * 5).padStart(2, "0")} Uhr${d.pump[k] ? ", Pumpe läuft" : ""}`, "°C");
  }};

// what the air does at the coldest corner: wet and wetR of the 5 winter months are above the mould limit, with the
// joints (inf m³/h) alone and with reduced ventilation (rl m³/h)
function airCorner(wet, wetR, inf, rl) {
  const months = n => `${n} von 5 Wintermonaten`;
  if (wet) return `Wer nie lüftet, liegt in ${months(wet)} über der Schimmelgrenze an der kältesten Ecke.${wetR ? ` ${rl > inf ? "Selbst mit" : "Mit"} reduzierter Lüftung (${fmt(rl)} m³/h) sind es ${wetR}: Dann ist die Wand das Problem, nicht das Lüften.` : ""}`;
  return `An der kältesten Ecke bleibt es im Winter auch ohne Fensterlüften trocken genug.${wetR ? ` Das liegt an den undichten Fugen. Kommen nach einer Abdichtung, etwa mit neuen Fenstern, nur noch ${fmt(rl)} m³/h an (reduzierte Lüftung), liegt die Ecke in ${months(wetR)} über der Schimmelgrenze.` : ""}`;
}

// ---- ventilation -------------------------------------------------------------------------------------
// the answer of the concept in words
function conceptText(r) {
  const c = r.concept, wind = c.wind === "schwach" ? "windstarker" : "windschwacher";
  const due = c.due ? "Ein Lüftungskonzept ist nach DIN 1946-6 fällig." : "Ein Lüftungskonzept verlangt DIN 1946-6 hier nicht, die Rechnung zeigt trotzdem, ob die Fugen reichen.";
  const joints = `Die Fugen bringen ${fmt(c.infiltration)} m³/h, für den Feuchteschutz nötig sind ${fmt(c.flows.FL)}.`;
  const verdict = c.needed ? `<b>Das Haus braucht eine lüftungstechnische Maßnahme</b>, also Durchlässe oder Ventilatoren, die ohne Zutun der Bewohner laufen. Erst ab n<sub>50</sub> ${fmt(c.n50_enough, 1)} brächten die Fugen genug.`
    : `<b>Rechnerisch reicht das</b>, solange n<sub>50</sub> nicht unter ${fmt(c.n50_enough, 1)} sinkt.`;
  const later = !c.needed && c.due && c.design.needed && c.n50 > c.design.n50 ? ` Aber: Ist n<sub>50</sub> ${fmt(c.n50, 1)} der Wert vor der Arbeit? Danach ist das Haus dichter. Ohne Messung setzt die Norm ${fmt(c.design.n50, 1)} an, und damit <b>reichen die Fugen nicht</b>.` : "";
  return `${due} ${joints} ${verdict}${later}${c.other_wind !== c.needed ? ` In ${wind} Lage wäre das Ergebnis umgekehrt.` : ""}`;
}
const FLOW_IN = "#d8e6f2", FLOW_OUT = "#f6dcd0";
// the rooms on the plan with their supply (blue) and exhaust air (red)
function conceptPlans(c) {
  const rooms = new Map((c.rooms || []).map(q => [q.name, q]));
  return planFloors(window.HL.house()).map(f => `<div><h3>${floorTitle(f.name)}</h3>${floorSvg(f, q => {
    const x = rooms.get(q.name), [t, v, fill] = !x ? ["unbeheizt", 0, "#dddddd"] : x.supply ? ["Zuluft", x.supply, FLOW_IN] : x.exhaust ? ["Abluft", x.exhaust, FLOW_OUT] : ["Überströmen", 0, "#f3efe8"];
    return {fill, ink: "#1d1a17", title: `${q.name}: ${t}${v ? ` ${fmt(v)} m³/h` : ""}`, short: v ? fmt(v) : "", lines: v ? [[14, 800, `${fmt(v)} m³/h`], [11, 400, t]] : [[11, 400, t]]};
  }, `Grundriss ${f.name}: Luftmengen`)}</div>`).join("");
}
function conceptRooms(r) {
  const c = r.concept;
  if (!c.rooms) return `<p class="note">Die Luftmengen je Raum fehlen: Dafür braucht die Gebäudedatei einzelne Räume mit Nutzung, darunter Küche, Bad oder WC.</p>`;
  const low = c.rooms.filter(q => q.enough === false).map(q => esc(q.name));
  return `<h4>Luftmengen je Raum für eine Anlage mit Ventilatoren</h4>
      <div class="plans">${conceptPlans(c)}</div>
      <div class="tbl"><table class="var plain"><thead><tr><th>Raum</th><th>Zuluft</th><th>Abluft</th><th>Schläfer</th></tr></thead><tbody>
      ${c.rooms.filter(q => q.supply || q.exhaust).map(q => `<tr><td>${esc(q.name)}</td><td>${q.supply ? fmt(q.supply) + " m³/h" : "–"}</td><td>${q.exhaust ? fmt(q.exhaust) + " m³/h" : "–"}</td><td>${q.sleepers || "–"}</td></tr>`).join("")}</tbody></table></div>
      <p class="note">Nennlüftung, zusammen ${fmt(c.stages.NL)} m³/h. Reduziert sind es ${fmt(c.stages.RL)}, intensiv ${fmt(c.stages.IL)}, in jedem Raum im selben Verhältnis. Bei einer Abluftanlage strömt die Zuluft durch Durchlässe in der Außenwand nach. ${low.length ? `<b>Zu wenig für die Nacht:</b> ${low.join(", ")} (unter 15 m³/h je Schläfer).` : "Jedes Schlafzimmer bekommt mindestens 15 m³/h je Schläfer."} Flure ohne eigene Luft brauchen Türen mit Spalt, damit die Luft durchkommt.</p>`;
}
TOOLS.air = {title: "Lüftungskonzept",
  run: () => ask("ventilation_check", {...climate(), ...renovated(), persons: numOf("ai-p"), moisture: numOf("ai-m"), n50: numOf("ai-n"), reason: val("ai-r"), wind: val("ai-w"), insulation: val("ai-i") || null}),
  draw(r) {
    const m = r.months, W = 640, Hh = 270, a = axes(W, Hh, 0, 12, 0, 100, "", "% Feuchte bei 20 °C", 40, 30), xs = MON.map((_, i) => i + 0.5);
    a.g = a.g.replace(/<text x="[^"]*" y="[^"]*" text-anchor="middle"[^>]*>[^<]*<\/text>/g, "");
    const line = (v, c, d = "") => `<path d="${path(xs, v.map(x => 100 * x), a.X, a.Y)}" fill="none" stroke="${c}" stroke-width="3" ${d}/>`;
    const f = r.flows, max = Math.max(r.infiltration, f.IL), bar = (t, v, c) => `<div class="bar"><span>${t}</span><i style="width:${100 * v / max}%;background:${c}"></i><em>${fmt(v)} m³/h</em></div>`;
    const cold = [10, 11, 0, 1, 2], wet = cold.filter(i => m.infiltration[i] > m.rh_limit[i]).length, wetN = cold.filter(i => m.RL[i] > m.rh_limit[i]).length;
    out("air", `<p class="verdict">${conceptText(r)}</p>
      <p class="verdict">${airCorner(wet, wetN, r.infiltration, f.RL)}</p>
      <div class="ws-res"><div><h4>Raumfeuchte und Schimmelgrenze</h4><svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Raumfeuchte je Monat">${a.g}${xs.map((x, i) => `<text x="${a.X(x)}" y="${Hh - 10}" text-anchor="middle" font-size="13" fill="var(--mute)">${MON[i]}</text>`).join("")}${line(m.rh_limit, "var(--ink)", 'stroke-dasharray="6 4"')}${line(m.infiltration, "var(--brick)")}${line(m.RL, "#d99a3d")}${line(m.NL, "var(--cold)")}</svg>
      <p class="legend"><span><i style="background:var(--ink)"></i>Schimmelgrenze (f<sub>Rsi</sub> ${fmt(r.f_rsi, 2)})</span><span><i style="background:var(--brick)"></i>nur Fugen</span><span><i style="background:#d99a3d"></i>reduzierte Lüftung</span><span><i style="background:var(--cold)"></i>Nennlüftung</span></p></div>
      <div><h4>Luftmengen: vorhanden durch Fugen, nötig nach DIN 1946-6</h4>${bar("vorhanden: Fugen", r.infiltration, "var(--brick)")}${bar("nötig: Feuchteschutz", f.FL, "var(--cold)")}${bar("nötig: reduzierte Lüftung", f.RL, "var(--cold)")}${bar("nötig: Nennlüftung", f.NL, "var(--cold)")}${bar("nötig: Intensivlüftung", f.IL, "var(--cold)")}
      <p class="note">Feuchteschutz: genug gegen Schimmel, auch wenn niemand da ist. Reduziert: Bewohner zeitweise abwesend. Nennlüftung: alle da, normaler Betrieb. Intensiv: Kochen, Waschen, Gäste.</p>
      <p class="verdict">Lüften kostet im Jahr ${kwh(r.heat.without)} Wärme, wenn Fugen und Fenster zusammen die Nennlüftung bringen${r.heat.joints >= r.heat.without ? " (hier bringen schon die Fugen mehr)" : ""}. Mit einer Anlage mit ${fmt(100 * r.heat.recovery)} % Wärmerückgewinnung sind es ${kwh(r.heat.with)} und ${kwh(r.heat.fan)} Strom. Davon gehen ${kwh(r.heat.joints)} durch die Fugen, am Gerät vorbei. ${r.heat.with > 0.8 * r.heat.without ? "<b>So undicht lohnt sich die Anlage nicht:</b> Erst abdichten." : ""} Sind alle zu Hause, stellt sich ein CO₂-Gehalt von rund ${fmt(r.co2.NL)} ppm ein (bei reduzierter Lüftung ${fmt(r.co2.RL)}, Leitwert ${fmt(r.co2.guide)}).</p></div></div>
      ${conceptRooms(r)}
      <h4>Was sich eignet</h4><ul class="note"><li><b>Durchlässe in der Außenwand oder im Fensterrahmen</b> (freie Lüftung): Für die reduzierte Lüftung müssen sie zusammen ${fmt(r.concept.inlets)} m³/h mehr bringen als die Fugen. Den Rest erledigen die Fenster.</li>
      <li><b>Abluftanlage:</b> bringt die Nennlüftung, holt aber keine Wärme zurück. Mit einem Kaminofen oder einer Gastherme, die sich die Luft aus dem Raum holt, nur nach Rücksprache mit dem Schornsteinfeger.</li>
      <li><b>Einzelgeräte oder zentrale Anlage</b> mit Wärmerückgewinnung: Nennlüftung, am besten in einem dichten Haus. CO₂, Wärme und Kosten aller Arten vergleicht „Lüftung je Raum“.</li></ul>
      <p class="note">Rechenweg nach DIN 1946-6: Fugen ${fmt({schwach: [0.04, 0.06], stark: [0.08, 0.09]}[r.concept.wind][+(r.concept.storeys > 1)], 2)} × ${fmt(r.concept.volume)} m³ × n<sub>50</sub> ${fmt(r.n50, 1)} (${r.concept.storeys > 1 ? "mehrere Geschosse" : "ein Geschoss"}, wind${r.concept.wind}). Feuchteschutz: ${r.concept.insulation === "hoch" ? "hoher" : "geringer"} Wärmeschutz, ${r.concept.occupancy === "hoch" ? "weniger als" : "mindestens"} 40 m² je Person. Windstark heißt: mehr als 3,3 m/s im Jahresmittel. Heizwärme übers Jahr mit n<sub>50</sub> × 0,07. ${fmt(r.moisture, 1)} kg Feuchte am Tag.
      Die Werte stammen aus Fachartikeln und Planungshilfen, nicht aus dem Normtext. Schallschutz, Brandschutz, Feuerstätten und die Größe der Durchlässe plant der Fachbetrieb, er unterschreibt auch das Konzept.</p>`);
  }};

// ---- ventilation room by room ---------------------------------------------------------------------------
const AIR_WAYS = {fugen: ["niemand lüftet", "var(--brick)"], stoss: ["Stoßlüften", "#d99a3d"], kipp: ["Stoßlüften, nachts gekippt", "#8f6bb3"], abluft: ["Abluftanlage", "#6f9a4a"],
  einzel: ["Einzelgeräte mit Wärmerückgewinnung", "#2a9d94"], zentral: ["zentrale Anlage mit Wärmerückgewinnung", "var(--cold)"]};
const DAMP_HOURS = 12;               // hours a day at 80 % from which mould has to be expected
const dampRooms = v => v.rooms.filter(q => q.mould >= DAMP_HOURS).length;
let lf = null;                       // the result on the page: chosen room, way to ventilate and quantity
const airNight = (v, i) => { const n = v.co2[i].length / 4; return v.co2[i].slice(0, n).reduce((a, b) => a + b, 0) / n; };   // midnight to six
function drawAir() {
  const {r, room, way, view} = lf, W = 640, Hh = 290, rh = view === "rh", k = rh ? 100 : 1, xs = r.hour;
  const series = r.variants.map(v => ({t: AIR_WAYS[v.key][0], c: AIR_WAYS[v.key][1], v: v[view][room].map(x => k * x)}));
  const top = Math.max(...series.flatMap(q => q.v)), a = axes(W, Hh, 0, 24, rh ? 0 : 400, rh ? 100 : Math.max(1200, 1.05 * top), "Uhr", rh ? "%" : "ppm", 46);
  $("lu-title").textContent = `${r.rooms[room].name}: ${rh ? "relative Feuchte" : "CO₂"} über den Tag`;
  $("lu-chart").innerHTML = `<svg id="lu-svg" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="${rh ? "Feuchte" : "CO₂"} über den Tag">${a.g}${rh ? "" : `<line x1="${a.X(0)}" x2="${a.X(24)}" y1="${a.Y(r.guide)}" y2="${a.Y(r.guide)}" stroke="var(--ink)" stroke-dasharray="6 4"/><text x="${a.X(12)}" y="${a.Y(r.guide) - 5}" text-anchor="middle" font-size="12" fill="var(--ink)">Leitwert ${fmt(r.guide)}</text>`}${series.map(q => curve(a, xs, q.v, q.c)).join("")}</svg>`;
  readout($("lu-svg"), a, xs, series, i => `${Math.floor(xs[i] - 1e-6)}:${String(Math.round(60 * (xs[i] % 1))).padStart(2, "0").replace("60", "00")} Uhr`, rh ? "%" : "ppm");
  const v = r.variants.find(q => q.key === way);
  $("lu-plans").innerHTML = lf.floors.map(f => `<div><h3>${floorTitle(f.name)}</h3>${floorSvg(f, q => {
    const i = r.rooms.findIndex(x => x.name === q.name);
    if (i < 0) return {fill: "#dddddd", ink: "#1d1a17", title: q.name + ": unbeheizt, nicht gerechnet", short: "", lines: [[12, 400, "unbeheizt"]]};
    const n = airNight(v, i), c = WARMTH((n - 420) / 2080), dark = 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2] < 140;
    return {fill: `rgb(${c})`, ink: dark ? "#fff" : "#1d1a17", title: `${q.name}: nachts ${fmt(n)} ppm CO₂, ${fmt(v.rooms[i].air)} m³/h Außenluft im Tagesmittel`, short: fmt(n), mark: i === room, lines: [[14, 800, fmt(n) + " ppm"], [11, 400, `${fmt(v.rooms[i].air)} m³/h`]]};
  }, `Grundriss ${f.name}: CO₂ nachts`)}</div>`).join("");
}
function airRoomsText(r) {
  const by = Object.fromEntries(r.variants.map(v => [v.key, v])), g = r.guide, no = by.fugen, name = v => AIR_WAYS[v.key][0];
  const good = r.variants.filter(v => v.key !== "fugen" && v.worst.co2 <= g), near = r.variants.filter(v => v.worst.co2 > g && v.worst.co2 <= 1.3 * g), t = [];
  t.push(`Lüftet niemand, liegt das CO₂ nachts im Raum ${esc(no.worst.name)} im Mittel bei <b>${fmt(no.worst.co2)} ppm</b>, der Leitwert ist ${fmt(g)}.`);
  if (no.worst.co2 > g) {
    t.push(good.length ? `Unter dem Leitwert bleiben alle Schlafzimmer mit: ${good.map(name).join(", ")}.` : "Keine der gerechneten Arten hält alle Schlafzimmer unter dem Leitwert.");
    if (near.length) t.push(`Höchstens 30 % darüber: ${near.map(v => `${name(v)} (${fmt(v.worst.co2)})`).join(", ")}.`);
    if (by.kipp.heat > 1.5 * by.stoss.heat) t.push(`Gekippte Fenster halten die Luft frisch, brauchen aber mit ${kwh(by.kipp.heat)} im Jahr viel Wärme und kühlen die Fensterlaibung aus.`);
    if (by.stoss.worst.co2 > g) t.push(`Stoßlüften am Tag hilft gegen Feuchte, aber wenig für die Nacht: ${fmt(by.stoss.worst.co2)} ppm.`);
  }
  if (by.zentral && by.zentral.heat > 0.8 * Math.max(no.heat, by.abluft.heat)) t.push("Das Haus ist so undicht, dass Wärmerückgewinnung kaum Wärme spart. Erst abdichten.");
  return t.join(" ");
}
TOOLS.luft = {title: "Lüftung je Raum",
  run: () => ask("compare_ventilation", {...climate(), ...renovated(), persons: numOf("lu-p") ?? 3, moisture: numOf("lu-m"), n50: numOf("lu-n"), level: val("lu-s"), airings: +val("lu-a"), minutes: numOf("lu-d") ?? 10,
    doors_closed: val("lu-t") === "zu", heating: val("lu-h"), energy_price: window.HL.price(val("lu-h") === "gas" ? "gas" : "wp"), electricity: window.HL.price("haus")}),
  draw(r) {
    const worst = r.rooms.findIndex(q => q.name === r.variants[0].worst.name);
    lf = {r, floors: planFloors(window.HL.house()), room: worst, way: "fugen", view: "co2"};
    const opts = (o, on) => o.map(([k, t]) => `<option value="${k}"${k === on ? " selected" : ""}>${esc(t)}</option>`).join("");
    const ex = r.variants.find(v => v.key === "abluft"), damp = r.variants[0], tight = damp.rooms.map((q, i) => q.mould >= DAMP_HOURS ? esc(r.rooms[i].name) : "").filter(Boolean);
    out("luft", `<p class="verdict">${airRoomsText(r)}</p>
      <p class="verdict">${tight.length ? `An der kältesten Ecke droht ohne Lüften Schimmel in ${tight.length === r.rooms.length ? "allen Räumen" : `diesen Räumen: ${tight.join(", ")}`}.` : "Schimmel an der kältesten Ecke droht rechnerisch auch ohne Lüften nicht."}</p>
      <div class="tbl"><table class="var plain"><thead><tr><th>Art zu lüften</th><th>CO₂ nachts im schlechtesten Schlafzimmer</th><th>Stunden je Person über ${fmt(r.guide)} ppm</th><th>Räume mit feuchter Ecke</th><th>Wärme im Jahr</th><th>Strom im Jahr</th><th>Betrieb im Jahr</th><th>Anschaffung</th><th>alles zusammen im Jahr</th></tr></thead><tbody>
      ${r.variants.map(v => `<tr><td>${key(AIR_WAYS[v.key][1], AIR_WAYS[v.key][0])}</td><td>${fmt(v.worst.co2)} ppm</td><td>${fmt(v.over, 1)}</td><td>${dampRooms(v) || "keine"}</td><td>${kwh(v.heat)}</td><td>${v.fan ? kwh(v.fan) : "–"}</td><td>${fmt(v.energy_cost + v.service)} €</td><td>${v.invest ? fmt(v.invest) + " €" : "–"}</td><td>${fmt(v.cost)} €</td></tr>`).join("")}</tbody></table></div>
      <div class="ws-btns cm-ctl"><label for="lu-room">Raum<select id="lu-room">${opts(r.rooms.map((q, i) => [i, q.name]), worst)}</select></label>
      <label for="lu-view">Zeigen<select id="lu-view">${opts([["co2", "CO₂"], ["rh", "Feuchte"]], "co2")}</select></label></div>
      <h4 id="lu-title"></h4><div id="lu-chart"></div><p class="legend">${r.variants.map(v => key(AIR_WAYS[v.key][1], AIR_WAYS[v.key][0])).join("")}</p>
      ${lf.floors.length ? `<div class="ws-btns cm-ctl"><label for="lu-way">CO₂ von Mitternacht bis 6 Uhr im Grundriss<select id="lu-way">${opts(r.variants.map(v => [v.key, AIR_WAYS[v.key][0]]), "fugen")}</select></label></div>` : ""}<div class="plans" id="lu-plans"></div>
      ${ex ? `<p class="note"><b>Abluftanlage:</b> Bei n<sub>50</sub> ${fmt(r.n50, 1)} kommen nur ${fmt(100 * ex.inlet_share)} % der Außenluft durch die Durchlässe in den Zimmern, der Rest durch Fugen irgendwo im Haus. Je dichter das Haus, desto besser kommt die Luft dort an, wo sie gebraucht wird. Mit einem Kaminofen oder einer Gastherme, die sich die Luft aus dem Raum holt, darf eine Abluftanlage nur nach Rücksprache mit dem Schornsteinfeger laufen.</p>` : `<p class="note">Eine Lüftungsanlage ist nicht gerechnet: In der Gebäudedatei fehlen Küche, Bad und WC.</p>`}
      <p class="note">Werktag im Januar, draußen ${fmt(r.theta_e, 1)} °C, jeden Tag gleich. Ein Erwachsener ist tagsüber zu Hause. Fugen übers Jahr n<sub>50</sub> × 0,07, verteilt nach Außenfläche: An windstillen Tagen ist es weniger. Die Anlagen bringen zusammen ${fmt(r.flow)} m³/h. Wo Türen sind, steht nicht in der Datei: Jedes Zimmer öffnet sich zum Flur seines Geschosses. Eine geschlossene Tür lässt 10 m³/h durch, das ist eine Annahme und ändert viel.
      Kosten sind grobe Annahmen mit Einbau, ohne Förderung, verteilt auf 20 Jahre bei 3 % Zins, Betrieb mit Filtern und Wartung. Feuchte Ecke heißt: mindestens 12 Stunden am Tag 80 % an der kältesten Außenecke (f<sub>Rsi</sub> ${fmt(r.f_rsi, 2)}). Das ist kein Lüftungskonzept nach DIN 1946-6, dafür gibt es ein eigenes Werkzeug.</p>`);
    drawAir();
    $("lu-room").addEventListener("change", e => { lf.room = +e.target.value; drawAir(); });
    $("lu-view").addEventListener("change", e => { lf.view = e.target.value; drawAir(); });
    $("lu-way")?.addEventListener("change", e => { lf.way = e.target.value; drawAir(); });
    $("lu-plans").addEventListener("click", e => { const q = e.target.closest("[data-room]"), i = q ? r.rooms.findIndex(x => x.name === q.dataset.room) : -1; if (i >= 0) { lf.room = i; $("lu-room").value = i; drawAir(); } });
  }};

// ---- airing the cellar ------------------------------------------------------------------------------------
// the answer for this moment comes from keller.js, at once and without Python
function cellarNow() {
  const ids = ["ce-ti", "ce-pi", "ce-te", "ce-pe"], v = ids.map(numOf), wall = numOf("ce-tw"), box = $("ce-now");
  if (v.some(x => x === null) || [...ids, "ce-tw"].some(id => !$(id).checkValidity())) { box.innerHTML = `<p class="note">Bitte alle vier Werte eintragen, die Feuchte zwischen 5 und 100 %.</p>`; return; }
  const [ti, pi, te, pe] = v, r = window.airingNow(ti, pi / 100, te, pe / 100, wall ?? undefined), g = fmt(Math.abs(r.water), 1), mixed = fmt(100 * r.phi_mixed);
  const head = {yes: "✓ Ja, lüften trocknet", no: "✕ Nein, Fenster zu", even: "≈ Bringt gerade nichts"}[r.answer];
  const fate = r.phi_mixed >= 1 ? "Im Keller abgekühlt könnte die Außenluft ihr Wasser nicht mehr halten, es schlägt sich nieder" : `Im Keller hätte die Außenluft ${mixed} % Feuchte`;
  const why = {yes: `${fate}. Jeder Kubikmeter getauschte Luft trägt ${g} g Wasser hinaus.${te < 5 ? " Kurz und kräftig lüften, sonst kühlen die Wände aus." : ""}`,
    no: `${fate}. Jeder Kubikmeter getauschte Luft bringt ${g} g Wasser herein.`,
    even: `${fate}, fast wie jetzt. Der Unterschied ist kleiner als die Messgenauigkeit üblicher Geräte.`}[r.answer];
  const wet = r.answer !== "yes" && r.condenses ? ` An der kältesten Wand (${fmt(r.theta_wall, 1)} °C) gibt es Tauwasser.` : "";
  box.innerHTML = `<p class="verdict ce-head" data-answer="${r.answer}"><b>${head}.</b> ${why}${wet}</p>
    <div class="badges"><span class="badge">Taupunkt Keller ${fmt(r.dew_i, 1)} °C</span><span class="badge">Taupunkt draußen ${fmt(r.dew_e, 1)} °C</span>${badge(!r.mould, r.phi_wall >= 1 ? "kälteste Wand ist nass" : `${fmt(100 * r.phi_wall)} % an der kältesten Wand${r.mould ? ", Schimmel möglich" : ""}`)}</div>
    ${r.mould && r.answer !== "yes" ? `<p class="note">Der Keller ist schon zu feucht, und Lüften hilft gerade nicht. Dann hilft ein Luftentfeuchter bei geschlossenem Fenster.</p>` : ""}`;
}
for (const id of ["ce-ti", "ce-pi", "ce-te", "ce-pe", "ce-tw"]) $(id).addEventListener("input", cellarNow);
cellarNow();
TOOLS.cellar = {title: "Keller lüften",
  run: () => ask("cellar_year", {...climate(), winter: numOf("ce-w") ?? 9, summer: numOf("ce-s") ?? 17, area: numOf("ce-a"), water: numOf("ce-g") ?? 1, n_open: numOf("ce-n") ?? 2}),
  draw(r) {
    const FULL = "Januar Februar März April Mai Juni Juli August September Oktober November Dezember".split(" ");
    const by = Object.fromEntries(r.habits.map(h => [h.key, h])), m = r.months, dry = FULL.filter((_, i) => m.dries[i] >= 0.9), damp = FULL.filter((_, i) => m.dries[i] <= 0.25);
    const least = Math.min(...r.habits.map(h => h.mould_days)), rule = by.taupunkt, days = n => `${n} ${n === 1 ? "Tag" : "Tage"}`;
    const W = 640, Hh = 270, a = axes(W, Hh, 0, 12, 40, 100, "", "% Feuchte an der kältesten Wand", 40, 30), xs = MON.map((_, i) => i + 0.5);
    a.g = a.g.replace(/<text x="[^"]*" y="[^"]*" text-anchor="middle"[^>]*>[^<]*<\/text>/g, "");
    const S = [["zu", "var(--mute)"], ["tag", "var(--brick)"], ["taupunkt", "var(--cold)"]].map(([k, c]) => ({t: by[k].label, v: by[k].phi_wall.map(x => 100 * x), c}));
    // two hues around 70 %: amber dries, blue wets
    const cell = v => { const d = Math.max(-1, Math.min(1, (v - 0.7) / 0.25)); return `<td style="background:color-mix(in srgb,${d < 0 ? "#d99a3d" : "var(--cold)"} ${Math.round(55 * Math.abs(d))}%,transparent)">${fmt(100 * v)}</td>`; };
    out("cellar", `<p class="verdict">${dry.length ? `Lüften trocknet fast immer im ${list(dry)}.` : "In keinem Monat trocknet Lüften fast immer."} ${damp.length ? `Im ${list(damp)} hilft es nur selten, meist ist die Außenluft dann zu feucht.` : ""}
      Bleibt der Keller zu, ist die kälteste Wand an ${days(by.zu.mould_days)}${by.zu.mould_days === 1 ? "" : "n"} im Jahr zu feucht. <b>Wer nur lüftet, wenn es trocknet, kommt auf ${days(rule.mould_days)}</b> und muss dafür ${fmt(rule.open_hours)} Stunden offen haben.${least > 60 ? " Ganz ohne feuchte Zeit geht es hier durch Lüften nicht. Im Sommer hilft dann ein Luftentfeuchter bei geschlossenem Fenster." : ""}</p>
      <div class="ws-res"><div><h4>So feucht wäre die Außenluft im Keller, in %</h4><div class="tbl"><table class="var heat ce-field"><thead><tr><th>Uhr</th>${r.field[0].map((_, i) => `<th>${3 * i}–${3 * i + 3}</th>`).join("")}</tr></thead><tbody>${r.field.map((q, i) => `<tr><td>${MON[i]}</td>${q.map(cell).join("")}</tr>`).join("")}</tbody></table></div>
      <p class="legend"><span><i style="background:#d99a3d"></i>unter 70 %: trocknet</span><span><i style="background:var(--cold)"></i>über 70 %: feucht, ab 100 % Tauwasser</span></p>
      <p class="note">Mittelwerte. An einzelnen Tagen ist es anders, dafür ist die Antwort oben da.</p></div>
      <div><h4>Feuchte an der kältesten Wand</h4><svg id="ce-svg" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Feuchte an der kältesten Kellerwand je Monat">${a.g}${xs.map((x, i) => `<text x="${a.X(x)}" y="${Hh - 10}" text-anchor="middle" font-size="13" fill="var(--mute)">${MON[i]}</text>`).join("")}<line x1="${a.X(0)}" x2="${a.X(12)}" y1="${a.Y(80)}" y2="${a.Y(80)}" stroke="var(--ink)" stroke-dasharray="6 4"/><text x="${a.X(12)}" y="${a.Y(80) + 15}" text-anchor="end" font-size="12" fill="var(--ink)">80 %: Schimmel möglich</text>${S.map(q => curve(a, xs, q.v, q.c)).join("")}</svg>
      <p class="legend">${S.map(q => key(q.c, q.t)).join("")}</p></div></div>
      <h4>Fünf Gewohnheiten im Vergleich</h4><div class="tbl"><table class="var plain"><thead><tr><th>Fenster</th><th>Wand zu feucht, Tage</th><th>Tauwasser, Tage</th><th>offen, Stunden</th><th>Wasser hinaus Juni bis August, l</th></tr></thead><tbody>
      ${r.habits.map(h => `<tr${h.key === "taupunkt" ? ' class="sel"' : ""}><td>${esc(h.label)}</td><td>${h.mould_days}</td><td>${h.wet_days}</td><td>${fmt(h.open_hours)}</td><td>${h.out_summer < 0 ? "−" : ""}${fmt(Math.abs(h.out_summer))}</td></tr>`).join("")}</tbody></table></div>
      <p class="note">Keller mit ${fmt(r.area)} m²${r.area_from === "house" ? " (Kellerdecke des Hauses)" : r.area_from === "assumed" ? " (angenommen, das Haus hat keinen Keller in der Datei)" : ""} und 2,1 m Höhe. Zu feucht heißt: im Tagesmittel mindestens 80 % an der kältesten Wand, die 2 K kälter ist als die Kellerluft. Geschlossen wechselt die Luft 0,1-mal je Stunde. „Nur offen, wenn es trocknet“ heißt: Taupunkt draußen mindestens 1 K tiefer, kein Frost, Keller über 60 % Feuchte. So arbeitet auch eine Taupunktsteuerung mit Lüfter.
      Vereinfacht: Die Wände speichern Feuchte mit einem festen Wert, und Lüften ändert die Kellertemperatur nicht. In Wirklichkeit kühlt Dauerlüften den Keller im Winter aus. Gegen Wasser, das durch die Wand drückt, hilft Lüften nicht, das ist ein Fall für die Abdichtung.</p>`);
    readout($("ce-svg"), a, xs, S, i => MON[i], "%");
  }};

// ---- small levers ------------------------------------------------------------------------------------------
TOOLS.hebel = {title: "Kleine Hebel",
  run: () => ask("small_levers", {...climate(), heating: val("lv-h"), persons: numOf("lv-p") ?? 3, cellar_pipes: numOf("lv-r") || 0,
    circulation: numOf("lv-z") || 0, gas: window.HL.price("gas"), electricity: window.HL.price(val("lv-h") === "waermepumpe" ? "wp" : "haus")}),
  draw(r) {
    const L = r.levers, m = Math.max(...L.map(x => x.final), 1), t = r.together, share = 100 * t.final / r.state.final;
    out("hebel", `<p class="verdict">Zusammen sparen die kleinen Hebel rund <b>${kwh(t.final)} im Jahr</b>, ${fmt(share)} % des heutigen Verbrauchs von ${kwh(r.state.final)}, und ${fmt(t.euro)} € Energiekosten. Sie kosten zusammen etwa ${fmt(t.cost)} €.</p>
      <div class="tbl"><table class="var"><thead><tr><th>Hebel</th><th>Kosten</th><th>spart im Jahr</th><th>€ im Jahr</th><th>ct je kWh</th><th>Amortisation</th></tr></thead><tbody>
      ${L.map(x => `<tr><td>${esc(x.label)}<br><small>${esc(x.note)}</small></td><td>${x.cost ? fmt(x.cost) + " €" : "nichts"}</td><td>${kwh(x.final)}</td><td>${fmt(x.euro)}</td><td>${x.ct === null ? "–" : fmt(x.ct, 1)}</td><td>${x.payback === null ? "–" : x.payback < 0.1 ? "sofort" : fmt(x.payback, 1) + " Jahre"}</td></tr>`).join("")}</tbody></table></div>
      <h4>Eingesparte Endenergie je Hebel</h4>${L.map(x => `<div class="bar"><span>${esc(x.label)}</span><i style="width:${100 * Math.max(x.final, 0) / m}%"></i><em>${fmt(x.final)} kWh</em></div>`).join("")}
      <p class="note">Jeder Hebel ist allein gerechnet, zusammen wirken sie etwas weniger als die Summe: Die erste Zeile oben rechnet sie gemeinsam. Kosten sind grobe Annahmen mit Eigenleistung; die Kosten je Kilowattstunde verteilen sie auf 15 Jahre bei 3 % Zins. Lüfter gegen Schimmel kosten Energie und stehen deshalb nicht in der Liste. Womit es sich zu beginnen lohnt, steht in der Hilfe: <a href="hilfe.html#hilfe=w-massnahmen" data-hilfe="w-massnahmen">Welche Maßnahme, in welcher Reihenfolge?</a></p>`);
  }};

// ---- report ----------------------------------------------------------------------------------------------
const hasCircuits = () => { const z = window.HL.house().heating; return !!z && Array.isArray(z.circuits) && z.circuits.length > 0; };
const reportable = LIST.map(([k]) => k).filter(k => k !== "report");
const title = titleOf;
function reportList() {
  const done = reportable.filter(k => results[k]), open = reportable.filter(k => !results[k] && k !== "data");
  $("re-list").textContent = (done.length ? "Im Bericht: " + done.map(title).join(", ") + ". " : "Noch ist kein Werkzeug gerechnet, der Bericht enthält dann nur das Haus. ") + (open.length ? "Noch nicht gerechnet: " + open.map(title).join(", ") + "." : "");
}
$("re-all").addEventListener("click", async () => {
  $("t-report-err").textContent = "";
  const failed = [];
  // the consumption needs a number from the bill, the measurements need files: never computed with placeholders
  for (const k of reportable) if (!results[k] && !["use", "data"].includes(k) && !(await run(k))) failed.push(title(k));
  reportList();
  const t = [];
  if (failed.length) t.push("Nicht gerechnet: " + failed.join(", ") + ". Der Grund steht beim Werkzeug.");
  if (!results.use) t.push("Den Verbrauch bitte selbst eintragen und abgleichen.");
  $("t-report-err").textContent = t.join(" ");
});
// what each part of the report asks and how to read it: the reader has not seen this page
const READ = {
  plan: "Welche Maßnahme bringt was, was kostet sie, und in welcher Reihenfolge? Die Maßnahmen bauen aufeinander auf: Jede Zeile zeigt das Haus, nachdem auch dieser Schritt erledigt ist. „Heute“ ist das unveränderte Haus.",
  hebel: "Was spart Energie, ohne das Haus zu sanieren? Jede Zeile ist eine Kleinigkeit, allein gegen das Haus heute gerechnet. Oben steht, was eine eingesparte Kilowattstunde am wenigsten kostet. Alle zusammen sparen etwas weniger als die Summe.",
  summer: "Wie heiß werden die Räume ohne Klimaanlage? Eine Kelvinstunde heißt: eine Stunde lang ein Grad über der Grenztemperatur. Je länger der Balken, desto mehr Hitze im Jahr. Verglichen werden das Haus, wie es ist, mit Sonnenschutz, mit offenen Fenstern in der Nacht und mit beidem.",
  week: "Was passiert in einer Hitzewelle? Gerechnet sind drei gewöhnliche Sommerwochen und danach einige heiße, wolkenlose Tage. Die Balken zeigen, wie viel Wärme an einem heißen Tag auf welchem Weg in das Zimmer kommt (rot) oder es verlässt (blau).",
  comfort: "Wann und wo fühlt man sich im Haus wohl? In den Streifen steht jede Spalte für einen Tag und jede Zeile für eine Stunde, unten Mitternacht, oben der späte Abend. Blau heißt zu kühl, rot zu warm, grau behaglich. Die Grundrisse zeigen denselben Maßstab für einen einzelnen Zeitpunkt.",
  cold: "Wie lange bleibt das Haus warm, wenn die Heizung ausfällt? Und was bringt eine Nachtabsenkung? Sie spart Wärme, weil das Haus nachts kühler ist. Dafür muss die Heizung morgens mehr leisten, und eine Wärmepumpe arbeitet mit heißerem Wasser schlechter.",
  night: "Lohnt es sich, nachts weniger zu heizen? Jeder Heizkreis ist einzeln gerechnet, vom etwas kühleren Wasser bis zum Abschalten. Ein kühleres Haus verliert weniger Wärme, muss aber morgens wieder warm werden. Ein Vorschlag steht nur dort, wo die Räume nicht zu kalt und rechtzeitig wieder warm werden.",
  mould: "An Ecken und Anschlüssen ist die Wand innen kälter als in der Fläche. Die Bilder zeigen Schnitte durch das Bauteil mit der Temperatur im Inneren, bei 20 °C im Raum und −5 °C draußen. Das farbige Band an der Innenseite zeigt das Schimmelrisiko. Unter 12,6 °C an der Oberfläche kann bei 50 % Raumfeuchte Schimmel wachsen.",
  inner: "Eine Innendämmung macht die alte Wand kälter, sie trocknet dann schlechter. Gerechnet ist, wie viel Wasser über die Jahre in der Wand steckt und wie feucht es hinter der Dämmung wird, mit Regen auf der Fassade und zum Vergleich ohne. Bis 80 % wächst kein Schimmel, über 95 % ist es zu nass.",
  roof: "Ist ein Holzdach außen dicht, trocknet es nur nach innen. Gerechnet ist, wie feucht das Holz unter der Bahn über die Jahre wird, mit üblichen und mit ungünstigen Annahmen. Bleibt die Kurve unter der gestrichelten Grenze und gleicht ein Jahr dem anderen, ist das Dach trocken genug.",
  range: "U-Werte alter Bauteile sind geschätzt, also ist auch die Heizlast unsicher. Dafür wurde sie viele Male mit zufällig veränderten Werten gerechnet. Das erste Bild zeigt, welche Heizlasten dabei wie oft herauskamen, zwischen den blauen Linien liegen 90 von 100. Das zweite zeigt, welches Nachmessen die Unsicherheit am stärksten verkleinert.",
  use: "Passt die Rechnung zum tatsächlichen Verbrauch? Die rote Linie zeigt den gerechneten Verbrauch, wenn alle Räume wärmer oder kühler sind als in der Norm (0 heißt: Normtemperatur). Wo sie die gestrichelte Linie trifft, stimmen Rechnung und Verbrauch überein.",
  data: "Was sagen eigene Messungen über das Haus? Aus Temperaturen und Wärmestrom oder Heizleistung folgt, wie viel Wärme eine Wand oder das ganze Haus wirklich verliert. Daneben steht der Wert, mit dem die übrigen Teile des Berichts rechnen.",
  heat: "Welche neue Heizung kostet über die Jahre am wenigsten, und wie viel CO₂ verursacht sie? Der helle Teil der Balken ist die Anschaffung nach Förderung, der kräftige Teil Energie und Wartung. Im Liniendiagramm beginnt jede Heizung bei ihrer Anschaffung. Je flacher die Linie steigt, desto billiger ist der Betrieb.",
  hp: "Welche Luft-Wasser-Wärmepumpe passt zum Haus, wie viel Strom braucht sie, was kommt vom Dach, und ist sie für den Nachbarn leise genug? Unter dem Bivalenzpunkt reicht ihre Leistung nicht mehr allein, dann hilft der elektrische Heizstab.",
  wpv: "Was machen verschiedene Wärmepumpen in diesem Haus? Alle bekommen dieselbe Wärme zu liefern, mit derselben Heizkurve und demselben Wetter. Die Balken zeigen den Strom im Jahr. Ein kurzer Balken ist gut, ein langes rotes Stück heißt: Das Gerät ist zu klein, oder das Wasser muss heißer sein, als es kann.",
  wpa: "Was muss sich an der alten Heizung ändern, damit eine Wärmepumpe gut läuft? Die Liste reicht vom kleinsten bis zum größten Umbau. Jeder nimmt die billigsten Eingriffe, mit denen alle Räume warm werden. Kühleres Wasser spart Strom, kostet aber mehr Heizkörper. Darunter steht der ausgewählte Umbau im Einzelnen.",
  topo: "Experimentell: Lassen sich die Heizkörper besser anschließen und dabei möglichst viele alte Rohre weiter nutzen? Verglichen werden drei Zustände: die Heizung heute, die alten Rohre nur hergerichtet und abgeglichen, und die neue Verrohrung. Wechselt das Gerät, stehen die beiden letzten mit dem neuen da. So sieht man, was der Umbau selbst bringt. Die Tabelle am Ende nennt alle Annahmen.",
  hb: "Bekommt jeder Heizkörper das Wasser, das er braucht, und passt es zum Wärmeerzeuger? Eine Wärmepumpe braucht viel Wasser und wenig Vorlauf, ein Brennwertkessel einen kühlen Rücklauf. Das Strangschema zeigt, in welcher Reihenfolge das Wasser vom Gerät zu den Heizkörpern kommt und wie viel jeder bekommt. Danach steht, wie die Heizungspumpe einzustellen ist und was Spreizung, Brennwert, Arbeitszahl und Weiche damit zu tun haben.",
  dhw: "Wie viel der Wärme für das Warmwasser kommt am Hahn an? Speicher und Rohre sind Tag und Nacht warm und geben Wärme ab, vor allem, wenn eine Zirkulationspumpe das Wasser im Kreis führt. Zu kalt darf es aber auch nicht sein: Zwischen 25 und 45 °C vermehren sich Legionellen.",
  cellar: "Wann trocknet Lüften den Keller, und wann holt es Wasser hinein? Die erste Tabelle zeigt, wie feucht die Außenluft wäre, wenn sie im Keller abgekühlt oder erwärmt ist. Blau heißt feucht. Das Bild zeigt die Feuchte an der kältesten Kellerwand je nach Lüftungsgewohnheit. Über 80 % kann Schimmel wachsen.",
  luft: "Wie gut ist die Luft in jedem einzelnen Zimmer, wenn nachts die Türen zu sind? Verglichen sind sechs Arten zu lüften an einem Januartag. Unter 1000 ppm CO₂ gilt die Luft als unbedenklich, über 2000 ppm als inakzeptabel. Die Tabelle nennt auch, was Wärme, Strom und Anschaffung im Jahr kosten.",
  air: "Reicht die Luft, die durch Fugen strömt, um das Haus trocken zu halten, auch wenn niemand lüftet? Und wie viel Luft braucht jeder Raum nach DIN 1946-6? Im ersten Bild ist Schimmel möglich, wo eine farbige Linie über der gestrichelten liegt.",
};
const NAME = {plan: "Sanierungsfahrplan und Kosten", hebel: "Kleine Hebel ohne Sanierung", summer: "Hitze im Sommer", week: "Hitzewoche", comfort: "Behaglichkeit nach Raum und Zeit", night: "Nachtabsenkung je Heizkreis", topo: "Rohre neu ordnen (experimentell)", cold: "Auskühlen und Aufheizen", mould: "Schimmel an Ecken und Anschlüssen", inner: "Innendämmung über mehrere Jahre", roof: "Holzdach über mehrere Jahre", range: "Sicherheit der Heizlast",
  use: "Rechnung und Verbrauch", data: "Eigene Messungen", heat: "Heizungen im Vergleich", hp: "Wärmepumpe und Photovoltaik", wpv: "Wärmepumpen im selben Haus", wpa: "Wärmepumpe mit wenig Aufwand auslegen", hb: "Hydraulischer Abgleich", dhw: "Warmwasser und Zirkulation", air: "Lüftungskonzept", luft: "Lüftung Raum für Raum", cellar: "Keller lüften"};
// one line per tool for the first page
const SUM = {
  hebel: r => `Kleine Hebel sparen zusammen ${kwh(r.together.final)} und ${fmt(r.together.euro)} € im Jahr und kosten etwa ${fmt(r.together.cost)} €.`,
  plan(r) { const a = r.steps[0], b = r.steps[r.steps.length - 1], n = Object.values(r.notes), c = n.reduce((s, x) => s + x.cost, 0), g = n.reduce((s, x) => s + x.subsidy, 0);
    return `Mit ${r.steps.slice(1).map(s => esc(s.measure)).join(", ")} sinkt die Heizlast von ${fmt(a.phi_HL / 1000, 1)} auf ${fmt(b.phi_HL / 1000, 1)} kW, die Energiekosten sinken von ${fmt(a.cost)} auf ${fmt(b.cost)} € im Jahr. Die Maßnahmen kosten ${fmt(c)} €${g ? `, nach Förderung ${fmt(c - g)} €` : ""}.`; },
  summer(r) { const n = c => c.Kh.filter(v => v > r.limit).length; return `${n(r.cases[0])} von ${r.rooms.length} Räumen werden im Sommer zu heiß, mit Sonnenschutz und Nachtlüftung ${n(r.cases[3]) || "keiner"}. Am wärmsten: ${esc(r.worst)}.`; },
  week(r) { const i = r.rooms.indexOf(r.room), c = k => r.cases.find(x => x.key === k); return `In einer Hitzewelle mit ${fmt(r.peak)} °C wird es im Raum ${esc(r.room)} bis ${fmt(c("base").max[i], 1)} °C warm, mit allen Maßnahmen zusammen bis ${fmt(c("all").max[i], 1)} °C.`; },
  comfort: r => comfortText(r),
  cold(r) { const o = r.outage, y = r.year; return `Fällt die Heizung bei ${fmt(r.theta_e)} °C aus, ist das Haus ${o.hours16 === null ? "nach Tagen noch über 16 °C warm" : `nach rund ${hrs(o.hours16)} auf 16 °C abgekühlt`}. Nachts ${fmt(r.setback, r.setback % 1 ? 1 : 0)} K abzusenken spart ${fmt(100 * (1 - y.Q / y.Q0))} % Wärme, bei einer Wärmepumpe ${fmt(100 * (1 - y.W / y.W0))} % Strom.`; },
  night: r => (r.drafted ? "Mit vorgeschlagenen, nicht mit den echten Heizkörpern gerechnet. " : "") + r.circuits.map(c => { const q = c.best === null ? null : c.rows[c.best]; return `${esc(c.name)}: ${q ? `nachts ${nightName(q)} spart ${fmt(q.saving)} € im Jahr` : "nachts durchheizen, Absenken lohnt sich kaum"}.`; }).join(" "),
  mould(r) { const b = r.details.filter(d => !d.ok); return b.length ? `Zu kalt sind bei −5 °C draußen: ${b.map(d => `${esc(d.name)} (${fmt(d.theta_si, 1)} °C)`).join(", ")}. Nötig sind 12,6 °C.` : "Alle geprüften Anschlüsse bleiben warm genug."; },
  inner: r => `${{kritisch: "Mit dieser Innendämmung wird die Wand zu nass", offen: "Mit dieser Innendämmung wird die Wand nach den gerechneten Jahren noch nasser", bedingt: "Diese Innendämmung geht nur mit mineralischen Schichten dahinter", gut: "Hinter dieser Innendämmung bleibt die Wand trocken genug"}[r.verdict]}: bis ${fmt(100 * r.cases.innen.phi_max)} % Feuchte an der alten Wand, ohne Regen auf der Fassade bis ${fmt(100 * r.cases.trocken.phi_max)} %.`,
  roof: r => `${{gut: "Das Dach bleibt trocken", knapp: "Das Dach bleibt trocken, hat aber keine Reserve", steigt: "Das Dach wird jedes Jahr nasser", nass: "Das Dach wird zu nass"}[r.verdict]}: Das Holz wird bis ${fmt(100 * r.cases.mittel.u_max, 1)} % feucht, erlaubt sind ${fmt(100 * r.limit)} %.${r.glaser.passed && r.verdict !== "gut" ? " Das Glaser-Verfahren zeigt das nicht." : ""}`,
  range: r => `Die Heizlast liegt mit 90 % Sicherheit zwischen ${fmt(r.p5 / 1000, 1)} und ${fmt(r.p95 / 1000, 1)} kW.`,
  use: r => `Der gemessene Verbrauch beträgt ${fmt(100 * r.ratio)} % des gerechneten.`,
  data: r => (r.example ? "Simuliertes Beispiel, keine echte Messung: " : "") + (r.kind === "wall" ? `Der gemessene U-Wert ${r.label ? `des Bauteils ${esc(r.label)} ` : ""}beträgt ${fmt(r.U, 2)} W/(m²K)${r.U_file ? `, angenommen sind ${fmt(r.U_file, 2)}` : ""}.` : `Das Haus verliert gemessen ${fmt(r.H)} W je Grad Temperaturunterschied, angenommen sind ${fmt(r.H_file)}.`),
  heat(r) { const S = [...r.systems].sort((a, b) => a.total - b.total); return `Über ${r.years.length} Jahre kostet mit Anschaffung, Förderung, Energie und Wartung: ${S.map(s => `${s.label} ${fmt(s.total / 1000)} Tsd. €`).join(", ")}.`; },
  hp: r => `Eine Wärmepumpe mit ${fmt(r.power, 1)} kW erreicht die Jahresarbeitszahl ${fmt(r.spf_total, 1)} bei ${fmt(r.theta_v)} °C Vorlauf am kältesten Tag.`,
  wpv: r => wpvText(r),
  topo: r => "Experimentell. " + (r.drafted ? "Mit vorgeschlagenen, nicht mit den echten Heizkörpern gerechnet. " : "") + TOOLS.topo.verdict(r),
  wpa: r => (r.drafted ? "Mit vorgeschlagenen, nicht mit den echten Heizkörpern gerechnet. " : "") + wpaText(r),
  hb: r => (r.drafted ? "Mit vorgeschlagenen, nicht mit den echten Heizkörpern gerechnet. " : "") + (r.source === "gas" ? `Mit Gaskessel und ${fmt(r.theta_v)} °C Vorlauf nehmen die Heizkreise ${fmt(r.flow_circuits)} l/h, das Wasser kommt am kältesten Tag mit ${fmt(r.theta_r_hp)} °C zurück. ${fmt(100 * r.boiler.condensing)} % der Wärme fallen mit Kondensation an.` : `Die Heizkreise nehmen bei ${fmt(r.theta_v)} °C Vorlauf ${fmt(r.flow_circuits)} l/h, die Wärmepumpe braucht mindestens ${fmt(r.flow_min)} l/h${r.separator && !r.separator_file ? ". Ein Trennspeicher oder mehr offene Heizkörper sind nötig" : ""}.`) + r.control.pumps.filter(p => p.ok && p.mode !== "flow").map(p => ` ${esc(pumpName(p))}: ${PUMP_MODE[p.mode]}, ${fmt(p.setting, 1)} m (${watts(p)}).`).join(""),
  dhw: r => `Speicher und Rohre verlieren ${kwh(r.heat - r.useful)} im Jahr, am Hahn kommen ${kwh(r.useful)} an. Warmwasser kostet ${fmt(r.cost)} € im Jahr.${r.levers.length && r.levers[0].euro > 0 ? ` Am meisten spart: ${esc(r.levers[0].label)} (${fmt(r.levers[0].euro)} € im Jahr).` : ""}`,
  cellar(r) { const z = r.habits.find(x => x.key === "zu"), t = r.habits.find(x => x.key === "taupunkt"); return `Bleibt der Keller zu, ist es an der kältesten Wand an ${z.mould_days} Tagen im Jahr zu feucht (80 % und mehr). Wer nur lüftet, wenn es trocknet, kommt auf ${t.mould_days} Tage.`; },
  luft: r => airRoomsText(r).replace(/<\/?b>/g, ""),
  air: r => r.needed ? "Die Fugen allein halten das Haus nicht trocken, eine lüftungstechnische Maßnahme ist nötig." : "Die Luft durch die Fugen reicht rechnerisch für den Feuchteschutz.",
};
const row = (k, v) => `<div><span>${k}</span><b>${v}</b></div>`;
// ---- the view "Heizung": the state of its tools, and a report of its own ----
const HEATING = ["hb", ...toolsIn("heizen").filter(k => k !== "hb")];
const RUN_FIRST = "Noch nicht gerechnet";
// the main number of a tool, short enough for its line in the list
const BRIEF = {
  hb: r => `${r.source === "gas" ? "Gaskessel" : "Wärmepumpe"}, ${fmt(r.theta_v)} °C Vorlauf${r.control.pumps.filter(p => p.ok && p.mode !== "flow").slice(0, 1).map(p => `, Pumpe ${pumpName(p)} auf ${fmt(p.setting, 1)} m`).join("")}`,
  dhw: r => `${fmt(r.cost)} € im Jahr`,
  night(r) { const n = r.circuits.filter(c => c.best !== null), e = r.together ? r.together.saving : n.length ? n[0].rows[n[0].best].saving : 0; return n.length ? `Vorschlag: ${n.length === 1 ? nightName(n[0].rows[n[0].best]) + ", " : ""}spart ${fmt(e)} € im Jahr` : "Lohnt sich kaum"; },
  cold: r => r.outage.hours16 === null ? "Bleibt tagelang über 16 °C" : `Nach ${hrs(r.outage.hours16)} auf 16 °C`,
  heat(r) { const s = r.systems.reduce((a, b) => b.total < a.total ? b : a); return `Am günstigsten: ${s.label}`; },
  wpa(r) { const d = r.designs.find(x => x.tags.includes("guenstig")) || r.designs[0]; return `${effort(d)}, ${fmt(d.theta_v)} °C Vorlauf`; },
  topo(r) { const p = r.proposals[0]; return p && p.worth ? `Neue Verrohrung für ${eur(p.state.invest)}` : "Die heutige Verrohrung kann bleiben"; },
  wpv(r) { const u = r.units.find(x => x.unmet < 1); return u ? `Am sparsamsten: ${u.name}` : "Kein Gerät reicht allein"; },
  hp: r => `${fmt(r.power, 1)} kW, Jahresarbeitszahl ${fmt(r.spf_total, 1)}`,
};
const without = new Set();               // computed parts the user left out of the PDF
function drawHeatingView() {
  const ok = window.HL.hasSource(), r = results.hb ? answers.hb : null, more = HEATING.filter(k => k !== "hb"), done = more.filter(k => results[k]);
  $("hu-missing").hidden = ok; $("hu-export").hidden = !ok;
  for (const k of HEATING) $("kz-" + k).textContent = results[k] ? BRIEF[k](answers[k]) : RUN_FIRST;
  $("hu-now").innerHTML = r ? `${r.drafted ? `<p class="note">Gerechnet mit ${r.own ? "den Angaben aus dem Formular" : "vorgeschlagenen Heizkörpern, noch nicht mit Ihren"}.</p>` : ""}${riserDiagram(r)}<p class="legend">${key("var(--brick)", "Vorlauf")}${key("var(--cold)", "Rücklauf")}${key("#c98a00", "enges Rohr oder kritisches Ventil")}</p>`
    : ok ? `<p class="weiter"><button type="button" class="haupt" data-go="hb" data-now>Meine Heizung rechnen</button><span>zeigt Strangschema, Ventile und Pumpe</span></p>` : "";
  $("hu-parts").innerHTML = done.map(k => check("hu-" + k, titleOf(k), !without.has(k))).join("") + (done.length < more.length ? `<p class="note">Noch nicht gerechnet: ${more.filter(k => !results[k]).map(k => `<a href="#t-${k}">${titleOf(k)}</a>`).join(", ")}.</p>` : "");
}
$("hu-parts").addEventListener("change", e => { const k = e.target.id.slice(3); if (e.target.checked) without.delete(k); else without.add(k); });
// the schematic of the calculated state as a picture; matplotlib draws it in the browser
async function heatingSchematic(r) {
  pyStatus("Zeichne das Hydraulikschema …");
  await pyPackage("matplotlib");
  const s = await ask("heating_schematic", {...renovated(), source: r.source, floor: r.floor, spread: r.spread, theta_v: r.theta_v, flow_min: r.flow_min}, r.text);
  return "data:image/svg+xml," + encodeURIComponent(s.svg);
}
const stateNote = k => !AS_IS.includes(k) && val("zu") === "saniert" ? " Gilt nach den Maßnahmen." : "";
const chapter = k => `<section class="new"><h2>${NAME[k]}</h2><p class="lede">${READ[k]}</p>${inputsOf(k)}${$("t-" + k + "-out").innerHTML}</section>`;
const wordsIn = body => { const t = body.textContent.toLowerCase(), plain = w => w.replace(/<[^>]*>/g, "").toLowerCase();
  const has = x => x.length > 6 ? t.includes(x) : new RegExp(`(?<![\\p{L}\\d])${x}(?![\\p{L}\\d])`, "u").test(t);   // "COP" and "Fc" also occur inside other words
  return window.HILFE.ALL.filter(([w]) => plain(w).replace(/\(.*?\)/g, "").split(",").some(x => has(x.trim()))); };
// what belongs together stays on one page: a wide riser diagram gets a landscape page with its heading and legend
function wideDiagrams(body) {
  for (const svg of body.querySelectorAll('svg[aria-label^="Strangschema"]')) {
    if (svg.viewBox.baseVal.width < 900) continue;
    const box = svg.parentElement, page = document.createElement("div"), head = box.previousElementSibling, legend = box.nextElementSibling;
    page.className = "quer";
    box.before(page);
    page.append(...[head?.tagName === "H4" && head, svg, legend?.classList.contains("legend") && legend].filter(Boolean));
    box.remove();
  }
}
function buildHeatingReport(schema) {
  const h = window.HL.house(), r = answers.hb, keys = HEATING.filter(k => results[k] && !without.has(k)), by = val("re-b").trim(), rooms = h.heating?.rooms || [];
  const body = document.createElement("div");
  body.innerHTML = `<h1>Heizung: ${esc(h.label.replace(/ \(eigenes\)$/, ""))}</h1><p class="lede">Stand ${new Date().toLocaleDateString("de-DE", {day: "numeric", month: "long", year: "numeric"})}${by ? ", bearbeitet von " + esc(by) : ""}</p>
    <p class="verdict">Schema, Ventilwerte und Pumpeneinstellung der Heizung${keys.length > 1 ? `, dazu ${list(keys.slice(1).map(titleOf))}` : ""}. Alle Werte sind gerechnet, nicht gemessen.</p>
    <section><h2>Das Wichtigste</h2><ul>${keys.map(k => `<li><b>${NAME[k]}.</b> ${SUM[k](answers[k])}${stateNote(k)}</li>`).join("")}</ul></section>
    <section class="keep"><h2>Haus und Heizkörper heute</h2><div class="figs">${fig(fmt(h.area) + " m²", "beheizte Fläche")}${fig(fmt(h.phi_HL / 1000, 1) + " kW", `Heizlast bei ${fmt(h.theta_e)} °C draußen`)}</div>
    ${rooms.length ? `<table class="var"><tr><th>Raum</th><th>Temperatur</th><th>Heizlast</th><th style="text-align:left">Heizflächen</th><th>Normleistung</th></tr>${rooms.map(q => `<tr><td>${esc(q.name)}</td><td>${fmt(q.theta)} °C</td><td>${fmt(q.phi)} W</td><td style="text-align:left;white-space:normal">${q.emitters.map(e => esc(e.label)).join("<br>")}</td><td>${fmt(q.emitters.reduce((a, e) => a + e.phi_n, 0))} W</td></tr>`).join("")}</table>` : `<p class="note">Zu diesem Haus sind noch keine Heizkörper eingetragen.</p>`}</section>
    ${schema ? `<section class="quer"><h2>Hydraulikschema</h2><p class="note">Kältester Tag, alle Ventile abgeglichen. Farbe: Wassertemperatur. An jedem Heizkörper stehen Wassermenge, Vorlauf → Rücklauf und Wärme, an jeder Pumpe Wassermenge und Förderhöhe. Hier ist das ganze Rohrnetz durchgerechnet, deshalb weichen die Zahlen um wenige Prozent von der Ventiltabelle ab. Zum Einstellen gilt die Tabelle.${r.source === "gas" ? "" : " WP: Wärmepumpe."}${r.separator && !r.separator_file ? " Gezeichnet ist die Anlage ohne den nötigen Trennspeicher." : ""}</p><img src="${schema}" alt="Hydraulikschema der Heizkreise mit Pumpen, Ventilen und Wassertemperaturen"></section>` : ""}
    ${keys.map(k => chapter(k)).join("")}
    <p class="note">Erstellt mit dem Hauslabor von homesweethome. Zur Orientierung. Die verbindliche Auslegung macht der Fachbetrieb.</p>`;
  const words = wordsIn(body), last = body.lastElementChild;
  last.insertAdjacentHTML("beforebegin", `<section class="new"><h2>Begriffe</h2><dl>${words.map(([w, t]) => `<dt>${w}</dt><dd>${t}</dd>`).join("")}</dl></section>`);
  // the valves right behind the riser diagram they belong to
  const valves = body.querySelector(".ventile"), title = document.createElement("h4"), unit = document.createElement("div");
  title.textContent = valves.querySelector("summary").textContent;
  valves.querySelector("summary").remove();
  unit.className = "keep"; unit.append(title, ...valves.childNodes);
  valves.remove();
  body.querySelector('svg[aria-label^="Strangschema"]').parentElement.nextElementSibling.after(unit);
  wideDiagrams(body);
  toPrint(body);
}
$("hu-print").addEventListener("click", async () => {
  const b = $("hu-print"), err = t => { $("hu-err").textContent = t; };
  b.disabled = true; err("");
  try {
    if (!results.hb && !(await run("hb"))) { err($("t-hb-err").textContent || "Die Angaben haben sich beim Rechnen geändert. Bitte noch einmal versuchen."); return; }
    let schema = null;
    try { schema = await heatingSchematic(answers.hb); }
    catch (e) { console.error(e); err("Das Hydraulikschema ließ sich nicht zeichnen, das PDF enthält nur das Strangschema. Meist hilft es, die Verbindung zu prüfen und es noch einmal zu versuchen."); }
    if (!results.hb) { err("Die Angaben haben sich inzwischen geändert. Bitte noch einmal versuchen."); return; }
    buildHeatingReport(schema);
    await printReport();
  } finally { pyStatus(""); b.disabled = false; }
});
// the form of a tool as text: label and present value
function inputsOf(k) {
  const rows = [...$("t-" + k).querySelectorAll(".ws-top:not(.now) label")].filter(l => !l.closest("#hf-body") && l.style.display !== "none").map(l => {
    const el = l.querySelector("select, input"), c = l.cloneNode(true);
    if (el.type === "checkbox") return row(l.textContent.trim(), el.checked ? "ja" : "nein");
    for (const x of c.querySelectorAll("select, input, small")) x.remove();
    const v = el.tagName === "SELECT" ? (el.selectedOptions[0] || {}).text || "" : el.type === "number" && el.value ? el.valueAsNumber.toLocaleString("de-DE") : el.value || el.placeholder;
    return row(c.innerHTML.trim(), esc(v));
  });
  if (k === "plan") rows.push(row("CO₂-Preis ab 2028", esc($("k-szen").selectedOptions[0].text)));
  if (k === "heat") rows.push(...HEAT.filter(([q]) => $("ht-on-" + q).checked).map(([q, t]) => row(t, `${fmt(numOf("ht-inv-" + q) || 0)} €, Wartung ${fmt(numOf("ht-m-" + q) || 0)} €/Jahr`)), row("CO₂-Preis ab 2028", esc($("k-szen").selectedOptions[0].text)));
  return `<h4>Eingaben</h4><div class="in">${rows.join("")}</div>`;
}
const FLOOR = {KG: "Kellergeschoss", EG: "Erdgeschoss", OG: "Obergeschoss", DG: "Dachgeschoss"};
function buildReport() {
  const h = window.HL.house(), hl = h.heatload, clone = id => $(id).innerHTML, done = reportable.filter(k => results[k]), hw = window.HL.hints(), ch = window.HL.changes();
  const cons = (h.constructions || []).map(c => `<tr><td>${esc(c.label || c.name)}</td><td>${fmt(c.area)} m²</td><td>${fmt(c.U, 2)}</td><td style="text-align:left;white-space:normal">${c.layers ? c.layers.map(l => `${esc(l.air ? "Luft" : l.name || l.parts.map(p => p.name).join(" / "))} ${fmt(1000 * l.d)} mm`).join(", ") : esc(c.glazing ? `${c.glazing}, Rahmen ${c.frame}` : "nur U-Wert bekannt")}</td></tr>`).join("");
  const kl = $("klima").selectedOptions[0].text, by = val("re-b").trim(), short = (h.floors || []).map(f => f.name).filter(n => FLOOR[n]);
  const body = document.createElement("div");
  body.innerHTML = `<h1>${esc(val("re-t").trim() || h.label.replace(/ \(eigenes\)$/, ""))}</h1><p class="lede">Energetische Untersuchung vom ${new Date().toLocaleDateString("de-DE", {day: "numeric", month: "long", year: "numeric"})}${by ? ", bearbeitet von " + esc(by) : ""}</p>
    <p class="verdict">Dieser Bericht beschreibt, wie viel Wärme das Haus verliert, was Verbesserungen bringen und kosten und worauf dabei zu achten ist. Grundlage ist eine Beschreibung des Hauses mit Räumen, Flächen und Wandaufbauten. Alle Werte sind gerechnet, nicht gemessen, soweit nichts anderes dabeisteht. Fachwörter erklärt die letzte Seite.</p>
    ${val("re-n").trim() ? `<h2>Anmerkungen</h2><p class="verdict">${esc(val("re-n").trim())}</p>` : ""}
    ${done.length ? `<section><h2>Das Wichtigste</h2><ul>${done.map(k => `<li><b>${NAME[k]}.</b> ${SUM[k](answers[k])}${stateNote(k)}</li>`).join("")}</ul></section>` : ""}
    ${hw.length ? `<section><h2>Worauf zu achten ist</h2><p class="note">Geprüft: ${ch.length ? `das Haus mit diesen Änderungen: ${esc(ch.join("; "))}` : "das Haus im Bestand"}.</p>${hw.map(q => `<h4>${esc(q.title)} (${window.HINTS.NAME[q.level]})</h4>${window.HL.hintBody(q)}`).join("")}</section>` : ""}
    <section><h2>Das Haus heute</h2><div class="figs">${fig(fmt(h.area) + " m²", "beheizte Fläche")}${fig(fmt(h.phi_HL / 1000, 1) + " kW", `Heizlast bei ${fmt(h.theta_e)} °C draußen`)}${h.Q_ref ? fig(fmt(h.Q_ref / 1000, 1) + " MWh", "Heizwärme im mittleren Klimajahr") : ""}${fig(fmt(h.n50, 1) + " je Stunde", "Luftwechsel bei 50 Pa (n<sub>50</sub>)")}</div>
    <div class="in">${row("Klimajahr der Rechnungen", esc(kl))}${row("Norm-Außentemperatur", fmt(h.theta_e) + " °C")}</div></section>
    ${$("plans").hidden ? "" : `<section class="new"><h2>Grundrisse mit Heizlast</h2><p class="note">${(h.floors || []).some(f => !f.scaled) ? "Die Grundrisse sind ein Schema: Raumgrößen nach Fläche, Lage nach den Außenwänden." : "Die Grundrisse sind maßstäblich."}${(h.floors || []).some(f => (f.below || []).length) ? " Gestrichelt sind niedrigere Gebäudeteile darunter." : ""} Blau sind Fenster. Je dunkler das Rot, desto mehr Heizleistung braucht der Raum je Quadratmeter (W/m²). Neben dem Geschoss steht seine Heizlast in kW, N zeigt nach Norden.${short.length ? " " + short.map(n => `${n}: ${FLOOR[n]}`).join(", ") + "." : ""}</p><div class="plans">${clone("plans")}</div></section>`}
    <section class="new"><h2>Bauteile der Gebäudehülle</h2><table class="var"><tr><th>Bauteil</th><th>Fläche</th><th>U-Wert, W/(m²K)</th><th style="text-align:left">Aufbau von innen nach außen</th></tr>${cons}</table>
    <p class="note">Ein Schrägstrich trennt Stoffe, die nebeneinander in derselben Schicht liegen, etwa Balken und Füllung. „rho“ ist die Rohdichte in kg/m³.</p></section>
    ${hl ? `<section><h2>Heizlast je Raum</h2><table class="var"><tr><th>Raum</th><th>Fläche</th><th>Raumtemperatur</th><th>Heizlast bei ${fmt(h.theta_e)} °C</th></tr>${(h.floors || []).flatMap(f => f.rooms).filter(r => r.heated).map(r => `<tr><td>${esc(r.name)}</td><td>${fmt(r.area)} m²</td><td>${fmt(r.theta)} °C</td><td>${fmt(r.phi)} W</td></tr>`).join("")}</table></section>` : ""}
    ${done.map(k => chapter(k)).join("")}
    <section class="new"><h2>Begriffe</h2><dl>${WORDS.map(([w, t]) => `<dt>${w}</dt><dd>${t}</dd>`).join("")}</dl></section>
    <p class="note">Erstellt mit dem Hauslabor von homesweethome. Zur Orientierung. Verbindliche Nachweise, Heizlast für die Förderung und Feuchteschutz bleiben Sache der Fachplanung.</p>`;
  toPrint(body);
}
// into the hidden page that is printed: nothing to click, everything unfolded
function toPrint(body) {
  for (const el of body.querySelectorAll("button, .ws-btns")) el.remove();
  for (const el of body.querySelectorAll("details")) el.open = true;
  for (const el of body.querySelectorAll("[id]")) el.removeAttribute("id");
  $("bericht").replaceChildren(...body.childNodes);
}
$("re-print").addEventListener("click", () => { buildReport(); return printReport(); });
async function printReport() {
  await Promise.all([...$("bericht").querySelectorAll("img")].map(i => i.decode().catch(() => {})));
  document.body.classList.add("druck");
  const root = document.documentElement, old = root.dataset.theme;
  root.dataset.theme = "light";
  const done = () => { document.body.classList.remove("druck"); if (old) root.dataset.theme = old; else delete root.dataset.theme; };
  window.addEventListener("afterprint", done, {once: true});
  window.print();
}

// ---- changes of house and climate -----------------------------------------------------------------------------
for (const [k, ids] of Object.entries({summer: ["su-f", "su-n"], week: ["we-r", "we-p", "we-l", "we-d", "we-f", "we-n"], comfort: ["cm-n", "cm-v", "cm-f", "cm-p"], cold: ["co-t", "co-k", "co-a", "co-b"], night: ["ns-src", "ns-a", "ns-b", "ns-k", "ns-boost", "ns-cold", "ns-tv", "ns-eur"], mould: ["mo-w", "mo-b"], inner: ["in-w", "in-s", "in-d", "in-f", "in-o", "in-e", "in-r", "in-l", "in-y"], roof: ["rf-w", "rf-r", "rf-c", "rf-s", "rf-t", "rf-o", "rf-q", "rf-h", "rf-l"], use: ["us-q", "us-u", "us-w"], air: ["ai-r", "ai-p", "ai-w", "ai-i", "ai-m", "ai-n"], luft: ["lu-p", "lu-n", "lu-t", "lu-a", "lu-d", "lu-s", "lu-m", "lu-h"], hebel: ["lv-h", "lv-p", "lv-r", "lv-z"], cellar: ["ce-w", "ce-s", "ce-a", "ce-g", "ce-n"],
  heat: [...HEAT.flatMap(([k]) => ["ht-on-" + k, "ht-inv-" + k, "ht-m-" + k]), "ht-pellets", "ht-fern", "ht-esc", "ht-y", "ht-date", "ht-inc", "ht-own", "ht-old", "ht-eu", "ht-tv", "ht-rad"],
  hp: ["hp-kw", "hp-lw", "hp-r", "hp-pl", "hp-ge", "hp-pv", "hp-ti", "hp-az", "hp-ba", "hp-hh", "hp-fi"], wpv: ["wpv-tv", "wpv-hs", "wpv-ww", "wpv-fit", "wpv-buf", "wpv-par", "wpv-lift", "wpv-water", "wpv-dt", "wpv-tank", ...UNITS.map(([k]) => "wpv-on-" + k)], wpa: ["wpa-unit", "wpa-tv", "wpa-rad", "wpa-kw", "wpa-max", "wpa-q", "wpa-h", "wpa-an", "wpa-ro", "wpa-sp", "wpa-ab", "wpa-y", "wpa-topo"], hb: ["hb-src", "hb-fl", "hb-kw", "hb-dt", "hb-tv", "hb-q", "hb-h", "hb-l", "hb-ph", "hb-pw"]}))
  for (const id of ids) $(id).addEventListener("change", () => invalidate([k]));
$("k-szen").addEventListener("change", () => invalidate(["heat"]));
for (const id of ["ht-inv-gas", "ht-m-gas", "ht-inv-waermepumpe", "ht-m-waermepumpe", "ht-date", "ht-inc", "ht-own", "ht-old", "ht-eu"]) $(id).addEventListener("change", () => invalidate(["wpa", "topo"]));
$("wpa-topo").addEventListener("change", () => unitForm());
$("k-szen").addEventListener("change", () => invalidate(["plan"]));
// one set of prices: every field shows the same number, whichever is changed
window.HL.onPrice = (k, from) => {
  for (const el of document.querySelectorAll("[data-price]")) if (el.id !== from) el.value = window.HL.cents(el.dataset.price);
  window.HL.showPrices(from);
  // with one tariff for all, a change of the electricity price reaches the users of both
  invalidate(Object.keys(PRICE_USERS).filter(q => window.HL.tariff(q) === window.HL.tariff(k)).flatMap(q => PRICE_USERS[q]));
};
$("panels").addEventListener("change", e => {
  const k = e.target.dataset.price;
  if (!k) return;
  if (window.HL.setPrice(k, e.target.valueAsNumber)) { window.HL.render(); window.HL.onPrice(k, e.target.id); }
  else e.target.value = window.HL.cents(k);          // empty or out of range
});

// ---- inputs of the tools, kept per house in this browser -------------------------------------------------------
// All fields with an id except prices (one set for all houses), files and the form of the radiators (it is in
// the building file). A house without an entry starts with what the fields show.
const KEEP = "hauslabor-werkzeuge", stored = () => { try { return JSON.parse(localStorage.getItem(KEEP)) || {}; } catch (e) { return {}; } };
const kept = () => [$("zu"), ...$("panels").querySelectorAll("input[id], select[id], textarea[id]")].filter(el => !el.dataset.price && el.type !== "file" && !/^(hf|md|cm-(view|room|day|hour)|wpv-yaml)/.test(el.id) && !el.closest("[id$='-out']"));
function keep() {
  const all = stored();
  all[window.HL.state().house] = {f: Object.fromEntries(kept().map(el => [el.id, el.type === "checkbox" ? el.checked : el.value])), clock: pumpHours(), pump: hasPump(),
    ms: ms.map(({key, on, cost, U_new, glazing, n50_new, theta_v}) => ({key, on, cost, U_new, glazing, n50_new, theta_v}))};
  try { localStorage.setItem(KEEP, JSON.stringify(all)); } catch (e) {}
}
function recall() {
  const old = stored()[window.HL.state().house];
  // forms that still show another house, or were stored before they followed the heat pump
  const follow = () => { if (hasPump() && !old?.pump) { pumpForms(); keep(); } };
  if (!old || !old.f) return follow();
  for (const el of kept()) {
    const v = old.f[el.id];
    if (v === undefined) continue;
    if (el.type === "checkbox") el.checked = !!v;
    else if (el.tagName !== "SELECT" || [...el.options].some(o => o.value === v)) el.value = v;
  }
  hbSource(); pumpForm(); cellarNow(); unitForm(); roofForm(); window.HL.onTopologyForm?.();
  if (val("wa-z") === "eigen" && Array.isArray(old.clock)) for (const b of clockButtons) b.setAttribute("aria-pressed", String(old.clock.includes(+b.dataset.h)));
  // measures by key: the file may have changed since
  if (Array.isArray(old.ms)) {
    const at = m => { const i = old.ms.findIndex(o => o && o.key === m.key); return i < 0 ? 1e3 : i; };
    ms.sort((a, b) => at(a) - at(b));
    for (const m of ms) for (const [q, v] of Object.entries(old.ms[at(m)] || {})) if (q in m && typeof v === typeof m[q]) m[q] = v;
    drawMeasures();
  }
  follow();
}
for (const e of ["change", "click"]) $("tools-body").addEventListener(e, ev => { if (e === "change" || ev.target.closest("[data-h], #in-more")) keep(); });

// ---- the sliders as measures of the roadmap ------------------------------------------------------------------------
// U-values become target values, the heat pump and its supply temperature their measures. What has no measure is named.
function fromSliders() {
  const h = window.HL.house(), st = window.HL.state(), now = window.HL.uNow(), group = Object.fromEntries((h.constructions || []).map(c => [c.name, c]));
  const own = new Set(ms.filter(m => m.inside).map(m => m.key.slice(8)));      // a listed facade has a measure of its own
  const mean = g => { let A = 0, H = 0; for (const c of h.constructions || []) if (c.group === g && now[c.name] && !own.has(c.name)) { A += c.area; H += c.area * now[c.name]; } return A ? H / A : st[g]; };
  return ms.map(m => {
    const q = {...m, on: false}, better = U => U < m.U - 0.006;
    if (m.key === "waermepumpe") q.on = st.heat === "wp";
    else if (m.key === "heizkoerper") { q.on = st.heat === "wp" && st.vl < (hasPump() ? h.start.vl : 70); if (q.on) q.theta_v = Math.max(35, st.vl); }
    else if (m.key === "fenster") {
      const U = mean("fenster");
      q.on = better(U);
      if (q.on && m.box && U > 1) q.glazing = "kasten_saniert";
      else if (q.on) q.glazing = Object.entries(window.HL.data.glazings).reduce((a, b) => Math.abs(b[1] - U) < Math.abs(a[1] - U) ? b : a)[0];
    } else if (m.U_new != null) {
      const name = m.key.startsWith("bauteil:") ? m.key.slice(8) : null, U = name ? (group[name] ? now[name] : null) : mean(m.key);
      q.on = U != null && better(U);
      if (q.on) q.U_new = Math.max(m.inside ? window.HL.house().measures.find(x => x.key === m.key).U_new : 0.08, +U.toFixed(2));
    }
    return q;
  });
}
function offerSliders() { $("to-plan-box").hidden = !window.HL.hasSource() || !fromSliders().some(m => m.on); }
$("to-plan").addEventListener("click", () => {
  const c = window.HL.changed(), left = [c.ti && "die Raumtemperatur", c.n && "der Luftwechsel", c.wrg && "die Lüftungsanlage", c.nb && "leere Nachbarhäuser"].filter(Boolean);
  ms = fromSliders();
  pumpFollows();
  drawMeasures(); measuresChanged(); keep();
  const win = ms.find(m => m.key === "fenster" && m.on);
  $("m-from").textContent = `Von den Reglern übernommen: ${ms.filter(m => m.on).map(m => m.label).join(", ")}.${win && win.glazing in window.HL.data.glazings ? ` Für die Fenster ist das Glas gewählt, das dem Regler am nächsten kommt (U ${fmt(window.HL.data.glazings[win.glazing], 2)}).` : ""}${left.length ? ` Nicht übernommen: ${left.join(", ")}.${c.n ? " Dichtere Fugen wählen Sie in der Zeile „Luftdichtheit“." : ""}` : ""}`;
  $("m-from").hidden = false;
  window.HL.openTool("plan");
  run("plan");
});
let seen = null, seenClimate = null;
window.HL.onRender = () => {
  const st = window.HL.state(), h = window.HL.house();
  if (seen !== h) ms = JSON.parse(JSON.stringify(h.measures || [])).filter(m => m.key !== "waermepumpe" || !hasPump());
  offerSliders();
  drawConfig();
  if (seen === h && seenClimate === st.klima) return;
  const house = seen !== h;
  seen = h; seenClimate = st.klima;
  invalidate(undefined, house);
  if (!house) return;
  $("m-from").hidden = true;
  drawMeasures(); rangeInputs(); floorOptions(); cellarDefaults(h);
  $("we-r").innerHTML = `<option value="">das wärmste</option>` + (h.floors || []).flatMap(f => f.rooms.filter(q => q.heated).map(q => `<option value="${esc(q.name)}">${esc(q.name)}</option>`)).join("");
  const walls = (h.constructions || []).filter(c => c.group === "wand" && c.layers);
  $("mo-w").innerHTML = walls.map(c => `<option value="${esc(c.name)}">${esc(c.label || c.name)}</option>`).join("") || `<option value="">kein Schichtaufbau bekannt</option>`;
  $("in-w").innerHTML = walls.map(c => `<option value="${esc(c.name)}">${esc(c.label || c.name)}</option>`).join("") + [["ziegel_24", "Vollziegel 24 cm"], ["ziegel_36", "Vollziegel 36,5 cm"], ["ks_24", "Kalksandstein 24 cm"]].map(([k, t]) => `<option value="beispiel_${k}">Beispiel: ${t}</option>`).join("");
  // only roofs that are tight outside; houses stored before this was known list all their layered roofs
  $("rf-w").innerHTML = (h.constructions || []).filter(c => c.group === "dach" && c.layers && c.tight !== false).map(c => `<option value="${esc(c.name)}">${esc(c.label || c.name)}</option>`).join("")
    + `<option value="werkstatt">Aufbau aus der Werkstatt</option>` + [["flach", "Flachdach, 24 cm Mineralwolle"], ["zellulose", "Flachdach, 24 cm Zellulose"], ["aufdach", "Flachdach, Dämmung auch über der Schalung"]].map(([k, t]) => `<option value="beispiel_${k}">Beispiel: ${t}</option>`).join("");
  $("rf-spec").value = "";
  roofForm();
  $("ai-n").value = $("lu-n").value = h.n50 ?? "";
  $("cm-n").placeholder = fmt(Math.max(0.5, (h.n50 || 0) / 20), 1);
  $("zu").value = "heute";
  $("hf-hint").textContent = hasCircuits() ? "(aus der Gebäudedatei)" : "(noch nicht eingetragen, gerechnet wird mit einem Vorschlag)";
  window.HL.onHeatingHouse?.();
  window.HL.onMeasureHouse?.();
  window.HL.onTopologyHouse?.();
  // what belongs to one house never carries over to the next
  for (const id of ["hb-tv", "hb-kw", "hb-q", "hb-ph", "hb-pw", "ns-tv"]) $(id).value = "";
  $("wa-h").value = $("lv-h").value = $("lu-h").value = $("ns-src").value = $("hb-src").value = st.heat === "wp" ? "waermepumpe" : "gas";
  hbSource();
  recall();
  drawConfig();
  const ok = window.HL.hasSource();
  $("tools-missing").hidden = ok;
  $("tools-body").hidden = !ok;
};
show("plan");
window.HL.onRender();
// for tools with a file of their own (messdaten.js, topologie.js)
const kit = {TOOLS, ask, out, invalidate, axes, field, number, select, fig, badge, curve, key, readout, hrs, climate, renovated, hasCircuits, eur, readable, recall, adopt: adoptTopology, deviceCosts, funding};
$("t-hb").addEventListener("click", e => { if (e.target.id === "hb-form") $("hz-edit").click(); });
// buttons elsewhere on the page that lead to a tool; addresses like #t-hb are read in ansichten.js
function go(id, now) {
  window.HL.openTool(id, now);
}
document.addEventListener("click", e => {
  const b = e.target.closest("[data-go]");
  if (!b) return;
  e.preventDefault();
  if (b.dataset.state && val("zu") !== b.dataset.state) { $("zu").value = b.dataset.state; $("zu").dispatchEvent(new Event("change", {bubbles: true})); }
  go(b.dataset.go, "now" in b.dataset);
});
Object.assign(window.HL, {kit, isTool: id => LIST.some(([k]) => k === id), groupOf, showTool: show, floorName, byLevel, riserDiagram, openTool(id, go) { window.ANSICHT.open("t-" + id); if (go) run(id); }});
})();
