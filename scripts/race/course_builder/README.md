# Course builder

Turn real roads or a GeoJSON line into a race track for the game's Survey format. Inspect the map, elevation profile and road mesh before changing any game files.

![Oblique view of the Galicia road mesh with heights exaggerated fivefold and a detail of the triangles](examples/galicia/images/mesh.png)

## Choose a guide

| I want to… | Start here |
| --- | --- |
| Run a command or look up a setting | [Using the builder](usage.md) |
| Understand how roads become game samples | [Pipeline and file formats](pipeline.md) |
| Follow a worked example with every input and output | [Galicia in eight steps](galicia.md) |
| Compare two racing lines around one island | [Perillo roundabout](galicia.md#alternative-layouts-choosing-your-path-around-a-roundabout) |
| Build my own route from local data | [Your city in five steps](city.md) |
| Drive a generated road on macOS | [Optional Unreal preview](unreal.md) |
| Build a standalone Mac app | [Package and verify a local demo](package.md) |

## Try it offline

From the repository root, with Python 3.9+ and no extra packages:

```sh
python3 scripts/race/course_builder/build.py --config scripts/race/course_builder/examples/galicia/config.json --output pasaxe
```

Open `pasaxe/report.html` or [download the standalone map](examples/galicia/expected/map.html) and open it locally. Select a numbered checkpoint to compare the original line with the generated track. Expect one warning about compressed inside edges, most pronounced near 1.81 km. [Step 6](galicia.md#6-inspect-the-mesh-and-reproduce-a-failure) shows how to distinguish a compressed edge from an inverted triangle. If you already built the example, use a fresh output folder.

[![Roads and route from A Pasaxe to Bastiagueiro in Galicia](examples/galicia/images/map.png)](examples/galicia/expected/map.svg)

## Galicia walkthrough

| Step | What you do | What to check |
| --- | --- | --- |
| 1 | [Run the example](galicia.md#1-run-the-example-once) | Open the offline report |
| 2 | [Choose the roads](galicia.md#2-choose-the-roads) | Find the start in the network |
| 3 | [Pick checkpoints](galicia.md#3-pick-checkpoints-and-check-the-route) | Follow the correct bridge deck |
| 4 | [Add terrain](galicia.md#4-sample-terrain-and-span-the-bridge) | Keep the road above the water |
| 5 | [Build the game samples](galicia.md#5-turn-the-line-into-game-samples) | Read the six arrays and measure corner cuts |
| 6 | [Inspect the mesh](galicia.md#6-inspect-the-mesh-and-reproduce-a-failure) | Reproduce and diagnose a folded road |
| 7 | [Review the map](galicia.md#7-review-the-map-and-export-the-row) and [place the course](galicia.md#place-a-course-in-a-development-copy) | Stage a course list away from Tel Aviv |
| 8 | [Compare the fixtures](galicia.md#8-compare-your-build-with-the-fixtures) | Check the ten outputs and run the tests |

[Browse all ten outputs](examples/galicia/expected/) · [Inspect the height profile](examples/galicia/expected/elevation.svg) · [Run the tests](galicia.md#8-compare-your-build-with-the-fixtures)

## License

Code and synthetic examples follow the repository MIT license. The [Galicia source notes](examples/galicia/README.md) cover the ODbL road network and the separately licensed IGN terrain grid. Keep both credits with derived previews.
