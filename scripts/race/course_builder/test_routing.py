"""Tests for routing.py. Run: python3 -m unittest discover -s scripts/race/course_builder"""

import copy
import json
import unittest
from pathlib import Path

import course
import routing

HERE = Path(__file__).resolve().parent
GALICIA = HERE / "examples" / "galicia"

# Made-up grid near 10° E, 45° N, about 80 m apart, not a real place.
#   1 - 2 - 3
#   |   |   |
#   4 - 5 - 6
POS = {
    1: (10.000, 45.001),
    2: (10.001, 45.001),
    3: (10.002, 45.001),
    4: (10.000, 45.000),
    5: (10.001, 45.000),
    6: (10.002, 45.000),
}


def way(wid, nodes, **tags):
    tags.setdefault("highway", "residential")
    return {
        "id": wid,
        "tags": tags,
        "nodes": nodes,
        "coords": [list(POS[n]) for n in nodes],
    }


def net(*ways):
    return {"ways": list(ways)}


def overpass(compact, with_geometry=True):
    """The same ways as an Overpass `out body geom` answer, or with separate node elements."""
    elements = []
    for w in compact["ways"]:
        e = {"type": "way", "id": w["id"], "nodes": w["nodes"], "tags": w["tags"]}
        if with_geometry:
            e["geometry"] = [{"lat": c[1], "lon": c[0]} for c in w["coords"]]
        elements.append(e)
    if not with_geometry:
        elements += [
            {"type": "node", "id": n, "lat": p[1], "lon": p[0]} for n, p in POS.items()
        ]
    return {
        "version": 0.6,
        "osm3s": {"timestamp_osm_base": "2026-01-01T00:00:00Z"},
        "elements": elements,
    }


def nodes(feature):
    return feature["properties"]["osm_nodes"]


class Directions(unittest.TestCase):
    def test_oneway_values(self):
        d = routing.directions
        self.assertEqual(d({"highway": "primary"}), (True, True))
        self.assertEqual(d({"highway": "primary", "oneway": "yes"}), (True, False))
        self.assertEqual(d({"highway": "primary", "oneway": "-1"}), (False, True))
        self.assertEqual(d({"highway": "primary", "oneway": "no"}), (True, True))
        self.assertEqual(
            d({"highway": "primary", "oneway": "reversible"}), (False, False)
        )

    def test_implied_oneway(self):
        d = routing.directions
        self.assertEqual(
            d({"highway": "secondary", "junction": "roundabout"}), (True, False)
        )
        self.assertEqual(
            d({"highway": "secondary", "junction": "circular"}), (True, False)
        )
        self.assertEqual(
            d({"highway": "secondary", "junction": "roundabout", "oneway": "no"}),
            (True, True),
        )
        self.assertEqual(d({"highway": "motorway"}), (True, False))

    def test_not_drivable(self):
        d = routing.directions
        self.assertEqual(d({"highway": "footway"}), (False, False))
        self.assertEqual(d({"natural": "coastline"}), (False, False))
        self.assertEqual(
            d({"highway": "residential", "access": "private"}), (False, False)
        )
        self.assertEqual(
            d({"highway": "residential", "motor_vehicle": "no"}), (False, False)
        )
        self.assertEqual(
            d({"highway": "service"}, routing.DRIVABLE | {"service"}), (True, True)
        )

    def test_most_specific_access_key_decides(self):
        d = routing.directions
        self.assertEqual(
            d({"highway": "residential", "access": "no", "motor_vehicle": "yes"}),
            (True, True),
        )
        self.assertEqual(
            d({"highway": "residential", "vehicle": "no", "motorcar": "yes"}),
            (True, True),
        )
        self.assertEqual(
            d({"highway": "residential", "access": "yes", "motorcar": "no"}),
            (False, False),
        )
        self.assertEqual(
            d({"highway": "residential", "access": "destination"}), (True, True)
        )
        for only in ("agricultural", "forestry"):
            self.assertEqual(
                d({"highway": "residential", "motor_vehicle": only}), (False, False)
            )


