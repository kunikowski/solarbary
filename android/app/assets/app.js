// app.js - solarbary for Android: the 5 tabs of the Linux app, for touch.
"use strict";
const $ = id => document.getElementById(id);
const BG = "#0b0f1a", FG = "#dfe6f0", GRID = "#26304a", DIM = "#56627e";
const GROUP_COLOURS = { "main belt": "#8d7f6a", "Jupiter trojans": "#b08f5a", "centaurs": "#7aa0a0",
  "Kuiper belt": "#6f86b5", "near-Earth": "#d08a6a" };
const KIND_COLOURS = { "dwarf planet": "#c9b8a6", "asteroid": "#a89a86", "Jupiter trojan": "#c8a46e",
  "centaur": "#8fc0c0", "Kuiper belt": "#9fb0d8", "detached object": "#c79ad8", "scattered disc": "#b99ad8",
  "comet": "#7fe0ff", "interstellar": "#ff7fd0" };
const MOON_COLOUR = "#c8c8c0", CRAFT_COLOUR = "#7dff8a", LIGHT_COLOUR = "#ffe9a0";
const SATURN_POLE = [40.589, 83.537], SATURN_RINGS_KM = [74658, 136775];
const PRESETS = [["Phobos & Deimos (Mars)", 0.0004, "Mars"], ["Earth & Moon", 0.009, "Earth"],
  ["Jupiter's big moons", 0.03, "Jupiter"], ["Saturn's moons", 0.06, "Saturn"], ["Pluto & Charon", 0.0006, "Pluto"],
  ["Inner planets (4 au)", 4.2, "Sun"], ["Asteroid belt (8 au)", 8, "Sun"], ["All planets (70 au)", 70, "Sun"],
  ["Kuiper belt (130 au)", 130, "Sun"], ["Heliosphere & Voyagers (400 au)", 400, "Sun"],
  ["Oort cloud (250,000 au)", 250000, "Sun"], ["Nearest stars (25 ly)", 25 * LY_AU, "Sun"],
  ["Neighbourhood (300 ly)", 300 * LY_AU, "Sun"], ["Stars in the catalogue (6,000 ly)", 6000 * LY_AU, "Sun"],
  ["Milky Way (130,000 ly)", 130000 * LY_AU, "Sun"], ["Local Group (6 million ly)", 6e6 * LY_AU, "Sun"]];
const NICE_SECONDS = [];
for (let e = -4; e < 2; e++) for (const m of [1, 2, 5]) NICE_SECONDS.push(m * 10 ** e);
NICE_SECONDS.push(60, 120, 300, 600, 900, 1800, 3600, 7200, 21600, 43200, 86400, 172800, 432000, 864000, 2592000);
for (const y of [0.25, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 1e4, 2e4, 5e4, 1e5, 2e5, 5e5, 1e6, 2e6, 5e6])
  NICE_SECONDS.push(y * 365.25 * 86400);

let U = null;
const saved = JSON.parse(localStorage.getItem("solarbary") || "{}");
const S = Object.assign({
  tab: "uni", live: true, step: "10d", include: PLANETS.slice(),
  orb: { z: 1, px: 0, py: 0, centre: "SSB", span: 11, scale: "sqrt", lines: false },
  bar: { z: 1, px: 0, py: 0, years: 20, arrows: true },
  tl: { years: 60 },
  uni: { s: null, px: 0, py: 0, centre: "Sun", plane: "ecl", selected: null,
    layers: { moons: true, small: true, belts: true, craft: true, stars: true, galaxy: true, orbits: true, labels: true, light: false } },
}, saved);
S.ms = Date.now();
S.playing = false;
const save = () => { const c = Object.assign({}, S); delete c.ms; delete c.playing; localStorage.setItem("solarbary", JSON.stringify(c)); };

// ------------------------------------------------------------ canvas
const cv = $("cv"), ov = $("ov"), ctx = cv.getContext("2d"), octx = ov.getContext("2d");
let W = 0, H = 0, DPR = 1;
function resize() {
  const r = $("stage").getBoundingClientRect();
  DPR = window.devicePixelRatio || 1; W = r.width; H = r.height;
  for (const c of [cv, ov]) { c.width = Math.round(W * DPR); c.height = Math.round(H * DPR); }
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0); octx.setTransform(DPR, 0, 0, DPR, 0, 0);
  redraw();
}
function circle(x, y, r, fill, c = ctx) { c.beginPath(); c.arc(x, y, Math.max(0.5, r), 0, 2 * Math.PI); c.fillStyle = fill; c.fill(); }
function ring(x, y, r, stroke, dash = null, c = ctx, wdt = 1) {
  c.beginPath(); c.arc(x, y, r, 0, 2 * Math.PI); c.strokeStyle = stroke; c.lineWidth = wdt;
  c.setLineDash(dash || []); c.stroke(); c.setLineDash([]);
}
function text(x, y, s, col, size = 12, align = "left", base = "alphabetic", c = ctx) {
  c.font = size + "px system-ui, sans-serif"; c.fillStyle = col; c.textAlign = align; c.textBaseline = base; c.fillText(s, x, y);
}
function multiline(x, y, lines, col, size = 12, c = ctx) { lines.forEach((l, i) => text(x, y + i * (size + 3), l, col, size, "left", "top", c)); }
// polyline with every segment clipped to a box around the screen (Liang-Barsky)
function polyline(pts, stroke, wdt = 1, dash = null, c = ctx) {
  c.strokeStyle = stroke; c.lineWidth = wdt; c.setLineDash(dash || []);
  const lox = -W, hix = 2 * W, loy = -H, hiy = 2 * H;
  c.beginPath();
  let open = false, lx = 0, ly = 0;
  for (let k = 1; k < pts.length; k++) {
    const [x0, y0] = pts[k - 1], [x1, y1] = pts[k], dx = x1 - x0, dy = y1 - y0;
    let t0 = 0, t1 = 1, ok = true;
    for (const [p, q] of [[-dx, x0 - lox], [dx, hix - x0], [-dy, y0 - loy], [dy, hiy - y0]]) {
      if (p === 0) { if (q < 0) { ok = false; break; } }
      else { const r = q / p; if (p < 0) t0 = Math.max(t0, r); else t1 = Math.min(t1, r); if (t0 > t1) { ok = false; break; } }
    }
    if (!ok || !isFinite(x0) || !isFinite(x1)) { open = false; continue; }
    const ax = x0 + t0 * dx, ay = y0 + t0 * dy, bx = x0 + t1 * dx, by = y0 + t1 * dy;
    if (!open || Math.abs(lx - ax) + Math.abs(ly - ay) > 0.5) c.moveTo(ax, ay);
    c.lineTo(bx, by); lx = bx; ly = by; open = t1 >= 1;
  }
  c.stroke(); c.setLineDash([]);
}
// a huge circle: only the arc that crosses the screen
function bigRing(x, y, r, stroke, dash, c = ctx) {
  const diag = Math.hypot(W, H);
  if (r < 2 * diag) { ring(x, y, r, stroke, dash, c); return; }
  const d = Math.hypot(W / 2 - x, H / 2 - y);
  if (d + diag < r || d - diag > r) return;
  const a0 = Math.atan2(H / 2 - y, W / 2 - x), half = Math.min(Math.PI, 1.5 * diag / r);
  c.beginPath(); c.arc(x, y, r, a0 - half, a0 + half); c.strokeStyle = stroke; c.lineWidth = 1;
  c.setLineDash(dash || []); c.stroke(); c.setLineDash([]);
}

