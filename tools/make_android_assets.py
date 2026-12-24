#!/usr/bin/env python3
"""Copy data/ into the Android app's assets (android/app/assets/data/). The app fetch()es the raw files."""
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "android", "app", "assets", "data")

if os.path.isdir(OUT):
    shutil.rmtree(OUT)
shutil.copytree(DATA, OUT, ignore=shutil.ignore_patterns(".cache*"))
total = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(OUT) for f in fs)
print("copied data/ -> %s (%.1f MB)" % (OUT, total / 1e6))