class Route(unittest.TestCase):
    def test_shortest_and_output(self):
        r = routing.route(
            net(way(10, [1, 2, 3]), way(11, [1, 4, 5, 6]), way(12, [6, 3])), [1, 3]
        )
        self.assertEqual(nodes(r), [1, 2, 3])
        self.assertEqual(
            r["geometry"]["coordinates"], [list(POS[n]) for n in (1, 2, 3)]
        )
        p = r["properties"]
        self.assertEqual(p["osm_ways"], [10])
        self.assertEqual(
            p["checkpoints"],
            [{"osm_node": 1, "vertex": 0}, {"osm_node": 3, "vertex": 2}],
        )
        self.assertEqual(p["license"], "ODbL-1.0")
        self.assertAlmostEqual(p["length_m"], 158.0, delta=1)
        coords, _ = course.find_line(r)
        self.assertEqual(len(coords), 3)

    def test_respects_oneway(self):
        roads = net(
            way(10, [3, 2, 1], oneway="yes"), way(11, [1, 4, 5, 6]), way(12, [6, 3])
        )
        self.assertEqual(nodes(routing.route(roads, [1, 3])), [1, 4, 5, 6, 3])
        self.assertEqual(nodes(routing.route(roads, [3, 1])), [3, 2, 1])
        roads["ways"][0] = way(10, [1, 2, 3], oneway="-1")
        self.assertEqual(nodes(routing.route(roads, [1, 3])), [1, 4, 5, 6, 3])

    def test_roundabout_one_way(self):
        ring = way(10, [2, 3, 6, 5, 2], junction="roundabout")
        r = routing.route(net(ring), [2, 5])
        self.assertEqual(nodes(r), [2, 3, 6, 5])

    def test_via_checkpoints_and_closed_circuit(self):
        roads = net(way(10, [1, 2, 3]), way(11, [1, 4, 5, 6]), way(12, [6, 3]))
        r = routing.route(roads, [1, 3, 5, 1])
        self.assertEqual(nodes(r), [1, 2, 3, 6, 5, 4, 1])
        self.assertEqual(
            [c["vertex"] for c in r["properties"]["checkpoints"]], [0, 2, 4, 6]
        )
        self.assertEqual(r["properties"]["osm_ways"], [10, 12, 11])

    def test_exact_tie_goes_to_lowest_node_id(self):
        # A diamond symmetric about its meridian: both sides have the same length.
        a, b, c, d = [0.0, 0.0], [-0.001, 0.001], [0.001, 0.001], [0.0, 0.002]
        west = {"id": 1, "tags": {"highway": "residential"}, "nodes": [10, 30, 40]}
        east = {"id": 2, "tags": {"highway": "residential"}, "nodes": [10, 20, 40]}
        for coords_west, coords_east in (
            ([a, b, d], [a, c, d]),
            ([a, c, d], [a, b, d]),
        ):
            roads = {
                "ways": [
                    dict(west, coords=coords_west),
                    dict(east, coords=coords_east),
                ]
            }
            self.assertEqual(nodes(routing.route(roads, [10, 40])), [10, 20, 40])
            roads["ways"].reverse()
            self.assertEqual(nodes(routing.route(roads, [10, 40])), [10, 20, 40])

    def test_tie_is_stable(self):
        square = [way(10, [1, 2, 5]), way(11, [1, 4, 5])]
        a = routing.route(net(*square), [1, 5])
        b = routing.route(net(*reversed(square)), [1, 5])
        self.assertEqual(a, b)
        self.assertEqual(nodes(a), [1, 2, 5])

    def test_parallel_ways_keep_lowest_id(self):
        r = routing.route(net(way(20, [1, 2]), way(10, [1, 2])), [1, 2])
        self.assertEqual(r["properties"]["osm_ways"], [10])

    def test_overpass_formats_match_compact(self):
        roads = net(
            way(10, [3, 2, 1], oneway="yes"), way(11, [1, 4, 5, 6]), way(12, [6, 3])
        )
        want = routing.route(roads, [1, 3])
        for geometry in (True, False):
            got = routing.route(overpass(roads, geometry), [1, 3])
            self.assertEqual(got["geometry"], want["geometry"])
            self.assertEqual(
                got["properties"]["osm_base_timestamp"], "2026-01-01T00:00:00Z"
            )

    def test_custom_highways(self):
        roads = net(way(10, [1, 2], highway="service"))
        with self.assertRaisesRegex(ValueError, "on no drivable way"):
            routing.route(roads, [1, 2])
        self.assertEqual(
            nodes(routing.route(roads, [1, 2], highways={"service"})), [1, 2]
        )


