[Course builder](README.md) · [Usage](usage.md) · [Pipeline](pipeline.md) · [Galicia](galicia.md) · [Your city](city.md)

# Run the course builder

Use Python 3.9 or later from the repository root. The builder needs only the standard library. GDAL is optional for [preparing a GeoTIFF](city.md#b-download-and-crop-terrain). The examples run offline.

## Build from a line

Save the following as `demo.json` in the repository root. The [synthetic input](synthetic.geojson) contains one line with heights and a point marker. Only the line defines the track.

```json
{
  "geojson": "scripts/race/course_builder/synthetic.geojson",
  "id": "harbour",
  "title": "The Harbour",
  "round_m": 8
}
```

```sh
tool=scripts/race/course_builder
python3 "$tool/build.py" --config demo.json --output harbour
```

Open `harbour/report.html` in your browser. The [output table](pipeline.md) explains the files. Each build requires a fresh output directory. Paths in the JSON file are relative to that file. Paths passed on the command line are relative to your working directory.

## Choose a recipe

- **One geographic line.** Set `geojson` to a WGS84 LineString or a feature containing it. See [accepted formats](geojson.md).
- **Road network.** Use `network` and `checkpoints` together instead of `geojson`. Supply a unique `id` and readable `title`. See [the complete Galicia config](examples/galicia/config.json).
- **Just a game row.** Use [course.py](geojson.md) if you need only the GeoJSON conversion. It skips routing, terrain sampling, smoothing and mesh inspection.

## Configure a build

| Key | Units or format | Effect |
| --- | --- | --- |
| `id`, `title` | Lowercase identifier and display name | Start the ID with a letter or digit. Later characters may also include hyphens and underscores. |
| `place` | [east, south, up] in meters | Translate the row, mesh and map together. Defaults to [0, 0, 0]. A coordinate above 100 km on any axis triggers a precision warning. Translation magnitudes of 2²⁴ m or greater are rejected. See [placement](galicia.md#place-a-course-in-a-development-copy). |
| `spacing` | Meters, default 1 | Target distance between samples. Minimum 0.05 m. |
| `half_width` | Meters, default 4 | Distance from the center to each edge. |
| `speed` | m/s, default 20 | Constant AI pace input. Human driving is unrestricted. Replace the constant with a braking-aware profile before racing. |
| `dem` | .asc or .asc.gz | Read heights from a local geographic grid. |
| `bridges`, `bridges_sha256` | Index pairs and optional coordinate fingerprint | Estimate elevated spans on a reviewed route. [Choose anchors](city.md#c-check-bridge-anchors). |
| `round_m` | Horizontal filter half-window in meters | Round bends before vertical filtering. Omit to keep the original plan. |
| `smooth_m`, `protected` | Vertical filter radius and optional distance intervals in meters | Smooth height outside protected intervals. Requires a positive radius when using intervals. |
| `max_slope`, `max_angle` | Percent and degrees | Optional limits for [mesh inspection](road.md). |
| `checkpoint_names` | Optional list of names in route order | One per selected node or vertex. Otherwise the table identifies the node or vertex by number. |
| `checkpoint_vertices` | Optional ordered zero-based indices for GeoJSON | Mark positions on a hand-drawn line. Start and end are always shown. |
| `context`, `attribution` | [Background file](preview.md#context-format) and source credit text | Draw local features and record data sources. |

## Read the result

| Exit | Meaning | Next action |
| --- | --- | --- |
| 0 | Build completed with no audit errors. Warnings are possible. | Inspect the report and compare the line with the roads. |
| 1 | The mesh audit found errors. | Read the saved report. Try the [deliberately sharp example](galicia.md#6-inspect-the-mesh-and-reproduce-a-failure). |
| 2 | Invalid input, arguments or file operation. | Check the terminal message, input paths and output directory. |

The builder writes a single course object. It never edits the game. Follow [the staging procedure](galicia.md#place-a-course-in-a-development-copy) to prepare a separate list for a development copy.

[Understand the pipeline](pipeline.md) · [Build your own route](city.md)
