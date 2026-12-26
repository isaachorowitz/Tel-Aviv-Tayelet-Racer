# A Pasaxe to Bastiagueiro

A 3.3 km course in Galicia, Spain: up the ramp at A Pasaxe, east over the Ponte
da Pasaxe, through Santa Cristina and on to Bastiagueiro beach. It runs offline
from the files here and gives 151 vertices.

```python
import json, routing

network = json.load(open("examples/galicia/osm.json", encoding="utf-8"))
checkpoints = json.load(open("examples/galicia/checkpoints.json", encoding="utf-8"))
assert routing.route(network, checkpoints) == json.load(
    open("examples/galicia/expected/route.geojson", encoding="utf-8")
)
```

Run it from `scripts/race/course_builder`. `test_routing.py` checks the same.

## How the inputs were prepared

The [city walkthrough](../../city.md) works with full source files. These reductions keep the teaching example small. Keep the unmodified downloads locally if you need to repeat the process.

1. **Network.** Run the [saved road query](query.overpassql) and compute the route with all returned road ways. Collect the IDs in `properties.osm_ways` and `properties.osm_nodes`. Keep ways on the route and drivable ways with at least one node in that set. Preserve each whole way, including endpoints, and sort ways by numeric ID. Store geometry as ordered longitude/latitude pairs in `coords`. This yields 36 used ways and 35 adjacent ones. The compact snapshot has a subset of source tags. When preparing a new extract preserve all access and direction tags. Reroute and compare the entire position and node sequence before accepting a reduction.
2. **Heights.** Request the [original rectangular grid](#terrain). For this fixture only, retain cells whose centers lie within 20 m of any segment of the original 2D route or of the complete Perillo roundabout and left branch (ways 172997020 and 51149329). Measure in a local plane using Earth radius 6,371,008.8 m. Multiply the longitude difference in radians by the radius and cosine of the first latitude, and the latitude difference in radians by the radius. Project the cell center onto each segment, clamping to its endpoints. Write -9999 elsewhere, declare `NODATA_value -9999`, preserve cell size, origin and row order, then gzip the ASCII grid. Using the full rectangle directly avoids this optional mask.
3. **Map.** The curated [background](context.json) came from a separate area extract. Use the [map recipe](../../preview.md#the-galicia-example) for the tags and feature types. Coastline chains are closed outside the view and labels are placed by hand. The road-only query cannot reproduce these polygons or label offsets. For another city start with [automatic street lines](../../city.md#d-draw-nearby-streets), then add landmarks.

## Optional in-game labels

[landmarks.json](landmarks.json) adds eight display names to the five route checkpoints. Pass it to [the Unreal step](../../unreal.md#show-place-names). It never influences routing. Node IDs and street names come from the [OpenStreetMap extract](osm.json). Perillo · Che Guevara is a descriptive label for the approach to the roundabout, not a surveyed position of the sculpture. The numbers below are distances on the reference game row rounded to the nearest meter.

| Along the course | Display name |
| ---: | --- |
| 0 m | A Pasaxe |
| 338 m | Ponte da Pasaxe · west |
| 545 m | Ponte da Pasaxe · east |
| 738 m | Avenida Ernesto Che Guevara |
| 860 m | Perillo · Che Guevara |
| 1,199 m | Santa Cristina |
| 1,282 m | Rúa do Xuncal |
| 1,418 m | Praza de Charles Darwin |
| 1,482 m | Rúa Fonte Leocadia |
| 1,641 m | Rúa Galileo Galilei |
| 1,815 m | Avenida Ernesto Che Guevara |
| 3,163 m | Rúa Bastiagueiro Praia |
| 3,267 m | Bastiagueiro (the finish gate is 26 m earlier) |

## Files

Follow the [step-by-step guide](../../galicia.md) to regenerate the [ten reference outputs](expected/). The builder only reads the inputs next to this README. The integration test compares the generated files with the reference set.

- `query.overpassql`: the Overpass API query the data came from, run on
  2026-12-25 (OSM base 2026-12-25T14:27:36Z). It also asked for coastline and
  bridge outlines. See [map sources](../../preview.md) for the context layer.
- `osm.json`: a compact extract of that answer with 71 ways: the 36 ways on the
  course and every other drivable way that shares a node with it, so routing
  has real choices to make. The snapshot retains selected tags. There are no
  buildings or heights.
- `checkpoints.json`: five OSM node ids, in driving order: the start of the
  Avenida da Pasaxe ramp (265569197), the west and east ends of the eastbound
  bridge deck (2035513782, 693823123), Avenida de Santa Cristina at Rúa do
  Xuncal (1039322075) and Rúa Bastiagueiro Praia at the beach (470568119).
- `expected/route.geojson`: the output of `routing.route` on those two files.

The bridge checkpoints keep the course on the eastbound deck. One-way rules
matter: with every road made two way the course is shorter, and the reverse
order of checkpoints has no legal path.

## License

The road data is from OpenStreetMap, © OpenStreetMap contributors, available
under the Open Database License 1.0 (<https://www.openstreetmap.org/copyright>,
<https://opendatacommons.org/licenses/odbl/1-0/>). `osm.json`, `checkpoints.json`, `context.json` and
`expected/route.geojson` are derived from it and stay under the ODbL. Keep this
attribution with any course made from them.

The [reference outputs](expected/) include OSM-derived geometry and IGN-derived heights. Keep the [source credits](expected/ATTRIBUTION.txt) with the files.

## Terrain

Derived from MDT05 © Instituto Geográfico Nacional, PNOA-LiDAR, [CNIG terms](https://centrodedescargas.cnig.es/CentroDescargas/politica-datos?codAgr=MOMDT&codSerie=MDT05), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The grid remains separate from the OSM data.

[Original WCS request](https://servicios.idee.es/wcs-inspire/mdt?SERVICE=WCS&VERSION=1.0.0&REQUEST=GetCoverage&COVERAGE=Elevacion4258_5&CRS=EPSG:4258&BBOX=-8.38704,43.32898,-8.35698,43.34203&RESX=4.5e-05&RESY=4.5e-05&FORMAT=ArcGrid) downloaded 2026-12-25. Original SHA-256 `e96069885273752ddd6095c5b4b072d58c1d7e74b710bcdab6e114bfa8ef8349`. Coverage Elevacion4258_5 uses ETRS89 geographic coordinates, treated as WGS84 at this resolution. Z values are orthometric meters above sea level.

`mdt05.asc.gz` preserves grid cells in a 20 m corridor including both sides of the roundabout. Cells outside it are marked -9999. The file is gzip-compressed ESRI ASCII. Use a fresh grid if you move the route. Linear estimates span positions 15–20 and 22–32. `bridges_sha256` in `config.json` pins those indices to the routed line, so a changed route stops the build instead of moving the decks. The profile uses 10 m vertical smoothing and is not a survey of the road deck.
