"""Build the static reference kart in a fresh Blender background process.

In: output directory after --. Out: kart.glb, local component GLBs and kart.blend.
"""

import math
import os
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

if not bpy.app.background or "--" not in sys.argv:
    raise RuntimeError("Run in background with -- OUTPUT")
OUT = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
if any(OUT.iterdir()):
    raise FileExistsError("Use an empty output directory")
# ---- Kart.cpp / KartSim.h (commit 68e7322) -------------------------------------------------------------
HELM_AT = np.array([27.0, -1.0, 57.0])
HELM_TILT = -38.0
SEAT_AT = np.array([-15.0, -1.0, 29.0])
TOPPER_AT = np.array([-66.0, 0.0, 50.0])
FINE_AT = np.array([64.0, 0.0, 47.0])
EYE = np.array([-34.0, -4.0, 92.0])
ROUND = 14.5
RIM_PLANE = -1.5  # grip radius and rim plane in the helm's local X
FRONT, REAR, TRACK_F, TRACK_R, RAD_F, RAD_R, CENTRE = (
    60.0,
    45.0,
    55.0,
    61.0,
    13.5,
    15.0,
    27.0,
)
WIDTH_F, WIDTH_R = 12.5, 20.5  # StockWidth in AKart::Dress
LOCK = 0.47
INNER = 1.10
HELM_RATIO = 3.1  # KartSim: inner front wheel turns Lock * 1.10
DROP = (-2.5, 5.0)  # KartSim: wheel Drop clamp in cm (positive = hub up)
HUBS = [
    (FRONT, -TRACK_F, RAD_F),
    (FRONT, TRACK_F, RAD_F),
    (-REAR, -TRACK_R, RAD_R),
    (-REAR, TRACK_R, RAD_R),
]  # Tire0..3; odd = right

C = np.array(
    [[0.0, 1, 0], [1, 0, 0], [0, 0, 1]]
)  # Unreal axes <-> Blender axes (a reflection, so C @ C = I)


def ue_to_bl(p):
    return (C @ np.asarray(p, float).T).T * 0.01


def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def frotator_pitch(deg):
    """FRotator(Pitch, 0, 0).Quaternion() as a matrix in Unreal's left-handed frame: +pitch lifts +X toward +Z."""
    a = math.radians(deg)
    return np.array(
        [[math.cos(a), 0, -math.sin(a)], [0, 1, 0], [math.sin(a), 0, math.cos(a)]]
    )


def fquat_axis(axis, ang):
    """FQuat(axis, ang) applied to vectors in Unreal coordinates. Unreal is left-handed, so in the right-handed
    Blender mirror the same rotation has the opposite angle about the mirrored axis."""
    axis = np.asarray(axis, float)
    axis = axis / np.linalg.norm(axis)
    a = C @ axis
    return C @ np.array(Matrix.Rotation(-ang, 3, Vector(a))) @ C


HELM_R = frotator_pitch(HELM_TILT)


def helm_frame(angle=0.0):
    return HELM_R @ fquat_axis(
        (1, 0, 0), angle
    )  # Column * FQuat(X, Angle), Kart.cpp:215


# ---- materials -----------------------------------------------------------------------------------------
MATS = {  # name: base colour (linear), roughness, metallic. M_Paint and M_Trim are the racer-colour slots.
    "M_Paint": ((0.02, 0.30, 0.36), 0.35, 0.0),
    "M_Trim": ((1.0, 0.32, 0.04), 0.4, 0.0),
    "M_Metal": ((0.45, 0.46, 0.48), 0.35, 0.9),
    "M_Dark": ((0.035, 0.037, 0.042), 0.6, 0.0),
    "M_Rubber": ((0.018, 0.018, 0.02), 0.85, 0.0),
    "M_Seat": ((0.02, 0.03, 0.07), 0.7, 0.0),
    "M_Rim": ((0.62, 0.63, 0.66), 0.3, 0.9),
    "M_Pedal": ((0.55, 0.56, 0.58), 0.4, 0.8),
    "M_Mark": ((0.9, 0.9, 0.86), 0.5, 0.0),
    "M_Test": ((0.9, 0.75, 0.05), 0.45, 0.0),
}


