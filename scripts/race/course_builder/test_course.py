"""Tests for course.py on a made-up line. Run: python3 -m unittest discover -s scripts/race/course_builder -v"""

import io
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import course as gc

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "synthetic.geojson")
SCRIPT = os.path.join(HERE, "course.py")
SURVEY = os.path.join(
    HERE, "..", "..", "..", "unreal", "Content", "Survey", "courses.json"
)


def line(coords, props=None):
    return {
        "type": "Feature",
        "properties": props if props is not None else {"name": "Test"},
        "geometry": {"type": "LineString", "coordinates": coords},
    }


def length3d(row):
    p = list(zip(row["x"], row["y"], row["z"]))
    return sum(math.dist(a, b) for a, b in zip(p, p[1:]))


class Distances(unittest.TestCase):
    def test_metres_per_degree_matches_published_wgs84_values(self):
        # Published WGS84 lengths of one degree: 111,132.95 m of latitude and 78,846.81 m of longitude at 45°,
        # 110,574.39 m and 111,319.49 m at the equator. The latitude tables give the arc from 44.5° to 45.5°;
        # the projection uses the radius of curvature at 45° itself, about 1.2 m per degree less (0.001 %).
        e, n = gc.metres_per_degree(45)
        self.assertAlmostEqual(n, 111132.95, delta=1.5)
        self.assertAlmostEqual(e, 78846.81, delta=0.05)
        e, n = gc.metres_per_degree(0)
        self.assertAlmostEqual(n, 110574.39, delta=1.5)
        self.assertAlmostEqual(e, 111319.49, delta=0.05)

    def test_close_to_the_repository_jerusalem_scale(self):
        # scripts/race/cities/README.md used 94,700 m per degree east and 110,900 m per degree south at 31.7767 N.
        e, n = gc.metres_per_degree(31.7767)
        self.assertLess(abs(e - 94700) / 94700, 0.002)
        self.assertLess(abs(n - 110900) / 110900, 0.001)

    def test_east_leg_length_and_x_sign(self):
        row, length = gc.build(line([[10, 45], [10.001, 45]]), spacing=1, min_length=0)
        self.assertAlmostEqual(row["x"][-1], 78.847, delta=0.002)
        self.assertEqual(row["y"][-1], 0)
        self.assertAlmostEqual(length, 78.8468, delta=0.001)


class Axes(unittest.TestCase):
    def test_north_is_negative_y_and_south_positive(self):
        row, _ = gc.build(line([[10, 45], [10, 45.001]]), min_length=0)
        self.assertAlmostEqual(row["y"][-1], -111.133, delta=0.002)
        self.assertEqual(row["x"][-1], 0)
        row, _ = gc.build(line([[10, 45], [10, 44.999]]), min_length=0)
        self.assertGreater(row["y"][-1], 111)

    def test_right_of_travel_matches_course_cpp(self):
        # Course.cpp: Right = (-Dir.Y, Dir.X). Driving north (y falling), right must be east (+x).
        row, _ = gc.build(line([[10, 45], [10, 45.001]]), min_length=0)
        dx, dy = row["x"][1] - row["x"][0], row["y"][1] - row["y"][0]
        right = (-dy, dx)
        self.assertGreater(right[0], 0)
        self.assertAlmostEqual(right[1], 0, places=6)

    def test_origin_defaults_to_first_position_and_can_be_set(self):
        row, _ = gc.build(line([[10.001, 45], [10.002, 45]]), min_length=0)
        self.assertEqual((row["x"][0], row["y"][0]), (0, 0))
        row, _ = gc.build(
            line([[10.001, 45], [10.002, 45]]), origin=(10, 45), min_length=0
        )
        self.assertAlmostEqual(row["x"][0], 78.847, delta=0.002)

    def test_place_shifts_every_axis(self):
        row, _ = gc.build(
            line([[10, 45, 3], [10.001, 45, 3]]), place=(100, 9000, 5), min_length=0
        )
        self.assertEqual((row["x"][0], row["y"][0], row["z"][0]), (100, 9000, 8))


