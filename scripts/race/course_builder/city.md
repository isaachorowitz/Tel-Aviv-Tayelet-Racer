[Course builder](README.md) · [Usage](usage.md) · [Pipeline](pipeline.md) · [Galicia](galicia.md) · [Your city](city.md)

# Build a track in your city

Start with a short route you know well. One or two kilometers with a recognizable turn makes a good first test. The Galicia example shows why: the bridge separates the road from the terrain, the hills exercise elevation sampling and the tight turn exposes problems in the mesh. You can try the steps below on a shorter section from Santa Cristina to Bastiagueiro before replacing the inputs with your own.

1. [Collect roads and choose a route](#a-collect-roads-and-choose-a-route)
2. [Get heights in Spain or elsewhere](#b-download-and-crop-terrain)
3. [Check bridge anchors](#c-check-bridge-anchors)
4. [Draw nearby streets](#d-draw-nearby-streets)
5. [Build, troubleshoot and share](#e-build-and-check-your-track)

Use Python 3.9+ from the repository root. The short exercise runs offline. For another location choose one terrain source in B. Only the GeoTIFF option needs GDAL.

## A. Collect roads and choose a route

Start at the repository root with no existing `my-city` folder. Keep your inputs separate from generated output. This starter recipe needs no terrain or background map.

```sh
tool=scripts/race/course_builder
mkdir my-city
cp "$tool/examples/galicia/osm.json" my-city/roads.json
printf '%s\n' '[1039322075, 470568119]' > my-city/checkpoints.json
printf '%s\n' '{"id":"my-city","title":"My first route","network":"roads.json","checkpoints":"checkpoints.json","round_m":5,"spacing":1.5,"speed":7,"half_width":3.25}' > my-city/config.json
python3 "$tool/build.py" --config my-city/config.json --output my-city/flat
```

Open `my-city/flat/report.html`. For a larger map open `my-city/flat/map.html`. The numbered points match the order of the IDs in your checkpoint file. Add `"checkpoint_names": ["Santa Cristina", "Bastiagueiro"]` to the short exercise config to give them names. Update or remove those names if you change the IDs. The two nodes select the last leg of the Galician route. Expect 91 geographic positions and about 2.07 km after rounding. A flat profile and a grid behind the line are expected at this stage.

**Switch to your city.** Replace both input files together. If you already have a GeoJSON line, use the [alternative config in step 2](galicia.md#2-choose-the-roads) and skip the road download.

1. In [Overpass Turbo](https://overpass-turbo.eu/), zoom to your route with space around the intersections. Paste the following query. The website replaces `{{bbox}}` with the visible map extent. Run it once for a small area.
2. Select **Export → Data → raw data directly from Overpass API** and save the JSON as `my-city/roads.json`. Check for an `elements` array with way objects containing `nodes` and `geometry`. A GeoJSON export discards the network structure this step needs.
3. Choose two or more [node IDs](galicia.md#3-pick-checkpoints-and-check-the-route) on those ways. Replace the numbers in `checkpoints.json`. For a loop, repeat the start at the end and choose enough intermediate nodes to avoid retracing a segment. Keep the route longer than 52 m and within 20 km of its start.
4. Set `title` and a unique lowercase `id` such as `river-loop`. Run `python3 "$tool/build.py" --config my-city/config.json --output my-city/local-flat`. Inspect the line before adding height. Throughout B–D, use the directory from your most recent horizontal build wherever the examples read `flat`.

```overpassql
[out:json][timeout:60];
way["highway"~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|motorway_link|trunk_link|primary_link|secondary_link|tertiary_link)$"]({{bbox}});
out body geom;
```

Keep the raw answer for your first run. The [fixture preparation notes](examples/galicia/README.md#how-the-inputs-were-prepared) explain how the smaller network, terrain corridor and coastal background were made.

## B. Download and crop terrain

A bounding box is the smallest rectangle enclosing your route. Include a margin so the height sampler has neighboring cells near the edges. This command prints the bounds with about 0.002 degrees of padding in each direction.

```sh
python3 -c '
import json
from pathlib import Path
points = json.loads(Path("my-city/flat/route.geojson").read_text(encoding="utf-8"))["geometry"]["coordinates"]
x, y = list(zip(*points))[:2]
w, s, e, n = min(x)-0.002, min(y)-0.002, max(x)+0.002, max(y)+0.002
print("Overpass (south, west, north, east)", s, w, n, e)
print("IGN WCS and GDAL (west, south, east, north)", w, s, e, n)
'
```

### Option 1 · Spain via WCS

 A Web Coverage Service (WCS) supplies the grid inside a rectangle. This optional network command requests the original Galicia rectangle. For another location in Spain replace the four comma-separated numbers with the second line of bounds above. Keep the URL quoted so the shell preserves its ampersands.

```bash
curl -fL 'https://servicios.idee.es/wcs-inspire/mdt?SERVICE=WCS&VERSION=1.0.0&REQUEST=GetCoverage&COVERAGE=Elevacion4258_5&CRS=EPSG:4258&BBOX=-8.38704,43.32898,-8.35698,43.34203&RESX=4.5e-05&RESY=4.5e-05&FORMAT=ArcGrid' -o my-city/terrain.asc
head -n 5 my-city/terrain.asc
```

Expect `ncols`, `nrows`, a lower-left position and a cell size. An XML or HTML response means the service returned a message. Check the coverage and request size before proceeding. The original Galicia response is 668 columns by 290 rows.

### Option 2 · Offline exercise

Use the [bundled grid](examples/galicia/mdt05.asc.gz) instead.

```sh
python3 -c 'import gzip, pathlib; pathlib.Path("my-city/terrain.asc").write_bytes(gzip.decompress(pathlib.Path("scripts/race/course_builder/examples/galicia/mdt05.asc.gz").read_bytes()))'
```

### Option 3 · GeoTIFF with GDAL in any region

 Look for an open bare-earth terrain model in your national or municipal mapping portal. Search for “DTM”, “digital terrain model” or “ground LiDAR” plus your city. If only a surface model is available, check for tree and rooftop spikes. Verify the vertical units are meters. Download a GeoTIFF covering the rectangle. For several adjacent tiles, [GDAL](https://gdal.org/en/stable/programs/gdalwarp.html) accepts multiple source files before the destination.

Install the [GDAL command-line tools](https://gdal.org/en/stable/download.html) in a separate environment. Confirm both `gdalwarp --version` and `gdal_translate --version` work in the same shell. Run `gdalinfo my-city/ground.tif` to check the source coordinate system and coverage. If the file has no coordinate reference system, consult the provider before assigning one.

To rehearse the conversion without another download, start with the original Spain grid from option 1, then run this optional command. It creates a projected GeoTIFF in ETRS89 / UTM zone 29N for Galicia. Skip it when you already have your own GeoTIFF. Use an empty target folder or keep the source ASCII file under a separate name.

```bash
mv my-city/terrain.asc my-city/ign-source.asc
gdalwarp -s_srs EPSG:4258 -t_srs EPSG:25829 -tr 5 5 -r bilinear -dstnodata -9999 my-city/ign-source.asc my-city/ground.tif
```

Now adapt this example for a roughly 5 m grid. Substitute your own bounds after `-te`. Use the source resolution as a guide for `-tr`. Finer output cannot recover missing detail. This is an alternative to the Spanish WCS command.

```bash
gdalwarp -t_srs EPSG:4326 -te -8.38704 43.32898 -8.35698 43.34203 -tr 0.000045 0.000045 -r bilinear -dstnodata -9999 my-city/ground.tif my-city/crop.tif
gdal_translate -of AAIGrid my-city/crop.tif my-city/terrain.asc
```

Check the first six lines of `my-city/terrain.asc`. With the example bounds you should see 668 columns, 290 rows, a cell size of 0.000045 degrees and a missing-data value of -9999. GDAL resamples the surface during reprojection. In the short exercise the round trip through UTM produced 2,069.35 m versus 2,069.38 m with the bundled grid. Compare the profile and audit rather than expecting byte-identical heights.

The [grid reader](elevation.md#getting-a-grid) expects geographic degrees and loads the entire file. A small rectangular crop works. The narrower 20 m corridor in the Galicia fixture only reduces the bundled data size.

## C. Check bridge anchors

Open your horizontal line in QGIS or a local GeoJSON viewer. Look for bridges, elevated junctions and sudden terrain drops. For an OSM route this command lists each vertex beside its node ID and coordinates, then prints the fingerprint for the reviewed line.

```sh
PYTHONPATH="$tool" python3 -c '
from pathlib import Path
import json, elevation
line = json.loads(Path("my-city/flat/route.geojson").read_text(encoding="utf-8"))
for i, (node, point) in enumerate(zip(line["properties"]["osm_nodes"], line["geometry"]["coordinates"])):
    print(i, node, point)
print(elevation.line_sha256(line))
'
```

For each span, pick indices on trustworthy ground at both ends using [step 4](galicia.md#4-sample-terrain-and-span-the-bridge). Store the pairs under `bridges` and the printed string under `bridges_sha256`. For hand-drawn lines use the [GeoJSON fingerprint command](elevation.md) and the position order in your line. A changed route needs a fresh review. The shorter exercise has no bridge, so leave both keys out.

## D. Draw nearby streets

The following optional command builds a simple background from the same road file. It accepts both the bundled compact network and an Overpass raw JSON export with way geometry. It keeps roads separate from the driving line so a routing error is visible against the street network.

```sh
python3 -c '
import json
from pathlib import Path
data = json.loads(Path("my-city/roads.json").read_text(encoding="utf-8"))
features = []
for way in data.get("ways", data.get("elements", [])):
    if "highway" not in way.get("tags", {}) or way.get("type", "way") != "way":
        continue
    points = way.get("coords") or [[p["lon"], p["lat"]] for p in way["geometry"]]
    geometry = {"type":"LineString", "coordinates":points}
    features.append({"type":"Feature", "properties":{"kind":"road"}, "geometry":geometry})
context = {"type":"FeatureCollection", "features":features, "attribution":"© OpenStreetMap contributors", "license":"ODbL 1.0 · openstreetmap.org/copyright"}
Path("my-city/context.json").write_text(json.dumps(context), encoding="utf-8")
'
```

For parks, beaches or labels, add a polygon or a named point following the [context schema](preview.md#context-format). If you omit the background, also omit the `context` key below. A custom GeoJSON line needs its own licensed background or the default grid.

## E. Build and check your track

This final command adds the terrain, background and credits to the short exercise. For your own data, replace the attribution with the actual provider, product, license and modifications. Preserve any bridge settings you reviewed in C.

```sh
python3 -c '
import json
from pathlib import Path
p = Path("my-city/config.json")
cfg = json.loads(p.read_text(encoding="utf-8"))
cfg.update(dem="terrain.asc", context="context.json", smooth_m=10, attribution="Derived from MDT05 © Instituto Geográfico Nacional (CC BY 4.0, https://creativecommons.org/licenses/by/4.0/). Heights smoothed.")
p.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
'
python3 "$tool/build.py" --config my-city/config.json --output my-city/final
```

For the short exercise, expect 1,383 game samples and about 2,069 m of road with the terrain grid. Compare `my-city/flat/report.html` with `my-city/final/report.html`. The start and finish should still match. The short route includes the same tight bend as Galicia, so expect a compressed-edge warning near sample 411. Check the profile against familiar hills and inspect the sharpest corner in the mesh. Then follow [the placement instructions](galicia.md#place-a-course-in-a-development-copy) using your own input folder and an unused translation.

| Symptom | First thing to check |
| --- | --- |
| Unknown checkpoint or no directed path | Confirm the node belongs to a downloaded way. Check one-way arrows and widen the road query if necessary. |
| Outside grid or NODATA | Check box order, coordinate system and missing coverage. Download a wider crop. |
| Road dives into water | Review the deck anchors and the original grid heights. |
| Shortcut or pinched bend | Inspect the [mesh audit](road.md). Adjust width and rounding together, then compare with the original line. |
| Output directory already exists | Choose a new output name to preserve the earlier report. |

Save the recipe, checkpoint list, dated road extract, optional grid, background and source credits together. Rebuild once from that folder before sharing it. Check redistribution rights for each input and the resulting files.

[Check the output files](pipeline.md) · [Configure the builder](usage.md)
