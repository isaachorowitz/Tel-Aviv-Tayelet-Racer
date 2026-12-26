"""Heights for a course from an elevation grid, and optional vertical smoothing. Standard library only.

elevate() gives every position of a GeoJSON LineString a height read from an ESRI ASCII Grid in WGS84
longitude and latitude degrees, and can carry a bridge deck straight between two abutments. smooth() evens
out the z profile of a course row and resamples it so its samples stay evenly spaced. See elevation.md."""

import copy
import gzip
import hashlib
import math
import struct
from array import array
from pathlib import Path

from course import check_row, metres_per_degree

HEADER_KEYS = {
    "ncols",
    "nrows",
    "xllcorner",
    "xllcenter",
    "yllcorner",
    "yllcenter",
    "cellsize",
    "dx",
    "dy",
    "nodata_value",
}
DEFAULT_NODATA = -9999.0  # the ESRI default when a grid's header has no NODATA_value


class ElevationError(ValueError):
    """A grid, line or option that cannot give heights."""


class Grid:
    """An ESRI ASCII Grid in lon/lat degrees. Each value is the height at its cell centre; row 0 is north."""

    def __init__(self, ncols, nrows, west, south, dx, dy, values, name="grid"):
        if ncols < 1 or nrows < 1:
            raise ElevationError(f"{name}: ncols and nrows must be at least 1")
        if not (dx > 0 and dy > 0):
            raise ElevationError(f"{name}: cell size must be positive")
        east, north = west + ncols * dx, south + nrows * dy
        if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
            raise ElevationError(
                f"{name}: extent {west:g},{south:g} .. {east:g},{north:g} is not in lon/lat degrees; "
                "reproject the grid to WGS84 (EPSG:4326) first"
            )
        if len(values) != ncols * nrows:
            raise ElevationError(f"{name}: expected {ncols * nrows} values")
        self.ncols, self.nrows, self.dx, self.dy = ncols, nrows, dx, dy
        self.west, self.south, self.east, self.north = west, south, east, north
        self.values = values  # flat, row-major, NaN where there is no data
        self.name = name

    def height(self, lon, lat):
        """Bilinear height between the four nearest cell centres, or None.

        None outside the grid's extent, or where all four cells are NODATA. NODATA cells are left out and the
        others reweighted. Within half a cell of the outer edge the edge row or column is held."""
        if not (self.west <= lon <= self.east and self.south <= lat <= self.north):
            return None
        u = min(max((lon - self.west) / self.dx - 0.5, 0.0), self.ncols - 1.0)
        v = min(max((self.north - lat) / self.dy - 0.5, 0.0), self.nrows - 1.0)
        c0, r0 = (
            min(int(u), max(self.ncols - 2, 0)),
            min(int(v), max(self.nrows - 2, 0)),
        )
        c1, r1 = min(c0 + 1, self.ncols - 1), min(r0 + 1, self.nrows - 1)
        fu, fv = u - c0, v - r0
        total = weight = 0.0
        for r, c, w in (
            (r0, c0, (1 - fu) * (1 - fv)),
            (r0, c1, fu * (1 - fv)),
            (r1, c0, (1 - fu) * fv),
            (r1, c1, fu * fv),
        ):
            z = self.values[r * self.ncols + c]
            if w > 0 and not math.isnan(z):
                total += z * w
                weight += w
        if weight > 1e-9:
            return total / weight
        z = self.values[round(v) * self.ncols + round(u)]
        return None if math.isnan(z) else z


