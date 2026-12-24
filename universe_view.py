# -*- coding: utf-8 -*-
"""
The "Universe" tab of solarbary: one map at TRUE proportions that zooms from
the moons of Mars out to the Milky Way.  Simple graphics: coloured circles,
dots and thin lines.  Data and physics: universe.py.

Mouse: wheel = zoom at the pointer (Shift+wheel = 4x faster), drag = move,
click = show facts about an object, double-click or right-click = centre on it.
"""
import datetime as dt
import math
import time

import universe as U

BG, FG, DIM = "#05070d", "#dfe6f0", "#56627e"
GROUP_COLOURS = {"main belt": "#8d7f6a", "Jupiter trojans": "#b08f5a",
                 "centaurs": "#7aa0a0", "Kuiper belt": "#6f86b5",
                 "near-Earth": "#d08a6a"}
KIND_COLOURS = {"dwarf planet": "#c9b8a6", "asteroid": "#a89a86",
                "Jupiter trojan": "#c8a46e", "centaur": "#8fc0c0",
                "Kuiper belt": "#9fb0d8", "detached object": "#c79ad8",
                "scattered disc": "#b99ad8", "comet": "#7fe0ff",
                "interstellar": "#ff7fd0"}
MOON_COLOUR = "#c8c8c0"
CRAFT_COLOUR = "#7dff8a"
LIGHT_COLOUR = "#ffe9a0"
SATURN_POLE = (40.589, 83.537)          # RA, Dec of Saturn's north pole (IAU)
SATURN_RINGS_KM = (74_658, 136_775)     # C ring inner edge, A ring outer edge
PRESETS = [  # label, view width in au
    ("Phobos & Deimos (Mars)", 0.0004, "Mars"),
    ("Earth & Moon", 0.009, "Earth"),
    ("Jupiter's big moons", 0.03, "Jupiter"),
    ("Saturn's moons", 0.06, "Saturn"),
    ("Inner planets (4 au)", 4.2, "Sun"),
    ("Asteroid belt (8 au)", 8.0, "Sun"),
    ("All planets (70 au)", 70.0, "Sun"),
    ("Kuiper belt (130 au)", 130.0, "Sun"),
    ("Heliosphere & Voyagers (400 au)", 400.0, "Sun"),
    ("Oort cloud (250,000 au)", 250_000.0, "Sun"),
    ("Nearest stars (25 ly)", 25 * U.LY_AU, "Sun"),
    ("Neighbourhood (300 ly)", 300 * U.LY_AU, "Sun"),
    ("Stars in the catalogue (6,000 ly)", 6000 * U.LY_AU, "Sun"),
    ("Milky Way (130,000 ly)", 130_000 * U.LY_AU, "Sun"),
    ("Local Group (6 million ly)", 6.0e6 * U.LY_AU, "Sun"),
]
NICE_SECONDS = ([m * 10 ** e for e in range(-4, 2) for m in (1, 2, 5)]
                + [60, 120, 300, 600, 900, 1800, 3600, 7200, 21600, 43200,
                   86400, 2 * 86400, 5 * 86400, 10 * 86400, 30 * 86400]
                + [y * 365.25 * 86400 for y in (0.25, 0.5, 1, 2, 5, 10, 20, 50, 100,
                                                 200, 500, 1000, 2000, 5000, 10_000,
                                                 20_000, 50_000, 100_000, 200_000,
                                                 500_000, 1e6, 2e6, 5e6)])


def fmt_seconds(s):
    if s < 1:
        return "%g ms" % round(s * 1000, 3)
    if s < 60:
        return "%g s" % round(s, 3)
    if s < 3600:
        return "%g min" % round(s / 60, 2)
    if s < 86400:
        return "%g h" % round(s / 3600, 2)
    if s < 365.25 * 86400 * 0.9:
        d = round(s / 86400, 1)
        return "%g day%s" % (d, "" if d == 1 else "s")
    y = s / (365.25 * 86400)
    if y >= 1e6:
        return "%g million years" % round(y / 1e6, 2)
    y = round(y, 2)
    return "%g year%s" % (y, "" if y == 1 else "s")


def fmt_dist(au):
    km = au * U.AU_KM
    if km < 1e6:
        return "%s km" % format(round(km), ",")
    if au < 2000:
        return "%s au (%s million km)" % (("%.4g" % au), format(round(km / 1e6), ","))
    ly = au / U.LY_AU
    if ly < 0.1:
        return "%s au (%.3f ly)" % (format(round(au), ","), ly)
    if ly < 1e5:
        return "%s light-years" % ("%.4g" % ly if ly < 100 else format(round(ly), ","))
    return "%s million light-years" % ("%.3g" % (ly / 1e6))


def light_time(au):
    return fmt_seconds(au / U.C_AU_S)


def star_rgb(ci):
    """rough colour from the B-V index"""
    ci = max(-0.4, min(2.0, ci))
    if ci < 0.0:
        return "#9bb0ff"
    if ci < 0.3:
        return "#cad7ff"
    if ci < 0.6:
        return "#f8f7ff"
    if ci < 0.8:
        return "#fff4ea"
    if ci < 1.1:
        return "#ffe2b4"
    if ci < 1.5:
        return "#ffc78f"
    return "#ffa35c"


