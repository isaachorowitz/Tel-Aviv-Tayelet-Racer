# Heights from an elevation grid

`elevation.py` gives a GeoJSON course line real heights before `course.py`
turns it into a row, and can optionally smooth the vertical profile of a row
afterwards. It needs only Python 3.9 or later and works offline.

```python
import json
from pathlib import Path

import course
import elevation

line = json.loads(Path("examples/terrain/terrain.geojson").read_text(encoding="utf-8"))
line = elevation.elevate(line, Path("examples/terrain/terrain.asc"), bridges=[[2, 4]])
row, length = course.build(line, course_id="terrain", spacing=1.0)
row = elevation.smooth(row, radius_m=10.0, protected=[[0.0, 30.0]])  # optional
```

Both functions raise `ElevationError`, a `ValueError`, with a message that
names the position, range or grid line at fault.

## `elevate(feature, grid_path, *, bridges=None, bridges_sha256=None)`

Takes a GeoJSON Feature with a LineString geometry (or a bare LineString) in
WGS84 `[longitude, latitude]` and returns a new Feature with every position as
`[longitude, latitude, height]`, heights in meters rounded to millimeters.
Heights already in the input are replaced. Properties are kept and the input is
not changed.

The grid is an ESRI ASCII Grid (`.asc`, also called ArcInfo ASCII or AAIGrid)
in longitude and latitude degrees. The header takes `ncols`, `nrows`,
`xllcorner` or `xllcenter`, `yllcorner` or `yllcenter`, `cellsize` (or `dx` and
`dy`) and an optional `NODATA_value`, in any case. Without `NODATA_value`, cells
holding -9999 are NODATA, as the format defines. Values follow, northern row
first. A header whose extent is not valid longitude and latitude, such as a
grid still in UTM meters, is refused. Any `.prj` file beside the grid is
ignored, so the grid must already be in WGS84.

Each value is the height at the center of its cell. A position gets the
bilinear blend of the four nearest cell centers. Within half a cell of the
grid's outer edge, the edge row or column is held. A NODATA cell is left out and
the other cells are reweighted. A position outside the grid, or one whose
nearby cells are all NODATA, is an error unless a bridge spans it.

`bridges` lists `[first, last]` pairs of 0-based position indices. The two
positions are the abutments and take their heights from the grid. Every
position between them gets a straight deck, linear in horizontal distance from
one abutment to the other, whatever the grid holds below: a river, a valley or
NODATA. Bridges may share an abutment but may not overlap. Put abutments where
the road meets solid ground, and add a position at each one if the line has
none there. The same pairs work for any stretch that should ignore the ground,
such as a viaduct or a causeway. Tunnels can be handled the same way if their
portals are positions on the line.

Bridge indices only mean something on the line they were chosen on. If the
route changes, for example because an OpenStreetMap way was split, a checkpoint
moved or a vertex was added, the same indices silently point at other
positions. An abutment can then land over water and the deck dips by meters,
with no error. To prevent that, pass `bridges_sha256`, the value of
`elevation.line_sha256(line)` for the line the indices were chosen on.
`elevate` compares it with the line it is given before it checks the indices or
reads the grid, and refuses any line whose positions differ, naming both
digests. Find the abutments again on the new line, then store its new digest.

`line_sha256` hashes the longitude and latitude of each position, in order, as
little-endian IEEE 754 doubles; heights are ignored, and `10` and `10.0` hash
alike. Moving a single position by any amount, adding, removing or reordering
positions all change it. Print it for a route with:

```bash
PYTHONPATH=scripts/race/course_builder python3 -c 'import json, sys, elevation; print(elevation.line_sha256(json.load(open(sys.argv[1]))))' pasaxe/route.geojson
```

For a `build.py` configuration, that is the `route.geojson` the build writes,
and the key is `bridges_sha256`, next to `bridges`.

![At vertex 18 the terrain is 2.13 m above sea level and the estimated bridge deck is 14.00 m](examples/galicia/images/bridge.png)

