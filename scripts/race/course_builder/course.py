"""One course row for courses.json from one GeoJSON LineString. Standard library only, works offline.
In: a GeoJSON file (or - for stdin) with WGS84 [lon, lat] or [lon, lat, height in meters] positions.
Out: the row on stdout, or in the file named by -o. There is no publish step.

The row follows what unreal/Source/TayeletRacer/Race/Course.cpp reads, in meters:
x east, y south (north is negative), z up, w half width, o racing line offset (positive is right of travel)
and v target speed in m/s. All six arrays have one entry per sample. Samples are evenly spaced along the
3D center line and include both ends, because FCourse::Along assumes a pitch of Length / (N - 1).

The projection uses the meters per degree at the origin's latitude for the whole line. East-west distances
drift by about tan(latitude) * north offset / 6,370 km: 0.08 % at 5 km and 0.22 % at 14 km north of an origin at
45° N, so a point 14 km north and 14 km east lands about 31 m off. Keep --max-extent small where that matters.
Rows are refused when consecutive samples share x and y (an exact fold back or a vertical step), or merge once
Course.cpp reads them as 32-bit floats, because the engine cannot find a direction or side there."""

import argparse
import json
import math
import re
import struct
import sys
from pathlib import Path

# WGS84 ellipsoid.
A = 6378137.0
F = 1 / 298.257223563
E2 = F * (2 - F)

ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
FINISH_BEFORE_END = (
    26.0  # RaceMode puts the checkered line this far before the last sample.
)


class CourseError(ValueError):
    """Input or options that cannot make a valid course."""


def metres_per_degree(lat):
    """Meters per degree east and per degree north at a latitude, from the WGS84 radii of curvature."""
    p = math.radians(lat)
    d = 1 - E2 * math.sin(p) ** 2
    meridian = A * (1 - E2) / d**1.5
    prime = A / math.sqrt(d)
    return math.radians(1) * prime * math.cos(p), math.radians(1) * meridian


def _number(v, what):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise CourseError(f"{what} is not a number: {v!r}")
    try:
        v = float(v)
    except OverflowError:
        raise CourseError(f"{what} is too large")
    if not math.isfinite(v):
        raise CourseError(f"{what} is not finite: {v!r}")
    return v


def find_line(doc):
    """The single LineString in a geometry, Feature or FeatureCollection. Returns (coordinates, properties)."""
    if not isinstance(doc, dict):
        raise CourseError("GeoJSON root must be an object")
    kind = doc.get("type")
    if kind == "FeatureCollection":
        feats = doc.get("features")
        if not isinstance(feats, list):
            raise CourseError("FeatureCollection has no features list")
        lines = [
            f
            for f in feats
            if isinstance(f, dict)
            and isinstance(f.get("geometry"), dict)
            and f["geometry"].get("type") == "LineString"
        ]
        if len(lines) != 1:
            raise CourseError(
                f"FeatureCollection must hold exactly one LineString feature, found {len(lines)}"
            )
        return find_line(lines[0])
    if kind == "Feature":
        geom = doc.get("geometry")
        props = doc.get("properties")
        if props is not None and not isinstance(props, dict):
            raise CourseError("Feature properties must be an object or null")
        if not isinstance(geom, dict) or geom.get("type") != "LineString":
            raise CourseError("expected a LineString geometry")
        coords, _ = find_line(geom)
        return coords, props or {}
    if kind == "LineString":
        coords = doc.get("coordinates")
        if not isinstance(coords, list):
            raise CourseError("LineString coordinates must be a list")
        return coords, {}
    raise CourseError(
        f"expected a LineString, Feature or FeatureCollection, got {kind!r}"
    )


