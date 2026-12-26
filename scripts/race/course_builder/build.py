"""Build a Survey row, road preview and diagnostic report from local files."""

import argparse
import json
import math
from itertools import accumulate
from pathlib import Path

import course
import elevation
import preview
import road
import routing


def read(path):
    return json.loads(
        path.read_text(encoding="utf-8"), parse_constant=course._reject_constant
    )


def rounded(row, radius):
    """Three symmetric moving averages in plan, preserving both endpoints."""
    points = list(zip(row["x"], row["y"], row["z"]))
    pitch = sum(map(math.dist, points, points[1:])) / (len(points) - 1)
    window = int(radius / pitch)
    for _ in range(3):
        prefix = [list(accumulate(axis, initial=0)) for axis in list(zip(*points))[:2]]
        for i, (_, _, z) in enumerate(points):
            k = min(window, i, len(points) - 1 - i)
            if k:
                points[i] = (
                    *((a[i + k + 1] - a[i - k]) / (2 * k + 1) for a in prefix),
                    z,
                )
    pts, length = course.sample(points, pitch)
    result = dict(row)
    for key, axis in zip("xyz", zip(*pts)):
        result[key] = [round(v, 4 if key == "z" else 3) for v in axis]
    for key in "wov":
        result[key] = [row[key][0]] * len(pts)
    course.check_row(result)
    return result, length


def route_offsets(row, coords, place):
    """Compare both sets of vertices with the opposite polyline in local XY."""
    positions = course.read_positions(coords)
    source = [p[:2] for p in course.project(positions, positions[0][:2], 0)]
    samples = [(x - place[0], y - place[1]) for x, y in zip(row["x"], row["y"])]
    return directed_offset(samples, source), directed_offset(source, samples)


def directed_offset(vertices, points):
    """Largest distance from an input vertex to its nearest segment, in meters."""
    # Split the line into contiguous blocks. Most samples are close to
    # their previous match, so skip blocks outside the current search radius.
    blocks = []
    for start in range(0, len(points) - 1, 16):
        block = points[start : start + 17]
        xs, ys = zip(*block)
        blocks.append((min(xs), min(ys), max(xs), max(ys), block))
    furthest = 0.0
    index = 0
    previous = 0
    for i, (x, y) in enumerate(vertices):
        best = math.inf
        for step in range(len(blocks)):
            j = (previous + step) % len(blocks)
            left, top, right, bottom, block = blocks[j]
            if (
                x < left - best
                or x > right + best
                or y < top - best
                or y > bottom + best
            ):
                continue
            for (ax, ay), (bx, by) in zip(block, block[1:]):
                dx, dy = bx - ax, by - ay
                den = dx * dx + dy * dy
                t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / den)) if den else 0
                distance = math.hypot(x - ax - t * dx, y - ay - t * dy)
                if distance < best:
                    best, match = distance, j
                if best <= furthest:
                    break
            if best <= furthest:
                break
        previous = match
        if best > furthest:
            furthest, index = best, i
    return furthest, index


