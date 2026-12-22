// The house in 3D: draws the faces of homesweethome.model3d.building_3d with WebGL, coloured by
// heat load, U-value or room temperature. No library: some hundred flat polygons need a depth
// buffer, two small shaders and a ray for the tap on a face.
(() => {
const {$, fmt, esc, heat} = window.HL;
const box = $("v3-box"), body = $("v3-body");
const num = x => typeof x === "number" && isFinite(x);

body.innerHTML = `
  <p class="lede">Zum Prüfen, ob das Haus richtig eingegeben ist, und um zu sehen, wo die Wärme hinausgeht. Ziehen dreht das Haus, am Handy waagerecht mit einem Finger, kippen und vergrößern mit zweien. Ein Tipp auf eine Fläche zeigt das Bauteil.</p>
  <div class="ws-btns" id="v3-mode" role="group" aria-label="Einfärben nach">
    <button type="button" data-m="load">Heizlast</button><button type="button" data-m="u">U-Wert</button><button type="button" data-m="temp">Temperatur</button></div>
  <div class="v3-stage"><canvas id="v3-gl" tabindex="0" role="img" aria-label="Drehbare 3D-Ansicht des Hauses. Pfeiltasten drehen, Plus und Minus vergrößern und verkleinern."></canvas>
    <div id="v3-labels" aria-hidden="true"></div>
    <svg class="v3-n" viewBox="-24 -24 48 48" aria-hidden="true"><g id="v3-north"><path d="M0 18V-8M-6 -1L0 -8L6 -1" fill="none" stroke="var(--ink)" stroke-width="2.5"/><text y="-12" text-anchor="middle" font-size="12" font-weight="800" fill="var(--ink)">N</text></g></svg>
    <div class="v3-zoom"><button type="button" data-v="in" aria-label="Vergrößern">+</button><button type="button" data-v="out" aria-label="Verkleinern">−</button></div></div>
  <div class="scale v3-scale"><span id="v3-lo"></span><i id="v3-bar"></i><span id="v3-hi"></span></div>
  <p class="note" id="v3-key" style="margin:0 0 10px"></p>
  <p class="verdict" id="v3-info" aria-live="polite"></p>
  <div class="v3-ctl">
    <label>Geschosse auseinanderziehen<input type="range" id="v3-lift" min="0" max="1" step="0.02" value="0"></label>
    <label class="chk"><input type="checkbox" id="v3-roof" checked> Dachraum und Keller</label>
    <label class="chk"><input type="checkbox" id="v3-names" checked> Raumnamen</label>
    <button type="button" class="mini" data-v="iso">Schräg</button><button type="button" class="mini" data-v="top">Von oben</button></div>
  <p class="warn" id="v3-miss"></p>
  <p class="note" id="v3-note"></p>`;

const cv = $("v3-gl"), stage = cv.parentElement;
const HOME = {az: 215, el: 28, zoom: 1};          // seen from the south-west
let view = {...HOME}, mode = "load", sel = null, picked = null, model = null, scene = null, gl = null, prog = null, queued = false;

// ---- small vector and polygon helpers ----------------------------------------
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const unit = a => { const l = Math.hypot(...a) || 1; return a.map(v => v / l); };
function normal(p) {                              // Newell's method: also right for an L
  const n = [0, 0, 0];
  p.forEach((a, i) => { const c = cross(sub(a, p[0]), sub(p[(i + 1) % p.length], p[0])); for (let k = 0; k < 3; k++) n[k] += c[k]; });
  return unit(n);
}
function triangles(p, n) {                        // ear clipping, corner indices
  const idx = p.map((_, i) => i), out = [];
  const turn = (a, b, c) => dot(cross(sub(p[b], p[a]), sub(p[c], p[b])), n);
  while (idx.length > 3) {
    let cut = -1;
    for (let i = 0; i < idx.length && cut < 0; i++) {
      const a = idx.at(i - 1), b = idx[i], c = idx[(i + 1) % idx.length], t = turn(a, b, c);
      if (Math.abs(t) < 1e-7) { idx.splice(i, 1); cut = -2; break; }           // corner on a straight edge
      if (t < 0) continue;
      if (!idx.some(q => q !== a && q !== b && q !== c && turn(a, b, q) >= -1e-7 && turn(b, c, q) >= -1e-7 && turn(c, a, q) >= -1e-7)) cut = i;
    }
    if (cut === -2) continue;
    if (cut < 0) cut = 0;                         // degenerate polygon: go on anyway
    out.push([idx.at(cut - 1), idx[cut], idx[(cut + 1) % idx.length]]);
    idx.splice(cut, 1);
  }
  if (idx.length === 3) out.push(idx);
  return out;
}

// ---- colours -----------------------------------------------------------------
const rgb = c => c.startsWith("#") ? [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16)) : c.match(/\d+/g).map(Number);
const GREY = rgb("#d5d0c8"), GLASS = rgb("#5ba3d0"), PALE = rgb("#e6ebee"), DOOR = rgb("#8a6a48");
const TEMP = ["#5b93c9", "#f5f0e8", "#b5452b"].map(rgb), U_MAX = 2;
const mixT = t => { const k = t < 0.5 ? 0 : 1, f = t * 2 - k; return TEMP[k].map((v, i) => v + (TEMP[k + 1][i] - v) * f); };
const heatRGB = t => rgb(heat(0.08 + 0.92 * Math.max(0, Math.min(1, t))));
function palette() {
  const h = window.HL.house(), now = window.HL.uNow(), temps = window.HL.roomTemps(), rooms = {};
  const base = Object.fromEntries((h.constructions || []).map(c => [c.name, c.U]));
  for (const f of h.floors || []) for (const r of f.rooms) rooms[r.name] = {...r, theta: num(temps[r.name]) ? temps[r.name] : r.theta, q: r.heated && r.area > 0 && num(r.phi) ? r.phi / r.area : null};
  const all = Object.values(rooms), q = all.map(r => r.q).filter(num), th = all.map(r => r.theta).filter(num);
  const U = f => !num(f.U) ? null : num(now[f.c]) && base[f.c] > 0 ? f.U * now[f.c] / base[f.c] : f.U;
  let lo, hi, text, css;
  if (mode === "load") {
    lo = Math.min(0, ...q); hi = Math.max(1, ...q);
    text = [fmt(lo) + " W/m²", fmt(hi) + " W/m²"]; css = "linear-gradient(90deg,#fbe3d6,#b5452b)";
  } else if (mode === "u") {
    lo = 0; hi = U_MAX;
    text = ["0", fmt(hi, 1) + " W/m²K und mehr"]; css = "linear-gradient(90deg,#fbe3d6,#b5452b)";
  } else {
    lo = Math.min(10, ...th); hi = Math.max(24, ...th);     // a wide scale: a house at 20 °C throughout is not blue
    text = [fmt(lo) + " °C", fmt(hi) + " °C"]; css = "linear-gradient(90deg,#5b93c9,#f5f0e8,#b5452b)";
  }
  const colour = f => {
    if (mode === "u") { const u = U(f); return u == null ? GREY : heatRGB(u / hi); }
    if (f.kind === "window") return mode === "temp" ? PALE : GLASS;
    if (f.kind === "door") return DOOR;
    const r = rooms[f.room];
    if (!r) return GREY;
    if (mode === "load") return r.q == null ? GREY : heatRGB((r.q - lo) / (hi - lo));
    return num(r.theta) ? mixT(Math.max(0, Math.min(1, (r.theta - lo) / (hi - lo)))) : GREY;
  };
  return {rooms, U, colour, text, css};
}

// ---- scene: triangles and lines from the faces ---------------------------------
const LIFT = 3.2;                                 // m between the storeys when pulled apart
function build() {
  const m = model, pal = palette(), lift = +$("v3-lift").value * LIFT, shell = $("v3-roof").checked;
  const ground = Math.max(0, m.levels.findIndex(l => l.z >= -1e-6));
  const up = lev => lift * Math.max(0, lev - ground);
  const cx = m.size[0] / 2, cy = m.size[1] / 2;
  const put = (p, lev) => [p[0] - cx, p[1] - cy, p[2] + up(lev)];
  const faces = [], clear = [], solid = [], glass = [], lines = [], edges = new Map();
  const light = unit([-0.45, -0.7, 1.1]);
  const tri = (list, f, c, a) => {
    const s = 0.8 + 0.2 * Math.max(0, dot(f.n, light)), v = c.map(x => x / 255 * s * a);
    for (const t of f.tris) for (const i of t) list.push(...f.q[i], ...v, a);
  };
  for (const f of m.faces) {
    const see = f.kind === "attic" || f.kind === "cellar";
    if (see && !shell) continue;
    const q = f.p.map(p => put(p, f.level)), n = normal(q), g = {f, q, n, tris: triangles(q, n)};
    (see ? clear : faces).push(g);
    tri(see ? glass : solid, g, see ? [168, 158, 146] : pal.colour(f), see ? 0.3 : 1);
    q.forEach((a, i) => {                         // an edge between two level parts of one room is no edge
      const b = q[(i + 1) % q.length], k = [a, b].map(p => p.map(v => v.toFixed(2)).join()).sort().join("|") + f.kind + f.room;
      const e = edges.get(k);
      if (e && dot(e.n, n) > 0.999) e.off = true; else edges.set(k, {a, b, n, see, on: sel && !see && f.room === sel});
    });
  }
  const line = (a, b, c, w) => { for (const [t, s] of [[0, -1], [0, 1], [1, -1], [1, -1], [0, 1], [1, 1]]) lines.push(...a, ...b, t, s * w, ...c); };
  for (const e of edges.values()) if (!e.off) line(e.a, e.b, e.see ? [0.5, 0.47, 0.43] : e.on ? [0.12, 0.31, 0.47] : [0.2, 0.18, 0.16], e.see ? 0.6 : e.on ? 1.9 : 0.8);
  const M = 0.14 * Math.max(...m.size), X = cx + M, Y = cy + M, gz = -0.03, floor = [];
  const gq = [[-X, -Y, gz], [X, -Y, gz], [X, Y, gz], [-X, Y, gz]];
  for (const i of [0, 1, 2, 0, 2, 3]) floor.push(...gq[i], 0.62 * 0.45, 0.56 * 0.45, 0.46 * 0.45, 0.45);
  const zs = [...faces, ...clear].flatMap(g => g.q.map(p => p[2])), z0 = Math.min(0, ...zs), z1 = Math.max(...zs);
  scene = {faces, clear, solid, glass, lines, floor, pal, mid: [0, 0, (z0 + z1) / 2], R: Math.hypot(X, Y, (z1 - z0) / 2),
           labels: m.labels.map(l => ({...l, q: put(l.p, l.level)})), dirty: true};
  $("v3-lo").textContent = pal.text[0]; $("v3-hi").textContent = pal.text[1]; $("v3-bar").style.background = pal.css;
  $("v3-key").textContent = mode === "u" ? "U-Werte wie oben eingestellt, Schieberegler und Werkstatt eingerechnet. Grau: ohne U-Wert."
    : mode === "load" ? "Heizlast je Quadratmeter Raumfläche im Bestand, wie im Grundriss. Blau: Fenster, braun: Türen, grau: unbeheizt."
    : "Raumtemperatur für die Heizlast; bei unbeheizten Räumen stellt sie sich ein. Weiß: Fenster, braun: Türen.";
}

// ---- WebGL -------------------------------------------------------------------
function shader(vs, fs) {
  const p = gl.createProgram();
  for (const [t, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
    const s = gl.createShader(t); gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(p, s);
  }
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p) || "WebGL");
  return p;
}
function initGL() {
  gl = cv.getContext("webgl", {antialias: true, alpha: true, premultipliedAlpha: true});
  if (!gl) return false;
  const fs = "precision mediump float;varying vec4 c;void main(){gl_FragColor=c;}";
  prog = {
    face: shader("attribute vec3 p;attribute vec4 k;uniform mat4 m;varying vec4 c;void main(){gl_Position=m*vec4(p,1.);c=k;}", fs),
    line: shader(`attribute vec3 a;attribute vec3 b;attribute vec2 e;attribute vec3 k;uniform mat4 m;uniform vec2 s;varying vec4 c;
      void main(){vec4 A=m*vec4(a,1.),B=m*vec4(b,1.);vec2 d=(B.xy/B.w-A.xy/A.w)*s;float l=length(d);d=l>0.?d/l:vec2(1.,0.);
      vec4 q=e.x<.5?A:B;q.xy+=(vec2(-d.y,d.x)*e.y+d*(e.x*2.-1.)*abs(e.y)*.5)/s*2.*q.w;q.z-=.0012*q.w;gl_Position=q;c=vec4(k,1.);}`, fs),
    buf: {},
  };
  return true;
}
function frame() {                                // camera: right, up, back and the focal length
  const a = view.az * Math.PI / 180, e = view.el * Math.PI / 180, W = cv.clientWidth, H = cv.clientHeight;
  const back = [Math.sin(a) * Math.cos(e), Math.cos(a) * Math.cos(e), Math.sin(e)];
  const right = [-Math.cos(a), Math.sin(a), 0], up = cross(back, right), D = 4 * scene.R;
  const eye = back.map((v, i) => scene.mid[i] + v * D);
  const f = view.zoom * 3.55 * Math.min(1.2, W / H * 0.95), near = 2 * scene.R, far = 6 * scene.R;
  return {right, up, back, eye, f, W, H, near, far};
}
function matrix(c) {
  const {right: r, up: u, back: b, eye, f, W, H, near, far} = c, sx = f * H / W, A = (far + near) / (near - far), B = 2 * far * near / (near - far);
  const z = [...b, -dot(b, eye)], rows = [[...r, -dot(r, eye)].map(v => v * sx), [...u, -dot(u, eye)].map(v => v * f), z.map((v, i) => v * A + (i === 3 ? B : 0)), z.map(v => -v)];
  return new Float32Array([0, 1, 2, 3].flatMap(k => rows.map(q => q[k])));
}
const project = (c, p) => { const d = sub(p, c.eye), w = -dot(d, c.back); return [c.W / 2 + dot(d, c.right) / w * c.f * c.H / 2, c.H / 2 - dot(d, c.up) / w * c.f * c.H / 2]; };
function hit(list, o, d) {                        // nearest face that turns towards the eye
  let best = null, t0 = Infinity;
  for (const g of list) {
    const dn = dot(d, g.n);
    if (dn >= -1e-9) continue;
    const t = dot(sub(g.q[0], o), g.n) / dn;
    if (t <= 0 || t >= t0) continue;
    const x = o.map((v, i) => v + t * d[i]);
    if (g.tris.some(([i, j, k]) => [[i, j], [j, k], [k, i]].every(([p, q]) => dot(cross(sub(g.q[q], g.q[p]), sub(x, g.q[p])), g.n) >= -1e-6))) { best = g; t0 = t; }
  }
  return {g: best, t: t0};
}
function paint() {
  queued = false;
  if (!box.open || !scene || !gl || gl.isContextLost() || !cv.clientWidth) return;
  const dpr = Math.min(devicePixelRatio || 1, 2.5), w = Math.round(cv.clientWidth * dpr), h = Math.round(cv.clientHeight * dpr);
  if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
  const c = frame(), m = matrix(c);
  gl.viewport(0, 0, w, h);
  gl.clearColor(0, 0, 0, 0);
  gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.depthMask(true);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
  const draw = (p, name, layout) => {
    const data = scene[name], stride = layout.reduce((a, l) => a + l[1], 0);
    if (!data.length) return;
    const b = prog.buf[name] ||= gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, b);
    if (scene.dirty) gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.STATIC_DRAW);
    gl.useProgram(p);
    gl.uniformMatrix4fv(gl.getUniformLocation(p, "m"), false, m);
    let o = 0;
    const at = layout.map(([k, n]) => { const i = gl.getAttribLocation(p, k); gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, 4 * stride, 4 * o); o += n; return i; });
    gl.drawArrays(gl.TRIANGLES, 0, data.length / stride);
    at.forEach(i => gl.disableVertexAttribArray(i));
  };
  const F = [["p", 3], ["k", 4]];
  gl.enable(gl.CULL_FACE);
  draw(prog.face, "solid", F);
  gl.disable(gl.CULL_FACE);
  gl.useProgram(prog.line);
  gl.uniform2f(gl.getUniformLocation(prog.line, "s"), cv.clientWidth, cv.clientHeight);
  draw(prog.line, "lines", [["a", 3], ["b", 3], ["e", 2], ["k", 3]]);
  gl.depthMask(false);
  draw(prog.face, "floor", F);
  gl.enable(gl.CULL_FACE);
  draw(prog.face, "glass", F);
  gl.depthMask(true);
  scene.dirty = false;
  labels(c);
}
function labels(c) {
  const used = [], out = [];
  const add = (p, html, wide) => {
    const [x, y] = project(c, p), b = [x - wide / 2, y - 15, x + wide / 2, y + 15];
    if (b[0] < 0 || b[2] > c.W || b[1] < 0 || b[3] > c.H || used.some(u => b[0] < u[2] && b[2] > u[0] && b[1] < u[3] && b[3] > u[1])) return;
    used.push(b);
    out.push(`<span style="left:${x.toFixed(1)}px;top:${y.toFixed(1)}px">${html}</span>`);
  };
  $("v3-north").setAttribute("transform", `rotate(${(Math.atan2(c.right[1], c.up[1]) * 180 / Math.PI).toFixed(1)})`);
  if ($("v3-names").checked && view.el > 12) for (const l of [...scene.labels].sort((a, b) => b.clear - a.clear)) {
    const top = [l.q[0], l.q[1], l.q[2] + 0.02], d = sub(top, c.eye), t = hit(scene.faces, c.eye, d).t;
    if (t < 0.9995) continue;                     // something stands before it
    const r = scene.pal.rooms[l.room] || {}, v = mode === "temp" ? (num(r.theta) ? fmt(r.theta) + " °C" : "") : mode === "load" && r.q != null ? fmt(r.q) + " W/m²" : "";
    add(top, `${esc(l.room)}${v ? `<br><b>${v}</b>` : ""}`, 6.6 * Math.max(l.room.length, v.length) + 6);
  }
  $("v3-labels").innerHTML = out.join("");
}
const redraw = () => { if (!queued) { queued = true; requestAnimationFrame(paint); } };

