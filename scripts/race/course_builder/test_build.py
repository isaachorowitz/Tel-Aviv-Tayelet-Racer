"""End-to-end tests on the packaged inputs."""

import json
import tempfile
import unittest
from pathlib import Path

import build

EXAMPLES = Path(__file__).parent / "examples"


class Pipeline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "output"

    def test_galicia(self):
        source = EXAMPLES / "galicia"
        audit = build.build(source / "config.json", self.out)
        self.assertEqual(audit["errors"], [])
        self.assertEqual(len(audit["warnings"]), 1)
        self.assertIn("almost folds", audit["warnings"][0])
        self.assertIn(
            "1 warning", (self.out / "report.html").read_text(encoding="utf-8")
        )
        self.assertEqual(audit["axis"]["edges_near_fold"]["count"], 6)
        expected = source / "expected"
        self.assertEqual(
            {p.name for p in self.out.iterdir()}, {p.name for p in expected.iterdir()}
        )
        for fixture in sorted(expected.iterdir()):
            with self.subTest(output=fixture.name):
                self.assertNotIn(b"\r\n", (self.out / fixture.name).read_bytes())
                actual = (self.out / fixture.name).read_text(encoding="utf-8")
                self.assertTrue(
                    actual == fixture.read_text(encoding="utf-8"),
                    f"Regenerated {fixture.name} differs from the reference build",
                )
        row = build.read(self.out / "course.json")
        z = row["z"]
        self.assertAlmostEqual(min(z), 7.16, delta=0.1)
        self.assertAlmostEqual(max(z), 35.86, delta=0.1)
        self.assertAlmostEqual(
            sum(max(0, b - a) for a, b in zip(z, z[1:])), 47.8, delta=0.1
        )
        self.assertAlmostEqual(
            sum(max(0, a - b) for a, b in zip(z, z[1:])), 54.3, delta=0.1
        )
        elevated = build.read(self.out / "elevated.geojson")["geometry"]["coordinates"]
        self.assertGreater(min(point[2] for point in elevated[15:21]), 12)
        self.assertIn(
            "Instituto Geográfico Nacional",
            (self.out / "ATTRIBUTION.txt").read_text(encoding="utf-8"),
        )
        self.assertEqual(audit["surface"]["faces"], 2 * (len(row["x"]) - 1))
        self.assertIn(
            "OpenStreetMap", (self.out / "report.html").read_text(encoding="utf-8")
        )
        self.assertEqual(audit["center_vs_faces"]["covered_twice"], 0)
        self.assertLess(audit["surface"]["max_grade"]["grade"], 40)
        self.assertGreater(min(row["w"]), 3)
        self.assertLess(
            audit["axis"]["max_offset_from_course"]["meters"], min(row["w"])
        )
        self.assertAlmostEqual(
            audit["axis"]["max_offset_from_route"]["meters"], 2.03, delta=0.01
        )
        with self.assertRaises(FileExistsError):
            build.build(source / "config.json", self.out)

    def test_bridge(self):
        audit = build.build(EXAMPLES / "terrain" / "config.json", self.out)
        self.assertFalse(audit["errors"])
        self.assertGreater(audit["axis"]["max_grade"]["grade"], 0)
        self.assertEqual(
            (EXAMPLES / "terrain/elevation.svg").read_text(encoding="utf-8"),
            (self.out / "elevation.svg").read_text(encoding="utf-8"),
        )
        self.assertTrue((self.out / "elevated.geojson").is_file())

    def configured(self, **options):
        source = EXAMPLES.resolve() / "galicia"
        cfg = build.read(source / "config.json")
        for key in ("network", "checkpoints", "context", "dem"):
            cfg[key] = str(source / cfg[key])
        path = self.out.parent / "config.json"
        path.write_text(json.dumps({**cfg, **options}), encoding="utf-8")
        return build.build(path, self.out)

    def test_placement_preserves_map(self):
        self.configured(place=[0, 56000, 0])
        row = build.read(self.out / "course.json")
        self.assertEqual(row["y"][0], 56000)
        self.assertEqual(
            (EXAMPLES / "galicia/expected/map.svg").read_text(encoding="utf-8"),
            (self.out / "map.svg").read_text(encoding="utf-8"),
        )

    def test_offset_uses_segments_across_block_boundaries(self):
        coords = [[i / 1000, 0] for i in range(34)]
        east, _ = build.course.metres_per_degree(0)
        row = {"x": [0, east * 0.0165, east * 0.0325], "y": [0, 2, 1]}
        (distance, index), _ = build.route_offsets(row, coords, [0, 0, 0])
        self.assertAlmostEqual(distance, 2)
        self.assertEqual(index, 1)

    def test_skipped_loop_is_visible_only_in_reverse(self):
        road = [(0, 0), (50, 0), (50, 120), (55, 120), (55, 0), (100, 0)]
        shortcut = [(x, 0) for x in range(101)]
        self.assertLess(build.directed_offset(shortcut, road)[0], 4)
        self.assertEqual(build.directed_offset(road, shortcut)[0], 120)

    def test_previous_width_misses_hairpin(self):
        audit = self.configured(round_m=6, spacing=1, half_width=2.8)
        reverse = audit["axis"]["max_offset_from_course"]
        self.assertEqual(reverse["route_vertex"], 91)
        self.assertAlmostEqual(reverse["meters"], 3.8154, places=3)
        self.assertLess(audit["axis"]["max_offset_from_route"]["meters"], 2.8)
        self.assertTrue(any("Input vertex 91" in w for w in audit["warnings"]))

    def test_engine_precision_warning(self):
        audit = self.configured(place=[0, 200000, 0])
        self.assertTrue(any("32-bit" in w for w in audit["warnings"]))

    def test_large_rounding_warns(self):
        audit = self.configured(round_m=40)
        self.assertGreater(audit["axis"]["max_offset_from_route"]["meters"], 20)
        self.assertTrue(any("corner cuts" in w for w in audit["warnings"]))

    def test_checkpoint_warning_and_escaping(self):
        audit = self.configured(
            half_width=2.8,
            spacing=1,
            round_m=6,
            checkpoint_names=["Start", "W", "E", "<img src=x>", "Beach"],
        )
        point = audit["checkpoints"][3]
        self.assertTrue(point["outside"])
        self.assertEqual(point["osm_node"], 1039322075)
        self.assertTrue(any("Checkpoint 4" in w for w in audit["warnings"]))
        for filename in ("map.html", "report.html"):
            page = (self.out / filename).read_text(encoding="utf-8")
            self.assertIn("<td>1039322075</td>", page)
            self.assertIn("&lt;img src=x&gt;", page)
            self.assertNotIn("<img src=x>", page)
            self.assertEqual(page.count("<script>"), 1)
            self.assertIn("script-src 'sha256-", page)

    def test_custom_checkpoints(self):
        cfg = self.out.parent / "line.json"
        cfg.write_text(
            json.dumps(
                {
                    "geojson": str(EXAMPLES.parent / "synthetic.geojson"),
                    "checkpoint_vertices": [1, 2],
                    "checkpoint_names": ["West", "East"],
                }
            ),
            encoding="utf-8",
        )
        stops = build.build(cfg, self.out)["checkpoints"]
        self.assertEqual([s["role"] for s in stops], ["Start", "Via", "Via", "End"])
        self.assertEqual(stops[1]["name"], "West")
        self.assertGreater(stops[-1]["distance_m"], stops[1]["distance_m"])

    def test_invalid_options(self):
        for options in (
            {"place": [1, 2]},
            {"place": [0, True, 0]},
            {"attribution": []},
            {"id": 5},
            {"checkpoint_names": ["A"]},
            {"checkpoint_vertices": [1, 2]},
            {"place": [0, 2e7, 0]},
            {"place": [1e30, 0, 0]},
            {"smooth_m": 0, "protected": [[0, 1]]},
        ):
            with (
                self.subTest(options=options),
                self.assertRaises((ValueError, TypeError)),
            ):
                self.configured(**options)
            self.assertFalse(self.out.exists())

    def test_raw_corners(self):
        cfg = self.out.parent / "input.json"
        cfg.write_text(
            json.dumps({"geojson": str(EXAMPLES.parent / "synthetic.geojson")}),
            encoding="utf-8",
        )
        self.assertTrue(build.build(cfg, self.out)["errors"])
        self.assertTrue((self.out / "report.html").is_file())

    def test_galicia_bridges_refuse_a_changed_route(self):
        # One extra vertex on the ramp (as an OSM way split would add) moves the real deck end to index 20,
        # which the grid puts 6 m lower over the water. The pinned digest stops the build instead.
        source = EXAMPLES / "galicia"
        cfg = build.read(source / "config.json")
        route = build.read(source / "expected" / "route.geojson")
        c = route["geometry"]["coordinates"]
        c.insert(4, [(c[3][0] + c[4][0]) / 2, (c[3][1] + c[4][1]) / 2])
        tmp = self.out.parent
        (tmp / "route.geojson").write_text(json.dumps(route), encoding="utf-8")
        for key in ("network", "checkpoints", "context"):
            del cfg[key]
        cfg.update(geojson="route.geojson", dem=str(source / cfg["dem"]))
        unpinned = dict(cfg)
        del unpinned["bridges_sha256"]
        (tmp / "unpinned.json").write_text(json.dumps(unpinned), encoding="utf-8")
        build.build(tmp / "unpinned.json", tmp / "unpinned")  # silently wrong
        deck = build.read(tmp / "unpinned" / "elevated.geojson")
        deck = deck["geometry"]["coordinates"]
        self.assertLess(deck[20][2], 7)
        (tmp / "input.json").write_text(json.dumps(cfg), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "bridges were set for another line"):
            build.build(tmp / "input.json", self.out)
        self.assertFalse(self.out.exists())

    def test_bad_config(self):
        cfg = self.out.parent / "input.json"
        for text in (
            '{"spacing":NaN}',
            '{"typo":1}',
            "{}",
            '{"geojson":"a","network":"b"}',
            '{"geojson":"a","bridges_sha256":"0"}',
        ):
            cfg.write_text(text, encoding="utf-8")
            with self.assertRaises(ValueError):
                build.build(cfg, self.out)
            self.assertFalse(self.out.exists())