def checkpoint_data(row, coords, props, cfg, place):
    """Match route vertices to the final axis. Distances follow the original route."""
    samples = [(x - place[0], y - place[1]) for x, y in zip(row["x"], row["y"])]
    # Retain original indices even if two successive source positions coincide.
    kx, ky = course.metres_per_degree(coords[0][1])
    points = [((p[0] - coords[0][0]) * kx, (coords[0][1] - p[1]) * ky) for p in coords]
    distances = list(accumulate(map(math.dist, points, points[1:]), initial=0.0))
    stops = props.get("checkpoints", [])
    if "checkpoint_vertices" in cfg:
        if "network" in cfg or not isinstance(cfg["checkpoint_vertices"], list):
            raise ValueError(
                "checkpoint_vertices requires a GeoJSON line and a list of indices"
            )
        stops = [{"vertex": v} for v in cfg["checkpoint_vertices"]]
    if not isinstance(stops, list) or not all(isinstance(s, dict) for s in stops):
        raise ValueError("checkpoints must be a list of objects with vertex indices")
    indices = [s.get("vertex") for s in stops]
    if any(type(i) is not int or not 0 <= i < len(points) for i in indices) or any(
        b <= a for a, b in zip(indices, indices[1:])
    ):
        raise ValueError("checkpoint vertices must be in range and strictly increasing")
    names = cfg.get("checkpoint_names", [""] * len(stops))
    if (
        not isinstance(names, list)
        or len(names) != len(stops)
        or not all(isinstance(name, str) for name in names)
    ):
        raise ValueError("supply one checkpoint name per checkpoint")
    lookup = {i: (name, s.get("osm_node")) for i, name, s in zip(indices, names, stops)}
    result = []
    for i in sorted({0, len(points) - 1, *indices}):
        name, node = lookup.get(i, ("", None))
        role = "Start" if i == 0 else "End" if i == len(points) - 1 else "Via"
        offset, _ = directed_offset([points[i]], samples)
        result.append(
            {
                "name": name or (f"Node {node}" if node is not None else f"Vertex {i}"),
                "role": role,
                "osm_node": node,
                "vertex": i,
                "longitude": coords[i][0],
                "latitude": coords[i][1],
                "distance_m": round(distances[i], 2),
                "offset_m": round(offset, 3),
                "outside": offset > row["w"][0],
            }
        )
    return points, result