def read_grid(path):
    """A Grid from an ESRI ASCII Grid (.asc) file in lon/lat degrees."""
    path = Path(path)
    name = path.name
    try:
        with path.open("rb") as raw:
            packed = raw.read(2) == b"\x1f\x8b"  # gzip, whatever the file is called
        with (
            gzip.open(path, "rt", encoding="ascii")
            if packed
            else path.open(encoding="ascii")
        ) as stream:
            text = stream.read()
    except UnicodeError:
        raise ElevationError(f"{name}: not an ASCII grid")
    except (OSError, EOFError) as e:
        raise ElevationError(f"cannot read {path}: {e}")
    head, tokens = {}, []
    for line in text.splitlines():
        t = line.split()
        if not t:
            continue
        if not tokens and t[0][:1].isalpha():
            key = t[0].lower()
            if key not in HEADER_KEYS or len(t) != 2 or key in head:
                raise ElevationError(
                    f"{name}: unexpected header line {line.strip()[:60]!r}"
                )
            try:
                head[key] = float(t[1])
            except ValueError:
                raise ElevationError(f"{name}: header {key} is not a number")
            if not math.isfinite(head[key]):
                raise ElevationError(f"{name}: header {key} is not finite")
            continue
        tokens.extend(t)
    for k in ("ncols", "nrows"):
        if k not in head or head[k] != int(head[k]):
            raise ElevationError(f"{name}: header needs an integer {k}")
    ncols, nrows = int(head["ncols"]), int(head["nrows"])
    if "cellsize" in head:
        dx = dy = head["cellsize"]
    elif "dx" in head and "dy" in head:
        dx, dy = head["dx"], head["dy"]
    else:
        raise ElevationError(f"{name}: header needs cellsize, or dx and dy")
    edges = []
    for axis, d in (("x", dx), ("y", dy)):
        if f"{axis}llcorner" in head:
            edges.append(head[f"{axis}llcorner"])
        elif f"{axis}llcenter" in head:
            edges.append(head[f"{axis}llcenter"] - d / 2)
        else:
            raise ElevationError(
                f"{name}: header needs {axis}llcorner or {axis}llcenter"
            )
    if len(tokens) != ncols * nrows:
        raise ElevationError(
            f"{name}: expected {ncols} x {nrows} = {ncols * nrows} values, found {len(tokens)}"
        )
    nodata = head.get("nodata_value", DEFAULT_NODATA)
    values = array("d")
    for i, t in enumerate(tokens):
        try:
            z = float(t)
        except ValueError:
            raise ElevationError(
                f"{name}: value {t[:20]!r} at row {i // ncols} is not a number"
            )
        values.append(z if math.isfinite(z) and z != nodata else math.nan)
    return Grid(ncols, nrows, edges[0], edges[1], dx, dy, values, name)


def _line(feature):
    if not isinstance(feature, dict):
        raise ElevationError("expected a GeoJSON Feature object")
    if feature.get("type") == "LineString":
        feature = {"type": "Feature", "properties": {}, "geometry": feature}
    geom = feature.get("geometry")
    if (
        feature.get("type") != "Feature"
        or not isinstance(geom, dict)
        or geom.get("type") != "LineString"
    ):
        raise ElevationError("expected a Feature with a LineString geometry")
    coords = geom.get("coordinates")
    if not isinstance(coords, list) or len(coords) < 2:
        raise ElevationError("LineString needs at least two positions")
    out = []
    for i, c in enumerate(coords):
        if not isinstance(c, list) or len(c) not in (2, 3):
            raise ElevationError(
                f"position {i} must be [lon, lat] or [lon, lat, height]"
            )
        if not all(
            isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
            for v in c
        ):
            raise ElevationError(
                f"position {i} holds a value that is not a finite number"
            )
        if not (-180 <= c[0] <= 180 and -90 <= c[1] <= 90):
            raise ElevationError(f"position {i} {c[0]},{c[1]} is not WGS84 lon, lat")
        if out and abs(c[0] - out[-1][0]) > 180:
            raise ElevationError("line crosses the antimeridian")
        out.append((float(c[0]), float(c[1])))
    return feature, out


def line_sha256(feature):
    """SHA-256 (hex) of a LineString's positions as [lon, lat], in order, ignoring any height.

    Each position contributes its longitude and latitude as two little-endian IEEE 754 doubles, so 10 and
    10.0 hash alike and the digest is the same in any language. Pin bridge indices to a line with it."""
    return _sha256(_line(feature)[1])


