#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
solarbary - the Sun and planets around the Solar System Barycentre (SSB).

Shows, for any date/time:
  * where each planet is (from the SSB, the Sun and the Earth),
  * how far the Sun's centre is pushed off the SSB, and which planet pulls
    how much (Jupiter, Saturn, Uranus, Neptune ...),
  * how much each planet's position changes because the centre is the SSB
    and not the Sun.

Pure Python 3 + tkinter - no numpy, no internet needed.
Tab "Universe (true scale)": moons, comets, asteroid and Kuiper belts,
spacecraft, 109,402 stars and the Milky Way, all to scale, with light
moving at its true speed (universe.py, universe_view.py, data/).
Positions: JPL "Approximate Positions of the Planets" (E. M. Standish),
Keplerian elements table 1, J2000 ecliptic, valid 1800-2050 (outside that
range it still runs but gets slowly less accurate).  Masses: JPL DE440.

Usage:
  solarbary                       GUI, live "now"
  solarbary "2026-12-24 18:00"    GUI at that time (UTC)
  solarbary --cli [DATE]          text table in the terminal
  solarbary --track 1950 2050 [--step 30]   CSV of the Sun-SSB offset
"""
import argparse
import calendar
import datetime as dt
import math
import os
import sys

UTC = dt.timezone.utc
AU_KM = 149_597_870.7
R_SUN_KM = 695_700.0
C_KM_S = 299_792.458
DELTA_T_S = 69.2                       # TT - UTC, seconds (good enough)
OBLIQUITY = math.radians(23.43928)     # J2000 mean obliquity
J2000 = dt.datetime(2000, 1, 1, 12, 0, tzinfo=UTC)

# name: (a au, e, I deg, L deg, long.peri deg, long.node deg), rates /century
ELEMENTS = {
    "Mercury": ((0.38709927, 0.20563593, 7.00497902, 252.25032350, 77.45779628, 48.33076593),
                (0.00000037, 0.00001906, -0.00594749, 149472.67411175, 0.16047689, -0.12534081)),
    "Venus":   ((0.72333566, 0.00677672, 3.39467605, 181.97909950, 131.60246718, 76.67984255),
                (0.00000390, -0.00004107, -0.00078890, 58517.81538729, 0.00268329, -0.27769418)),
    "Earth":   ((1.00000261, 0.01671123, -0.00001531, 100.46457166, 102.93768193, 0.0),
                (0.00000562, -0.00004392, -0.01294668, 35999.37244981, 0.32327364, 0.0)),
    "Mars":    ((1.52371034, 0.09339410, 1.84969142, -4.55343205, -23.94362959, 49.55953891),
                (0.00001847, 0.00007882, -0.00813131, 19140.30268499, 0.44441088, -0.29257343)),
    "Jupiter": ((5.20288700, 0.04838624, 1.30439695, 34.39644051, 14.72847983, 100.47390909),
                (-0.00011607, -0.00013253, -0.00183714, 3034.74612775, 0.21252668, 0.20469106)),
    "Saturn":  ((9.53667594, 0.05386179, 2.48599187, 49.95424423, 92.59887831, 113.66242448),
                (-0.00125060, -0.00050991, 0.00193609, 1222.49362201, -0.41897216, -0.28867794)),
    "Uranus":  ((19.18916464, 0.04725744, 0.77263783, 313.23810451, 170.95427630, 74.01692503),
                (-0.00196176, -0.00004397, -0.00242939, 428.48202785, 0.40805281, 0.04240589)),
    "Neptune": ((30.06992276, 0.00859048, 1.77004347, -55.12002969, 44.96476227, 131.78422574),
                (0.00026291, 0.00005105, 0.00035372, 218.45945325, -0.32241464, -0.00508664)),
    "Pluto":   ((39.48211675, 0.24882730, 17.14001206, 238.92903833, 224.06891629, 110.30393684),
                (-0.00031596, 0.00005170, 0.00004818, 145.20780515, -0.04062942, -0.01183482)),
}
# Sun mass / body mass (DE440).  "Earth" = Earth+Moon barycentre.
MASS_RATIO = {
    "Mercury": 6023657.33, "Venus": 408523.72, "Earth": 328900.56,
    "Mars": 3098703.59, "Jupiter": 1047.348644, "Saturn": 3497.9018,
    "Uranus": 22902.98, "Neptune": 19412.26, "Pluto": 136566000.0,
}
PLANETS = list(ELEMENTS)
COLOURS = {
    "Sun": "#ffd23f", "Mercury": "#a8a8a8", "Venus": "#e8c27a",
    "Earth": "#4f8fe8", "Mars": "#d9573b", "Jupiter": "#d9a066",
    "Saturn": "#e6d48f", "Uranus": "#82dcdc", "Neptune": "#5a78f0",
    "Pluto": "#b59f8c", "SSB": "#ffffff",
}
RADIUS_KM = {"Sun": 695700, "Mercury": 2439.7, "Venus": 6051.8, "Earth": 6371,
             "Mars": 3389.5, "Jupiter": 69911, "Saturn": 58232,
             "Uranus": 25362, "Neptune": 24622, "Pluto": 1188.3}
SIZES = {"Sun": 9, "Mercury": 3, "Venus": 4, "Earth": 4, "Mars": 3,
         "Jupiter": 8, "Saturn": 7, "Uranus": 5, "Neptune": 5, "Pluto": 2}


# ---------------------------------------------------------------- vectors
def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def mul(a, k): return (a[0] * k, a[1] * k, a[2] * k)
def norm(a): return math.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2)
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
ZERO = (0.0, 0.0, 0.0)


def angle_between(a, b):
    na, nb = norm(a), norm(b)
    if na == 0 or nb == 0:
        return 0.0
    c = max(-1.0, min(1.0, dot(a, b) / (na * nb)))
    return math.degrees(math.acos(c))


# ---------------------------------------------------------------- time
def centuries(t):
    """Julian centuries (TT) since J2000 for an aware datetime."""
    days = (t - J2000).total_seconds() / 86400.0 + DELTA_T_S / 86400.0
    return days / 36525.0


def julian_day(t):
    return 2451545.0 + (t - J2000).total_seconds() / 86400.0


def add_months(t, n):
    m = t.month - 1 + n
    y, m = t.year + m // 12, m % 12 + 1
    d = min(t.day, calendar.monthrange(y, m)[1])
    return t.replace(year=y, month=m, day=d)


def parse_date(s):
    s = s.strip()
    if s.lower() in ("", "now"):
        return dt.datetime.now(UTC)
    s = s.replace("T", " ").rstrip("Zz").strip()
    for f in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d %H",
              "%Y-%m-%d", "%Y-%m", "%Y"):
        try:
            return dt.datetime.strptime(s, f).replace(tzinfo=UTC)
        except ValueError:
            pass
    raise ValueError("date not understood: %r (use YYYY-MM-DD HH:MM)" % s)


# ---------------------------------------------------------------- orbits
def _elements(name, T):
    base, rate = ELEMENTS[name]
    a, e, I, L, varpi, node = (b + r * T for b, r in zip(base, rate))
    return a, e, math.radians(I), L, varpi, node


def _kepler(M, e):
    E = M + e * math.sin(M)
    for _ in range(40):
        d = (E - e * math.sin(E) - M) / (1 - e * math.cos(E))
        E -= d
        if abs(d) < 1e-13:
            break
    return E


def _orbit_to_ecliptic(xp, yp, I, w, node):
    cw, sw = math.cos(w), math.sin(w)
    cn, sn = math.cos(node), math.sin(node)
    ci, si = math.cos(I), math.sin(I)
    x = (cw * cn - sw * sn * ci) * xp + (-sw * cn - cw * sn * ci) * yp
    y = (cw * sn + sw * cn * ci) * xp + (-sw * sn + cw * cn * ci) * yp
    z = (sw * si) * xp + (cw * si) * yp
    return (x, y, z)


def helio(name, T):
    """Heliocentric ecliptic J2000 position (au)."""
    a, e, I, L, varpi, node = _elements(name, T)
    w = math.radians(varpi - node)
    M = math.radians((L - varpi + 180.0) % 360.0 - 180.0)
    E = _kepler(M, e)
    xp = a * (math.cos(E) - e)
    yp = a * math.sqrt(1 - e * e) * math.sin(E)
    return _orbit_to_ecliptic(xp, yp, I, w, math.radians(node))


def orbit_path(name, T, n=120):
    """Whole heliocentric orbit ellipse (list of points, au)."""
    a, e, I, L, varpi, node = _elements(name, T)
    w, node = math.radians(varpi - node), math.radians(node)
    b = a * math.sqrt(1 - e * e)
    pts = []
    for k in range(n + 1):
        E = 2 * math.pi * k / n
        pts.append(_orbit_to_ecliptic(a * (math.cos(E) - e), b * math.sin(E),
                                      I, w, node))
    return pts


# ---------------------------------------------------------------- barycentre
def sun_offset(T, include=PLANETS, hel=None):
    """Sun centre minus SSB (au), and each planet's share of it."""
    if hel is None:
        hel = {p: helio(p, T) for p in include}
    m_tot = 1.0 + sum(1.0 / MASS_RATIO[p] for p in include)
    contrib = {p: mul(hel[p], -1.0 / MASS_RATIO[p] / m_tot) for p in include}
    off = ZERO
    for v in contrib.values():
        off = add(off, v)
    return off, contrib


