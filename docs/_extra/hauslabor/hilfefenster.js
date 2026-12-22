// The help window of the Hauslabor: a panel at the right edge, on phones a sheet at the bottom. It is not
// modal, so the steps stay readable while the form is filled in. This file also places the ? buttons.
// The texts are in hilfe.js. #hilfe=<topic> in the address opens a topic.
(() => {
"use strict";
const {get, list} = window.HILFE, $ = id => document.getElementById(id);
const win = document.createElement("aside");
win.id = "hilfe-win";
win.hidden = true;
win.setAttribute("aria-labelledby", "h-title");
win.innerHTML = `<header><h2 id="h-title" tabindex="-1"></h2>
    <button type="button" id="h-small" aria-expanded="true" aria-label="Hilfe verkleinern">▾</button><button type="button" id="h-close" aria-label="Hilfe schließen">✕</button></header>
  <div class="h-body h-text"></div>
  <div class="h-act"><button type="button" id="h-all">Alle Themen</button><button type="button" id="h-go">Zur Stelle gehen</button><a id="h-tab" target="hauslabor-hilfe">Hilfe in neuem Tab</a></div>`;
document.body.append(win);
const body = win.querySelector(".h-body");
let now = null, from = null;

function size(small) {
  win.classList.toggle("klein", small);
  $("h-small").textContent = small ? "▴" : "▾";
  $("h-small").setAttribute("aria-expanded", String(!small));
  $("h-small").setAttribute("aria-label", small ? "Hilfe vergrößern" : "Hilfe verkleinern");
}
function mark() { for (const b of document.querySelectorAll(".h-btn[data-hilfe]")) b.setAttribute("aria-expanded", String(!win.hidden && now === b.dataset.hilfe)); }
// id of a topic, or "" for the table of contents
function open(id = "") {
  const t = get(id);
  now = t ? t.id : "";
  $("h-title").textContent = t ? t.t : "Hilfe";
  if (t) body.innerHTML = t.b;
  else {
    body.innerHTML = `<input type="search" class="h-search" placeholder="Suchen, z. B. Bypass" aria-label="Hilfe durchsuchen"><div class="h-hits" aria-live="polite">${list()}</div>`;
    body.firstChild.addEventListener("input", e => { body.lastChild.innerHTML = list(e.target.value); });
  }
  body.scrollTop = 0;
  $("h-all").hidden = !t;
  $("h-go").hidden = !t || !(t.at || t.tool);
  $("h-tab").href = "hilfe.html" + (t ? "#hilfe=" + t.id : "");
  win.hidden = false;
  document.body.classList.add("h-open");
  size(false);
  mark();
  $("h-title").focus({preventScroll: true});
}
function close() {
  win.hidden = true;
  document.body.classList.remove("h-open");
  mark();
  if (from && from.isConnected) from.focus({preventScroll: true});
  from = null;
}
function go() {
  const t = get(now), el = $(t.at || "t-" + t.tool), sec = el.closest("section.band");
  if (sec && sec._open) sec._open();
  if (t.tool) window.HL.openTool(t.tool); else window.HL.showGroup(t.g);
  for (const id of t.open || []) $(id).open = true;
  if (matchMedia("(max-width:859px)").matches) size(true);        // the sheet would hide the place
  const seen = el.getClientRects().length ? el : $("tools-missing").getClientRects().length && t.tool ? $("tools-missing") : sec;
  if (seen && seen.getClientRects().length) seen.scrollIntoView({behavior: "smooth", block: "start"});
  else {                                          // for example radiators of a house without heating
    size(false);
    if (!body.querySelector(".h-none")) body.insertAdjacentHTML("afterbegin", `<p class="h-tip h-none" role="status">Bei dem gewählten Haus gibt es diese Stelle noch nicht.</p>`);
    body.scrollTop = 0;
  }
}
document.addEventListener("click", e => {
  const a = e.target.closest("[data-hilfe]");
  if (!a || e.ctrlKey || e.metaKey) return;
  e.preventDefault();
  if (!win.contains(a)) { if (!win.hidden && now === a.dataset.hilfe && a.classList.contains("h-btn")) { from = a; close(); return; } from = a; }
  open(a.dataset.hilfe);
});
$("h-close").addEventListener("click", close);
$("h-small").addEventListener("click", () => size(!win.classList.contains("klein")));
$("h-all").addEventListener("click", () => open());
$("h-go").addEventListener("click", go);
document.addEventListener("keydown", e => { if (e.key === "Escape" && !win.hidden && !e.defaultPrevented) close(); });

// ---- the ? buttons: behind the heading of a section, a tool or at the top of a form ----
function button(id) {
  const b = document.createElement("button");
  b.type = "button"; b.className = "h-btn"; b.dataset.hilfe = id; b.textContent = "?";
  b.setAttribute("aria-label", "Hilfe: " + get(id).t); b.setAttribute("aria-controls", "hilfe-win"); b.setAttribute("aria-expanded", "false");
  b.title = "Hilfe: " + get(id).t;
  return b;
}
const heading = text => [...document.querySelectorAll("main h2")].find(h => h.textContent.trim() === text);
// headings the page rewrites or folds: beside them, the others: inside
for (const [h, id] of [[$("j-title"), "jahr"], [heading("Kosten über die Jahre"), "kosten"], [heading("Planen"), "planen"], [heading("Grundrisse"), "grundrisse"],
  [heading("Heizkörper und Heizkreise"), "heizflaechen"], [heading("Aufbau-Werkstatt"), "werkstatt"], [heading("Gebäudedatei bearbeiten"), "editor"]]) if (h) {
  h.style.flex = "0 1 auto"; h.after(button(id));
}
for (const [h, id] of [[heading("Varianten vergleichen"), "varianten"], [heading("Bauteile und Materialien"), "bauteile"], [heading("Heizwärme je Monat"), "verluste"]]) if (h) h.append(button(id));
for (const p of document.querySelectorAll("#panels > .tool")) { const id = p.id.slice(2); if (get(id)) p.querySelector("h3").append(button(id)); }
// at the top of forms that unfold
const line = (el, ids) => {
  const d = document.createElement("div");
  d.className = "h-line";
  d.innerHTML = ids.map(([id, t]) => `<button type="button" class="h-link" data-hilfe="${id}">? ${t}</button>`).join("");
  el.prepend(d);
};
line($("hf-body"), [["heizkoerper", "Hilfe zum Formular"], ["bypass", "Heizkörper am Bypass eines Hahnblocks"]]);
line($("quick-form"), [["eigenes-haus", "Drei Wege zum eigenen Haus"]]);
line($("lv-body"), [["hebel", "Hilfe zu den kleinen Hebeln"]]);
line($("v3-body"), [["dreid", "Hilfe zur 3D-Ansicht"]]);
line($("hl-box").querySelector(".hl-body"), [["heizlast", "Hilfe zur Heizlast"]]);
document.querySelector(".top .ctl").prepend(Object.assign(document.createElement("div"), {className: "h-line", innerHTML: `<button type="button" class="h-link" data-hilfe="regler">? Regler und Kennzahlen</button>`}));

const fromHash = () => { const m = /^#hilfe(?:=([\w-]+))?$/.exec(location.hash); if (m) { open(m[1] || ""); if (get(now)?.at || get(now)?.tool) go(); } };
addEventListener("hashchange", fromHash);
fromHash();
})();
