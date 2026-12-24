// astro.js - solarbary physics, ported 1:1 from solarbary.py and universe.py.
// All positions: au, J2000 ecliptic, measured from the Solar System barycentre.
"use strict";
const AU_KM = 149597870.7, R_SUN_KM = 695700.0, C_KM_S = 299792.458;
const C_AU_S = C_KM_S / AU_KM, PC_AU = 206264.806247, LY_AU = 63241.077;
const K_GAUSS = 0.01720209895, DELTA_T_S = 69.2, MOON_EARTH_RATIO = 81.30057;
const OBL = 23.43928 * Math.PI / 180, DEG = Math.PI / 180;
const J2000_MS = Date.UTC(2000, 0, 1, 12, 0, 0);

// name: [a, e, I, L, long.peri, long.node], rates per century (JPL Standish table 1)
const ELEMENTS = {
  Mercury: [[0.38709927, 0.20563593, 7.00497902, 252.25032350, 77.45779628, 48.33076593],
            [0.00000037, 0.00001906, -0.00594749, 149472.67411175, 0.16047689, -0.12534081]],
  Venus:   [[0.72333566, 0.00677672, 3.39467605, 181.97909950, 131.60246718, 76.67984255],
            [0.00000390, -0.00004107, -0.00078890, 58517.81538729, 0.00268329, -0.27769418]],
  Earth:   [[1.00000261, 0.01671123, -0.00001531, 100.46457166, 102.93768193, 0.0],
            [0.00000562, -0.00004392, -0.01294668, 35999.37244981, 0.32327364, 0.0]],
  Mars:    [[1.52371034, 0.09339410, 1.84969142, -4.55343205, -23.94362959, 49.55953891],
            [0.00001847, 0.00007882, -0.00813131, 19140.30268499, 0.44441088, -0.29257343]],
  Jupiter: [[5.20288700, 0.04838624, 1.30439695, 34.39644051, 14.72847983, 100.47390909],
            [-0.00011607, -0.00013253, -0.00183714, 3034.74612775, 0.21252668, 0.20469106]],
  Saturn:  [[9.53667594, 0.05386179, 2.48599187, 49.95424423, 92.59887831, 113.66242448],
            [-0.00125060, -0.00050991, 0.00193609, 1222.49362201, -0.41897216, -0.28867794]],
  Uranus:  [[19.18916464, 0.04725744, 0.77263783, 313.23810451, 170.95427630, 74.01692503],
            [-0.00196176, -0.00004397, -0.00242939, 428.48202785, 0.40805281, 0.04240589]],
  Neptune: [[30.06992276, 0.00859048, 1.77004347, -55.12002969, 44.96476227, 131.78422574],
            [0.00026291, 0.00005105, 0.00035372, 218.45945325, -0.32241464, -0.00508664]],
  Pluto:   [[39.48211675, 0.24882730, 17.14001206, 238.92903833, 224.06891629, 110.30393684],
            [-0.00031596, 0.00005170, 0.00004818, 145.20780515, -0.04062942, -0.01183482]],
};
const MASS_RATIO = { Mercury: 6023657.33, Venus: 408523.72, Earth: 328900.56, Mars: 3098703.59,
  Jupiter: 1047.348644, Saturn: 3497.9018, Uranus: 22902.98, Neptune: 19412.26, Pluto: 136566000.0 };
const PLANETS = Object.keys(ELEMENTS);
const COLOURS = { Sun: "#ffd23f", Mercury: "#a8a8a8", Venus: "#e8c27a", Earth: "#4f8fe8",
  Mars: "#d9573b", Jupiter: "#d9a066", Saturn: "#e6d48f", Uranus: "#82dcdc",
  Neptune: "#5a78f0", Pluto: "#b59f8c", SSB: "#ffffff" };
const RADIUS_KM = { Sun: 695700, Mercury: 2439.7, Venus: 6051.8, Earth: 6371, Mars: 3389.5,
  Jupiter: 69911, Saturn: 58232, Uranus: 25362, Neptune: 24622, Pluto: 1188.3, Moon: 1737.4 };
