import json
import math
import unittest
from pathlib import Path

import course
import road

HERE = Path(__file__).resolve().parent


def make_row(pts, w=4.0):
    n = len(pts)
    return {
        "id": "t",
        "title": "T",
        "x": [p[0] for p in pts],
        "y": [p[1] for p in pts],
        "z": [p[2] for p in pts],
        "w": [w] * n,
        "o": [0.0] * n,
        "v": [20.0] * n,
    }


def north(n, grade=0.0):
    """Heading north means y falls; z climbs by grade percent."""
    return make_row([(0.0, -float(i), grade / 100 * i) for i in range(n)])


def bend(radius, w, grade=0.0, turn=math.pi / 2, step=0.5):
    """East along y = 0, then a circular bend of the given radius to the right (south), then straight on."""
    pts = [(float(i) * step - 10, 0.0) for i in range(int(10 / step))]
    k = int(radius * turn / step)
    pts += [
        (radius * math.sin(j * turn / k), radius * (1 - math.cos(j * turn / k)))
        for j in range(k + 1)
    ]
    ex, ey = pts[-1]
    pts += [
        (ex + i * step * math.cos(turn), ey + i * step * math.sin(turn))
        for i in range(1, int(10 / step))
    ]
    s = [0.0]
    for a, b in zip(pts, pts[1:]):
        s.append(s[-1] + math.dist(a, b))
    return make_row([(x, y, grade / 100 * d) for (x, y), d in zip(pts, s)], w)


def corner(w):
    """East 20 m, then a right-angle turn north for 20 m."""
    pts = [(float(i), 0.0, 0.0) for i in range(21)]
    pts += [(20.0, -float(i), 0.0) for i in range(1, 21)]
    return make_row(pts, w)


class MeshTest(unittest.TestCase):
    def test_straight_ribbon(self):
        v, f = road.mesh(north(5))
        self.assertEqual((len(v), len(f)), (10, 8))
        self.assertEqual(v[0], (-4.0, 0.0, 0.0))  # left of north is west
        self.assertEqual(v[1], (4.0, 0.0, 0.0))
        for face in f:
            self.assertGreater(road.face_normal(v, face)[2], 0)
            a, b, c = (v[k] for k in face)
            plain = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            self.assertLess(plain, 0)  # the row frame is mirrored

    def test_heights_and_widths_follow_row(self):
        row = north(4, grade=10)
        row["w"] = [1.0, 2.0, 3.0, 4.0]
        v, _ = road.mesh(row)
        self.assertAlmostEqual(v[6][0], -4.0)
        self.assertAlmostEqual(v[5][2], 0.2)

    def test_right_matches_course_cpp(self):
        # Course.cpp: Right = (-Dir.y, Dir.x). Heading east (+x), right is south (+y).
        v, _ = road.mesh(make_row([(0, 0, 0), (1, 0, 0)]))
        self.assertEqual(v[1], (0.0, 4.0, 0.0))

    def test_rejects_bad_rows(self):
        bad = [
            ("not a dict", []),
            ("x", {**north(3), "x": [0, 1]}),
            ("finite", {**north(3), "z": [0, math.nan, 0]}),
            ("number", {**north(3), "z": [0, True, 0]}),
            ("positive", {**north(3), "w": [4, 0, 4]}),
            ("horizontal step", make_row([(0, 0, 0), (0, 0, 1), (0, -1, 1)])),
            ("doubles back", make_row([(0, 0, 0), (0, -1, 0), (0, 0, 0)])),
            ("two samples", make_row([(0, 0, 0)])),
        ]
        for name, row in bad:
            with self.subTest(name), self.assertRaises(ValueError):
                road.mesh(row)

    def test_swaps_diagonal_only_when_needed(self):
        # A 90 degree left turn at sample 2: the inner quad is concave, only its other diagonal faces up.
        v, f = road.mesh(
            make_row([(0, 0, 0), (1, 0, 0), (2, 0, 0), (2, -1, 0), (2, -2, 0)], w=1.0)
        )
        self.assertTrue(all(road.face_normal(v, t)[2] > 0 for t in f))
        self.assertIn((3, 5, 4), f)
        self.assertIn((0, 3, 2), f)