// ------------------------------------------------------------ formatting
const fmtInt = v => Math.round(v).toLocaleString("en");
function fmtSeconds(s) {
  if (s < 1) return +(s * 1000).toPrecision(3) + " ms";
  if (s < 60) return +s.toPrecision(3) + " s";
  if (s < 3600) return +(s / 60).toPrecision(3) + " min";
  if (s < 86400) return +(s / 3600).toPrecision(3) + " h";
  if (s < 365.25 * 86400 * 0.9) { const d = +(s / 86400).toFixed(1); return d + (d === 1 ? " day" : " days"); }
  const y = s / (365.25 * 86400);
  if (y >= 1e6) return +(y / 1e6).toPrecision(3) + " million years";
  const r = +y.toPrecision(4); return r + (r === 1 ? " year" : " years");
}
function fmtDist(au) {
  const km = au * AU_KM;
  if (km < 1e6) return fmtInt(km) + " km";
  if (au < 2000) return (+au.toPrecision(4)) + " au (" + fmtInt(km / 1e6) + " million km)";
  const ly = au / LY_AU;
  if (ly < 0.1) return fmtInt(au) + " au (" + ly.toFixed(3) + " ly)";
  if (ly < 1e5) return (ly < 100 ? +ly.toPrecision(4) : fmtInt(ly)) + " light-years";
  return +(ly / 1e6).toPrecision(3) + " million light-years";
}
const lightTime = au => fmtSeconds(au / C_AU_S);
function starRgb(ci) {
  ci = Math.max(-0.4, Math.min(2, ci));
  return ci < 0 ? "#9bb0ff" : ci < 0.3 ? "#cad7ff" : ci < 0.6 ? "#f8f7ff" : ci < 0.8 ? "#fff4ea" : ci < 1.1 ? "#ffe2b4" : ci < 1.5 ? "#ffc78f" : "#ffa35c";
}
function fmtDate(ms) { return new Date(ms).toISOString().slice(0, 16).replace("T", " ") + " UTC"; }

// ------------------------------------------------------------ time controls
function stepMs(ms, kind, n) {
  const d = new Date(ms);
  if (kind === "1min") return ms + n * 60e3;
  if (kind === "15min") return ms + n * 900e3;
  if (kind === "h") return ms + n * 3600e3;
  if (kind === "6h") return ms + n * 6 * 3600e3;
  if (kind === "d") return ms + n * 86400e3;
  if (kind === "10d") return ms + n * 864e6;
  const y = d.getUTCFullYear(), m = d.getUTCMonth() + (kind === "m" ? n : 12 * n);
  const t = new Date(Date.UTC(y, m, 1, d.getUTCHours(), d.getUTCMinutes(), d.getUTCSeconds()));
  const last = new Date(Date.UTC(t.getUTCFullYear(), t.getUTCMonth() + 1, 0)).getUTCDate();
  t.setUTCDate(Math.min(d.getUTCDate(), last));
  return t.getTime();
}
function setLive(v) { S.live = v; $("live").classList.toggle("on", v); if (v) S.ms = Date.now(); redraw(); save(); }
$("live").onclick = () => setLive(!S.live);
$("back").onclick = () => { S.live = false; $("live").classList.remove("on"); S.ms = stepMs(S.ms, S.step, -1); redraw(); };
$("fwd").onclick = () => { S.live = false; $("live").classList.remove("on"); S.ms = stepMs(S.ms, S.step, 1); redraw(); };
$("stepSel").value = S.step;
$("stepSel").onchange = e => { S.step = e.target.value; save(); };
$("play").onclick = () => {
  S.playing = !S.playing; $("play").textContent = S.playing ? "■ Stop" : "▶ Play"; $("play").classList.toggle("on", S.playing);
  if (S.playing) { S.live = false; $("live").classList.remove("on"); playFrame(); }
};
function playFrame() {
  if (!S.playing) return;
  S.ms = stepMs(S.ms, S.step, 1);
  if (S.ms > Date.UTC(9000, 0, 1)) { $("play").click(); return; }
  redraw();
  setTimeout(() => requestAnimationFrame(playFrame), 50);
}
$("date").onclick = () => { $("dateIn").value = new Date(S.ms).toISOString().slice(0, 16); $("dateEdit").style.display = "flex"; };
$("dateCancel").onclick = () => { $("dateEdit").style.display = "none"; };
$("dateNow").onclick = () => { $("dateEdit").style.display = "none"; setLive(true); };
$("dateOk").onclick = () => {
  const v = $("dateIn").value;
  if (v) { const t = Date.parse(v + ":00Z"); if (!isNaN(t)) { S.ms = t; S.live = false; $("live").classList.remove("on"); } }
  $("dateEdit").style.display = "none"; redraw();
};
setInterval(() => { if (S.live && !S.playing) { S.ms = Date.now(); redraw(); } }, 3000);

