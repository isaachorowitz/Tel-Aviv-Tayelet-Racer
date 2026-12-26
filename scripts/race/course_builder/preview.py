"""Static previews of one course row: a map SVG, an elevation profile SVG and a self-contained HTML report.
Standard library only, works offline. Checkpoint reports embed an offline navigation script.

The row is the courses.json contract of course.py: x east, y south, z up, w half width, o racing line
offset and v speed, in meters and m/s. The map is north up. An optional context (see preview.md) draws
land, water, sand, roads, markers and labels from WGS84 data, placed with the same origin and place
that course.build used, so it lines up with the row."""

import base64
import hashlib
import html
import json
import math
import re
import textwrap
from pathlib import Path

from course import FINISH_BEFORE_END, check_row, metres_per_degree

WIDTH = 1000
HEAD = 56
FOOT = 50
PAD = 60
FONT = "Helvetica, Arial, sans-serif"
INK = "#102637"
BAR = "#0b1c2a"
LAND = "#20303c"
WATER = "#163c54"
ROUTE = "#5de7c3"
MARK = "#ffb951"
AREAS = {"land": LAND, "water": WATER, "green": "#26443a", "sand": "#706345"}
ROADS = {"major": (3.0, "#526372"), "minor": (1.3, "#526372"), "path": (0.8, "#3e4f5c")}


class PreviewError(ValueError):
    """A row, context, audit or SVG that cannot make a preview."""


UNSAFE = re.compile(
    r"<script|<foreignobject|<iframe|<object|<embed|<img|<meta|<base|<link|<form|<style|<set\b|<animate"
    r"|javascript:|@import|\son[a-z]+\s*=|\sstyle\s*=|\s(?:src|action|formaction)\s*="
    r"|href\s*=(?!\s*[\"']?#)|url\((?!\s*[\"']?#)",
    re.IGNORECASE,
)
# Characters XML 1.0 forbids. One of them in a title or name makes a standalone .svg fail to open.
NOT_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def _esc(text):
    return html.escape(NOT_XML.sub("\ufffd", str(text)), quote=True)


