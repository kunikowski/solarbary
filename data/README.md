# Data sources

| files | source |
|---|---|
| `smallbodies.json`, `belts.*` | NASA/JPL Small-Body Database |
| `moons.json`, `craft.json`, `craft/` | NASA/JPL Horizons |
| `stars.bin`, `stars.json` | [HYG database v4.1](https://github.com/astronexus/HYG-Database) by astronexus |

The star files are adapted from HYG: selected columns, rotated to ecliptic
coordinates, sorted by brightness, with two brown dwarfs added. HYG is licensed
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), and so are
these two files.

`tools/fetch_data.py` downloads everything again.