def build(config, output):
    cfg = read(config)
    if not isinstance(cfg, dict):
        raise TypeError("expected a configuration object")

    def load(key):
        return read(config.parent / cfg[key])

    unknown = cfg.keys() - {
        "network",
        "checkpoints",
        "checkpoint_names",
        "checkpoint_vertices",
        "geojson",
        "id",
        "title",
        "context",
        "place",
        "attribution",
        "dem",
        "bridges",
        "bridges_sha256",
        "smooth_m",
        "protected",
        "round_m",
        "spacing",
        "half_width",
        "speed",
        "max_slope",
        "max_angle",
    }
    if unknown:
        raise ValueError(f"unknown options: {sorted(unknown)}")
    if ("network" in cfg) == ("geojson" in cfg) or ("network" in cfg) != (
        "checkpoints" in cfg
    ):
        raise ValueError("choose geojson or network with checkpoints")
    if (
        "bridges" in cfg
        and "dem" not in cfg
        or "bridges_sha256" in cfg
        and "bridges" not in cfg
        or "protected" in cfg
        and not cfg.get("smooth_m")
    ):
        raise ValueError(
            "bridges require dem, bridges_sha256 requires bridges and protected requires positive smooth_m"
        )
    if not isinstance(cfg.get("attribution", ""), str):
        raise TypeError("attribution must be text")
    for key in (
        "round_m",
        "smooth_m",
        "spacing",
        "half_width",
        "speed",
        "max_slope",
        "max_angle",
    ):
        value = cfg.get(key, 0)
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError(f"invalid {key}")
    place = cfg.get("place", [0, 0, 0])
    if (
        not isinstance(place, list)
        or len(place) != 3
        or any(type(v) not in (int, float) or not math.isfinite(v) for v in place)
    ):
        raise ValueError("place must be [east, south, up] in meters")
    doc = (
        routing.route(load("network"), load("checkpoints"))
        if "network" in cfg
        else load("geojson")
    )
    coords, props = course.find_line(doc)
    feature = {
        "type": "Feature",
        "properties": props,
        "geometry": {"type": "LineString", "coordinates": coords},
    }
    if "dem" in cfg:
        feature = elevation.elevate(
            feature,
            config.parent / cfg["dem"],
            bridges=cfg.get("bridges"),
            bridges_sha256=cfg.get("bridges_sha256"),
        )
    row, length = course.build(
        feature,
        place=place,
        course_id=cfg.get("id"),
        title=cfg.get("title"),
        **{k: cfg[k] for k in ("spacing", "half_width", "speed") if k in cfg},
    )
    if cfg.get("round_m"):
        row, length = rounded(row, cfg["round_m"])
        if length < 2 * course.FINISH_BEFORE_END:
            raise ValueError("rounded route too short")
    if cfg.get("smooth_m"):
        row = elevation.smooth(
            row, radius_m=cfg["smooth_m"], protected=cfg.get("protected")
        )
    vertices, faces = road.mesh(row)
    audit = road.inspect_road(
        row,
        vertices,
        faces,
        max_slope=cfg.get("max_slope"),
        max_angle=cfg.get("max_angle"),
    )
    if max(abs(x) for key in "xyz" for x in row[key]) > 100000:
        audit["warnings"].append(
            "Coordinates exceed 100 km from the origin on one axis. Move the course closer to preserve 32-bit engine precision."
        )
    context = load("context") if "context" in cfg else None
    if cfg.get("round_m"):
        (shift, index), (miss, vertex) = route_offsets(row, coords, place)
        audit["axis"]["max_offset_from_route"] = {
            "meters": round(shift, 4),
            "sample": index,
        }
        audit["axis"]["max_offset_from_course"] = {
            "meters": round(miss, 4),
            "route_vertex": vertex,
        }
        if miss > row["w"][0]:
            audit["warnings"].append(
                f"Input vertex {vertex} is {miss:.2f} m from the course, "
                f"beyond its half width ({row['w'][0]} m). Check corner cuts."
            )
        if shift > row["w"][0]:
            audit["warnings"].append(
                f"Sample {index} is {shift:.2f} m from the input route, "
                f"more than the half width ({row['w'][0]} m). Check corner cuts or reduce round_m."
            )
    credit = cfg.get("attribution", "")
    if "network" in cfg or "osm_nodes" in props:
        credit += " © OpenStreetMap contributors https://www.openstreetmap.org/copyright (ODbL 1.0) https://opendatacommons.org/licenses/odbl/1-0/"
    if isinstance(context, dict):
        for key in ("attribution", "license", "license_url"):
            note = context.get(key)
            if (
                isinstance(note, str)
                and note
                and not all(part in credit for part in note.split(" · "))
            ):
                credit += " " + note
    credit = credit.strip()
    points, stops = checkpoint_data(row, coords, props, cfg, place)
    audit["checkpoints"] = stops
    for i, stop in enumerate(stops, 1):
        if stop["outside"]:
            audit["warnings"].append(
                f"Checkpoint {i} ({stop['name']}) lies outside the road, {stop['offset_m']:.2f} m from the centerline."
            )
    drawing = preview.map_svg(
        row,
        context=context,
        origin=coords[0][:2],
        place=place,
        attribution=credit,
        source=points,
        stops=stops,
    )
    profile = preview.profile_svg(row, attribution=credit)
    files = {
        "map.svg": drawing,
        "elevation.svg": profile,
        "road.obj": road.obj(vertices, faces),
        "report.html": preview.report_html(
            row, audit, drawing, profile, credit, stops=stops
        ),
        "map.html": preview.report_html(
            row, audit, drawing, profile, credit, stops=stops, map_only=True
        ),
        "ATTRIBUTION.txt": credit + "\n",
    }
    for name, data in (
        ("route.geojson", doc),
        ("course.json", row),
        ("validation.json", audit),
    ):
        files[name] = json.dumps(data, ensure_ascii=False, allow_nan=False) + "\n"
    if "dem" in cfg:
        files["elevated.geojson"] = json.dumps(feature, allow_nan=False) + "\n"
    output.mkdir(parents=True, exist_ok=False)
    for name, text in files.items():
        (output / name).write_bytes(text.encode("utf-8"))
    return audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        audit = build(args.config, args.output)
    except (ValueError, OSError, TypeError, OverflowError, RecursionError) as exc:
        parser.error(str(exc))
    print(args.output / "report.html")
    for message in audit["errors"] + audit["warnings"]:
        print(message)
    return int(bool(audit["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