def _finite(v):
    """True for an int or float (not bool) that is finite, including ints too large for a float."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    try:
        return math.isfinite(v)
    except OverflowError:
        return False


def _num(v):
    """Compact SVG number."""
    s = f"{v:.1f}".rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


def _nice(target):
    """The largest 1, 2 or 5 times a power of ten that is at most target (target > 0)."""
    p = 10 ** math.floor(math.log10(target))
    return max(m * p for m in (1, 2, 5) if m * p <= target)


def _fit(text, room, size, em):
    """text cut with an ellipsis so that it stays about room pixels wide at a font size; em is the
    assumed average glyph width in ems, on the wide side so that the estimate errs towards cutting."""
    most = max(1, int(room / (size * em)))
    return text if len(text) <= most else text[: most - 1] + "…"


def _lines(text, most):
    """text in lines of at most most characters, broken at spaces where possible. Never drops text;
    empty text gives no lines."""
    if not text:
        return []
    return [text] if len(text) <= most else textwrap.wrap(text, most)


def _metres(v):
    return f"{v / 1000:g} km" if v >= 1000 else f"{v:g} m"


def stats(row):
    """Summary numbers of a row, used by every view. Raises ValueError for a broken row."""
    if not isinstance(row, dict):
        raise PreviewError("row must be a dict")
    try:
        check_row(row)
    except (KeyError, TypeError, OverflowError) as exc:
        raise PreviewError(
            f"row breaks the course.check_row contract: {exc!r}"
        ) from exc
    pts = list(zip(row["x"], row["y"], row["z"]))
    along = [0.0]
    for a, b in zip(pts, pts[1:]):
        along.append(along[-1] + math.dist(a, b))
    z = row["z"]
    climb = sum(max(0.0, b - a) for a, b in zip(z, z[1:]))
    descent = sum(max(0.0, a - b) for a, b in zip(z, z[1:]))
    flat = [0.0]
    for a, b in zip(pts, pts[1:]):
        flat.append(flat[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    up = down = 0.0
    j = 0
    for i in range(len(pts)):  # steepest grade over at least 10 m of plan distance
        j = max(j, i)
        while j < len(pts) - 1 and flat[j] - flat[i] < 10.0:
            j += 1
        run = flat[j] - flat[i]
        if run >= 10.0:
            g = (z[j] - z[i]) / run
            up, down = max(up, g), min(down, g)
    spans = (
        max(row["x"]) - min(row["x"]),
        max(row["y"]) - min(row["y"]),
        max(z) - min(z),
    )
    if not all(math.isfinite(v) for v in (along[-1], *spans)):
        raise PreviewError("row coordinates are too large to measure or draw")
    return {
        "samples": len(pts),
        "length": along[-1],
        "along": along,
        "z_min": min(z),
        "z_max": max(z),
        "climb": climb,
        "descent": descent,
        "steepest_up": up,
        "steepest_down": down,
        "w": (min(row["w"]), max(row["w"])),
        "o": (min(row["o"]), max(row["o"])),
        "v": (min(row["v"]), max(row["v"])),
        "x": (min(row["x"]), max(row["x"])),
        "y": (min(row["y"]), max(row["y"])),
    }


def _thin(points, tol):
    """Drop points closer than tol to the last kept one; both ends stay."""
    out = [points[0]]
    for p in points[1:-1]:
        if math.dist(p, out[-1]) >= tol:
            out.append(p)
    out.append(points[-1])
    return out


def _poly(points):
    return " ".join(f"{_num(x)},{_num(y)}" for x, y in points)


def _lonlat(c, what):
    if not isinstance(c, (list, tuple)) or len(c) not in (2, 3):
        raise PreviewError(f"{what} must be [lon, lat] or [lon, lat, height]")
    for v in c[:2]:
        if not _finite(v):
            raise PreviewError(
                f"{what} holds a non-finite or non-number value: {repr(v)[:40]}"
            )
    lon, lat = float(c[0]), float(c[1])
    if not -180 <= lon <= 180 or not -90 <= lat <= 90:
        raise PreviewError(
            f"{what} {lon},{lat} is outside WGS84 lon -180..180, lat -90..90"
        )
    return lon, lat


def _parts(geom, what):
    """(kind, list of rings or lines or points) of a GeoJSON geometry, as lists of (lon, lat)."""
    if not isinstance(geom, dict):
        raise PreviewError(f"{what} has no geometry object")
    t, c = geom.get("type"), geom.get("coordinates")
    nest = {"Point": 0, "MultiPoint": 1, "LineString": 1, "MultiLineString": 2}
    nest.update({"Polygon": 2, "MultiPolygon": 3})
    if t not in nest:
        raise PreviewError(f"{what} geometry type {t!r} is not supported")

    def walk(v, depth, path):
        if depth == 0:
            return _lonlat(v, f"{what} position{path}")
        if not isinstance(v, list):
            raise PreviewError(f"{what} coordinates{path} must be a list")
        return [walk(u, depth - 1, f"{path}[{i}]") for i, u in enumerate(v)]

    c = walk(c, nest[t], "")
    if t in ("Point", "MultiPoint"):
        return "point", [c] if t == "Point" else c
    if t == "LineString":
        return "line", [c]
    if t == "MultiLineString":
        return "line", c
    if t == "Polygon":
        return "area", c
    return "area", [ring for polygon in c for ring in polygon]


def _project(origin, place):
    if origin is None:
        raise PreviewError(
            "a context needs origin, the (lon, lat) that course.build mapped to x = y = 0"
        )
    lon0, lat0 = _lonlat(origin, "origin")
    if abs(lat0) > 85:
        raise PreviewError(
            "origin latitude is too near a pole for a local flat projection"
        )
    if not isinstance(place, (list, tuple)) or len(place) < 2:
        raise PreviewError("place must be (x, y, z) meters")
    px, py = place[0], place[1]
    if not all(_finite(v) for v in (px, py)):
        raise PreviewError("place must be (x, y, z) finite numbers in meters")
    kx, ky = metres_per_degree(lat0)
    return lambda lon, lat: ((lon - lon0) * kx + px, (lat0 - lat) * ky + py)


def _context(context, to_local, to_px, tol):
    """SVG elements for the areas, lines, markers and labels of a context FeatureCollection."""
    if not isinstance(context, dict) or context.get("type") != "FeatureCollection":
        raise PreviewError("context must be a GeoJSON FeatureCollection")
    feats = context.get("features")
    if not isinstance(feats, list):
        raise PreviewError("context has no features list")
    layers = {"area": [], "line": [], "point": []}
    for i, f in enumerate(feats):
        what = f"context feature {i}"
        if not isinstance(f, dict) or not isinstance(f.get("properties"), dict):
            raise PreviewError(f"{what} must be a Feature with a properties object")
        props = f["properties"]
        kind = props.get("kind")
        shape, parts = _parts(f.get("geometry"), what)
        allowed = {"area": AREAS, "line": {"road"}, "point": {"marker", "label"}}[shape]
        if not isinstance(kind, str) or kind not in allowed:
            raise PreviewError(
                f"{what}: kind {kind!r} does not fit a {shape}; use one of {sorted(allowed)}"
            )
        px = lambda p: to_px(*to_local(*p))
        if shape == "area":
            d = " ".join(
                "M" + _poly(_thin([px(p) for p in ring], tol)) + "Z"
                for ring in parts
                if len(ring) >= 3
            )
            if d:
                layers["area"].append(
                    (
                        list(AREAS).index(kind),
                        f'<path fill="{AREAS[kind]}" fill-rule="evenodd" d="{d}"/>',
                    )
                )
        elif shape == "line":
            cls = props.get("class", "minor")
            if not isinstance(cls, str) or cls not in ROADS:
                raise PreviewError(
                    f"{what}: road class {cls!r} is not one of {sorted(ROADS)}"
                )
            width, color = ROADS[cls]
            for line in parts:
                if len(line) >= 2:
                    pts = _poly(_thin([px(p) for p in line], tol))
                    layers["line"].append(
                        f'<polyline fill="none" stroke="{color}" stroke-width="{width}" '
                        f'stroke-linejoin="round" stroke-linecap="round" points="{pts}"/>'
                    )
        else:
            name = props.get("name")
            if not isinstance(name, str) or not name.strip():
                raise PreviewError(f"{what}: a {kind} needs a non-empty name")
            for p in parts:
                layers["point"].append(_point(kind, name.strip(), px(p), props, what))
    areas = [
        svg for _, svg in sorted(layers["area"], key=lambda a: a[0])
    ]  # land, water, green, sand
    return areas, layers["line"], layers["point"]


def _offset(props, key, default, what):
    v = props.get(key, default)
    if not _finite(v):
        raise PreviewError(f"{what}: {key} must be a finite number")
    return float(v)


def _point(kind, name, xy, props, what):
    x, y = xy
    if kind == "label":
        angle = _offset(props, "angle", 0, what)
        return (
            f'<text x="{_num(x)}" y="{_num(y)}" font-size="18" fill="#9ad0e2" text-anchor="middle" '
            f'font-style="italic" transform="rotate({_num(angle)} {_num(x)} {_num(y)})">{_esc(name)}</text>'
        )
    dx, dy = _offset(props, "dx", 16, what), _offset(props, "dy", -14, what)
    tx, ty = x + dx, y + dy
    anchor, lead = ("end", tx - 5) if dx < 0 else ("start", tx + 5)
    return (
        f'<path d="M{_num(x)},{_num(y)} L{_num(lead)},{_num(ty - 8)}" stroke="white" stroke-width="1.5"/>'
        f'<circle cx="{_num(x)}" cy="{_num(y)}" r="7" stroke="#122637" stroke-width="3" fill="{MARK}"/>'
        f'<text x="{_num(tx)}" y="{_num(ty)}" text-anchor="{anchor}" fill="white" font-size="21" '
        f'font-weight="bold" stroke="#142837" stroke-width="6" paint-order="stroke">{_esc(name)}</text>'
    )


def _at(points, along, s):
    """Position and unit direction at distance s along the sampled line."""
    k = max(
        0,
        min(
            len(points) - 2,
            next((i for i, a in enumerate(along) if a > s), len(along)) - 1,
        ),
    )
    (x0, y0), (x1, y1) = points[k], points[k + 1]
    seg = along[k + 1] - along[k]
    t = 0.0 if seg <= 0 else min(1.0, max(0.0, (s - along[k]) / seg))
    d = math.hypot(x1 - x0, y1 - y0) or 1.0
    return (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t), ((x1 - x0) / d, (y1 - y0) / d)


def map_svg(
    row,
    *,
    context=None,
    origin=None,
    place=(0, 0, 0),
    attribution=None,
    source=None,
    stops=None,
):
    """A north-up map of the row as an SVG string, with an optional context drawn under it.
    origin is the WGS84 (lon, lat) and place the (x, y, z) shift that course.build used; both only
    matter for placing the context. attribution, when given, replaces the footer text that the context
    would give. Raises ValueError for a broken row or context."""
    st = stats(row)
    if attribution is not None and not isinstance(attribution, str):
        raise PreviewError("attribution must be a string")
    (x0, x1), (y0, y1) = st["x"], st["y"]
    original = [(x + place[0], y + place[1]) for x, y in source or []]
    if original:
        xs, ys = zip(*original)
        x0, x1 = min(x0, min(xs)), max(x1, max(xs))
        y0, y1 = min(y0, min(ys)), max(y1, max(ys))
    dx, dy = max(x1 - x0, 1.0), max(y1 - y0, 1.0)
    h = int(min(1000, max(360, (WIDTH - 2 * PAD) * dy / dx + 2 * PAD)))
    scale = min((WIDTH - 2 * PAD) / dx, (h - 2 * PAD) / dy)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2

    def to_px(x, y):
        return WIDTH / 2 + (x - cx) * scale, HEAD + h / 2 + (y - cy) * scale

    out = [
        f"<title>{_esc(row['title'])}: map</title>",
        f'<defs><clipPath id="course-map-clip"><rect y="{HEAD}" width="{WIDTH}" height="{h}"/></clipPath></defs>',
    ]
    if original:
        out.append(
            f'<g clip-path="url(#course-map-clip)"><g id="world" data-middle="{HEAD + h / 2}">'
        )
    unit = _nice(200 / scale)
    credit = "Local meters · north up · x east, y south"
    if context is None:
        out.append(
            f'<rect y="{HEAD}" width="{WIDTH}" height="{h}" fill="{LAND}"/><g stroke="#2a3d4b" stroke-width="1">'
        )
        gx = math.ceil((cx - WIDTH / 2 / scale) / unit) * unit
        while to_px(gx, 0)[0] <= WIDTH:
            px = _num(to_px(gx, 0)[0])
            out.append(f'<path d="M{px},{HEAD}V{HEAD + h}"/>')
            gx += unit
        gy = math.ceil((cy - h / 2 / scale) / unit) * unit
        while to_px(0, gy)[1] <= HEAD + h:
            py = _num(to_px(0, gy)[1])
            out.append(f'<path d="M0,{py}H{WIDTH}"/>')
            gy += unit
        out.append("</g>")
        points_layer = []
    else:
        if not isinstance(context, dict):
            raise PreviewError("context must be a GeoJSON FeatureCollection")
        to_local = _project(origin, place)
        bg = context.get("background", "land")
        if bg not in ("land", "water"):
            raise PreviewError("context background must be 'land' or 'water'")
        areas, lines, points_layer = _context(context, to_local, to_px, 0.75)
        fill = WATER if bg == "water" else LAND
        out.append(
            f'<g clip-path="url(#course-map-clip)"><rect y="{HEAD}" width="{WIDTH}" height="{h}" fill="{fill}"/>'
        )
        out += areas + lines
        out.append("</g>")
        text = [context.get(k) for k in ("attribution", "license")]
        text = [t.strip() for t in text if isinstance(t, str) and t.strip()]
        if text:
            credit = " · ".join(text)
    if attribution is None or not attribution.strip():
        attribution = credit
    # Credits are wrapped, never cut: a map that leaves the license out can't be shared. 76 characters
    # at 16 px keep the first line clear of the scale bar.
    credits = _lines(" ".join(attribution.split()), 76) or [""]
    foot = FOOT + 20 * (len(credits) - 1)
    total = HEAD + h + foot
    out.insert(
        0,
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{total}" '
        f'viewBox="0 0 {WIDTH} {total}" role="img" font-family="{FONT}">',
    )

    pts = [to_px(x, y) for x, y in zip(row["x"], row["y"])]
    line = _poly(pts if original else _thin(pts, 0.75))
    if original:
        out.append('<g id="course-line">')
    w = 2 * sum(row["w"]) / len(row["w"]) * scale
    inner = max(6.0, w)
    out.append(
        '<g clip-path="url(#course-map-clip)" fill="none" stroke-linejoin="round" stroke-linecap="round">'
    )
    out.append(
        f'<polyline stroke="{INK}" stroke-width="{_num(inner + 6)}" points="{line}"/>'
    )
    out.append(
        f'<polyline stroke="{ROUTE}" stroke-width="{_num(inner)}" points="{line}"/>'
    )

    out.append('<g id="direction">')
    flat = [0.0]
    for a, b in zip(pts, pts[1:]):
        flat.append(flat[-1] + math.dist(a, b))
    gap = max(90.0, flat[-1] / 12)
    s = gap / 2
    arrow = max(4.5, inner * 0.45)
    while s < flat[-1] - gap / 2:
        (ax, ay), (ux, uy) = _at(pts, flat, s)
        deg = math.degrees(math.atan2(uy, ux))
        out.append(
            f'<path d="M{_num(-arrow)},{_num(-arrow)}L{_num(arrow * 0.6)},0L{_num(-arrow)},{_num(arrow)}" '
            f'stroke="{INK}" stroke-width="2.5" transform="translate({_num(ax)} {_num(ay)}) rotate({_num(deg)})"/>'
        )
        s += gap
    finish = max(0.0, st["length"] - FINISH_BEFORE_END)
    (fx, fy), (ux, uy) = _at(pts, st["along"], finish)
    half = inner / 2 + 5
    fd = f"M{_num(fx - uy * half)},{_num(fy + ux * half)}L{_num(fx + uy * half)},{_num(fy - ux * half)}"
    out.append(
        f'<path d="{fd}" stroke="white" stroke-width="6" stroke-linecap="butt"/>'
    )
    out.append(
        f'<path d="{fd}" stroke="#111" stroke-width="6" stroke-dasharray="3 3" stroke-linecap="butt"/>'
    )
    sx, sy = pts[0]
    out.append(
        f'<circle cx="{_num(sx)}" cy="{_num(sy)}" r="6" fill="white" stroke="{INK}" stroke-width="3"/>'
    )
    out.append("</g></g>")
    if original:
        raw = _poly([to_px(*p) for p in original])
        out.append(
            f'</g><polyline id="source-line" fill="none" stroke="#ffd28a" stroke-width="2" stroke-dasharray="6 5" vector-effect="non-scaling-stroke" display="none" points="{raw}"/>'
        )
    if points_layer:
        out.append(
            '<g id="landmarks" clip-path="url(#course-map-clip)">'
            + "".join(points_layer)
            + "</g>"
        )

    if original:
        for i, stop in enumerate(stops, 1):
            x, y = to_px(*original[stop["vertex"]])
            color = (
                "#ff806f"
                if stop["outside"]
                else {"Start": "#5de7c3", "Via": "#ffd28a", "End": "#c7b1ff"}[
                    stop["role"]
                ]
            )
            out.append(
                f'<g data-stop="{i}" data-x="{x:.4f}" data-y="{y:.4f}" transform="translate({x:.4f} {y:.4f})"><g>'
                f'<title>{i}. {_esc(stop["name"]).replace("=", "&#61;")}</title><path class="pin" display="none" d="M0,0V-22" stroke="{color}" stroke-width="2"/><circle class="pin" display="none" r="3" fill="{color}"/><g class="badge"><circle r="13" fill="{color}" stroke="{INK}" stroke-width="2"/>'
                f'<text fill="{INK}" font-size="14" font-weight="bold" text-anchor="middle" y="5">{i}</text></g></g></g>'
            )
        out.append("</g></g>")
    nx, ny = WIDTH - 34, HEAD + 22
    out.append(
        f'<g fill="white" stroke="{INK}" stroke-width="1"><path d="M{nx},{ny}l-7,18l7,-5l7,5z"/>'
        f'<text x="{nx}" y="{ny + 32}" font-size="13" text-anchor="middle" stroke="none">N</text></g>'
    )
    info = f"{st['length']:,.2f} m · {st['samples']:,} samples"
    if st["z_max"] > st["z_min"]:
        info += f" · {st['z_min']:,.1f} to {st['z_max']:,.1f} m up"
    # The title gets what the numbers on the right leave, so the two never overlap.
    room = WIDTH - 24 - 28 - 24 - len(info) * 18 * 0.5
    title = row["title"] if len(row["title"]) <= 52 else row["title"][:51] + "…"
    title = _fit(title, room, 23, 0.6)
    bar = unit * scale
    fy = HEAD + h
    out += [
        f'<rect width="{WIDTH}" height="{HEAD}" fill="{BAR}"/>',
        f'<text x="24" y="36" font-size="23" font-weight="bold" fill="white">{_esc(title)}</text>',
        f'<text x="{WIDTH - 28}" y="35" text-anchor="end" font-size="18" fill="{ROUTE}">{_esc(info)}</text>',
        f'<rect y="{fy}" width="{WIDTH}" height="{foot}" fill="{BAR}"/>',
        *(
            f'<text x="22" y="{fy + 31 + 20 * i}" font-size="16" fill="#cfdae2">{_esc(t)}</text>'
            for i, t in enumerate(credits)
        ),
        (
            f'<g id="scale"><text x="{_num(WIDTH - 50 - bar)}" y="{fy + 31}" font-size="16" fill="white" text-anchor="end">'
            f"{_metres(unit)}</text>"
        ),
        f'<path d="M{_num(WIDTH - 40 - bar)} {fy + 16}v10h{_num(bar)}v-10" fill="none" stroke="white" stroke-width="3"/></g>',
        "</svg>",
    ]
    return "\n".join(out)


def profile_svg(row, *, attribution=None):
    """Elevation against distance along the course, as an SVG string. attribution, when given, is
    printed under the chart, for heights that come from a licensed elevation model. Raises
    ValueError for a broken row."""
    st = stats(row)
    if attribution is not None and not isinstance(attribution, str):
        raise PreviewError("attribution must be a string")
    credits = _lines(" ".join((attribution or "").split()), 120)
    width, height, left, right, top, bottom = WIDTH, 300, 70, 28, 74, 46
    pw, ph = width - left - right, height - top - bottom
    height += 18 * len(credits) + 6 * bool(
        credits
    )  # credits go under the distance labels
    length = max(st["length"], 1e-9)
    lo, hi = st["z_min"], st["z_max"]
    if hi - lo < 10:
        mid = (hi + lo) / 2
        lo, hi = mid - 5, mid + 5
    ystep = _nice((hi - lo) / 3)
    lo, hi = math.floor(lo / ystep) * ystep, math.ceil(hi / ystep) * ystep
    xstep = _nice(length / 5)

    def px(s, z):
        return left + s / length * pw, top + (hi - z) / (hi - lo) * ph

    cols = {}
    for i, (s, z) in enumerate(zip(st["along"], row["z"])):
        cols.setdefault(int(s / length * pw), []).append((i, s, z))
    pts = []
    for col in (
        cols.values()
    ):  # keep the first, lowest, highest and last sample of each pixel column
        keep = {
            col[0],
            col[-1],
            min(col, key=lambda c: c[2]),
            max(col, key=lambda c: c[2]),
        }
        pts += [px(s, z) for _, s, z in sorted(keep)]
    line = _poly(pts)
    base = top + ph
    up, down = st["steepest_up"] * 100, st["steepest_down"] * 100
    info = f"climb {st['climb']:,.1f} m · descent {st['descent']:,.1f} m · steepest {up:+.1f}% / {down:+.1f}% over 10 m"
    out = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" font-family="{FONT}">'
        ),
        f"<title>{_esc(row['title'])}: elevation profile</title>",
        f'<rect width="{width}" height="{height}" fill="{LAND}"/>',
        f'<rect width="{width}" height="48" fill="{BAR}"/>',
        '<text x="24" y="31" font-size="20" font-weight="bold" fill="white">Elevation</text>',
        f'<text x="{width - 28}" y="31" text-anchor="end" font-size="16" fill="{ROUTE}">{_esc(info)}</text>',
        '<g font-size="13" fill="#cfdae2">',
    ]
    z = lo
    while z <= hi + 1e-9:
        y = px(0, z)[1]
        out.append(f'<path d="M{left},{_num(y)}H{left + pw}" stroke="#34495a"/>')
        out.append(
            f'<text x="{left - 8}" y="{_num(y + 4)}" text-anchor="end">{z:g} m</text>'
        )
        z += ystep
    s = 0.0
    while s <= length + 1e-9:
        x = px(s, lo)[0]
        out.append(f'<path d="M{_num(x)},{base}v5" stroke="#cfdae2"/>')
        out.append(
            f'<text x="{_num(x)}" y="{base + 22}" text-anchor="middle">{_metres(round(s, 6))}</text>'
        )
        s += xstep
    out.append("</g>")
    out.append(
        f'<path d="M{left},{base}L{line}L{left + pw},{base}Z" fill="{ROUTE}" fill-opacity="0.18"/>'
    )
    out.append(
        f'<polyline fill="none" stroke="{ROUTE}" stroke-width="2.5" stroke-linejoin="round" points="{line}"/>'
    )
    fx = _num(px(max(0.0, st["length"] - FINISH_BEFORE_END), lo)[0])
    out.append(f'<path d="M{fx},{top}V{base}" stroke="white" stroke-dasharray="4 4"/>')
    out.append(
        f'<text x="{fx}" y="{top - 8}" font-size="13" fill="white" text-anchor="end">finish</text>'
    )
    out.append(
        f'<path d="M{left},{top}V{base}H{left + pw}" fill="none" stroke="#cfdae2"/>'
    )
    for i, t in enumerate(credits):
        out.append(
            f'<text x="24" y="{base + 46 + 18 * i}" font-size="13" fill="#cfdae2">{_esc(t)}</text>'
        )
    out.append("</svg>")
    return "\n".join(out)


def _svg_ok(svg, what):
    if not isinstance(svg, str) or not svg.lstrip().startswith("<svg"):
        raise PreviewError(f"{what} must be an SVG string starting with <svg")
    if not svg.rstrip().endswith("</svg>"):
        raise PreviewError(f"{what} must end with </svg>, with nothing after it")
    if UNSAFE.search(svg):
        raise PreviewError(
            f"{what} holds a script, event handler, style, animation, embedded document or outside link"
        )
    return svg


def _value(v):
    if isinstance(v, bool) or v is None:
        return f"<code>{_esc(json.dumps(v))}</code>"
    if isinstance(v, int):
        return f"{v:,}"
    if isinstance(v, float):
        if not math.isfinite(v):
            return _esc(v)
        if v == 0:
            return "0"
        if 1 <= abs(v) < 1e15:  # plain digits to the millimeter, not 2.607e+04
            return f"{v:,.3f}".rstrip("0").rstrip(".")
        return f"{v:.4g}"
    if isinstance(v, str):
        return _esc(v)
    try:
        text = json.dumps(v, ensure_ascii=False, sort_keys=True, indent=2, default=str)
    except TypeError:  # keys of mixed types can't be sorted
        text = json.dumps(v, ensure_ascii=False, indent=2, default=str)
    except ValueError as exc:
        raise PreviewError(f"audit value can't be shown: {exc}") from exc
    return f"<code>{_esc(text)}</code>"


def tracker(svg, stops):
    rows = []
    for i, stop in enumerate(stops, 1):
        flag = "Outside" if stop["outside"] else "Inside"
        rows.append(
            f'<tr><td><button data-jump="{i}">{i} · {_esc(stop["name"])}</button></td>'
            f"<td>{_esc(stop['role'])}</td><td>{_esc(stop['osm_node'] or '—')}</td>"
            f"<td>{stop['latitude']:.7f}</td><td>{stop['longitude']:.7f}</td>"
            f"<td>{stop['distance_m']:,.1f} m</td><td>{stop['offset_m']:.2f} m</td>"
            f'<td class="{"bad" if stop["outside"] else "ok"}">{flag}</td></tr>'
        )
    return f"""<section id="tracker">
