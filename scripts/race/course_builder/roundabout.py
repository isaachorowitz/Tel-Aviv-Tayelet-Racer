"""Compare both sides of the Perillo roundabout on a closed race course."""

import argparse
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import build
import course
import road
import routing

HERE = Path(__file__).resolve().parent / "examples/galicia"


def alternate(feature, network, spec):
    """Use the opposite side of the island and its own exit on a closed course."""
    ways = {w["id"]: w for w in network["ways"]}
    way = ways[spec["way"]]
    link = ways[spec["left_link"]]
    right = ways[spec["right_link"]]
    props = feature["properties"]
    nodes = props["osm_nodes"]
    ring = way["nodes"][:-1]
    if (
        way["tags"].get("junction") != "roundabout"
        or not ring
        or way["nodes"][-1] != ring[0]
        or len(set(ring)) != len(ring)
    ):
        raise ValueError("expected a simple roundabout")
    entry = spec["entry"]
    join = spec["after"]
    i, j = nodes.index(entry), nodes.index(join)
    a, b = ring.index(entry), ring.index(link["nodes"][-1])
    c = ring.index(right["nodes"][0])
    if not (
        b < a
        and c < b
        and i < j
        and link["nodes"][0] == join
        and nodes[i : j + 1] == ring[a:] + ring[:c] + right["nodes"]
    ):
        raise ValueError("unexpected Perillo approaches")
    trim = spec["trim"]
    if type(trim) != int or not 0 <= trim < a - b:
        raise ValueError("invalid arc trim")
    other = ring[b + 1 : a + 1 - trim][::-1] + link["nodes"][::-1]
    if set(other).intersection(nodes[:i] + nodes[j + 1 :]):
        raise ValueError("the opposite arc intersects another leg")
    positions = {n: p for w in (way, link) for n, p in zip(w["nodes"], w["coords"])}
    marks = []
    for stop in props["checkpoints"]:
        k = stop["vertex"]
        if i <= k < j:
            raise ValueError("cannot remove a checkpoint")
        marks.append(dict(stop, vertex=k if k <= i else k + len(other) - (j - i + 1)))
    line = feature["geometry"]["coordinates"]
    coords = line[:i] + [positions[n] for n in other] + line[j + 1 :]
    length = sum(routing.haversine(p, q) for p, q in zip(coords, coords[1:]))
    return {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": coords},
        "properties": dict(
            props,
            osm_nodes=nodes[:i] + other + nodes[j + 1 :],
            checkpoints=marks,
            length_m=round(length, 1),
            osm_ways=[link["id"] if w == right["id"] else w for w in props["osm_ways"]],
            closed_course_reverse_ways=[way["id"], link["id"]],
        ),
    }


def inputs():
    cfg = build.read(HERE / "config.json")
    spec = build.read(HERE / "roundabout.json")
    network = build.read(HERE / cfg["network"])
    original = routing.route(network, build.read(HERE / cfg["checkpoints"]))
    return (
        cfg,
        spec,
        network,
        original,
        alternate(original, network, spec),
    )


def measure(folder, feature, spec, project):
    row = build.read(folder / "course.json")
    audit = build.read(folder / "validation.json")
    nodes = feature["properties"]["osm_nodes"]
    line = feature["geometry"]["coordinates"]
    i, j = [nodes.index(spec[key]) for key in ("before", "after")]
    arc = line[i : j + 1]
    xy = list(zip(row["x"], row["y"]))
    start, end = [
        min(range(len(xy)), key=lambda k: math.dist(xy[k], project(p)))
        for p in (arc[0], arc[-1])
    ]
    # Include transitions where the kerb can pinch.
    part = {key: row[key][start - 10 : end + 11] for key in "xyzwov"}
    local = road.inspect_road(part, *road.mesh(part))
    return xy[start - 35 : end + 36], {
        "section_m": round(
            sum(routing.haversine(a, b) for a, b in zip(arc, arc[1:])), 2
        ),
        "course_m": audit["axis"]["length"],
        "radius_m": local["axis"]["tightest_bend"]["radius"],
        "grade_percent": local["axis"]["max_grade"]["grade"],
        "local_errors": local["errors"],
        "local_warnings": local["warnings"],
        "course_errors": audit["errors"],
        "course_warnings": audit["warnings"],
    }


