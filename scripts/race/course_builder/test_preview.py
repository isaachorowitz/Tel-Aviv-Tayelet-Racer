"""Tests for preview.py. Run: python3 -m unittest discover -s scripts/race/course_builder"""

import json
import math
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import course
import preview

HERE = Path(__file__).resolve().parent
GALICIA = HERE / "examples" / "galicia"
NS = "{http://www.w3.org/2000/svg}"
LINE = {
    "type": "Feature",
    "properties": {"id": "test", "title": "Test <Loop> & Co"},
    "geometry": {
        "type": "LineString",
        "coordinates": [
            [2.0, 41.0, 10],
            [2.002, 41.0, 14],
            [2.002, 41.001, 12],
            [2.003, 41.0015, 20],
        ],
    },
}


def build(place=(0.0, 0.0, 0.0), doc=LINE):
    return course.build(doc, place=place, spacing=2.0)[0]


def feature(kind, geometry, **props):
    return {
        "type": "Feature",
        "properties": {"kind": kind, **props},
        "geometry": geometry,
    }


def collection(*features, **extra):
    return {"type": "FeatureCollection", "features": list(features), **extra}


def circles(svg):
    return [
        (float(c.get("cx")), float(c.get("cy")))
        for c in ET.fromstring(svg).iter(NS + "circle")
    ]


class MapTest(unittest.TestCase):
    def test_plain_map_is_valid_svg(self):
        svg = preview.map_svg(build())
        root = ET.fromstring(svg)
        self.assertEqual(root.tag, NS + "svg")
        self.assertIn("Test &lt;Loop&gt; &amp; Co", svg)
        self.assertIn("Local meters", svg)
        self.assertNotIn("<script", svg)

    def test_context_lines_up_with_origin_and_place(self):
        place = (500.0, -250.0, 3.0)
        row = build(place)
        start = LINE["geometry"]["coordinates"][0][:2]
        ctx = collection(
            feature("marker", {"type": "Point", "coordinates": start}, name="Start"),
            feature(
                "land",
                {
                    "type": "Polygon",
                    "coordinates": [
                        [[1.9, 40.9], [2.1, 40.9], [2.1, 41.1], [1.9, 40.9]]
                    ],
                },
            ),
            feature(
                "road",
                {"type": "LineString", "coordinates": [[2.0, 41.0], [2.003, 41.002]]},
                **{"class": "major"},
            ),
            feature(
                "label",
                {"type": "Point", "coordinates": [2.001, 41.0005]},
                name="Bay",
                angle=-30,
            ),
            attribution="Example data",
            background="water",
        )
        svg = preview.map_svg(row, context=ctx, origin=start, place=place)
        ET.fromstring(svg)
        route_start, marker = circles(svg)
        self.assertAlmostEqual(route_start[0], marker[0], delta=0.11)
        self.assertAlmostEqual(route_start[1], marker[1], delta=0.11)
        self.assertIn("Example data", svg)
        # A wrong place shifts the marker away from the route.
        far = circles(preview.map_svg(row, context=ctx, origin=start))[1]
        self.assertGreater(math.dist(far, route_start), 50)

    def test_context_text_is_escaped(self):
        ctx = collection(
            feature(
                "marker",
                {"type": "Point", "coordinates": [2.001, 41.0]},
                name='<script>"x"</script>',
            ),
            attribution="<b>A & B</b>",
        )
        svg = preview.map_svg(build(), context=ctx, origin=(2.0, 41.0))
        ET.fromstring(svg)
        self.assertNotIn("<script", svg)
        self.assertIn("&lt;b&gt;A &amp; B&lt;/b&gt;", svg)

    def test_bad_context_is_refused(self):
        row = build()
        point = {"type": "Point", "coordinates": [2.0, 41.0]}
        cases = [
            ({"type": "Feature"}, (2.0, 41.0)),
            (
                collection(
                    feature(
                        "lake",
                        {
                            "type": "Polygon",
                            "coordinates": [[[2, 41], [2.1, 41], [2, 41.1]]],
                        },
                    )
                ),
                (2, 41),
            ),
            (collection(feature("marker", point)), (2.0, 41.0)),
            (collection(feature("road", point)), (2.0, 41.0)),
            (
                collection(
                    feature(
                        "road",
                        {"type": "LineString", "coordinates": [[2, 41], [2, 41.1]]},
                        **{"class": "x"},
                    )
                ),
                (2, 41),
            ),
            (
                collection(
                    feature(
                        "marker", {"type": "Point", "coordinates": [200, 41]}, name="A"
                    )
                ),
                (2.0, 41.0),
            ),
            (
                collection(
                    feature(
                        "marker", {"type": "Point", "coordinates": [2, "41"]}, name="A"
                    )
                ),
                (2.0, 41.0),
            ),
            (
                collection(feature("marker", point, name="A", dx=float("nan"))),
                (2.0, 41.0),
            ),
            (collection(background="sky"), (2.0, 41.0)),
            (collection(), None),
            (collection(), (2.0, 89.0)),
            (collection(), "2,41"),
        ]
        for ctx, origin in cases:
            with self.subTest(ctx=ctx, origin=origin), self.assertRaises(ValueError):
                preview.map_svg(row, context=ctx, origin=origin)

    def test_bad_place_is_refused(self):
        for place in ((0, "1", 0), (0, float("inf"), 0), (0,), None):
            with self.subTest(place=place), self.assertRaises(ValueError):
                preview.map_svg(
                    build(), context=collection(), origin=(2.0, 41.0), place=place
                )

    def test_broken_row_is_refused(self):
        row = build()
        row["z"] = row["z"][:-1]
        for fn in (preview.map_svg, preview.profile_svg):
            with self.assertRaises(ValueError):
                fn(row)
        with self.assertRaises(ValueError):
            preview.map_svg("not a row")

    def test_long_rows_are_thinned(self):
        long = dict(
            LINE,
            geometry={"type": "LineString", "coordinates": [[2.0, 41.0], [2.1, 41.0]]},
        )
        row = course.build(long, spacing=0.5)[0]
        self.assertGreater(len(row["x"]), 16000)
        svg = preview.map_svg(row)
        self.assertLess(len(svg), 40000)
        self.assertLess(len(preview.profile_svg(row)), 40000)