class ObjTest(unittest.TestCase):
    def test_y_up_frame_and_winding(self):
        v, f = road.mesh(north(2))
        text = road.obj(v, f, name="harbour")
        lines = text.splitlines()
        self.assertIn("o harbour", lines)
        vs = [tuple(map(float, ln.split()[1:])) for ln in lines if ln.startswith("v ")]
        fs = [
            tuple(int(k) - 1 for k in ln.split()[1:])
            for ln in lines
            if ln.startswith("f ")
        ]
        self.assertEqual(vs[0], (-4.0, 0.0, 0.0))
        self.assertEqual(vs[2], (-4.0, 0.0, -1.0))  # north is -Z
        for a, b, c in fs:
            u = [vs[b][j] - vs[a][j] for j in range(3)]
            w = [vs[c][j] - vs[a][j] for j in range(3)]
            self.assertGreater(
                u[2] * w[0] - u[0] * w[2], 0
            )  # right-handed normal points +Y
        self.assertNotIn("-0.0000", text)

    def test_name_cannot_add_lines(self):
        v, f = road.mesh(north(2))
        for name in ("a\nv 9 9 9", "a\rb", "", "  ", None):
            with self.subTest(name=name), self.assertRaises(ValueError):
                road.obj(v, f, name=name)
        self.assertIn("o pasaxe 2", road.obj(v, f, name="pasaxe 2"))


