"""Tests for elevation.py on made-up grids. Run: python3 -m unittest discover -s scripts/race/course_builder -v"""

import copy
import gzip
import json
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import course
import elevation as el

HERE = Path(__file__).resolve().parent
GRID = HERE / "examples" / "terrain" / "terrain.asc"
LINE = HERE / "examples" / "terrain" / "terrain.geojson"
HEAD = "ncols 3\nnrows 2\nxllcorner 10.0\nyllcorner 45.0\ncellsize 0.001\nNODATA_value -9999\n"


def feature(coords, props=None):
    return {
        "type": "Feature",
        "properties": props if props is not None else {"name": "Test"},
        "geometry": {"type": "LineString", "coordinates": coords},
    }


def straight_row(zs, spacing=1.0):
    n = len(zs)
    return {
        "id": "t",
        "title": "T",
        "x": [i * spacing for i in range(n)],
        "y": [0.0] * n,
        "z": list(zs),
        "w": [4.0] * n,
        "o": [0.5] * n,
        "v": [20.0] * n,
    }


def pitches(row):
    p = list(zip(row["x"], row["y"], row["z"]))
    return [math.dist(a, b) for a, b in zip(p, p[1:])]


class TempGrid(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def grid(self, text, name="g.asc"):
        p = Path(self.tmp.name) / name
        p.write_text(text, encoding="ascii")
        return p


class ReadGrid(TempGrid):
    def test_example_header_and_values(self):
        g = el.read_grid(GRID)
        self.assertEqual((g.ncols, g.nrows), (8, 6))
        self.assertAlmostEqual(g.east, 10.004)
        self.assertAlmostEqual(g.north, 45.003)
        self.assertTrue(math.isnan(g.values[4]))

    def test_cell_centres_bilinear_and_edges(self):
        g = el.read_grid(self.grid(HEAD + "10 20 30\n0 10 20\n"))
        self.assertAlmostEqual(g.height(10.0005, 45.0015), 10)  # north-west centre
        self.assertAlmostEqual(g.height(10.0025, 45.0005), 20)  # south-east centre
        self.assertAlmostEqual(g.height(10.001, 45.001), 10)  # between four centres
        self.assertAlmostEqual(g.height(10.0015, 45.001), 15)
        self.assertAlmostEqual(
            g.height(10.0, 45.002), 10
        )  # corner holds the corner cell
        self.assertAlmostEqual(
            g.height(10.003, 45.001), 25
        )  # east edge holds the last column
        self.assertIsNone(g.height(10.0031, 45.001))
        self.assertIsNone(g.height(10.001, 44.9999))

    def test_nodata_is_left_out_and_reweighted(self):
        g = el.read_grid(self.grid(HEAD + "10 -9999 30\n0 -9999 20\n"))
        self.assertAlmostEqual(
            g.height(10.001, 45.001), 5
        )  # only the west column counts
        self.assertIsNone(g.height(10.0015, 45.0015))  # on a NODATA centre

    def test_center_header_and_dx_dy(self):
        a = el.read_grid(self.grid(HEAD + "1 2 3\n4 5 6\n", "a.asc"))
        b = el.read_grid(
            self.grid(
                "NCOLS 3\nNROWS 2\nXLLCENTER 10.0005\nYLLCENTER 45.0005\nDX 0.001\nDY 0.001\n1 2 3 4 5 6\n",
                "b.asc",
            )
        )
        self.assertAlmostEqual(a.west, b.west)
        self.assertAlmostEqual(a.south, b.south)
        self.assertAlmostEqual(a.height(10.0012, 45.0007), b.height(10.0012, 45.0007))

    def test_bad_grids(self):
        cases = {
            "projected": "ncols 2\nnrows 1\nxllcorner 500000\nyllcorner 4800000\ncellsize 25\n1 2\n",
            "count": HEAD + "1 2 3\n",
            "no cellsize": "ncols 1\nnrows 1\nxllcorner 10\nyllcorner 45\n1\n",
            "no corner": "ncols 1\nnrows 1\nyllcorner 45\ncellsize 1\n1\n",
            "fraction": "ncols 1.5\nnrows 1\nxllcorner 10\nyllcorner 45\ncellsize 1\n1\n",
            "unknown key": HEAD + "projection utm\n",
            "value": HEAD + "1 2 x\n4 5 6\n",
            "zero cell": "ncols 1\nnrows 1\nxllcorner 10\nyllcorner 45\ncellsize 0\n1\n",
        }
        for what, text in cases.items():
            with self.subTest(what), self.assertRaises(ValueError):
                el.read_grid(self.grid(text))
        p = Path(self.tmp.name) / "u.asc"
        p.write_bytes(HEAD.encode() + b"1 2 3\n4 5 6 \xc3\xa9\n")
        with self.assertRaisesRegex(ValueError, "not an ASCII grid"):
            el.read_grid(p)
        with self.assertRaisesRegex(ValueError, "cannot read"):
            el.read_grid(Path(self.tmp.name) / "missing.asc")

    def test_missing_nodata_header_means_minus_9999(self):
        # The ESRI format's default NODATA_value is -9999; reading it as a height put a course 10 km down.
        head = HEAD.replace("NODATA_value -9999\n", "")
        g = el.read_grid(self.grid(head + "10 -9999 30\n0 -9999 20\n"))
        self.assertTrue(math.isnan(g.values[1]))
        self.assertAlmostEqual(g.height(10.001, 45.001), 5)
        head = head.replace("cellsize", "NODATA_value -1\ncellsize")
        g = el.read_grid(self.grid(head + "1 -9999 3\n4 5 6\n"))
        self.assertEqual(g.values[1], -9999)  # an explicit NODATA_value wins

    def test_gzip_is_found_by_content_not_name(self):
        p = Path(self.tmp.name) / "packed.asc"
        p.write_bytes(gzip.compress((HEAD + "1 2 3\n4 5 6\n").encode()))
        self.assertEqual(list(el.read_grid(p).values), [1, 2, 3, 4, 5, 6])


class Elevate(TempGrid):
    def setUp(self):
        super().setUp()
        self.line = json.loads(LINE.read_text(encoding="utf-8"))

    def test_nodata_without_bridge_names_the_position(self):
        with self.assertRaisesRegex(ValueError, r"position 3 .*NODATA"):
            el.elevate(self.line, GRID)

    def test_bridge_deck_is_straight_between_abutments(self):
        before = copy.deepcopy(self.line)
        out = el.elevate(self.line, GRID, bridges=[[2, 4]])
        self.assertEqual(self.line, before)
        self.assertEqual(out["properties"], before["properties"])
        c = out["geometry"]["coordinates"]
        self.assertEqual([p[:2] for p in c], before["geometry"]["coordinates"])
        g = el.read_grid(GRID)
        for i in (0, 2, 4, 7):
            self.assertAlmostEqual(c[i][2], g.height(*c[i][:2]), places=3)
        t = (10.00225 - 10.0019) / (10.0026 - 10.0019)
        self.assertAlmostEqual(c[3][2], c[2][2] + (c[4][2] - c[2][2]) * t, places=3)

    def test_existing_heights_are_replaced_and_linestring_accepted(self):
        geom = {
            "type": "LineString",
            "coordinates": [[10.0005, 45.0005, 999], [10.0035, 45.0005, 999]],
        }
        out = el.elevate(geom, GRID)
        self.assertEqual(out["type"], "Feature")
        self.assertEqual([p[2] for p in out["geometry"]["coordinates"]], [102.5, 114.5])

    def test_feeds_course_build(self):
        out = el.elevate(self.line, GRID, bridges=[(2, 4)])
        row, length = course.build(out, spacing=2)
        self.assertEqual(row["z"][0], 102.5)
        self.assertEqual(row["z"][-1], 126.5)
        self.assertGreater(length, 400)

    def test_outside_the_grid(self):
        with self.assertRaisesRegex(ValueError, r"position 1 .*outside"):
            el.elevate(feature([[10.0005, 45.0005], [10.01, 45.0005]]), GRID)

    def test_bad_input(self):
        ok = [[10.0005, 45.0005], [10.001, 45.0005], [10.0015, 45.0005]]
        for what, doc in {
            "not a dict": [],
            "point": {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [10, 45]},
            },
            "one position": feature(ok[:1]),
            "string": feature([[10.0005, "45"], ok[1]]),
            "bool": feature([[True, 45.0005], ok[1]]),
            "nan": feature([[float("nan"), 45.0005], ok[1]]),
            "range": feature([[200, 45.0], ok[1]]),
        }.items():
            with self.subTest(what), self.assertRaises(ValueError):
                el.elevate(doc, GRID)
        for bridges in (
            [[0]],
            [[1, 1]],
            [[2, 1]],
            [[0, 3]],
            [[-1, 2]],
            [[0, True]],
            [[0.0, 2]],
            [[0, 2], [1, 2]],
            [5],
            5,
            "02",
        ):
            with self.subTest(bridges=bridges), self.assertRaises(ValueError):
                el.elevate(feature(ok), GRID, bridges=bridges)

    def test_adjacent_bridges_share_an_abutment(self):
        coords = [[10.0005 + 0.0005 * i, 45.0005] for i in range(7)]
        coords[3][0] = 10.00225  # on the NODATA column
        with self.assertRaisesRegex(ValueError, "position 3"):
            el.elevate(feature(coords), GRID, bridges=[[0, 2], [4, 6]])
        out = el.elevate(feature(coords), GRID, bridges=[[1, 4], [4, 6]])
        self.assertEqual(len(out["geometry"]["coordinates"]), 7)


