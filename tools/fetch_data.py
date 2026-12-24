#!/usr/bin/env python3
"""
Build solarbary's data/ folder from public catalogues (needs internet once):

  * named asteroids, dwarf planets, comets, interstellar objects
      -> JPL Small-Body Database API (osculating elements, J2000 ecliptic)
  * belt populations (main belt, Trojans, centaurs, Kuiper belt, near-Earth)
      -> JPL SBDB Query API
  * moons -> JPL Horizons osculating elements at 4 epochs (mean motion fitted)
  * spacecraft -> JPL Horizons heliocentric vectors (trajectory tables)
  * stars -> HYG database v4.1 (Hipparcos + Yale + Gliese, CC BY-SA 4.0)

Run:  python3 tools/fetch_data.py [--only smallbodies,belts,moons,craft,stars]
Everything downloaded is treated as plain data (numbers and names).
"""
import argparse
import array
import csv
import io
import json
import math
import os
import re
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
UA = {"User-Agent": "solarbary-data-fetch/1.0 (personal astronomy app)"}
E0 = 2461394.5                      # 2026-12-20 00:00 TDB: epoch for the moons
OBL = math.radians(23.439291111)    # J2000 obliquity (ecliptic <-> equator)
PC_AU = 206264.806247


def get(url, tries=3):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA),
                                        timeout=120) as r:
                return r.read()
        except Exception as e:                       # network hiccup: retry
            if k == tries - 1:
                raise
            print("   retry (%s)" % e, file=sys.stderr)
            time.sleep(3)


def horizons(**p):
    q = {k: "'%s'" % v for k, v in p.items()}
    q["format"] = "json"
    url = "https://ssd.jpl.nasa.gov/api/horizons.api?" + urllib.parse.urlencode(q)
    return json.loads(get(url))["result"]


def soe(text):
    m = re.search(r"\$\$SOE\s*(.*?)\s*\$\$EOE", text, re.S)
    return [l for l in m.group(1).splitlines() if l.strip()] if m else None


# ------------------------------------------------------------- small bodies
NAMED = [
    # (search string, shown name, kind, radius km or None)
    ("1", "Ceres", "dwarf planet", 469.7), ("2", "Pallas", "asteroid", 256),
    ("4", "Vesta", "asteroid", 262.7), ("10", "Hygiea", "asteroid", 216),
    ("16", "Psyche", "asteroid", 111), ("433", "Eros", "asteroid", 8.4),
    ("25143", "Itokawa", "asteroid", 0.165), ("101955", "Bennu", "asteroid", 0.245),
    ("162173", "Ryugu", "asteroid", 0.448), ("99942", "Apophis", "asteroid", 0.17),
    ("65803", "Didymos", "asteroid", 0.39), ("3200", "Phaethon", "asteroid", 2.9),
    ("3753", "Cruithne", "asteroid", 2.5), ("469219", "Kamo'oalewa", "asteroid", 0.03),
    ("624", "Hektor", "Jupiter trojan", 113), ("588", "Achilles", "Jupiter trojan", 65),
    ("617", "Patroclus", "Jupiter trojan", 70), ("2060", "Chiron", "centaur", 108),
    ("136199", "Eris", "dwarf planet", 1163), ("136108", "Haumea", "dwarf planet", 780),
    ("136472", "Makemake", "dwarf planet", 715), ("225088", "Gonggong", "dwarf planet", 615),
    ("50000", "Quaoar", "Kuiper belt", 555), ("90482", "Orcus", "Kuiper belt", 455),
    ("120347", "Salacia", "Kuiper belt", 423), ("486958", "Arrokoth", "Kuiper belt", 0.018),
    ("90377", "Sedna", "detached object", 500), ("2012 VP113", "2012 VP113", "detached object", 290),
    ("541132", "Leleakuhonua", "detached object", 110), ("2018 AG37", "Farfarout", "scattered disc", 200),
    ("1P", "Halley", "comet", 5.5), ("2P", "Encke", "comet", 2.4),
    ("9P", "Tempel 1", "comet", 3.0), ("12P", "Pons-Brooks", "comet", 15),
    ("21P", "Giacobini-Zinner", "comet", 1.0), ("29P", "Schwassmann-Wachmann 1", "comet", 30),
    ("46P", "Wirtanen", "comet", 0.6), ("55P", "Tempel-Tuttle", "comet", 1.8),
    ("67P", "Churyumov-Gerasimenko", "comet", 2.0), ("81P", "Wild 2", "comet", 2.0),
    ("103P", "Hartley 2", "comet", 0.6), ("109P", "Swift-Tuttle", "comet", 13),
    ("C/1995 O1", "Hale-Bopp", "comet", 30), ("C/1996 B2", "Hyakutake", "comet", 2),
    ("C/2006 P1", "McNaught", "comet", 13), ("C/2020 F3", "NEOWISE", "comet", 2.5),
    ("C/2023 A3", "Tsuchinshan-ATLAS", "comet", 5),
    ("C/2014 UN271", "Bernardinelli-Bernstein", "comet", 60),
    ("1I", "'Oumuamua", "interstellar", 0.1), ("2I", "Borisov", "interstellar", 0.5),
    ("3I", "3I/ATLAS", "interstellar", 2.8),
]