class InspectTest(unittest.TestCase):
    def check(self, row, v=None, f=None, **kw):
        if v is None:
            v, f = road.mesh(row)
        report = road.inspect_road(row, v, f, **kw)
        json.dumps(report, allow_nan=False)
        return report

    def test_clean_ramp(self):
        r = self.check(north(30, grade=12))
        self.assertEqual((r["errors"], r["warnings"]), ([], []))
        self.assertAlmostEqual(r["axis"]["max_grade"]["grade"], 12)
        self.assertAlmostEqual(r["surface"]["max_grade"]["grade"], 12)
        self.assertAlmostEqual(r["surface"]["max_cross_grade"]["grade"], 0)
        self.assertEqual(r["center_vs_faces"]["uncovered"], 0)
        self.assertAlmostEqual(
            r["center_vs_faces"]["max_gap"]["surface_minus_center"], 0
        )
        self.assertEqual(r["surface"]["boundary_loops"], 1)

    def test_thresholds_only_when_given(self):
        r = self.check(north(30, grade=12), max_slope=10, max_angle=0.5)
        self.assertEqual(len(r["warnings"]), 1)
        self.assertIn("steeper than 10%", r["warnings"][0])

    def test_crest_is_located(self):
        pts = [(0.0, -float(i), 0.2 * min(i, 10)) for i in range(21)]
        r = self.check(make_row(pts))
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["axis"]["max_grade_change"]["sample"], 10)
        jump = r["surface"]["largest_normal_jumps"][0]
        self.assertAlmostEqual(jump["degrees"], math.degrees(math.atan(0.2)), places=3)
        self.assertIn(jump["sample"], (9, 10, 11))

    def test_tight_corner_folds(self):
        r = self.check(corner(4.0))
        self.assertTrue(any("do not face up" in e for e in r["errors"]))
        self.assertLess(r["axis"]["tightest_bend"]["radius_over_half_width"], 1)
        self.assertEqual(r["axis"]["bends_tighter_than_half_width"]["count"], 1)
        self.assertEqual(self.check(corner(0.4))["errors"], [])

    def test_flipped_face(self):
        v, f = road.mesh(north(5))
        f[3] = f[3][::-1]
        r = self.check(north(5), v, f)
        self.assertTrue(any("do not face up" in e for e in r["errors"]))
        self.assertTrue(any("wound against" in e for e in r["errors"]))

    def test_missing_faces_leave_center_bare(self):
        v, f = road.mesh(north(9))
        del f[6:10]
        r = self.check(north(9), v, f)
        self.assertTrue(any("no face above or below" in e for e in r["errors"]))
        self.assertTrue(any("separate pieces" in m for m in r["warnings"]))

    def test_degenerate_and_nonmanifold(self):
        v, f = road.mesh(north(5))
        r = self.check(north(5), v, f + [(0, 0, 1), f[0]])
        self.assertTrue(any("have no area" in e for e in r["errors"]))
        self.assertTrue(any("more than two faces" in e for e in r["errors"]))

    def test_unwelded_vertices(self):
        v, f = road.mesh(north(5))
        v = v + [v[4], v[5]]
        f = [
            tuple({4: 10, 5: 11}.get(k, k) if i >= 4 else k for k in t)
            for i, t in enumerate(f)
        ]
        r = self.check(north(5), v, f)
        self.assertEqual(r["errors"], [])
        self.assertTrue(any("repeat the position" in m for m in r["warnings"]))
        self.assertEqual(r["surface"]["pieces"], 1)

    def test_cross_slope_and_gap(self):
        v, f = road.mesh(north(5))
        v = [(x, y, z + 0.05 * x + 0.1) for x, y, z in v]
        r = self.check(north(5), v, f)
        self.assertAlmostEqual(abs(r["surface"]["max_cross_grade"]["grade"]), 5)
        self.assertAlmostEqual(
            r["center_vs_faces"]["max_gap"]["surface_minus_center"], 0.1
        )

    def test_bridge_warns(self):
        v, f = road.mesh(north(5))
        upper = [(x, y, z + 6) for x, y, z in v]
        f2 = f + [tuple(k + len(v) for k in t) for t in f]
        r = self.check(north(5), v + upper, f2)
        self.assertTrue(any("do not touch" in m for m in r["warnings"]))

    def test_rejects_bad_mesh(self):
        v, f = road.mesh(north(3))
        for name, (vv, ff) in {
            "index": (v, [(0, 1, 99)]),
            "empty": (v, []),
            "vertex": ([(0, 0)] + v[1:], f),
            "finite": ([(math.inf, 0, 0)] + v[1:], f),
        }.items():
            with self.subTest(name), self.assertRaises(ValueError):
                road.inspect_road(north(3), vv, ff)

    def test_course_row(self):
        doc = json.loads((HERE / "synthetic.geojson").read_text(encoding="utf-8"))
        # Its corners are not rounded: at 4 m the inner edge folds, at 0.5 m it does not.
        row, _ = course.build(doc, course_id="synthetic", half_width=4.0)
        r = self.check(row)
        self.assertTrue(any("do not face up" in e for e in r["errors"]))
        self.assertLess(r["axis"]["tightest_bend"]["radius_over_half_width"], 1)
        row, _ = course.build(doc, course_id="synthetic", half_width=0.5)
        r = self.check(row)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["center_vs_faces"]["uncovered"], 0)