const SIZES = { Sun: 9, Mercury: 3, Venus: 4, Earth: 4, Mars: 3, Jupiter: 8, Saturn: 7,
  Uranus: 5, Neptune: 5, Pluto: 2 };

const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const mul = (a, k) => [a[0] * k, a[1] * k, a[2] * k];
const norm = a => Math.hypot(a[0], a[1], a[2]);
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const ZERO = [0, 0, 0];
function angleBetween(a, b) {
  const na = norm(a), nb = norm(b);
  if (!na || !nb) return 0;
  return Math.acos(Math.max(-1, Math.min(1, dot(a, b) / (na * nb)))) / DEG;
}

// ---- time (ms since 1970, UTC)
const julianDay = ms => 2451545.0 + (ms - J2000_MS) / 86400000;
const jdTT = ms => julianDay(ms) + DELTA_T_S / 86400;
const centuries = ms => (jdTT(ms) - 2451545.0) / 36525.0;

// ---- planets
function elementsAt(name, T) {
  const [base, rate] = ELEMENTS[name];
  const v = base.map((b, i) => b + rate[i] * T);
  return v;   // a, e, I(deg), L, varpi, node
}
function keplerE(M, e) {
  M = M % (2 * Math.PI);
  if (M > Math.PI) M -= 2 * Math.PI; else if (M < -Math.PI) M += 2 * Math.PI;
  let E;
  if (e > 0.8 && Math.abs(M) < 0.5) E = Math.sign(M) * Math.cbrt(Math.abs(6 * M));
  else E = e < 0.8 ? M + e * Math.sin(M) : Math.sign(M || 1) * Math.PI * 0.9 + M * 0.1;
  for (let k = 0; k < 60; k++) {
    const d = (E - e * Math.sin(E) - M) / (1 - e * Math.cos(E));
    E -= d;
    if (Math.abs(d) < 1e-12) break;
  }
  return E;
}
function keplerH(M, e) {
  let H = Math.abs(M) < 6 * e ? Math.asinh(M / e) : Math.sign(M) * Math.log(2 * Math.abs(M) / e + 1.8);
  for (let k = 0; k < 80; k++) {
    const d = (e * Math.sinh(H) - H - M) / (e * Math.cosh(H) - 1);
    H -= d;
    if (Math.abs(d) < 1e-12) break;
  }
  return H;
}
function pq(i, om, w) {   // degrees -> perihelion direction P and Q, ecliptic
  i *= DEG; om *= DEG; w *= DEG;
  const cw = Math.cos(w), sw = Math.sin(w), co = Math.cos(om), so = Math.sin(om), ci = Math.cos(i), si = Math.sin(i);
  return [[cw * co - sw * so * ci, cw * so + sw * co * ci, sw * si],
          [-sw * co - cw * so * ci, -sw * so + cw * co * ci, cw * si]];
}
function helio(name, T) {
  const [a, e, I, L, varpi, node] = elementsAt(name, T);
  const M = (((L - varpi + 180) % 360 + 360) % 360 - 180) * DEG;
  const E = keplerE(M, e);
  const [P, Q] = pq(I, node, varpi - node);
  const x = a * (Math.cos(E) - e), y = a * Math.sqrt(1 - e * e) * Math.sin(E);
  return [x * P[0] + y * Q[0], x * P[1] + y * Q[1], x * P[2] + y * Q[2]];
}
function orbitPath(name, T, n = 120) {
  const [a, e, I, , varpi, node] = elementsAt(name, T);
  const [P, Q] = pq(I, node, varpi - node), b = a * Math.sqrt(1 - e * e), out = [];
  for (let k = 0; k <= n; k++) {
    const E = 2 * Math.PI * k / n, x = a * (Math.cos(E) - e), y = b * Math.sin(E);
    out.push([x * P[0] + y * Q[0], x * P[1] + y * Q[1], x * P[2] + y * Q[2]]);
  }
  return out;
}
function sunOffset(T, include = PLANETS, hel = null) {
  hel = hel || Object.fromEntries(include.map(p => [p, helio(p, T)]));
  const mTot = 1 + include.reduce((s, p) => s + 1 / MASS_RATIO[p], 0);
  const contrib = {};
  let off = ZERO;
  for (const p of include) { contrib[p] = mul(hel[p], -1 / MASS_RATIO[p] / mTot); off = add(off, contrib[p]); }
  return [off, contrib];
}
function state(ms, include = PLANETS) {
  const T = centuries(ms);
  const hel = Object.fromEntries(PLANETS.map(p => [p, helio(p, T)]));
  const [off, contrib] = sunOffset(T, include, hel);
  const ssbH = mul(off, -1);
  const bary = Object.fromEntries(PLANETS.map(p => [p, sub(hel[p], ssbH)]));
  bary.Sun = off;
  const helAll = Object.assign({}, hel, { Sun: ZERO });
  const geo = Object.fromEntries(Object.entries(helAll).map(([k, v]) => [k, sub(v, hel.Earth)]));
  return { ms, T, hel: helAll, bary, geo, sunOff: off, contrib, include: include.slice() };
}
function eclLonLat(v) {
  return [((Math.atan2(v[1], v[0]) / DEG) % 360 + 360) % 360, Math.atan2(v[2], Math.hypot(v[0], v[1])) / DEG];
}
function raDec(v) {
  const x = v[0], y = v[1] * Math.cos(OBL) - v[2] * Math.sin(OBL), z = v[1] * Math.sin(OBL) + v[2] * Math.cos(OBL);
  return [((Math.atan2(y, x) / DEG) % 360 + 360) % 360, Math.atan2(z, Math.hypot(x, y)) / DEG];
}
const SIGNS = ["Ari", "Tau", "Gem", "Cnc", "Leo", "Vir", "Lib", "Sco", "Sgr", "Cap", "Aqr", "Psc"];
const fmtLon = d => d.toFixed(1) + "° " + SIGNS[Math.floor(d / 30) % 12];
function fmtRa(d) { const h = d / 15, hh = Math.floor(h); return String(hh).padStart(2, "0") + "h" + ((h - hh) * 60).toFixed(1).padStart(4, "0") + "m"; }
function fmtDec(d) { const a = Math.abs(d); return (d < 0 ? "-" : "+") + String(Math.floor(a)).padStart(2, "0") + "°" + String(Math.floor((a % 1) * 60)).padStart(2, "0") + "'"; }
function rows(st) {
  return ["Sun"].concat(PLANETS).map(name => {
    const b = st.bary[name], h = st.hel[name], g = st.geo[name];
    const rB = norm(b), rH = norm(h), rG = norm(g);
    const [lon, lat] = name !== "Sun" ? eclLonLat(h) : eclLonLat(b);
    const [ra, dec] = name !== "Earth" ? raDec(g) : [NaN, NaN];
    const row = { name, rSsb: rB, rSun: rH, rEarth: rG, lightMin: rG * AU_KM / C_KM_S / 60, lon, lat, ra, dec,
      elong: (name !== "Sun" && name !== "Earth") ? angleBetween(g, st.geo.Sun) : NaN };
    if (name === "Sun") { row.shiftKm = rB * AU_KM; row.shiftAng = NaN; row.pull = NaN; }
    else {
      row.shiftKm = (rB - rH) * AU_KM; row.shiftAng = angleBetween(b, h) * 3600;
      const c = st.contrib[name]; row.pull = c ? norm(c) * AU_KM / R_SUN_KM : 0;
    }
    return row;
  });
}
function describeOffset(st) {
  const km = norm(st.sunOff) * AU_KM, [lon] = eclLonLat(st.sunOff);
  const where = km < R_SUN_KM ? "INSIDE the Sun, " + Math.round(R_SUN_KM - km).toLocaleString("en") + " km below its surface"
    : "OUTSIDE the Sun, " + Math.round(km - R_SUN_KM).toLocaleString("en") + " km above its surface";
  return "Sun centre is " + Math.round(km).toLocaleString("en") + " km = " + (km / R_SUN_KM).toFixed(3) +
    " solar radii from the barycentre (toward ecl. long. " + lon.toFixed(1) + "°). The barycentre is " + where + ".";
}

