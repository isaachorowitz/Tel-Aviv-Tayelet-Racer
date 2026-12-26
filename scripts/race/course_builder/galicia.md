[Course builder](README.md) · [Usage](usage.md) · [Pipeline](pipeline.md) · [Galicia](galicia.md) · [Your city](city.md)

# Build the Galicia track step by step

We will turn five points on a map into a 3.27 km point-to-point race. Our example is in Galicia, a region in northwestern Spain. Starting at the A Pasaxe access ramp near A Coruña, we cross the estuary on the Ponte da Pasaxe bridge, follow the streets of Santa Cristina and descend to Bastiagueiro beach. Both ends are on land. The strip of water between them and the hills beyond it explain two important choices in the build.

| Step | What you do | What to check |
| --- | --- | --- |
| 1 | [Run the example](#1-run-the-example-once) | Open the offline report |
| 2 | [Choose the roads](#2-choose-the-roads) | Find the start in the network |
| 3 | [Pick checkpoints](#3-pick-checkpoints-and-check-the-route) | Follow the correct bridge deck |
| 4 | [Add terrain](#4-sample-terrain-and-span-the-bridge) | Keep the road above the water |
| 5 | [Build the game samples](#5-turn-the-line-into-game-samples) | Read the six arrays and measure corner cuts |
| 6 | [Inspect the mesh](#6-inspect-the-mesh-and-reproduce-a-failure) | Reproduce and diagnose a folded road |
| 7 | [Review the map](#7-review-the-map-and-export-the-row) and [place the course](#place-a-course-in-a-development-copy) | Stage a course list away from Tel Aviv |
| 8 | [Compare the fixtures](#8-compare-your-build-with-the-fixtures) | Check the ten outputs and run the tests |
| Optional | [Compare two layouts](#alternative-layouts-choosing-your-path-around-a-roundabout) | Choose which side of an island to race around |

## Reading the map

The turquoise line below is the course. Follow it from the lower left to the upper right. The thin gray lines are neighboring streets. The second picture shows height above sea level as you travel along the course, from left to right.

[![A Pasaxe, Ponte da Pasaxe, Santa Cristina and Bastiagueiro](examples/galicia/images/map.png)](examples/galicia/expected/map.svg)

[![The two main climbs and the descent to the beach](examples/galicia/images/elevation.png)](examples/galicia/expected/elevation.svg)

Roads and map © OpenStreetMap contributors, ODbL 1.0. Elevation derived from MDT05 © Instituto Geográfico Nacional, CC BY 4.0. The bridge profile is estimated.

## What you will build

A **fixture** is a saved example you can reuse to check your work. The [Galicia folder](examples/galicia/) contains the inputs. Its [expected folder](examples/galicia/expected/) holds the ten files produced by a successful run. You can follow this guide in a browser by opening those files, or generate your own copies with Python 3.9 or later. No account, network access, game installation or Python packages are needed for the bundled build.

See the [pipeline table](pipeline.md) for all ten reference outputs. If you have already run the quick start, reuse that directory and skip the first build command.

## 1. Run the example once

Open a terminal in the folder containing the repository’s [main README](../../../README.md). These commands use a POSIX shell such as Bash or Zsh. Keep the same terminal open so that the two path variables remain available. On Windows, use Git Bash and substitute your Python command as needed.

```sh
tool=scripts/race/course_builder
example="$tool/examples/galicia"
python3 "$tool/build.py" --config "$example/config.json" --output pasaxe
```

The first two lines give short names to the tool and example directories. The third line runs the entire pipeline. `--config` selects the recipe and `--output` names a new directory in your current folder. To view the [reference report](examples/galicia/expected/report.html) directly from GitHub, download it and open the saved file locally. Its charts are embedded.

Open `pasaxe/report.html` in a browser. Find the bridge on the map, then the low point at about 1.2 km and the high point near 2.1 km on the profile. The result should have 2,183 samples and about 3,267 m of road. Each build requires a new output directory to protect earlier results.

Read [config.json](examples/galicia/config.json) alongside the steps below. Paths inside it resolve relative to the config file. The command above runs all stages in order.

## 2. Choose the roads

[OpenStreetMap](https://www.openstreetmap.org/) is a shared geographic database. A **node** is a point with an ID and coordinates. A **way** is an ordered list of nodes. Tags describe the way, for example whether traffic can only travel in one direction. Where two roads share a node the router can switch roads. At a flyover, crossing lines alone do not create a junction.

Open the [road data](examples/galicia/osm.json) and find `265569197`, our start node. Look at the surrounding way's `nodes`, `coords` and `tags`. The ID tells the router which point you mean even when two lanes run very close together.

For this build, [osm.json](examples/galicia/osm.json) contains 71 ways with node IDs, coordinates and road tags. Keeping adjacent streets gives the router alternatives at intersections. The map background lives separately in [context.json](examples/galicia/context.json). A line visible on the map is only routable if the network includes it.

For another area, use the [road collection guide](city.md#a-collect-roads-and-choose-a-route).

Already have a line? Draw or export one WGS84 LineString from QGIS or [geojson.io](https://geojson.io/). Save it as `line.geojson` beside a config like this and skip step 3.

```json
{"geojson":"line.geojson","id":"harbour","title":"The Harbour","round_m":8}
```

Positions use longitude, latitude and optionally height in meters. A 2D line without a terrain grid produces a flat row. See [the GeoJSON guide](geojson.md) for accepted shapes and the row-only command.

## 3. Pick checkpoints and check the route

On [OpenStreetMap](https://www.openstreetmap.org/), enable the Map Data layer, select a road and open its list of nodes. Click a node and copy the number after `/node/` in its address. A way ID identifies an entire road segment and will not work as a checkpoint. Check one-way arrows before choosing the next node.

Open [checkpoints.json](examples/galicia/checkpoints.json). Each number identifies an OSM **node**, in driving order. Use this table to follow the same five places through the files.

| Stop | OSM node ID | Position in the output line | Why include it? |
| --- | ---: | ---: | --- |
| A Pasaxe | 265569197 | 0 | Start on the access ramp |
| West bridge entrance | 2035513782 | 18 | Enter the eastbound lanes |
| East bridge exit | 693823123 | 19 | Stay on the same deck |
| Santa Cristina | 1039322075 | 60 | Route through the neighborhood |
| Bastiagueiro | 470568119 | 150 | Finish by the beach |

The two bridge nodes keep the route on the intended carriageway.

[Routing](routing.md) joins consecutive checkpoints by shortest directed distance. It accounts for one-way roads but omits turn restrictions and turn costs. If a leg fails, check road direction, access tags and the extent of your extract. Add a checkpoint on the desired exit to resolve an ambiguous junction.

The output is [route.geojson](examples/galicia/expected/route.geojson). GeoJSON stores geometry and descriptive properties together. Here the geometry is a LineString, a sequence of points connected in order. Open `geometry.coordinates` and look for `[-8.3839996, 43.3299556]`. This is the start, west of Greenwich and north of the equator. The `properties.checkpoints` list connects node IDs to positions in that sequence.

Inspect `pasaxe/route.geojson` in a map editor. The pinned example uses 36 ways and 151 positions. Its checkpoint vertices are 0, 18, 19, 60 and 150. These are zero-based positions in the line, distinct from OSM IDs and from later game samples.

## 4. Sample terrain and span the bridge

Spain’s Instituto Geográfico Nacional (IGN) publishes MDT05, a digital terrain model sampled at roughly 5 m intervals. Think of it as a spreadsheet laid over a map. Every cell contains an elevation in meters. The [compressed grid](examples/galicia/mdt05.asc.gz) is an ASCII text file packed with gzip. The [source notes](examples/galicia/README.md#terrain) include the original request, date, coordinate system and license.

This extract covers a narrow corridor around this line. The reader decompresses `mdt05.asc.gz`, locates each source vertex and blends the surrounding cell heights. Missing cells carry a NODATA marker. A point with no usable neighbors stops the build. Compare [the original line](examples/galicia/expected/route.geojson) with [elevated.geojson](examples/galicia/expected/elevated.geojson). The first position is now `[-8.3839996, 43.3299556, 14.519]`. The extra number is the estimated height above sea level. Inspect `pasaxe/elevated.geojson` to see the resulting heights before rounding and smoothing.

A bare-earth model can measure the ground or water below a structure. At bridge vertex 18 the grid reads about 2 m. Using that value would send the kart down towards the water. The config therefore uses `"bridges": [[15,20],[22,32]]`. These wider intervals include the elevated approaches. Heights vary linearly with horizontal distance between the ground anchors. For the first span, the builder reads 14.998 m at position 15 and 12.407 m at position 20. It assigns 14.004 m to position 18 based on distance along the route. The deck and approach grades remain estimates. See [the height sampler](elevation.py) for the calculation.

![At vertex 18 the terrain is 2.13 m above sea level and the estimated bridge deck is 14.00 m](examples/galicia/images/bridge.png)

**How to find bridge indices on your own route.** First build the horizontal line with `dem`, `bridges` and `bridges_sha256` omitted. Open the line on a map, identify the last reliable ground node before the structure and the first one beyond it, then find their IDs in `properties.osm_nodes`. Count from zero. The same indices address `geometry.coordinates`. For a hand-drawn line, inspect that coordinate array directly. Check that the selected points sit on land and include any elevated approaches.

The Galicia config records a [fingerprint of the ordered coordinates](elevation.md) in `bridges_sha256`. A changed route stops the build before old bridge indices can be applied. Review both endpoints again before recording a new fingerprint.

To source another grid, see [terrain downloads and conversion](city.md#b-download-and-crop-terrain). The sampler reads heights at the original vertices. Insert points on long segments before assigning bridge indices if the terrain changes between them.

## 5. Turn the line into game samples

The [converter](course.py) translates geographic positions into the game’s local coordinates. The first position becomes the horizontal origin. The converter projects east and south in meters and samples along the 3D line. Defaults are 1 m spacing, 4 m half width and 20 m/s target speed. The config accepts `spacing`, `half_width` and `speed`.

The example uses a 1.5 m pitch, 3.25 m half width and 7 m/s target. These are design choices for a demonstration. The width sets both the visible mesh and the game's lane. It exceeds the 3 m half-width condition for the solo rival's clean-air maneuver in [RaceMode.cpp](../../../unreal/Source/TayeletRacer/Race/RaceMode.cpp). That condition alone cannot establish that passing is safe. Test opponents and braking separately.

The game reads `v` a few meters ahead when setting the pace of computer-controlled karts. It does not impose that speed on a human driver. The constant 7 m/s is a low demonstration value. At that pace 3.27 km would take about 467 seconds. A separate local single-kart test controller, which ignores `v`, finished with a fixed target of 7 m/s but left the road at 12 m/s near 1.81 km and 20 m/s near 0.89 km. These trials do not validate the game's AI. Before racing, plan speeds by curvature and braking distance as in [the game's course generator](../../course_data.py).

Two optional settings solve different problems.

- `round_m: 5` rounds the plan view. Three moving averages use a 5 m half-window rounded down to whole sample intervals. The ends stay fixed and the line is resampled. Check for corner cuts against the original route.
- `smooth_m: 10` averages height over up to 10 m on either side, shrinking near the ends. Use `protected` for intervals in meters along the rounded line where a ramp needs to retain its shape. Check the bridge again after smoothing.

Open [course.json](examples/galicia/expected/course.json) beside [the game's course list](../../../unreal/Content/Survey/courses.json). A **row** means one course object in that list. Each array has the same length. Read the same index in all six arrays to reconstruct one point.

| Field | First value | Meaning |
| --- | ---: | --- |
| `x` | 0 | Meters east of the start |
| `y` | 0 | Meters south of the start |
| `z` | 14.519 | Elevation in meters |
| `w` | 3.25 | Distance from the center to each edge, giving a 6.5 m road |
| `o` | 0 | Racing line offset from the center in meters |
| `v` | 7 | Target speed in meters per second, equivalent to 25.2 km/h |

The five navigation decisions became 151 geographic vertices and then 2,183 game samples. A sample index in this file refers to a different sequence than the bridge indices in the config.

The resulting row rises **47.8 m** and descends **54.3 m** in total. Its lowest and highest samples are about 7.1 and 35.9 m above sea level. The 28.7 m range counts the difference between extremes once. Accumulated climb counts each uphill section. These estimates depend on sample density and filter settings.

Read both directions in [validation.json](examples/galicia/expected/validation.json). The largest distance from a game sample to the source polyline is 2.03 m (`axis.max_offset_from_route`). The largest distance from a source vertex to the game centerline is 3.08 m at vertex 91 (`axis.max_offset_from_course`). Checking only the first direction can miss a skipped corner. Either distance above 3.25 m triggers a warning. These are vertex checks. They cannot guarantee continuous coverage between vertices or distinguish nearby lanes at a crossing.

## 6. Inspect the mesh and reproduce a failure

The [mesh generator](road.py) gives the centerline a visible surface. A mesh is a set of points joined into triangles. The builder offsets the centerline on both sides and joins each pair of samples with two triangles. Open the [OBJ fixture](examples/galicia/expected/road.obj) as text. Lines starting with `v` describe vertices and lines starting with `f` connect three vertex numbers. Two vertices per sample yield 4,366 vertices. The 2,182 gaps between sample pairs need two triangles each. Open `pasaxe/road.obj` in Blender with the default OBJ axes. Expect 4,364 upward-facing triangles. There is no banking. Start with `errors` and `warnings` in [validation.json](examples/galicia/expected/validation.json). Expect no errors and one warning. Six steps on the inside edges retain less than half the corresponding centerline distance. At sample 1211 the shortest retains 23.3%. Inspect this pinch before using the mesh. `axis` describes the centerline, `surface` describes the triangles and `center_vs_faces` checks whether the road covers the centerline. Use `pasaxe/validation.json` to locate tight bends, inverted faces, gaps and double coverage. See [road checks](road.md) for units and coverage limits.

![Oblique view of the Galicia road mesh with heights exaggerated fivefold and a detail of the triangles](examples/galicia/images/mesh.png)

The shaded projection shows the height above sea level with a fivefold vertical exaggeration. Only the road surface is exported to the OBJ.

### Why check the inside edge?

At about 1,813 m, the tightest bend has a radius of 3.73 m. With a 4 m half width the steepest triangle reaches 148.1% grade. The 3.25 m half width reduces the peak to 37.5% with the same centerline. The compression warning remains. Compare `surface.max_grade` with `axis.max_grade` (17.5%). The first measures a triangle, the second a segment of the centerline. The profile uses a longer window of at least 10 m.

To see why rounding matters, copy the example and remove the horizontal filter.

```sh
cp -R "$example" sharp-example
python3 -c 'import json, pathlib; p = pathlib.Path("sharp-example/config.json"); c = json.loads(p.read_text()); del c["round_m"]; p.write_text(json.dumps(c))'
python3 "$tool/build.py" --config sharp-example/config.json --output sharp
```

![The same hairpin before and after rounding, with inverted triangles highlighted in red](examples/galicia/images/rounding.png)

This last command should exit **1** and retain `sharp/report.html`. The unrounded 3D line yields 7 inverted faces. Compare the first affected sample with the rounded report. Exit 0 means no audit errors and exit 2 indicates a configuration or file error. Optional `max_slope` (percent) and `max_angle` (degrees) help flag outliers. Review intended ramps separately. Centerline tests can miss overlaps elsewhere.

## 7. Review the map and export the row

Open [map.html](examples/galicia/expected/map.html) locally and select **4 · Santa Cristina**. The orange dashes show the original line and the green curve shows the generated road. The original node lies 3.05 m from the new centerline, inside the 3.25 m half width. Select points 2 and 3 to check the bridge entrances. Point 5 is the route endpoint, 26 m beyond the game's finish. Labels in the background are landmarks and do not determine the route.

Compare the [map](examples/galicia/expected/map.svg) with the [height profile](examples/galicia/expected/elevation.svg) in the [combined report](examples/galicia/expected/report.html). The map shows where the route goes. The horizontal axis of the profile measures distance traveled, so the high point near 2.1 km is about two thirds of the way along the route. The dashed finish marker is slightly before the end of the line.

The [preview renderer](preview.py) draws the [background features](examples/galicia/context.json) underneath the course. Coastline, beaches and street names help you recognize the location. For a new location, omit `context` to start with a grid. Follow the [map guide](preview.md) to add streets, coastline and labels in the same geographic frame. Record sources in `attribution` and keep [ATTRIBUTION.txt](examples/galicia/expected/ATTRIBUTION.txt) with shared results.

To try the road by itself, follow the [optional Unreal preview](unreal.md). It creates a separate project with the road, two gates and one kart. The translation below is only needed when sharing space with other courses.

To see the five named stops and eight additional street and landmark labels in the game, use [the place-name example](unreal.md#show-place-names). You can also [package a standalone Mac app](package.md) without opening the editor.

### Place a course in a development copy

The unshifted example starts at (0, 0), inside the Tel Aviv courses. The ten bundled centerlines end below 49,000 m on the south axis. Here we place the new start at 56,000 m south and leave elevation unchanged. Check the bounds again if you change the input or add other courses.

`place` is a translation in meters [east, south, up]. It moves the game row and mesh together, keeping the map aligned and leaving geographic files unchanged. Run these commands in the same shell to create a staging file without changing the game's course list.

```sh
cp -R "$example" placed-example
python3 -c 'import json, pathlib; p = pathlib.Path("placed-example/config.json"); c = json.loads(p.read_text()); c["place"] = [0, 56000, 0]; p.write_text(json.dumps(c))'
python3 "$tool/build.py" --config placed-example/config.json --output placed
python3 -c '
import json
from pathlib import Path
rows = json.loads(Path("unreal/Content/Survey/courses.json").read_text(encoding="utf-8"))
row = json.loads(Path("placed/course.json").read_text(encoding="utf-8"))
if any(r["id"] == row["id"] for r in rows):
    raise SystemExit("Choose a unique course ID")
with open("placed/courses.json", "x", encoding="utf-8") as out:
    json.dump(rows + [row], out)
'
```

Check that `placed/courses.json` contains the original rows in order and one new row with `y[0]` equal to 56000. Use this file in a disposable development copy at `unreal/Content/Survey/courses.json`. The [row format](geojson.md) omits `places`, `r` and `z0`. Expect no neighborhood subtitle for this course.

At indices 4 and above the game uses an analytic floor derived from the row. The OBJ is a preview. Menu registration, city generation, collision assets and gameplay ramps are separate work.

## 8. Compare your build with the fixtures

Run this from the same terminal after the first build.

```sh
diff -qr "$example/expected" pasaxe
```

No output means all ten files match byte for byte. If your platform formats numbers or line endings differently, compare the values before treating the difference as a geometry change. Check the first differing stage in the table above. A different 2D route points to roads or checkpoints. An identical route with different heights points to terrain or bridge settings. A matching row with a different map points to the context or renderer.

For a separate test of the terrain reader, run the [small synthetic example](examples/terrain/config.json) and the [integration tests](test_build.py) as part of the full suite.

```sh
python3 "$tool/build.py" --config "$tool/examples/terrain/config.json" --output hill
python3 -m unittest discover -s "$tool"
```

The small synthetic example isolates the bridge calculation. Open `hill/report.html`, then compare the [grid](examples/terrain/terrain.asc) and [input line](examples/terrain/terrain.geojson). Position 3 lies over missing data. Positions 2 and 4 supply its height by interpolation.

Next, [build a track in your city](city.md) or inspect the [Galicia data sources](examples/galicia/README.md).

## Alternative layouts: choosing your path around a roundabout

After the bridge, the course approaches the Che Guevara roundabout in Perillo from the bottom of this map. The original course passes to the right of the island. How much tighter would the turn be on the left?

[![Perillo with the original on the right in turquoise and the alternative on the left in dashed amber](examples/galicia/images/roundabout.png)](examples/galicia/roundabout.svg)

From the repository root, choose a fresh output directory:

```bash
python3 scripts/race/course_builder/roundabout.py --output perillo
```

Open `perillo/map.html` offline. Switch between **Original**, **Alternative** and **Compare**. The lines show the generated game samples after rounding and elevation smoothing. Gray strokes show approximate roads. The island label is schematic. The left layout runs against traffic and connects across the approaches. It is for a **closed race course only**. Neither pavement coverage nor vehicle clearance has been verified.

1. **Keep the reference.** [The example script](roundabout.py) runs the [standard config](examples/galicia/config.json) into `original/`. Its ten files match the [reference outputs](examples/galicia/expected/). Both layouts use the same five stops and the same 3.25 m half width.
2. **Choose the other arc.** [The layout settings](examples/galicia/roundabout.json) identify way 172997020 in the [road extract](examples/galicia/osm.json). Follow the ring backwards from node 3202431541 to 1838287549, then take the left branch (way 51149329) backwards to the common junction at 1838287594. The original follows way 50854446. Keep the routing graph intact. The direct reversal produces an inverted mesh at the entry. [A regression test](test_roundabout.py) reproduces that failure.
3. **Adjust the joins.** Trim two ring vertices at the start of the reversed arc and connect the approach directly to the remaining arc. This is a design choice for this intersection. The script updates checkpoint indices and verifies the new line against a separate bridge hash. Both bridge spans precede the edit. The [terrain crop](examples/galicia/README.md#terrain) covers the entire ring.
4. **Inspect both reports.** Open `original/report.html` and `alternative/report.html` under `perillo/`. Check `comparison.json` for the local and whole-course diagnostics. Each folder contains a separate Survey row. These are two builds, with no in-game branching.

| Measurement | Right · original | Left · alternative |
| --- | ---: | ---: |
| Input line between the same approach nodes | 79.36 m | 77.06 m |
| Smallest local radius | 12.82 m | 6.80 m |
| Steepest local grade | −5.66% | −5.73% |
| Full sampled 3D length | 3,267.44 m | 3,263.88 m |

The input measurement follows the unsmoothed horizontal line from node 470597998 to 1838287594. Local checks use the nearest samples to those two nodes plus ten samples on each side. Both local meshes pass with no warnings. Both full courses retain an inside-edge compression warning elsewhere. The left layout has not been driven in Unreal.

### Edit a layout after building

Copy `perillo/alternative/route.geojson` to a new file, open it in a GeoJSON editor and move vertices. Keep coordinates in longitude, latitude order. Copy [config.json](examples/galicia/config.json) beside the original config, replace `network` and `checkpoints` with `"geojson": "edited.geojson"` and give the row a new ID. Keep the terrain and context paths valid. If you add or delete vertices, recheck every checkpoint index and bridge endpoint. Remove stale OSM node and way lists from hand-drawn geometry and copy the OSM credit from `ATTRIBUTION.txt` into the config attribution alongside the terrain credit. Verify the bridge anchors before updating the coordinate hash as described in [the terrain guide](elevation.md). Rebuild with [build.py](build.py) into a fresh directory and inspect the new report. Editing the OBJ alone changes only the preview.
