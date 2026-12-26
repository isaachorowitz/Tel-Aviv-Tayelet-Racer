"""Fit report for a posed mesh alongside the kart. Pass its object name after --."""

import json
import sys

import bpy
from mathutils.bvhtree import BVHTree

if "--" not in sys.argv:
    raise ValueError("Pass -- MESH_NAME")
s = bpy.context.scene
name = sys.argv[sys.argv.index("--") + 1]
dg = bpy.context.evaluated_depsgraph_get()


def surface(n):
    obj = s.objects[n].evaluated_get(dg)
    if obj.type != "MESH":
        raise TypeError(n)
    pts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    faces = [p.vertices[:] for p in obj.data.polygons]
    return pts, BVHTree.FromPolygons(pts, faces)


vertices, driver = surface(name)
report = {}
for part in [
    "KartBody",
    "KartBumper",
    "KartHelm",
    "Tire0",
    "Tire1",
    "Tire2",
    "Tire3",
    "pedal_freno",
    "pedal_acelerador",
]:
    if part not in s.objects:
        continue
    _, tree = surface(part)
    distance = min(tree.find_nearest(v)[3] for v in vertices)
    report[part] = {
        "overlapping_face_pairs": len(tree.overlap(driver)),
        "nearest_vertex_mm": round(1000 * distance, 3),
    }
if not report:
    raise ValueError("No kart components in this scene")
print("FIT", json.dumps({"frame": s.frame_current, "driver": name, "parts": report}))
