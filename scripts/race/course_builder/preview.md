# Course previews

`preview.py` draws one courses.json row (see `course.py`) as a north-up map SVG, an elevation profile SVG and
a self-contained report. The builder also writes a standalone [map.html](examples/galicia/expected/map.html). Download either HTML file and open it locally. Both use [map.js](map.js) embedded at build time, with no external tiles, fonts or network requests. Static SVGs remain script-free.

Select a number or table entry to focus on that checkpoint. Drag the map to pan, use + and − to zoom or Ctrl/Command and the wheel, and select Fit route to recenter. Toggle Course and Original route independently. The lines are schematic. Use the table to check the numeric offset.

Distance follows the projected 2D source line, before elevation and smoothing. Offset is the shortest distance to the final axis in plan. A red marker and an audit warning flag offsets greater than the half width. This test does not distinguish stacked roads or verify turn restrictions. On a closed route the start and end overlap, so use the table to select each. The builder records these results in `validation.json` under `checkpoints`.

```python
import json
import course, preview

doc = json.load(open("examples/galicia/expected/route.geojson", encoding="utf-8"))
row, length = course.build(doc, course_id="pasaxe")
origin = course.find_line(doc)[0][0][:2]  # what build used when no origin was given
context = json.load(open("examples/galicia/context.json", encoding="utf-8"))

map_svg = preview.map_svg(row, context=context, origin=origin, place=(0, 0, 0))
profile_svg = preview.profile_svg(row)
audit = {"errors": [], "warnings": [], "samples": len(row["x"])}
page = preview.report_html(
    row,
    audit,
    map_svg,
    profile_svg,
    context["attribution"] + " · " + context["license"],
)
```

## API

- `map_svg(row, *, context=None, origin=None, place=(0, 0, 0), attribution=None) -> str`. The course on a
  dark map with a scale bar, a north arrow, a white start dot, direction arrows and a checkered finish line
  26 m before the last sample, where RaceMode puts it. Without a context it draws a grid in local meters.
  With a context it needs `origin`, the WGS84 `(lon, lat)` that `course.build` mapped to x = y = 0, and the
  same `place` shift, so the context lands on the row. The footer shows the context's `attribution` and
  `license`; a non-empty `attribution` string replaces them, for example to credit the elevation model too.
- `profile_svg(row, *, attribution=None) -> str`. Height against distance along the course, with total
  climb and descent and the steepest grade up and down measured over at least 10 m of plan distance, so one
  noisy sample does not set it. A non-empty `attribution` is printed under the chart and makes it taller;
  pass it when the heights come from a licensed elevation model, such as the CC BY 4.0 MDT05 grid.
- `report_html(row, audit, map_svg, profile_svg, attribution) -> str`. One page with the error count, both
  SVGs inline, a course summary, the audit's `errors` and `warnings` (lists of strings) and every other audit
  key as a table. Numbers are shown in plain digits to the millimeter (`26,074.736`, not `2.607e+04`);
  values that are not numbers or strings are shown as JSON.
- `stats(row) -> dict`. The numbers the three views share: samples, length through the samples, extent,
  elevation range, climb, descent, steepest grades and the ranges of w, o and v.

Every function raises `PreviewError`, a `ValueError`, with a message that names the bad part: a row that
breaks the `course.check_row` contract (including a missing array or a number too large for a float), a
context that is not a FeatureCollection, a feature of an unknown kind, a position outside WGS84 ranges, a
missing origin, an audit without its two lists or with a value that refers to itself, or an SVG that holds
a script, an event handler, an embedded document, a style, an animation, a `src`, `action` or non-local
`href` or `url(...)`, or anything after its closing `</svg>`.

Text from the row, the context, the audit and the attribution is escaped, and characters that XML 1.0
forbids (control characters other than tab and newlines, lone surrogates) become `�`, so a stray `\u000b` in
a GeoJSON title can't make a standalone `.svg` fail to open. The page sets a Content-Security-Policy that
permits inline styles and, when checkpoints are supplied, only the matching hash of the bundled navigation script. `report_html` embeds the two SVGs as given and only refuses the patterns
above: pass the output of `map_svg` and `profile_svg`, not SVG from elsewhere.

The map header cuts a long title with `…` so that it never runs into the length and elevation figures on
the right. Credits are never cut: a long footer wraps onto more lines and the map grows 20 pixels a line.

## Context format

A context is a GeoJSON FeatureCollection in WGS84 `[lon, lat]`. Each feature has a `kind` property:

| kind | geometry | properties |
| --- | --- | --- |
| `land`, `water`, `green`, `sand` | Polygon, MultiPolygon | |
| `road` | LineString, MultiLineString | `class`: `major`, `minor` (default) or `path` |
| `marker` | Point, MultiPoint | `name`; `dx`, `dy` label offset in pixels, default 16, -14 |
| `label` | Point, MultiPoint | `name`; `angle` in degrees |

Top-level members: `background` is `land` (default) or `water`, the color under every area. `attribution` and
`license` are joined in the map footer. Other members and properties, such as `osm` ids, are ignored by the
renderer and kept for traceability. Areas paint land first, then water, green and sand, then roads, the course
and the markers. Anything outside the view is clipped.

The map frames the course, not the context, at a fixed width of 1000 pixels and a height between 360 and 1000
pixels. Marker label offsets are in pixels so they keep their place at any scale.

## The Galicia example

`examples/galicia/context.json` goes with `examples/galicia/expected/route.geojson`. It holds only OpenStreetMap data,
© OpenStreetMap contributors, under the Open Database License 1.0
(<https://www.openstreetmap.org/copyright>). Keep that attribution with any image you make from it. It was
derived from an Overpass `out geom` extract around the route:

- `land`: two chains of `natural=coastline` ways, listed in each feature's `osm` property, closed through
  points far outside the view. Open sea is the `water` background.
- `sand`: `natural=beach` ways near the route.
- `road`: ways with `highway` trunk, primary, secondary, tertiary and their links (`major`), residential and
  unclassified (`minor`), cut to the area around the route.
- `marker`: OSM nodes of the route and of the named ways that give the four place names; `label`: the name of
  the `natural=bay` relation.

To make a context for another place, fetch the same tags around your route (for example with Overpass
`way[natural=coastline](bbox); way[natural=beach](bbox); way[highway](bbox); out geom;`), turn each way into
a feature as above and add your own markers. Inland routes need no land or water: leave the background as
`land`. Coastline ways only become areas once you close them into polygons yourself.

## Limits

- The map uses the same flat local projection as `course.py`, accurate within a few kilometers of the origin.
- Length is measured through the samples, so it can be a little shorter than the length `course.build`
  reports for the source line, because samples cut the corners between source positions.
- Labels are placed where the context says; nothing moves them away from each other or from the course.
- Long rows are thinned to about one point per pixel for drawing; the numbers use every sample.
- Speed, half width and line offset appear only as ranges in the report, not on the map.
- The finish position uses distance along the 3D row for both charts.
- Title and credit widths are estimated from the character count, not measured; a title of very wide
  glyphs can still come close to the figures on the right.
- `build.py` passes the combined credits to both SVGs and the HTML reports. Keep `ATTRIBUTION.txt` alongside the exported files.
