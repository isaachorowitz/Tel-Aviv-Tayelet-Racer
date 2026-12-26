import json
import struct
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import stage_unreal as preview


class UnrealPreview(unittest.TestCase):
    def test_face_order_centimeters_and_slot(self):
        data = preview.tlv([(0, 0, 1), (0, 1, 1), (1, 0, 1)], [(0, 1, 2)])
        self.assertEqual(len(data), 84)
        self.assertEqual(struct.unpack_from("<4sI", data), (b"TLV1", 1))
        self.assertEqual(
            struct.unpack_from("<9f", data, 8), (0, 0, 100, 100, 0, 100, 0, 100, 100)
        )
        self.assertEqual(struct.unpack_from("<i", data, 80), (0,))

    def test_grid_and_finish(self):
        row = {"x": [0, 20, 100], "y": [0, 0, 0], "z": [0, 0, 0], "w": [3, 3, 3]}
        start, finish = preview.gates(row)
        self.assertEqual(start[1], 8)
        self.assertEqual(finish[1], 74)

    def test_isolated_copy(self):
        source = preview.HERE / "examples/galicia/expected"
        survey = Path("unreal/Content/Survey/courses.json")
        original = (preview.HERE.parents[2] / survey).read_bytes()
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "demo"
            preview.stage(source, out)
            rows = json.loads((out / survey).read_bytes())
            self.assertEqual(rows[:-1], json.loads(original))
            marks = rows[-1].pop("places")
            self.assertEqual(len(marks), 5)
            self.assertAlmostEqual(marks[1][0], 338.43, places=2)
            self.assertEqual(marks[-1][1], "Bastiagueiro")
            self.assertEqual(
                rows[-1], json.loads((source / "course.json").read_bytes())
            )
            self.assertEqual((out / "road.tlv").stat().st_size, 8 + 4364 * 76)
            self.assertEqual(
                (out / "ATTRIBUTION.txt").read_bytes(),
                (source / "ATTRIBUTION.txt").read_bytes(),
            )
            with self.assertRaises(FileExistsError):
                preview.stage(source, out)
            self.assertEqual((preview.HERE.parents[2] / survey).read_bytes(), original)

    def test_places_keep_source_indices_after_repeated_vertex(self):
        route = {
            "type": "LineString",
            "coordinates": [[0, 0], [0.001, 0], [0.001, 0], [0.002, 0]],
        }
        row, _ = preview.course.build(route, course_id="test", title="Test")
        audit = {"checkpoints": [{"vertex": 3, "name": "End"}]}
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "route.geojson").write_text(json.dumps(route))
            (folder / "validation.json").write_text(json.dumps(audit))
            self.assertEqual(preview.places(folder, row), [[row["x"][-1], "End"]])

    def test_landmarks(self):
        src = preview.HERE / "examples/galicia/expected"
        row = json.loads((src / "course.json").read_bytes())
        marks = preview.places(src, row, src.parent / "landmarks.json")
        self.assertEqual(len(marks), 13)
        self.assertEqual(marks[4][1], "Perillo · Che Guevara")
        self.assertEqual(marks[6][1], "Rúa do Xuncal")
        self.assertTrue(all(b[0] > a[0] for a, b in zip(marks, marks[1:])))
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "extra.json"
            for node in (-1, 265569197):
                path.write_text(json.dumps([{"osm_node": node, "name": "Bad"}]))
                with self.assertRaises(ValueError):
                    preview.places(src, row, path)

    def test_reject_duplicate_and_fold(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            row = json.loads(
                (preview.HERE / "examples/galicia/expected/course.json").read_bytes()
            )
            row["id"] = json.loads(
                (
                    preview.HERE.parents[2] / "unreal/Content/Survey/courses.json"
                ).read_bytes()
            )[0]["id"]
            (path / "course.json").write_text(json.dumps(row))
            with self.assertRaisesRegex(ValueError, "already exists"):
                preview.stage(path, path / "copy")
            row["id"] = "fold"
            row["w"] = [25] * len(row["x"])
            (path / "course.json").write_text(json.dumps(row))
            with self.assertRaisesRegex(ValueError, "clean mesh"):
                preview.stage(path, path / "copy")
            self.assertFalse((path / "copy").exists())