class Heights(unittest.TestCase):
    def test_heights_interpolate_and_endpoints_exact(self):
        row, _ = gc.build(
            line([[10, 45, 2], [10.001, 45, 12]]), spacing=1, min_length=0
        )
        self.assertEqual(row["z"][0], 2)
        self.assertEqual(row["z"][-1], 12)
        mid = len(row["z"]) // 2
        frac = mid / (len(row["z"]) - 1)
        self.assertAlmostEqual(row["z"][mid], 2 + 10 * frac, places=3)
        self.assertTrue(all(b >= a for a, b in zip(row["z"], row["z"][1:])))

    def test_missing_heights_use_default(self):
        row, _ = gc.build(line([[10, 45], [10.001, 45]]), height=7.5, min_length=0)
        self.assertEqual(set(row["z"]), {7.5})

    def test_mixed_heights_rejected(self):
        with self.assertRaisesRegex(gc.CourseError, "every position has a height"):
            gc.build(line([[10, 45, 1], [10.001, 45]]), min_length=0)

    def test_climb_counts_in_length(self):
        # 30 m east and 40 m up make a 50 m slope.
        dlon = 30 / gc.metres_per_degree(45)[0]
        row, length = gc.build(
            line([[10, 45, 0], [10 + dlon, 45, 40]]), spacing=1, min_length=0
        )
        self.assertAlmostEqual(length, 50, places=6)
        self.assertEqual(len(row["x"]), 51)


class Sampling(unittest.TestCase):
    def setUp(self):
        with open(FIXTURE) as f:
            self.doc = json.load(f)

    def test_fixture_row_shape(self):
        row, _ = gc.build(self.doc)
        self.assertEqual(row["id"], "synthetic-hill")
        self.assertEqual(row["title"], "Synthetic Hill")
        self.assertEqual(list(row), ["id", "title", "x", "y", "z", "w", "o", "v"])
        n = len(row["x"])
        for k in "xyzwov":
            self.assertEqual(len(row[k]), n, k)
            self.assertTrue(all(math.isfinite(v) for v in row[k]), k)
        self.assertEqual(set(row["w"]), {4.0})
        self.assertEqual(set(row["o"]), {0.0})
        self.assertEqual(set(row["v"]), {20.0})
        gc.check_row(row)

    def test_fixture_length_and_corners(self):
        row, length = gc.build(self.doc)
        e, nn = gc.metres_per_degree(45)
        a, b, c = math.hypot(0.002 * nn, 10), math.hypot(0.002 * e, 6), 0.002 * nn
        self.assertAlmostEqual(length, a + b + c, places=6)
        self.assertEqual(len(row["x"]), math.ceil(length) + 1)
        # Samples cut the two corners by a fraction of a metre each, so the sampled polyline is a little shorter.
        self.assertLess(length3d(row), length)
        self.assertGreater(length3d(row), length - 1)
        self.assertEqual((row["x"][0], row["y"][0], row["z"][0]), (0, 0, 0))
        self.assertAlmostEqual(row["x"][-1], 0.002 * e, delta=0.001)
        self.assertEqual(row["y"][-1], 0)
        self.assertEqual(row["z"][-1], 4)
        self.assertLess(min(row["y"]), -222)  # it went north

    def test_even_pitch(self):
        row, length = gc.build(self.doc, spacing=2.5)
        p = list(zip(row["x"], row["y"], row["z"]))
        steps = [math.dist(a, b) for a, b in zip(p, p[1:])]
        pitch = length / (len(p) - 1)
        self.assertLessEqual(pitch, 2.5)
        # Steps that cut a corner are shorter than the pitch; none may be longer.
        self.assertTrue(all(s <= pitch + 0.002 for s in steps))
        self.assertGreater(sum(abs(s - pitch) < 0.002 for s in steps), len(steps) - 4)

    def test_repeated_positions_are_skipped(self):
        row, _ = gc.build(
            line([[10, 45], [10, 45], [10.001, 45], [10.001, 45]]), min_length=0
        )
        self.assertEqual(len(row["x"]), 80)

    def test_spacing_larger_than_line_still_gives_two_samples(self):
        row, _ = gc.build(line([[10, 45], [10.0001, 45]]), spacing=100, min_length=0)
        self.assertEqual(len(row["x"]), 2)

    def test_options_fill_arrays(self):
        row, _ = gc.build(
            self.doc,
            course_id="hill",
            title="Hill",
            half_width=5.5,
            line=-1.25,
            speed=31,
        )
        self.assertEqual((row["id"], row["title"]), ("hill", "Hill"))
        self.assertEqual(set(row["w"]), {5.5})
        self.assertEqual(set(row["o"]), {-1.25})
        self.assertEqual(set(row["v"]), {31.0})