def state(t, include=PLANETS):
    """Everything the app shows, for one moment."""
    T = centuries(t)
    hel = {p: helio(p, T) for p in PLANETS}
    off, contrib = sun_offset(T, include, hel)
    ssb_h = mul(off, -1.0)                 # SSB seen from the Sun
    bary = {p: sub(hel[p], ssb_h) for p in PLANETS}
    bary["Sun"] = off
    hel_all = dict(hel)
    hel_all["Sun"] = ZERO
    earth = hel["Earth"]
    geo = {k: sub(v, earth) for k, v in hel_all.items()}
    return {"t": t, "T": T, "hel": hel_all, "bary": bary, "geo": geo,
            "sun_off": off, "contrib": contrib, "include": list(include)}


# ---------------------------------------------------------------- formatting
def ecl_lon_lat(v):
    lon = math.degrees(math.atan2(v[1], v[0])) % 360.0
    lat = math.degrees(math.atan2(v[2], math.hypot(v[0], v[1])))
    return lon, lat


def ra_dec(v):
    x = v[0]
    y = v[1] * math.cos(OBLIQUITY) - v[2] * math.sin(OBLIQUITY)
    z = v[1] * math.sin(OBLIQUITY) + v[2] * math.cos(OBLIQUITY)
    ra = math.degrees(math.atan2(y, x)) % 360.0
    dec = math.degrees(math.atan2(z, math.hypot(x, y)))
    return ra, dec


def fmt_ra(deg):
    h = deg / 15.0
    hh = int(h)
    mm = (h - hh) * 60
    return "%02dh%04.1fm" % (hh, mm)


def fmt_dec(deg):
    s = "-" if deg < 0 else "+"
    d = abs(deg)
    return "%s%02d°%02d'" % (s, int(d), int((d - int(d)) * 60))


SIGNS = ["Ari", "Tau", "Gem", "Cnc", "Leo", "Vir",
         "Lib", "Sco", "Sgr", "Cap", "Aqr", "Psc"]


