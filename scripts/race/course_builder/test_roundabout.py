import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import build
import elevation
import road
import roundabout as demo


class Perillo(unittest.TestCase):
    def setUp(self):
        self.cfg, self.spec, network, self.base, self.left = demo.inputs()
        self.network = network

    def test_only_the_roundabout_changes(self):
        a, b = self.base["properties"], self.left["properties"]
        before, after = self.spec["before"], self.spec["after"]

        def outside(p):
            n = p["osm_nodes"]
            return n[: n.index(before) + 1], n[n.index(after) :]

        self.assertEqual(outside(a), outside(b))
        self.assertEqual(
            [s["osm_node"] for s in a["checkpoints"]],
            [b["osm_nodes"][s["vertex"]] for s in b["checkpoints"]],
        )
        self.assertEqual(
            self.left["geometry"]["coordinates"][:33],
            self.base["geometry"]["coordinates"][:33],
        )
        self.assertEqual(elevation.line_sha256(self.left), self.spec["bridges_sha256"])

    def test_cannot_drop_a_stop_or_reverse_a_street(self):
        bad = dict(self.spec, way=self.spec["left_link"])
        with self.assertRaisesRegex(ValueError, "simple roundabout"):
            demo.alternate(self.base, self.network, bad)
        self.base["properties"]["checkpoints"].append({"vertex": 41})
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            demo.alternate(self.base, self.network, self.spec)

    def test_untrimmed_turn_folds(self):
        cfg = self.cfg
        raw = demo.alternate(self.base, self.network, dict(self.spec, trim=0))
        line = elevation.elevate(
            raw,
            demo.HERE / cfg["dem"],
            bridges=cfg["bridges"],
            bridges_sha256=self.spec["untrimmed_sha256"],
        )
        row, _ = demo.course.build(
            line, course_id="raw", spacing=cfg["spacing"], half_width=cfg["half_width"]
        )
        row = elevation.smooth(
            build.rounded(row, cfg["round_m"])[0], radius_m=cfg["smooth_m"]
        )
        self.assertTrue(
            any(
                "face" in issue
                for issue in road.inspect_road(row, *road.mesh(row))["errors"]
            )
        )

    def test_comparison(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "perillo"
            stats = demo.render(out)
            for d in stats.values():
                self.assertFalse(
                    d["local_errors"] or d["local_warnings"] or d["course_errors"]
                )
                self.assertTrue(d["course_warnings"])
            self.assertLess(
                stats["alternative"]["radius_m"], stats["original"]["radius_m"]
            )
            self.assertEqual(
                (out / "map.svg").read_bytes(),
                (demo.HERE / "roundabout.svg").read_bytes().replace(b"\r\n", b"\n"),
            )
            for f in (demo.HERE / "expected").iterdir():
                if f.is_file() and not f.name.startswith("."):
                    self.assertEqual(
                        (out / "original" / f.name).read_bytes(),
                        f.read_bytes().replace(b"\r\n", b"\n"),
                    )