// ------------------------------------------------------------ tabs + panel
for (const b of document.querySelectorAll("#tabs button")) b.onclick = () => { S.tab = b.dataset.t; closePanel(); save(); showTab(); };
function showTab() {
  for (const b of document.querySelectorAll("#tabs button")) b.classList.toggle("on", b.dataset.t === S.tab);
  $("table").style.display = S.tab === "tab" ? "block" : "none";
  $("zoomBtns").style.display = ["orb", "bar", "uni"].includes(S.tab) ? "flex" : "none";
  octx.clearRect(0, 0, W, H);
  redraw();
}
function closePanel() { $("panel").style.display = "none"; }
window.sbBack = () => {
  if ($("dateEdit").style.display === "flex") { $("dateEdit").style.display = "none"; return true; }
  if ($("panel").style.display === "block") { closePanel(); return true; }
  return false;
};
$("opts").onclick = () => {
  const p = $("panel");
  if (p.style.display === "block") { closePanel(); return; }
  p.innerHTML = panelHtml(); p.style.display = "block"; bindPanel();
};
const opt = (v, label, cur) => `<option value="${v}"${String(v) === String(cur) ? " selected" : ""}>${label}</option>`;
const chk = (id, label, on) => `<label><input type="checkbox" id="${id}"${on ? " checked" : ""}>${label}</label>`;
function panelHtml() {
  let h = "";
  if (S.tab === "orb") {
    h += `<h3>Orbits</h3><div class="row"><select id="o_centre">${["SSB", "Sun", "Earth"].map(c => opt(c, "Centre: " + c, S.orb.centre)).join("")}</select>
      <select id="o_span">${[[2, "Inner (2 au)"], [6, "Jupiter (6 au)"], [11, "Saturn (11 au)"], [50, "All (50 au)"]].map(([v, l]) => opt(v, l, S.orb.span)).join("")}</select></div>
      <select id="o_scale">${[["true", "Scale: true (linear)"], ["sqrt", "Scale: square root"], ["log", "Scale: logarithmic"]].map(([v, l]) => opt(v, l, S.orb.scale)).join("")}</select>
      ${chk("o_lines", "lines from Earth", S.orb.lines)}`;
  }
  if (S.tab === "bar") h += `<h3>Sun & barycentre</h3><label>Sun's path ± years <input type="number" id="b_years" min="0" max="100" value="${S.bar.years}" style="width:90px"></label>${chk("b_arrows", "each planet's pull (arrows)", S.bar.arrows)}`;
  if (S.tab === "tl") h += `<h3>Timeline</h3><label>± years <input type="number" id="t_years" min="5" max="500" value="${S.tl.years}" style="width:90px"></label>`;
  if (S.tab === "uni") {
    const L = S.uni.layers;
    h += `<h3>Go to</h3><select id="u_preset"><option value="">— choose a view —</option>${PRESETS.map((p, i) => opt(i, p[0], -1)).join("")}</select>
      <h3>Centre on</h3><select id="u_centre">${centreNames().map(n => opt(n, n, S.uni.centre)).join("")}</select>
      <input type="text" id="u_star" placeholder="or type any star name, e.g. Vega" value="">
      <h3>Plane</h3><select id="u_plane">${opt("ecl", "Solar System (ecliptic)", S.uni.plane)}${opt("gal", "Milky Way (galactic, face-on)", S.uni.plane)}</select>
      <h3>Show</h3>${[["moons", "Moons"], ["small", "Comets & asteroids"], ["belts", "Belts (14,300)"], ["craft", "Spacecraft"],
        ["stars", "Stars (109,402)"], ["galaxy", "Milky Way"], ["orbits", "Orbits"], ["labels", "Names"],
        ["light", "Light from Sun & stars (speed c)"]].map(([k, l]) => chk("u_" + k, l, L[k])).join("")}`;
  }
  h += `<h3>Planets that pull the barycentre</h3>${PLANETS.map(p => chk("p_" + p, p, S.include.includes(p))).join("")}
    <div class="row" style="margin-top:10px"><button id="p_close">Close</button></div>`;
  return h;
}
function bindPanel() {
  const on = (id, ev, f) => { const e = $(id); if (e) e.addEventListener(ev, f); };
  on("o_centre", "change", e => { S.orb.centre = e.target.value; done(); });
  on("o_span", "change", e => { S.orb.span = +e.target.value; done(); });
  on("o_scale", "change", e => { S.orb.scale = e.target.value; done(); });
  on("o_lines", "change", e => { S.orb.lines = e.target.checked; done(); });
  on("b_years", "change", e => { S.bar.years = Math.max(0, Math.min(100, +e.target.value || 0)); done(); });
  on("b_arrows", "change", e => { S.bar.arrows = e.target.checked; done(); });
  on("t_years", "change", e => { S.tl.years = Math.max(5, Math.min(500, +e.target.value || 60)); done(); });
  on("u_preset", "change", e => { if (e.target.value !== "") goPreset(+e.target.value); closePanel(); });
  on("u_centre", "change", e => { S.uni.centre = e.target.value; S.uni.selected = e.target.value; S.uni.px = S.uni.py = 0; done(); });
  on("u_star", "change", e => { const n = findStarName(e.target.value); if (n) { S.uni.centre = n; S.uni.selected = n; S.uni.px = S.uni.py = 0; done(); closePanel(); } else e.target.value = "not found"; });
  on("u_plane", "change", e => { S.uni.plane = e.target.value; done(); });
  for (const k of Object.keys(S.uni.layers)) on("u_" + k, "change", e => { S.uni.layers[k] = e.target.checked; done(); });
  for (const p of PLANETS) on("p_" + p, "change", e => {
    S.include = PLANETS.filter(q => (q === p ? e.target.checked : S.include.includes(q))); done();
  });
  on("p_close", "click", closePanel);
  function done() { save(); redraw(); }
}
function centreNames() {
  return ["Sun", "SSB"].concat(PLANETS, ["Moon"], U.moons.filter(m => m.name !== "Pluto (body)").map(m => m.name),
    U.small.map(b => b.name), U.craft.map(c => c.name), ["Galactic centre (Sgr A*)"], NEIGHBOURS.map(n => n[0]),
    [...new Set(Object.values(U.starNames).filter(v => v[1]).map(v => v[0]))].sort());
}
function findStarName(q) {
  q = q.trim().toLowerCase();
  if (!q) return null;
  let pre = null;
  for (const v of Object.values(U.starNames)) {
    const n = v[0].toLowerCase();
    if (n === q) return v[0];
    if (!pre && n.startsWith(q)) pre = v[0];
  }
  return pre;
}

// ------------------------------------------------------------ gestures
const pointers = new Map();
let gesture = null, lastTap = 0;
cv.addEventListener("pointerdown", e => {
  cv.setPointerCapture(e.pointerId);
  pointers.set(e.pointerId, { x: e.offsetX, y: e.offsetY });
  if (pointers.size === 1) gesture = { mode: "pan", x: e.offsetX, y: e.offsetY, x0: e.offsetX, y0: e.offsetY, t0: Date.now(), moved: false };
  else if (pointers.size === 2) {
    const [a, b] = [...pointers.values()];
    gesture = { mode: "pinch", d: Math.hypot(a.x - b.x, a.y - b.y), mx: (a.x + b.x) / 2, my: (a.y + b.y) / 2, moved: true };
  }
});
cv.addEventListener("pointermove", e => {
  if (!pointers.has(e.pointerId) || !gesture) return;
  pointers.set(e.pointerId, { x: e.offsetX, y: e.offsetY });
  if (gesture.mode === "pan" && pointers.size === 1) {
    const dx = e.offsetX - gesture.x, dy = e.offsetY - gesture.y;
    if (Math.abs(e.offsetX - gesture.x0) + Math.abs(e.offsetY - gesture.y0) > 8) gesture.moved = true;
    if (gesture.moved) { pan(dx, dy); gesture.x = e.offsetX; gesture.y = e.offsetY; }
  } else if (gesture.mode === "pinch" && pointers.size === 2) {
    const [a, b] = [...pointers.values()], d = Math.hypot(a.x - b.x, a.y - b.y), mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
    if (gesture.d > 0) zoom(d / gesture.d, mx, my, false);
    pan(mx - gesture.mx, my - gesture.my);
    gesture.d = d; gesture.mx = mx; gesture.my = my;
  }
});
function endPointer(e) {
  if (!pointers.has(e.pointerId)) return;
  pointers.delete(e.pointerId);
  if (gesture && pointers.size === 0) {
    if (!gesture.moved && Date.now() - gesture.t0 < 500) tap(e.offsetX, e.offsetY);
    gesture = null; save();
  } else if (pointers.size === 1) {
    const [a] = [...pointers.values()];
    gesture = { mode: "pan", x: a.x, y: a.y, x0: a.x, y0: a.y, t0: 0, moved: true };
  }
}
cv.addEventListener("pointerup", endPointer);
cv.addEventListener("pointercancel", endPointer);
cv.addEventListener("wheel", e => { e.preventDefault(); zoom(e.deltaY < 0 ? 1.25 : 0.8, e.offsetX, e.offsetY); }, { passive: false });
$("zin").onclick = () => zoom(2);
$("zout").onclick = () => zoom(0.5);
let raf = 0;
function soon() { if (!raf) raf = requestAnimationFrame(() => { raf = 0; redraw(); }); }
function pan(dx, dy) {
  const v = S.tab === "uni" ? S.uni : S.tab === "orb" ? S.orb : S.tab === "bar" ? S.bar : null;
  if (!v) return;
  v.px += dx; v.py += dy; soon();
}
function zoom(f, x = W / 2, y = H / 2, now = true) {
  if (S.tab === "uni") {
    if (!S.uni.s) return;
    const ns = Math.min(1e13, Math.max(1e-12, S.uni.s * f)); f = ns / S.uni.s;
    const ox = W / 2 + S.uni.px, oy = H / 2 + S.uni.py;
    S.uni.px = x - (x - ox) * f - W / 2; S.uni.py = y - (y - oy) * f - H / 2; S.uni.s = ns;
  } else if (S.tab === "orb" || S.tab === "bar") {
    const v = S[S.tab], nz = Math.min(200000, Math.max(0.05, v.z * f)); f = nz / v.z;
    const ox = W / 2 + v.px, oy = H / 2 + v.py;
    v.px = x - (x - ox) * f - W / 2; v.py = y - (y - oy) * f - H / 2; v.z = nz;
  } else return;
  if (now) { redraw(); save(); } else soon();
}
function tap(x, y) {
  const dbl = Date.now() - lastTap < 350;
  lastTap = Date.now();
  if (S.tab === "tl") { timelineTap(x); return; }
  if (S.tab === "uni") {
    const name = pick(x, y);
    if (dbl && name) { S.uni.centre = name.startsWith("*") ? U.starInfo(+name.slice(1)).name : name; S.uni.px = S.uni.py = 0; }
    S.uni.selected = name; save(); redraw(); return;
  }
  if (dbl && (S.tab === "orb" || S.tab === "bar")) { Object.assign(S[S.tab], { z: 1, px: 0, py: 0 }); redraw(); }
}
function goPreset(i) {
  const [, width, centre] = PRESETS[i];
  S.uni.s = W / width; S.uni.centre = centre; S.uni.px = S.uni.py = 0;
  S.uni.plane = i >= PRESETS.length - 2 ? "gal" : "ecl";
  save(); redraw();
}