def material(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    col, rough, metal = MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    m.diffuse_color = (*col, 1)
    return m


# ---- primitives in Unreal centimetres: each returns (V (n,3), faces) ------------------------------------
def from_bm(bm):
    V = np.array([v.co[:] for v in bm.verts])
    F = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    return V, F


def box(c, h, R=None, bevel=0.0, segs=2):
    if R is None:
        R = np.eye(3)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    for v in bm.verts:
        v.co = Vector(np.array(v.co) * h)
    if bevel > 0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges) + list(bm.verts),
            offset=min(bevel, 0.98 * min(h)),
            segments=segs,
            affect="EDGES",
            profile=0.5,
        )
    bm.verts.index_update()
    V, F = from_bm(bm)
    return V @ np.asarray(R).T + c, F


def hexa(pts, bevel=0.0, segs=2):
    """Eight corners: rear face (x0) then front face (x1), each ordered (-y,-z), (+y,-z), (+y,+z), (-y,+z)."""
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in pts]
    for q in (
        (0, 3, 2, 1),
        (4, 5, 6, 7),
        (0, 1, 5, 4),
        (1, 2, 6, 5),
        (2, 3, 7, 6),
        (3, 0, 4, 7),
    ):
        bm.faces.new([vs[i] for i in q])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges) + list(bm.verts),
            offset=bevel,
            segments=segs,
            affect="EDGES",
            profile=0.5,
        )
    bm.verts.index_update()
    return from_bm(bm)


def frame(axis):
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    t = np.array([0, 0, 1.0]) if abs(a[2]) < 0.9 else np.array([1.0, 0, 0])
    u = np.cross(a, t)
    u /= np.linalg.norm(u)
    return a, u, np.cross(a, u)