def read_positions(coords, *, keep_repeats=False):
    """Validate positions, keeping repeats only when source indices matter."""
    out = []
    for i, c in enumerate(coords):
        if not isinstance(c, list) or len(c) not in (2, 3):
            raise CourseError(f"position {i} must be [lon, lat] or [lon, lat, height]")
        lon = _number(c[0], f"position {i} longitude")
        lat = _number(c[1], f"position {i} latitude")
        h = _number(c[2], f"position {i} height") if len(c) == 3 else None
        if not -180 <= lon <= 180:
            raise CourseError(f"position {i} longitude {lon} is outside -180..180")
        if not -90 <= lat <= 90:
            raise CourseError(f"position {i} latitude {lat} is outside -90..90")
        if abs(lat) > 85:
            raise CourseError(
                f"position {i} latitude {lat} is too near a pole for a local flat projection"
            )
        if out and abs(lon - out[-1][0]) > 180:
            raise CourseError(
                f"segment ending at position {i} crosses the antimeridian"
            )
        if out and (lon, lat, h) == out[-1]:
            if keep_repeats:
                out.append(out[-1])
            continue
        if out and (lon, lat) == out[-1][:2]:
            raise CourseError(
                f"position {i} repeats the longitude and latitude of position {i - 1} with another height; "
                "a course cannot climb straight up"
            )
        out.append((lon, lat, h))
    with_h = sum(p[2] is not None for p in out)
    if 0 < with_h < len(out):
        raise CourseError("either every position has a height or none does")
    if len(out) < 2 or (keep_repeats and all(p == out[0] for p in out)):
        raise CourseError("LineString needs at least two distinct positions")
    return out


def project(positions, origin, height):
    """Local meters: x east, y south, z up. origin is the (lon, lat) that maps to x = y = 0."""
    lon0, lat0 = origin
    kx, ky = metres_per_degree(lat0)
    pts = []
    for lon, lat, h in positions:
        pts.append(((lon - lon0) * kx, (lat0 - lat) * ky, height if h is None else h))
    return pts


def sample(pts, spacing):
    """Even samples along the 3D polyline, both ends included. Returns (samples, length)."""
    segs = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    keep = [pts[0]] + [b for b, d in zip(pts[1:], segs) if d > 1e-9]
    segs = [d for d in segs if d > 1e-9]
    length = sum(segs)
    if length <= 0:
        raise CourseError("course has zero length")
    if length / spacing > 999_999:
        raise CourseError("more than one million samples; increase --spacing")
    n = max(2, math.ceil(length / spacing - 1e-9) + 1)
    out, i, start = [], 0, 0.0
    for k in range(n):
        s = length * k / (n - 1)
        while i < len(segs) - 1 and start + segs[i] < s:
            start += segs[i]
            i += 1
        t = min(max((s - start) / segs[i], 0.0), 1.0)
        a, b = keep[i], keep[i + 1]
        out.append(tuple(a[j] + (b[j] - a[j]) * t for j in range(3)))
    out[0], out[-1] = keep[0], keep[-1]
    return out, length


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return s or None