// ---- what a tap on a face tells -------------------------------------------------
const WORD = {wall: "Außenwand", partition: "Innenwand", window: "Fenster", door: "Tür", roof: "Decke oder Dach", slope: "Dachschräge", floor: "Boden", attic: "Unbeheizter Dachraum", cellar: "Unbeheizter Keller"};
const SIDE = ["Norden", "Nordosten", "Osten", "Südosten", "Süden", "Südwesten", "Westen", "Nordwesten"];
const TO = {outside: "außen", ground: "Erdreich", unheated: "unbeheizt", neighbour: "Nachbarhaus"};
function tell(g) {
  if (!g) { $("v3-info").textContent = "Tippen Sie auf eine Fläche, um Raum und Bauteil zu sehen."; return; }
  const {f, n} = g, pal = scene.pal, r = pal.rooms[f.room], u = pal.U(f);
  const con = (window.HL.house().constructions || []).find(c => c.name === f.c);
  const side = Math.abs(n[2]) < 0.98 ? " nach " + SIDE[Math.round((Math.atan2(n[0], n[1]) * 180 / Math.PI + 360) % 360 / 45) % 8] : "";
  const what = (con && con.label) || WORD[f.kind];
  if (!f.room) { $("v3-info").textContent = `${WORD[f.kind]}: kein Raum der Gebäudedatei, nur gezeichnet.`; return; }
  $("v3-info").innerHTML = `<b>${esc(f.room)}</b>${r ? ` · ${r.heated ? "" : "unbeheizt, "}${fmt(r.theta, 1).replace(",0", "")} °C${r.q != null ? `, Heizlast ${fmt(r.phi)} W (${fmt(r.q)} W/m²)` : ""}` : ""}<br>`
    + (u == null ? `${esc(WORD[f.kind])}${side}: ${f.kind === "wall" ? "In der Gebäudedatei steht dazu kein Bauteil." : f.kind === "partition" ? "zum Nachbarraum, kein eigenes Bauteil in der Gebäudedatei." : `${f.kind === "floor" ? "Darunter" : "Darüber"} liegt ein anderer Raum, kein eigenes Bauteil.`}`
      : `${esc(what)}${side} · U ${fmt(u, 2)} W/m²K${Math.abs(u / f.U - 1) > 0.005 ? ` (Bestand ${fmt(f.U, 2)})` : ""} · ${fmt(f.A, 1)} m² laut Datei · grenzt an: ${esc(TO[f.to] || f.to)}`);
}