class BridgesSha256(unittest.TestCase):
    def test_antimeridian_crossing_rejected_before_sampling(self):
        with self.assertRaisesRegex(el.ElevationError, "antimeridian"):
            el.elevate(feature([[179.9, 45], [-179.9, 45]]), GRID)

    """Bridge indices pinned to the 2D positions they were chosen on."""

    def setUp(self):
        self.line = json.loads(LINE.read_text(encoding="utf-8"))
        self.sha = el.line_sha256(self.line)

    def coords(self):
        return copy.deepcopy(self.line["geometry"]["coordinates"])

    def test_digest_is_fixed_and_independent_of_heights_and_number_type(self):
        # Pinned: little-endian doubles lon, lat per position, in order.
        self.assertEqual(
            self.sha, "7c323dfefcbf8273e753aab1beb10d20285f51bb22f370a62b2c0e9f5eba4a42"
        )
        c = [p + [123.0] for p in self.coords()]
        self.assertEqual(el.line_sha256(feature(c)), self.sha)
        bare = {"type": "LineString", "coordinates": c}
        self.assertEqual(el.line_sha256(bare), self.sha)
        a = el.line_sha256(feature([[10, 45], [10.0, 45.0]]))
        self.assertEqual(a, el.line_sha256(feature([[10.0, 45], [10, 45.0]])))

    def test_any_change_to_the_line_changes_the_digest(self):
        changes = {
            "inserted": lambda c: c.insert(1, [10.0008, 45.0005]),
            "removed": lambda c: c.pop(5),
            "moved 1e-7 degrees": lambda c: c[3].__setitem__(1, c[3][1] + 1e-7),
            "reversed": lambda c: c.reverse(),
            "lon and lat swapped": lambda c: c[0].reverse(),
        }
        for what, change in changes.items():
            c = self.coords()
            change(c)
            with self.subTest(what):
                self.assertNotEqual(el.line_sha256(feature(c)), self.sha)

    def test_matching_digest_elevates_as_before(self):
        plain = el.elevate(self.line, GRID, bridges=[[2, 4]])
        for sha in (self.sha, self.sha.upper()):
            out = el.elevate(self.line, GRID, bridges=[[2, 4]], bridges_sha256=sha)
            self.assertEqual(out, plain)

    def test_stale_indices_are_refused_before_the_grid_is_read(self):
        # An extra vertex before the bridge (an OSM way split, a new checkpoint) shifts every later index.
        c = self.coords()
        c.insert(1, [10.0008, 45.0005])
        stale = feature(c)
        for grid in (GRID, Path("missing.asc")):
            pattern = rf"another line.*{self.sha}.*9 positions.*{el.line_sha256(stale)}"
            with self.subTest(grid=grid), self.assertRaisesRegex(ValueError, pattern):
                el.elevate(stale, grid, bridges=[[2, 4]], bridges_sha256=self.sha)
        # Checked before the indices too, so a shorter line names the real cause.
        short = feature(self.coords()[:4])
        with self.assertRaisesRegex(ValueError, "another line"):
            el.elevate(short, GRID, bridges=[[2, 4]], bridges_sha256=self.sha)

    def test_bad_digest_options(self):
        bad = ("", "abc", self.sha[:-1] + "g", 123, self.sha + "0", " " + self.sha[1:])
        for sha in bad:
            with (
                self.subTest(sha=sha),
                self.assertRaisesRegex(ValueError, "64 hexadecimal"),
            ):
                el.elevate(self.line, GRID, bridges=[[2, 4]], bridges_sha256=sha)
        for none in (None, []):
            with (
                self.subTest(bridges=none),
                self.assertRaisesRegex(ValueError, "needs bridges"),
            ):
                el.elevate(self.line, GRID, bridges=none, bridges_sha256=self.sha)


