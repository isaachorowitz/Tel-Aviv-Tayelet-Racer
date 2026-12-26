# Road surface and inspection

`road.py` builds a road surface from one course row, writes it as an OBJ for Blender,
and reports on how any road mesh relates to its row. It needs only Python 3.9 or later
and works offline. It has no command line. Import it next to `course.py`:

```python
import road

vertices, faces = road.mesh(row)
text = road.obj(vertices, faces, name=row["id"])
report = road.inspect_road(row, vertices, faces)
```

Bad input raises `road.RoadError`, a `ValueError`, with the key or index at fault.
This includes misaligned or non-finite arrays, a half width of zero or less, two samples
with the same x and y, a center line that turns back on itself, face indices
outside the vertex list, a limit that is not a number in its range, and an OBJ object
name that is empty or not one line of printable text.

## Frame and winding

Vertices are `(x, y, z)` in the row's frame, in meters: x east, y south, z up. Faces
are triples of vertex indices, counted from zero. Seen from above with north at the
top, every face runs counter-clockwise, so the right-hand rule gives an upward normal.
The row frame is mirrored because y points south. The plain cross product
`(b - a) x (c - a)` on row coordinates therefore has a negative z for an upward face.
`road.face_normal(vertices, face)` returns the true normal in row axes.

## mesh(row)

Sample `i` gives vertex `2i` on the left and `2i + 1` on the right. They lie `w[i]`
either side of the center at height `z[i]`, along the right vector that `Course.cpp`
uses. That vector is the horizontal part of `C[i+1] - C[i-1]`, turned to
`(-T.y, T.x)`. Every segment becomes two faces. It is split along the diagonal from the
back left to the front right, or along the other diagonal when only that one keeps both
faces up. The road is flat across, so it has no camber or banking. Only x, y, z and w
are read.

Nothing is repaired. Where a bend is tighter than the half width, the inner edge runs
backwards and folds. `inspect_road` reports those faces as errors. To fix them, round
the corner in the source line or narrow `w` there. A bend a little wider than that
leaves every face up but pinches the inner edge; see [Near folds](#near-folds).

## obj(vertices, faces, name="road")

The output is Wavefront OBJ in the usual Y-up frame: X east, Y up, Z south, in meters,
with 0.1 mm precision. The `name` becomes the `o` line, so it must be one line of
printable text. Blender's default OBJ import, with forward -Z and up Y, turns it
into X east, Y north and Z up, with the faces pointing up. The mesh keeps its place in
the course frame and is not recentered.

## inspect_road(row, vertices, faces, max_slope=None, max_angle=None, near_fold=0.5)

The mesh can come from `mesh()` or from anywhere else, such as an edited Blender
export read back into row axes. The function returns a dict that `json.dumps` accepts:

- `errors`: faces with no area or that do not face up, edges shared by more than two
  faces or joining faces wound against each other, and center samples with no face
  above or below them.
- `warnings`: vertices that are unused or repeat another position, a mesh in several
  pieces, holes, center samples covered by faces that do not touch, and near folds.
  Faces that do not touch can be a bridge or a fold.
- `axis`: the number of samples, the length, the steepest segment grade, the largest
  change in grade, the tightest horizontal bend as a radius against `w`, every bend
  tighter than its half width, the narrowest edge step (`narrowest_edge`) and, unless
  `near_fold` is `None`, the edge steps below it (`edges_near_fold`).
- `surface`: counts, area, pieces, boundary edges and loops. It also gives the steepest
  face, the steepest face across the road, the face whose grade along the road differs
  most from the center line, and the five largest angles between the normals of
  neighboring faces.
- `center_vs_faces`: uncovered and twice-covered samples, and the largest vertical gap
  between the surface and the center line, positive when the surface is above it.

Grades are percent (100 × rise / run), angles are degrees and lengths are meters.
Every maximum is located by sample index, `s` (the 3D distance along the row, as
`Course.cpp` counts it), and `x`, `y`. Faces are placed at the sample nearest their
centroid. Joins are found on positions rounded to a micrometer, so duplicate vertices
neither hide a seam nor invent one.

No grade or angle counts as a problem by itself, because ramps, kerbs and jumps are
sometimes intended. Pass `max_slope` (percent) or `max_angle` (degrees) to list the
faces or edges above a limit you choose as warnings.

## Near folds

![The same hairpin before and after rounding, with inverted triangles highlighted in red](examples/galicia/images/rounding.png)

The red triangles belong to the unrounded [Galicia hairpin](galicia.md#6-inspect-the-mesh-and-reproduce-a-failure). Both panels use the same scale.

The edges of the road are the points `mesh()` places, `w` either side of the center
along the `Course.cpp` right vector. For each segment and side, `inspect_road` measures
how much of the center step the edge keeps in plan, along the direction of travel.
On a straight both edges keep 1. On a bend of radius `R` the outer edge keeps about
`1 + w / R` and the inner edge about `1 - w / R`. At `R = w` the inner edge keeps 0,
and below that it runs backwards and the faces fold. Those are errors.

Between the two, every face still faces up, but the inner edge is squeezed. The edges
have the center's height, so the grade along the inner edge is the center grade
divided by what it keeps. Its triangles become slivers, the normals of neighbors swing
apart, and a small change such as the 0.1 mm rounding of `obj` or a nudge in an editor
can turn faces down. None of this depends on a slope limit. On flat ground the plan is
just as pinched, and on a hill the grade grows by the same factor.

An edge step that keeps less than `near_fold` (default 0.5) of its center step is a
warning. At 0.5 the inner edge has lost half its length, which is a bend tighter than
twice the half width: the inner edge then turns on a radius smaller than `w`, and any
grade of the center is at least doubled there. It is halfway between a straight and a
fold, not a law. Pass another value from 0 to 1 to move it, or `None` to turn it off.
`axis.narrowest_edge` always gives the smallest share (`keeps`), its side, its place
and, when it is above 0, the grade along that edge (`edge_grade`).

To clear a near fold, give the bend a radius of at least `w / (1 - near_fold)`, which
is `2w` at the default. Rounding more moves the center line away from the mapped road,
so check how far it moves before widening the radius. Narrowing `w` helps without
moving the line. The [Galicia example](examples/galicia/) shows both costs. With
`round_m: 5` and a 4 m half width the hairpin retains only 5.6% of the center step on the inside edge. At the bundled 3.25 m half width the same step retains 23.3%. The compression warning remains. Check the distances in both directions before increasing rounding.

## Limits

- T-junctions, where a vertex sits on the middle of another face's edge, are not found.
  They show up only as extra boundary loops.
- Overlap is checked only under the center line, not across the whole width.
- `obj` rounds to 0.1 mm. A sliver thinner than that can flip on export. Inspect the
  vertices before rounding. Such slivers sit in near folds, which are warned about.
- Near folds are judged on the row's edges, as `mesh()` and `Course.cpp` place them.
  A mesh from elsewhere that follows other edges is still judged on those.
- This is a visual surface. Courses from index 4 onward drive on a floor computed from
  the row, so the mesh does not change the physics.