class Errors(unittest.TestCase):
    def bad(self, doc, pattern, **kw):
        kw.setdefault("min_length", 0)
        with self.assertRaisesRegex(gc.CourseError, pattern):
            gc.build(doc, **kw)

    def test_malformed_documents(self):
        self.bad([], "root must be an object")
        self.bad({"type": "Point", "coordinates": [0, 0]}, "expected a LineString")
        self.bad(
            {"type": "MultiLineString", "coordinates": []}, "expected a LineString"
        )
        self.bad({"type": "LineString"}, "coordinates must be a list")
        self.bad(
            {"type": "FeatureCollection", "features": []},
            "exactly one LineString feature, found 0",
        )
        self.bad(
            {
                "type": "FeatureCollection",
                "features": [line([[0, 0], [1, 0]]), line([[0, 0], [1, 0]])],
            },
            "found 2",
        )
        self.bad(
            {
                "type": "Feature",
                "properties": [],
                "geometry": {"type": "LineString", "coordinates": []},
            },
            "properties",
        )

    def test_bad_positions(self):
        self.bad(line([[10, 45]]), "at least two")
        self.bad(line([[10, 45], [10, 45]]), "at least two")
        self.bad(line([[10, 45], [10]]), r"position 1 must be")
        self.bad(line([[10, 45], [10, 45, 1, 2]]), r"position 1 must be")
        self.bad(line([[10, 45], "10,45"]), r"position 1 must be")
        self.bad(line([[10, 45], [10, "45"]]), "latitude is not a number")
        self.bad(line([[10, 45], [True, 45]]), "longitude is not a number")
        self.bad(line([[10, 45], [10, float("nan")]]), "not finite")
        self.bad(
            line([[10, 45, 0], [10.001, 45, float("inf")]]), "height is not finite"
        )
        self.bad(line([[181, 45], [10, 45]]), "outside -180..180")
        self.bad(line([[10, 91], [10, 45]]), "outside -90..90")
        self.bad(line([[10, 89], [10.001, 89]]), "too near a pole")
        self.bad(line([[179.9999, 0], [-179.9999, 0]]), "antimeridian")

    def test_degenerate_course(self):
        self.bad(line([[10, 45, 0], [10, 45, 0], [10, 45, 0]]), "at least two")
        self.bad(
            line([[10, 45], [10.0001, 45]]), "shorter than --min-length", min_length=52
        )
        self.bad(line([[10, 45], [10.5, 45]]), "beyond --max-extent")

    def test_output_limits(self):
        doc = line([[10, 45], [10.001, 45]])
        self.bad(doc, "rounds to zero", speed=0.001)
        self.bad(doc, "inside the half width", line=3.9999)
        self.bad(line([[10, 45, 0], [10.001, 45, 1e9]]), "million samples")
        self.bad(line([[10, 45], [10**400, 45]]), "too large")

    def test_bad_options(self):
        doc = line([[10, 45], [10.001, 45]])
        self.bad(doc, "spacing must be a positive", spacing=0)
        self.bad(doc, "spacing must be at least", spacing=0.01)
        self.bad(doc, "half width must be a positive", half_width=-1)
        self.bad(doc, "speed must be a positive", speed=float("nan"))
        self.bad(doc, "inside the half width", line=4)
        self.bad(doc, "min length", min_length=-1)
        self.bad(doc, "place must be finite", place=(0, float("inf"), 0))
        self.bad(doc, "origin must be", origin=(10, 95))
        self.bad(doc, "course id must match", course_id="Bad Id")
        self.bad(line([[10, 45], [10.001, 45]], props={}), "pass --id")
        self.bad(doc, "title must be", title="  ")


class Review(unittest.TestCase):
    """Regression cases for rows Course.cpp or road.py cannot use."""

    def bad(self, doc, pattern, **kw):
        kw.setdefault("min_length", 0)
        with self.assertRaisesRegex(gc.CourseError, pattern):
            gc.build(doc, **kw)

    def test_vertical_step_is_rejected_at_the_position(self):
        # Same lon, lat and a new height used to pass and stack 9 samples in plan, where Course.cpp's Right is zero.
        self.bad(
            line([[10, 45, 0], [10.0005, 45, 0], [10.0005, 45, 10], [10.001, 45, 10]]),
            "position 2 repeats the longitude and latitude of position 1",
        )

    def test_near_vertical_step_is_rejected_in_the_row(self):
        # 0.01 mm east and 10 m up: distinct positions, but samples that share x and y once rounded to 1 mm.
        self.bad(
            line(
                [
                    [10, 45, 0],
                    [10.0005, 45, 0],
                    [10.0005000001, 45, 10],
                    [10.001, 45, 10],
                ]
            ),
            "share x and y; the line climbs straight up",
        )

    def test_out_and_back_names_the_fold(self):
        # Equal legs put two samples on the same spot. The old message only said they coincide.
        d = 10.5 / gc.metres_per_degree(45)[0]
        self.bad(
            line([[10, 45], [10 + d, 45], [10, 45]]),
            r"samples 10 and 11, 10\.00 m along, coincide; the line doubles back",
        )

    def test_samples_must_stay_apart_as_32_bit_floats(self):
        # Course.cpp reads x, y and z as float; at 10,000 km one float step is 1 m.
        doc = line([[10, 45], [10.001, 45]])
        self.bad(doc, "32-bit floats", place=(1e7, 0, 0), spacing=0.05)
        row, _ = gc.build(doc, place=(0, 60000, 0), spacing=0.05, min_length=0)
        gc.check_row(row)

    def test_check_row_rejects_plan_duplicates_from_other_stages(self):
        row = {"id": "a", "title": "A", "x": [0, 0, 1], "y": [0, 0, 0], "z": [0, 1, 1]}
        row.update({k: [1.0] * 3 for k in "wov"})
        with self.assertRaisesRegex(
            gc.CourseError, "samples 0 and 1, 0.00 m along, share x and y"
        ):
            gc.check_row(row)

    def test_half_width_that_rounds_to_zero_says_so(self):
        # It used to blame the line offset.
        self.bad(
            line([[10, 45], [10.001, 45]]),
            "half width rounds to zero",
            half_width=0.0001,
        )

    def test_place_needs_three_numbers(self):
        # A two-number place used to raise IndexError from the projection.
        self.bad(line([[10, 45], [10.001, 45]]), "place must be finite", place=(0, 0))