def fmt_lon(deg):
    return "%6.2f° (%s)" % (deg, SIGNS[int(deg // 30) % 12])


def rows(st):
    """One dict per body for the table/CLI."""
    out = []
    off = st["sun_off"]
    for name in ["Sun"] + PLANETS:
        b, h, g = st["bary"][name], st["hel"][name], st["geo"][name]
        r_b, r_h, r_g = norm(b), norm(h), norm(g)
        lon, lat = ecl_lon_lat(h) if name != "Sun" else ecl_lon_lat(b)
        ra, dec = ra_dec(g) if name != "Earth" else (float("nan"),) * 2
        row = {
            "name": name, "r_ssb": r_b, "r_sun": r_h, "r_earth": r_g,
            "light_min": r_g * AU_KM / C_KM_S / 60.0,
            "lon": lon, "lat": lat, "ra": ra, "dec": dec,
            "elong": (angle_between(g, st["geo"]["Sun"])
                      if name not in ("Sun", "Earth") else float("nan")),
        }
        if name == "Sun":
            row["shift_km"] = r_b * AU_KM
            row["shift_ang"] = float("nan")
            row["pull_rs"] = float("nan")
        else:
            # how the barycentric view differs from the heliocentric one
            row["shift_km"] = (r_b - r_h) * AU_KM
            row["shift_ang"] = angle_between(b, h) * 3600.0
            c = st["contrib"].get(name)
            row["pull_rs"] = norm(c) * AU_KM / R_SUN_KM if c else 0.0
        out.append(row)
    return out


def describe_offset(st):
    off = st["sun_off"]
    km = norm(off) * AU_KM
    rs = km / R_SUN_KM
    lon, _ = ecl_lon_lat(off)
    where = ("INSIDE the Sun, %.0f km below its surface" % (R_SUN_KM - km)
             if km < R_SUN_KM else
             "OUTSIDE the Sun, %.0f km above its surface" % (km - R_SUN_KM))
    return ("Sun centre is %s km = %.3f solar radii = %.6f au from the SSB "
            "(Sun lies toward ecl. long. %.1f°).  The barycentre is %s."
            % (format(round(km), ","), rs, norm(off), lon, where))


def accuracy_note(t):
    if 1800 <= t.year <= 2050:
        return ""
    return ("  [!] %d is outside 1800-2050: positions get less accurate "
            "(still fine for the big picture)" % t.year)


# ---------------------------------------------------------------- CLI
def print_cli(t):
    st = state(t)
    print("solarbary  %s UTC   JD %.4f%s" % (t.strftime("%Y-%m-%d %H:%M:%S"),
                                              julian_day(t), accuracy_note(t)))
    print()
    print(describe_offset(st))
    print()
    hdr = ("%-8s %9s %9s %9s %8s  %-15s %-9s %-8s %6s %12s %8s %8s"
           % ("body", "SSB au", "Sun au", "Earth au", "light", "helio long.",
              "RA", "Dec", "elong", "shift km", "shift\"", "pull R☉"))
    print(hdr)
    print("-" * len(hdr))
    for r in rows(st):
        def nz(v, f):
            return f % v if v == v else " " * len(f % 0)
        print("%-8s %9.5f %9.5f %9.5f %7.1fm  %-15s %-9s %-8s %6s %12s %8s %8s" % (
            r["name"], r["r_ssb"], r["r_sun"], r["r_earth"], r["light_min"],
            fmt_lon(r["lon"]),
            fmt_ra(r["ra"]) if r["ra"] == r["ra"] else "-",
            fmt_dec(r["dec"]) if r["dec"] == r["dec"] else "-",
            nz(r["elong"], "%5.1f°"),
            format(round(r["shift_km"]), ","),
            nz(r["shift_ang"], "%8.1f"), nz(r["pull_rs"], "%8.4f")))
    print()
    print("SSB au / Sun au / Earth au = distance from the barycentre / the Sun /"
          " the Earth.")
    print("light = light travel time from Earth.  elong = angle from the Sun as"
          " seen from Earth.")
    print("shift km = (distance from SSB) - (distance from Sun); shift\" ="
          " direction change, arcsec.")
    print("pull R☉ = how far this planet alone moves the Sun off the SSB now"
          " (solar radii).")
    print("'Earth' is the Earth-Moon barycentre (Earth itself is <=4,700 km"
          " from it).")


def print_track(start, end, step_days):
    t = start
    print("date_utc,sun_ssb_km,sun_ssb_rsun,ecl_lon_deg,"
          + ",".join("pull_%s_rsun" % p for p in PLANETS))
    while t <= end:
        T = centuries(t)
        off, contrib = sun_offset(T)
        lon, _ = ecl_lon_lat(off)
        print("%s,%.0f,%.5f,%.2f,%s" % (
            t.strftime("%Y-%m-%d"), norm(off) * AU_KM,
            norm(off) * AU_KM / R_SUN_KM, lon,
            ",".join("%.5f" % (norm(contrib[p]) * AU_KM / R_SUN_KM)
                     for p in PLANETS)))
        t += dt.timedelta(days=step_days)


# ---------------------------------------------------------------- GUI
def run_gui(t0, live):
    import tkinter as tk
    from tkinter import ttk

    BG, FG, GRID = "#0b0f1a", "#dfe6f0", "#26304a"
    # Play speeds: time added per frame (about 16 frames a second).
    # A timedelta, or an int = whole months (calendar-correct).
    PLAY_STEPS = {
        "1 minute": dt.timedelta(minutes=1),
        "15 minutes": dt.timedelta(minutes=15),
        "1 hour": dt.timedelta(hours=1),
        "6 hours": dt.timedelta(hours=6),
        "1 day": dt.timedelta(days=1),
        "10 days": dt.timedelta(days=10),
        "30 days": dt.timedelta(days=30),
        "1 year": 12,
    }

    class App:
        def __init__(self, root):
            self.root = root
            self.t = t0
            self.playing = False
            self._trail_cache = {}
            self._timeline_cache = {}
            root.title("solarbary - Sun, planets and the Solar System barycentre")
            # zoom, pan x, pan y of the two maps.  One factor for x and y, so
            # zooming never changes the proportions.
            self.view = {"orb": [1.0, 0.0, 0.0], "bar": [1.0, 0.0, 0.0]}
            self.zoom_lbl = {}
            root.geometry("1150x820")
            root.minsize(820, 600)

            self.live = tk.BooleanVar(value=live)
            self.date_var = tk.StringVar()
            self.step_var = tk.StringVar(value="10 days")
            self.include = {p: tk.BooleanVar(value=True) for p in PLANETS}

            # --- top bar: date controls
            top = ttk.Frame(root, padding=4)
            top.pack(fill="x")
            ttk.Label(top, text="Date/time UTC:").pack(side="left")
            ent = ttk.Entry(top, textvariable=self.date_var, width=20)
            ent.pack(side="left", padx=3)
            ent.bind("<Return>", lambda e: self.set_from_entry())
            ttk.Button(top, text="Go", width=4,
                       command=self.set_from_entry).pack(side="left")
            ttk.Button(top, text="Now", width=5,
                       command=self.go_now).pack(side="left", padx=(3, 10))
            for lbl, kind, n in (("-1y", "y", -1), ("-1m", "m", -1),
                                 ("-1d", "d", -1), ("-1h", "h", -1),
                                 ("+1h", "h", 1), ("+1d", "d", 1),
                                 ("+1m", "m", 1), ("+1y", "y", 1)):
                ttk.Button(top, text=lbl, width=4,
                           command=lambda k=kind, n=n: self.step(k, n)
                           ).pack(side="left")
            ttk.Checkbutton(top, text="Live", variable=self.live,
                            command=self.live_toggled).pack(side="left", padx=10)
            self.play_btn = ttk.Button(top, text="▶ Play", width=7,
                                       command=self.toggle_play)
            self.play_btn.pack(side="left")
            ttk.Combobox(top, textvariable=self.step_var, width=10,
                         state="readonly",
                         values=list(PLAY_STEPS)
                         ).pack(side="left", padx=3)
            ttk.Label(top, text="per frame").pack(side="left")

            # --- which planets count for the barycentre
            inc = ttk.Frame(root, padding=(4, 0))
            inc.pack(fill="x")
            ttk.Label(inc, text="Planets that pull the barycentre:"
                      ).pack(side="left")
            for p in PLANETS:
                ttk.Checkbutton(inc, text=p, variable=self.include[p],
                                command=self.redraw).pack(side="left")

            # --- tabs
            self.nb = ttk.Notebook(root)
            self.nb.pack(fill="both", expand=True, padx=4, pady=4)
            self.nb.bind("<<NotebookTabChanged>>", lambda e: self.redraw())

            # tab 1: orbits
            f1 = ttk.Frame(self.nb)
            self.nb.add(f1, text="Orbits (top view)")
            bar = ttk.Frame(f1, padding=3)
            bar.pack(fill="x")
            self.centre = tk.StringVar(value="SSB")
            self.span = tk.StringVar(value="Saturn (11 au)")
            self.scale = tk.StringVar(value="square root")
            self.earth_lines = tk.BooleanVar(value=False)
            for lbl, var, vals in (
                    ("Centre:", self.centre, ["SSB", "Sun", "Earth"]),
                    ("Show:", self.span, ["Inner (2 au)", "Jupiter (6 au)",
                                          "Saturn (11 au)", "All (50 au)"]),
                    ("Scale:", self.scale, ["true (linear)", "square root",
                                            "logarithmic"])):
                ttk.Label(bar, text=lbl).pack(side="left", padx=(8, 2))
                cb = ttk.Combobox(bar, textvariable=var, values=vals,
                                  state="readonly", width=14)
                cb.pack(side="left")
                cb.bind("<<ComboboxSelected>>", lambda e: self.redraw())
            ttk.Checkbutton(bar, text="lines from Earth",
                            variable=self.earth_lines,
                            command=self.redraw).pack(side="left", padx=8)
            self.zoom_controls(bar, "orb")
            self.cv_orb = tk.Canvas(f1, bg=BG, highlightthickness=0)
            self.cv_orb.pack(fill="both", expand=True)

            # tab 2: Sun around the barycentre
            f2 = ttk.Frame(self.nb)
            self.nb.add(f2, text="Sun & barycentre")
            bar = ttk.Frame(f2, padding=3)
            bar.pack(fill="x")
            self.trail_years = tk.IntVar(value=20)
            ttk.Label(bar, text="Sun's path ± years:").pack(side="left")
            sp = ttk.Spinbox(bar, from_=0, to=100, increment=5, width=5,
                             textvariable=self.trail_years,
                             command=self.redraw)
            sp.pack(side="left")
            sp.bind("<Return>", lambda e: self.redraw())
            self.show_arrows = tk.BooleanVar(value=True)
            ttk.Checkbutton(bar, text="show each planet's pull (arrows)",
                            variable=self.show_arrows,
                            command=self.redraw).pack(side="left", padx=10)
            self.zoom_controls(bar, "bar")
            self.cv_bar = tk.Canvas(f2, bg=BG, highlightthickness=0)
            self.cv_bar.pack(fill="both", expand=True)

            # tab 3: timeline
            f3 = ttk.Frame(self.nb)
            self.nb.add(f3, text="Timeline")
            bar = ttk.Frame(f3, padding=3)
            bar.pack(fill="x")
            self.tl_years = tk.IntVar(value=60)
            ttk.Label(bar, text="± years:").pack(side="left")
            sp = ttk.Spinbox(bar, from_=5, to=500, increment=10, width=5,
                             textvariable=self.tl_years, command=self.redraw)
            sp.pack(side="left")
            sp.bind("<Return>", lambda e: self.redraw())
            ttk.Label(bar, text="   (click the graph to jump to that date)"
                      ).pack(side="left")
            self.cv_tl = tk.Canvas(f3, bg=BG, highlightthickness=0)
            self.cv_tl.pack(fill="both", expand=True)
            self.cv_tl.bind("<Button-1>", self.timeline_click)

            # tab 4: table
            f4 = ttk.Frame(self.nb)
            self.nb.add(f4, text="Table")
            cols = [("name", "Body", 70), ("r_ssb", "SSB au", 85),
                    ("r_sun", "Sun au", 85), ("r_earth", "Earth au", 80),
                    ("light", "light", 75), ("lon", "helio long.", 120),
                    ("ra", "RA", 80), ("dec", "Dec", 70),
                    ("elong", "elong.", 60), ("shift_km", "shift km", 95),
                    ("shift_ang", "shift \"", 75),
                    ("pull", "pull R☉", 75)]
            self.tree = ttk.Treeview(f4, columns=[c[0] for c in cols],
                                     show="headings", height=11)
            for key, title, w in cols:
                self.tree.heading(key, text=title)
                self.tree.column(key, width=w,
                                 anchor="w" if key == "name" else "e")
            self.tree.pack(fill="x", padx=4, pady=4)
            for name, col in COLOURS.items():
                self.tree.tag_configure(name, foreground=col if name not in
                                        ("Sun", "Saturn", "SSB", "Venus")
                                        else "#8a6d00")
            txt = (
                "SSB / Sun / Earth au: distance from the barycentre, the Sun's"
                " centre and the Earth (au = 149.6 million km).\n"
                "light time: how old the light you see from Earth is.   elong.:"
                " angle from the Sun as seen from Earth.\n"
                "shift km: distance from SSB minus distance from Sun - how"
                " much the planet's distance changes because the centre\n"
                "   is the barycentre instead of the Sun.  shift \": how"
                " much its direction changes (seen from the centre).\n"
                "pull R☉: how far this planet alone moves the Sun off the"
                " barycentre now (in solar radii, 1 R☉ = 695,700 km).\n"
                "'Earth' = Earth-Moon barycentre (Earth's centre is up to"
                " 4,700 km from it).  RA/Dec: J2000, geometric.")
            ttk.Label(f4, text=txt, justify="left", padding=6
                      ).pack(fill="x", anchor="w")
            self.offset_lbl = ttk.Label(f4, wraplength=1000, justify="left",
                                        padding=6, font=("TkDefaultFont", 11,
                                                         "bold"))
            self.offset_lbl.pack(fill="x", anchor="w")

            # tab 5: the whole universe at true scale (universe_view.py)
            f5 = ttk.Frame(self.nb)
            self.nb.add(f5, text="Universe (true scale)")
            try:
                import universe_view
                self.uview = universe_view.UniverseView(
                    self, f5, tk, ttk, sys.modules[__name__])
            except Exception as e:                     # data or module missing
                self.uview = None
                ttk.Label(f5, text="Universe view not available: %s" % e,
                          padding=20).pack()

            # --- status bar
            self.status = ttk.Label(root, padding=4, anchor="w")
            self.status.pack(fill="x")

            for cv in (self.cv_orb, self.cv_bar, self.cv_tl):
                cv.bind("<Configure>", lambda e: self.redraw())
            for key, cv in (("orb", self.cv_orb), ("bar", self.cv_bar)):
                cv.bind("<Button-4>", lambda e, k=key: self.zoom(k, 1.25, e.x, e.y))
                cv.bind("<Button-5>", lambda e, k=key: self.zoom(k, 0.8, e.x, e.y))
                cv.bind("<MouseWheel>", lambda e, k=key: self.zoom(
                    k, 1.25 if e.delta > 0 else 0.8, e.x, e.y))
                cv.bind("<ButtonPress-1>", lambda e: setattr(self, "_drag", (e.x, e.y)))
                cv.bind("<B1-Motion>", lambda e, k=key: self.drag(k, e.x, e.y))
                cv.bind("<Double-Button-1>", lambda e, k=key: self.zoom_reset(k))
            for keysym, f in (("plus", 1.25), ("KP_Add", 1.25), ("equal", 1.25),
                              ("minus", 0.8), ("KP_Subtract", 0.8)):
                root.bind("<%s>" % keysym, lambda e, f=f: self.key_zoom(f))
            self.tick()

        # ----- zoom (same factor in x and y: proportions stay true)
        ZOOM_MIN, ZOOM_MAX = 0.05, 200000.0

        def zoom_controls(self, bar, key):
            ttk.Label(bar, text="   Zoom:").pack(side="left")
            ttk.Button(bar, text="−", width=3,
                       command=lambda: self.zoom(key, 0.8)).pack(side="left")
            ttk.Button(bar, text="+", width=3,
                       command=lambda: self.zoom(key, 1.25)).pack(side="left")
            ttk.Button(bar, text="Reset", width=6,
                       command=lambda: self.zoom_reset(key)).pack(side="left")
            self.zoom_lbl[key] = ttk.Label(bar, text="×1", width=9)
            self.zoom_lbl[key].pack(side="left", padx=4)
            ttk.Label(bar, text="(wheel = zoom at pointer, drag = move, "
                      "double-click = reset)", foreground="#666"
                      ).pack(side="left")

        def zoom(self, key, f, x=None, y=None):
            cv = self.cv_orb if key == "orb" else self.cv_bar
            W, H = cv.winfo_width(), cv.winfo_height()
            z, px, py = self.view[key]
            nz = min(self.ZOOM_MAX, max(self.ZOOM_MIN, z * f))
            f = nz / z
            if x is None:
                x, y = W / 2, H / 2
            # keep the point under the pointer where it is
            ox, oy = W / 2 + px, H / 2 + py
            self.view[key] = [nz, x - (x - ox) * f - W / 2,
                              y - (y - oy) * f - H / 2]
            self.redraw()

        def zoom_reset(self, key):
            self.view[key] = [1.0, 0.0, 0.0]
            self.redraw()

        def drag(self, key, x, y):
            x0, y0 = getattr(self, "_drag", (x, y))
            self._drag = (x, y)
            self.view[key][1] += x - x0
            self.view[key][2] += y - y0
            self.redraw()

        def key_zoom(self, f):
            if str(self.root.focus_get()).endswith("entry"):
                return
            tab = self.nb.index(self.nb.select())
            if tab in (0, 1):
                self.zoom(("orb", "bar")[tab], f)
            elif tab == 4 and self.uview:
                self.uview.zoom(f)

        def show_zoom(self, key):
            z = self.view[key][0]
            self.zoom_lbl[key].config(
                text="×%s" % (("%.2f" % z) if z < 10 else format(round(z), ",")))

        @staticmethod
        def clipped_lines(cv, pts, lim, **kw):
            """polyline through (x, y) points, without parts far off screen"""
            run = []
            for x, y in pts:
                if abs(x) < lim and abs(y) < lim:
                    run.extend((x, y))
                    continue
                if len(run) >= 4:
                    cv.create_line(*run, **kw)
                run = []
            if len(run) >= 4:
                cv.create_line(*run, **kw)

        # ----- time control
        def included(self):
            return [p for p in PLANETS if self.include[p].get()]

        def set_from_entry(self):
            try:
                self.t = parse_date(self.date_var.get())
                self.live.set(False)
                self.redraw()
            except (ValueError, OverflowError) as e:
                self.status.config(text=str(e))

        def go_now(self):
            self.t = dt.datetime.now(UTC)
            self.redraw()

        def live_toggled(self):
            if self.live.get():
                self.go_now()

        def step(self, kind, n):
            self.live.set(False)
            try:
                if kind == "h":
                    self.t += dt.timedelta(hours=n)
                elif kind == "d":
                    self.t += dt.timedelta(days=n)
                elif kind == "m":
                    self.t = add_months(self.t, n)
                else:
                    self.t = add_months(self.t, 12 * n)
            except (ValueError, OverflowError):
                pass
            self.redraw()

        def toggle_play(self):
            self.playing = not self.playing
            self.play_btn.config(text="■ Stop" if self.playing else "▶ Play")
            if self.playing:
                self.live.set(False)
                self.play_frame()

        def play_frame(self):
            if not self.playing:
                return
            step = PLAY_STEPS.get(self.step_var.get(), dt.timedelta(days=10))
            try:
                self.t = (self.t + step if isinstance(step, dt.timedelta)
                          else add_months(self.t, step))
            except (ValueError, OverflowError):
                self.toggle_play()
                return
            self.redraw()
            self.root.after(60, self.play_frame)

        def tick(self):
            if self.live.get() and not self.playing:
                self.t = dt.datetime.now(UTC)
                self.redraw()
            self.root.after(5000, self.tick)

        # ----- drawing
        def redraw(self):
            if self.root.focus_get() is None or \
                    not str(self.root.focus_get()).endswith("entry"):
                self.date_var.set(self.t.strftime("%Y-%m-%d %H:%M:%S"))
            self.st = state(self.t, self.included())
            local = self.t.astimezone()
            km = norm(self.st["sun_off"]) * AU_KM
            self.status.config(text=(
                "%s UTC  (local %s)   JD %.3f   Sun-SSB: %s km = %.3f R☉%s"
                % (self.t.strftime("%Y-%m-%d %H:%M:%S"),
                   local.strftime("%H:%M %Z"), julian_day(self.t),
                   format(round(km), ","), km / R_SUN_KM,
                   accuracy_note(self.t))))
            tab = self.nb.index(self.nb.select())
            if tab == 4:
                if self.uview:
                    self.uview.draw(self.st)
                    if self.uview.layers["light"].get():
                        self.uview.animate()
                return
            [self.draw_orbits, self.draw_bary, self.draw_timeline,
             self.fill_table][tab]()

        @staticmethod
        def circle(cv, x, y, r, **kw):
            return cv.create_oval(x - r, y - r, x + r, y + r, **kw)

        def draw_orbits(self):
            cv = self.cv_orb
            cv.delete("all")
            W, H = cv.winfo_width(), cv.winfo_height()
            if W < 50:
                return
            z, panx, pany = self.view["orb"]
            self.show_zoom("orb")
            cx, cy, R = W / 2 + panx, H / 2 + pany, (min(W, H) / 2 - 25) * z
            LIM = 20 * max(W, H)
            rmax = {"Inner": 2.0, "Jupiter": 6.0, "Saturn": 11.0,
                    "All": 50.0}[self.span.get().split()[0]]
            mode = self.scale.get()

            def frac(r):
                if mode.startswith("true"):
                    return r / rmax
                if mode.startswith("square"):
                    return math.sqrt(r / rmax)
                return math.log10(1 + r / 0.05) / math.log10(1 + rmax / 0.05)

            frame = "geo" if self.centre.get() == "Earth" else "bary"
            pos = self.st[frame]
            origin = pos["Sun"] if self.centre.get() == "Sun" else ZERO
            shift = sub(pos["Sun"], self.st["hel"]["Sun"])   # helio -> frame

            def px(v):
                d = sub(v, origin)
                r = math.hypot(d[0], d[1])
                if r == 0:
                    return cx, cy
                k = frac(r) * R / r
                return cx + d[0] * k, cy - d[1] * k

            # distance rings
            for r in (0.5, 1, 2, 5, 10, 20, 30, 40):
                if r > rmax * 1.05:
                    break
                rr = frac(r) * R
                if rr > LIM:
                    continue
                cv.create_oval(cx - rr, cy - rr, cx + rr, cy + rr,
                               outline=GRID, dash=(2, 4))
                cv.create_text(cx + rr * 0.707 + 3, cy - rr * 0.707,
                               text="%g au" % r, fill="#56627e", anchor="w",
                               font=("TkDefaultFont", 8))
            cv.create_text(W - 8, cy, text="→ ♈ vernal equinox (0°)",
                           fill="#56627e", anchor="e",
                           font=("TkDefaultFont", 8))
            # orbits
            for p in PLANETS:
                pts = [px(add(v, shift))
                       for v in orbit_path(p, self.st["T"], 150 if z < 20 else 1500)]
                self.clipped_lines(cv, pts, LIM, fill=COLOURS[p], width=1,
                                   stipple="gray50")
            # lines from Earth
            if self.earth_lines.get():
                ex, ey = px(pos["Earth"])
                for p in ["Sun"] + PLANETS:
                    if p != "Earth":
                        x, y = px(pos[p])
                        cv.create_line(ex, ey, x, y, fill="#3a4766",
                                       dash=(3, 3))
            # SSB marker
            ssb = (ZERO if frame == "bary"
                   else sub(ZERO, self.st["bary"]["Earth"]))
            sx, sy = px(ssb)
            cv.create_line(sx - 6, sy, sx + 6, sy, fill="white")
            cv.create_line(sx, sy - 6, sx, sy + 6, fill="white")
            # bodies (coloured circles)
            linear = mode.startswith("true")
            for p in ["Sun"] + PLANETS:
                x, y = px(pos[p])
                # true size in the linear scale, once it is larger than the dot
                true_r = RADIUS_KM[p] / AU_KM / rmax * R if linear else 0
                r = min(max(SIZES[p], true_r), LIM)
                if abs(x) > LIM + r or abs(y) > LIM + r:
                    continue
                self.circle(cv, x, y, r, fill=COLOURS[p], outline="")
                if p == "Saturn":
                    k = r / SIZES[p]
                    cv.create_oval(x - 12 * k, y - 4 * k, x + 12 * k, y + 4 * k,
                                   outline=COLOURS[p])
                d = norm(sub(pos[p], origin))
                cv.create_text(x + r * 0.71 + 4, y - r * 0.71 - 2,
                               text="%s %.2f" % (p, d), fill=COLOURS[p],
                               anchor="w", font=("TkDefaultFont", 9))
            cv.create_text(8, 8, anchor="nw", fill=FG, justify="left",
                           font=("TkDefaultFont", 9), text=(
                               "View from above (north ecliptic pole).  "
                               "Centre: %s   (+ = barycentre)\n"
                               "Numbers = distance from the centre in au.  "
                               "Scale: %s, zoom ×%.3g%s" % (
                                   self.centre.get(), mode, z,
                                   " - bodies at true size once larger than"
                                   " their dot" if mode.startswith("true") else
                                   " - squeezed so all planets fit; "
                                   "switch to 'true' for real proportions")))

        def trail(self, years, include):
            key = (round(julian_day(self.t) / 15), years, tuple(include))
            if key not in self._trail_cache:
                self._trail_cache = {}
                pts = []
                n = max(2, int(years * 2 * 365.25 / 20))
                start = self.t - dt.timedelta(days=years * 365.25)
                for k in range(n + 1):
                    try:
                        t = start + dt.timedelta(days=20 * k)
                    except OverflowError:
                        continue
                    off, _ = sun_offset(centuries(t), include)
                    pts.append((t, off))
                self._trail_cache[key] = pts
            return self._trail_cache[key]

        def draw_bary(self):
            cv = self.cv_bar
            cv.delete("all")
            W, H = cv.winfo_width(), cv.winfo_height()
            if W < 50:
                return
            z, panx, pany = self.view["bar"]
            self.show_zoom("bar")
            cx, cy = W / 2 + panx, H / 2 + pany
            LIM = 20 * max(W, H)
            inc = self.included()
            k_rs = AU_KM / R_SUN_KM
            try:
                yrs = max(0, int(self.trail_years.get()))
            except (tk.TclError, ValueError):
                yrs = 20
            tr = self.trail(yrs, inc) if yrs else []
            off = self.st["sun_off"]
            extent = max([norm(o) * k_rs for _, o in tr] + [norm(off) * k_rs,
                                                           0.5]) + 1.2
            s = (min(W, H) / 2 - 30) / extent * z   # pixels per solar radius

            def px(v):
                return cx + v[0] * k_rs * s, cy - v[1] * k_rs * s

            # grid in solar radii
            for r in range(1, int(extent / min(z, 1)) + 1):
                if r * s > LIM:
                    break
                cv.create_oval(cx - r * s, cy - r * s, cx + r * s, cy + r * s,
                               outline=GRID, dash=(2, 4))
                cv.create_text(cx + r * s * 0.707 + 3, cy - r * s * 0.707,
                               text="%d R☉" % r, fill="#56627e", anchor="w",
                               font=("TkDefaultFont", 8))
            # directions to the planets (seen from the SSB), at the rim
            rim = min(W, H) / 2 - 12
            for p in PLANETS:
                b = self.st["bary"][p]
                a = math.atan2(b[1], b[0])
                x, y = W / 2 + rim * math.cos(a), H / 2 - rim * math.sin(a)
                self.circle(cv, x, y, max(3, SIZES[p] - 2), fill=COLOURS[p],
                            outline="")
                if p in ("Jupiter", "Saturn", "Uranus", "Neptune", "Earth"):
                    cv.create_text(x - 14 * math.cos(a), y + 14 * math.sin(a),
                                   text=p[:3], fill=COLOURS[p],
                                   font=("TkDefaultFont", 8))
            # trail of the Sun's centre
            if len(tr) > 1:
                self.clipped_lines(cv, [px(o) for _, o in tr], LIM,
                                   fill="#8a6d1f", width=1, smooth=True)
                last_year = None
                for t, o in tr:
                    if t.year % 5 == 0 and t.year != last_year:
                        last_year = t.year
                        x, y = px(o)
                        self.circle(cv, x, y, 2, fill="#c9a23a", outline="")
                        cv.create_text(x + 4, y - 6, text=str(t.year),
                                       fill="#a98a35", anchor="w",
                                       font=("TkDefaultFont", 8))
            # the Sun itself, true size
            x, y = px(off)
            if s < LIM:
                cv.create_oval(x - s, y - s, x + s, y + s,
                               outline=COLOURS["Sun"], width=2,
                               fill="#3a2f08", stipple="gray25")
            self.circle(cv, x, y, 3, fill=COLOURS["Sun"], outline="")
            # each planet's pull, tip to tail, ending at the Sun's centre
            if self.show_arrows.get():
                start = ZERO
                order = sorted(self.st["contrib"].items(),
                               key=lambda kv: -norm(kv[1]))
                for p, v in order:
                    end = add(start, v)
                    x0, y0 = px(start)
                    x1, y1 = px(end)
                    if math.hypot(x1 - x0, y1 - y0) > 1.5:
                        cv.create_line(x0, y0, x1, y1, fill=COLOURS[p],
                                       width=2, arrow="last")
                        if math.hypot(x1 - x0, y1 - y0) > 25:
                            cv.create_text((x0 + x1) / 2 + 8, (y0 + y1) / 2,
                                           text=p, fill=COLOURS[p],
                                           anchor="w",
                                           font=("TkDefaultFont", 9, "bold"))
                    start = end
            # SSB
            cv.create_line(cx - 9, cy, cx + 9, cy, fill="white", width=2)
            cv.create_line(cx, cy - 9, cx, cy + 9, fill="white", width=2)
            cv.create_text(cx + 6, cy + 12, text="SSB", fill="white",
                           anchor="w", font=("TkDefaultFont", 9))
            lines = [describe_offset(self.st), "",
                     "Pull of each planet on the Sun now (solar radii):"]
            for p, v in sorted(self.st["contrib"].items(),
                               key=lambda kv: -norm(kv[1])):
                if norm(v) * k_rs >= 0.0005:
                    lines.append("  %-8s %6.3f R☉ = %9s km" % (
                        p, norm(v) * k_rs, format(round(norm(v) * AU_KM),
                                                  ",")))
            cv.create_text(8, 8, anchor="nw", fill=FG, justify="left",
                           width=W * 0.42,
                           font=("TkFixedFont", 9), text="\n".join(lines))
            cv.create_text(8, H - 8, anchor="sw", fill="#8b97b3",
                           justify="left", font=("TkDefaultFont", 9), text=(
                               "+ = barycentre, yellow ring = the Sun at true"
                               " size, gold line = path of the Sun's centre.\n"
                               "Arrows: each planet pulls the Sun to the"
                               " opposite side of the barycentre;"
                               " added tip to tail they end at the Sun's"
                               " centre.\n"
                               "Dots at the edge show the direction of each"
                               " planet from the barycentre."))

        def draw_timeline(self):
            cv = self.cv_tl
            cv.delete("all")
            W, H = cv.winfo_width(), cv.winfo_height()
            if W < 100:
                return
            try:
                yrs = max(1, int(self.tl_years.get()))
            except (tk.TclError, ValueError):
                yrs = 60
            inc = self.included()
            key = (self.t.year, yrs, tuple(inc))
            if key not in self._timeline_cache:
                self._timeline_cache = {}
                t0 = dt.datetime(max(1, self.t.year - yrs), 1, 1, tzinfo=UTC)
                t1 = dt.datetime(min(9998, self.t.year + yrs + 1), 1, 1,
                                 tzinfo=UTC)
                n = 900
                stepd = (t1 - t0).total_seconds() / 86400 / n
                series = []
                for k in range(n + 1):
                    t = t0 + dt.timedelta(days=stepd * k)
                    T = centuries(t)
                    hel = {p: helio(p, T) for p in PLANETS}
                    tot, _ = sun_offset(T, inc, hel)
                    jup, _ = sun_offset(T, ["Jupiter"], hel)
                    js, _ = sun_offset(T, ["Jupiter", "Saturn"], hel)
                    series.append((t, norm(tot), norm(jup), norm(js)))
                self._timeline_cache[key] = (t0, t1, series)
            t0, t1, series = self._timeline_cache[key]
            k_rs = AU_KM / R_SUN_KM
            ymax = max(2.5, max(max(s[1:]) for s in series) * k_rs * 1.08)
            L, Rr, Tp, B = 60, 20, 40, 45
            self.tl_geom = (t0, t1, L, W - Rr)

            def X(t):
                return L + (t - t0).total_seconds() / \
                    (t1 - t0).total_seconds() * (W - L - Rr)

            def Y(v):
                return H - B - v / ymax * (H - B - Tp)

            for r in range(0, int(ymax) + 1):
                y = Y(r)
                cv.create_line(L, y, W - Rr, y, fill=GRID)
                cv.create_text(L - 6, y, text="%d R☉" % r, fill="#8b97b3",
                               anchor="e", font=("TkDefaultFont", 8))
            y = Y(1)
            cv.create_line(L, y, W - Rr, y, fill="#8a6d1f", dash=(4, 3))
            cv.create_text(W - Rr - 4, y - 8, text="Sun's surface",
                           fill="#c9a23a", anchor="e",
                           font=("TkDefaultFont", 8))
            span = t1.year - t0.year
            tick = next(s for s in (1, 2, 5, 10, 20, 50, 100, 200, 500)
                        if span / s <= 14)
            for yr in range((t0.year // tick + 1) * tick, t1.year + 1, tick):
                x = X(dt.datetime(yr, 1, 1, tzinfo=UTC))
                cv.create_line(x, Tp, x, H - B, fill=GRID)
                cv.create_text(x, H - B + 12, text=str(yr), fill="#8b97b3",
                               font=("TkDefaultFont", 8))
            for idx, col, wdt, lbl in ((2, COLOURS["Jupiter"], 1,
                                        "Jupiter only"),
                                       (3, "#9fd37a", 1, "Jupiter + Saturn"),
                                       (1, "white", 2, "chosen planets")):
                pts = []
                for s in series:
                    pts.extend((X(s[0]), Y(s[idx] * k_rs)))
                cv.create_line(*pts, fill=col, width=wdt)
            x = X(self.t)
            cv.create_line(x, Tp, x, H - B, fill="#ff6b6b", width=1)
            v = norm(self.st["sun_off"]) * k_rs
            self.circle(cv, x, Y(v), 4, fill="#ff6b6b", outline="")
            cv.create_text(x + 6, Y(v) - 10, text="%.3f R☉" % v,
                           fill="#ff6b6b", anchor="w",
                           font=("TkDefaultFont", 9, "bold"))
            cv.create_text(L, 12, anchor="nw", fill=FG,
                           font=("TkDefaultFont", 9), text=(
                               "Distance of the Sun's centre from the"
                               " barycentre.   White: chosen planets   "
                               "Orange: Jupiter alone (12-year wobble)   "
                               "Green: Jupiter + Saturn (~20-year beat)"))

        def timeline_click(self, ev):
            if not hasattr(self, "tl_geom"):
                return
            t0, t1, x0, x1 = self.tl_geom
            f = min(1, max(0, (ev.x - x0) / (x1 - x0)))
            self.t = t0 + (t1 - t0) * f
            self.live.set(False)
            self.redraw()

        def fill_table(self):
            self.tree.delete(*self.tree.get_children())
            for r in rows(self.st):
                def g(v, f):
                    return f % v if v == v else "-"
                self.tree.insert("", "end", tags=(r["name"],), values=(
                    r["name"], "%.6f" % r["r_ssb"], "%.6f" % r["r_sun"],
                    "%.5f" % r["r_earth"],
                    "%.1f min" % r["light_min"] if r["name"] != "Earth"
                    else "-",
                    fmt_lon(r["lon"]),
                    fmt_ra(r["ra"]) if r["ra"] == r["ra"] else "-",
                    fmt_dec(r["dec"]) if r["dec"] == r["dec"] else "-",
                    g(r["elong"], "%.1f°"),
                    format(round(r["shift_km"]), ","),
                    g(r["shift_ang"], "%.1f\""), g(r["pull_rs"], "%.4f")))
            self.offset_lbl.config(text=describe_offset(self.st)
                                   + accuracy_note(self.t))

    root = tk.Tk()
    try:
        ttk.Style(root).theme_use("clam")
    except tk.TclError:
        pass
    App(root)
    root.mainloop()


def main():
    ap = argparse.ArgumentParser(
        description="Sun and planets around the Solar System barycentre.")
    ap.add_argument("date", nargs="?", default="now",
                    help='UTC date/time, e.g. "2026-12-24 18:00" (default now)')
    ap.add_argument("--cli", action="store_true",
                    help="print a table instead of opening the window")
    ap.add_argument("--track", nargs=2, metavar=("FROM", "TO"),
                    help="CSV of the Sun-SSB offset between two dates")
    ap.add_argument("--step", type=float, default=30,
                    help="days between --track rows (default 30)")
    a = ap.parse_args()
    try:
        if a.track:
            print_track(parse_date(a.track[0]), parse_date(a.track[1]),
                        a.step)
            return
        t = parse_date(a.date)
    except ValueError as e:
        sys.exit("solarbary: %s" % e)
    if a.cli or not (os.environ.get("DISPLAY")
                     or os.environ.get("WAYLAND_DISPLAY")):
        print_cli(t)
    else:
        run_gui(t, live=(a.date.lower() == "now"))


if __name__ == "__main__":
    main()