class Errors(unittest.TestCase):
    roads = net(way(10, [1, 2, 3], oneway="yes"), way(11, [4, 5], highway="footway"))

    def check(self, pattern, roads, checkpoints):
        with self.assertRaisesRegex(ValueError, pattern):
            routing.route(roads, checkpoints)

    def test_checkpoints(self):
        self.check("at least two", self.roads, [1])
        self.check("at least two", self.roads, "1,3")
        self.check("integer OSM id", self.roads, [1, True])
        self.check("integer OSM id", self.roads, [1, "3"])
        self.check(r"node 9\) is not in the network", self.roads, [1, 9])
        self.check(r"node 4\) is on no drivable way", self.roads, [1, 4])
        self.check("are the same node 2", self.roads, [1, 2, 2])

    def test_no_path(self):
        self.check(
            r"no drivable path from node 3 \(checkpoint 0\) to node 1",
            self.roads,
            [3, 1],
        )
        self.check("no drivable path", net(way(10, [1, 2]), way(11, [4, 5])), [1, 5])

    def test_u_turn(self):
        self.check("between nodes 2 and 3 twice", net(way(10, [1, 2, 3])), [1, 3, 2])

    def test_bad_network(self):
        self.check("JSON object", [], [1, 2])
        self.check('"ways" list', {"type": "FeatureCollection"}, [1, 2])
        self.check(
            "same length",
            {"ways": [{"id": 1, "nodes": [1, 2], "coords": [[0, 0]]}]},
            [1, 2],
        )
        self.check(
            "outside WGS84",
            {"ways": [{"id": 1, "nodes": [1, 2], "coords": [[0, 0], [200, 0]]}]},
            [1, 2],
        )
        self.check(
            "bad coordinate",
            {"ways": [{"id": 1, "nodes": [1, 2], "coords": [[0, 0], [0, "x"]]}]},
            [1, 2],
        )
        bare = {
            "elements": [
                {
                    "type": "way",
                    "id": 7,
                    "nodes": [1, 2],
                    "tags": {"highway": "primary"},
                }
            ]
        }
        self.check("way 7 node 1 has no position", bare, [1, 2])
        bare["elements"][0]["nodes"] = [[1], 2]
        self.check("node in way 7 must be an integer", bare, [1, 2])

    def test_bad_tags(self):
        for tags, pattern in (
            ({"highway": ["primary"]}, "way 10 tag highway must be text"),
            (
                {"highway": "primary", "oneway": True},
                "way 10 tag oneway must be text",
            ),
            ({"highway": "primary", "access": {"no": 1}}, "tag access must be text"),
            (["highway", "primary"], "way 10 tags must be an object"),
        ):
            roads = net(way(10, [1, 2]))
            roads["ways"][0]["tags"] = tags
            self.check(pattern, roads, [1, 2])
            self.check(pattern, overpass(roads), [1, 2])
        roads = net(way(10, [1, 2], lanes=2))
        self.assertEqual(nodes(routing.route(roads, [1, 2])), [1, 2])

    def test_overpass_error_remark(self):
        answer = overpass(net(way(10, [1, 2])))
        answer["remark"] = (
            'runtime error: Query timed out in "query" at line 1 after 61 seconds.'
        )
        self.check("Overpass answer is incomplete", answer, [1, 2])

    def test_highways_string(self):
        roads = net(way(10, [1, 2], highway="ice"))
        with self.assertRaisesRegex(TypeError, "not a string"):
            routing.route(roads, [1, 2], highways="service")


class Galicia(unittest.TestCase):
    """The offline example reproduces the 151-vertex A Pasaxe course."""

    def setUp(self):
        self.network = json.loads((GALICIA / "osm.json").read_text(encoding="utf-8"))
        self.checkpoints = json.loads(
            (GALICIA / "checkpoints.json").read_text(encoding="utf-8")
        )
        self.expected = json.loads(
            (GALICIA / "expected/route.geojson").read_text(encoding="utf-8")
        )

    def test_reproduces_example(self):
        r = routing.route(self.network, self.checkpoints)
        self.assertEqual(r, self.expected)
        self.assertEqual(len(r["geometry"]["coordinates"]), 151)
        self.assertEqual(
            [c["vertex"] for c in r["properties"]["checkpoints"]], [0, 18, 19, 60, 150]
        )
        self.assertEqual(r["properties"]["osm_base_timestamp"], "2026-12-25T14:27:36Z")

    def test_example_needs_oneway_rules(self):
        with self.assertRaisesRegex(ValueError, "no drivable path"):
            routing.route(self.network, self.checkpoints[::-1])
        two_way = copy.deepcopy(self.network)
        for w in two_way["ways"]:
            w["tags"]["oneway"] = "no"
        self.assertLess(
            len(routing.route(two_way, self.checkpoints)["geometry"]["coordinates"]),
            151,
        )

    def test_example_has_only_roads(self):
        self.assertTrue(
            all(
                w["tags"].get("highway") in routing.DRIVABLE
                for w in self.network["ways"]
            )
        )
        self.assertTrue(
            all(len(c) == 2 for w in self.network["ways"] for c in w["coords"])
        )


if __name__ == "__main__":
    unittest.main()
