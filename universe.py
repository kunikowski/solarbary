# -*- coding: utf-8 -*-
"""
universe.py - everything beyond the 9 planets, for solarbary's "Universe" tab.

All positions are 3-D vectors in au, J2000 ecliptic, measured from the Solar
System barycentre (SSB), like the planets in solarbary.py.  Sources and
methods (data/ is built by tools/fetch_data.py):

  Earth's Moon   Meeus, Astronomical Algorithms ch. 47 (main terms) -> the
                 Earth itself = Earth-Moon barycentre - Moon / 82.30
  other moons    JPL Horizons osculating elements, mean motion fitted over
                 10 years (good to ~1 degree along the orbit near 2017-2037)
  small bodies   JPL SBDB osculating elements, two-body orbits around the Sun
  belts          JPL SBDB samples: 5,000 main belt, 1,500 Trojans, 1,000
                 centaurs, 6,000 Kuiper belt, 800 near-Earth asteroids
  spacecraft     JPL Horizons trajectory tables (straight line after the
                 table ends for the craft leaving the Solar System)
  stars          HYG v4.1: 109,400 stars with distances (positions + motion)
  Milky Way      Sun 8.15 kpc from the centre; spiral arms after Reid et al.
                 2019 (ApJ 885, 131), drawn only where they are mapped
"""
import array
import bisect
import json
import math
import os

AU_KM = 149_597_870.7
C_KM_S = 299_792.458
C_AU_S = C_KM_S / AU_KM                 # speed of light, au per second
PC_AU = 206_264.806247                  # 1 parsec in au
LY_AU = 63_241.077                      # 1 light-year in au
K_GAUSS = 0.01720209895                 # rad/day, Sun's gravity (Gauss)
OBL = math.radians(23.439291111)        # J2000 obliquity
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
MOON_EARTH_RATIO = 81.30057             # Earth mass / Moon mass (DE440)


# ---------------------------------------------------------------- frames
def ecl_to_eq(v):
    c, s = math.cos(OBL), math.sin(OBL)
    return (v[0], v[1] * c - v[2] * s, v[1] * s + v[2] * c)


# equatorial (ICRS) -> galactic, Hipparcos definition
EQ_TO_GAL = ((-0.0548755604, -0.8734370902, -0.4838350155),
             (0.4941094279, -0.4448296300, 0.7469822445),
             (-0.8676661490, -0.1980763734, 0.4559837762))


def matmul(m, v):
    return (m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
            m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
            m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2])