def fetch_smallbodies():
    out = []
    for sstr, name, kind, rad in NAMED:
        url = ("https://ssd-api.jpl.nasa.gov/sbdb.api?full-prec=1&sstr="
               + urllib.parse.quote(sstr))
        try:
            d = json.loads(get(url))
        except Exception as e:
            print("  !! %s: %s" % (name, e))
            continue
        if "orbit" not in d:
            print("  !! %s: %s" % (name, d.get("message") or list(d)[:3]))
            continue
        el = {x["name"]: x["value"] for x in d["orbit"]["elements"]}
        try:
            rec = {"name": name, "kind": kind, "radius_km": rad,
                   "full": d["object"]["fullname"],
                   "e": float(el["e"]), "q": float(el["q"]),
                   "i": float(el["i"]), "om": float(el["om"]),
                   "w": float(el["w"]), "tp": float(el["tp"]),
                   "epoch": float(d["orbit"]["epoch"])}
        except (KeyError, TypeError, ValueError) as e:
            print("  !! %s: missing %s" % (name, e))
            continue
        out.append(rec)
        print("  %-24s e=%.4f q=%.4f au" % (name, rec["e"], rec["q"]))
        time.sleep(0.3)
    save("smallbodies.json", {"source": "JPL SBDB API (osculating, J2000 ecliptic, heliocentric)",
                              "fetched": time.strftime("%Y-%m-%d"), "bodies": out})


# ------------------------------------------------------------- belt populations
BELTS = [  # (group, sb-class list, limit)
    ("main belt", "IMB,MBA,OMB", 5000), ("Jupiter trojans", "TJN", 1500),
    ("centaurs", "CEN", 1000), ("Kuiper belt", "TNO", 6000),
    ("near-Earth", "IEO,ATE,APO,AMO", 800),
]


def fetch_belts():
    rows = []           # group index, a, e, i, om, w, M, epoch  (float64)
    groups = []
    for gi, (group, cls, limit) in enumerate(BELTS):
        url = ("https://ssd-api.jpl.nasa.gov/sbdb_query.api?full-prec=1&"
               "fields=a,e,i,om,w,ma,epoch&sb-class=%s&limit=%d" % (cls, limit))
        d = json.loads(get(url))
        n = 0
        for r in d.get("data", []):
            try:
                v = [float(x) for x in r]
            except (TypeError, ValueError):
                continue
            if not (0 < v[1] < 1 and v[0] > 0):
                continue
            rows.append([gi] + v)
            n += 1
        groups.append({"name": group, "count": n, "of": d.get("count")})
        print("  %-16s %5d of %s" % (group, n, d.get("count")))
    arr = array.array("d")
    for r in rows:
        arr.extend(r)
    with open(os.path.join(DATA, "belts.bin"), "wb") as f:
        arr.tofile(f)
    save("belts.json", {"source": "JPL SBDB Query API, osculating elements",
                        "fetched": time.strftime("%Y-%m-%d"), "groups": groups,
                        "record": ["group", "a", "e", "i", "om", "w", "M", "epoch_jd"]})


