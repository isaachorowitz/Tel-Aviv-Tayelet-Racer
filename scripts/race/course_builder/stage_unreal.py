"""Prepare a fresh, independent copy for the optional Unreal driving preview."""

import argparse
import json
import math
import re
import shutil
import struct
from bisect import bisect_left, bisect_right
from itertools import accumulate
from pathlib import Path

import course
import road

HERE = Path(__file__).resolve().parent


def tlv(vertices, faces):
    """CityBuilder.cpp reads centimeters and reverses the winding on import."""
    data = bytearray(struct.pack("<4sI", b"TLV1", len(faces)))
    for a, b, c in faces:
        tri = [vertices[i] for i in (a, c, b)]
        data.extend(
            struct.pack(
                "<15f12Bi",
                *(100 * t for p in tri for t in p),
                *(t for p in tri for t in p[:2]),
                *([255] * 12),
                0,
            )
        )
    return data


def gates(row):
    """Match the solo grid and finish offsets in RaceMode.cpp."""
    pts = list(zip(row["x"], row["y"], row["z"]))
    lengths = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    result = []
    for label, distance in [("Start", 8), ("Finish", sum(lengths) - 26)]:
        for i, length in enumerate(lengths):
            if distance > length:
                distance -= length
                continue
            t = distance / length
            a, b = pts[i : i + 2]
            x, y, z = [u + t * (v - u) for u, v in zip(a, b)]
            width = row["w"][i] * (1 - t) + row["w"][i + 1] * t
            yaw = math.atan2(b[1] - a[1], b[0] - a[0])
            result.append([label, x, y, z, width, yaw])
            break
    return result


def places(folder, row, landmarks=None):
    """Match named route vertices to the sampled 3D row, keeping crossings in route order."""
    route = folder / "route.geojson"
    audit = folder / "validation.json"
    if not route.exists() and landmarks is None:
        return []
    coords, props = course.find_line(json.loads(route.read_text(encoding="utf-8")))
    names = {}
    if audit.exists():
        for stop in json.loads(audit.read_text(encoding="utf-8")).get(
            "checkpoints", []
        ):
            name = stop["name"].strip()
            if name and not re.fullmatch(r"(Vertex|Node) [0-9]+", name):
                names[stop["vertex"]] = name
    if landmarks is not None:
        nodes = props.get("osm_nodes", [])
        for mark in json.loads(landmarks.read_text(encoding="utf-8")):
            node = mark["osm_node"]
            if type(node) != int or len(nodes) != len(coords) or nodes.count(node) != 1:
                raise ValueError(f"expected a unique route node: {node}")
            i = nodes.index(node)
            if (
                not isinstance(mark["name"], str)
                or not mark["name"].strip()
                or i in names
            ):
                raise ValueError(f"missing or duplicate landmark at vertex {i}")
            names[i] = mark["name"].strip()
    if not names:
        return []
    positions = course.read_positions(coords, keep_repeats=True)
    src = course.project(positions, coords[0][:2], 0)
    axis = list(zip(row["x"], row["y"], row["z"]))

    def distances(points):
        return list(accumulate(map(math.dist, points, points[1:]), initial=0.0))

    line = distances([p[:2] for p in src])
    path = distances(axis)
    result = []
    for i, name in sorted(names.items()):
        x, y, _ = src[i]
        target = (axis[0][0] + x, axis[0][1] + y)
        expected = line[i] / line[-1] * path[-1]
        window = max(30, path[-1] * 0.03)
        candidates = range(
            bisect_left(path, expected - window), bisect_right(path, expected + window)
        )
        k = min(candidates, key=lambda j: math.dist(axis[j][:2], target))
        if math.dist(axis[k][:2], target) > max(10, row["w"][k] * 2) or (
            result and path[k] <= result[-1][0]
        ):
            raise ValueError(f"check landmark position or order at vertex {i}")
        result.append([path[k], name])
    return result


def stage(folder, dest, landmarks=None):
    src = HERE.parents[2] / "unreal"
    if src in dest.resolve().parents:
        raise ValueError("choose a fresh directory outside unreal/")
    row = json.loads((folder / "course.json").read_text(encoding="utf-8"))
    course.check_row(row)
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", row["id"]):
        raise ValueError("use a simple course id")
    rows = json.loads((src / "Content/Survey/courses.json").read_text(encoding="utf-8"))
    if any(r["id"].lower() == row["id"].lower() for r in rows):
        raise ValueError("course id already exists")
    vertices, faces = road.mesh(row)
    audit = road.inspect_road(row, vertices, faces)
    if audit["errors"] or audit["axis"]["length"] < 50:
        raise ValueError(f"need a clean mesh and at least 50 m: {audit['errors']}")
    for warning in audit["warnings"]:
        print(warning)
    labels = places(folder, row, landmarks)
    if labels:
        row["places"] = labels
    rows.append(row)
    data = tlv(vertices, faces)
    dest.mkdir(parents=True, exist_ok=False)
    project = dest / "unreal"
    for name in ("Source", "Config", "Build", "Shaders"):
        shutil.copytree(src / name, project / name)
    shutil.copy2(src / "TayeletRacer.uproject", project)
    module = project / "Source/TayeletRacer"
    shutil.copy2(HERE / "PreviewMode.h", module)
    mode = (HERE / "PreviewMode.cpp").read_text(encoding="utf-8")
    (module / "PreviewMode.cpp").write_text(
        mode.replace("COURSE_ID_HERE", row["id"]), encoding="utf-8"
    )
    engine = project / "Config/DefaultEngine.ini"
    settings = engine.read_text(encoding="utf-8")
    key = "GlobalDefaultGameMode=/Script/TayeletRacer.RaceMode"
    if settings.count(key) != 1:
        raise ValueError("unexpected game mode in DefaultEngine.ini")
    engine.write_text(
        settings.replace(key, "GlobalDefaultGameMode=/Script/TayeletRacer.PreviewMode"),
        encoding="utf-8",
    )
    survey = project / "Content/Survey"
    survey.mkdir(parents=True)
    shutil.copy2(src / "Content/Survey/traffic.json", survey)
    (survey / "courses.json").write_text(
        json.dumps(rows, allow_nan=False), encoding="utf-8"
    )
    (dest / "preview.json").write_text(
        json.dumps({"id": row["id"], "gates": gates(row)}), encoding="utf-8"
    )
    shutil.copy2(HERE / "drive_preview.sh", dest)
    (dest / "road.tlv").write_bytes(data)
    shutil.copy2(HERE / "bake_preview.py", dest)
    if (folder / "ATTRIBUTION.txt").is_file():
        shutil.copy2(folder / "ATTRIBUTION.txt", dest)
    (dest / "scripts").mkdir()
    shutil.copy2(HERE.parents[1] / "ue.sh", dest / "scripts/ue.sh")
    print(dest, row["id"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--landmarks", type=Path)
    args = parser.parse_args()
    stage(args.folder, args.dest, args.landmarks)