// ---- pointer, wheel and keys -------------------------------------------------------
const clampView = () => { view.az = (view.az % 360 + 360) % 360; view.el = Math.max(-20, Math.min(89.9, view.el)); view.zoom = Math.max(0.6, Math.min(6, view.zoom)); };
const turn = (dx, dy, k = 0.45) => { view.az += dx * k; view.el += dy * k; clampView(); redraw(); };
const fingers = new Map();
let moved = 0;
cv.addEventListener("pointerdown", e => { fingers.set(e.pointerId, [e.clientX, e.clientY]); if (fingers.size === 1) moved = 0; cv.setPointerCapture(e.pointerId); });
cv.addEventListener("pointermove", e => {
  const old = fingers.get(e.pointerId);
  if (!old) return;
  const now = [e.clientX, e.clientY], dx = now[0] - old[0], dy = now[1] - old[1];
  moved += Math.abs(dx) + Math.abs(dy);
  if (fingers.size === 2) {
    const other = [...fingers].find(([id]) => id !== e.pointerId)[1];
    const d0 = Math.hypot(old[0] - other[0], old[1] - other[1]), d1 = Math.hypot(now[0] - other[0], now[1] - other[1]);
    if (d0 > 10) view.zoom *= d1 / d0;
    turn(dx / 2, dy / 2);
  } else turn(dx, dy);
  fingers.set(e.pointerId, now);
});
const lift = e => { fingers.delete(e.pointerId); };
cv.addEventListener("pointercancel", lift);
cv.addEventListener("pointerup", e => {
  const tap = fingers.size === 1 && moved < 6;
  lift(e);
  if (!tap || !scene) return;
  const c = frame(), b = cv.getBoundingClientRect(), x = (e.clientX - b.left - c.W / 2) / (c.f * c.H / 2), y = (c.H / 2 - e.clientY + b.top) / (c.f * c.H / 2);
  const d = c.right.map((v, i) => v * x + c.up[i] * y - c.back[i]);
  const g = hit(scene.faces, c.eye, d).g || hit(scene.clear, c.eye, d).g;
  sel = g && g.f.room; picked = g;
  build(); tell(g); redraw();
});
cv.addEventListener("wheel", e => {               // plain scrolling stays with the page
  if (!e.ctrlKey && !e.metaKey) return;
  e.preventDefault(); view.zoom *= Math.exp(-e.deltaY * 0.004); clampView(); redraw();
}, {passive: false});
cv.addEventListener("keydown", e => {
  const k = {ArrowLeft: [-8, 0], ArrowRight: [8, 0], ArrowUp: [0, 6], ArrowDown: [0, -6]}[e.key];
  if (k) turn(...k, 1); else if (e.key === "+" || e.key === "-") { view.zoom *= e.key === "+" ? 1.2 : 1 / 1.2; clampView(); redraw(); } else return;
  e.preventDefault();
});
body.addEventListener("click", e => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.m) { mode = b.dataset.m; update(); }
  if (b.dataset.v === "in" || b.dataset.v === "out") view.zoom *= b.dataset.v === "in" ? 1.25 : 0.8;
  if (b.dataset.v === "iso") view = {...HOME};
  if (b.dataset.v === "top") view = {az: 180, el: 89.9, zoom: 1};
  clampView(); redraw();
});
for (const id of ["v3-lift", "v3-roof", "v3-names"]) $(id).addEventListener("input", () => { if (scene) { build(); redraw(); } });
cv.addEventListener("webglcontextlost", e => e.preventDefault());
cv.addEventListener("webglcontextrestored", () => { initGL(); if (scene) scene.dirty = true; redraw(); });
new ResizeObserver(redraw).observe(stage);