class ProfileTest(unittest.TestCase):
    def test_profile_reports_climb_and_grade(self):
        svg = preview.profile_svg(build())
        ET.fromstring(svg)
        st = preview.stats(build())
        self.assertAlmostEqual(st["climb"], 12.0, delta=0.1)
        self.assertAlmostEqual(st["descent"], 2.0, delta=0.1)
        self.assertGreater(st["steepest_up"], 0.02)
        self.assertLess(st["steepest_down"], 0)
        self.assertIn(f"climb {st['climb']:,.1f} m", svg)

    def test_flat_profile(self):
        flat = dict(
            LINE,
            geometry={
                "type": "LineString",
                "coordinates": [[2.0, 41.0], [2.001, 41.0]],
            },
        )
        svg = preview.profile_svg(course.build(flat)[0])
        ET.fromstring(svg)
        self.assertIn("steepest +0.0% / +0.0%", svg)


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.row = build()
        self.map = preview.map_svg(self.row)
        self.profile = preview.profile_svg(self.row)

    def test_report_is_static_and_escaped(self):
        audit = {
            "errors": ["bad <i>join</i>"],
            "warnings": ['grade & "ramp"'],
            "max<grade>": 0.12,
            "joins": [1, 2],
        }
        page = preview.report_html(
            self.row, audit, self.map, self.profile, "© <Data> contributors"
        )
        self.assertTrue(page.startswith("<!DOCTYPE html>"))
        self.assertIn("Content-Security-Policy", page)
        self.assertNotIn("<script", page)
        self.assertNotIn("http://", page.replace("http://www.w3.org/2000/svg", ""))
        self.assertNotIn("https://", page)
        for text in (
            "bad &lt;i&gt;join&lt;/i&gt;",
            "grade &amp; &quot;ramp&quot;",
            "max&lt;grade&gt;",
            "© &lt;Data&gt;",
        ):
            self.assertIn(text, page)
        self.assertIn("1 error", page)
        self.assertIn("Test &lt;Loop&gt; &amp; Co", page)

    def test_report_without_errors(self):
        page = preview.report_html(
            self.row, {"errors": [], "warnings": []}, self.map, self.profile, ""
        )
        self.assertIn("No errors", page)
        self.assertNotIn("<footer>", page)

    def test_report_refuses_bad_input(self):
        good = {"errors": [], "warnings": []}
        cases = [
            (self.row, {"errors": []}, self.map, self.profile, ""),
            (self.row, {"errors": [1], "warnings": []}, self.map, self.profile, ""),
            (self.row, [], self.map, self.profile, ""),
            (self.row, good, "<div/>", self.profile, ""),
            (
                self.row,
                good,
                self.map.replace("<title>", "<script>x</script><title>"),
                self.profile,
                "",
            ),
            (
                self.row,
                good,
                self.map,
                self.profile.replace("<rect", '<rect onload="x"', 1),
                "",
            ),
            (
                self.row,
                good,
                self.map,
                self.profile.replace(
                    "<rect", '<image href="https://x/y.png"/><rect', 1
                ),
                "",
            ),
            (self.row, good, self.map, self.profile, None),
        ]
        for args in cases:
            with self.subTest(args=args[1:2] + args[4:]), self.assertRaises(ValueError):
                preview.report_html(*args)


