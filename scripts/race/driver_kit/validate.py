"""Check the reference scene and report sampled hand clearance in millimeters."""

import json
import math
from pathlib import Path

import bpy
import numpy as np

ref = json.loads(Path(__file__).with_name("reference.json").read_text())
s = bpy.context.scene
o = s.objects
arm = o["DUMMY01_armadura"]
mesh = o["DUMMY01_malla"]
wheel = o["KartHelm"]
bones = arm.pose.bones


def check(ok, why):
    if not ok:
        raise ValueError(why)


check(
    not bpy.data.libraries
    and not any(i.source == "FILE" and not i.packed_file for i in bpy.data.images),
    "Missing local assets",
)
check(s.camera and len(s.timeline_markers) == 27, "Missing camera or markers")
check(
    s.render.fps / s.render.fps_base == ref["fps"] and len(bones) == 87,
    "Check skeleton or frame rate",
)
check((s.frame_start, s.frame_end) == (1, ref["frames"]), "Wrong timeline")
s.frame_set(1)


def position(name, expected):
    x, y, z = o[name].matrix_world.translation
    check(math.dist([100 * y, 100 * x, 100 * z], expected) < 0.05, name)


for i, hub in enumerate(ref["hubs"]):
    position(f"Tire{i}", hub)
position("anchor_Seat", ref["SeatAt"])
position("volante_pivote", ref["HelmAt"])


def angle(a, b):
    d = math.degrees(a.rotation_difference(b).angle)
    return min(d, 360 - d)


names = ["KartHelm", "Tire0", "Tire1", "pivote_freno", "pivote_acelerador"]


def rotations():
    return [o[n].matrix_world.to_quaternion() for n in names] + [
        (arm.matrix_world @ bones["head"].matrix).to_quaternion()
    ]


start = rotations()


def grip_indices(side):
    groups = {
        g.index
        for g in mesh.vertex_groups
        if g.name.startswith(("hand", "index", "thumb", "middle", "ring", "pinky"))
        and g.name.endswith("_" + side)
    }
    return [
        v.index
        for v in mesh.data.vertices
        if v.groups and max(v.groups, key=lambda g: g.weight).group in groups
    ]


hands = [grip_indices(k) for k in "lr"]
check(all(hands), "Missing hand weights")
rows = []
contacts = []
wrist = []
for f in range(1, s.frame_end + 1):
    s.frame_set(f)
    row = [angle(a, b) for a, b in zip(start, rotations(), strict=True)]
    rows.append(row)
    if f <= 97:
        for i in (1, 2):
            check(
                abs(row[0] - row[i] * ref["steeringRatio"]) < 0.3,
                f"Steering mismatch for {names[i]} at frame {f}",
            )
        ev = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
        co = np.empty((len(ev.data.vertices), 3), dtype=np.float32)
        ev.data.vertices.foreach_get("co", co.ravel())
        transform = np.array(wheel.matrix_world.inverted() @ ev.matrix_world)
        clear = []
        for group in hands:
            x, y, z = (co[group] @ transform[:3, :3].T + transform[:3, 3]).T
            d = np.hypot(np.hypot(x, z) - ref["rimRadius"] / 100, y + 0.015) - 0.010
            clear.append(float(d.min() * 1000))
        contacts.append(clear)
        wrist.append(np.array(arm.matrix_world @ bones["hand_r"].head))
r = np.array(rows)
check(max(r[-1]) < 0.1, "Return to center")
check(min(r[24, 0], r[72, 0]) > 83 and max(r[[0, 48, 96], 0]) < 0.1, "Steering sweep")
check(
    r[:, 3].max() > 11 and r[:, 4].max() > 13 and r[:, 5].max() > 45,
    "Pedal or look range",
)
check(np.max(contacts) < 3, "Hand lost rim contact")
print(
    "DRIVER_CHECK",
    json.dumps(
        {
            "frames": len(rows),
            "max_degrees": r.max(axis=0).tolist(),
            "min_clearance_mm": np.min(contacts, axis=0).tolist(),
            "last_wrist_step_mm": float(np.linalg.norm(wrist[-1] - wrist[-2]) * 1000),
        }
    ),
)
