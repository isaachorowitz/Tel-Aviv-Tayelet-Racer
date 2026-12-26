"""Road surface for one course row: a triangle ribbon, its Wavefront OBJ, and a geometry report.
Standard library only, works offline.

Frame: the row's own, in meters: x east, y south, z up. That frame is mirrored (left-handed), so
"faces up" is defined physically: seen from above with north up, every triangle runs counter-clockwise.
In row coordinates the plain cross product (b - a) x (c - a) of an upward face has negative z;
face_normal() returns the true normal. See road.md."""

import math

EPS_LEN = 1e-6  # meters: horizontal steps shorter than this count as zero
EPS_AREA = 1e-9  # square meters: faces with less area than this are degenerate
WELD = 1e6  # positions are compared after rounding to 1 / WELD meters
TOP = 5  # how many located items each list keeps
NEAR_FOLD = 0.5  # an edge keeping less than this share of its center step is a near fold; see road.md


class RoadError(ValueError):
    """A row or mesh that cannot be meshed or inspected."""


def _numbers(row, key):
    a = row.get(key)
    if not isinstance(a, list):
        raise RoadError(f"row has no {key} array")
    for i, v in enumerate(a):
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise RoadError(f"{key}[{i}] is not a number: {v!r}")
        if not math.isfinite(v):
            raise RoadError(f"{key}[{i}] is not finite: {v!r}")
    return [float(v) for v in a]


def _read(row):
    """Center points (x, y, z) and half widths of a row, validated."""
    if not isinstance(row, dict):
        raise RoadError("row must be an object with x, y, z and w arrays")
    x, y, z, w = (_numbers(row, k) for k in "xyzw")
    n = len(x)
    for k, a in (("y", y), ("z", z), ("w", w)):
        if len(a) != n:
            raise RoadError(f"{k} has {len(a)} entries but x has {n}")
    if n < 2:
        raise RoadError("row needs at least two samples")
    for i, h in enumerate(w):
        if h <= 0:
            raise RoadError(f"w[{i}] is {h}; half widths must be positive")
    pts = list(zip(x, y, z))
    for i in range(n - 1):
        if math.hypot(x[i + 1] - x[i], y[i + 1] - y[i]) < EPS_LEN:
            raise RoadError(
                f"samples {i} and {i + 1} share x, y ({x[i]:.3f}, {y[i]:.3f}); "
                "the road needs a horizontal step between samples"
            )
    return pts, w


def _rights(pts):
    """Unit right-of-travel (x, y) per sample, as Course.cpp builds it: (-T.y, T.x) of C[i+1] - C[i-1]."""
    n, out = len(pts), []
    for i in range(n):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]
        d = math.hypot(tx, ty)
        if d < EPS_LEN:
            raise RoadError(
                f"the center line doubles back at sample {i} ({pts[i][0]:.3f}, {pts[i][1]:.3f}), "
                "so it has no direction there"
            )
        out.append((-ty / d, tx / d))
    return out


def _edges(pts, w):
    """(left, right) edge points per sample: w[i] either side of the center at z[i], along _rights."""
    return [
        ((x - rx * h, y - ry * h, z), (x + rx * h, y + ry * h, z))
        for (x, y, z), (rx, ry), h in zip(pts, _rights(pts), w)
    ]


def _edge_ratios(pts, edges):
    """Per segment, how much of the center step each edge keeps in plan, measured along it, as (left, right).
    1 on a straight, about 1 - w / R on the inside of a bend of radius R, 0 or less where the edge runs back."""
    out = []
    for i in range(len(pts) - 1):
        tx, ty = pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]
        c2 = tx * tx + ty * ty
        out.append(
            tuple(
                ((b[0] - a[0]) * tx + (b[1] - a[1]) * ty) / c2
                for a, b in zip(edges[i], edges[i + 1])
            )
        )
    return out


def face_normal(vertices, face):
    """Unnormalized true normal of a face in row axes (z > 0 means it faces up), from the winding rule above."""
    a, b, c = (vertices[k] for k in face)
    u = [b[j] - a[j] for j in range(3)]
    v = [c[j] - a[j] for j in range(3)]
    return (
        -(u[1] * v[2] - u[2] * v[1]),
        -(u[2] * v[0] - u[0] * v[2]),
        -(u[0] * v[1] - u[1] * v[0]),
    )