class RobustnessTest(unittest.TestCase):
    """Regressions found in the step 7-8 review (REVIEW.md at the repository root of the review copy)."""

    def test_text_xml_forbids_is_replaced(self):
        # A JSON title such as "A\u000bB" passes course.build; the standalone SVG must still parse.
        doc = dict(LINE, properties={"id": "t", "title": "A\u000bB \ud800 \x00"})
        row = course.build(doc, spacing=2.0)[0]
        ctx = collection(
            feature(
                "marker", {"type": "Point", "coordinates": [2.001, 41.0]}, name="x\x1fy"
            ),
            attribution="\x0c© Data",
        )
        audit = {"errors": ["bad\x00"], "warnings": [], "note": "\udfff"}
        svgs = [
            preview.map_svg(row),
            preview.map_svg(row, context=ctx, origin=(2.0, 41.0)),
            preview.profile_svg(row, attribution="\x01credit"),
        ]
        for svg in svgs:
            ET.fromstring(svg)
            svg.encode("utf-8")
        self.assertIn("A\ufffdB", svgs[0])
        page = preview.report_html(row, audit, svgs[0], svgs[2], "\x02c")
        page.encode("utf-8")
        self.assertNotRegex(page, "[\x00-\x08\x0b\x0c\x0e-\x1f]")

    def test_malformed_input_raises_preview_error(self):
        row = build()
        huge = 10**400  # a JSON integer literal that no float can hold
        rows = [
            {"id": "a", "title": "b"},
            {"id": "a", "title": "b", "x": 5},
            dict(row, x=[huge] + row["x"][1:]),
            dict(row, x=[-1e308] + row["x"][1:-1] + [1e308]),
        ]
        for bad in rows:
            for fn in (preview.stats, preview.map_svg, preview.profile_svg):
                with (
                    self.subTest(fn=fn.__name__, keys=sorted(bad)),
                    self.assertRaises(preview.PreviewError),
                ):
                    fn(bad)
        point = {"type": "Point", "coordinates": [2.0, 41.0]}
        line = {"type": "LineString", "coordinates": [[2.0, 41.0], [2.001, 41.0]]}
        contexts = [
            ([], (2.0, 41.0), (0, 0, 0)),
            (collection(feature(["marker"], point, name="A")), (2.0, 41.0), (0, 0, 0)),
            (
                collection(feature("road", line, **{"class": ["major"]})),
                (2.0, 41.0),
                (0, 0, 0),
            ),
            (
                collection(
                    feature(
                        "marker", {"type": "Point", "coordinates": [huge, 41]}, name="A"
                    )
                ),
                (2.0, 41.0),
                (0, 0, 0),
            ),
            (
                collection(feature("marker", point, name="A", dx=huge)),
                (2.0, 41.0),
                (0, 0, 0),
            ),
            (collection(), (2.0, 41.0), (huge, 0, 0)),
            (collection(), (huge, 41.0), (0, 0, 0)),
        ]
        for ctx, origin, place in contexts:
            with (
                self.subTest(ctx=ctx, origin=origin, place=place),
                self.assertRaises(preview.PreviewError),
            ):
                preview.map_svg(row, context=ctx, origin=origin, place=place)
        with self.assertRaisesRegex(preview.PreviewError, "FeatureCollection"):
            preview.map_svg(row, context=[], origin=(2.0, 41.0))

    def test_long_attribution_is_wrapped_not_cut(self):
        credit = (
            "Terrain © Example Survey (CC BY 4.0, https://example.org/licenses/by/4.0/). "
            * 2
        )
        credit += "© OpenStreetMap contributors, ODbL 1.0 LASTWORD"
        ctx = collection(attribution=credit)
        short = ET.fromstring(
            preview.map_svg(build(), context=collection(), origin=(2.0, 41.0))
        )
        svg = preview.map_svg(build(), context=ctx, origin=(2.0, 41.0))
        root = ET.fromstring(svg)
        lines = [t.text for t in root.iter(NS + "text") if t.get("x") == "22"]
        self.assertGreater(len(lines), 1)
        self.assertTrue(all(len(t) <= 76 for t in lines))
        self.assertEqual(" ".join(lines), " ".join(credit.split()))
        self.assertNotIn("…", svg.split("</defs>")[1].split('<text x="24"')[0])
        self.assertEqual(
            float(root.get("height")) - float(short.get("height")),
            20 * (len(lines) - 1),
        )

    def test_long_title_leaves_room_for_the_numbers(self):
        title = "Circuito urbano de Santiago de Compostela pola Alameda"
        doc = dict(LINE, properties={"id": "t", "title": title})
        svg = preview.map_svg(course.build(doc, spacing=2.0)[0])
        texts = list(ET.fromstring(svg).iter(NS + "text"))
        title = next(t.text for t in texts if t.get("font-size") == "23")
        info = next(t.text for t in texts if t.get("font-size") == "18")
        self.assertTrue(title.endswith("…"))
        # The same wide-side glyph estimates as preview.py: title from x = 24, numbers end at x = 972.
        self.assertLessEqual(
            24 + len(title) * 23 * 0.6 + 24, 972 - len(info) * 18 * 0.5
        )
        galicia = preview.map_svg(build())
        self.assertIn(
            ">Test &lt;Loop&gt; &amp; Co<", galicia
        )  # short titles are left alone

    def test_explicit_attribution(self):
        row = build()
        plain = preview.profile_svg(row)
        self.assertIn('height="300"', plain)
        credit = "Heights © Example Survey, CC BY 4.0 " * 5
        svg = preview.profile_svg(row, attribution=credit)
        root = ET.fromstring(svg)
        lines = [
            t.text
            for t in root.iter(NS + "text")
            if t.get("x") == "24" and t.get("font-size") == "13"
        ]
        self.assertEqual(" ".join(lines), " ".join(credit.split()))
        self.assertTrue(
            all(
                float(t.get("y")) > 276
                for t in root.iter(NS + "text")
                if t.text in lines
            )
        )
        self.assertGreater(float(root.get("height")), 300)
        mapped = preview.map_svg(
            row,
            context=collection(attribution="OSM"),
            origin=(2.0, 41.0),
            attribution="Mine",
        )
        self.assertIn(">Mine<", mapped)
        self.assertNotIn(">OSM<", mapped)
        for fn in (preview.profile_svg, preview.map_svg):
            with self.assertRaises(preview.PreviewError):
                fn(row, attribution=5)

    def test_report_refuses_more_outside_content(self):
        row = build()
        good = {"errors": [], "warnings": []}
        m, p = preview.map_svg(row), preview.profile_svg(row)
        inserts = [
            "<image href=https://e/x.png />",
            "<style>@import url(https://e/x.css)</style>",
            '<rect style="fill:url(https://e/p.svg#a)"/>',
            '<set attributeName="href" to="https://e"/>',
            '<a href = "//e/x"><text>x</text></a>',
        ]
        for text in inserts:
            with self.subTest(text=text), self.assertRaises(preview.PreviewError):
                preview.report_html(
                    row, good, m.replace("<title>", text + "<title>", 1), p, ""
                )
        tails = [
            '<img src="https://e/x.png">',
            '<meta http-equiv="refresh" content="0;url=https://e">',
            '<form action="https://e"><button>x</button></form>',
            "<p>trailing html</p>",
        ]
        for text in tails:
            with self.subTest(text=text), self.assertRaises(preview.PreviewError):
                preview.report_html(row, good, m, p + text, "")
        local = m.replace(
            "<title>", '<a href="#top"><rect fill="url( \'#g\')"/></a><title>', 1
        )
        self.assertIn("<a href=", preview.report_html(row, good, local, p, ""))

    def test_audit_values_stay_readable(self):
        row = build()
        m, p = preview.map_svg(row), preview.profile_svg(row)
        audit = {
            "errors": [],
            "warnings": [],
            "area": 26074.736,
            "small": 0.0012345,
            "zero": -0.0,
            "mixed": {1: "a", "b": 2},
        }
        page = preview.report_html(row, audit, m, p, "")
        self.assertIn("<td>26,074.736</td>", page)
        self.assertIn("<td>0.001234</td>", page)
        self.assertIn("<th>zero</th><td>0</td>", page)
        self.assertIn("&quot;b&quot;: 2", page)
        loop = {"errors": [], "warnings": []}
        loop["self"] = loop
        with self.assertRaises(preview.PreviewError):
            preview.report_html(row, loop, m, p, "")


