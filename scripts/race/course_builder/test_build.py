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

    def test_bridge(self):
        audit = build.build(EXAMPLES / "terrain" / "config.json", self.out)
        self.assertFalse(audit["errors"])
        self.assertGreater(audit["axis"]["max_grade"]["grade"], 0)
        self.assertEqual(
            (EXAMPLES / "terrain/elevation.svg").read_text(encoding="utf-8"),
            (self.out / "elevation.svg").read_text(encoding="utf-8"),
        )
        self.assertTrue((self.out / "elevated.geojson").is_file())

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

    def test_raw_corners(self):
        cfg = self.out.parent / "input.json"
        cfg.write_text(
            json.dumps({"geojson": str(EXAMPLES.parent / "synthetic.geojson")}),
            encoding="utf-8",
        )
        self.assertTrue(build.build(cfg, self.out)["errors"])
        self.assertTrue((self.out / "report.html").is_file())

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