def mesh(row):
    """(vertices, faces) of the road ribbon. Sample i has a left vertex 2i and a right vertex 2i + 1, w[i] either
    side of the center at z[i], along Course.cpp's right vector. Each segment is two faces, split along the
    left-back to right-front diagonal unless only the other one keeps both faces up. Nothing is repaired: where a
    bend is tighter than the half width the inner edge runs backwards, and inspect_road reports the folded faces."""
    pts, w = _read(row)
    vertices = [v for pair in _edges(pts, w) for v in pair]
    faces = []
    for i in range(len(pts) - 1):
        l0, r0, l1, r1 = 2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 3
        quad = [(l0, r0, r1), (l0, r1, l1)]
        other = [(l0, r0, l1), (r0, r1, l1)]
        if not _all_up(vertices, quad) and _all_up(vertices, other):
            quad = other
        faces += quad
    return vertices, faces


def _all_up(vertices, faces):
    return all(face_normal(vertices, f)[2] > 2 * EPS_AREA for f in faces)


def _fmt(v):
    s = f"{v:.4f}"
    return "0.0000" if s == "-0.0000" else s


def obj(vertices, faces, name="road"):
    """Wavefront OBJ text in the usual Y-up frame: X east, Y up, Z south, meters. Blender's default OBJ import
    (forward -Z, up Y) turns it into X east, Y north, Z up, faces up. Values are written to 0.1 mm.
    The name must be one line of printable text, or it would add statements to the file."""
    if not isinstance(name, str) or not name.strip() or not name.isprintable():
        raise RoadError(f"object name must be one line of printable text: {name!r}")
    out = [
        "# X east, Y up, Z south (meters); import with forward -Z, up Y",
        f"o {name}",
    ]
    out += [f"v {_fmt(x)} {_fmt(z)} {_fmt(y)}" for x, y, z in vertices]
    out += [f"f {a + 1} {b + 1} {c + 1}" for a, b, c in faces]
    return "\n".join(out) + "\n"


# ----------------------------------------------------------------------------- inspection


def _mesh_data(vertices, faces):
    verts = []
    for i, v in enumerate(vertices):
        if not isinstance(v, (list, tuple)) or len(v) != 3:
            raise RoadError(f"vertex {i} must be three numbers")
        for c in v:
            if (
                isinstance(c, bool)
                or not isinstance(c, (int, float))
                or not math.isfinite(c)
            ):
                raise RoadError(
                    f"vertex {i} holds a value that is not a finite number: {c!r}"
                )
        verts.append(tuple(float(c) for c in v))
    tris = []
    for i, f in enumerate(faces):
        if not isinstance(f, (list, tuple)) or len(f) != 3:
            raise RoadError(f"face {i} must be three vertex indices")
        for k in f:
            if isinstance(k, bool) or not isinstance(k, int) or not 0 <= k < len(verts):
                raise RoadError(
                    f"face {i} has index {k!r}, outside 0..{len(verts) - 1}"
                )
        tris.append(tuple(f))
    if not tris:
        raise RoadError("the mesh has no faces")
    return verts, tris


class _Grid:
    """Buckets of 2D boxes for nearby lookups."""

    def __init__(self, cell, x0, y0, x1, y1):
        """Only the box x0..x1, y0..y1 is indexed: boxes and lookups are clipped to it, so a face or a search far
        from the row costs no more than one that covers the whole box."""
        self.cell, self.cells, self.box = cell, {}, (x0, y0, x1, y1)

    def covers(self, x, y, r):
        """Whether the square of half side r around (x, y) holds the whole box."""
        x0, y0, x1, y1 = self.box
        return x - r <= x0 and x + r >= x1 and y - r <= y0 and y + r >= y1

    def _span(self, x0, y0, x1, y1):
        bx0, by0, bx1, by1 = self.box
        x0, y0, x1, y1 = max(x0, bx0), max(y0, by0), min(x1, bx1), min(y1, by1)
        if x0 > x1 or y0 > y1:
            return
        c = self.cell
        for i in range(math.floor(x0 / c), math.floor(x1 / c) + 1):
            for j in range(math.floor(y0 / c), math.floor(y1 / c) + 1):
                yield i, j

    def add(self, item, x0, y0, x1, y1):
        for key in self._span(x0, y0, x1, y1):
            self.cells.setdefault(key, []).append(item)

    def near(self, x, y, r=0.0):
        found = set()
        for key in self._span(x - r, y - r, x + r, y + r):
            found.update(self.cells.get(key, ()))
        return found