def compare(output):
    cfg, spec, network, original, alt = inputs()
    output.mkdir(parents=True, exist_ok=False)
    build.build(HERE / "config.json", output / "original")
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        cfg.pop("network")
        cfg.pop("checkpoints")
        for key in ("context", "dem"):
            cfg[key] = str(HERE / cfg[key])
        cfg.update(
            id="pasaxe-left",
            title="Perillo left · closed course only",
            geojson="left.geojson",
            bridges_sha256=spec["bridges_sha256"],
        )
        (root / "left.geojson").write_text(json.dumps(alt), encoding="utf-8")
        (root / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
        build.build(root / "config.json", output / "alternative")
    x, y = original["geometry"]["coordinates"][0]
    kx, ky = course.metres_per_degree(y)

    def project(p):
        return (p[0] - x) * kx, (y - p[1]) * ky

    paths, stats = {}, {}
    for name, feature in [("original", original), ("alternative", alt)]:
        paths[name], stats[name] = measure(output / name, feature, spec, project)
    (output / "comparison.json").write_text(
        json.dumps(stats, indent=2) + "\n", encoding="utf-8"
    )
    return network, project, paths, stats


def drawing(network, project, paths, stats):
    ring = next(w for w in network["ways"] if w["id"] == 172997020)
    xs, ys = zip(*(project(p) for p in ring["coords"]))
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2

    def points(line):
        return " ".join(
            f"{400 + 5 * (x - cx):.1f},{378 + 5 * (y - cy):.1f}" for x, y in line
        )

    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 660" font-family="sans-serif" fill="#eaf3fb">',
        "<title>Perillo roundabout · north up · travel from bottom to top</title>",
        '<rect width="800" height="660" fill="#101c27"/>',
        '<text x="26" y="39" font-size="24" font-weight="bold">Perillo · Che Guevara roundabout</text>',
        '<text x="26" y="67" font-size="16">From A Pasaxe ↑ toward Bastiagueiro · closed course only</text>',
        '<svg y="89" width="800" height="425" viewBox="0 89 800 425" overflow="hidden">',
        '<rect y="89" width="800" height="425" fill="#20303c"/>',
    ]
    for w in network["ways"]:
        line = [project(p) for p in w["coords"]]
        if any(math.dist(p, (cx, cy)) < 80 for p in line):
            svg.append(
                f'<polyline points="{points(line)}" fill="none" stroke="#435360" stroke-width="27" stroke-linejoin="round" stroke-linecap="round"/>'
            )
    svg.append(
        '<circle cx="400" cy="378" r="37" fill="#26473f"/><text x="400" y="385" text-anchor="middle" font-size="20">Che</text>'
    )
    colors = {"original": "#5de7c3", "alternative": "#ffbf63"}
    for key, line in paths.items():
        dash = ' stroke-dasharray="12 7"' if key == "alternative" else ""
        svg.append(
            f'<polyline class="{key}" points="{points(line)}" fill="none" stroke="{colors[key]}" stroke-width="6" stroke-linejoin="round"{dash}/>'
        )
    svg.append(
        '</svg><text x="752" y="125" font-size="17">↑ N</text><path d="M685 481v6h50v-6" fill="none" stroke="white" stroke-width="2"/><text x="710" y="474" text-anchor="middle">10 m</text>'
    )
    for key, x, label in [
        ("alternative", 26, "Left · Alternative"),
        ("original", 424, "Right · Original"),
    ]:
        d = stats[key]
        svg.append(
            f'<g class="{key}"><text x="{x}" y="547" fill="{colors[key]}" font-weight="bold" font-size="20">{label}</text>'
            f'<text x="{x}" y="576" font-size="16">Min radius {d["radius_m"]:.2f} m · grade {d["grade_percent"]:+.1f}%</text>'
            f'<text x="{x}" y="600" font-size="16">Full course {d["course_m"]:,.2f} m</text></g>'
        )
    svg.append(
        '<text x="26" y="637" font-size="14">© OpenStreetMap contributors · ODbL 1.0 · openstreetmap.org/copyright · MDT05 © IGN · CC BY 4.0</text></svg>'
    )
    return "\n".join(svg) + "\n"


def render(output):
    network, project, paths, stats = compare(output)
    svg = drawing(network, project, paths, stats)
    (output / "map.svg").write_bytes(svg.encode())
    html = (
        """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Perillo · Compare layouts</title>
<style>
body{background:#101c27;color:#eaf3fb;font:16px/1.5 system-ui;max-width:800px;margin:2em auto;padding:0 12px}
a{color:#5de7c3}label{padding:7px;cursor:pointer}input{accent-color:#5de7c3}
#original:checked ~ svg .alternative,#alternative:checked ~ svg .original{display:none}
svg{display:block;width:100%}
</style>
<input name="layout" type="radio" id="original"><label for="original">Original</label>
<input name="layout" type="radio" id="alternative"><label for="alternative">Alternative</label>
<input name="layout" type="radio" id="compare" checked><label for="compare">Compare</label>
"""
        + svg
        + """
<p>The dashed line reverses traffic flow and cuts across the approaches for racing.
Gray strokes show schematic roads, not pavement boundaries. Radius and steepest grade are local.
Review both meshes before use.</p>
<a href="original/report.html">Original report</a> ·
<a href="alternative/report.html">Alternative report</a> ·
<a href="comparison.json">Measurements and mesh checks</a> ·
<a href="original/ATTRIBUTION.txt">Credits</a></html>
"""
    )
    (output / "map.html").write_bytes(html.encode())
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    results = render(args.output)
    print(args.output / "map.html")
    for name, data in results.items():
        for issue in data["course_errors"] + data["course_warnings"]:
            print(name, issue)
    if any(d["course_errors"] for d in results.values()):
        raise SystemExit(1)