class Smooth(unittest.TestCase):
    def test_zero_radius_is_a_copy(self):
        row = straight_row([0, 1, 0, 1, 0, 1])
        before = copy.deepcopy(row)
        out = el.smooth(row, radius_m=0)
        self.assertEqual(out, before)
        self.assertIsNot(out["z"], row["z"])

    def test_constant_grade_is_kept(self):
        row = straight_row([0.1 * i for i in range(101)])
        out = el.smooth(row, radius_m=10)
        for a, b in zip(out["z"], row["z"]):
            self.assertAlmostEqual(a, b, places=3)

    def test_bump_is_flattened_ends_kept_and_pitch_even(self):
        zs = [
            round(2.0 * math.exp(-(((i - 50) / 3) ** 2)) + 0.5, 4) for i in range(101)
        ]
        row = straight_row(zs)
        out = el.smooth(row, radius_m=8)
        self.assertEqual(len(out["x"]), 101)
        self.assertEqual((out["z"][0], out["z"][-1]), (row["z"][0], row["z"][-1]))
        self.assertEqual((out["x"][0], out["x"][-1]), (0.0, 100.0))
        self.assertLess(max(out["z"][40:61]), 1.5)
        p = pitches(out)
        self.assertLess(max(p) - min(p), 2e-3)
        self.assertEqual(set(out["w"]), {4.0})
        self.assertEqual(set(out["o"]), {0.5})
        self.assertEqual(set(out["v"]), {20.0})
        course.check_row(out)

    def test_protected_stretch_keeps_its_shape(self):
        zs = [(i % 2) * 0.4 + (1.0 if 40 <= i <= 60 else 0.0) for i in range(101)]
        row = straight_row(zs)
        s = [0.0] + [sum(pitches(row)[:i]) for i in range(1, 101)]
        out = el.smooth(row, radius_m=5, protected=[[s[40], s[60]]])

        def original(x):  # the input profile, linear between samples
            i = min(int(x), 99)
            return zs[i] + (zs[i + 1] - zs[i]) * (x - i)

        inside = [i for i, x in enumerate(out["x"]) if 40.5 <= x <= 59.5]
        self.assertGreater(len(inside), 15)
        for i in inside:
            self.assertAlmostEqual(out["z"][i], original(out["x"][i]), places=2)
        # Outside, the zigzag is evened out but meets the protected ends without a jump.
        self.assertLess(max(out["z"][10:30]) - min(out["z"][10:30]), 0.1)

    def test_curved_row_with_shaped_arrays(self):
        n = 200
        row = straight_row([math.sin(i / 7) for i in range(n)])
        row["x"] = [30 * math.cos(i / 30) for i in range(n)]
        row["y"] = [30 * math.sin(i / 30) for i in range(n)]
        row["w"] = [3 + i / n for i in range(n)]
        out = el.smooth(row, radius_m=6)
        course.check_row(out)
        self.assertAlmostEqual(out["w"][0], 3.0)
        self.assertTrue(all(a <= b + 1e-9 for a, b in zip(out["w"], out["w"][1:])))
        p = pitches(out)
        self.assertLess(max(p) - min(p), 5e-3)

    def test_bad_options(self):
        row = straight_row([0, 1, 2, 3])
        for radius in (-1, float("nan"), float("inf"), "5", True, None):
            with self.subTest(radius=radius), self.assertRaises(ValueError):
                el.smooth(row, radius_m=radius)
        for prot in (
            [[0.01, 0.02]],
            [[2, 1]],
            [[-1, 1]],
            [[0, 10]],
            [[0]],
            [[0, "1"]],
            [3],
            3,
            "01",
        ):
            with self.subTest(protected=prot), self.assertRaises(ValueError):
                el.smooth(row, radius_m=1, protected=prot)
        with self.assertRaises(ValueError):
            el.smooth({"id": "t", "title": "T", "x": [0]}, radius_m=1)


if __name__ == "__main__":
    unittest.main()