// ------------------------------------------------------------ redraw
let st = null;
function redraw() {
  if (!W || !U) return;
  if (S.live && !S.playing) S.ms = Date.now();
  st = state(S.ms, S.include);
  $("date").textContent = fmtDate(S.ms);
  $("live").classList.toggle("on", S.live);
  ctx.fillStyle = BG; ctx.fillRect(0, 0, W, H);
  if (S.tab === "orb") drawOrbits();
  else if (S.tab === "bar") drawBary();
  else if (S.tab === "tl") drawTimeline();
  else if (S.tab === "tab") fillTable();
  else drawUniverse();
}

// ---- tab 1: orbits
function drawOrbits() {
  octx.clearRect(0, 0, W, H);
  const o = S.orb, cx = W / 2 + o.px, cy = H / 2 + o.py, R = (Math.min(W, H) / 2 - 20) * o.z, rmax = o.span, mode = o.scale;
  const frac = r => mode === "true" ? r / rmax : mode === "sqrt" ? Math.sqrt(r / rmax) : Math.log10(1 + r / 0.05) / Math.log10(1 + rmax / 0.05);
  const pos = o.centre === "Earth" ? st.geo : st.bary, origin = o.centre === "Sun" ? pos.Sun : ZERO;
  const shift = sub(pos.Sun, st.hel.Sun);
  const px = v => { const d = sub(v, origin), r = Math.hypot(d[0], d[1]); if (!r) return [cx, cy]; const k = frac(r) * R / r; return [cx + d[0] * k, cy - d[1] * k]; };
  for (const r of [0.5, 1, 2, 5, 10, 20, 30, 40]) {
    if (r > rmax * 1.05) break;
    const rr = frac(r) * R; ring(cx, cy, rr, GRID, [2, 4]); text(cx + rr * 0.707 + 3, cy - rr * 0.707, r + " au", DIM, 10);
  }
  for (const p of PLANETS) polyline(orbitPath(p, st.T, o.z < 20 ? 150 : 1500).map(v => px(add(v, shift))), COLOURS[p], 1, [2, 2]);
  if (o.lines) { const [ex, ey] = px(pos.Earth); for (const p of ["Sun"].concat(PLANETS)) if (p !== "Earth") { const [x, y] = px(pos[p]); polyline([[ex, ey], [x, y]], "#3a4766", 1, [3, 3]); } }
  const [sx, sy] = px(o.centre === "Earth" ? sub(ZERO, st.bary.Earth) : ZERO);
  polyline([[sx - 6, sy], [sx + 6, sy]], "#fff"); polyline([[sx, sy - 6], [sx, sy + 6]], "#fff");
  for (const p of ["Sun"].concat(PLANETS)) {
    const [x, y] = px(pos[p]), trueR = mode === "true" ? RADIUS_KM[p] / AU_KM / rmax * R : 0, r = Math.min(Math.max(SIZES[p], trueR), 20 * W);
    circle(x, y, r, COLOURS[p]);
    if (p === "Saturn") { const k = r / SIZES[p]; ctx.beginPath(); ctx.ellipse(x, y, 12 * k, 4 * k, 0, 0, 2 * Math.PI); ctx.strokeStyle = COLOURS[p]; ctx.stroke(); }
    text(x + r * 0.71 + 4, y - r * 0.71 - 2, p + " " + norm(sub(pos[p], origin)).toFixed(2), COLOURS[p], 12);
  }
  multiline(8, 8, ["Top view (north up). Centre: " + o.centre + "  (+ = barycentre)", "Numbers: distance in au. Scale: " +
    { true: "true", sqrt: "square root", log: "logarithmic" }[mode] + (mode === "true" ? "" : " (squeezed; ⚙ → true)")], FG, 11);
  $("info").textContent = "Pinch or +/− to zoom, drag to move, double-tap to reset. ⚙ = centre, scale, lines.";
}

// ---- tab 2: Sun around the barycentre
let trailCache = { key: null, pts: [] };
function trail(years) {
  const key = [Math.round(julianDay(S.ms) / 15), years, S.include.join()].join("|");
  if (trailCache.key !== key) {
    const pts = [], n = Math.max(2, Math.floor(years * 2 * 365.25 / 20)), start = S.ms - years * 365.25 * 864e5;
    for (let k = 0; k <= n; k++) { const t = start + 20 * k * 864e5; pts.push([t, sunOffset(centuries(t), S.include)[0]]); }
    trailCache = { key, pts };
  }
  return trailCache.pts;
}
function drawBary() {
  octx.clearRect(0, 0, W, H);
  const b = S.bar, cx = W / 2 + b.px, cy = H / 2 + b.py, kRs = AU_KM / R_SUN_KM;
  const tr = b.years ? trail(b.years) : [], off = st.sunOff;
  const extent = Math.max(0.5, norm(off) * kRs, ...tr.map(([, o]) => norm(o) * kRs)) + 1.2;
  const s = (Math.min(W, H) / 2 - 24) / extent * b.z;
  const px = v => [cx + v[0] * kRs * s, cy - v[1] * kRs * s];
  for (let r = 1; r <= Math.floor(extent / Math.min(b.z, 1)); r++) {
    if (r * s > 20 * W) break;
    ring(cx, cy, r * s, GRID, [2, 4]); text(cx + r * s * 0.707 + 3, cy - r * s * 0.707, r + " R☉", DIM, 10);
  }
  const rim = Math.min(W, H) / 2 - 10;
  for (const p of PLANETS) {
    const v = st.bary[p], a = Math.atan2(v[1], v[0]), x = W / 2 + rim * Math.cos(a), y = H / 2 - rim * Math.sin(a);
    circle(x, y, Math.max(3, SIZES[p] - 2), COLOURS[p]);
    if (["Jupiter", "Saturn", "Uranus", "Neptune", "Earth"].includes(p)) text(x - 16 * Math.cos(a), y + 16 * Math.sin(a) + 4, p.slice(0, 3), COLOURS[p], 10, "center");
  }
  if (tr.length > 1) {
    polyline(tr.map(([, o]) => px(o)), "#8a6d1f", 1.2);
    let lastYear = null;
    for (const [t, o] of tr) {
      const y = new Date(t).getUTCFullYear();
      if (y % 5 === 0 && y !== lastYear) { lastYear = y; const [x, yy] = px(o); circle(x, yy, 2, "#c9a23a"); text(x + 4, yy - 5, String(y), "#a98a35", 10); }
    }
  }
  const [x, y] = px(off);
  ctx.beginPath(); ctx.arc(x, y, s, 0, 2 * Math.PI); ctx.fillStyle = "rgba(255,210,63,0.12)"; ctx.fill();
  ring(x, y, s, COLOURS.Sun, null, ctx, 2); circle(x, y, 3, COLOURS.Sun);
  if (b.arrows) {
    let start = ZERO;
    for (const [p, v] of Object.entries(st.contrib).sort((a, b) => norm(b[1]) - norm(a[1]))) {
      const end = add(start, v), [x0, y0] = px(start), [x1, y1] = px(end), len = Math.hypot(x1 - x0, y1 - y0);
      if (len > 1.5) {
        polyline([[x0, y0], [x1, y1]], COLOURS[p], 2.5);
        const a = Math.atan2(y1 - y0, x1 - x0);
        ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x1 - 9 * Math.cos(a - 0.4), y1 - 9 * Math.sin(a - 0.4));
        ctx.lineTo(x1 - 9 * Math.cos(a + 0.4), y1 - 9 * Math.sin(a + 0.4)); ctx.fillStyle = COLOURS[p]; ctx.fill();
        if (len > 30) text((x0 + x1) / 2 + 8, (y0 + y1) / 2, p, COLOURS[p], 12);
      }
      start = end;
    }
  }
  polyline([[cx - 9, cy], [cx + 9, cy]], "#fff", 2); polyline([[cx, cy - 9], [cx, cy + 9]], "#fff", 2);
  text(cx + 6, cy + 16, "SSB", "#fff", 11);
  const km = norm(off) * AU_KM;
  multiline(8, 8, [(km / R_SUN_KM).toFixed(3) + " R☉ = " + fmtInt(km) + " km", km < R_SUN_KM ? "barycentre INSIDE the Sun" : "barycentre OUTSIDE the Sun"], FG, 13);
  const pulls = Object.entries(st.contrib).sort((a, b) => norm(b[1]) - norm(a[1])).filter(([, v]) => norm(v) * kRs >= 0.0005)
    .map(([p, v]) => p + " " + (norm(v) * kRs).toFixed(3) + " R☉");
  $("info").textContent = describeOffset(st) + "\nPull of each planet: " + pulls.join(", ") +
    "\nYellow ring = the Sun at true size, + = barycentre, gold line = path of the Sun's centre, arrows = each planet's pull tip to tail.";
}