def _sha256(pos):
    digest = hashlib.sha256()
    for lon, lat in pos:
        digest.update(struct.pack("<2d", lon + 0.0, lat + 0.0))
    return digest.hexdigest()


def _check_line(pos, bridges, expected):
    if not bridges:
        raise ElevationError("bridges_sha256 needs bridges")
    if (
        not isinstance(expected, str)
        or len(expected) != 64
        or any(ch not in "0123456789abcdef" for ch in expected.lower())
    ):
        raise ElevationError(
            f"bridges_sha256 must be 64 hexadecimal characters, got {expected!r}"
        )
    actual = _sha256(pos)
    if actual != expected.lower():
        raise ElevationError(
            "bridges were set for another line: its positions have SHA-256 "
            f"{expected.lower()}, this line ({len(pos)} positions) has {actual}. "
            "The route changed; find the abutment indices again on this line, "
            "then set bridges_sha256 to the new value"
        )


def _bridges(bridges, n):
    if bridges is not None and not isinstance(bridges, (list, tuple)):
        raise ElevationError(
            f"bridges must be a list of [first, last] pairs, got {bridges!r}"
        )
    spans = []
    for b in bridges or ():
        if (
            not isinstance(b, (list, tuple))
            or len(b) != 2
            or not all(isinstance(i, int) and not isinstance(i, bool) for i in b)
        ):
            raise ElevationError(
                f"bridge {b!r} must be a pair [first index, last index]"
            )
        if not 0 <= b[0] < b[1] < n:
            raise ElevationError(f"bridge {list(b)} needs 0 <= first < last <= {n - 1}")
        spans.append((b[0], b[1]))
    spans.sort()
    for a, b in zip(spans, spans[1:]):
        if b[0] < a[1]:
            raise ElevationError(f"bridges {list(a)} and {list(b)} overlap")
    return spans


def elevate(feature, grid_path, *, bridges=None, bridges_sha256=None):
    """A copy of a LineString Feature whose positions are [lon, lat, height in meters] from the grid.

    Any height already in the input is replaced. bridges lists [first, last] position indices (0-based) of
    abutments: their heights come from the grid, and the positions between them get a straight deck,
    interpolated by horizontal distance, whatever the grid holds below. Raises ElevationError (a ValueError)
    for a position outside the grid or on NODATA that no bridge spans.

    bridges_sha256, if given, is line_sha256() of the line the indices were chosen on. It is checked before
    the indices and the grid, and a line whose 2D positions differ in any way is refused, so indices cannot
    go stale."""
    feature, pos = _line(feature)
    if bridges_sha256 is not None:
        _check_line(pos, bridges, bridges_sha256)
    spans = _bridges(bridges, len(pos))
    grid = read_grid(grid_path)
    inside = set()
    for a, b in spans:
        inside.update(range(a + 1, b))
    h = [None] * len(pos)
    for i, (lon, lat) in enumerate(pos):
        if i in inside:
            continue
        h[i] = grid.height(lon, lat)
        if h[i] is None:
            inside_grid = (
                grid.west <= lon <= grid.east and grid.south <= lat <= grid.north
            )
            where = "on NODATA cells of" if inside_grid else "outside"
            raise ElevationError(
                f"position {i} ({lon}, {lat}) is {where} {grid.name}; "
                "use a larger grid, fill the gap, or span it with a bridge"
            )
    kx, ky = metres_per_degree(sum(p[1] for p in pos) / len(pos))
    for a, b in spans:
        d = [0.0]
        for (x0, y0), (x1, y1) in zip(pos[a:b], pos[a + 1 : b + 1]):
            d.append(d[-1] + math.hypot((x1 - x0) * kx, (y1 - y0) * ky))
        for k in range(1, b - a):
            t = d[k] / d[-1] if d[-1] > 0 else k / (b - a)
            h[a + k] = h[a] + (h[b] - h[a]) * t
    out = copy.deepcopy(feature)
    out["geometry"]["coordinates"] = [
        [lon, lat, round(z, 3) + 0.0] for (lon, lat), z in zip(pos, h)
    ]
    return out


