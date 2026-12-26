# Routing a course along real roads

`routing.py` finds a course on OpenStreetMap roads. It needs only Python 3.9 or
later and works offline: you download the road data once, then routing reads a
JSON file.

```python
import json, routing

network = json.load(open("examples/galicia/osm.json", encoding="utf-8"))
checkpoints = json.load(open("examples/galicia/checkpoints.json", encoding="utf-8"))
feature = routing.route(network, checkpoints)  # GeoJSON Feature with a LineString
```

`course.py` reads the resulting Feature like any other LineString. It has no
`id` or `title`; give those to `course.py` with `--id` and `--title`.

## Input

`network` is one of two shapes:

- An Overpass API JSON answer, from a query that ends in `out body geom;`. Each
  way element needs `nodes`, and its positions come from `geometry` or from node
  elements in the same answer. Do not clip the output with a bbox on `out`,
  because clipped nodes have no position.
- A compact extract: `{"ways": [{"id", "tags", "nodes", "coords"}]}`, with one
  `[lon, lat]` in `coords` for each node id. `examples/galicia/osm.json` is one.
  Mind the order: `[lat, lon]` is usually still a valid position and cannot be
  caught.

The tags routing reads (`highway`, `oneway`, `junction` and the access keys
below) must be text, as OSM gives them. When you write your own extract, keep
the access keys: a road whose `access=no` was dropped becomes drivable.

`checkpoints` is a list of at least two OSM node ids, in driving order. Each must
be a node of a drivable way. The course starts at the first and ends at the
last. Repeat the first id at the end for a closed circuit.

## Output

A GeoJSON Feature with a 2D LineString in WGS84 `[lon, lat]`, one position per
OSM node passed. Properties:

- `source`, `attribution`, `license`, `license_url`: OpenStreetMap data is
  under the ODbL. Keep this attribution with anything made from the course.
- `osm_base_timestamp`, when the network carries one (`osm_base_timestamp` in a
  compact extract, `osm3s.timestamp_osm_base` in an Overpass answer).
- `length_m`: great-circle length in meters, rounded to 0.1.
- `checkpoints`: each checkpoint's `osm_node` and its `vertex` index.
- `osm_ways`: the ways driven, in order, without consecutive repeats.
- `osm_nodes`: the node id of every vertex.

The same input always gives the same output.

## Rules

- Drivable means `highway` in `routing.DRIVABLE`: motorway, trunk, primary,
  secondary, tertiary, unclassified, residential and living_street, plus the
  `_link` roads. Pass `highways=` to use another set, for example
  `routing.DRIVABLE | {"service"}`. A string is refused.
- Access is read from `access`, `vehicle`, `motor_vehicle` and `motorcar`, and
  the most specific of those present decides, as in OSM: `access=no` with
  `motor_vehicle=yes` is drivable, `access=yes` with `motorcar=no` is not. The
  way is skipped when that value is `no`, `private`, `agricultural` or
  `forestry`. Other values, such as `destination`, `delivery` or `permissive`,
  stay drivable.
- `oneway=yes|true|1` allows travel along the way's node order only,
  `oneway=-1|reverse` against it only, `oneway=no|false|0` both ways. Any other
  value, such as `reversible` or `alternating`, makes the way unusable.
- Without a `oneway` tag, `junction=roundabout|circular` and `highway=motorway`
  are one way along the node order. Everything else is two way.
- Between consecutive checkpoints the course takes the shortest directed path by
  great-circle length. Ties go to the path whose nodes come off the queue first,
  ordered by node id. Between two nodes joined by more than one way, the
  shortest way wins, then the lowest way id.

## Errors

`route` raises `routing.RouteError`, a `ValueError`, with a message that names
the checkpoint, node or way at fault when:

- the network has neither shape, or a way has a missing or bad position, a
  node id that is not an integer, or a routing tag that is not text;
- an Overpass answer carries a `remark` with an error, such as a timeout: its
  elements are incomplete and a course on them could take the wrong roads;
- there are fewer than two checkpoints, an id is not an integer, two consecutive
  checkpoints are the same node, or a checkpoint is not in the network or not
  on a drivable way;
- no directed path joins two checkpoints, often because one-way roads only run
  the other way or the network was cut too tight;
- the course would drive the same stretch of road twice, which happens with a
  U-turn at a checkpoint or when legs overlap. Crossing its own path at a
  junction is fine.

## Limits

- No turn restrictions (OSM relations), no turn costs and no U-turn bans inside
  a leg. Add checkpoints to steer around a turn that is not allowed.
- No time or vehicle conditions (`oneway:conditional`, `access:conditional`),
  lanes or speeds. Tags stay in the network for other tools to read.
- The shortest path is not always the most fun one. Checkpoints are the way to
  choose the roads.
- No heights. Elevation, width and scenery are done by other tools.
- Positions are taken as given. A node shared by two ways keeps the first
  position read.

## Getting data for another place

1. Find the area on <https://www.openstreetmap.org> and note a bounding box,
   south, west, north, east, a little larger than the course.
2. Run a query like this one at <https://overpass-turbo.eu> or with
   `curl --data-urlencode data@query.overpassql https://overpass-api.de/api/interpreter -o osm.json`:

   ```
   [out:json][timeout:60][bbox:SOUTH,WEST,NORTH,EAST];
   way["highway"~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|motorway_link|trunk_link|primary_link|secondary_link|tertiary_link)$"];
   out body geom;
   ```

   Keep the query file next to the data and note the answer's
   `osm3s.timestamp_osm_base`. `examples/galicia/query.overpassql` asks for
   fewer road types: no `motorway`, `motorway_link` or `living_street`. For
   another place, use the list above so that no drivable road is missing.
   Respect the Overpass usage policy: one query, a small box.
3. Pick checkpoint nodes. In overpass turbo or the OSM website (Map Data layer),
   click a way and open its nodes; the number in `node/123456` is the id. Choose
   junction nodes or nodes in the middle of a road, in driving order, and check
   one-way arrows. For a stretch that must be driven, put checkpoints at both
   ends of it.
4. Run `route` and look at the result on a map, for example by dropping the
   GeoJSON on <https://geojson.io>. If it takes the wrong road, add a
   checkpoint on the right one.

`examples/galicia/` is a worked, offline example.
