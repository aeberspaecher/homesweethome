// The five views of the Hauslabor (Haus, Umbauen, Heizung, Fragen, Bericht) and their pages. An element with data-seite="a b"
// is shown on the pages a and b only. The address names the page (#werkstatt, #t-hb) or a place on it (#hl-box), so
// links, bookmarks and the back button work without more ado. window.ANSICHT.open(id) goes there from a script.
(() => {
"use strict";
const $ = id => document.getElementById(id);
// page -> its view and its name; pages without an entry in the navigation have a way back to their view
const PAGES = {haus: ["haus", "Haus"], haeuser: ["haus", "Häuser"], umbauen: ["umbauen", "Umbauen"], heizen: ["heizen", "Heizung"], fragen: ["fragen", "Fragen"], "haus-info": ["haus", "Räume"], bauteile: ["haus", "Bauteile"],
  werkstatt: ["haus", "Aufbau-Werkstatt"], heizflaechen: ["heizen", "Heizkörper"], jahr: ["haus", "Wärme und Jahr"],
  editor: ["haus", "Gebäudedatei"], varianten: ["umbauen", "Varianten"], "kosten-jahre": ["umbauen", "Kosten über die Jahre"]};
const HOME = {haus: "haus", umbauen: "umbauen", heizen: "heizen", fragen: "fragen", bericht: "t-report"};
const OLD = {angaben: "haus", "haus-wahl": "haeuser", regler: "umbauen", werkzeuge: "fragen", bericht: "t-report"};              // addresses of the long page
const parts = [...document.querySelectorAll("[data-seite]")], left = {};               // left: page -> where the reader was
let page = null, settle = () => {};
history.scrollRestoration = "manual";

// the page an id belongs to: a page itself, a tool, or a place on one of them
function pageOf(id) {
  if (PAGES[id]) return id;
  if (id.startsWith("t-") && window.HL.isTool(id.slice(2))) return id;
  const el = $(id), tool = el?.closest("#panels > .tool"), names = el?.closest("[data-seite]")?.dataset.seite.split(" ");
  return tool ? tool.id : !names ? null : names.includes(page) ? page : names[0];
}
function show(next) {
  const tool = next.startsWith("t-") ? next.slice(2) : null, group = tool && window.HL.groupOf(tool);
  const view = !tool ? PAGES[next][0] : {bericht: "bericht", sanieren: "umbauen", heizen: "heizen"}[group] || "fragen";
  page = next;
  document.body.dataset.ort = tool ? "werkzeuge" : next;
  for (const el of parts) el.classList.toggle("aus", !el.dataset.seite.split(" ").includes(document.body.dataset.ort));
  if (tool) window.HL.showTool(tool);
  for (const a of document.querySelectorAll("[data-ansicht]")) if (a.dataset.ansicht === view) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  const back = $("zurueck");
  back.hidden = HOME[view] === next;
  back.href = "#" + HOME[view];
  back.textContent = PAGES[HOME[view]]?.[1] || "";
  document.title = (next === "haus" ? "" : (tool ? $("frage").textContent : PAGES[next][1]) + " · ") + "Hauslabor";
  dispatchEvent(new Event("resize"));                                  // drawings measure their width
  dispatchEvent(new CustomEvent("seite", {detail: next}));
}
// back: return to where the reader was on that page
function go(id, back = false) {
  id = OLD[id] || id;
  const next = pageOf(id);
  if (!next) return false;
  const other = next !== page;
  if (other) { if (page) left[page] = scrollY; show(next); }
  const el = $(id);
  if (el?.tagName === "DETAILS") el.open = true;
  const y = back && other ? left[next] || 0 : 0;
  settle = () => { if (id !== next) el.scrollIntoView({block: "start"}); else scrollTo(0, y); };
  settle();
  if (el?.tagName === "SELECT") el.focus({preventScroll: true});
  return true;
}
function open(id) {
  if (!go(id)) return;
  if (location.hash !== "#" + id) try { history.pushState(null, "", "#" + id); } catch (e) {}
}
document.addEventListener("click", e => {
  const a = e.target.closest('a[href^="#"]');
  if (!a || a.dataset.hilfe !== undefined || e.defaultPrevented || e.ctrlKey || e.metaKey || e.shiftKey || !pageOf(OLD[a.hash.slice(1)] || a.hash.slice(1))) return;
  e.preventDefault();
  const id = a.hash.slice(1);
  if (a.id === "zurueck") { go(id, true); try { history.pushState(null, "", "#" + id); } catch (err) {} } else open(id);
  if (!["SELECT", "INPUT"].includes(document.activeElement.tagName)) $("main").focus({preventScroll: true});
});
// back and forward, or an address typed by hand
const fromAddress = () => { const id = location.hash.slice(1); if (id ? !go(id, true) && !page : true) go("haus", true); };
addEventListener("popstate", fromAddress);
// the browser itself scrolls to the element of a new address afterwards, for example past the heading of a tool
addEventListener("hashchange", () => requestAnimationFrame(() => settle()));
addEventListener("load", () => requestAnimationFrame(() => settle()));
window.ANSICHT = {open, get page() { return page; }};
fromAddress();
})();