# ------------------------------------------------------------- moons
MOONS = [  # (Horizons id, name, centre id, radius km)
    ("401", "Phobos", "499", 11.1), ("402", "Deimos", "499", 6.2),
    ("501", "Io", "599", 1821.6), ("502", "Europa", "599", 1560.8),
    ("503", "Ganymede", "599", 2634.1), ("504", "Callisto", "599", 2410.3),
    ("505", "Amalthea", "599", 83.5), ("506", "Himalia", "599", 70),
    ("601", "Mimas", "699", 198.2), ("602", "Enceladus", "699", 252.1),
    ("603", "Tethys", "699", 531.1), ("604", "Dione", "699", 561.4),
    ("605", "Rhea", "699", 763.8), ("606", "Titan", "699", 2574.7),
    ("607", "Hyperion", "699", 135), ("608", "Iapetus", "699", 734.5),
    ("609", "Phoebe", "699", 106.5),
    ("705", "Miranda", "799", 235.8), ("701", "Ariel", "799", 578.9),
    ("702", "Umbriel", "799", 584.7), ("703", "Titania", "799", 788.4),
    ("704", "Oberon", "799", 761.4),
    ("801", "Triton", "899", 1353.4), ("802", "Nereid", "899", 170),
    ("808", "Proteus", "899", 210),
    ("999", "Pluto (body)", "9", 1188.3), ("901", "Charon", "9", 606),
    ("902", "Nix", "9", 19), ("903", "Hydra", "9", 19),
]
PLANET_OF = {"499": "Mars", "599": "Jupiter", "699": "Saturn", "799": "Uranus",
             "899": "Neptune", "9": "Pluto"}


def fetch_moons():
    out = []
    for hid, name, ctr, rad in MOONS:
        eps = [E0, E0 + 10, E0 + 300, E0 + 3650]
        try:
            res = horizons(COMMAND=hid, OBJ_DATA="NO", MAKE_EPHEM="YES",
                           EPHEM_TYPE="ELEMENTS", CENTER="500@" + ctr,
                           REF_PLANE="ECLIPTIC", REF_SYSTEM="ICRF",
                           OUT_UNITS="KM-D", CSV_FORMAT="YES",
                           TLIST=" ".join("%.1f" % e for e in eps))
        except Exception as e:
            print("  !! %s: %s" % (name, e))
            continue
        lines = soe(res)
        if not lines:
            print("  !! %s: %s" % (name, res[:200].replace("\n", " ")))
            continue
        el = []
        for l in lines:
            c = [x.strip() for x in l.split(",")]
            # JDTDB, Cal, EC, QR, IN, OM, W, Tp, N, MA, TA, A, AD, PR
            el.append({"jd": float(c[0]), "e": float(c[2]), "i": float(c[4]),
                       "om": float(c[5]), "w": float(c[6]), "n": float(c[8]),
                       "M": float(c[9]), "a": float(c[11])})
        first = el[0]
        L0 = first["om"] + first["w"] + first["M"]
        n = first["n"]                                   # deg/day, osculating
        for x in el[1:]:                                 # fit the mean motion
            dt_ = x["jd"] - first["jd"]
            got = (x["om"] + x["w"] + x["M"] - L0) % 360.0
            want = n * dt_
            turns = round((want - got) / 360.0)
            n = (got + 360.0 * turns) / dt_
        out.append({"name": name, "planet": PLANET_OF[ctr], "radius_km": rad,
                    "epoch_jd": first["jd"], "a_km": first["a"], "e": first["e"],
                    "i": first["i"], "om": first["om"], "w": first["w"],
                    "M": first["M"], "n": n, "n_osc": first["n"],
                    "fit_days": el[-1]["jd"] - first["jd"]})
        print("  %-12s a=%10.0f km  n=%.6f deg/d (osc %.6f) fit over %d d"
              % (name, first["a"], n, first["n"], el[-1]["jd"] - first["jd"]))
        time.sleep(0.3)
    save("moons.json", {"source": "JPL Horizons osculating elements (planet-centred, "
                        "J2000 ecliptic); mean motion fitted over 10 years",
                        "fetched": time.strftime("%Y-%m-%d"), "moons": out})


