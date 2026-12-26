"""Cross-check the reference against the game without importing Blender."""

import json
import re
import unittest
from pathlib import Path

kit = Path(__file__).resolve().parents[1]
ref = json.loads((kit / "reference.json").read_text())
source = (kit.parents[2] / "unreal/Source/TayeletRacer/Race/Kart.cpp").read_text()


class Reference(unittest.TestCase):
    def test_mounts(self):
        for key in ("SeatAt", "HelmAt"):
            match = re.search(r"\b" + key + r"\(([^)]+)\)", source)
            self.assertIsNotNone(match)
            self.assertEqual(list(map(float, match[1].split(","))), ref[key])

    def test_column(self):
        self.assertEqual(
            float(re.search(r"HelmTilt\s*=\s*([\d.-]+)", source)[1]), ref["HelmTilt"]
        )

    def test_hubs(self):
        for a, b in (ref["hubs"][:2], ref["hubs"][2:]):
            self.assertEqual(a, [b[0], -b[1], b[2]])
        self.assertEqual(ref["hubs"][0][0] - ref["hubs"][2][0], 105)

    def test_timing(self):
        self.assertEqual(ref["frames"] - 1, 20 * ref["fps"])
        self.assertEqual(ref["steering"], list(range(1, 98, 24)))
