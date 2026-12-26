"""Find a course along real roads: OpenStreetMap ways in, one GeoJSON LineString Feature out.
Standard library only, works offline. See routing.md.

route(network, checkpoints) joins the shortest drivable paths between consecutive checkpoints, which are
OSM node ids. Travel follows the way's direction where OSM says it is one way, including roundabouts.
The network is an Overpass API JSON answer ("elements", from `out body geom`) or a compact extract
({"ways": [{"id", "tags", "nodes", "coords": [[lon, lat], ...]}]}). Positions stay WGS84 [lon, lat]."""

import heapq
import math

DRIVABLE = frozenset(
    {
        "motorway",
        "trunk",
        "primary",
        "secondary",
        "tertiary",
        "unclassified",
        "residential",
        "living_street",
        "motorway_link",
        "trunk_link",
        "primary_link",
        "secondary_link",
        "tertiary_link",
    }
)
FORWARD = {"yes", "true", "1"}
BOTH = {"no", "false", "0"}
BACKWARD = {"-1", "reverse"}
NO_CARS = {"no", "private", "agricultural", "forestry"}
ACCESS_KEYS = ("access", "vehicle", "motor_vehicle", "motorcar")  # General to specific.
TEXT_KEYS = ("highway", "oneway", "junction") + ACCESS_KEYS
R = 6371008.8  # Mean Earth radius in meters.

ATTRIBUTION = {
    "source": "© OpenStreetMap contributors",
    "attribution": "https://www.openstreetmap.org/copyright",
    "license": "ODbL-1.0",
    "license_url": "https://opendatacommons.org/licenses/odbl/1-0/",
}


class RouteError(ValueError):
    """A network or checkpoints that cannot make a course."""


def haversine(a, b):
    """Great-circle distance in meters between two [lon, lat] positions."""
    p1, p2 = math.radians(a[1]), math.radians(b[1])
    dp, dl = p2 - p1, math.radians(b[0] - a[0])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(min(1.0, math.sqrt(h)))


def _id(v, what):
    if isinstance(v, bool) or not isinstance(v, int):
        raise RouteError(f"{what} must be an integer OSM id, got {v!r}")
    return v


def _lonlat(lon, lat, what):
    for v in (lon, lat):
        if (
            isinstance(v, bool)
            or not isinstance(v, (int, float))
            or not math.isfinite(v)
        ):
            raise RouteError(f"{what} has a bad coordinate: {v!r}")
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        raise RouteError(f"{what} is outside WGS84 range: [{lon}, {lat}]")
    return (float(lon), float(lat))


def _tags(tags, wid):
    """A way's tags, checked so that the ones routing reads are text."""
    if tags is None:
        return {}
    if not isinstance(tags, dict):
        raise RouteError(f"way {wid} tags must be an object, got {tags!r}")
    for k in TEXT_KEYS:
        if k in tags and not isinstance(tags[k], str):
            raise RouteError(f"way {wid} tag {k} must be text, got {tags[k]!r}")
    return tags


def _ways(network):
    """Yield (way id, tags, node ids, [lon, lat] per node) from either input format."""
    if not isinstance(network, dict):
        raise RouteError("network must be a JSON object")
    remark = network.get("remark")
    if isinstance(remark, str) and "error" in remark.lower():
        raise RouteError(
            f"the Overpass answer is incomplete ({remark.strip()}); use a smaller box or a longer timeout"
        )
    if isinstance(network.get("ways"), list):
        for w in network["ways"]:
            if not isinstance(w, dict):
                raise RouteError("every entry of ways must be an object")
            wid = _id(w.get("id"), "way id")
            nodes, coords = w.get("nodes"), w.get("coords")
            if (
                not isinstance(nodes, list)
                or not isinstance(coords, list)
                or len(nodes) != len(coords)
            ):
                raise RouteError(
                    f"way {wid} needs nodes and coords lists of the same length"
                )
            pts = []
            for n, c in zip(nodes, coords):
                if not isinstance(c, list) or len(c) < 2:
                    raise RouteError(
                        f"way {wid} has a bad position for node {n!r}: {c!r}"
                    )
                pts.append(_lonlat(c[0], c[1], f"way {wid} node {n}"))
            yield wid, _tags(w.get("tags"), wid), nodes, pts
        return
    elements = network.get("elements")
    if not isinstance(elements, list):
        raise RouteError(
            'network needs a "ways" list (compact extract) or an "elements" list (Overpass JSON)'
        )
    known = {}
    for e in elements:
        if (
            isinstance(e, dict)
            and e.get("type") == "node"
            and "lat" in e
            and "lon" in e
        ):
            n = _id(e.get("id"), "node id")
            known[n] = _lonlat(e["lon"], e["lat"], f"node {n}")
    for e in elements:
        if not isinstance(e, dict) or e.get("type") != "way":
            continue
        wid = _id(e.get("id"), "way id")
        nodes, geom = e.get("nodes"), e.get("geometry")
        if not isinstance(nodes, list):
            raise RouteError(f"way {wid} has no nodes list; query with `out body geom`")
        if not isinstance(geom, list) or len(geom) != len(nodes):
            geom = [None] * len(nodes)
        pts = []
        for n, g in zip(nodes, geom):
            _id(n, f"node in way {wid}")
            if isinstance(g, dict) and "lat" in g and "lon" in g:
                pts.append(_lonlat(g["lon"], g["lat"], f"way {wid} node {n}"))
            elif n in known:
                pts.append(known[n])
            else:
                raise RouteError(
                    f"way {wid} node {n} has no position; query with `out body geom` and no bbox clip on out"
                )
        yield wid, _tags(e.get("tags"), wid), nodes, pts