class GaliciaContextTest(unittest.TestCase):
    def test_context_file(self):
        ctx = json.loads((GALICIA / "context.json").read_text(encoding="utf-8"))
        self.assertIn("OpenStreetMap", ctx["attribution"])
        self.assertIn("ODbL", ctx["license"])
        kinds = {f["properties"]["kind"] for f in ctx["features"]}
        self.assertEqual(kinds, {"land", "sand", "road", "marker", "label"})
        self.assertTrue(all("osm" in f["properties"] for f in ctx["features"]))

    @unittest.skipUnless(
        (GALICIA / "expected/route.geojson").exists(), "example route not present"
    )
    def test_renders_with_example_route(self):
        doc = json.loads(
            (GALICIA / "expected/route.geojson").read_text(encoding="utf-8")
        )
        ctx = json.loads((GALICIA / "context.json").read_text(encoding="utf-8"))
        row = course.build(doc, course_id="pasaxe")[0]
        origin = course.find_line(doc)[0][0][:2]
        svg = preview.map_svg(row, context=ctx, origin=origin)
        ET.fromstring(svg)
        self.assertIn("Bastiagueiro", svg)
        route_start, first_marker = circles(svg)[:2]
        self.assertLess(math.dist(route_start, first_marker), 0.2)


if __name__ == "__main__":
    unittest.main()