The [Galicia example](galicia.md#4-sample-terrain-and-span-the-bridge) uses a straight grade between the two anchors. The amber line connects terrain samples at the source vertices.

## `smooth(row, *, radius_m, protected=None)`

Nothing is smoothed unless this is called. It takes a row made by
`course.build` and returns a new row; the input is not changed. The window is
counted in samples of the row's mean pitch, so the row must be evenly spaced, as
`course.build` makes it. Each height
becomes the mean of the heights within `radius_m` meters before and after it
along the course. A constant grade stays as it is, while bumps from grid noise,
cars or vegetation in the elevation model are flattened. There is no grade
limit. Steep real roads stay steep.

The first and last samples keep their height. So does every sample inside a
`protected` range `[start_m, end_m]`, measured in meters along the input row
from its first sample. A range shorter than the sample pitch may hold no sample
and is rejected in that case. Widen it to include at least one sample. Use these for bridge decks, a start straight or a
junction that must meet other scenery. Near a kept sample the window shrinks,
so the smoothed profile meets it without a step. `radius_m` of 0, or less than
one sample pitch, returns an unchanged copy.

Changing z changes the 3D length, so the samples would no longer be evenly
spaced. `FCourse::Along` in `Course.cpp` assumes a pitch of `Length / (N - 1)`,
so uneven samples would place things along the course a little out of position,
and the error grows along the course. `smooth` therefore resamples the smoothed
line to the same number of evenly spaced samples, with the ends kept exactly.
It interpolates `w`, `o` and `v` at the new samples too. Samples shift along
the course in proportion to the change in length, usually by centimeters.
Protected stretches keep their shape and
lie on the original line, though their samples need not stay at the same
indices. The new pitch is the new length divided by `N - 1`. It is usually a
little shorter, because smoothing removes climb.

## Getting a grid

Use a bare-earth model, a DTM. A surface model (DSM) includes buildings,
trees and the decks of bridges, so roads under trees or beside walls would
jump. Coarse global models are acceptable for rolling country, but they blur
cuttings and embankments along roads. A grid with a cell of 5 m or less follows
a road far better. Sources include:

- National or regional mapping agencies. Many publish LiDAR derived terrain
  models with cells of 1 to 5 m under open licenses.
- The Copernicus DEM (GLO-30 and GLO-90). It covers the world at about 30 m
  and 90 m and is a surface model, which is good enough away from forests and
  towns.
- SRTM and ASTER GDEM. Both cover most land at about 30 m and both are surface
  models.

Check each source's license and attribution terms before shipping anything
built from it. Use the heights a source gives (usually above a geoid, such as
sea level). They need no conversion because the game only uses differences in
height, as long as one course uses a single source.

The reader accepts plain .asc and gzip-compressed .asc.gz files. A gzip file is
recognized by its content, whatever its name.

Crop the grid to the course with a margin, then reproject it to WGS84 longitude
and latitude and write it as ASCII. With GDAL, for example:

```bash
gdalwarp -t_srs EPSG:4326 -te WEST SOUTH EAST NORTH -tr 0.00002 0.00002 -r bilinear -dstnodata -9999 dtm.tif crop.tif
gdal_translate -of AAIGrid crop.tif course.asc
```

`-te` takes the crop's corners in degrees. Choose a target cell size with `-tr`
that is near the source's, such as 0.00002 degrees for about 2 m. Use
`-r bilinear` for heights, never nearest. Grids in other datums close to WGS84,
such as ETRS89 (EPSG:4258) or NAD83, can be read as they are, because the
difference is far below one cell. An ASCII grid is large, so crop to the course
and avoid whole map sheets. The whole grid is read into memory.

Bridges are often tagged in map data, for example as `bridge=yes` ways in
OpenStreetMap. Find the line positions nearest to where they begin and end and
pass them as `bridges`.

## Example

`examples/terrain/` holds a made-up 8 by 6 grid near 10° E, 45° N that rises
to the north and east. It has a NODATA column standing in for a river. It also
holds a line over it whose positions 2 and 4 are the abutments of a bridge over
that column. Neither file is a real place or real data. Without
`bridges=[[2, 4]]`, `elevate` stops at position 3.