def directions(tags, highways=DRIVABLE):
    """(forward, backward) travel allowed on a way with these tags, or (False, False) if not drivable."""
    if not isinstance(tags, dict) or tags.get("highway") not in highways:
        return False, False
    access = [tags[k] for k in ACCESS_KEYS if k in tags]
    if access and access[-1] in NO_CARS:  # The most specific key decides.
        return False, False
    oneway = tags.get("oneway")
    if oneway in FORWARD:
        return True, False
    if oneway in BACKWARD:
        return False, True
    if oneway in BOTH:
        return True, True
    if (
        oneway is not None
    ):  # reversible, alternating, or something unknown: never guess.
        return False, False
    implied = (
        tags.get("junction") in ("roundabout", "circular")
        or tags.get("highway") == "motorway"
    )
    return True, not implied


def graph(network, highways=DRIVABLE):
    """Directed road graph: (positions {node: (lon, lat)}, edges {node: [(to, meters, way)]}).
    Between two nodes only the shortest edge is kept, the lowest way id on a tie."""
    if isinstance(highways, str):
        raise TypeError("highways must be a set of highway values, not a string")
    pos, best = {}, {}
    for wid, tags, nodes, pts in _ways(network):
        for n, p in zip(nodes, pts):
            pos.setdefault(_id(n, f"node in way {wid}"), p)
        fwd, bwd = directions(tags, highways)
        for a, b in zip(nodes, nodes[1:]):
            if a == b:
                continue
            d = haversine(pos[a], pos[b])
            for u, v, ok in ((a, b, fwd), (b, a, bwd)):
                if ok and (d, wid) < best.get((u, v), (math.inf, 0)):
                    best[(u, v)] = (d, wid)
    edges = {}
    for (u, v), (d, wid) in sorted(best.items()):
        edges.setdefault(u, []).append((v, d, wid))
        edges.setdefault(v, [])
    return pos, edges


def shortest(edges, start, end):
    """Shortest directed path as (nodes, ways), or None. Ties resolve by node id, so output is stable."""
    dist, prev, heap = {start: 0.0}, {}, [(0.0, start)]
    while heap:
        d, u = heapq.heappop(heap)
        if u == end:
            break
        if d > dist[u]:
            continue
        for v, w, wid in edges.get(u, ()):
            nd = d + w
            if nd < dist.get(v, math.inf) - 1e-9:
                dist[v], prev[v] = nd, (u, wid)
                heapq.heappush(heap, (nd, v))
    if end not in dist:
        return None
    nodes, ways, n = [end], [], end
    while n != start:
        n, wid = prev[n]
        nodes.append(n)
        ways.append(wid)
    return nodes[::-1], ways[::-1]


def route(network, checkpoints, *, highways=DRIVABLE):
    """GeoJSON Feature with a 2D LineString through the checkpoints, in order, along drivable roads.
    Repeat the first checkpoint at the end for a closed circuit.
    Raises RouteError, a ValueError, when no course fits."""
    if not isinstance(checkpoints, list) or len(checkpoints) < 2:
        raise RouteError("checkpoints must be a list of at least two OSM node ids")
    cps = [_id(c, f"checkpoint {i}") for i, c in enumerate(checkpoints)]
    pos, edges = graph(network, highways)
    for i, c in enumerate(cps):
        if c not in edges:
            where = "is on no drivable way" if c in pos else "is not in the network"
            raise RouteError(f"checkpoint {i} (node {c}) {where}")
        if i and c == cps[i - 1]:
            raise RouteError(f"checkpoints {i - 1} and {i} are the same node {c}")
    nodes, ways, marks = [cps[0]], [], [{"osm_node": cps[0], "vertex": 0}]
    for i in range(1, len(cps)):
        leg = shortest(edges, cps[i - 1], cps[i])
        if leg is None:
            raise RouteError(
                f"no drivable path from node {cps[i - 1]} (checkpoint {i - 1}) to node {cps[i]} "
                f"(checkpoint {i}) that respects one-way roads; move a checkpoint or widen the network"
            )
        nodes += leg[0][1:]
        ways += leg[1]
        marks.append({"osm_node": cps[i], "vertex": len(nodes) - 1})
    seen = {}
    for i, pair in enumerate(zip(nodes, nodes[1:])):
        key = tuple(sorted(pair))
        if key in seen:
            raise RouteError(
                f"the course drives the road between nodes {key[0]} and {key[1]} twice "
                f"(vertices {seen[key]} and {i}); add or move checkpoints to avoid U-turns and overlaps"
            )
        seen[key] = i
    coords = [list(pos[n]) for n in nodes]
    length = sum(haversine(a, b) for a, b in zip(coords, coords[1:]))
    sequence = [w for i, w in enumerate(ways) if i == 0 or ways[i - 1] != w]
    props = dict(ATTRIBUTION)
    osm3s = network.get("osm3s")
    stamp = network.get("osm_base_timestamp") or (
        osm3s.get("timestamp_osm_base") if isinstance(osm3s, dict) else None
    )
    if isinstance(stamp, str):
        props["osm_base_timestamp"] = stamp
    props.update(
        length_m=round(length, 1),
        checkpoints=marks,
        osm_ways=sequence,
        osm_nodes=nodes,
    )
    return {
        "type": "Feature",
        "properties": props,
        "geometry": {"type": "LineString", "coordinates": coords},
    }
