[Course builder](README.md) · [Usage](usage.md) · [Pipeline](pipeline.md) · [Galicia](galicia.md) · [Your city](city.md)

# How the track pipeline works

The builder converts geographic data to a sequence of game samples. Each stage has one purpose. The links below open the actual inputs and results of the [Galicia walkthrough](galicia.md).

| Stage | Read | Produce |
| --- | --- | --- |
| Choose the path | [Road network](examples/galicia/osm.json) and [five checkpoints](examples/galicia/checkpoints.json) | [2D route](examples/galicia/expected/route.geojson) |
| Add height | [2D route](examples/galicia/expected/route.geojson), [terrain grid](examples/galicia/mdt05.asc.gz) and [bridge settings](examples/galicia/config.json) | [3D route](examples/galicia/expected/elevated.geojson) |
| Sample and smooth | [3D route](examples/galicia/expected/elevated.geojson) and [settings](examples/galicia/config.json) | [Game course row](examples/galicia/expected/course.json) |
| Give the road width | [Course row](examples/galicia/expected/course.json) | [Triangle mesh](examples/galicia/expected/road.obj) and [audit](examples/galicia/expected/validation.json) |
| Draw and review | [Course row](examples/galicia/expected/course.json), [background features](examples/galicia/context.json) and [audit](examples/galicia/expected/validation.json) | [Interactive map](examples/galicia/expected/map.html), [SVG](examples/galicia/expected/map.svg), [profile](examples/galicia/expected/elevation.svg), [HTML report](examples/galicia/expected/report.html) and [credits](examples/galicia/expected/ATTRIBUTION.txt) |

The [build script](build.py) passes each result to the next stage in memory. It saves the intermediate files so you can find where a mistake first appears. The build never reads the expected folder. The final row describes where the kart can drive. A complete level also needs scenery and integration with the game.

## 1. Resolve a path

[Routing](routing.md) treats roads as a directed graph. A shortest-path search joins successive checkpoint nodes and keeps the selected way IDs and node order. A pre-drawn GeoJSON LineString skips routing. Both paths give a geographic line in longitude, latitude order. Check the carriageway and turns before continuing.

## 2. Assign height

[Elevation sampling](elevation.md) reads terrain at source vertices and interpolates the deck between reviewed bridge anchors. The optional grid replaces existing heights. Without a grid, existing Z values survive and a 2D route stays flat. Sampling the resulting line every meter later cannot recover a hill between distant source vertices.

## 3. Convert to local coordinates

[Course conversion](geojson.md) projects around the first point and translates by `place`. X increases east, Y south and Z up. The converter samples the 3D line at nearly even pitch. Optional horizontal rounding precedes vertical smoothing. Both can change length. Geographic vertex indices and game sample indices now refer to different sequences.

[course.json](examples/galicia/expected/course.json) contains one object. Its six parallel arrays are position (`x`, `y`, `z`), half width (`w`), racing line offset (`o`) and target speed (`v`). Check the [worked values](galicia.md#5-turn-the-line-into-game-samples).

## 4. Build and inspect a road

[Road generation](road.md) creates two edge vertices per sample and two triangles per adjacent pair. The audit measures gradients on the axis and on the faces separately. A moderate climb can still create an almost vertical inside edge. Inspect the reported location before changing width or rounding.

## 5. Render and hand off

[Previews](preview.md) draw the road over optional geographic context and embed both charts in an offline report with a checkpoint table. The context does not affect routing. Keep source credits alongside any exported files. The [staging instructions](galicia.md#place-a-course-in-a-development-copy) append the row to a separate copy of the game list. The runtime does not load the OBJ as a new city or collision mesh.

## 6. Optional Unreal preview

[Stage and drive a separate project](unreal.md) to turn the row into a local Unreal map. The original course list and runtime source stay untouched.

## 7. Optional standalone Mac app

[Package the course](package.md) to create a locally signed Apple Silicon app and ZIP. The build starts from the same course folder as the editor preview. It runs the staging and baking steps for you.

[Try the pipeline in Galicia](galicia.md) · [Use your own inputs](city.md)