// ---- tab 3: timeline
let tlCache = { key: null };
function drawTimeline() {
  octx.clearRect(0, 0, W, H);
  const yrs = S.tl.years, year = new Date(S.ms).getUTCFullYear(), key = [year, yrs, S.include.join()].join("|");
  if (tlCache.key !== key) {
    const t0 = Date.UTC(Math.max(1, year - yrs), 0, 1), t1 = Date.UTC(Math.min(9998, year + yrs + 1), 0, 1), n = 600, series = [];
    for (let k = 0; k <= n; k++) {
      const t = t0 + (t1 - t0) * k / n, T = centuries(t), hel = Object.fromEntries(PLANETS.map(p => [p, helio(p, T)]));
      series.push([t, norm(sunOffset(T, S.include, hel)[0]), norm(sunOffset(T, ["Jupiter"], hel)[0]), norm(sunOffset(T, ["Jupiter", "Saturn"], hel)[0])]);
    }
    tlCache = { key, t0, t1, series };
  }
  const { t0, t1, series } = tlCache, kRs = AU_KM / R_SUN_KM;
  const ymax = Math.max(2.5, Math.max(...series.map(s => Math.max(s[1], s[2], s[3]))) * kRs * 1.08);
  const L = 44, Rr = 10, Tp = 30, B = 30;
  tlCache.geom = [L, W - Rr];
  const X = t => L + (t - t0) / (t1 - t0) * (W - L - Rr), Y = v => H - B - v / ymax * (H - B - Tp);
  for (let r = 0; r <= Math.floor(ymax); r++) { polyline([[L, Y(r)], [W - Rr, Y(r)]], GRID); text(L - 4, Y(r) + 4, r + " R☉", "#8b97b3", 10, "right"); }
  polyline([[L, Y(1)], [W - Rr, Y(1)]], "#8a6d1f", 1, [4, 3]); text(W - Rr - 4, Y(1) - 6, "Sun's surface", "#c9a23a", 10, "right");
  const span = new Date(t1).getUTCFullYear() - new Date(t0).getUTCFullYear();
  const tick = [1, 2, 5, 10, 20, 50, 100, 200, 500].find(s => span / s <= 7) || 1000;
  for (let yr = (Math.floor(new Date(t0).getUTCFullYear() / tick) + 1) * tick; yr <= new Date(t1).getUTCFullYear(); yr += tick) {
    const x = X(Date.UTC(yr, 0, 1)); polyline([[x, Tp], [x, H - B]], GRID); text(x, H - B + 14, String(yr), "#8b97b3", 10, "center");
  }
  for (const [i, col, w] of [[2, COLOURS.Jupiter, 1], [3, "#9fd37a", 1], [1, "#fff", 2]]) polyline(series.map(s => [X(s[0]), Y(s[i] * kRs)]), col, w);
  const x = X(S.ms), v = norm(st.sunOff) * kRs;
  polyline([[x, Tp], [x, H - B]], "#ff6b6b"); circle(x, Y(v), 4, "#ff6b6b"); text(x + 6, Y(v) - 8, v.toFixed(3) + " R☉", "#ff6b6b", 12);
  text(L, 16, "Sun's centre from the barycentre", FG, 12);
  $("info").textContent = "White: chosen planets. Orange: Jupiter alone (12-year wobble). Green: Jupiter + Saturn (~20-year beat).\nTap the graph to jump to that date. ⚙ = how many years.";
}
function timelineTap(x) {
  if (!tlCache.geom) return;
  const [x0, x1] = tlCache.geom, f = Math.min(1, Math.max(0, (x - x0) / (x1 - x0)));
  S.ms = tlCache.t0 + (tlCache.t1 - tlCache.t0) * f; S.live = false; redraw();
}

// ---- tab 4: table
function fillTable() {
  octx.clearRect(0, 0, W, H);
  const g = (v, f) => (v === v ? f(v) : "–");
  let h = "<table><tr><th>Body</th><th>SSB au</th><th>Sun au</th><th>Earth au</th><th>light</th><th>helio long.</th><th>RA</th><th>Dec</th><th>elong.</th><th>shift km</th><th>shift \"</th><th>pull R☉</th></tr>";
  for (const r of rows(st)) {
    h += `<tr><td style="color:${COLOURS[r.name]}">${r.name}</td><td>${r.rSsb.toFixed(6)}</td><td>${r.rSun.toFixed(6)}</td><td>${r.rEarth.toFixed(5)}</td>
      <td>${r.name === "Earth" ? "–" : r.lightMin.toFixed(1) + " min"}</td><td>${fmtLon(r.lon)}</td><td>${g(r.ra, fmtRa)}</td><td>${g(r.dec, fmtDec)}</td>
      <td>${g(r.elong, v => v.toFixed(1) + "°")}</td><td>${fmtInt(r.shiftKm)}</td><td>${g(r.shiftAng, v => v.toFixed(1))}</td><td>${g(r.pull, v => v.toFixed(4))}</td></tr>`;
  }
  h += "</table><p style='font-size:12px;color:#8b97b3;white-space:normal'>SSB / Sun / Earth au: distance from the barycentre, the Sun's centre and the Earth. light: how old the light you see is. elong.: angle from the Sun seen from Earth. shift km: distance from SSB minus distance from Sun. shift \": change of direction. pull R☉: how far this planet alone moves the Sun off the barycentre. 'Earth' = Earth-Moon barycentre. Swipe sideways for more columns.</p>";
  $("table").innerHTML = h;
  $("info").textContent = describeOffset(st);
}