class UniverseView:
    def __init__(self, app, parent, tk, ttk, sb):
        self.app, self.tk, self.sb = app, tk, sb
        self.uni = None
        self.s = None                     # pixels per au
        self.pan = [0.0, 0.0]
        self.objects = {}                 # name -> dict(pos, kind, ...)
        self.drawn = []                   # (x, y, name) for clicks
        self.selected = None
        self._path_cache = {}
        self._geom = None
        self._anim_on = False

        bar = ttk.Frame(parent, padding=3)
        bar.pack(fill="x")
        self.centre = tk.StringVar(value="Sun")
        ttk.Label(bar, text="Centre:").pack(side="left")
        self.centre_cb = ttk.Combobox(bar, textvariable=self.centre, width=22)
        self.centre_cb.pack(side="left")
        self.centre_cb.bind("<<ComboboxSelected>>", lambda e: self.recentre())
        self.centre_cb.bind("<Return>", lambda e: self.recentre())
        ttk.Label(bar, text="  Go to:").pack(side="left")
        self.preset = tk.StringVar(value="")
        cb = ttk.Combobox(bar, textvariable=self.preset, state="readonly", width=30,
                          values=[p[0] for p in PRESETS])
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self.go_preset())
        ttk.Label(bar, text="  Zoom:").pack(side="left")
        ttk.Button(bar, text="−", width=3, command=lambda: self.zoom(0.5)).pack(side="left")
        ttk.Button(bar, text="+", width=3, command=lambda: self.zoom(2.0)).pack(side="left")
        ttk.Label(bar, text="  Plane:").pack(side="left")
        self.plane = tk.StringVar(value="Solar System (ecliptic)")
        cb = ttk.Combobox(bar, textvariable=self.plane, state="readonly", width=22,
                          values=["Solar System (ecliptic)", "Milky Way (galactic)"])
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self.redraw())

        bar2 = ttk.Frame(parent, padding=(3, 0, 3, 3))
        bar2.pack(fill="x")
        self.layers = {}
        for key, label, on in (("moons", "Moons", True), ("small", "Comets & asteroids", True),
                               ("belts", "Belts (14,300 objects)", True),
                               ("craft", "Spacecraft", True), ("stars", "Stars (109,402)", True),
                               ("galaxy", "Milky Way", True), ("orbits", "Orbits", True),
                               ("labels", "Names", True),
                               ("light", "Light from Sun & stars (speed c)", False)):
            v = tk.BooleanVar(value=on)
            self.layers[key] = v
            ttk.Checkbutton(bar2, text=label, variable=v,
                            command=self.layer_changed).pack(side="left", padx=(0, 8))

        self.cv = tk.Canvas(parent, bg=BG, highlightthickness=0, cursor="crosshair")
        self.cv.pack(fill="both", expand=True)
        self.info = ttk.Label(parent, padding=4, anchor="w", justify="left",
                              font=("TkDefaultFont", 9))
        self.info.pack(fill="x")
        cv = self.cv
        cv.bind("<Configure>", lambda e: self.redraw())
        cv.bind("<Button-4>", lambda e: self.zoom(4.0 if e.state & 1 else 1.25, e.x, e.y))
        cv.bind("<Button-5>", lambda e: self.zoom(0.25 if e.state & 1 else 0.8, e.x, e.y))
        cv.bind("<MouseWheel>", lambda e: self.zoom(
            (4.0 if e.state & 1 else 1.25) if e.delta > 0 else (0.25 if e.state & 1 else 0.8),
            e.x, e.y))
        cv.bind("<ButtonPress-1>", self.press)
        cv.bind("<B1-Motion>", self.motion)
        cv.bind("<ButtonRelease-1>", self.release)
        cv.bind("<Double-Button-1>", lambda e: self.centre_at(e.x, e.y))
        cv.bind("<Button-3>", lambda e: self.centre_at(e.x, e.y))

    # ------------------------------------------------------------ controls
    def visible(self):
        return str(self.app.nb.select()) == str(self.cv.master)

    def load(self):
        if self.uni is None:
            self.uni = U.Universe()
            names = (["Sun", "SSB"] + self.sb.PLANETS + ["Moon"]
                     + [m["name"] for m in self.uni.moons]
                     + [b["name"] for b in self.uni.small]
                     + [c["name"] for c in self.uni.craft]
                     + ["Galactic centre (Sgr A*)"]
                     + [n for n, _, _, _ in U.NEIGHBOURS]
                     + sorted({v[0] for k, v in self.uni.star_names.items() if v[1]}))
            self.centre_cb.config(values=names)

    def zoom(self, f, x=None, y=None):
        if not self.s:
            return
        W, H = self.cv.winfo_width(), self.cv.winfo_height()
        ns = min(1e13, max(1e-12, self.s * f))
        f = ns / self.s
        if x is None:
            x, y = W / 2, H / 2
        ox, oy = W / 2 + self.pan[0], H / 2 + self.pan[1]
        self.pan = [x - (x - ox) * f - W / 2, y - (y - oy) * f - H / 2]
        self.s = ns
        self.redraw()

    def press(self, e):
        self._press = (e.x, e.y)
        self._drag = (e.x, e.y)

    def motion(self, e):
        x0, y0 = getattr(self, "_drag", (e.x, e.y))
        self._drag = (e.x, e.y)
        self.pan[0] += e.x - x0
        self.pan[1] += e.y - y0
        self.redraw()

    def release(self, e):
        px, py = getattr(self, "_press", (e.x, e.y))
        if abs(e.x - px) + abs(e.y - py) < 4:
            name = self.pick(e.x, e.y)
            self.selected = name
            self.redraw()

    def pick(self, x, y):
        best, bd = None, 14.0
        for ox, oy, name in self.drawn:
            d = math.hypot(ox - x, oy - y)
            if d < bd:
                best, bd = name, d
        return best

    def centre_at(self, x, y):
        name = self.pick(x, y)
        if name:
            self.centre.set(name)
            self.selected = name
            self.pan = [0.0, 0.0]
            self.redraw()

    def recentre(self):
        want = self.centre.get().strip().lower()
        if want and self.uni is not None and not self.find(want):
            for k, v in self.uni.star_names.items():      # any catalogued star
                if v[0].lower() == want or v[0].lower().startswith(want):
                    self.centre.set(v[0])
                    break
        self.selected = self.centre.get()
        self.pan = [0.0, 0.0]
        self.redraw()

    def go_preset(self):
        for label, width, centre in PRESETS:
            if label == self.preset.get():
                self.s = max(200, self.cv.winfo_width()) / width
                self.centre.set(centre)
                self.pan = [0.0, 0.0]
                self.redraw()
                return

    def layer_changed(self):
        self.redraw()
        if self.layers["light"].get():
            self.animate()

    def redraw(self):
        self.app.redraw()

    # ------------------------------------------------------------ positions
    def build_objects(self, st, jd):
        u, sb = self.uni, self.sb
        obj = {}
        sun = st["bary"]["Sun"]
        add = sb.add

        def put(name, pos, kind, colour, radius_km=None, **kw):
            d = {"pos": pos, "kind": kind, "colour": colour, "radius_km": radius_km}
            d.update(kw)
            obj[name] = d

        put("Sun", sun, "star", sb.COLOURS["Sun"], sb.RADIUS_KM["Sun"])
        put("SSB", (0.0, 0.0, 0.0), "barycentre", "#ffffff", parent="Sun",
            note="Solar System barycentre: the Sun and all planets circle it")
        moon_geo = U.moon_geocentric(jd)
        mu = 1.0 / (1.0 + U.MOON_EARTH_RATIO)
        emb = st["bary"]["Earth"]
        for p in sb.PLANETS:
            pos = st["bary"][p]
            if p == "Earth":
                pos = sb.sub(emb, sb.mul(moon_geo, mu))
            put(p, pos, "planet", sb.COLOURS[p], sb.RADIUS_KM[p])
        put("Moon", add(emb, sb.mul(moon_geo, 1 - mu)), "moon", MOON_COLOUR, 1737.4,
            parent="Earth", rel=moon_geo)
        put("Earth-Moon barycentre", emb, "barycentre", "#ffffff", parent="Earth",
            short="Earth-Moon barycentre (inside Earth)",
            note="the Earth and the Moon both circle this point, %s km from"
                 " Earth's centre" % format(round(sb.norm(moon_geo) * mu * U.AU_KM), ","))
        put("Pluto-Charon barycentre", st["bary"]["Pluto"], "barycentre", "#ffffff",
            parent="Pluto", short="Pluto-Charon barycentre (outside Pluto!)",
            note="Pluto and Charon both circle this point in space, between them")
        for m in u.moons:
            rel = u.moon_rel(m, jd)
            base = st["bary"][m["planet"]]
            if m["name"] == "Pluto (body)":
                obj["Pluto"]["pos"] = add(base, rel)       # Pluto itself
                obj["Pluto"]["note"] = ("Pluto and Charon both circle a point %s km"
                                        " from Pluto's centre - outside Pluto" %
                                        format(round(m["a_km"]), ","))
                continue
            put(m["name"], add(base, rel), "moon", MOON_COLOUR, m["radius_km"],
                parent=m["planet"], rel=rel, src=m)
        for b in u.small:
            put(b["name"], add(sun, b["orbit"].rel(jd)), b["kind"],
                KIND_COLOURS.get(b["kind"], "#cccccc"), b["radius_km"], src=b)
        for c in u.craft:
            p, note = u.craft_at(c, jd)
            if p is not None:
                put(c["name"], add(sun, p), "spacecraft", CRAFT_COLOUR, None, src=c,
                    note=(c["note"] + ("; " + note if note else "")))
        gc = U.gal_xy_to_ecl(U.R0_PC, 0.0)
        put("Galactic centre (Sgr A*)", add(sun, gc), "black hole", "#ff9b6a", None,
            note="4.3 million solar masses")
        for n, l, b, d in U.NEIGHBOURS:
            put(n, add(sun, U.gal_lbd_to_ecl(l, b, d * 1000 * U.PC_AU)), "galaxy",
                "#c7b6ff", None)
        return obj

    def find(self, name):
        """position of any object or catalogued star (lower-case name ok)"""
        if name in self.objects:
            return self.objects[name]["pos"]
        low = name.lower()
        for k, v in self.objects.items():
            if k.lower() == low:
                return v["pos"]
        u = self.uni
        if u and u.star_count:
            for k, v in u.star_names.items():
                if v[0].lower() == low:
                    sp = u.star_positions(self.year)
                    sun = self.objects["Sun"]["pos"]
                    return (sun[0] + sp[3 * k], sun[1] + sp[3 * k + 1], sun[2] + sp[3 * k + 2])
        return None

    # ------------------------------------------------------------ drawing
    def draw(self, st):
        self.load()
        cv, sb = self.cv, self.sb
        cv.delete("all")
        W, H = cv.winfo_width(), cv.winfo_height()
        if W < 50:
            return
        if self.s is None:
            self.s = min(W, H) / 70.0                   # first view: all planets
        t = st["t"]
        jd = sb.julian_day(t) + sb.DELTA_T_S / 86400.0
        self.year = 2000.0 + (jd - 2451545.0) / 365.25
        self.objects = self.build_objects(st, jd)
        centre = self.find(self.centre.get()) or self.objects["Sun"]["pos"]
        R = U.ECL_TO_GAL if self.plane.get().startswith("Milky") else U.IDENTITY
        s, cx, cy = self.s, W / 2 + self.pan[0], H / 2 + self.pan[1]
        LIM = 30 * max(W, H)
        r00, r01, r02 = R[0]
        r10, r11, r12 = R[1]
        c0, c1, c2 = centre

        def P(v):
            d0, d1, d2 = v[0] - c0, v[1] - c1, v[2] - c2
            return (cx + s * (r00 * d0 + r01 * d1 + r02 * d2),
                    cy - s * (r10 * d0 + r11 * d1 + r12 * d2))

        self.P, self._geom = P, (s, cx, cy, W, H)
        self.drawn = []
        view_au = math.hypot(W, H) / 2 / s             # half-diagonal in au
        L = self.layers
        labels = L["labels"].get()
        sun = self.objects["Sun"]["pos"]
        sun_dist = sb.norm(sb.sub(centre, sun))

        def on(x, y, m=0):
            return -m <= x <= W + m and -m <= y <= H + m

        def line(pts, **kw):
            """polyline, each segment clipped to a box a little larger than
            the window (Liang-Barsky), so far-off points never break it"""
            run = []
            lo_x, hi_x, lo_y, hi_y = -W, 2 * W, -H, 2 * H
            for k in range(1, len(pts)):
                (x0, y0), (x1, y1) = pts[k - 1], pts[k]
                dx, dy = x1 - x0, y1 - y0
                t0, t1 = 0.0, 1.0
                ok = True
                for p_, q_ in ((-dx, x0 - lo_x), (dx, hi_x - x0), (-dy, y0 - lo_y), (dy, hi_y - y0)):
                    if p_ == 0:
                        if q_ < 0:
                            ok = False
                            break
                    else:
                        r_ = q_ / p_
                        if p_ < 0:
                            t0 = max(t0, r_)
                        else:
                            t1 = min(t1, r_)
                        if t0 > t1:
                            ok = False
                            break
                if not ok:
                    if len(run) >= 4:
                        cv.create_line(*run, **kw)
                    run = []
                    continue
                ax, ay = x0 + t0 * dx, y0 + t0 * dy
                bx, by = x0 + t1 * dx, y0 + t1 * dy
                if run and (t0 > 0 or abs(run[-2] - ax) + abs(run[-1] - ay) > 0.5):
                    if len(run) >= 4:
                        cv.create_line(*run, **kw)
                    run = []
                if not run:
                    run = [ax, ay]
                run.extend((bx, by))
                if t1 < 1:
                    if len(run) >= 4:
                        cv.create_line(*run, **kw)
                    run = []
            if len(run) >= 4:
                cv.create_line(*run, **kw)

        def ring(pos, r_au, **kw):
            x, y = P(pos)
            r = r_au * s
            if r < 2 or r > LIM or not on(x, y, r):
                return None
            if math.hypot(max(abs(x - W / 2) - W / 2, 0), max(abs(y - H / 2) - H / 2, 0)) > r:
                return None
            if math.hypot(W, H) + math.hypot(x - W / 2, y - H / 2) < r:   # screen inside
                return None
            self.big_circle(x, y, r, **kw)
            return x, y, r

        def flat_circle(pos, r_au, n=180, **kw):
            """circle in the ecliptic plane (a belt edge), projected"""
            if r_au * s < 3:
                return
            pts = [P((pos[0] + r_au * math.cos(2 * math.pi * k / n),
                      pos[1] + r_au * math.sin(2 * math.pi * k / n), pos[2]))
                   for k in range(n + 1)]
            line(pts, **kw)

        # --- Milky Way sketch
        if L["galaxy"].get() and view_au > 300 * U.LY_AU:
            for kind, name, pts in self.galaxy_shapes():
                xy = [P(sb.add(sun, p)) for p in pts]
                if kind == "arm":
                    line(xy, fill="#3f4d7a", width=max(2, min(14, 800 * U.PC_AU * s)),
                         capstyle="round", smooth=True)
                    if labels and 15000 * U.PC_AU * s > 150:
                        mx, my = xy[len(xy) // 2]
                        if on(mx, my):
                            cv.create_text(mx, my, text=name, fill="#7d8cc0",
                                           font=("TkDefaultFont", 8))
                elif kind == "disc":
                    line(xy, fill="#2a3150", dash=(3, 5))
                elif kind == "sunorbit":
                    line(xy, fill="#5a4a1f", dash=(2, 6))
                elif kind == "bar":
                    line(xy, fill="#5a5f8a", width=max(3, min(30, 1500 * U.PC_AU * s)),
                         capstyle="round")
            if labels and 15000 * U.PC_AU * s > 150:
                x, y = P(self.objects["Galactic centre (Sgr A*)"]["pos"])
                if on(x, y):
                    cv.create_text(x, y + 14, text="Milky Way disc ~100,000 ly",
                                   fill="#7d8cc0", font=("TkDefaultFont", 8))

        # --- stars
        star_hits = []
        if L["stars"].get() and self.uni.star_count and view_au + sun_dist > 50_000:
            star_hits = self.draw_stars(P, W, H, sun, labels)

        # --- Sun's surroundings: Oort cloud, heliopause
        if L["belts"].get():
            for r_au, txt, dash in ((2_000, "inner Oort cloud ~2,000 au (estimated)", (2, 6)),
                                    (100_000, "outer Oort cloud ~100,000 au = 1.6 ly (estimated)", (2, 6)),
                                    (120, "heliopause ~120 au (Voyager 1: 121.6 au, 2012)", (4, 4)),
                                    (90, "termination shock ~90 au", (1, 5))):
                got = ring(sun, r_au, outline="#33405f", dash=dash)
                if got and labels:
                    x, y, r = got
                    tx, ty = x + r * 0.71, y - r * 0.71
                    if on(tx, ty):
                        cv.create_text(tx + 4, ty, text=txt, fill=DIM, anchor="w",
                                       font=("TkDefaultFont", 8))
            for r1, r2, txt in ((2.06, 3.27, "main asteroid belt 2.1-3.3 au"),
                                (30.0, 50.0, "Kuiper belt 30-50 au")):
                for r_au in (r1, r2):
                    flat_circle(sun, r_au, fill="#3a3a30" if r1 < 10 else "#2d3654",
                                dash=(2, 3))
                if labels and 12 < r2 * s < LIM:
                    x, y = P((sun[0], sun[1] - r2, sun[2]))
                    if on(x, y):
                        cv.create_text(x, y + 10, text=txt, fill=DIM,
                                       font=("TkDefaultFont", 8))
            self.draw_belt_dots(P, jd, W, H, sun)

        # --- orbits
        if L["orbits"].get():
            self.draw_orbits(P, st, line, W, H)

        # --- bodies
        self.draw_bodies(P, W, H, LIM, labels)

        # --- selection ring
        if self.selected and self.selected in self.objects:
            x, y = P(self.objects[self.selected]["pos"])
            if on(x, y, 20):
                cv.create_oval(x - 11, y - 11, x + 11, y + 11, outline="#ff6b6b", width=2)

        # --- light
        self.light_sources = [("Sun", sun)] + star_hits[:8]
        if L["light"].get():
            self.draw_light(t.timestamp())

        self.draw_scale(W, H, view_au)
        self.show_info(st)

    def galaxy_shapes(self):
        if "galaxy" not in self._path_cache:
            self._path_cache["galaxy"] = U.galaxy_shapes()
        return self._path_cache["galaxy"]

    def draw_stars(self, P, W, H, sun, labels):
        cv, u = self.cv, self.uni
        sp = u.star_positions(self.year)
        s, cx, cy = self._geom[0], self._geom[1], self._geom[2]
        hits = []
        shown = 0
        named = 0
        st = u.stars
        # one fast loop: only stars on screen
        x0, y0 = P(sun)
        R = U.ECL_TO_GAL if self.plane.get().startswith("Milky") else U.IDENTITY
        r00, r01, r02 = R[0]
        r10, r11, r12 = R[1]
        for k in range(u.star_count):
            a, b, c = sp[3 * k], sp[3 * k + 1], sp[3 * k + 2]
            x = x0 + s * (r00 * a + r01 * b + r02 * c)
            if x < -5 or x > W + 5:
                continue
            y = y0 - s * (r10 * a + r11 * b + r12 * c)
            if y < -5 or y > H + 5:
                continue
            if shown >= 7000:
                continue
            shown += 1
            am, ci = st[8 * k + 6], st[8 * k + 7]
            r = max(0.8, min(4.0, 2.8 - 0.22 * am))
            col = star_rgb(ci)
            cv.create_oval(x - r, y - r, x + r, y + r, fill=col, outline="")
            name = u.star_names.get(k)
            self.drawn.append((x, y, "*" + str(k)))
            if name and name[1]:
                hits.append((name[0], (sun[0] + a, sun[1] + b, sun[2] + c)))
            if name:
                if labels and named < 70 and (name[1] or shown < 40):
                    named += 1
                    cv.create_text(x + r + 3, y - r - 2, text=name[0], anchor="w",
                                   fill="#9fb0d0", font=("TkDefaultFont", 8))
        self.star_shown = shown
        return hits

    def draw_belt_dots(self, P, jd, W, H, sun):
        u, cv = self.uni, self.cv
        s = self._geom[0]
        if 50 * s < 1.5 or 2.0 * s > 20 * max(W, H):      # all in 1 px, or far off
            return
        pts = u.belt_positions(jd)
        size = 1 if s < 150 else 1.5
        groups = u.belt_groups
        for g, x, y, z in pts:
            sx, sy = P((sun[0] + x, sun[1] + y, sun[2] + z))
            if 0 <= sx <= W and 0 <= sy <= H:
                cv.create_rectangle(sx - size, sy - size, sx + size, sy + size, outline="",
                                    fill=GROUP_COLOURS.get(groups[g], "#777"))

    def draw_orbits(self, P, st, line, W, H):
        sb, u = self.sb, self.uni
        s = self._geom[0]
        sun = self.objects["Sun"]["pos"]
        if 0.3 * s > 1.5:
            for p in sb.PLANETS:
                pts = sb.orbit_path(p, st["T"], 180 if s < 2000 else 2000)
                line([P(sb.add(sun, v)) for v in pts], fill=sb.COLOURS[p], stipple="gray50")
        if self.layers["small"].get() and 0.5 * s > 1:
            for b in u.small:
                key = ("orbit", b["name"])
                if key not in self._path_cache:
                    self._path_cache[key] = b["orbit"].path(360, rmax=1500.0)
                line([P(sb.add(sun, v)) for v in self._path_cache[key]],
                     fill=KIND_COLOURS.get(b["kind"], "#888"), stipple="gray12")
        if self.layers["moons"].get():
            for m in u.moons:
                if m["name"] == "Pluto (body)":
                    continue
                if m["a_km"] / U.AU_KM * s < 8:
                    continue
                key = ("moon", m["name"])
                if key not in self._path_cache:
                    self._path_cache[key] = u.moon_path(m)
                base = st["bary"][m["planet"]]
                line([P(sb.add(base, v)) for v in self._path_cache[key]],
                     fill="#3d4352")
            if 384400 / U.AU_KM * s >= 8:
                emb = st["bary"]["Earth"]
                pts = []
                jd0 = sb.julian_day(st["t"])
                for k in range(0, 101):          # the Moon's real path, +-14 days
                    jd = jd0 - 14 + 28 * k / 100
                    pts.append(P(sb.add(emb, U.moon_geocentric(jd))))
                line(pts, fill="#3d4352")
        if self.layers["craft"].get():
            jd = sb.julian_day(st["t"])
            for c in u.craft:
                o = self.objects.get(c["name"])
                if not o or (self.selected != c["name"] and
                             sb.norm(sb.sub(o["pos"], sun)) < 5.5):
                    continue
                pts = u.craft_path(c, jd)
                if len(pts) > 2:
                    line([P(sb.add(sun, v)) for v in pts], fill="#2f6b38")

    def draw_bodies(self, P, W, H, LIM, labels):
        cv, sb, s = self.cv, self.sb, self._geom[0]
        L = self.layers
        order = []
        for name, o in self.objects.items():
            k = o["kind"]
            if k == "moon" and not L["moons"].get():
                continue
            if k in KIND_COLOURS and not L["small"].get():
                continue
            if k == "spacecraft" and not L["craft"].get():
                continue
            if k in ("galaxy", "black hole") and not L["galaxy"].get():
                continue
            order.append(name)
        sx0, sy0 = P(self.objects["Sun"]["pos"])
        for name in order:
            o = self.objects[name]
            x, y = P(o["pos"])
            kind = o["kind"]
            from_sun = math.hypot(x - sx0, y - sy0)
            if kind not in ("star", "moon", "galaxy", "black hole", "barycentre") \
                    and from_sun < 2 and name != self.centre.get():
                continue                         # hidden in the Sun's dot
            rk = o.get("radius_km")
            true_r = rk / U.AU_KM * s if rk else 0
            if not (-true_r - 20 <= x <= W + true_r + 20 and -true_r - 20 <= y <= H + true_r + 20):
                continue
            if kind == "moon":
                parent = self.objects.get(o["parent"])
                sep = sb.norm(o["rel"]) * s if parent else 99
                if sep < 3 and true_r < 1:
                    continue                     # sits on its planet's dot
            dot = {"star": 7, "planet": 4, "moon": 2, "spacecraft": 2,
                   "barycentre": 0, "galaxy": 3, "black hole": 3}.get(kind, 2)
            if name in ("Jupiter", "Saturn"):
                dot = 5
            r = min(max(dot, true_r), LIM)
            if kind == "barycentre":
                host = self.objects.get(o.get("parent", "Sun"))
                if host and host["radius_km"] / U.AU_KM * s > 6:   # host large
                    cv.create_line(x - 7, y, x + 7, y, fill="white")
                    cv.create_line(x, y - 7, x, y + 7, fill="white")
                    if labels:
                        cv.create_text(x + 5, y + 10, text=o.get("short", "SSB"), fill="white",
                                       anchor="w", font=("TkDefaultFont", 8))
                    self.drawn.append((x, y, name))
                continue
            if kind == "spacecraft":
                cv.create_polygon(x, y - 4, x + 4, y, x, y + 4, x - 4, y,
                                  fill=o["colour"], outline="")
            elif kind == "comet" or kind == "interstellar":
                self.circle(x, y, r, fill=o["colour"], outline="")
                sv = sb.sub(o["pos"], self.objects["Sun"]["pos"])
                d = sb.norm(sv)
                if d < 6 and d > 0:              # a hint of a tail, away from the Sun
                    tx, ty = P(sb.add(o["pos"], sb.mul(sv, 0.12 / d)))
                    ln = math.hypot(tx - x, ty - y)
                    if ln > 0:
                        k = min(30, 60 / d) / ln
                        cv.create_line(x, y, x + (tx - x) * k, y + (ty - y) * k,
                                       fill=o["colour"], stipple="gray50", width=2)
            else:
                self.circle(x, y, r, fill=o["colour"], outline="")
            if name == "Saturn" and true_r > 1.5:
                self.saturn_rings(P, o["pos"])
            self.drawn.append((x, y, name))
            if labels:
                near_sun = from_sun < 18 and kind not in ("star", "galaxy", "black hole")
                show = (not near_sun) and (
                    kind in ("planet", "star", "spacecraft", "galaxy", "black hole") or
                    (kind == "moon" and sb.norm(o["rel"]) * s > 16) or
                    (kind != "moon" and s > 25))
                if show:
                    cv.create_text(x + r * 0.71 + 4, y - r * 0.71 - 2, text=name,
                                   fill=o["colour"], anchor="w",
                                   font=("TkDefaultFont", 9 if kind in ("planet", "star") else 8))

    def saturn_rings(self, P, pos):
        u1, u2 = U.pole_vectors(*SATURN_POLE)
        for r_km in SATURN_RINGS_KM:
            r = r_km / U.AU_KM
            pts = [P((pos[0] + r * (math.cos(a) * u1[0] + math.sin(a) * u2[0]),
                      pos[1] + r * (math.cos(a) * u1[1] + math.sin(a) * u2[1]),
                      pos[2] + r * (math.cos(a) * u1[2] + math.sin(a) * u2[2])))
                   for a in [2 * math.pi * k / 96 for k in range(97)]]
            self.cv.create_line(*[c for p in pts for c in p], fill="#bfae72")

    def circle(self, x, y, r, **kw):
        self.cv.create_oval(x - r, y - r, x + r, y + r, **kw)

    def big_circle(self, x, y, r, **kw):
        """outline circle; a huge one is drawn only where it crosses the
        window (Tk would otherwise draw every dash of a giant oval)"""
        W, H = self._geom[3], self._geom[4]
        diag = math.hypot(W, H)
        if r < 2 * diag:
            self.cv.create_oval(x - r, y - r, x + r, y + r, **kw)
            return
        d = math.hypot(W / 2 - x, H / 2 - y)
        if d + diag < r or d - diag > r:          # window fully inside / outside
            return
        a0 = math.atan2(H / 2 - y, W / 2 - x)
        half = min(math.pi, 1.5 * diag / r)
        n = 48
        pts = []
        for k in range(n + 1):
            a = a0 - half + 2 * half * k / n
            pts.extend((x + r * math.cos(a), y + r * math.sin(a)))
        self.cv.create_line(*pts, **{("fill" if k == "outline" else k): v
                                     for k, v in kw.items()})

    # ------------------------------------------------------------ light
    def light_step(self):
        s = self._geom[0]
        want = 70.0 / s / U.C_AU_S                 # seconds per 70 px of light travel
        for v in NICE_SECONDS:
            if v >= want:
                return v
        return NICE_SECONDS[-1]

    def draw_light(self, t_sec):
        if not self._geom:
            return
        cv = self.cv
        cv.delete("light")
        s, cx, cy, W, H = self._geom
        dt_ = self.light_step()
        c_px = U.C_AU_S * s                        # pixels per second
        phase = t_sec % dt_
        for name, pos in self.light_sources:
            sun_src = name == "Sun"
            col = LIGHT_COLOUR if sun_src else "#6e6440"
            x, y = self.P(pos)
            far = max(math.hypot(x - a, y - b) for a in (0, W) for b in (0, H))
            near = 0.0 if (0 <= x <= W and 0 <= y <= H) else \
                math.hypot(max(0 - x, 0, x - W), max(0 - y, 0, y - H))
            k0 = max(0, int((near / c_px - phase) / dt_))
            k1 = int((far / c_px - phase) / dt_) + 1
            if k1 - k0 > 400:
                k1 = k0 + 400
            for k in range(k0, k1 + 1):
                r = (phase + k * dt_) * c_px
                if r < 1:
                    continue
                self.big_circle(x, y, r, outline=col,
                                dash=(1, 6) if sun_src else (1, 9), tags="light")
                if not sun_src:
                    continue
                for j in range(16):            # photons on 16 rays
                    a = 2 * math.pi * j / 16
                    px, py = x + r * math.cos(a), y + r * math.sin(a)
                    if 0 <= px <= W and 0 <= py <= H:
                        cv.create_oval(px - 1.6, py - 1.6, px + 1.6, py + 1.6,
                                       fill=LIGHT_COLOUR, outline="", tags="light")
        cross = math.hypot(W, H) / c_px
        txt = ("Light: one wavefront every %s, moving at the true speed of light"
               " (299,792 km/s) for this zoom.  It crosses this window in %s."
               % (fmt_seconds(dt_), fmt_seconds(cross)))
        if not self.app.live.get():
            txt += "  (Live is off: frozen at the shown time)"
        elif dt_ < 0.12:
            txt += "  (too fast for the screen at this zoom: the rings strobe)"
        cv.create_text(W - 8, H - 34, text=txt, fill=LIGHT_COLOUR, anchor="e",
                       font=("TkDefaultFont", 8), tags="light")

    def animate(self):
        """redraw only the light rings, ~16 times a second, while Live"""
        if self._anim_on:
            return
        self._anim_on = True

        def step():
            if not (self.layers["light"].get() and self.visible()):
                self._anim_on = False
                return
            if self.app.live.get() and not self.app.playing:
                now = time.time()
                self.draw_light(now)
            self.app.root.after(60, step)
        step()

    # ------------------------------------------------------------ text
    def draw_scale(self, W, H, view_au):
        cv, s = self.cv, self._geom[0]
        target = 140 / s                            # au for 140 px
        if target * U.AU_KM < 2e6:
            unit, k = "km", U.AU_KM
        elif target < 30_000:
            unit, k = "au", 1.0
        else:
            unit, k = "light-years", 1 / U.LY_AU
        v = target * k
        e = 10 ** math.floor(math.log10(v))
        nice = max(m * e for m in (1, 2, 5) if m * e <= v)
        px = nice / k * s
        x0, y0 = 14, H - 14
        cv.create_line(x0, y0, x0 + px, y0, fill=FG, width=2)
        cv.create_line(x0, y0 - 4, x0, y0 + 4, fill=FG)
        cv.create_line(x0 + px, y0 - 4, x0 + px, y0 + 4, fill=FG)
        cv.create_text(x0 + px + 6, y0, anchor="w", fill=FG, font=("TkDefaultFont", 9),
                       text="%s %s   (window width %s)" % (format(nice, ",g"), unit,
                                                           fmt_dist(W / s)))
        plane = self.plane.get()
        cv.create_text(8, 8, anchor="nw", fill=FG, font=("TkDefaultFont", 9), text=(
            "TRUE PROPORTIONS - every distance to scale; bodies at true size once"
            " larger than their dot.\nView from above the %s.  Centre: %s.  "
            "Wheel = zoom (Shift = faster), drag = move, click = facts,"
            " double/right-click = centre on it." % (
                "ecliptic (Solar System plane)" if plane.startswith("Solar")
                else "galactic plane (x axis toward the Galactic centre)",
                self.centre.get())))

    def show_info(self, st):
        sb = self.sb
        name = self.selected
        if not name:
            probs = ("   Data missing: " + "; ".join(self.uni.problems)) if self.uni.problems else ""
            self.info.config(text="Click any object for its facts." + probs)
            return
        sun = self.objects["Sun"]["pos"]
        earth = self.objects["Earth"]["pos"]
        if name.startswith("*"):                     # a star
            k = int(name[1:])
            i = self.uni.star_info(k)
            sp = self.uni.star_positions(self.year)
            d = math.sqrt(sp[3 * k] ** 2 + sp[3 * k + 1] ** 2 + sp[3 * k + 2] ** 2)
            self.info.config(text=(
                "%s - star, type %s, absolute magnitude %.1f.   Distance %s.\n"
                "The light we see from it now left it %s ago; sunlight needs as long"
                " to reach it." % (i["name"], i["spect"] or "?", i["absmag"],
                                   fmt_dist(d), light_time(d))))
            return
        o = self.objects.get(name)
        if not o:
            self.info.config(text="")
            return
        pos = o["pos"]
        ds, de = sb.norm(sb.sub(pos, sun)), sb.norm(sb.sub(pos, earth))
        bits = ["%s (%s)" % (name, o["kind"])]
        if o.get("radius_km"):
            bits.append("radius %s km" % format(round(o["radius_km"], 1), ",g"))
        if name != "Sun":
            bits.append("from the Sun %s" % fmt_dist(ds))
        if name != "Earth":
            bits.append("from Earth %s (light: %s)" % (fmt_dist(de), light_time(de)))
        if o.get("parent") and o["parent"] != "Earth" and o["kind"] == "moon":
            bits.append("from %s %s" % (o["parent"], fmt_dist(sb.norm(o["rel"]))))
        line2 = o.get("note", "")
        src = o.get("src")
        if o["kind"] in KIND_COLOURS and src:
            e, q = src["e"], src["q"]
            if e < 1:
                a = q / (1 - e)
                line2 = ("orbit: %.3f-%.1f au, one lap %s, e=%.3f, i=%.1f°" %
                         (q, a * (1 + e), fmt_seconds(a ** 1.5 * 365.25636 * 86400), e, src["i"]))
            else:
                line2 = "open (hyperbolic) orbit, e=%.3f: passing through, never returns" % e
            line2 += "   [%s]" % src["full"]
        elif o["kind"] == "moon" and src:
            line2 = "orbit: %s km, one lap %s" % (format(round(src["a_km"]), ","),
                                                  fmt_seconds(360 / src["n"] * 86400))
        self.info.config(text="   ".join(bits) + ("\n" + line2 if line2 else ""))