def build(
    doc,
    *,
    course_id=None,
    title=None,
    origin=None,
    place=(0.0, 0.0, 0.0),
    height=0.0,
    spacing=1.0,
    half_width=4.0,
    line=0.0,
    speed=20.0,
    min_length=FINISH_BEFORE_END * 2,
    max_extent=20000.0,
):
    """One courses.json row from a parsed GeoJSON document."""
    for name, v in (("spacing", spacing), ("half width", half_width), ("speed", speed)):
        if not math.isfinite(v) or v <= 0:
            raise CourseError(f"{name} must be a positive finite number, got {v}")
    for name, v in (
        ("line", line),
        ("height", height),
        ("min length", min_length),
        ("max extent", max_extent),
    ):
        if not math.isfinite(v):
            raise CourseError(f"{name} must be finite, got {v}")
    if len(place) != 3 or not all(
        isinstance(v, (int, float)) and math.isfinite(v) for v in place
    ):
        raise CourseError("place must be finite numbers x, y, z")
    if max(map(abs, place)) >= 2**24:
        raise CourseError(
            "place is too far from the origin for meter-scale 32-bit coordinates"
        )
    if course_id is not None and not isinstance(course_id, str):
        raise CourseError("course id must be text")
    if spacing < 0.05:
        raise CourseError("spacing must be at least 0.05 m")
    if round(speed, 2) <= 0:
        raise CourseError("speed rounds to zero")
    if round(half_width, 3) <= 0:
        raise CourseError("half width rounds to zero")
    if abs(line) >= half_width or abs(round(line, 3)) >= round(half_width, 3):
        raise CourseError(
            f"line offset {line} must stay inside the half width {half_width}"
        )
    if min_length < 0 or max_extent <= 0:
        raise CourseError("min length must be >= 0 and max extent > 0")

    coords, props = find_line(doc)
    positions = read_positions(coords)
    if origin is None:
        origin = positions[0][:2]
    else:
        origin = (
            _number(origin[0], "origin longitude"),
            _number(origin[1], "origin latitude"),
        )
        if not -180 <= origin[0] <= 180 or not -85 <= origin[1] <= 85:
            raise CourseError("origin must be lon in -180..180 and lat in -85..85")
        if any(abs(p[0] - origin[0]) > 180 for p in positions):
            raise CourseError("origin and line lie across the antimeridian")
    local = project(positions, origin, height)
    far = max(math.hypot(x, y) for x, y, _ in local)
    if far > max_extent:
        raise CourseError(
            f"line reaches {far:.0f} m from the origin, beyond --max-extent {max_extent:.0f} m; "
            "a flat local projection is only accurate near its origin"
        )
    pts = [(x + place[0], y + place[1], z + place[2]) for x, y, z in local]
    samples, length = sample(pts, spacing)
    if length < min_length:
        raise CourseError(
            f"course is {length:.2f} m long, shorter than --min-length {min_length:.2f} m"
        )

    course_id = (
        course_id or slug(props.get("id") or "") or slug(props.get("name") or "")
    )
    if not course_id or not ID_RE.fullmatch(course_id):
        raise CourseError(
            f"course id must match {ID_RE.pattern}, got {course_id!r}; pass --id"
        )
    title = (
        title
        if title is not None
        else (props.get("title") or props.get("name") or course_id)
    )
    if not isinstance(title, str) or not title.strip():
        raise CourseError("title must be a non-empty string")

    n = len(samples)
    r = lambda v, d: round(v, d) + 0.0  # + 0.0 turns -0.0 into 0.0
    row = {
        "id": course_id,
        "title": title.strip(),
        "x": [r(p[0], 3) for p in samples],
        "y": [r(p[1], 3) for p in samples],
        "z": [r(p[2], 4) for p in samples],
        "w": [r(half_width, 3)] * n,
        "o": [r(line, 3)] * n,
        "v": [r(speed, 2)] * n,
    }
    check_row(row)
    return row, length


def _f32(v):
    """v as the 32-bit float Course.cpp stores it in."""
    return struct.unpack("f", struct.pack("f", v))[0]


def check_row(row):
    """The contract Course.cpp relies on: aligned finite arrays, at least two samples, and consecutive
    samples that stay apart in plan after the engine reads them as 32-bit floats."""
    if not isinstance(row.get("id"), str) or not isinstance(row.get("title"), str):
        raise CourseError("row needs string id and title")
    keys = "xyzwov"
    n = len(row["x"])
    for k in keys:
        a = row.get(k)
        if not isinstance(a, list) or len(a) != n:
            raise CourseError(f"array {k} is missing or not aligned with x")
        if not all(
            isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
            for v in a
        ):
            raise CourseError(f"array {k} holds a non-finite value")
    if n < 2:
        raise CourseError("row needs at least two samples")
    if any(w <= 0 for w in row["w"]):
        raise CourseError("half widths must be positive")
    pts = list(zip(row["x"], row["y"], row["z"]))
    along = 0.0
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        if a[:2] == b[:2]:
            what = (
                "coincide; the line doubles back on itself there"
                if a[2] == b[2]
                else "share x and y; the line climbs straight up there"
            )
            raise CourseError(f"samples {i} and {i + 1}, {along:.2f} m along, {what}")
        if (_f32(a[0]), _f32(a[1])) == (_f32(b[0]), _f32(b[1])):
            raise CourseError(
                f"samples {i} and {i + 1} merge when Course.cpp reads them as 32-bit floats near "
                f"x {a[0]:.0f}, y {a[1]:.0f}; move the course nearer 0,0 or increase the spacing"
            )
        along += math.dist(a, b)


