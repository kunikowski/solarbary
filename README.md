# solarbary

The planets do not orbit the centre of the Sun. Everything, the Sun included,
moves around the Solar System's centre of mass: the **barycentre**. Jupiter and
Saturn pull so hard that this point is often outside the Sun.

solarbary shows where it is at any date, and which planet is pulling how much.

**[Try it in your browser](https://kunikowski.github.io/solarbary/)** (about 10 MB, works on a phone too)
or [download the Android app](https://github.com/kunikowski/solarbary/releases/latest).

![The Sun moving around the barycentre, with each planet's pull as an arrow](docs/desktop-sun.png)

*24 December 2026: the barycentre (+) is 45,000 km above the Sun's surface.
The gold line is the path of the Sun's centre over 40 years.*

## What it does

- Distance of every planet from the barycentre, the Sun and the Earth, live or at any date
- The Sun's path around the barycentre, with a switch for each planet ("what if there were only Jupiter?")
- A true-scale map you can zoom from the moons of Mars out to the nearest galaxies,
  with 14,300 asteroids and Kuiper belt objects, 13 spacecraft and 109,402 stars
- A table in the terminal, and CSV output for a spreadsheet
- An Android version that works offline and asks for no permissions

| True-scale map | Android |
|---|---|
| ![True-scale map of the outer Solar System](docs/desktop-universe.png) | <img src="docs/phone-sun.png" width="260" alt="The Android version"> |

## Run it

You need Python 3 with tkinter (`tk` on Arch, `python3-tk` on Debian and Ubuntu).
There is nothing else to install.

```sh
python3 solarbary.py                          # window, live
python3 solarbary.py "2026-12-24 18:00"       # window at that time (UTC)
python3 solarbary.py --cli 2030-06-01         # table in the terminal
python3 solarbary.py --track 1950 2050 > sun.csv
```

To try the touch version in a browser:

```sh
python3 tools/make_android_assets.py
python3 -m http.server 8737 -d android/app/assets     # then open http://127.0.0.1:8737/
```

## How accurate is it?

Compared with NASA JPL Horizons on five dates from 1950 to 2050, the largest
errors in position are:

| body | largest error |
|---|---|
| Sun, from the barycentre | 1,900 km (0.3 % of the Sun's radius) |
| Mars | 71,000 km |
| Jupiter | 1.2 million km (about 0.15 % of its distance) |

`python3 -m unittest discover tests` repeats the check without internet.
Outside 1800–2050 the app still runs, but accuracy slowly drops. "Earth" in the
planet table is the Earth–Moon barycentre.

## How it works

| file | what it does |
|---|---|
| `solarbary.py` | planet positions, the barycentre, the window and the command line |
| `universe.py` | moons, comets, belts, spacecraft, stars and the Milky Way |
| `universe_view.py` | draws the true-scale map |
| `tools/fetch_data.py` | rebuilds `data/` from the public catalogues |
| `android/` | the touch version: the same physics in JavaScript, inside a small Java app |

- **Planets:** JPL's approximate orbital elements (Standish), with DE440 masses.
- **The Moon:** Meeus, *Astronomical Algorithms*, chapter 47.
- **Milky Way:** a sketch, with spiral arms after Reid et al. 2019.
- **Everything else:** see [data/README.md](data/README.md).

`android/build.sh` builds the APK with the plain Android tools, without Gradle.
It needs a JDK, Pillow, the Android SDK and a password for your signing key in
`SOLARBARY_KEYPASS`.

## Credits

Built with [Claude Code](https://claude.com/claude-code): the idea, the
decisions and the testing on real devices are mine, and Claude wrote the code.

## Licence

The code is under the [MIT licence](LICENSE). The star data in `data/stars.*`
is adapted from the HYG database and stays under CC BY-SA 4.0.
