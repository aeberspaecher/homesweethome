// Colours for the building file (YAML or JSON). A <pre> with the coloured text lies behind the textarea,
// whose own text is transparent; both have the same font, padding and line breaks. Only colours differ:
// bold or italic letters could be wider and shift the text against the cursor.
(() => {
"use strict";
const STRING = /"(?:[^"\\\n]|\\.)*"?|'(?:[^'\n]|'')*'?/y;
// plain words up to ": ", " #" or the end of the line; inside [] and {} also up to a comma or bracket
const BLOCK = /(?:[^\s:]|:(?!\s|$)|[ \t]+(?=[^\s#:]))+/y;
const FLOW = /(?:[^\s:,[\]{}]|:(?![\s,[\]{}]|$)|[ \t]+(?=[^\s#:,[\]{}]))+/y;
const NUMBER = /^[-+]?(?:\d[\d_]*\.?\d*|\.\d+)(?:[eE][-+]?\d+)?$/;
const WORD = /^(?:true|false|null|yes|no|on|off|~)$/i;

// [[kind, text], ...]: kind is key, num, word, str, com, pun or "" (white space); the texts add up to the input
function tokens(text) {
  const out = [];
  let i = 0, depth = 0;
  const put = (kind, t) => { out.push([kind, t]); i += t.length; };
  const match = re => { re.lastIndex = i; const m = re.exec(text); return m && m[0]; };
  const isKey = (end, quoted) => { const re = quoted ? /[ \t]*:/y : /[ \t]*:(?=[\s,[\]{}]|$)/y; re.lastIndex = end; return re.test(text); };
  while (i < text.length) {
    const c = text[i], space = match(/\s+/y);
    if (space) { put("", space); continue; }
    if (c === "#" && (i === 0 || /\s/.test(text[i - 1]))) { put("com", match(/.*/y)); continue; }
    if (c === "-" && !depth && /^(?:\s|$)/.test(text.slice(i + 1, i + 2))) { put("pun", c); continue; }
    if (c === "[" || c === "{") { depth++; put("pun", c); continue; }
    if (depth && (c === "]" || c === "}")) { depth--; put("pun", c); continue; }
    if (c === '"' || c === "'") { const t = match(STRING); put(isKey(i + t.length, true) ? "key" : "str", t); continue; }
    const t = c === ":" || depth && c === "," ? null : match(depth ? FLOW : BLOCK);
    if (!t) { put("pun", c); continue; }
    put(isKey(i + t.length, false) ? "key" : NUMBER.test(t) ? "num" : WORD.test(t) ? "word" : "str", t);
  }
  return out;
}
const esc = t => t.replace(/&/g, "&amp;").replace(/</g, "&lt;");
const html = text => tokens(text).map(([k, t]) => k ? `<span class="y-${k}">${esc(t)}</span>` : t).join("");
// ---- a building as YAML, for houses without a text of their own ------------------------------------------------
// Short lists and mappings stay on one line, as in the example files. Text that YAML could read as something else is quoted.
const PLAIN = /^[A-Za-zÄÖÜäöüß](?:[\wÄÖÜäöüß.()\/²³-]| (?! |$))*$/, RESERVED = /^(?:y|n|yes|no|on|off|true|false|null)$/i;
const scalar = v => typeof v === "string" ? PLAIN.test(v) && !RESERVED.test(v) ? v : JSON.stringify(v)
  : typeof v === "number" ? String(v).replace(/^(-?\d+)e/, "$1.0e") : String(v);        // PyYAML wants a point before the e
const flow = v => Array.isArray(v) ? `[${v.map(flow).join(", ")}]` : v && typeof v === "object" ? `{${Object.entries(v).map(([k, x]) => `${scalar(k)}: ${flow(x)}`).join(", ")}}` : scalar(v);
function block(v, pad) {               // lines of a list or mapping, indented by pad
  const item = (head, x) => {
    const line = flow(x), leaf = !x || typeof x !== "object";
    return leaf || pad.length + head.length + line.length < 110 && (pad || Array.isArray(x)) ? [`${pad}${head} ${line}`] : [`${pad}${head}`, ...block(x, pad + "  ")];
  };
  return Array.isArray(v) ? v.flatMap(x => {
    const [first, ...rest] = item("-", x);
    return first === pad + "-" ? [`${pad}- ${rest[0].slice(pad.length + 2)}`, ...rest.slice(1)] : [first, ...rest];
  }) : Object.entries(v).flatMap(([k, x]) => item(scalar(k) + ":", x));
}
const yaml = v => block(v, "").join("\n") + "\n";

window.EDITOR = {tokens, html, yaml};
if (typeof document === "undefined") return;

const ta = document.getElementById("ed-text"), pre = document.getElementById("ed-farben");
const own = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value");
const follow = () => { pre.scrollTop = ta.scrollTop; pre.scrollLeft = ta.scrollLeft; };
const size = () => { pre.style.width = ta.clientWidth + "px"; pre.style.height = ta.clientHeight + "px"; follow(); };
const paint = () => { pre.innerHTML = html(own.get.call(ta)) + "\n"; size(); };
// the page also sets the text itself (templates, opened files, forms), which fires no input event
Object.defineProperty(ta, "value", {configurable: true, get() { return own.get.call(ta); }, set(v) { own.set.call(ta, v); paint(); }});
let due = 0;                               // once per frame, however fast the keys come
ta.addEventListener("input", () => { due ||= requestAnimationFrame(() => { due = 0; paint(); }); });
ta.addEventListener("scroll", follow, {passive: true});
new ResizeObserver(size).observe(ta);
paint();
ta.parentElement.classList.add("an");      // only now is the text of the textarea made transparent
})();