// ---- tab 5: universe
let objects = {}, drawn = [], P = null, geom = null, lightSources = [], galaxyCache = null;
const pathCache = new Map();
function buildObjects(jd) {
  const obj = {}, sun = st.bary.Sun;
  const put = (name, pos, kind, colour, radius, extra = {}) => { obj[name] = Object.assign({ pos, kind, colour, radius }, extra); };
  put("Sun", sun, "star", COLOURS.Sun, RADIUS_KM.Sun);
  put("SSB", ZERO, "barycentre", "#fff", null, { parent: "Sun", note: "Solar System barycentre: the Sun and all planets circle it" });
  const moonGeo = moonGeocentric(jd), mu = 1 / (1 + MOON_EARTH_RATIO), emb = st.bary.Earth;
  for (const p of PLANETS) put(p, p === "Earth" ? sub(emb, mul(moonGeo, mu)) : st.bary[p], "planet", COLOURS[p], RADIUS_KM[p]);
  put("Moon", add(emb, mul(moonGeo, 1 - mu)), "moon", MOON_COLOUR, 1737.4, { parent: "Earth", rel: moonGeo });
  put("Earth-Moon barycentre", emb, "barycentre", "#fff", null, { parent: "Earth", short: "Earth-Moon barycentre (inside Earth)",
    note: "the Earth and the Moon both circle this point, " + fmtInt(norm(moonGeo) * mu * AU_KM) + " km from Earth's centre" });
  put("Pluto-Charon barycentre", st.bary.Pluto, "barycentre", "#fff", null, { parent: "Pluto", short: "Pluto-Charon barycentre (outside Pluto!)",
    note: "Pluto and Charon both circle this point in space, between them" });
  for (const m of U.moons) {
    const rel = U.moonRel(m, jd), base = st.bary[m.planet];
    if (m.name === "Pluto (body)") { obj.Pluto.pos = add(base, rel); continue; }
    put(m.name, add(base, rel), "moon", MOON_COLOUR, m.radius_km, { parent: m.planet, rel, src: m });
  }
  for (const b of U.small) put(b.name, add(sun, b.orbit.rel(jd)), b.kind, KIND_COLOURS[b.kind] || "#ccc", b.radius_km, { src: b });
  for (const c of U.craft) {
    const [p, note] = U.craftAt(c, jd);
    if (p) put(c.name, add(sun, p), "spacecraft", CRAFT_COLOUR, null, { src: c, note: c.note + (note ? "; " + note : "") });
  }
  put("Galactic centre (Sgr A*)", add(sun, galXyToEcl(R0_PC, 0)), "black hole", "#ff9b6a", null, { note: "4.3 million solar masses" });
  for (const [n, l, b, d] of NEIGHBOURS) put(n, add(sun, galLbdToEcl(l, b, d * 1000 * PC_AU)), "galaxy", "#c7b6ff", null);
  return obj;
}
function findPos(name) {
  if (objects[name]) return objects[name].pos;
  for (const [k, v] of Object.entries(U.starNames)) if (v[0] === name) {
    const sp = U.starPositions(year()), s = objects.Sun.pos;
    return [s[0] + sp[3 * k], s[1] + sp[3 * k + 1], s[2] + sp[3 * k + 2]];
  }
  return null;
}
const year = () => 2000 + (jdTT(S.ms) - 2451545) / 365.25;
function drawUniverse() {
  const u = S.uni, L = u.layers, labels = L.labels;
  if (!u.s) u.s = Math.min(W, H) / 70;
  const jd = jdTT(S.ms);
  objects = buildObjects(jd);
  const centre = findPos(u.centre) || objects.Sun.pos;
  const R = u.plane === "gal" ? ECL_TO_GAL : IDENTITY, s = u.s, cx = W / 2 + u.px, cy = H / 2 + u.py;
  const [r00, r01, r02] = R[0], [r10, r11, r12] = R[1], [c0, c1, c2] = centre;
  P = v => { const d0 = v[0] - c0, d1 = v[1] - c1, d2 = v[2] - c2; return [cx + s * (r00 * d0 + r01 * d1 + r02 * d2), cy - s * (r10 * d0 + r11 * d1 + r12 * d2)]; };
  geom = { s, cx, cy };
  drawn = [];
  const viewAu = Math.hypot(W, H) / 2 / s, sun = objects.Sun.pos, sunDist = norm(sub(centre, sun));
  const on = (x, y, m = 0) => x >= -m && x <= W + m && y >= -m && y <= H + m;
  // Milky Way
  if (L.galaxy && viewAu > 300 * LY_AU) {
    galaxyCache = galaxyCache || galaxyShapes();
    const big = 15000 * PC_AU * s > 150;
    for (const [kind, name, pts] of galaxyCache) {
      const xy = pts.map(p => P(add(sun, p)));
      if (kind === "arm") {
        ctx.lineCap = "round"; polyline(xy, "#3f4d7a", Math.max(2, Math.min(14, 800 * PC_AU * s))); ctx.lineCap = "butt";
        if (labels && big) { const [mx, my] = xy[xy.length >> 1]; if (on(mx, my)) text(mx, my, name, "#7d8cc0", 11, "center"); }
      } else if (kind === "disc") polyline(xy, "#2a3150", 1, [3, 5]);
      else if (kind === "sunorbit") polyline(xy, "#5a4a1f", 1, [2, 6]);
      else { ctx.lineCap = "round"; polyline(xy, "#5a5f8a", Math.max(3, Math.min(30, 1500 * PC_AU * s))); ctx.lineCap = "butt"; }
    }
  }
  // stars
  let starHits = [];
  if (L.stars && U.starCount && viewAu + sunDist > 50000) starHits = drawStars(sun, labels, R);
  // surroundings and belts
  if (L.belts) {
    for (const [r, t, dash] of [[2000, "inner Oort cloud ~2,000 au (estimated)", [2, 6]], [100000, "outer Oort cloud ~100,000 au (estimated)", [2, 6]],
      [120, "heliopause ~120 au", [4, 4]], [90, "termination shock ~90 au", [1, 5]]]) {
      const [x, y] = P(sun), rr = r * s;
      if (rr < 2 || rr > 1e9) continue;
      bigRing(x, y, rr, "#33405f", dash);
      const tx = x + rr * 0.71, ty = y - rr * 0.71;
      if (labels && on(tx, ty)) text(tx + 4, ty, t, DIM, 10);
    }
    for (const [r1, r2, t] of [[2.06, 3.27, "main asteroid belt 2.1–3.3 au"], [30, 50, "Kuiper belt 30–50 au"]]) {
      for (const r of [r1, r2]) if (r * s >= 3) {
        const pts = []; for (let k = 0; k <= 180; k++) { const a = 2 * Math.PI * k / 180; pts.push(P([sun[0] + r * Math.cos(a), sun[1] + r * Math.sin(a), sun[2]])); }
        polyline(pts, r1 < 10 ? "#3a3a30" : "#2d3654", 1, [2, 3]);
      }
      if (labels && r2 * s > 12 && r2 * s < 30 * W) { const [x, y] = P([sun[0], sun[1] - r2, sun[2]]); if (on(x, y)) text(x, y + 12, t, DIM, 10, "center"); }
    }
    if (50 * s >= 1.5 && 2 * s <= 30 * Math.max(W, H)) {
      const bp = U.beltPositions(jd), sz = s < 150 ? 1.2 : 2;
      for (let k = 0; k < U.beltN; k++) {
        const [x, y] = P([sun[0] + bp[3 * k], sun[1] + bp[3 * k + 1], sun[2] + bp[3 * k + 2]]);
        if (x >= 0 && x <= W && y >= 0 && y <= H) { ctx.fillStyle = GROUP_COLOURS[U.beltGroups[U.belt[13 * k]]] || "#777"; ctx.fillRect(x - sz / 2, y - sz / 2, sz, sz); }
      }
    }
  }
  if (L.orbits) drawUniOrbits(sun, jd);
  drawBodies(labels);
  if (u.selected && objects[u.selected]) { const [x, y] = P(objects[u.selected].pos); if (on(x, y, 20)) ring(x, y, 12, "#ff6b6b", null, ctx, 2); }
  lightSources = [["Sun", sun]].concat(starHits.slice(0, 8));
  drawScale(viewAu);
  drawLight();
  showInfo();
}
function drawStars(sun, labels, R) {
  const sp = U.starPositions(year()), [x0, y0] = P(sun), s = geom.s, st8 = U.stars, hits = [];
  const [r00, r01, r02] = R[0], [r10, r11, r12] = R[1];
  let shown = 0, named = 0;
  for (let k = 0; k < U.starCount && shown < 7000; k++) {
    const a = sp[3 * k], b = sp[3 * k + 1], c = sp[3 * k + 2];
    const x = x0 + s * (r00 * a + r01 * b + r02 * c);
    if (x < -5 || x > W + 5) continue;
    const y = y0 - s * (r10 * a + r11 * b + r12 * c);
    if (y < -5 || y > H + 5) continue;
    shown++;
    const r = Math.max(0.8, Math.min(4, 2.8 - 0.22 * st8[8 * k + 6]));
    ctx.fillStyle = starRgb(st8[8 * k + 7]);
    if (r < 1.3) ctx.fillRect(x - r, y - r, 2 * r, 2 * r); else { ctx.beginPath(); ctx.arc(x, y, r, 0, 2 * Math.PI); ctx.fill(); }
    drawn.push([x, y, "*" + k]);
    const nm = U.starNames[k];
    if (nm && nm[1]) hits.push([nm[0], [sun[0] + a, sun[1] + b, sun[2] + c]]);
    if (nm && labels && named < 60 && (nm[1] || shown < 30)) { named++; text(x + r + 3, y - r - 2, nm[0], "#9fb0d0", 11); }
  }
  return hits;
}
function drawUniOrbits(sun, jd) {
  const s = geom.s, L = S.uni.layers;
  if (0.3 * s > 1.5) for (const p of PLANETS) polyline(orbitPath(p, st.T, s < 2000 ? 180 : 2000).map(v => P(add(sun, v))), COLOURS[p], 1, [2, 2]);
  if (L.small && 0.5 * s > 1) for (const b of U.small) {
    if (!pathCache.has(b.name)) pathCache.set(b.name, b.orbit.path(360, 1500));
    polyline(pathCache.get(b.name).map(v => P(add(sun, v))), (KIND_COLOURS[b.kind] || "#888") + "40", 1);
  }
  if (L.moons) {
    for (const m of U.moons) {
      if (m.name === "Pluto (body)" || m.a_km / AU_KM * s < 8) continue;
      if (!pathCache.has("m" + m.name)) pathCache.set("m" + m.name, U.moonPath(m));
      polyline(pathCache.get("m" + m.name).map(v => P(add(st.bary[m.planet], v))), "#3d4352");
    }
    if (384400 / AU_KM * s >= 8) {
      const pts = [], jd0 = julianDay(S.ms);
      for (let k = 0; k <= 100; k++) pts.push(P(add(st.bary.Earth, moonGeocentric(jd0 - 14 + 28 * k / 100))));
      polyline(pts, "#3d4352");
    }
  }
  if (L.craft) for (const c of U.craft) {
    const o = objects[c.name];
    if (!o || (S.uni.selected !== c.name && norm(sub(o.pos, sun)) < 5.5)) continue;
    const pts = U.craftPath(c, jd);
    if (pts.length > 2) polyline(pts.map(v => P(add(sun, v))), "#2f6b38");
  }
}
function drawBodies(labels) {
  const s = geom.s, L = S.uni.layers, [sx0, sy0] = P(objects.Sun.pos);
  for (const [name, o] of Object.entries(objects)) {
    const k = o.kind;
    if ((k === "moon" && !L.moons) || (KIND_COLOURS[k] && !L.small) || (k === "spacecraft" && !L.craft) ||
      ((k === "galaxy" || k === "black hole") && !L.galaxy)) continue;
    const [x, y] = P(o.pos), fromSun = Math.hypot(x - sx0, y - sy0);
    if (!["star", "moon", "galaxy", "black hole", "barycentre"].includes(k) && fromSun < 2 && name !== S.uni.centre) continue;
    const trueR = o.radius ? o.radius / AU_KM * s : 0;
    if (!(x >= -trueR - 20 && x <= W + trueR + 20 && y >= -trueR - 20 && y <= H + trueR + 20)) continue;
    if (k === "moon" && norm(o.rel) * s < 3 && trueR < 1) continue;
    if (k === "barycentre") {
      const host = objects[o.parent];
      if (host && host.radius / AU_KM * s > 6) {
        polyline([[x - 7, y], [x + 7, y]], "#fff"); polyline([[x, y - 7], [x, y + 7]], "#fff");
        if (labels) text(x + 5, y + 14, o.short || "SSB", "#fff", 10);
        drawn.push([x, y, name]);
      }
      continue;
    }
    let dot = { star: 7, planet: 4, moon: 2, spacecraft: 2, galaxy: 3, "black hole": 3 }[k] || 2;
    if (name === "Jupiter" || name === "Saturn") dot = 5;
    const r = Math.min(Math.max(dot, trueR), 30 * W);
    if (k === "spacecraft") {
      ctx.beginPath(); ctx.moveTo(x, y - 4); ctx.lineTo(x + 4, y); ctx.lineTo(x, y + 4); ctx.lineTo(x - 4, y); ctx.fillStyle = o.colour; ctx.fill();
    } else {
      circle(x, y, r, o.colour);
      if (k === "comet" || k === "interstellar") {
        const sv = sub(o.pos, objects.Sun.pos), d = norm(sv);
        if (d > 0 && d < 6) {
          const [tx, ty] = P(add(o.pos, mul(sv, 0.12 / d))), ln = Math.hypot(tx - x, ty - y);
          if (ln > 0) { const f = Math.min(30, 60 / d) / ln; polyline([[x, y], [x + (tx - x) * f, y + (ty - y) * f]], o.colour + "90", 2); }
        }
      }
    }
    if (name === "Saturn" && trueR > 1.5) {
      const [u1, u2] = poleVectors(...SATURN_POLE);
      for (const rk of SATURN_RINGS_KM) {
        const rr = rk / AU_KM, pts = [];
        for (let i = 0; i <= 96; i++) { const a = 2 * Math.PI * i / 96; pts.push(P(add(o.pos, add(mul(u1, rr * Math.cos(a)), mul(u2, rr * Math.sin(a)))))); }
        polyline(pts, "#bfae72");
      }
    }
    drawn.push([x, y, name]);
    if (labels) {
      const nearSun = fromSun < 18 && !["star", "galaxy", "black hole"].includes(k);
      const show = !nearSun && (["planet", "star", "spacecraft", "galaxy", "black hole"].includes(k) ||
        (k === "moon" && norm(o.rel) * s > 16) || (k !== "moon" && s > 80));
      if (show) text(x + r * 0.71 + 4, y - r * 0.71 - 2, name, o.colour, ["planet", "star"].includes(k) ? 12 : 11);
    }
  }
}
function pick(x, y) {
  let best = null, bd = 24;
  for (const [ox, oy, n] of drawn) { const d = Math.hypot(ox - x, oy - y); if (d < bd) { best = n; bd = d; } }
  return best;
}
function drawScale(viewAu) {
  const s = geom.s, target = 110 / s;
  let unit, k;
  if (target * AU_KM < 2e6) { unit = "km"; k = AU_KM; } else if (target < 30000) { unit = "au"; k = 1; } else { unit = "light-years"; k = 1 / LY_AU; }
  const v = target * k, e = 10 ** Math.floor(Math.log10(v)), nice = Math.max(...[1, 2, 5].map(m => m * e).filter(x => x <= v)), px = nice / k * s;
  const x0 = 12, y0 = H - 14;
  polyline([[x0, y0], [x0 + px, y0]], FG, 2); polyline([[x0, y0 - 4], [x0, y0 + 4]], FG); polyline([[x0 + px, y0 - 4], [x0 + px, y0 + 4]], FG);
  text(x0 + px + 6, y0 + 4, nice.toLocaleString("en") + " " + unit, FG, 12);
  text(x0, y0 - 12, "screen width " + fmtDist(W / s), DIM, 10);
  multiline(8, 8, ["True proportions · " + (S.uni.plane === "gal" ? "Milky Way plane" : "Solar System plane"), "centre: " + S.uni.centre], FG, 11);
}
// light: drawn on the overlay canvas, animated in real time while Live
function lightStep() {
  const want = 70 / geom.s / C_AU_S;
  return NICE_SECONDS.find(v => v >= want) || NICE_SECONDS[NICE_SECONDS.length - 1];
}
function drawLight() {
  octx.clearRect(0, 0, W, H);
  if (S.tab !== "uni" || !S.uni.layers.light || !geom || !P) return;
  const tSec = (S.live && !S.playing ? Date.now() : S.ms) / 1000, dt = lightStep(), cPx = C_AU_S * geom.s, phase = tSec % dt;
  for (const [name, pos] of lightSources) {
    const isSun = name === "Sun", [x, y] = P(pos);
    const far = Math.max(...[[0, 0], [W, 0], [0, H], [W, H]].map(([a, b]) => Math.hypot(x - a, y - b)));
    const near = (x >= 0 && x <= W && y >= 0 && y <= H) ? 0 : Math.hypot(Math.max(-x, 0, x - W), Math.max(-y, 0, y - H));
    const k0 = Math.max(0, Math.floor((near / cPx - phase) / dt));
    let k1 = Math.floor((far / cPx - phase) / dt) + 1;
    if (k1 - k0 > 400) k1 = k0 + 400;
    for (let k = k0; k <= k1; k++) {
      const r = (phase + k * dt) * cPx;
      if (r < 1) continue;
      bigRing(x, y, r, isSun ? LIGHT_COLOUR : "#6e6440", isSun ? [1, 6] : [1, 9], octx);
      if (!isSun) continue;
      octx.fillStyle = LIGHT_COLOUR;
      for (let j = 0; j < 16; j++) {
        const a = 2 * Math.PI * j / 16, px = x + r * Math.cos(a), py = y + r * Math.sin(a);
        if (px >= 0 && px <= W && py >= 0 && py <= H) { octx.beginPath(); octx.arc(px, py, 1.8, 0, 2 * Math.PI); octx.fill(); }
      }
    }
  }
  let t = "light: ring every " + fmtSeconds(dt) + " · screen crossed in " + fmtSeconds(Math.hypot(W, H) / cPx);
  if (!S.live) t += " · frozen (Live off)"; else if (dt < 0.12) t += " · too fast: strobes";
  text(8, H - 50, t, LIGHT_COLOUR, 10.5, "left", "alphabetic", octx);
}
(function animate() {
  if (S.tab === "uni" && S.uni.layers.light && S.live && !S.playing) drawLight();
  requestAnimationFrame(animate);
})();
function showInfo() {
  const name = S.uni.selected, info = $("info");
  if (!name) { info.textContent = "Pinch to zoom, drag to move. Tap an object for facts, double-tap to centre on it.\n⚙ → Go to: jump from Phobos to the Local Group, and choose layers."; return; }
  const sun = objects.Sun.pos, earth = objects.Earth.pos;
  if (name.startsWith("*")) {
    const k = +name.slice(1), i = U.starInfo(k), sp = U.starPositions(year()), d = Math.hypot(sp[3 * k], sp[3 * k + 1], sp[3 * k + 2]);
    info.textContent = i.name + " — star, type " + (i.spect || "?") + ", absolute magnitude " + i.absmag.toFixed(1) + ". Distance " + fmtDist(d) +
      ".\nThe light we see from it now left it " + lightTime(d) + " ago.";
    return;
  }
  const o = objects[name];
  if (!o) { info.textContent = name; return; }
  const ds = norm(sub(o.pos, sun)), de = norm(sub(o.pos, earth)), bits = [name + " (" + o.kind + ")"];
  if (o.radius) bits.push("radius " + (+o.radius.toPrecision(5)).toLocaleString("en") + " km");
  if (name !== "Sun") bits.push("from the Sun " + fmtDist(ds));
  if (name !== "Earth") bits.push("from Earth " + fmtDist(de) + " (light " + lightTime(de) + ")");
  if (o.kind === "moon" && o.parent !== "Earth") bits.push("from " + o.parent + " " + fmtDist(norm(o.rel)));
  let line2 = o.note || "";
  const src = o.src;
  if (KIND_COLOURS[o.kind] && src) {
    if (src.e < 1) { const a = src.q / (1 - src.e); line2 = "orbit " + src.q.toFixed(3) + "–" + (a * (1 + src.e)).toFixed(1) + " au, one lap " + fmtSeconds(Math.pow(a, 1.5) * 365.25636 * 86400) + ", e=" + src.e.toFixed(3); }
    else line2 = "open (hyperbolic) orbit, e=" + src.e.toFixed(3) + ": passing through, never returns";
    line2 += "  [" + src.full + "]";
  } else if (o.kind === "moon" && src) line2 = "orbit " + fmtInt(src.a_km) + " km, one lap " + fmtSeconds(360 / src.n * 86400);
  info.textContent = bits.join(" · ") + (line2 ? "\n" + line2 : "");
}

// ------------------------------------------------------------ start: fetch the raw data files
async function loadData() {
  const get = async (f, bin) => { const r = await fetch("data/" + f); if (!r.ok) throw new Error(f + " " + r.status); return bin ? r.arrayBuffer() : r.json(); };
  const [small, moons, craft, belts, belt, stars, names] = await Promise.all([get("smallbodies.json"), get("moons.json"),
    get("craft.json"), get("belts.json"), get("belts.bin", 1), get("stars.bin", 1), get("stars.json")]);
  await Promise.all(craft.craft.map(async c => { c.buf = await get(c.file, 1); }));
  return { small: small.bodies, moons: moons.moons, craft: craft.craft, beltGroups: belts.groups.map(g => g.name),
    belt, stars, starNames: names.names };
}
window.addEventListener("resize", resize);
new ResizeObserver(() => { const r = $("stage").getBoundingClientRect(); if (r.width !== W || r.height !== H) resize(); }).observe($("stage"));
loadData().then(D => {
  U = new Universe(D);
  showTab(); resize();
  $("loading").style.display = "none";
}).catch(e => { $("loading").textContent = "Could not load data: " + e.message; });