def _ecl_to_gal_matrix():
    cols = [matmul(EQ_TO_GAL, ecl_to_eq(e)) for e in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
    return tuple(tuple(cols[j][i] for j in range(3)) for i in range(3))


ECL_TO_GAL = _ecl_to_gal_matrix()
GAL_TO_ECL = tuple(tuple(ECL_TO_GAL[j][i] for j in range(3)) for i in range(3))
IDENTITY = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


def gal_lbd_to_ecl(l_deg, b_deg, d_au):
    l, b = math.radians(l_deg), math.radians(b_deg)
    return matmul(GAL_TO_ECL, (d_au * math.cos(b) * math.cos(l),
                               d_au * math.cos(b) * math.sin(l), d_au * math.sin(b)))


def pole_vectors(ra_deg, dec_deg):
    """two unit vectors (ecliptic) spanning the plane whose pole is ra/dec"""
    ra, dec = math.radians(ra_deg), math.radians(dec_deg)
    p_eq = (math.cos(dec) * math.cos(ra), math.cos(dec) * math.sin(ra), math.sin(dec))
    c, s = math.cos(OBL), math.sin(OBL)
    p = (p_eq[0], p_eq[1] * c + p_eq[2] * s, -p_eq[1] * s + p_eq[2] * c)
    a = (0.0, 0.0, 1.0) if abs(p[2]) < 0.9 else (1.0, 0.0, 0.0)
    u = cross(p, a)
    n = math.sqrt(sum(x * x for x in u))
    u = (u[0] / n, u[1] / n, u[2] / n)
    return u, cross(p, u)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


# ---------------------------------------------------------------- conics
def _pq(i_deg, om_deg, w_deg):
    """unit vectors to perihelion (P) and 90 deg ahead (Q), ecliptic"""
    i, om, w = math.radians(i_deg), math.radians(om_deg), math.radians(w_deg)
    cw, sw, co, so, ci, si = (math.cos(w), math.sin(w), math.cos(om), math.sin(om),
                              math.cos(i), math.sin(i))
    P = (cw * co - sw * so * ci, cw * so + sw * co * ci, sw * si)
    Q = (-sw * co - cw * so * ci, -sw * so + cw * co * ci, cw * si)
    return P, Q


def kepler_E(M, e):
    """eccentric anomaly, any 0 <= e < 1 (M in radians, wrapped)"""
    M = math.fmod(M, 2 * math.pi)
    if M > math.pi:
        M -= 2 * math.pi
    elif M < -math.pi:
        M += 2 * math.pi
    if e > 0.8 and abs(M) < 0.5:
        E = math.copysign(abs(6 * M) ** (1 / 3), M)      # near perihelion
    else:
        E = M + e * math.sin(M) if e < 0.8 else math.copysign(math.pi, M) * 0.9 + M * 0.1
    for _ in range(60):
        f = E - e * math.sin(E) - M
        d = f / (1 - e * math.cos(E))
        E -= d
        if abs(d) < 1e-12:
            break
    return E


def kepler_H(M, e):
    """hyperbolic anomaly, e > 1"""
    H = math.asinh(M / e) if abs(M) < 6 * e else math.copysign(math.log(2 * abs(M) / e + 1.8), M)
    for _ in range(80):
        d = (e * math.sinh(H) - H - M) / (e * math.cosh(H) - 1)
        H -= d
        if abs(d) < 1e-12:
            break
    return H


class Conic:
    """two-body orbit from q, e, i, node, peri, time of perihelion (JD)"""

    def __init__(self, q, e, i, om, w, tp, k=K_GAUSS):
        self.q, self.e, self.tp = q, e, tp
        self.P, self.Q = _pq(i, om, w)
        if abs(e - 1) < 1e-7:
            e = self.e = 1 - 1e-7
        self.a = q / abs(1 - e)
        self.n = k / self.a ** 1.5            # rad/day

    def rel(self, jd):
        """position (au) relative to the attracting body"""
        e, a, M = self.e, self.a, self.n * (jd - self.tp)
        if e < 1:
            E = kepler_E(M, e)
            x, y = a * (math.cos(E) - e), a * math.sqrt(1 - e * e) * math.sin(E)
        else:
            H = kepler_H(M, e)
            x, y = a * (e - math.cosh(H)), a * math.sqrt(e * e - 1) * math.sinh(H)
        P, Q = self.P, self.Q
        return (x * P[0] + y * Q[0], x * P[1] + y * Q[1], x * P[2] + y * Q[2])

    def path(self, n=360, rmax=200.0):
        """points of the orbit (only out to rmax au for open/huge orbits)"""
        e, a, P, Q = self.e, self.a, self.P, self.Q
        pts = []
        if e < 1 and a * (1 + e) <= rmax:
            for k in range(n + 1):
                E = 2 * math.pi * k / n
                x, y = a * (math.cos(E) - e), a * math.sqrt(1 - e * e) * math.sin(E)
                pts.append((x, y))
        elif e < 1:                       # long ellipse: the part inside rmax
            cE = min(1.0, (1 - rmax / a) / e)
            Em = math.acos(max(-1.0, cE))
            for k in range(n + 1):
                E = -Em + 2 * Em * k / n
                pts.append((a * (math.cos(E) - e), a * math.sqrt(1 - e * e) * math.sin(E)))
        else:
            Hm = math.acosh(min(1e6, (rmax / a + 1) / e))
            for k in range(n + 1):
                H = -Hm + 2 * Hm * k / n
                pts.append((a * (e - math.cosh(H)), a * math.sqrt(e * e - 1) * math.sinh(H)))
        return [(x * P[0] + y * Q[0], x * P[1] + y * Q[1], x * P[2] + y * Q[2]) for x, y in pts]


# ---------------------------------------------------------------- the Moon
def moon_geocentric(jd_tt):
    """Earth->Moon vector, au, J2000 ecliptic (Meeus ch. 47, main terms)"""
    T = (jd_tt - 2451545.0) / 36525.0
    r = math.radians
    s, c = (lambda x: math.sin(r(x))), (lambda x: math.cos(r(x)))
    L = 218.3164477 + 481267.88123421 * T
    D = 297.8501921 + 445267.1114034 * T
    M = 357.5291092 + 35999.0502909 * T
    Mp = 134.9633964 + 477198.8675055 * T
    F = 93.2720950 + 483202.0175233 * T
    E = 1 - 0.002516 * T
    lon = (L + 6.288774 * s(Mp) + 1.274027 * s(2 * D - Mp) + 0.658314 * s(2 * D)
           + 0.213618 * s(2 * Mp) - 0.185116 * E * s(M) - 0.114332 * s(2 * F)
           + 0.058793 * s(2 * D - 2 * Mp) + 0.057066 * E * s(2 * D - M - Mp)
           + 0.053322 * s(2 * D + Mp) + 0.045758 * E * s(2 * D - M)
           - 0.040923 * E * s(M - Mp) - 0.034720 * s(D) - 0.030383 * E * s(M + Mp)
           + 0.015327 * s(2 * D - 2 * F) - 0.012528 * s(Mp + 2 * F)
           + 0.010980 * s(Mp - 2 * F) + 0.010675 * s(4 * D - Mp)
           + 0.010034 * s(3 * Mp) + 0.008548 * s(4 * D - 2 * Mp))
    lat = (5.128122 * s(F) + 0.280602 * s(Mp + F) + 0.277693 * s(Mp - F)
           + 0.173237 * s(2 * D - F) + 0.055413 * s(2 * D - Mp + F)
           + 0.046271 * s(2 * D - Mp - F) + 0.032573 * s(2 * D + F)
           + 0.017198 * s(2 * Mp + F) + 0.009266 * s(2 * D + Mp - F)
           + 0.008822 * s(2 * Mp - F))
    km = (385000.56 - 20905.355 * c(Mp) - 3699.111 * c(2 * D - Mp) - 2955.968 * c(2 * D)
          - 569.925 * c(2 * Mp) + 48.888 * E * c(M) - 3.149 * c(2 * F)
          + 246.158 * c(2 * D - 2 * Mp) - 152.138 * E * c(2 * D - M - Mp)
          - 170.733 * c(2 * D + Mp) - 204.586 * E * c(2 * D - M)
          - 129.620 * E * c(M - Mp) + 108.743 * c(D) + 104.755 * E * c(M + Mp)
          + 10.321 * c(2 * D - 2 * F) + 79.661 * c(Mp - 2 * F))
    lon -= 1.396971 * T + 0.0003086 * T * T        # ecliptic of date -> J2000
    d = km / AU_KM
    lo, la = r(lon), r(lat)
    return (d * math.cos(la) * math.cos(lo), d * math.cos(la) * math.sin(lo), d * math.sin(la))


# ---------------------------------------------------------------- data
def _load(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)


def _bin(name, typecode="d"):
    a = array.array(typecode)
    with open(os.path.join(DATA, name), "rb") as f:
        a.frombytes(f.read())
    return a


class Universe:
    """loads data/ once; positions() gives everything for one moment"""

    PLANET_RADIUS = {"Sun": 695700, "Mercury": 2439.7, "Venus": 6051.8,
                     "Earth": 6371, "Mars": 3389.5, "Jupiter": 69911,
                     "Saturn": 58232, "Uranus": 25362, "Neptune": 24622,
                     "Pluto": 1188.3, "Moon": 1737.4}

    def __init__(self):
        self.ok, self.problems = True, []
        self.small = []
        self.moons = []
        self.craft = []
        self.belt_groups = []
        self.belt = None
        self.stars = None
        self.star_names = {}
        try:
            for b in _load("smallbodies.json")["bodies"]:
                b["orbit"] = Conic(b["q"], b["e"], b["i"], b["om"], b["w"], b["tp"])
                self.small.append(b)
        except (OSError, ValueError, KeyError) as e:
            self.problems.append("small bodies: %s" % e)
        try:
            for m in _load("moons.json")["moons"]:
                m["P"], m["Q"] = _pq(m["i"], m["om"], m["w"])
                self.moons.append(m)
        except (OSError, ValueError, KeyError) as e:
            self.problems.append("moons: %s" % e)
        try:
            for c in _load("craft.json")["craft"]:
                a = _bin(c["file"])
                c["jd"] = a[0::4]
                c["xyz"] = a
                self.craft.append(c)
        except (OSError, ValueError, KeyError) as e:
            self.problems.append("spacecraft: %s" % e)
        try:
            meta = _load("belts.json")
            self.belt_groups = [g["name"] for g in meta["groups"]]
            self._prep_belt(_bin("belts.bin"))
        except (OSError, ValueError, KeyError) as e:
            self.problems.append("belts: %s" % e)
        try:
            meta = _load("stars.json")
            self.stars = _bin("stars.bin", "f")
            self.star_count = len(self.stars) // 8
            self.star_names = {int(k): v for k, v in meta["names"].items()}
        except (OSError, ValueError, KeyError) as e:
            self.problems.append("stars: %s" % e)
            self.star_count = 0
        self._star_cache = (None, None)
        self._belt_cache = (None, None)

    # ----- belts: precomputed orbit vectors, fast positions
    def _prep_belt(self, raw):
        rec = []
        for k in range(0, len(raw), 8):
            g, a, e, i, om, w, M, ep = raw[k:k + 8]
            P, Q = _pq(i, om, w)
            b = a * math.sqrt(1 - e * e)
            rec.append((int(g), a, e, b, K_GAUSS / a ** 1.5, math.radians(M), ep,
                        P[0] * a, P[1] * a, P[2] * a, Q[0] * b, Q[1] * b, Q[2] * b))
        self.belt = rec

    def belt_positions(self, jd):
        """[(group, x, y, z)] heliocentric au"""
        if self._belt_cache[0] == jd:
            return self._belt_cache[1]
        out = []
        sin, cos = math.sin, math.cos
        for g, a, e, b, n, M0, ep, Pa0, Pa1, Pa2, Qb0, Qb1, Qb2 in self.belt or ():
            M = (M0 + n * (jd - ep)) % 6.283185307179586
            E = M + e * sin(M) * (1 + e * cos(M))
            for _ in range(4):
                E -= (E - e * sin(E) - M) / (1 - e * cos(E))
            x, y = cos(E) - e, sin(E)
            out.append((g, x * Pa0 + y * Qb0, x * Pa1 + y * Qb1, x * Pa2 + y * Qb2))
        self._belt_cache = (jd, out)
        return out

    # ----- spacecraft
    @staticmethod
    def craft_at(c, jd):
        """heliocentric au, and a note; None before launch / after data"""
        jds, a = c["jd"], c["xyz"]
        n = len(jds)
        if jd < jds[0]:
            return None, "not launched yet"
        if jd > jds[-1]:
            if c["name"] in ("Voyager 1", "Voyager 2", "Pioneer 10", "Pioneer 11",
                             "New Horizons"):
                k = n - 1                       # leaving the Solar System: coast
                v = [(a[4 * k + j + 1] - a[4 * (k - 1) + j + 1]) / (jds[k] - jds[k - 1])
                     for j in range(3)]
                dtd = jd - jds[k]
                return tuple(a[4 * k + j + 1] + v[j] * dtd for j in range(3)), \
                    "straight-line estimate after %d" % (2000 + (jds[k] - 2451545) / 365.25)
            return None, "no trajectory after its table"
        k = bisect.bisect_right(jds, jd) - 1
        k = max(1, min(n - 3, k))
        xs = jds[k - 1:k + 3]                   # 4-point Lagrange interpolation
        out = []
        for j in range(3):
            ys = [a[4 * (k - 1 + m) + j + 1] for m in range(4)]
            s = 0.0
            for m in range(4):
                term = ys[m]
                for o in range(4):
                    if o != m:
                        term *= (jd - xs[o]) / (xs[m] - xs[o])
                s += term
            out.append(s)
        return tuple(out), ""

    @staticmethod
    def craft_path(c, jd, maxpts=700):
        jds, a = c["jd"], c["xyz"]
        last = bisect.bisect_right(jds, jd)
        step = max(1, last // maxpts)
        return [(a[4 * k + 1], a[4 * k + 2], a[4 * k + 3]) for k in range(0, last, step)]

    # ----- moons (planet-centred, au)
    @staticmethod
    def moon_rel(m, jd):
        M = math.radians(m["M"] + m["n"] * (jd - m["epoch_jd"]))
        e, a = m["e"], m["a_km"] / AU_KM
        E = kepler_E(M, e)
        x, y = a * (math.cos(E) - e), a * math.sqrt(1 - e * e) * math.sin(E)
        P, Q = m["P"], m["Q"]
        return (x * P[0] + y * Q[0], x * P[1] + y * Q[1], x * P[2] + y * Q[2])

    @staticmethod
    def moon_path(m, n=90):
        e, a = m["e"], m["a_km"] / AU_KM
        P, Q = m["P"], m["Q"]
        pts = []
        for k in range(n + 1):
            E = 2 * math.pi * k / n
            x, y = a * (math.cos(E) - e), a * math.sqrt(1 - e * e) * math.sin(E)
            pts.append((x * P[0] + y * Q[0], x * P[1] + y * Q[1], x * P[2] + y * Q[2]))
        return pts

    # ----- stars (heliocentric au at a given year)
    def star_positions(self, year):
        """array of x, y, z (au) for every star; cached per tenth of a year"""
        key = round(year, 1)
        if self._star_cache[0] == key:
            return self._star_cache[1]
        s, dy = self.stars, key - 2000.0
        out = array.array("d", bytes(8 * 3 * self.star_count))
        for k in range(self.star_count):
            b = 8 * k
            out[3 * k] = (s[b] + s[b + 3] * dy) * PC_AU
            out[3 * k + 1] = (s[b + 1] + s[b + 4] * dy) * PC_AU
            out[3 * k + 2] = (s[b + 2] + s[b + 5] * dy) * PC_AU
        self._star_cache = (key, out)
        return out

    def star_info(self, k):
        s = self.stars
        name = self.star_names.get(k, ["star #%d" % k, 0, ""])
        return {"name": name[0], "proper": name[1], "spect": name[2],
                "absmag": s[8 * k + 6], "ci": s[8 * k + 7]}


# ---------------------------------------------------------------- Milky Way
R0_PC = 8150.0          # Sun - Galactic centre (Reid et al. 2019)
# arm: (beta from, beta to, beta kink, R kink kpc, pitch below, pitch above)
ARMS = {
    "3-kpc arm": (15, 18, 15, 3.52, -4.2, -4.2),
    "Norma-Outer": (5, 54, 18, 4.46, -1.0, 19.5),
    "Scutum-Centaurus": (0, 104, 23, 4.91, 14.1, 12.1),
    "Sagittarius-Carina": (2, 97, 24, 6.04, 17.1, 1.0),
    "Local (Orion) arm": (-8, 34, 9, 8.26, 11.4, 11.4),
    "Perseus": (-23, 115, 40, 8.87, 10.3, 8.7),
    "Outer": (-16, 71, 18, 12.24, 3.0, 9.4),
}
NEIGHBOURS = [  # name, l, b, distance kpc
    ("Large Magellanic Cloud", 280.47, -32.89, 49.6),
    ("Small Magellanic Cloud", 302.80, -44.30, 62.0),
    ("Sagittarius dwarf", 5.6, -14.2, 26.5),
    ("Andromeda galaxy (M31)", 121.17, -21.57, 765.0),
    ("Triangulum galaxy (M33)", 133.61, -31.33, 840.0),
]


def gal_xy_to_ecl(x_pc, y_pc, z_pc=0.0):
    """heliocentric galactic cartesian (pc; x to the centre) -> ecliptic au"""
    return matmul(GAL_TO_ECL, (x_pc * PC_AU, y_pc * PC_AU, z_pc * PC_AU))


def galaxy_shapes():
    """polylines (ecliptic au, from the Sun) of the Milky Way sketch"""
    shapes = []

    def gc_point(R_pc, beta_deg):
        b = math.radians(beta_deg)
        return gal_xy_to_ecl(R0_PC - R_pc * math.cos(b), R_pc * math.sin(b))

    for name, (b0, b1, bk, Rk, p_lo, p_hi) in ARMS.items():
        pts = []
        steps = max(8, int(abs(b1 - b0)))
        for k in range(steps + 1):
            beta = b0 + (b1 - b0) * k / steps
            psi = p_lo if beta < bk else p_hi
            R = Rk * 1000 * math.exp(-math.radians(beta - bk) * math.tan(math.radians(psi)))
            pts.append(gc_point(R, beta))
        shapes.append(("arm", name, pts))
    disc = [gc_point(15000, a) for a in range(0, 361, 3)]
    shapes.append(("disc", "Milky Way disc (~100,000 ly across)", disc))
    sun_orbit = [gc_point(R0_PC, a) for a in range(0, 361, 3)]
    shapes.append(("sunorbit", "Sun's orbit round the centre (~230 million years)", sun_orbit))
    bar_half, ang = 5000.0, math.radians(30)
    bar = [gal_xy_to_ecl(R0_PC - bar_half * math.cos(ang) * s, bar_half * math.sin(ang) * s)
           for s in (-1, 1)]
    shapes.append(("bar", "central bar", bar))
    return shapes