<div class="tools"><button id="minus" aria-label="Zoom out">−</button><output>1.0×</output><button id="plus" aria-label="Zoom in">+</button>
<button id="reset">Fit route</button>
<label class="ok"><input type="checkbox" data-layer="course-line" checked> Course</label>
<label class="warn"><input type="checkbox" data-layer="source-line"> Original route</label></div>
<div id="detail" aria-live="polite"></div>{svg}
<h2>Checkpoints</h2><p>Select a number or name to zoom. Drag to pan. Distance follows the original route from the start. Offset measures distance to the generated centerline.</p>
<div class="scroll"><table><thead><tr><th>Point</th><th>Role</th><th>OSM node</th><th>Latitude</th><th>Longitude</th><th>Distance</th><th>Offset</th><th>Road</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></div>
<p class="muted">End marks the last route vertex. The checkered race finish is 26 m earlier. The road stroke is schematic.</p></section>"""


def report_html(
    row, audit, map_svg, profile_svg, attribution, *, stops=None, map_only=False
):
    """One offline page. Optional checkpoints enable a fixed, hash-authorized navigation script:
    the SVGs are embedded inline and refused if they hold scripts or outside links. Every text from the
    row, the audit and the attribution is escaped. Raises ValueError for bad input."""
    st = stats(row)
    if not isinstance(audit, dict):
        raise PreviewError("audit must be a dict with errors and warnings lists")
    for key in ("errors", "warnings"):
        v = audit.get(key)
        if not isinstance(v, list) or not all(isinstance(t, str) for t in v):
            raise PreviewError(f"audit {key} must be a list of strings")
    if not isinstance(attribution, str):
        raise PreviewError("attribution must be a string")
    _svg_ok(map_svg, "map_svg")
    _svg_ok(profile_svg, "profile_svg")
    errors, warnings = audit["errors"], audit["warnings"]
    state = (
        f'<p class="bad">{len(errors)} error{"s" * (len(errors) != 1)}</p>'
        if errors
        else '<p class="ok">No errors</p>'
    )

    if warnings:
        state += f'<p class="warn">{len(warnings)} warning{"s" * (len(warnings) != 1)} · see the audit below</p>'

    def rng(a, unit):
        return f"{a[0]:g} {unit}" if a[0] == a[1] else f"{a[0]:g} to {a[1]:g} {unit}"

    summary = [
        ("Id", _esc(row["id"])),
        ("Length through samples", f"{st['length']:,.2f} m"),
        ("Samples", f"{st['samples']:,}"),
        (
            "Extent",
            f"{st['x'][1] - st['x'][0]:,.1f} m east × {st['y'][1] - st['y'][0]:,.1f} m north",
        ),
        ("Elevation", f"{st['z_min']:,.2f} to {st['z_max']:,.2f} m"),
        ("Climb / descent", f"{st['climb']:,.1f} m / {st['descent']:,.1f} m"),
        ("Half width", rng(st["w"], "m")),
        ("Line offset", rng(st["o"], "m")),
        ("Speed", rng(st["v"], "m/s")),
    ]
    extra = [
        (_esc(k), _value(v))
        for k, v in audit.items()
        if k not in ("errors", "warnings", "checkpoints")
    ]

    def table(rows):
        return (
            "<table>"
            + "".join(f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in rows)
            + "</table>"
        )

    def items(cls, texts, empty):
        if not texts:
            return f'<p class="muted">{empty}</p>'
        return (
            f'<ul class="{cls}">'
            + "".join(f"<li>{_esc(t)}</li>" for t in texts)
            + "</ul>"
        )

    title = _esc(row["title"])
    script = (
        Path(__file__).with_name("map.js").read_text(encoding="utf-8") if stops else ""
    )
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    policy = f"; script-src 'sha256-{digest}'" if stops else ""
    parts = [
        "<!DOCTYPE html>",
        '<html lang="en"><head><meta charset="utf-8">',
        f"<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'{policy}\">",
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{title}: course preview</title>",
        "<style>",
        f"body{{margin:0;background:#0e1a24;color:#e4ecf1;font:16px/1.45 {FONT}}}",
        "main{max-width:1000px;margin:0 auto;padding:24px 16px 48px}",
        "h1{font-size:28px;margin:0 0 4px}h2{font-size:19px;margin:28px 0 8px}",
        "svg{display:block;width:100%;height:auto;border-radius:6px;margin:8px 0}",
        (
            "table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:5px 10px;"
            "border-bottom:1px solid #22384a;vertical-align:top}th{width:32%;color:#9fb5c4;font-weight:normal}"
        ),
        "code{font-size:13px;white-space:pre-wrap;word-break:break-word}",
        f".ok{{color:{ROUTE}}}.bad{{color:#ff7a6b;font-weight:bold}}.muted{{color:#8aa0b0}}",
        "ul.errors li{color:#ff9d91}.warn,ul.warnings li{color:#ffd28a}footer{margin-top:32px;color:#9fb5c4;font-size:14px}",
        ".tools{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:15px 0}button{background:#213747;color:#fff;border:1px solid #406074;padding:7px 12px;border-radius:6px;cursor:pointer;font:inherit}button:hover,.selected button{background:#176354}#tracker svg{touch-action:none;cursor:grab}#tracker th{width:auto}.scroll{overflow:auto;white-space:nowrap}#detail{color:#ffd28a}[data-stop]{cursor:pointer}.active .badge circle{stroke:white;stroke-width:4}.zoomed #landmarks,.zoomed #direction{display:none}.zoomed .badge{transform:translateY(-32px)}.zoomed .pin{display:inline}.zoomed #course-line polyline{stroke-width:3px}.zoomed #course-line polyline:first-child{stroke-width:6px}#world polyline{vector-effect:non-scaling-stroke}",
        "</style></head><body><main>",
        f"<h1>{title}</h1>",
        state,
        tracker(map_svg, stops) if stops else map_svg,
        "" if map_only else profile_svg,
        "<h2>Course</h2>",
        table(summary),
        "<h2>Errors</h2>",
        items("errors", errors, "None."),
        "<h2>Warnings</h2>",
        items("warnings", warnings, "None."),
    ]
    if map_only:
        parts = (
            parts[: parts.index("<h2>Course</h2>")]
            + parts[parts.index("<h2>Errors</h2>") :]
        )
    if script:
        parts.append(f"<script>{script}</script>")
    if extra and not map_only:
        parts += ["<h2>Audit</h2>", table(extra)]
    if attribution.strip():
        parts.append(f"<footer>{_esc(attribution.strip())}</footer>")
    parts.append("</main></body></html>")
    return "\n".join(parts) + "\n"