# ------------------------------------------------------------- spacecraft
CRAFT = [  # (Horizons id, name, launch date, fine-step years, note)
    ("-31", "Voyager 1", "1977-09-06", 14, "farthest human-made object"),
    ("-32", "Voyager 2", "1977-08-21", 14, "only craft to visit Uranus and Neptune"),
    ("-23", "Pioneer 10", "1972-03-04", 12, "contact lost 2003"),
    ("-24", "Pioneer 11", "1973-04-07", 12, "contact lost 1995"),
    ("-98", "New Horizons", "2006-01-20", 20, "Pluto 2015, Arrokoth 2019"),
    ("-96", "Parker Solar Probe", "2018-08-13", 30, "closest to the Sun"),
    ("-143205", "Tesla Roadster", "2018-02-08", 30, "a car in solar orbit"),
    ("-61", "Juno", "2011-08-06", 30, "orbits Jupiter"),
    ("-159", "Europa Clipper", "2024-10-15", 30, "to Jupiter's moon Europa"),
    ("-28", "JUICE", "2023-04-15", 30, "to Jupiter's icy moons"),
    ("-49", "Lucy", "2021-10-17", 30, "to the Jupiter trojans"),
    ("-255", "Psyche probe", "2023-10-14", 30, "to asteroid 16 Psyche"),
    ("-121", "BepiColombo", "2018-10-21", 30, "to Mercury"),
]


def craft_vectors(hid, start, stop, step):
    res = horizons(COMMAND=hid, OBJ_DATA="NO", MAKE_EPHEM="YES",
                   EPHEM_TYPE="VECTORS", CENTER="500@10", REF_PLANE="ECLIPTIC",
                   REF_SYSTEM="ICRF", OUT_UNITS="AU-D", VEC_TABLE="1",
                   CSV_FORMAT="YES", START_TIME=start, STOP_TIME=stop,
                   STEP_SIZE=step)
    lines = soe(res)
    if lines is None:
        return None, res
    pts = []
    for l in lines:
        c = [x.strip() for x in l.split(",")]
        pts.append((float(c[0]), float(c[2]), float(c[3]), float(c[4])))
    return pts, res


def coverage(res):
    """dates from a Horizons 'no ephemeris prior to/after' message"""
    m = re.findall(r"(prior to|after)\s+A\.D\.\s+(\d{4}-[A-Z]{3}-\d{2})", res)
    return {k: v for k, v in m}


def fetch_craft():
    os.makedirs(os.path.join(DATA, "craft"), exist_ok=True)
    meta = []
    for hid, name, launch, fine_years, note in CRAFT:
        y0 = int(launch[:4])
        start = launch
        stop = "2100-01-01"
        pts, res = None, ""
        for _ in range(4):
            mid = "%d-%s" % (min(y0 + fine_years, 2099), launch[5:])
            p1, res = craft_vectors(hid, start, min(mid, stop), "1 d")
            if p1 is None:
                cov = coverage(res)
                if "prior to" in cov:
                    start = cov["prior to"]
                    continue
                if "after" in cov:
                    stop = cov["after"]
                    continue
                break
            pts = p1
            if mid < stop:
                p2, res = craft_vectors(hid, mid, stop, "10 d")
                if p2 is None:
                    cov = coverage(res)
                    if "after" in cov:
                        p2, res = craft_vectors(hid, mid, cov["after"], "10 d")
                if p2:
                    pts += p2[1:]
            break
        if not pts:
            print("  !! %s: %s" % (name, res[:300].replace("\n", " ")))
            continue
        arr = array.array("d")
        for p in pts:
            arr.extend(p)
        fn = "craft/%s.bin" % re.sub(r"\W+", "_", name.lower()).strip("_")
        with open(os.path.join(DATA, fn), "wb") as f:
            arr.tofile(f)
        meta.append({"name": name, "id": hid, "file": fn, "note": note,
                     "jd0": pts[0][0], "jd1": pts[-1][0], "n": len(pts)})
        print("  %-20s %6d points  JD %.1f - %.1f" % (name, len(pts), pts[0][0], pts[-1][0]))
    save("craft.json", {"source": "JPL Horizons vectors, heliocentric J2000 ecliptic, au",
                        "fetched": time.strftime("%Y-%m-%d"),
                        "record": ["jd_tdb", "x", "y", "z"], "craft": meta})


