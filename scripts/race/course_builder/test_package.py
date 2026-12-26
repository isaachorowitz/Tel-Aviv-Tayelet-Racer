import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import package
import stage_unreal


class MacPackage(unittest.TestCase):
    def test_names(self):
        self.assertEqual(package.app_slug("Hill Circuit_02"), "Hill-Circuit-02")
        for name in ("", "../test", "Run.app", "-x", "a\nb", "a/", "a " * 7, "x" * 61):
            with self.subTest(name=name), self.assertRaises(ValueError):
                package.app_slug(name)

    def test_archive_layouts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(RuntimeError):
                package.archived_app(root)
            for parent in (root, root / "Mac"):
                app = parent / "TayeletRacer.app"
                app.mkdir(parents=True)
                self.assertEqual(package.archived_app(root), app)
                app.rmdir()
            (root / "TayeletRacer.app").mkdir()
            (root / "Mac/TayeletRacer.app").mkdir()
            with self.assertRaises(RuntimeError):
                package.archived_app(root)

    def test_config_uses_row_id_and_single_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)
            dest = src / "copy"
            row = {
                "id": "city-loop_7",
                "title": "My route",
                "x": list(range(101)),
                "y": [0] * 101,
                "z": [0] * 101,
                "w": [4] * 101,
                "o": [0] * 101,
                "v": [7] * 101,
            }
            (src / "course.json").write_text(json.dumps(row))
            stage_unreal.stage(src, dest)
            bundle = package.configure(dest, "City Drive")
            self.assertEqual(bundle, "local.coursepreview.city-drive")
            root = dest / "unreal"
            game = (root / "Config/DefaultGame.ini").read_text()
            engine = (root / "Config/DefaultEngine.ini").read_text()
            mode = (root / "Source/TayeletRacer/PreviewMode.cpp").read_text()
            self.assertIn("-RaceDrive=city-loop_7 ", mode)
            self.assertIn("ProjectName=City Drive", game)
            self.assertEqual(game.count("+MapsToCook="), 1)
            self.assertIn(package.MAP, game)
            self.assertIn("GameDefaultMap=" + package.MAP, engine)
            self.assertIn("TayeletRacer.PreviewMode", engine)
            self.assertNotIn("COURSE_ID_HERE", mode)
            self.assertTrue((dest / "scripts/race/package.sh").is_file())

    @patch("package.sys.platform", "darwin")
    @patch("package.platform.machine", return_value="arm64")
    @patch("package.subprocess.run")
    def test_no_overwrite_or_missing_credits(self, run, machine):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            credit = root / "ATTRIBUTION.txt"
            credit.write_text("   ")
            with self.assertRaisesRegex(ValueError, "credits"):
                package.package(root, root / "out", "Example")
            credit.write_text("Synthetic example")
            with self.assertRaises(FileExistsError):
                package.package(root, root, "Example")
            run.assert_not_called()
