// Own measurements in the Hauslabor: files of loggers and smart homes give the U-value of a wall or the
// heat loss of the whole house. homesweethome.logger reads the files, homesweethome.field_data evaluates
// them (through browser.logger_columns and browser.tool); this file asks what the columns are and draws.
// The files stay in memory only: they are neither sent nor stored.
(() => {
"use strict";
const {$, fmt, esc, python, paint, pyStatus, kit} = window.HL;
const {TOOLS, ask, out, invalidate, axes, field, number, select, fig, badge, curve, key, readout, hrs} = kit;
let files = [], columns = [], example = false, busy = false;

const ROLES = {theta_i: "Raumluft", theta_si: "Wandoberfläche innen", theta_se: "Wandoberfläche außen", theta_e: "Außenluft", q: "Wärmestrom, W/m²", power: "Heizleistung", sun: "Sonnenstrahlung"};
const FOR = {wall: ["theta_i", "theta_si", "theta_se", "theta_e", "q"], house: ["theta_i", "theta_e", "power", "sun"]};
const UNITS = {power: [["W", "W"], ["kW", "kW"], ["kWh_meter", "Zählerstand, kWh"], ["kWh_row", "kWh je Zeile"], ["gas_meter", "Gaszähler, m³"]], sun: [["W/m2", "W/m²"], ["J/cm2", "J/cm² je Stunde (DWD)"]]};
const COL = {theta_i: "var(--brick)", theta_si: "#d99a3d", theta_se: "#6b9a4b", theta_e: "var(--cold)"};
const kind = () => $("md-kind").value;
const day = t => t.slice(0, 10).split("-").reverse().join(".");
const step = s => s < 90 ? `${fmt(s)} s` : s < 3600 ? `${fmt(s / 60)} min` : `${fmt(s / 3600, s % 3600 ? 1 : 0)} h`;

$("md-form").innerHTML = `<div class="ws-top">
    ${select("md-kind", "Ich möchte wissen", [["wall", "den U-Wert einer Wand"], ["house", "wie viel Wärme das ganze Haus verliert"]], "wall")}
    <label for="md-wall" data-for="wall">Gemessen an<select id="md-wall"></select><small>zum Vergleich mit der Gebäudedatei</small></label>
    <div data-for="wall">${number("md-err", "Fehler eines Fühlers, K", 0.3, 0, 2, 0.1, "einfache Fühler 0,3 bis 0,5, abgeglichen 0,1")}</div>
    <div data-for="house">${number("md-dhw", "Warmwasser im Zähler, kWh/Tag", 0, 0, 100, 0.5, "0, wenn der Zähler nur die Heizung misst")}</div></div>
  <p class="note" id="md-need" style="margin-top:0"></p>
  <div class="ws-btns"><input type="file" id="md-file" accept=".csv,.txt,.tsv,.dat,text/csv,text/plain" multiple hidden>
    <button type="button" id="md-open">Messdateien öffnen</button>
    <button type="button" data-ex="plate" data-for="wall">Beispiel mit Wärmeflussplatte</button><button type="button" data-ex="thermo" data-for="wall">Beispiel mit drei Thermometern</button>
    <button type="button" data-ex="house" data-for="house">Beispiel laden</button></div>
  <p class="note">CSV-Dateien von Datenloggern, Home Assistant oder dem Deutschen Wetterdienst, auch mehrere auf einmal. Sie bleiben auf Ihrem Gerät und werden nicht gespeichert.</p>
  <p class="warn" id="md-err-file" role="alert"></p>
  <div id="md-cols" hidden><h4>Was steht in den Spalten?</h4><div class="tbl"><table class="var plain" id="md-table"></table></div>
    <div class="ws-top" style="margin-top:12px">${field("md-from", "Auswerten vom", `<input type="date" id="md-from">`)}${field("md-to", "bis", `<input type="date" id="md-to">`, "Tage mit Ferien, Kaminofen oder offenen Fenstern weglassen")}</div></div>`;

const usable = c => FOR[kind()].includes(c.role);
function drawForm() {
  const k = kind();
  for (const el of $("md-form").querySelectorAll("[data-for]")) el.hidden = el.dataset.for !== k;
  $("md-cols").hidden = !columns.length;
  $("md-table").innerHTML = `<thead><tr><th>Spalte</th><th style="text-align:left">misst</th><th>Werte</th><th>Zeitraum</th></tr></thead><tbody>` + columns.map((c, i) => {
    const role = usable(c) ? c.role : "", d = Math.max(Math.abs(c.min), Math.abs(c.max)) < 100 ? 1 : 0;
    return `<tr><td><b>${esc(c.name)}</b><br><small>${esc(c.file_name)}</small></td>
      <td style="text-align:left"><select style="display:block;max-width:46vw" data-c="${i}" data-k="role" aria-label="${esc(c.name)} misst">${[["", "nicht verwenden"], ...FOR[k].map(r => [r, ROLES[r]])].map(([v, t]) => `<option value="${v}"${v === role ? " selected" : ""}>${t}</option>`).join("")}</select>
      ${UNITS[role] ? `<select style="display:block;max-width:46vw;margin-top:4px" data-c="${i}" data-k="unit" aria-label="Einheit von ${esc(c.name)}">${UNITS[role].map(([v, t]) => `<option value="${v}"${v === c.unit ? " selected" : ""}>${t}</option>`).join("")}</select>` : ""}</td>
      <td>${fmt(c.min, d)} bis ${fmt(c.max, d)}<br><small>im Mittel ${fmt(c.mean, d)}</small></td><td>${day(c.start)} bis ${day(c.end)}<br><small>alle ${step(c.step)}</small></td></tr>`;
  }).join("") + "</tbody>";
  const has = r => columns.some(c => c.role === r && usable(c)), mark = r => `${has(r) ? "✓ " : ""}${ROLES[r].split(",")[0]}`, l = a => a.map(mark).join(", ");
  $("md-need").innerHTML = k === "wall" ? `Gebraucht wird eine dieser Messungen: <b>mit Wärmeflussplatte</b> (${l(["q", "theta_si", "theta_se"])}) oder <b>mit drei Thermometern</b> (${l(["theta_i", "theta_si", "theta_e"])}). Mindestens 3 Tage, bei schweren Wänden 1 bis 2 Wochen, in der Heizzeit.`
    : `Gebraucht werden ${l(["theta_i", "theta_e", "power"])}, möglichst auch ${l(["sun"])}. Stündlich oder öfter, am besten 2 bis 3 Wochen in der Heizzeit. Mehrere Räume werden gemittelt, mehrere Zähler addiert.`;
}
// one wall has one sensor of each kind: further columns of the same kind start unused
function tidy() {
  if (kind() !== "wall") return;
  const seen = new Set();
  for (const c of columns) if (c.role) { if (seen.has(c.role)) c.role = ""; else seen.add(c.role); }
}
const decode = buffer => {
  const b = new Uint8Array(buffer);
  if (b[0] === 0x50 && b[1] === 0x4b) throw new Error("ist eine Excel- oder Zip-Datei. Bitte als CSV speichern oder entpacken.");
  if ((b[0] === 0xff && b[1] === 0xfe) || (b[0] === 0xfe && b[1] === 0xff)) return new TextDecoder(b[0] === 0xff ? "utf-16le" : "utf-16be").decode(b);
  try { return new TextDecoder("utf-8", {fatal: true}).decode(b); } catch (e) { return new TextDecoder("windows-1252").decode(b); }
};
async function load(get, isExample) {
  if (busy) return;
  busy = true;
  $("md-err-file").textContent = "";
  for (const b of $("md-form").querySelectorAll("button")) b.disabled = true;
  try {
    const list = await get(), hb = await python();
    pyStatus("Lese die Messdaten …");
    await paint();
    const r = JSON.parse(hb.logger_columns(JSON.stringify(list)));
    if (r.error) throw new Error(r.error);
    files = list; columns = r.columns; example = isExample;
    tidy();
    for (const [id, t] of [["md-from", r.start], ["md-to", r.end]]) { $(id).min = r.columns.map(c => c.start).sort()[0].slice(0, 10); $(id).max = r.columns.map(c => c.end).sort().pop().slice(0, 10); $(id).value = t.slice(0, 10); }
    invalidate(["data"]);
    drawForm();
  } catch (e) { $("md-err-file").textContent = e.message; }
  finally {
    pyStatus("");
    busy = false;
    for (const b of $("md-form").querySelectorAll("button")) b.disabled = false;
  }
}
$("md-open").addEventListener("click", () => $("md-file").click());
$("md-file").addEventListener("change", e => {
  const chosen = [...e.target.files];
  e.target.value = "";
  if (chosen.length) load(async () => {
    if (chosen.reduce((s, f) => s + f.size, 0) > 40e6) throw new Error("Zusammen sind die Dateien größer als 40 MB. Bitte einen kürzeren Zeitraum exportieren.");
    return Promise.all(chosen.map(async f => { try { return {name: f.name, text: decode(await f.arrayBuffer())}; } catch (err) { throw new Error(`${f.name} ${err.message}`); } }));
  }, false);
});
$("md-form").addEventListener("click", e => {
  const b = e.target.closest("[data-ex]");
  if (!b) return;
  const ex = b.dataset.ex;
  load(async () => {
    pyStatus("Simuliere eine Messung …");
    return (await ask("example_files", ex === "house" ? {kind: "house"} : {kind: "wall", wall: $("md-wall").value || null, plate: ex === "plate"})).files;
  }, true);
});
$("md-table").addEventListener("change", e => {
  const c = columns[+e.target.dataset.c];
  if (!c) return;
  c[e.target.dataset.k] = e.target.value;
  if (e.target.dataset.k === "role") {
    const u = UNITS[c.role];
    if (u && !u.some(([v]) => v === c.unit)) c.unit = u[0][0];
    drawForm();
    $("md-table").querySelector(`[data-c="${e.target.dataset.c}"][data-k="role"]`)?.focus();
  }
  invalidate(["data"]);
});
$("md-kind").addEventListener("change", () => {
  if (example) { files = []; columns = []; example = false; }      // the examples fit one question only
  tidy(); drawForm(); invalidate(["data"]);
});
for (const id of ["md-wall", "md-err", "md-dhw", "md-from", "md-to"]) $(id).addEventListener("change", () => invalidate(["data"]));

// ---- results --------------------------------------------------------------------------------------
const span = (a, b, d) => `${fmt(a, d)} bis ${fmt(b, d)}`;
const limits = (v, pad = 1) => [Math.floor(Math.min(...v) - pad), Math.ceil(Math.max(...v) + pad)];
const list = a => a.length ? `<ul>${a.map(t => `<li>${t}</li>`).join("")}</ul>` : "";
const clock = (first, t) => { const d = new Date(Date.parse(first + "Z") + t * 864e5); return `${d.getUTCDate()}.${d.getUTCMonth() + 1}., ${d.getUTCHours()} Uhr`; };
const source = r => `${example ? "Simulierte Beispielmessung in diesem Haus. " : ""}Ausgewertet: ${day(r.first)} bis ${day(r.last)}, ${r.days} ganze Tage.${r.gaps ? ` ${fmt(r.gaps)} Stunden bleiben wegen Lücken oder anderer Zeiträume außen vor.` : ""}`;

function drawWall(r) {
  const W = 640, Hh = 270, s = r.series, end = r.days, known = r.U_file !== undefined, off = known ? r.U / r.U_file - 1 : 0, names = Object.keys(COL).filter(k => s[k]);
  const inside = known && r.U_file >= r.U_low && r.U_file <= r.U_high, settled = Object.values(r.checks).every(v => v === true);
  const a = axes(W, Hh, 0, end, ...limits(names.flatMap(k => s[k])), "Tage", "°C", 40);
  const u = r.running, top = 1.15 * Math.max(r.U_high, known ? r.U_file : 0), b = axes(W, Hh, 0, end, 0, top, "Tage", "W/(m²K)", 46), cut = u.U.map(v => v === null ? 0 : Math.max(0, Math.min(v, top)));
  const what = !known ? "" : inside ? `Das passt zur Gebäudedatei (${fmt(r.U_file, 2)}).` : off > 0
    ? `Die Gebäudedatei nimmt ${fmt(r.U_file, 2)} an. Die Wand ist also schlechter als gedacht. Häufige Gründe sind Feuchte, ein dichterer Stein oder eine durchströmte Luftschicht.`
    : `Die Gebäudedatei nimmt ${fmt(r.U_file, 2)} an. Die Wand ist also besser als gedacht. Häufige Gründe sind ein leichterer Stein, eine ruhende Luftschicht oder eine vergessene Dämmung.`;
  const hints = [];
  if (!r.checks.duration) hints.push(`Nur ${r.days} ${r.days === 1 ? "Tag" : "Tage"}: Unter drei Tagen ist das Ergebnis nur ein Hinweis.`);
  else if (!settled) hints.push("Der Wert hat sich noch nicht beruhigt. Bitte einige Tage länger messen.");
  if (r.dT < 10) hints.push(`Der Temperaturunterschied beträgt im Mittel nur ${fmt(r.dT, 1)} K. Ab 10 K wird das Ergebnis brauchbar, ab 15 K gut.`);
  if (r.turned) hints.push("Der Wärmestrom war negativ. Die Platte saß vermutlich andersherum, das Vorzeichen ist umgedreht.");
  if (r.method === "thermometer" && r.jump < 1.5) hints.push(`Die Wand ist innen nur ${fmt(r.jump, 1)} K kühler als die Luft. Bei so kleinen Unterschieden entscheidet der Fehler der Fühler. Dafür braucht es eine Wärmeflussplatte.`);
  if (r.method === "plate_air") hints.push("Gerechnet ist mit den Lufttemperaturen. Scheint die Sonne auf die Wand, kommt der U-Wert zu klein heraus. Oberflächenfühler sind genauer.");
  const dphi = known ? r.phi_measured - r.phi_file : 0;
  out("data", `<div class="figs">${fig(fmt(r.U, 2), "gemessener U-Wert, W/(m²K)", `wahrscheinlich ${span(r.U_low, r.U_high, 2)}`)}${known ? fig(fmt(r.U_file, 2), "laut Gebäudedatei", esc(r.label)) : ""}${fig(r.days, r.days === 1 ? "Tag ausgewertet" : "Tage ausgewertet")}${known ? fig(`${dphi > 0 ? "+" : dphi < 0 ? "−" : ""}${fmt(Math.abs(dphi) / 1000, 1)} kW`, "Heizlast des Hauses", `${fmt(r.phi_file / 1000, 1)} → ${fmt(r.phi_measured / 1000, 1)} kW`) : ""}</div>
    <p class="verdict">Der U-Wert liegt bei <b>${fmt(r.U, 2)} W/(m²K)</b>. ${what}</p>
    <div class="badges">${[["duration", "mindestens 72 Stunden"], ["last_day", "letzter Tag ändert unter 5 %"], ["halves", "Anfang und Ende stimmen überein"]].map(([k, t]) => badge(r.checks[k] === true, `${r.checks[k] === true ? "✓" : "✕"} ${t}`)).join("")}</div>${list(hints)}
    <div class="ws-res"><div><h4>Gemessene Temperaturen</h4><svg id="md-temp" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Gemessene Temperaturen">${a.g}${names.map(k => curve(a, s.t, s[k], COL[k], 1.8)).join("")}</svg><p class="legend">${names.map(k => key(COL[k], ROLES[k])).join("")}</p></div>
    <div><h4>U-Wert, wenn die Messung hier endete</h4><svg id="md-run" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="U-Wert über der Messdauer">${b.g}<rect x="${b.X(0)}" width="${b.X(end) - b.X(0)}" y="${b.Y(r.U_high)}" height="${b.Y(r.U_low) - b.Y(r.U_high)}" fill="var(--brick)" fill-opacity="0.14"/>${known ? `<line x1="${b.X(0)}" x2="${b.X(end)}" y1="${b.Y(r.U_file)}" y2="${b.Y(r.U_file)}" stroke="var(--ink)" stroke-dasharray="6 4"/>` : ""}${u.t.length > 1 ? curve(b, u.t, cut, "var(--brick)") : ""}</svg>
    <p class="legend">${key("var(--brick)", "gemessen, Fläche: wahrscheinlicher Bereich")}${known ? key("var(--ink)", "gestrichelt: Gebäudedatei") : ""}</p></div></div>
    ${known && !example ? `<div class="ws-btns"><button type="button" id="md-apply">Oben mit diesem U-Wert rechnen</button></div><div class="guide" id="weiter-md" role="status" hidden></div>` : ""}
    <p class="note">${source(r)} ${r.method === "thermometer" ? `Thermometer-Methode: Der Wärmestrom folgt aus dem Temperatursprung an der Innenseite (${fmt(r.jump, 1)} K) mit dem üblichen Übergangswiderstand 0,13 m²K/W. In Wirklichkeit weicht er um etwa 20 % ab (Annahme), das steckt im Bereich.` : "Mittelwertmethode nach ISO 9869-1. Der Bereich enthält die rund 14 % Unsicherheit, die die Norm nennt, und den Fehler der Fühler."} Genau genommen gilt das Ergebnis nur für die Messstelle.</p>`);
  readout($("md-temp"), a, s.t, names.map(k => ({t: ROLES[k], v: s[k], c: COL[k]})), k => clock(r.first, s.t[k]), "°C");
  $("md-apply")?.addEventListener("click", () => { window.HL.setU(r.name, r.U); window.HL.guideSliders($("weiter-md"), `Übernommen: ${esc(r.label)} jetzt U ${fmt(r.U, 2)}.`); });
}

function drawHouse(r) {
  const W = 640, Hh = 270, s = r.series, end = s.t[s.t.length - 1], c = r.cooling, off = r.H / r.H_file - 1, wide = (r.H_high - r.H_low) / r.H, cool = c.theta.findIndex(v => v < 16);
  const a = axes(W, Hh, 0, end, ...limits([...s.theta_i, ...s.model]), "Tage", "°C", 40);
  const d = r.daily, xm = 1.08 * Math.max(...d.dT), b = axes(W, Hh, 0, xm, 0, 1.15 * Math.max(...d.kW, r.H * xm / 1000), "Temperaturunterschied innen zu außen, K", "kW", 40);
  const e = axes(W, Hh, 0, 96, Math.floor(Math.min(...c.theta) - 1), 21, "Stunden ohne Heizung", "°C", 40);
  const hints = [];
  if (r.days < 14) hints.push(`Nur ${r.days} Tage. Mit zwei bis drei Wochen wird das Ergebnis sicherer.`);
  if (r.dT < 10) hints.push(`Es war mild: im Mittel nur ${fmt(r.dT, 1)} K zwischen innen und außen. Besser eine kältere Zeit wählen.`);
  if (r.swing < 1) hints.push("Die Raumtemperatur schwankt am Tag kaum. Der Wärmeverlust ist trotzdem brauchbar, Speicher und Auskühlzeit sind unsicher. Eine Nachtabsenkung während der Messung hilft.");
  if (r.rmse > 0.8) hints.push(`Das Modell trifft die Raumtemperatur nur auf ${fmt(r.rmse, 1)} K. Vielleicht stimmt eine Einheit nicht, oder Kaminofen, offene Fenster oder Warmwasser stören.`);
  if (wide > 0.15) hints.push("Teile der Messung ergeben deutlich verschiedene Werte. Bitte einen ruhigeren oder längeren Zeitraum wählen.");
  if (r.A_sol === null) hints.push("Ohne Sonnenstrahlung hält das Modell die Sonne für eine kleinere Heizlücke. Der Wärmeverlust kommt dann eher zu klein heraus, vor allem ab Februar.");
  const what = Math.abs(off) <= 0.1 ? "Das passt gut zur Gebäudedatei." : off > 0
    ? `Das sind ${fmt(100 * off)} % mehr als in der Gebäudedatei (${fmt(r.H_file)} W/K). Es lohnt sich, nach undichten Stellen, schlechteren U-Werten oder viel Fensterlüftung zu suchen.`
    : `Das sind ${fmt(-100 * off)} % weniger als in der Gebäudedatei (${fmt(r.H_file)} W/K). Entweder sind Bauteile besser als angenommen, oder es wird weniger gelüftet.`;
  out("data", `<div class="figs">${fig(fmt(r.H) + " W/K", "verliert das Haus je Grad Unterschied", `Teilzeiträume: ${span(r.H_low, r.H_high)}`)}${fig(fmt(r.H_file) + " W/K", "laut Gebäudedatei")}${fig(fmt(r.phi_measured / 1000, 1) + " kW", `Heizlast bei ${fmt(r.theta_e_design)} °C`, `nach Norm ${fmt(r.phi_file / 1000, 1)} kW`)}${fig(fmt(r.tau) + " h", "Zeitkonstante", "so träge kühlt es aus")}</div>
    <p class="verdict">Das Haus verliert <b>${fmt(r.H)} Watt je Grad</b> Temperaturunterschied. ${what} ${cool > 0 ? `Fällt bei ${fmt(c.theta_out)} °C draußen die Heizung aus, sinkt die Raumluft von 20 °C in etwa ${hrs(cool)} unter 16 °C.` : `Fällt bei ${fmt(c.theta_out)} °C draußen die Heizung aus, bleibt es vier Tage über 16 °C.`}</p>${list(hints)}
    <div class="ws-res"><div><h4>Raumtemperatur: gemessen und vom Modell nachgerechnet</h4><svg id="md-fit" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Raumtemperatur gemessen und im Modell">${a.g}${curve(a, s.t, s.theta_i, "var(--mute)", 3)}${curve(a, s.t, s.model, "var(--brick)", 1.6)}</svg><p class="legend">${key("var(--mute)", "gemessen")}${key("var(--brick)", "Modell")}</p>
      <p class="note">Je besser sich die Linien decken, desto eher stimmen die Zahlen. Abweichung im Mittel ${fmt(r.rmse, 1)} K. Wird das letzte Drittel nur vorhergesagt, sind es ${fmt(r.rmse_test, 1)} K.</p></div>
    <div><h4>Jeder Punkt ein Tag</h4><svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Heizleistung je Tag über dem Temperaturunterschied">${b.g}<path d="M${b.X(0)} ${b.Y(0)}L${b.X(xm)} ${b.Y(r.H * xm / 1000)}" stroke="var(--brick)" stroke-width="2.5"/>${d.dT.map((x, i) => `<circle cx="${b.X(x).toFixed(1)}" cy="${b.Y(Math.max(d.kW[i], 0)).toFixed(1)}" r="5" fill="var(--cold)" fill-opacity="0.75"/>`).join("")}</svg><p class="legend">${key("var(--cold)", "gemessene Heizleistung, Tagesmittel")}${key("var(--brick)", "Wärmeverlust des Hauses")}</p>
      <p class="note">Die Punkte liegen meist unter der Linie. Den Rest liefern Sonne, Menschen und Geräte.</p></div>
    <div><h4>Vorhersage: Heizung aus bei ${fmt(c.theta_out)} °C</h4><svg id="md-cool" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Auskühlen ohne Heizung">${e.g}<line x1="${e.X(0)}" x2="${e.X(96)}" y1="${e.Y(16)}" y2="${e.Y(16)}" stroke="var(--ink)" stroke-dasharray="6 4"/>${curve(e, c.hours, c.theta, "var(--brick)")}</svg></div></div>
    <p class="note">${source(r)} Das Modell kennt zwei Speicher (Raumluft und Bauteile) und eine Raumtemperatur für das ganze Haus. Für Menschen und Geräte erwartet es rund 3 W/m² und findet hier ${fmt(r.phi_0)} W${r.A_sol === null ? "" : `, die Fenster wirken wie ${fmt(r.A_sol)} m² Sonnenfläche`}. Speicher ${fmt(r.C)} kWh je Grad. Die Heizlast ist ohne Sonne und Geräte gerechnet, damit sie sich mit der Norm vergleichen lässt. Fehler der Zähler stecken nicht in den Teilzeiträumen.</p>`);
  readout($("md-fit"), a, s.t, [{t: "gemessen", v: s.theta_i, c: "var(--mute)"}, {t: "Modell", v: s.model, c: "var(--brick)"}], k => clock(r.first, s.t[k]), "°C");
  readout($("md-cool"), e, c.hours, [{t: "Raumluft", v: c.theta, c: "var(--brick)"}], k => `nach ${k} Stunden`, "°C");
}

TOOLS.data = {title: "Eigene Messdaten",
  async run() {
    if (!files.length) throw new Error("Bitte zuerst Messdateien öffnen oder ein Beispiel laden.");
    const wall = kind() === "wall", p = {files, columns: columns.filter(usable).map(({file, index, role, unit}) => ({file, index, role, unit})), start: $("md-from").value || null, end: $("md-to").value || null};
    if (p.start && p.end && p.start > p.end) throw new Error("Der Zeitraum endet, bevor er beginnt.");
    const r = await ask(wall ? "wall_from_data" : "house_from_data", wall ? {...p, wall: $("md-wall").value || null, sensor_error: $("md-err").valueAsNumber || 0} : {...p, hot_water: $("md-dhw").valueAsNumber || 0});
    return {...r, kind: kind(), example};
  },
  draw: r => r.kind === "wall" ? drawWall(r) : drawHouse(r)};

window.HL.onMeasureHouse = () => {
  if (example) { files = []; columns = []; example = false; }      // simulated in the former house
  const cs = (window.HL.house().constructions || []).filter(c => !["fenster", "tuer"].includes(c.group));
  $("md-wall").innerHTML = cs.map(c => `<option value="${esc(c.name)}">${esc(c.label || c.name)} (U ${fmt(c.U, 2)})</option>`).join("") + `<option value="">etwas anderem</option>`;
  const first = cs.find(c => c.group === "wand");
  if (first) $("md-wall").value = first.name;
  drawForm();
};
window.HL.onMeasureHouse();
})();