def tube(p0, p1, r, n=14, caps=True):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    _a, u, w = frame(p1 - p0)
    ring = [
        np.cos(t) * u + np.sin(t) * w
        for t in np.linspace(0, 2 * np.pi, n, endpoint=False)
    ]
    V = [p0 + r * d for d in ring] + [p1 + r * d for d in ring]
    F = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    if caps:
        F += [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    return np.array(V), F


def path(points, r, n=14):
    parts = [tube(points[i], points[i + 1], r, n) for i in range(len(points) - 1)]
    parts += [ball(p, r * 1.02, n) for p in points[1:-1]]
    return join(parts)


def ball(c, r, n=12):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=n, v_segments=max(6, n // 2), radius=r)
    V, F = from_bm(bm)
    return V + c, F


def torus(c, axis, R, r, n1=48, n2=12):
    a, u, w = frame(axis)
    V = []
    for i in range(n1):
        t = 2 * np.pi * i / n1
        d = np.cos(t) * u + np.sin(t) * w
        for j in range(n2):
            s = 2 * np.pi * j / n2
            V.append(np.asarray(c) + d * (R + r * np.cos(s)) + a * r * np.sin(s))
    F = [
        (
            i * n2 + j,
            i * n2 + (j + 1) % n2,
            ((i + 1) % n1) * n2 + (j + 1) % n2,
            ((i + 1) % n1) * n2 + j,
        )
        for i in range(n1)
        for j in range(n2)
    ]
    return np.array(V), F


def revolve(profile, n=40):
    """Closed (radius, y) loop turned about the local Y axis (the wheel axle)."""
    m = len(profile)
    V = []
    for i in range(n):
        t = 2 * np.pi * i / n
        for r, y in profile:
            V.append((r * math.cos(t), y, r * math.sin(t)))
    F = [
        (
            i * m + j,
            i * m + (j + 1) % m,
            ((i + 1) % n) * m + (j + 1) % m,
            ((i + 1) % n) * m + j,
        )
        for i in range(n)
        for j in range(m)
    ]
    return np.array(V), F


def join(parts):
    V, F, o = [], [], 0
    for v, f in parts:
        V.append(np.asarray(v))
        F += [tuple(i + o for i in q) for q in f]
        o += len(v)
    return np.concatenate(V), F


# ---- parts -----------------------------------------------------------------------------------------------
class Part:
    def __init__(self, name, R=None, t=(0, 0, 0)):
        if R is None:
            R = np.eye(3)
        self.name, self.R, self.t, self.pieces = (
            name,
            np.asarray(R, float),
            np.asarray(t, float),
            [],
        )

    def add(self, mat, geo):
        self.pieces.append((mat, geo))
        return self


def build_body():
    b = Part("KartBody")
    M, P, T, D, S = "M_Metal", "M_Paint", "M_Trim", "M_Dark", "M_Seat"
    # Frame: 32 mm tube. The main rails stay inside |y| 23, clear of the steered front wheels (sweep radius 14.9 cm).
    for s in (-1, 1):
        b.add(
            M,
            path(
                [
                    (-58, s * 21, 6.5),
                    (36, s * 21, 6.5),
                    (78, s * 15, 6.5),
                    (94, s * 11, 9.5),
                ],
                1.6,
            ),
        )  # flat under the heels
        b.add(
            M,
            path(
                [
                    (-26, s * 21, 6.5),
                    (-24, s * 31, 7.5),
                    (40, s * 31, 7.5),
                    (44, s * 21, 6.5),
                ],
                1.4,
            ),
        )  # side pod carriers
        b.add(M, path([(52, s * 20, 7), (60, s * 33, 10)], 1.6))  # front stub arm
        b.add(M, tube((60, s * 35.5, 5.5), (60, s * 35.5, 21.5), 1.8))  # kingpin
        b.add(M, tube((60, s * 35.5, 13.5), (60, s * 38.5, 13.5), 1.2))  # spindle boss
        b.add(
            M, path([(-45, s * 21, 6.5), (-45, s * 23, 15)], 1.4)
        )  # rear bearing hangers
        b.add(M, path([(-45, s * 38, 8.5), (-45, s * 38, 15)], 1.4))
        b.add(
            M, path([(-30, s * 12, 40), (-40, s * 18, 22), (-44, s * 21, 6.5)], 1.2)
        )  # seat stays
    for x, w in ((-58, 21), (-20, 21), (36, 21), (78, 15)):
        b.add(M, tube((x, -w, 6.5), (x, w, 6.5), 1.5))
    b.add(
        M, tube((-45, -48.5, 15), (-45, 48.5, 15), 2.5)
    )  # rear axle (fixed on the body here)
    b.add(M, tube((-45, -40, 15), (-45, -38, 15), 4.2))  # bearing carriers
    b.add(M, tube((-45, 38, 15), (-45, 40, 15), 4.2))
    b.add(
        D, box((15, 0, 5.25), (70, 19, 0.75), bevel=0.5)
    )  # floor tray, bottom at 4.5 cm
    # Seat: low bucket for DUMMY 01 at 1.70 m. Cushion top at 12 cm, back 12.5 cm behind the pelvis, sides at +-21.5.
    b.add(S, box((-11.5, -1, 9), (11.5, 16.5, 3), bevel=1.2))
    up = np.array([-math.sin(math.radians(17)), 0, math.cos(math.radians(17))])
    fw = np.array([math.cos(math.radians(17)), 0, math.sin(math.radians(17))])
    face = np.array([SEAT_AT[0] - 12.5, SEAT_AT[1], SEAT_AT[2]])
    R = np.stack([fw, [0, 1, 0], up], 1)
    b.add(
        S, box(face - fw * 0.8 + up * 9.0, (0.8, 18, 27), R, bevel=0.6)
    )  # backrest, reclined 17 degrees
    for s in (-1, 1):
        b.add(S, box((-14, -1 + s * 22.1, 22), (14, 0.6, 11), bevel=0.5))  # side wings
        b.add(S, box((-26.5, -1 + s * 22.1, 40), (5.5, 0.6, 10), R, bevel=0.5))
    # Side pods with number discs, nose, front panel.
    for s in (-1, 1):
        b.add(P, box((8, s * 42, 13.5), (34, 9.5, 6.5), bevel=4, segs=3))
        b.add("M_Mark", tube((10, s * 51.3, 13.5), (10, s * 51.9, 13.5), 5.5, 24))
    b.add(
        P,
        hexa(
            [
                (76, -26, 6),
                (76, 26, 6),
                (76, 26, 24),
                (76, -26, 24),
                (101, -21, 7),
                (101, 21, 7),
                (101, 21, 14),
                (101, -21, 14),
            ],
            bevel=3,
        ),
    )
    b.add(
        T,
        hexa(
            [
                (77, -24.5, 22.5),
                (77, 24.5, 22.5),
                (77, 24.5, 25.5),
                (77, -24.5, 25.5),
                (99, -20, 12.5),
                (99, 20, 12.5),
                (99, 20, 15.5),
                (99, -20, 15.5),
            ],
            bevel=1,
        ),
    )
    pn = np.array(
        [math.sin(math.radians(19)), 0, math.cos(math.radians(19))]
    )  # front panel leaning back 19 degrees
    Rp = np.stack([np.cross([0, 1, 0], pn) * -1, [0, 1, 0], pn], 1)
    Rp = np.stack(
        [
            np.array([math.cos(math.radians(19)), 0, -math.sin(math.radians(19))]),
            [0, 1, 0],
            [math.sin(math.radians(19)), 0, math.cos(math.radians(19))],
        ],
        1,
    )
    b.add(P, box((80, 0, 30), (0.8, 16, 15.5), Rp, bevel=0.6))
    b.add(
        "M_Mark", tube((79.0, 0, 33), (78.6, 0, 33), 7.5, 28)
    )  # number disc on the front panel
    b.add(M, path([(81, -15, 16), (84, -18, 8.5)], 1.0))
    b.add(M, path([(81, 15, 16), (84, 18, 8.5)], 1.0))
    # Steering column bearing, coaxial with the helm column (helm local x 29..33) and strut to the front panel.
    a = HELM_R @ np.array([1.0, 0, 0])
    zc = HELM_R @ np.array([0, 0, 1.0])
    b.add(M, tube(HELM_AT + a * 29, HELM_AT + a * 33, 2.6, 18, caps=False))
    b.add(M, tube(HELM_AT + a * 29, HELM_AT + a * 33, 1.6, 18, caps=False))
    b.add(M, torus(HELM_AT + a * 29, a, 2.1, 0.5, 18, 6))
    b.add(M, torus(HELM_AT + a * 33, a, 2.1, 0.5, 18, 6))
    top = HELM_AT + a * 31 + zc * 2.5
    b.add(M, path([top, (78.5, -1, top[2] + 1.5)], 1.1))
    # Pedals (pose measured for DUMMY 01 at 1.70 m), with arms down to the floor.
    Dm = np.diag([1.0, -1, 1])  # sentado frame (Y left) -> Unreal
    for s, c, Rs in (
        (
            -1,
            (69.86, -18.73, 20.65),
            [[-0.93, -0.35, 0.06], [-0.16, 0.24, -0.96], [0.32, -0.90, -0.28]],
        ),
        (
            1,
            (69.86, 16.73, 20.65),
            [[-0.93, -0.35, -0.06], [0.16, -0.24, -0.96], [0.32, -0.90, 0.28]],
        ),
    ):
        Rb = Dm @ np.array(Rs) @ Dm
        Rb = Rb / np.linalg.norm(Rb, axis=0)
        b.add(
            "M_Pedal", box(np.array(c), (0.6, 6, 4), Rb, bevel=0.25)
        )  # same plate as the measured pose
        foot = np.array(c) + np.array([1.2, 0, 0])
        b.add(M, path([foot, (c[0] + 3, c[1], 9.5)], 0.9))
        b.add(M, tube((c[0] + 3, c[1] - 3, 8), (c[0] + 3, c[1] + 3, 8), 1.4))
    # Fuel tank between the shins, engine on the right, exhaust, sprocket, brake disc.
    b.add("M_Mark", box((24, -1, 10), (9, 7, 4.5), bevel=3, segs=3))
    b.add(D, tube((27, -1, 14), (27, -1, 15.6), 2.2))
    b.add(D, box((-31, 36, 20), (8, 5.5, 8), bevel=1.5))
    for k in range(5):
        b.add(M, box((-31, 36, 28.6 + k * 1.3), (7.2, 5.0, 0.35)))
    b.add(M, tube((-22.5, 36, 22), (-15, 36, 22), 3.2))
    b.add(D, tube((-15, 36, 22), (-8, 36, 22), 4.6))  # carburettor, intake
    b.add(M, path([(-31, 41.6, 20), (-33, 44, 26), (-44, 44, 33), (-54, 41, 34)], 1.8))
    b.add(M, tube((-54, 41, 34), (-72, 41, 34), 5.2, 20))
    b.add(D, tube((-72, 41, 34), (-75, 41, 34), 2.0))
    b.add(D, tube((-45, 27, 15), (-45, 28.2, 15), 8.5, 28))
    b.add(D, path([(-45, 27.6, 23.4), (-31, 30.5, 20)], 0.6))
    b.add(M, tube((-45, -28.8, 15), (-45, -27.8, 15), 9.0, 28))
    b.add(D, box((-45, -28.3, 25.5), (2.5, 1.6, 1.8), bevel=0.5))
    return b


def build_bumper():
    b = Part("KartBumper")
    M, P = "M_Metal", "M_Paint"
    for s in (-1, 1):
        b.add(M, path([(-58, s * 21, 6.5), (-64, s * 30, 11), (-68, s * 30, 11)], 1.4))
        b.add(M, path([(94, s * 11, 9.5), (103, s * 16, 8), (103, s * 16, 15)], 1.4))
    b.add(M, path([(-68, -30, 11), (-68, 30, 11)], 1.4))
    b.add(M, path([(103, -16, 8), (103, 16, 8)], 1.4))
    b.add(M, path([(103, -16, 15), (103, 16, 15)], 1.4))
    b.add(P, box((-72.5, 0, 16), (3.5, 42, 6.5), bevel=2.5, segs=3))
    b.add("M_Trim", box((-76.1, 0, 16), (0.2, 30, 1.6)))
    return b


def build_helm():
    """Local frame of the Helm component: column along +X, rim in the YZ plane at x = -1.5, grip angle 0 at +Z."""
    b = Part("KartHelm", helm_frame(0.0), HELM_AT)
    b.add("M_Dark", torus((RIM_PLANE, 0, 0), (1, 0, 0), ROUND, 1.0, 56, 12))
    b.add("M_Metal", tube((-0.6, 0, 0), (2.6, 0, 0), 4.5, 24))
    b.add("M_Trim", tube((-1.4, 0, 0), (-0.6, 0, 0), 3.2, 24))
    for g in (-148, 148, 180):  # hands cover about 30-130 degrees each side at centre
        t = math.radians(g)
        d = np.array([0, math.sin(t), math.cos(t)])
        w = np.array([0, math.cos(t), -math.sin(t)])
        b.add(
            "M_Metal",
            box(
                (-0.8, 0, 0) + d * 9.2,
                (0.4, 1.6, 5.4),
                np.stack([[1, 0, 0], w, d], 1),
                bevel=0.2,
            ),
        )
    b.add(
        "M_Trim", box((RIM_PLANE, 0, ROUND), (1.25, 1.0, 1.25), bevel=0.3)
    )  # top-centre mark
    b.add("M_Metal", tube((1.0, 0, 0), (36.0, 0, 0), 1.05, 14))
    return b


def build_tire(front):
    """Local frame of KartTireF/R: axle along Y, dish facing +Y (the right side), as Kart.cpp expects."""
    R, W = (RAD_F, WIDTH_F) if front else (RAD_R, WIDTH_R)
    h = W / 2
    rr = 6.6
    b = Part("KartTireF" if front else "KartTireR")
    b.add(
        "M_Rubber",
        revolve(
            [
                (rr + 0.3, -h + 0.6),
                (R - 2.2, -h),
                (R - 0.5, -h + 1.1),
                (R, -h + 2.6),
                (R, h - 2.6),
                (R - 0.5, h - 1.1),
                (R - 2.2, h),
                (rr + 0.3, h - 0.6),
                (rr + 0.3, -h + 0.6),
            ][:-1],
            48,
        ),
    )
    b.add(
        "M_Rim",
        revolve(
            [
                (1.8, h - 3.4),
                (rr - 1.0, h - 2.4),
                (rr + 0.8, h - 0.2),
                (rr + 0.8, h - 1.1),
                (rr + 0.2, h - 1.3),
                (rr + 0.2, -h + 1.3),
                (rr + 0.8, -h + 1.1),
                (rr + 0.8, -h + 0.2),
                (rr - 0.6, -h + 0.7),
                (rr - 0.6, h - 3.0),
                (1.8, h - 4.2),
            ],
            32,
        ),
    )
    b.add("M_Metal", tube((0, -h + 1.0, 0), (0, h - 2.6, 0), 2.6, 18))
    for k in range(3):
        t = 2 * np.pi * k / 3
        b.add(
            "M_Metal",
            tube(
                (3.6 * math.cos(t), h - 3.2, 3.6 * math.sin(t)),
                (3.6 * math.cos(t), h - 2.4, 3.6 * math.sin(t)),
                0.7,
                8,
            ),
        )
    b.add(
        "M_Test", box((0, h - 0.35, R - 2.6), (1.4, 0.4, 1.6), bevel=0.2)
    )  # sidewall roll marker
    b.add(
        "M_Metal", tube((rr - 1.6, h - 2.8, 0), (rr - 1.6, h - 0.6, 0), 0.35, 6)
    )  # valve
    return b


def tire_parts():
    out = []
    for i, (x, y, r) in enumerate(HUBS):
        t = build_tire(i < 2)
        t.name = f"Tire{i}"
        t.t = np.array([x, y, r])
        t.R = (
            np.eye(3) if i & 1 else rot_z(math.pi)
        )  # Kart.cpp:338: left wheels turned 180 degrees about Z
        out.append(t)
    return out


# ---- Blender objects -------------------------------------------------------------------------------------
def make_object(part, coll, mesh_name=None):
    V, F, mats = [], [], []
    order = []
    for mat, (v, f) in part.pieces:
        if mat not in order:
            order.append(mat)
        o = sum(len(x) for x in V)
        V.append(np.asarray(v))
        F += [tuple(i + o for i in q) for q in f]
        mats += [order.index(mat)] * len(f)
    V = ue_to_bl(np.concatenate(V))
    me = bpy.data.meshes.new(mesh_name or part.name)
    me.from_pydata(V.tolist(), [], [q[::-1] for q in F])
    me.update()
    for m in order:
        me.materials.append(material(m))
    me.polygons.foreach_set("material_index", mats)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(part.name, me)
    coll.objects.link(ob)
    W = np.eye(4)
    W[:3, :3] = C @ part.R @ C
    W[:3, 3] = ue_to_bl(part.t)
    ob.matrix_world = Matrix(W.tolist())
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    with bpy.context.temp_override(
        object=ob, selected_editable_objects=[ob], active_object=ob
    ):
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    return ob


def empty(name, coll, t, R=None, size=0.05):
    if R is None:
        R = np.eye(3)
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "ARROWS"
    e.empty_display_size = size
    coll.objects.link(e)
    W = np.eye(4)
    W[:3, :3] = C @ R @ C
    W[:3, 3] = ue_to_bl(t)
    e.matrix_world = Matrix(W.tolist())
    return e


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


clear()
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
kart = bpy.data.collections.new("kart")
scene.collection.children.link(kart)
body, bumper, helm = (
    make_object(build_body(), kart),
    make_object(build_bumper(), kart),
    make_object(build_helm(), kart),
)
tires = [
    make_object(t, kart, "KartTireF" if i < 2 else "KartTireR")
    for i, t in enumerate(tire_parts())
]
for i in (1, 3):
    tires[i].data = tires[i - 1].data  # one mesh per axle, as in Unreal
for n, t, R in (
    ("anchor_Seat", SEAT_AT, np.eye(3)),
    ("anchor_Helm", HELM_AT, HELM_R),
    ("anchor_Topper", TOPPER_AT, np.eye(3)),
    ("anchor_Fine", FINE_AT, np.eye(3)),
    ("anchor_Eye", EYE, np.eye(3)),
):
    empty(n, kart, t, R)
PARTS = [body, bumper, helm] + tires


# ---- export ---------------------------------------------------------------------------------------------
def select_only(objs):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def export(path, objs):
    select_only(objs)
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_materials="EXPORT",
        export_extras=False,
        export_animations=False,
    )


export(
    os.path.join(OUT, "kart.glb"),
    PARTS + [o for o in kart.objects if o.type == "EMPTY"],
)
parts_dir = os.path.join(OUT, "parts")
os.makedirs(parts_dir, exist_ok=True)


def export_local(ob, name):
    """One part in its own component frame (the frame Kart.cpp sets with SetRelativeLocationAndRotation)."""
    keep = ob.matrix_world.copy()
    ob.matrix_world = Matrix.Identity(4)
    bpy.context.view_layer.update()
    export(os.path.join(parts_dir, name + ".glb"), [ob])
    ob.matrix_world = keep
    bpy.context.view_layer.update()


for ob, name in (
    (body, "KartBody"),
    (bumper, "KartBumper"),
    (helm, "KartHelm"),
    (tires[1], "KartTireF"),
    (tires[3], "KartTireR"),
):
    export_local(ob, name)

bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "kart.blend"), compress=True)