def smooth(row, *, radius_m, protected=None):
    """A new course row with z averaged over radius_m meters either side, then resampled to an even pitch.

    The first and last samples and every sample inside a protected [start_m, end_m] range (meters along the
    input row from its first sample) keep their height; the window shrinks near them so the profile meets
    them without a step. Smoothing changes the 3D length, so the row is resampled to the same number of evenly
    spaced samples, as FCourse::Along needs; w, o and v are interpolated. radius_m 0 returns a copy."""
    check_row(row)
    if (
        isinstance(radius_m, bool)
        or not isinstance(radius_m, (int, float))
        or not radius_m >= 0
    ):
        raise ElevationError(f"radius_m must be a number >= 0, got {radius_m!r}")
    if not math.isfinite(radius_m):
        raise ElevationError("radius_m must be finite")
    n = len(row["x"])
    pts = list(zip(row["x"], row["y"], row["z"]))
    s = [0.0]
    for a, b in zip(pts, pts[1:]):
        s.append(s[-1] + math.dist(a, b))
    fixed = [False] * n
    fixed[0] = fixed[-1] = True
    if protected is not None and not isinstance(protected, (list, tuple)):
        raise ElevationError(
            f"protected must be a list of [start_m, end_m] ranges, got {protected!r}"
        )
    for p in protected or ():
        if not isinstance(p, (list, tuple)) or len(p) != 2:
            raise ElevationError(f"protected range {p!r} must be [start_m, end_m]")
        if not all(
            isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
            for v in p
        ):
            raise ElevationError(f"protected range {p!r} must hold finite numbers")
        if not 0 <= p[0] <= p[1] <= s[-1] + 1e-6:
            raise ElevationError(
                f"protected range {list(p)} must satisfy 0 <= start <= end <= {s[-1]:.3f}"
            )
        found = False
        for i in range(n):
            if p[0] - 1e-9 <= s[i] <= p[1] + 1e-9:
                fixed[i] = True
                found = True
        if not found:
            raise ElevationError(
                f"protected range {list(p)} contains no samples; widen the interval"
            )
    out = copy.deepcopy(row)
    pitch = s[-1] / (n - 1)
    k_max = int(radius_m / pitch + 1e-9)
    if k_max == 0:
        return out
    # Distance in samples to the nearest fixed sample, from both sides.
    near = [0] * n
    last = -(10**9)
    for i in range(n):
        last = i if fixed[i] else last
        near[i] = i - last
    last = 10**9
    for i in reversed(range(n)):
        last = i if fixed[i] else last
        near[i] = min(near[i], last - i)
    z = row["z"]
    cum = [0.0]
    for v in z:
        cum.append(cum[-1] + v)
    zs = [
        z[i] if fixed[i] else (cum[i + k + 1] - cum[i - k]) / (2 * k + 1)
        for i, k in ((i, min(k_max, near[i])) for i in range(n))
    ]
    # Resample the smoothed line to n evenly spaced samples by 3D distance.
    pts = list(zip(row["x"], row["y"], zs))
    s = [0.0]
    for a, b in zip(pts, pts[1:]):
        s.append(s[-1] + math.dist(a, b))
    keys = "xyzwov"
    src = {k: (zs if k == "z" else row[k]) for k in keys}
    res = {k: [] for k in keys}
    j = 0
    for i in range(n):
        target = s[-1] * i / (n - 1)
        while j < n - 2 and s[j + 1] < target:
            j += 1
        seg = s[j + 1] - s[j]
        t = 0.0 if seg <= 0 else min(max((target - s[j]) / seg, 0.0), 1.0)
        for k in keys:
            a, b = src[k][j], src[k][j + 1]
            res[k].append(a if a == b else a + (b - a) * t)
    for k in keys:
        res[k][0], res[k][-1] = src[k][0], src[k][-1]
        digits = {"z": 4, "v": 2}.get(k, 3)
        out[k] = [round(v, digits) + 0.0 for v in res[k]]
    check_row(out)
    return out