def _pair(text, what, count=2):
    try:
        vals = [float(t) for t in text.split(",")]
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"{what} must be {count} comma separated numbers"
        )
    if len(vals) != count or not all(math.isfinite(v) for v in vals):
        raise argparse.ArgumentTypeError(
            f"{what} must be {count} comma separated finite numbers"
        )
    return tuple(vals)


def _finite(text):
    try:
        v = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a number: {text}")
    if not math.isfinite(v):
        raise argparse.ArgumentTypeError(f"not finite: {text}")
    return v


def _reject_constant(name):
    raise CourseError(f"JSON constant {name} is not allowed")


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Turn a GeoJSON LineString (WGS84 lon,lat[,height]) into one courses.json row."
    )
    ap.add_argument("input", help="GeoJSON file, or - for stdin")
    ap.add_argument(
        "-o", "--output", help="create a new file instead of writing to stdout"
    )
    ap.add_argument(
        "--id", dest="course_id", help="course id; default from properties id or name"
    )
    ap.add_argument(
        "--title",
        help="display title; default from properties title or name, then the id",
    )
    ap.add_argument(
        "--origin",
        type=lambda t: _pair(t, "--origin"),
        help="lon,lat that maps to x=0 y=0; default the first position",
    )
    ap.add_argument(
        "--place",
        type=lambda t: _pair(t, "--place", 3),
        default=(0.0, 0.0, 0.0),
        help="x,y,z meters added after projection, to put the course in its own part of the world; default 0,0,0",
    )
    ap.add_argument(
        "--height",
        type=_finite,
        default=0.0,
        help="z for positions without a height; default 0",
    )
    ap.add_argument(
        "--spacing",
        type=_finite,
        default=1.0,
        help="largest distance between samples in meters; default 1",
    )
    ap.add_argument(
        "--half-width",
        type=_finite,
        default=4.0,
        help="lane half width w in meters; default 4",
    )
    ap.add_argument(
        "--line",
        type=_finite,
        default=0.0,
        help="racing line offset o in meters, + right; default 0",
    )
    ap.add_argument(
        "--speed", type=_finite, default=20.0, help="target speed v in m/s; default 20"
    )
    ap.add_argument(
        "--min-length",
        type=_finite,
        default=FINISH_BEFORE_END * 2,
        help=f"reject shorter courses; default {FINISH_BEFORE_END * 2:g} m (the finish is {FINISH_BEFORE_END:g} m before the end)",
    )
    ap.add_argument(
        "--max-extent",
        type=_finite,
        default=20000.0,
        help="reject lines farther than this from the origin; default 20000 m",
    )
    ap.add_argument(
        "--array",
        action="store_true",
        help="wrap the row in a list, like a whole courses.json",
    )
    a = ap.parse_args(argv)
    try:
        text = (
            sys.stdin.read()
            if a.input == "-"
            else Path(a.input).read_text(encoding="utf-8")
        )
    except (OSError, UnicodeError) as e:
        print(f"error: cannot read {a.input}: {e}", file=sys.stderr)
        return 2
    try:
        try:
            doc = json.loads(text, parse_constant=_reject_constant)
        except (ValueError, RecursionError) as e:
            raise CourseError(f"not valid JSON: {e}")
        row, length = build(
            doc,
            course_id=a.course_id,
            title=a.title,
            origin=a.origin,
            place=a.place,
            height=a.height,
            spacing=a.spacing,
            half_width=a.half_width,
            line=a.line,
            speed=a.speed,
            min_length=a.min_length,
            max_extent=a.max_extent,
        )
    except CourseError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    out = json.dumps([row] if a.array else row, allow_nan=False, ensure_ascii=False)
    try:
        if a.output:
            with open(a.output, "x", encoding="utf-8") as f:
                f.write(out + "\n")
        else:
            sys.stdout.write(out + "\n")
    except FileExistsError:
        print(
            f"error: {a.output} already exists. Choose a new output file.",
            file=sys.stderr,
        )
        return 2
    except (OSError, UnicodeError) as e:
        print(f"error: cannot write output: {e}", file=sys.stderr)
        return 2
    print(f"{row['id']}: {len(row['x'])} samples, {length:.2f} m", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