// ---- called by the page when the house, the sliders or the room temperatures change ----
function update() {
  if (!box.open) return;
  const m = window.HL.house().model3d || null, fresh = m !== model;
  model = m;
  for (const b of $("v3-mode").children) b.setAttribute("aria-pressed", String(b.dataset.m === mode));
  const ok = !!m && (gl || initGL());
  for (const el of body.children) el.hidden = !ok && el.id !== "v3-note";
  if (!ok) {
    scene = null;
    $("v3-note").textContent = m ? "Dieser Browser zeigt keine 3D-Grafik (WebGL fehlt oder ist abgeschaltet)."
      : "Zu diesem Haus fehlt das 3D-Modell, weil es mit einer älteren Fassung gerechnet wurde. Öffnen Sie die Gebäudedatei noch einmal oder rechnen Sie das Haus im Editor unten neu.";
    return;
  }
  if (fresh) { sel = picked = null; view = {...HOME}; $("v3-lift").value = 0; }
  build();
  tell(picked);
  const miss = m.missing || [];
  $("v3-miss").textContent = miss.length ? "Bitte in der Gebäudedatei prüfen:\n" + miss.join("\n") : "";
  $("v3-note").textContent = [
    m.scaled ? "Grundriss maßstäblich nach den Raumumrissen, in Außenmaßen." : "Ohne Raumumrisse (outline) ist die Lage der Räume ein Schema; Länge und Breite des Hauses folgen aus den Fassadenflächen.",
    "Fenster und Türen haben ihre Größe aus der Datei, aber nicht ihre genaue Lage: Sie sind auf der passenden Außenwand gleichmäßig verteilt.",
    m.assumed_roof ? "Die Dachform steht nicht in der Datei; gezeichnet ist ein angenommenes Satteldach." : ""].filter(Boolean).join(" ");
  redraw();
}
box.addEventListener("toggle", update);
$("jump-3d").addEventListener("click", () => { box.open = true; });
if (location.hash === "#v3-box") box.open = true;
window.HL.on3d = update;
update();
})();