class NearFoldTest(unittest.TestCase):
    """An edge that keeps less than half of its center step: the inside of a bend tighter than twice w."""

    def test_warns_on_tight_bend_only(self):
        for radius, warned in ((4.8, True), (7.9, True), (8.1, False), (12.0, False)):
            with self.subTest(radius=radius):
                r = road.inspect_road(bend(radius, 4.0), *road.mesh(bend(radius, 4.0)))
                self.assertEqual(r["errors"], [])
                self.assertEqual(
                    any("almost folds" in m for m in r["warnings"]), warned
                )
                edge = r["axis"]["narrowest_edge"]
                self.assertEqual(edge["side"], "right")  # a right turn
                self.assertAlmostEqual(edge["keeps"], 1 - 4.0 / radius, delta=0.01)
                self.assertEqual(r["axis"]["edges_near_fold"]["count"] > 0, warned)

    def test_independent_of_slope(self):
        # The same plan warns flat or on a hill; the edge grade is the center grade over what the edge keeps.
        for grade in (0.0, 10.0):
            row = bend(4.8, 4.0, grade=grade)
            r = road.inspect_road(row, *road.mesh(row))
            self.assertTrue(any("almost folds" in m for m in r["warnings"]))
            edge = r["axis"]["narrowest_edge"]
            self.assertAlmostEqual(edge["edge_grade"], grade / edge["keeps"], delta=1)

    def test_threshold_is_the_callers(self):
        row = bend(6.0, 4.0)
        v, f = road.mesh(row)
        self.assertEqual(road.inspect_road(row, v, f, near_fold=0.2)["warnings"], [])
        off = road.inspect_road(row, v, f, near_fold=None)
        self.assertEqual(off["warnings"], [])
        self.assertNotIn("edges_near_fold", off["axis"])
        # Always reported, like tightest_bend.
        self.assertIn("narrowest_edge", off["axis"])

    def test_folds_are_errors_not_near_folds(self):
        r = road.inspect_road(corner(4.0), *road.mesh(corner(4.0)))
        self.assertLess(r["axis"]["narrowest_edge"]["keeps"], 0)
        self.assertNotIn("edge_grade", r["axis"]["narrowest_edge"])
        self.assertTrue(any("do not face up" in e for e in r["errors"]))

    def test_warns_before_export_flips_a_face(self):
        # Radius a hair above w: every face is up before export, and the 0.1 mm OBJ rounding turns some down.
        row = bend(4.0002, 4.0, grade=2.0, turn=math.pi, step=1.0)
        v, f = road.mesh(row)
        r = road.inspect_road(row, v, f)
        self.assertEqual(r["errors"], [])
        self.assertTrue(any("almost folds" in m for m in r["warnings"]))
        lines = road.obj(v, f).splitlines()
        back = [
            (x, z, y)
            for x, y, z in (
                map(float, ln.split()[1:]) for ln in lines if ln[:2] == "v "
            )
        ]
        self.assertTrue(road.inspect_road(row, back, f, near_fold=None)["errors"])

    def test_galicia_hairpin(self):
        # The original 8 m wide road: no errors, but the inner edge at the Rúa Galileo Galilei hairpin keeps 0.056.
        row = json.loads(
            (HERE / "examples/galicia/expected/course.json").read_text(encoding="utf-8")
        )
        row["w"] = [4.0] * len(row["x"])
        r = road.inspect_road(row, *road.mesh(row))
        self.assertEqual(r["errors"], [])
        self.assertEqual(len(r["warnings"]), 1)
        self.assertIn("1209-1212", r["warnings"][0])
        edge = r["axis"]["narrowest_edge"]
        self.assertEqual(
            (edge["sample"], edge["side"], edge["keeps"]), (1211, "left", 0.056)
        )
        self.assertGreater(edge["edge_grade"], 100)

    def test_bad_limits(self):
        row = north(3)
        v, f = road.mesh(row)
        for kw in (
            {"max_slope": "10"},
            {"max_slope": True},
            {"max_slope": -1},
            {"max_angle": math.nan},
            {"max_angle": 270},
            {"near_fold": 1.5},
        ):
            with self.subTest(**kw), self.assertRaises(ValueError):
                road.inspect_road(row, v, f, **kw)


class FarGeometryTest(unittest.TestCase):
    def test_faces_far_from_the_row_are_quick(self):
        # A stray face at UTM-like distance, and a ground triangle 10 km across, used to take minutes or hang.
        row = north(50)
        v, f = road.mesh(row)
        k = len(v)
        v += [(5e6, 5e6, 0), (5e6 + 1, 5e6, 0), (5e6, 5e6 - 1, 0)]
        v += [(-5000, 5000, -1), (5000, 5000, -1), (0, -5000, -1)]
        f += [(k, k + 1, k + 2), (k + 3, k + 4, k + 5)]
        r = road.inspect_road(row, v, f)
        self.assertEqual(r["errors"], [])
        self.assertTrue(any("3 separate pieces" in m for m in r["warnings"]))
        self.assertTrue(any("do not touch" in m for m in r["warnings"]))


if __name__ == "__main__":
    unittest.main()