// ---- frames
const EQ_TO_GAL = [[-0.0548755604, -0.8734370902, -0.4838350155],
  [0.4941094279, -0.4448296300, 0.7469822445], [-0.8676661490, -0.1980763734, 0.4559837762]];
const matmul = (m, v) => [m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
  m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2], m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2]];
const OBL_J = 23.439291111 * DEG;
const eclToEq = v => [v[0], v[1] * Math.cos(OBL_J) - v[2] * Math.sin(OBL_J), v[1] * Math.sin(OBL_J) + v[2] * Math.cos(OBL_J)];
const ECL_TO_GAL = (() => {
  const cols = [[1, 0, 0], [0, 1, 0], [0, 0, 1]].map(e => matmul(EQ_TO_GAL, eclToEq(e)));
  return [0, 1, 2].map(i => [0, 1, 2].map(j => cols[j][i]));
})();
const GAL_TO_ECL = [0, 1, 2].map(i => [0, 1, 2].map(j => ECL_TO_GAL[j][i]));
const IDENTITY = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
function galLbdToEcl(l, b, d) {
  l *= DEG; b *= DEG;
  return matmul(GAL_TO_ECL, [d * Math.cos(b) * Math.cos(l), d * Math.cos(b) * Math.sin(l), d * Math.sin(b)]);
}
function poleVectors(raDeg, decDeg) {
  const ra = raDeg * DEG, dec = decDeg * DEG;
  const pe = [Math.cos(dec) * Math.cos(ra), Math.cos(dec) * Math.sin(ra), Math.sin(dec)];
  const c = Math.cos(OBL_J), s = Math.sin(OBL_J);
  const p = [pe[0], pe[1] * c + pe[2] * s, -pe[1] * s + pe[2] * c];
  let u = cross(p, Math.abs(p[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0]);
  u = mul(u, 1 / norm(u));
  return [u, cross(p, u)];
}

// ---- two-body orbits (comets, asteroids)
class Conic {
  constructor(q, e, i, om, w, tp) {
    if (Math.abs(e - 1) < 1e-7) e = 1 - 1e-7;
    this.q = q; this.e = e; this.tp = tp;
    [this.P, this.Q] = pq(i, om, w);
    this.a = q / Math.abs(1 - e);
    this.n = K_GAUSS / Math.pow(this.a, 1.5);
  }
  rel(jd) {
    const e = this.e, a = this.a, M = this.n * (jd - this.tp);
    let x, y;
    if (e < 1) { const E = keplerE(M, e); x = a * (Math.cos(E) - e); y = a * Math.sqrt(1 - e * e) * Math.sin(E); }
    else { const H = keplerH(M, e); x = a * (e - Math.cosh(H)); y = a * Math.sqrt(e * e - 1) * Math.sinh(H); }
    const P = this.P, Q = this.Q;
    return [x * P[0] + y * Q[0], x * P[1] + y * Q[1], x * P[2] + y * Q[2]];
  }
  path(n = 360, rmax = 1500) {
    const e = this.e, a = this.a, P = this.P, Q = this.Q, pts = [];
    if (e < 1 && a * (1 + e) <= rmax) {
      for (let k = 0; k <= n; k++) { const E = 2 * Math.PI * k / n; pts.push([a * (Math.cos(E) - e), a * Math.sqrt(1 - e * e) * Math.sin(E)]); }
    } else if (e < 1) {
      const Em = Math.acos(Math.max(-1, Math.min(1, (1 - rmax / a) / e)));
      for (let k = 0; k <= n; k++) { const E = -Em + 2 * Em * k / n; pts.push([a * (Math.cos(E) - e), a * Math.sqrt(1 - e * e) * Math.sin(E)]); }
    } else {
      const Hm = Math.acosh(Math.min(1e6, (rmax / a + 1) / e));
      for (let k = 0; k <= n; k++) { const H = -Hm + 2 * Hm * k / n; pts.push([a * (e - Math.cosh(H)), a * Math.sqrt(e * e - 1) * Math.sinh(H)]); }
    }
    return pts.map(([x, y]) => [x * P[0] + y * Q[0], x * P[1] + y * Q[1], x * P[2] + y * Q[2]]);
  }
}

// ---- the Moon (Meeus ch. 47 main terms), Earth -> Moon, au, J2000 ecliptic
function moonGeocentric(jd) {
  const T = (jd - 2451545.0) / 36525.0, s = x => Math.sin(x * DEG), c = x => Math.cos(x * DEG);
  const L = 218.3164477 + 481267.88123421 * T, D = 297.8501921 + 445267.1114034 * T,
    M = 357.5291092 + 35999.0502909 * T, Mp = 134.9633964 + 477198.8675055 * T,
    F = 93.2720950 + 483202.0175233 * T, E = 1 - 0.002516 * T;
  let lon = L + 6.288774 * s(Mp) + 1.274027 * s(2 * D - Mp) + 0.658314 * s(2 * D) + 0.213618 * s(2 * Mp)
    - 0.185116 * E * s(M) - 0.114332 * s(2 * F) + 0.058793 * s(2 * D - 2 * Mp) + 0.057066 * E * s(2 * D - M - Mp)
    + 0.053322 * s(2 * D + Mp) + 0.045758 * E * s(2 * D - M) - 0.040923 * E * s(M - Mp) - 0.034720 * s(D)
    - 0.030383 * E * s(M + Mp) + 0.015327 * s(2 * D - 2 * F) - 0.012528 * s(Mp + 2 * F) + 0.010980 * s(Mp - 2 * F)
    + 0.010675 * s(4 * D - Mp) + 0.010034 * s(3 * Mp) + 0.008548 * s(4 * D - 2 * Mp);
  const lat = 5.128122 * s(F) + 0.280602 * s(Mp + F) + 0.277693 * s(Mp - F) + 0.173237 * s(2 * D - F)
    + 0.055413 * s(2 * D - Mp + F) + 0.046271 * s(2 * D - Mp - F) + 0.032573 * s(2 * D + F)
    + 0.017198 * s(2 * Mp + F) + 0.009266 * s(2 * D + Mp - F) + 0.008822 * s(2 * Mp - F);
  const km = 385000.56 - 20905.355 * c(Mp) - 3699.111 * c(2 * D - Mp) - 2955.968 * c(2 * D) - 569.925 * c(2 * Mp)
    + 48.888 * E * c(M) - 3.149 * c(2 * F) + 246.158 * c(2 * D - 2 * Mp) - 152.138 * E * c(2 * D - M - Mp)
    - 170.733 * c(2 * D + Mp) - 204.586 * E * c(2 * D - M) - 129.620 * E * c(M - Mp) + 108.743 * c(D)
    + 104.755 * E * c(M + Mp) + 10.321 * c(2 * D - 2 * F) + 79.661 * c(Mp - 2 * F);
  lon -= 1.396971 * T + 0.0003086 * T * T;
  const d = km / AU_KM, lo = lon * DEG, la = lat * DEG;
  return [d * Math.cos(la) * Math.cos(lo), d * Math.cos(la) * Math.sin(lo), d * Math.sin(la)];
}

// ---- data: D = { small, moons, craft (each with .buf ArrayBuffer), beltGroups, belt, stars (ArrayBuffer), starNames }
class Universe {
  constructor(D) {
    this.small = (D.small || []).map(b => Object.assign(b, { orbit: new Conic(b.q, b.e, b.i, b.om, b.w, b.tp) }));
    this.moons = (D.moons || []).map(m => { const [P, Q] = pq(m.i, m.om, m.w); return Object.assign(m, { P, Q }); });
    this.craft = (D.craft || []).filter(c => c.buf).map(c => {
      const a = new Float64Array(c.buf), jd = new Float64Array(a.length / 4);
      for (let k = 0; k < jd.length; k++) jd[k] = a[4 * k];
      delete c.buf;
      return Object.assign(c, { a, jd });
    });
    this.beltGroups = D.beltGroups || [];
    this.prepBelt(D.belt ? new Float64Array(D.belt) : new Float64Array(0));
    this.stars = D.stars ? new Float32Array(D.stars) : new Float32Array(0);
    this.starCount = this.stars.length / 8;
    this.starNames = D.starNames || {};
    this.starCache = [null, null];
  }
  prepBelt(raw) {
    const n = raw.length / 8, b = new Float64Array(n * 13);
    for (let k = 0; k < n; k++) {
      const g = raw[8 * k], a = raw[8 * k + 1], e = raw[8 * k + 2];
      const [P, Q] = pq(raw[8 * k + 3], raw[8 * k + 4], raw[8 * k + 5]);
      const bb = a * Math.sqrt(1 - e * e), o = 13 * k;
      b[o] = g; b[o + 1] = e; b[o + 2] = K_GAUSS / Math.pow(a, 1.5); b[o + 3] = raw[8 * k + 6] * DEG; b[o + 4] = raw[8 * k + 7];
      b[o + 5] = P[0] * a; b[o + 6] = P[1] * a; b[o + 7] = P[2] * a; b[o + 8] = Q[0] * bb; b[o + 9] = Q[1] * bb; b[o + 10] = Q[2] * bb;
    }
    this.belt = b; this.beltN = n; this.beltPos = new Float64Array(n * 3); this.beltJd = null;
  }
  beltPositions(jd) {   // heliocentric au into this.beltPos
    if (this.beltJd === jd) return this.beltPos;
    const b = this.belt, out = this.beltPos, TWO = 2 * Math.PI;
    for (let k = 0; k < this.beltN; k++) {
      const o = 13 * k, e = b[o + 1];
      let M = (b[o + 3] + b[o + 2] * (jd - b[o + 4])) % TWO;
      let E = M + e * Math.sin(M) * (1 + e * Math.cos(M));
      for (let i = 0; i < 4; i++) E -= (E - e * Math.sin(E) - M) / (1 - e * Math.cos(E));
      const x = Math.cos(E) - e, y = Math.sin(E);
      out[3 * k] = x * b[o + 5] + y * b[o + 8]; out[3 * k + 1] = x * b[o + 6] + y * b[o + 9]; out[3 * k + 2] = x * b[o + 7] + y * b[o + 10];
    }
    this.beltJd = jd;
    return out;
  }
  craftAt(c, jd) {
    const jds = c.jd, a = c.a, n = jds.length;
    if (jd < jds[0]) return [null, "not launched yet"];
    if (jd > jds[n - 1]) {
      if (["Voyager 1", "Voyager 2", "Pioneer 10", "Pioneer 11", "New Horizons"].includes(c.name)) {
        const k = n - 1, dtd = jd - jds[k], out = [];
        for (let j = 0; j < 3; j++) out.push(a[4 * k + j + 1] + (a[4 * k + j + 1] - a[4 * (k - 1) + j + 1]) / (jds[k] - jds[k - 1]) * dtd);
        return [out, "straight-line estimate after " + Math.round(2000 + (jds[k] - 2451545) / 365.25)];
      }
      return [null, "no trajectory after its table"];
    }
    let lo = 0, hi = n - 1;
    while (hi - lo > 1) { const m = (lo + hi) >> 1; if (jds[m] <= jd) lo = m; else hi = m; }
    const k = Math.max(1, Math.min(n - 3, lo)), xs = [jds[k - 1], jds[k], jds[k + 1], jds[k + 2]], out = [];
    for (let j = 0; j < 3; j++) {
      let s = 0;
      for (let m = 0; m < 4; m++) {
        let term = a[4 * (k - 1 + m) + j + 1];
        for (let o = 0; o < 4; o++) if (o !== m) term *= (jd - xs[o]) / (xs[m] - xs[o]);
        s += term;
      }
      out.push(s);
    }
    return [out, ""];
  }
  craftPath(c, jd, maxPts = 700) {
    const jds = c.jd, a = c.a;
    let last = 0;
    while (last < jds.length && jds[last] <= jd) last++;
    const step = Math.max(1, Math.floor(last / maxPts)), out = [];
    for (let k = 0; k < last; k += step) out.push([a[4 * k + 1], a[4 * k + 2], a[4 * k + 3]]);
    return out;
  }
  moonRel(m, jd) {
    const M = (m.M + m.n * (jd - m.epoch_jd)) * DEG, e = m.e, a = m.a_km / AU_KM, E = keplerE(M, e);
    const x = a * (Math.cos(E) - e), y = a * Math.sqrt(1 - e * e) * Math.sin(E), P = m.P, Q = m.Q;
    return [x * P[0] + y * Q[0], x * P[1] + y * Q[1], x * P[2] + y * Q[2]];
  }
  moonPath(m, n = 90) {
    const e = m.e, a = m.a_km / AU_KM, P = m.P, Q = m.Q, out = [];
    for (let k = 0; k <= n; k++) {
      const E = 2 * Math.PI * k / n, x = a * (Math.cos(E) - e), y = a * Math.sqrt(1 - e * e) * Math.sin(E);
      out.push([x * P[0] + y * Q[0], x * P[1] + y * Q[1], x * P[2] + y * Q[2]]);
    }
    return out;
  }
  starPositions(year) {   // Float64Array x,y,z au, heliocentric
    const key = Math.round(year * 10) / 10;
    if (this.starCache[0] === key) return this.starCache[1];
    const s = this.stars, n = this.starCount, out = new Float64Array(3 * n), dy = key - 2000;
    for (let k = 0; k < n; k++) {
      const b = 8 * k;
      out[3 * k] = (s[b] + s[b + 3] * dy) * PC_AU; out[3 * k + 1] = (s[b + 1] + s[b + 4] * dy) * PC_AU;
      out[3 * k + 2] = (s[b + 2] + s[b + 5] * dy) * PC_AU;
    }
    this.starCache = [key, out];
    return out;
  }
  starInfo(k) {
    const n = this.starNames[k] || ["star #" + k, 0, ""];
    return { name: n[0], proper: n[1], spect: n[2], absmag: this.stars[8 * k + 6], ci: this.stars[8 * k + 7] };
  }
}

// ---- Milky Way sketch (Reid et al. 2019)
const R0_PC = 8150.0;
const ARMS = {
  "3-kpc arm": [15, 18, 15, 3.52, -4.2, -4.2], "Norma-Outer": [5, 54, 18, 4.46, -1.0, 19.5],
  "Scutum-Centaurus": [0, 104, 23, 4.91, 14.1, 12.1], "Sagittarius-Carina": [2, 97, 24, 6.04, 17.1, 1.0],
  "Local (Orion) arm": [-8, 34, 9, 8.26, 11.4, 11.4], "Perseus": [-23, 115, 40, 8.87, 10.3, 8.7],
  "Outer": [-16, 71, 18, 12.24, 3.0, 9.4],
};
const NEIGHBOURS = [["Large Magellanic Cloud", 280.47, -32.89, 49.6], ["Small Magellanic Cloud", 302.80, -44.30, 62.0],
  ["Sagittarius dwarf", 5.6, -14.2, 26.5], ["Andromeda galaxy (M31)", 121.17, -21.57, 765.0],
  ["Triangulum galaxy (M33)", 133.61, -31.33, 840.0]];
const galXyToEcl = (x, y, z = 0) => matmul(GAL_TO_ECL, [x * PC_AU, y * PC_AU, z * PC_AU]);
function galaxyShapes() {
  const shapes = [], gc = (R, beta) => galXyToEcl(R0_PC - R * Math.cos(beta * DEG), R * Math.sin(beta * DEG));
  for (const [name, [b0, b1, bk, Rk, plo, phi]] of Object.entries(ARMS)) {
    const pts = [], steps = Math.max(8, Math.abs(b1 - b0));
    for (let k = 0; k <= steps; k++) {
      const beta = b0 + (b1 - b0) * k / steps, psi = beta < bk ? plo : phi;
      pts.push(gc(Rk * 1000 * Math.exp(-(beta - bk) * DEG * Math.tan(psi * DEG)), beta));
    }
    shapes.push(["arm", name, pts]);
  }
  const ring = R => { const p = []; for (let a = 0; a <= 360; a += 3) p.push(gc(R, a)); return p; };
  shapes.push(["disc", "Milky Way disc", ring(15000)]);
  shapes.push(["sunorbit", "Sun's orbit", ring(R0_PC)]);
  const ang = 30 * DEG;
  shapes.push(["bar", "central bar", [-1, 1].map(s => galXyToEcl(R0_PC - 5000 * Math.cos(ang) * s, 5000 * Math.sin(ang) * s))]);
  return shapes;
}
