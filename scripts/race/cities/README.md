# Six city courses

The runtime reads the existing survey file. The six new entries occupy slots 4 through
9 in this order: Jerusalem, Haifa, Rothschild, Eilat, Dead Sea and the intercity drive.
Each is a point-to-point race. The checkered line is 26 m before the last sample, as
in RaceMode. Distances below follow the 3D centerline in meters. Positive side is right.

| Course | Length | Features |
| --- | ---: | --- |
| Jerusalem | 2131.91 | Jaffa Gate 76, square 105 to 145, market 150 to 260, launch 313, landing 339 to 355, Cardo 495 to 600, Hurva Square 610, quiet overlook 780 to 970, Dung Gate 1025, Zion Gate 1598 |
| Haifa | 2430.04 | Descent from 212 to 5 m, shrine and terraces beside the 865 m bend, harbor cranes after 2170 |
| Rothschild | 2239.16 | Night lighting, widened boulevard 320 to 450, painted lanes centered at ±4 m |
| Eilat | 1989.71 | Right-hand shore, lagoon, marina and stepped hotels |
| Dead Sea | 2371.73 | Salt shore 955 to 1250, fortress above the bend at 1440 |
| Intercity | 4057.30 | Painted lanes centered at ±4.5 m from 720 to 960, tunnel 3110 to 3270, bridge near 3940 |

The split markings are traversable. The road stays continuous under the rooftop
jump. The wheel model, launch impulse, quiet zone and gameplay limits belong to the
race simulation. The plaza and prayer areas are scenery behind a continuous barrier.

## Survey references and adaptations

© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright),
[ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The offline reference
came from the [Old City bounding box](https://api.openstreetmap.org/api/0.6/map?bbox=35.2260,31.7710,35.2360,31.7788).
Elevation reference came from [AWS Terrain Tiles](https://registry.opendata.aws/terrain-tiles/),
Skadi N31E035, in the elevation-tiles-prod bucket. The coordinates and bilinear
height samples below are for aligning scenery. They do not measure pavement height.

| Feature | OSM reference | Latitude | Longitude | Sample m |
| --- | --- | ---: | ---: | ---: |
| Jaffa Gate | node 561157424 | 31.776628 | 35.227544 | 776.0 |
| David Street | way 279685572 | 31.776746 | 35.229890 | 770.0 |
| Cardo | node 560716500 | 31.775029 | 35.230900 | 769.3 |
| Hurva Plaza | way 290730185 | 31.775224 | 35.231646 | 766.0 |
| Western Wall Plaza | way 26492734 | 31.776405 | 35.233942 | 734.8 |
| Dung Gate | node 29944308 | 31.774826 | 35.234173 | 723.1 |
| Zion Gate | node 5003920348 | 31.772857 | 35.229638 | 771.6 |
| Armenian Patriarchate Road | way 44376240 | 31.774438 | 35.228669 | 778.6 |
| Dome of the Rock | way 4709536 | 31.778044 | 35.235303 | 747.2 |

Local Jerusalem coordinates use 35.2278° E and 31.7767° N as the origin,
94,700 meters per degree east and 110,900 meters per degree south. The route
uses the relative elevations of Jaffa Gate, the Cardo, Hurva, the plaza, Dung
Gate and Zion Gate, scaled by about 0.55 around Jaffa Gate at game height 38 m.
The approach curves, rooftop jump, wider market, paved shoulders, outside wall
return and runoff are invented for racing. The white dome sits across the widened
square to frame it through the Cardo columns. The gold dome is larger and closer
to David Street so it reads from the ramp. Other courses use fictional street
layouts inspired by their named locations. All models are original.

## Jerusalem architecture

The [photographs](../../../CREDITS.md#jerusalem-reference-photographs) guide the
three gate profiles, arcades, domes, market vaults, plaza and hill silhouettes.
The [31 Unreal cameras](jerusalem-views.csv) cover the race in course order.
They use game coordinates and are independent of steering and item randomness.
For each row the fields are name, world X, Y, Z in meters, yaw, pitch and horizontal
field of view in degrees. Compare shape, material and visibility. The widened
route changes the perspective from the photographs.

The [Jaffa Gate panorama](https://www.google.com/maps/@?api=1&map_action=pano&pano=ILlABNiqxUZTCorw-0X7SA&heading=70.28&pitch=0.19)
guided the doors, turn and recessed slit. The exit opens onto the New Imperial
Hotel and citadel wall before the stepped stalls and vaults of David Street.
The kart passage widens to fit a racing field and has a smooth driving line.
The Israeli flag above the dome, portrait panels and skyline postcards are
fictional additions. The skyline represents places outside the Old City.

The building table contains 876 simplified OpenStreetMap outlines, 5,470 corners
and 3,718 roof triangles. Two outlines had height tags, three used floor counts
and 871 use deterministic estimates. Footprints set the plan of the roofs.
Roof shapes in elevation, windows, tanks and roof rooms are artistic choices.
The generator adjusts the ground to the racing grade and caps buildings that
would obstruct the ramp view. It leaves clearance for the road, detailed
frontages and monuments. The hills beyond the extract are procedural.

JerusalemStone.h generates repeatable color, relief normals and mip levels for
limestone and paving. JerusalemLife.inl groups existing trees and people into
mesh instances. JerusalemPlaza.inl adds 97 figures facing the Wall in 20 groups.
Each group pivots above the waist with its own timing. Course changes remove
the instances and the animation targets. JerusalemPlaces.inl adds the bread
carts, guards and local history displays.
The lower Western Wall uses individually modeled block margins. The quiet zone
also suppresses music notes and item controls while preserving inventory.

## Regenerate and check

Run from the repository root. The survey generator requires NumPy and SciPy.
The lettering bake uses Pillow 13, arabic-reshaper 3.1 and python-bidi 0.6.7.
The optional footprint bake requires Shapely 2.1 or newer, the OSM XML and the
compressed HGT tile. The game builds from the checked-in table without network
access. OSM changes over time. The SHA-256 hashes used for this bake were
`1a92a0fcae665e8fa0dc92551055d6781cefd7b76c403d695c2ac83b38508f45` (XML)
and `86b1155f55c1ad40d9ba95fc513860a148e11e492e2d9218a033a8ec7d6cd290`
(HGT gzip). Omit `--check` to regenerate the table from a newer extract.

```sh
.venv/bin/python scripts/race/cities/anchors.py /path/to/oldcity.osm /path/to/N31E035.hgt.gz
.venv/bin/python scripts/race/cities/routes.py --publish
.venv/bin/python scripts/race/cities/lettering.py
.venv/bin/python scripts/race/cities/quarter.py /path/to/oldcity.osm /path/to/N31E035.hgt.gz --check
blender -b -t 4 -noaudio --python-exit-code 1 -P scripts/race/cities/kit.py
```

The survey generator preserves the existing four entries. Blender triangulates the
models into CityKit.h. CityWorld.cpp instantiates them in local meters and emits
procedural mesh sections using the cooked M_Building, M_PromTrack, M_Road and
M_Pool materials. Call CityWorld::Show after the environment and Uman calls on
every change, including switches back to original courses.

```sh
scratch="$HOME/Cleanup/Tel-Aviv-Tayelet-Racer/$(date +%F)-cities"
.venv/bin/python scripts/race/cities/inspect_routes.py "$scratch"
blender -b -t 4 --python-exit-code 1 -P scripts/race/cities/render.py -- "$scratch" jerusalem 35 146 328 575 822
```

For the packaged Mac version, run the camera pass from the repository root.

```sh
unreal/Output/Mac/TayeletRacer.app/Contents/MacOS/TayeletRacer -RenderOffscreen -windowed -ForceRes -ResX=1600 -ResY=900 -NoCount -NoAnalytics -nosound -unattended -RaceViews=jerusalem -RaceViewFile="$PWD/scripts/race/cities/jerusalem-views.csv" -RaceOut="$scratch/views"
```

The standalone C++ check executes the same mesh builder with an offline survey
adapter. It checks road winding, sample spacing, racing line margin and sampled
scenery clearance. It exports triangle buffers for the optional Blender view.
The viewer substitutes simple materials and lights. It does not validate Unreal
shading, streaming, runtime memory, vehicle dynamics or multiplayer.