# ------------------------------------------------------------- stars
HYG_URL = ("https://raw.githubusercontent.com/astronexus/HYG-Database/main/"
           "hyg/CURRENT/hygdata_v41.csv")
EXTRA_STARS = [   # nearby brown dwarfs missing from HYG: name, RA deg, Dec deg, parallax mas
    ("Luhman 16 AB", 162.3149, -53.3185, 501.56),
    ("WISE 0855-0714", 133.7951, -7.2451, 439.0),
]


def eq_to_ecl(x, y, z):
    c, s = math.cos(OBL), math.sin(OBL)
    return x, y * c + z * s, -y * s + z * c


def fetch_stars():
    path = os.path.join(os.path.dirname(HERE), ".cache_hyg.csv")
    if not os.path.exists(path):
        print("  downloading HYG v4.1 (34 MB) ...")
        with open(path, "wb") as f:
            f.write(get(HYG_URL))
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                d = float(r["dist"])
                if not (0 < d < 99999) or r["id"] == "0":
                    continue
                x, y, z = eq_to_ecl(float(r["x"]), float(r["y"]), float(r["z"]))
                vx, vy, vz = eq_to_ecl(float(r["vx"] or 0), float(r["vy"] or 0),
                                       float(r["vz"] or 0))
                am = float(r["absmag"]) if r["absmag"] else 10.0
                m = float(r["mag"]) if r["mag"] else 15.0
                ci = float(r["ci"]) if r["ci"] else 0.6
            except ValueError:
                continue
            name = (r["proper"] or
                    ((r["bayer"] or r["flam"]) + " " + r["con"] if (r["bayer"] or r["flam"]) and r["con"] else "")
                    or ("Gliese " + r["gl"].replace("Gl ", "").replace("GJ", "").strip() if r["gl"] else "")
                    or ("HIP " + r["hip"] if r["hip"] else "") or ("HD " + r["hd"] if r["hd"] else ""))
            rows.append((m, x, y, z, vx, vy, vz, am, ci, name.strip(),
                         1 if r["proper"] else 0, r["spect"][:8]))
    for name, ra, dec, plx in EXTRA_STARS:
        d = 1000.0 / plx
        ra, dec = math.radians(ra), math.radians(dec)
        x, y, z = eq_to_ecl(d * math.cos(dec) * math.cos(ra),
                            d * math.cos(dec) * math.sin(ra), d * math.sin(dec))
        rows.append((14.0, x, y, z, 0, 0, 0, 16.0, 2.5, name, 1, "T/Y dwarf"))
    rows.sort(key=lambda r: r[0])          # brightest (as seen from Earth) first
    arr = array.array("f")
    names = {}
    for k, r in enumerate(rows):
        arr.extend(r[1:9])
        if r[9]:
            names[k] = [r[9], r[10], r[11]]
    with open(os.path.join(DATA, "stars.bin"), "wb") as f:
        arr.tofile(f)
    save("stars.json", {"source": "HYG database v4.1 (astronexus, CC BY-SA 4.0) + 2 brown dwarfs",
                        "fetched": time.strftime("%Y-%m-%d"), "count": len(rows),
                        "record": ["x_pc", "y_pc", "z_pc", "vx_pc_yr", "vy_pc_yr",
                                   "vz_pc_yr", "absmag", "ci"],
                        "frame": "J2000 ecliptic, heliocentric, epoch 2000.0",
                        "names": names})
    print("  %d stars, %d with names" % (len(rows), len(names)))


def save(name, obj):
    with open(os.path.join(DATA, name), "w", encoding="utf-8") as f:
        json.dump(obj, f, separators=(",", ":"), ensure_ascii=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="smallbodies,belts,moons,craft,stars")
    a = ap.parse_args()
    os.makedirs(DATA, exist_ok=True)
    for part in a.only.split(","):
        print("== %s" % part)
        globals()["fetch_" + part]()


if __name__ == "__main__":
    main()