def _ranges(indices):
    """[3, 4, 5, 9] -> '3-5, 9'."""
    out, start, prev = [], None, None
    for i in sorted(indices):
        if start is None:
            start = prev = i
        elif i == prev + 1:
            prev = i
        else:
            out.append(f"{start}-{prev}" if prev > start else str(start))
            start = prev = i
    if start is not None:
        out.append(f"{start}-{prev}" if prev > start else str(start))
    return ", ".join(out[:20]) + (", ..." if len(out) > 20 else "")


def _limit(name, v, upper=math.inf):
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= upper:
        raise RoadError(f"{name} must be a number from 0 to {upper:g}: {v!r}")
    return v


def inspect_road(
    row, vertices, faces, max_slope=None, max_angle=None, near_fold=NEAR_FOLD
):
    """JSON-ready report on a road mesh against its row. Grades are percent (100 x rise / run), angles degrees,
    lengths meters, s the 3D distance along the row as Course.cpp counts it. errors lists what is broken: faces
    with no area or facing down, edges with more than two faces or with neighbours wound against each other,
    and center samples with no face under or over them. warnings lists what may be meant but deserves a look:
    unused or unwelded vertices, several pieces, holes, center samples covered by faces that do not touch
    (a bridge, or a fold), and row edges that keep less than near_fold of their center step (a near fold; None
    turns that off). No grade or angle is judged unless the caller passes max_slope (percent) or max_angle
    (degrees); every maximum comes with its place, so a ramp can be told from a glitch."""
    max_slope = _limit("max_slope", max_slope)
    max_angle = _limit("max_angle", max_angle, 180)
    near_fold = _limit("near_fold", near_fold, 1)
    pts, w = _read(row)
    rights = _rights(pts)
    verts, tris = _mesh_data(vertices, faces)
    n = len(pts)
    s = [0.0]
    for a, b in zip(pts, pts[1:]):
        s.append(s[-1] + math.dist(a, b))
    errors, warnings = [], []

    def at(i, **extra):
        x, y, _ = pts[i]
        return dict(extra, sample=i, s=round(s[i], 3), x=round(x, 3), y=round(y, 3))

    # Nearest center sample to a point, for locating faces.
    seg = max(s[-1] / (n - 1), EPS_LEN)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    samples = _Grid(max(seg * 4, max(w)), min(xs), min(ys), max(xs), max(ys))
    for i, (x, y, _) in enumerate(pts):
        samples.add(i, x, y, x, y)

    def nearest(x, y):
        def d2(k):
            return (pts[k][0] - x) ** 2 + (pts[k][1] - y) ** 2

        r = samples.cell
        while not samples.covers(x, y, r):
            near = samples.near(x, y, r)
            if near:
                i = min(near, key=d2)
                if math.hypot(pts[i][0] - x, pts[i][1] - y) <= r:
                    return i
            r *= 2
        return min(range(n), key=d2)

    # Center line.
    grades = [
        100 * (b[2] - a[2]) / math.hypot(b[0] - a[0], b[1] - a[1])
        for a, b in zip(pts, pts[1:])
    ]
    g = max(range(n - 1), key=lambda i: abs(grades[i]))
    axis = {
        "samples": n,
        "length": round(s[-1], 3),
        "max_grade": at(g, grade=round(grades[g], 3)),
    }
    if n > 2:
        k = max(range(n - 2), key=lambda i: abs(grades[i + 1] - grades[i]))
        axis["max_grade_change"] = at(k + 1, change=round(grades[k + 1] - grades[k], 3))
        bends = []
        for i in range(1, n - 1):
            (ax, ay, _), (bx, by, _), (cx, cy, _) = pts[i - 1], pts[i], pts[i + 1]
            cross = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
            sides = (
                math.hypot(bx - ax, by - ay)
                * math.hypot(cx - bx, cy - by)
                * math.hypot(cx - ax, cy - ay)
            )
            radius = sides / (2 * abs(cross)) if abs(cross) > 1e-12 else math.inf
            bends.append((radius / w[i], i, radius))
        ratio, i, radius = min(bends)
        tight = [k for r, k, _ in bends if r < 1]
        axis["bends_tighter_than_half_width"] = {
            "count": len(tight),
            "samples": _ranges(tight),
        }
        if math.isfinite(radius):
            axis["tightest_bend"] = at(
                i,
                radius=round(radius, 3),
                half_width=w[i],
                radius_over_half_width=round(ratio, 3),
            )

    # Edges, placed as mesh() and Course.cpp place them: how much of each center step they keep in plan. The
    # z of an edge is the center's, so its grade is the center grade divided by that share.
    steps = [
        (q, i, side)
        for i, pair in enumerate(_edge_ratios(pts, _edges(pts, w)))
        for q, side in zip(pair, ("left", "right"))
    ]
    q, i, side = min(steps)
    axis["narrowest_edge"] = at(i, side=side, keeps=round(q, 3))
    if q > 0:
        run = q * math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
        axis["narrowest_edge"]["edge_grade"] = round(
            100 * (pts[i + 1][2] - pts[i][2]) / run, 3
        )
    if near_fold is not None:
        close = [(q, k) for q, k, _ in steps if 0 < q < near_fold]
        where = _ranges({k for _, k in close})
        axis["edges_near_fold"] = {"count": len(close), "samples": where}
        if close:
            q, k = min(close)
            warnings.append(
                f"{len(close)} edge steps keep less than {near_fold:g} of their center step, near samples "
                f"{where}: the bend almost folds the road there, down to {q:.3g} at sample {k}"
            )

    # Faces.
    normals = [face_normal(verts, f) for f in tris]
    areas = [math.sqrt(sum(c * c for c in nv)) / 2 for nv in normals]
    centroid = [tuple(sum(verts[k][j] for k in f) / 3 for j in range(3)) for f in tris]
    degenerate = [
        i for i, f in enumerate(tris) if len(set(f)) < 3 or areas[i] < EPS_AREA
    ]
    bad = set(degenerate)
    down = [i for i in range(len(tris)) if i not in bad and normals[i][2] <= 0]
    bad.update(down)
    for name, found in (("have no area", degenerate), ("do not face up", down)):
        if found:
            near = sorted({nearest(*centroid[i][:2]) for i in found})
            errors.append(
                f"{len(found)} faces {name} (first {found[:TOP]}), near samples {_ranges(near)}"
            )
    used = {k for f in tris for k in f}
    if len(used) < len(verts):
        warnings.append(f"{len(verts) - len(used)} vertices are not used by any face")

    # Joins, on welded positions so that duplicate vertices do not hide or fake a seam.
    keys = [tuple(round(c * WELD) for c in v) for v in verts]
    welded = len({keys[k] for k in used})
    if welded < len(used):
        warnings.append(
            f"{len(used) - welded} vertices repeat the position of another; weld them to share normals"
        )
    edges = {}
    for i, f in enumerate(tris):
        if i in degenerate:
            continue
        for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
            ka, kb = keys[a], keys[b]
            edges.setdefault((min(ka, kb), max(ka, kb)), []).append((i, ka < kb))
    boundary = [e for e, fs in edges.items() if len(fs) == 1]
    nonmanifold = [fs[0][0] for fs in edges.values() if len(fs) > 2]
    flipped = [
        fs[0][0] for fs in edges.values() if len(fs) == 2 and fs[0][1] == fs[1][1]
    ]
    for name, found in (
        ("edges are shared by more than two faces", nonmanifold),
        ("edges join faces wound against each other", flipped),
    ):
        if found:
            near = sorted({nearest(*centroid[i][:2]) for i in found})
            errors.append(f"{len(found)} {name}, near samples {_ranges(near)}")
    parent = list(range(len(tris)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for fs in edges.values():
        for j, _ in fs[1:]:
            parent[root(j)] = root(fs[0][0])
    pieces = len({root(i) for i in range(len(tris)) if i not in degenerate})
    corner = {}
    for a, b in boundary:
        corner.setdefault(a, []).append(b)
        corner.setdefault(b, []).append(a)
    seen, loops = set(), 0
    for start in corner:
        if start in seen:
            continue
        loops += 1
        stack = [start]
        while stack:
            k = stack.pop()
            if k not in seen:
                seen.add(k)
                stack += corner[k]
    if pieces > 1:
        warnings.append(f"the mesh is {pieces} separate pieces")
    if loops > pieces:
        warnings.append(
            f"the mesh has {loops - pieces} holes or slits ({loops} boundary loops, {pieces} pieces)"
        )

    # Face grades, split along and across the row at the nearest sample.
    face_rows = []
    for i, (nx, ny, nz) in enumerate(normals):
        if i in bad:
            continue
        k = nearest(*centroid[i][:2])
        gx, gy = -nx / nz, -ny / nz  # dz/dx and dz/dy of the face plane
        rx, ry = rights[k]
        along = 100 * (gx * ry - gy * rx)  # forward is (right.y, -right.x)
        axis_grade = grades[min(k, n - 2)]
        face_rows.append(
            (
                i,
                k,
                100 * math.hypot(gx, gy),
                along,
                100 * (gx * rx + gy * ry),
                along - axis_grade,
            )
        )
    surface = {"vertices": len(verts), "faces": len(tris), "area": round(sum(areas), 3)}
    surface.update(pieces=pieces, boundary_edges=len(boundary), boundary_loops=loops)
    for name, col in (
        ("max_grade", 2),
        ("max_cross_grade", 4),
        ("max_grade_minus_axis", 5),
    ):
        if face_rows:
            r = max(face_rows, key=lambda t: abs(t[col]))
            surface[name] = at(r[1], face=r[0], grade=round(r[col], 3))
    if max_slope is not None:
        steep = [r for r in face_rows if r[2] > max_slope]
        if steep:
            near = sorted({r[1] for r in steep})
            warnings.append(
                f"{len(steep)} faces are steeper than {max_slope}%, near samples {_ranges(near)}"
            )

    # Normal jumps across shared edges.
    jumps = []
    for fs in edges.values():
        if len(fs) == 2 and fs[0][0] not in bad and fs[1][0] not in bad:
            a, b = normals[fs[0][0]], normals[fs[1][0]]
            cos = sum(p * q for p, q in zip(a, b)) / (
                4 * areas[fs[0][0]] * areas[fs[1][0]]
            )
            jumps.append(
                (math.degrees(math.acos(max(-1.0, min(1.0, cos)))), fs[0][0], fs[1][0])
            )
    jumps.sort(reverse=True)
    surface["largest_normal_jumps"] = [
        at(nearest(*centroid[a][:2]), faces=[a, b], degrees=round(d, 3))
        for d, a, b in jumps[:TOP]
        if round(d, 3) > 0
    ]
    if max_angle is not None:
        sharp = [(a, b) for d, a, b in jumps if d > max_angle]
        if sharp:
            near = sorted({nearest(*centroid[a][:2]) for a, _ in sharp})
            warnings.append(
                f"{len(sharp)} edges bend more than {max_angle} degrees, near samples {_ranges(near)}"
            )

    # The center line against the faces: what is under it, how far, and whether it is covered twice.
    cover = _Grid(samples.cell, *samples.box)  # only sample positions are looked up
    for i, f in enumerate(tris):
        if i not in bad:
            xs = [verts[k][0] for k in f]
            ys = [verts[k][1] for k in f]
            cover.add(i, min(xs), min(ys), max(xs), max(ys))
    gaps, bare, twice = [], [], []
    for i, (x, y, z) in enumerate(pts):
        heights = []
        for fi in cover.near(x, y):
            h = _height_at(verts, tris[fi], x, y)
            if h is not None:
                heights.append((abs(h - z), h - z, fi))
        if not heights:
            bare.append(i)
            continue
        heights.sort()
        gaps.append((heights[0][0], i, heights[0][1]))
        touching = [fi for _, _, fi in heights]
        if any(
            not {keys[k] for k in tris[a]} & {keys[k] for k in tris[b]}
            for a in touching
            for b in touching
            if a < b
        ):
            twice.append(i)
    if bare:
        errors.append(
            f"{len(bare)} center samples have no face above or below them: {_ranges(bare)}"
        )
    if twice:
        warnings.append(
            f"{len(twice)} center samples are covered by faces that do not touch: {_ranges(twice)}"
        )
    center = {"uncovered": len(bare), "covered_twice": len(twice)}
    if gaps:
        _, i, gap = max(gaps)
        center["max_gap"] = at(i, surface_minus_center=round(gap, 4))
    return {
        "errors": errors,
        "warnings": warnings,
        "axis": axis,
        "surface": surface,
        "center_vs_faces": center,
    }


def _height_at(verts, face, x, y):
    """Height of a face's plane over (x, y) when (x, y) is inside its footprint, edges included; else None."""
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = (verts[k] for k in face)
    d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(d) < 1e-12:
        return None
    u = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / d
    v = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / d
    tol = 1e-9
    if u < -tol or v < -tol or u + v > 1 + tol:
        return None
    return u * az + v * bz + (1 - u - v) * cz