class Cli(unittest.TestCase):
    def run_main(self, *args, stdin=None):
        out, err = io.StringIO(), io.StringIO()
        old = sys.stdin
        if stdin is not None:
            sys.stdin = io.StringIO(stdin)
        try:
            with redirect_stdout(out), redirect_stderr(err):
                code = gc.main(list(args))
        finally:
            sys.stdin = old
        return code, out.getvalue(), err.getvalue()

    def test_fixture_to_stdout(self):
        code, out, err = self.run_main(FIXTURE, "--id", "hill", "--place", "0,60000,0")
        self.assertEqual(code, 0, err)
        row = json.loads(out)
        self.assertEqual(row["id"], "hill")
        self.assertEqual(row["y"][0], 60000)
        self.assertIn("samples", err)

    def test_array_output_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "row.json")
            code, out, err = self.run_main(FIXTURE, "--array", "-o", path)
            self.assertEqual(code, 0, err)
            self.assertEqual(out, "")
            with open(path) as f:
                rows = json.load(f)
            self.assertIsInstance(rows, list)
            self.assertEqual(len(rows), 1)

    def test_errors_exit_nonzero(self):
        code, out, err = self.run_main(
            "-", stdin='{"type": "LineString", "coordinates": [[0, 0], [NaN, 0]]}'
        )
        self.assertEqual((code, out), (1, ""))
        self.assertIn("NaN", err)
        code, _, err = self.run_main("-", stdin="not json")
        self.assertEqual(code, 1)
        self.assertIn("not valid JSON", err)
        code, _, err = self.run_main("/nonexistent/x.geojson")
        self.assertEqual(code, 2)
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                gc.main([FIXTURE, "--origin", "10"])
            with self.assertRaises(SystemExit):
                gc.main([FIXTURE, "--speed", "inf"])

    def test_existing_input_is_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "line.geojson")
            with open(FIXTURE) as source, open(path, "w") as dest:
                text = source.read()
                dest.write(text)
            code, out, err = self.run_main(path, "-o", path)
            self.assertEqual((code, out), (2, ""))
            self.assertIn("already exists", err)
            with open(path) as source:
                self.assertEqual(source.read(), text)

    def test_missing_output_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            code, out, err = self.run_main(
                FIXTURE, "-o", os.path.join(folder, "missing", "row.json")
            )
            self.assertEqual((code, out), (2, ""))
            self.assertIn("cannot write output", err)

    def test_nested_feature_is_invalid(self):
        with self.assertRaises(gc.CourseError):
            gc.build({"type": "Feature", "geometry": line([[0, 0], [0, 0.01]])})

    def test_runs_as_a_script(self):
        p = subprocess.run(
            [sys.executable, "-I", SCRIPT, FIXTURE],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["id"], "synthetic-hill")


class Survey(unittest.TestCase):
    """The row must read like the rows already in courses.json, which Course.cpp and scripts/race read."""

    def test_row_matches_existing_rows(self):
        if not os.path.exists(SURVEY):
            self.skipTest("no courses.json")
        with open(SURVEY) as f:
            rows = json.load(f)
        with open(FIXTURE) as f:
            row, _ = gc.build(json.load(f))
        for old in rows:
            self.assertLessEqual(set(row), set(old), old["id"])
            for k in "xyzwov":
                self.assertIsInstance(old[k], list)
                self.assertEqual(len(old[k]), len(old["x"]))
        self.assertNotIn(row["id"], {old["id"] for old in rows})
        json.loads(json.dumps(rows + [row], allow_nan=False))


if __name__ == "__main__":
    unittest.main()
