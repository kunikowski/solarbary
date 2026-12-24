"""Compare solarbary with reference vectors from NASA JPL Horizons.

Run:  python3 -m unittest discover tests      (no internet needed)
"""
import datetime as dt
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import solarbary as sb  # noqa: E402

# Horizons geometric vectors, centre 500@0 (SSB), J2000 ecliptic, au.
# The epochs are TDB; reading them as UTC is ~69 s off, which is negligible here.
HORIZONS = {
    (1950, 1, 1, 0): {
        "Sun": (8.743506444527466e-04, 2.474772451080384e-03, -7.845597260258980e-05),
        "Jupiter": (3.407479598203008, -3.758055261411865, -6.096990080331888e-02),
        "Mars": (-1.394679424249650, 9.068712031761907e-01, 5.330022717896945e-02)},
    (1990, 1, 1, 0): {
        "Sun": (-6.729622118685047e-04, 2.219868803255449e-04, -2.734261287139972e-05),
        "Jupiter": (-5.677750344445606e-01, 5.119670857203890, -8.512989208705517e-03),
        "Mars": (-9.770140515816649e-01, -1.201036565439316, -1.168993473278914e-03)},
    (2000, 1, 1, 12): {
        "Sun": (-7.137179161607904e-03, -2.795997495567612e-03, 2.062985061910257e-04),
        "Jupiter": (3.994040256427818, 2.935779784974931, -1.015789849456240e-01),
        "Mars": (1.383578742584744, -1.621231564658005e-02, -3.426136426962697e-02)},
    (2026, 12, 20, 0): {
        "Sun": (-7.736772582377055e-04, -4.911971495646645e-03, 8.442553093069790e-05),
        "Jupiter": (-3.930372671919883, 3.598514594041837, 7.303548620263343e-02),
        "Mars": (-8.953442592444364e-01, 1.367207159094993, 5.077342979093233e-02)},
    (2050, 1, 1, 0): {
        "Sun": (8.009809302123276e-04, -3.366020942457180e-03, 1.406859203716618e-05),
        "Jupiter": (-2.390244974225895, 4.660707518379863, 3.397969633781298e-02),
        "Mars": (-1.542430706850185, -5.069555414156377e-01, 2.721600164261551e-02)},
}
LIMIT_AU = {"Sun": 2e-5, "Jupiter": 1e-2, "Mars": 1e-3}


class Accuracy(unittest.TestCase):
    def test_against_horizons(self):
        for (y, m, d, h), bodies in HORIZONS.items():
            st = sb.state(dt.datetime(y, m, d, h, tzinfo=dt.timezone.utc))
            for name, ref in bodies.items():
                with self.subTest(date=(y, m, d), body=name):
                    self.assertLess(math.dist(st["bary"][name], ref), LIMIT_AU[name])

    def test_barycentre_really_is_the_centre_of_mass(self):
        st = sb.state(dt.datetime(2026, 12, 20, tzinfo=dt.timezone.utc))
        total = list(st["bary"]["Sun"])                    # the Sun has mass 1
        for p in sb.PLANETS:
            for k in range(3):
                total[k] += st["bary"][p][k] / sb.MASS_RATIO[p]
        self.assertLess(math.hypot(*total), 1e-12)


if __name__ == "__main__":
    unittest.main()
