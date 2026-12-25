"""Check the full sign footprint against all road segments, including hairpins."""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

root = Path(__file__).resolve().parents[3]
binary = Path(sys.argv[1]).resolve() / 'series'
binary.parent.mkdir(parents=True, exist_ok=True)
subprocess.run(['clang++', '-std=c++17', '-Wall', '-Wextra', '-Werror',
                '-I', str(root / 'unreal/Source/TayeletRacer/Race'),
                str(Path(__file__).with_name('series.cpp')), '-o', str(binary)], check=True)
subprocess.run([binary], check=True)
courses = json.loads((root / 'unreal/Content/Survey/courses.json').read_text())
routes = []
for course in courses:
    xyz = np.column_stack([course[k] for k in 'xyz']).astype('f4').astype(float)
    s = np.r_[0., np.cumsum(np.linalg.norm(np.diff(xyz, axis=0), axis=1), dtype='f4')]
    tangent = np.gradient(xyz, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    routes.append((xyz[:, :2], s, tangent[:, :2], np.asarray(course['w'])))


def stations(half):
    request = ''.join(f'{c} {slot} {s[-1]} {half.get((c, slot), 0)}\n'
                      for c, (_, s, _, _) in enumerate(routes) for slot in range(6))
    output = subprocess.check_output([binary, '--stations'], text=True, input=request)
    for line in output.splitlines():
        c, slot, *data = line.split()
        yield int(c), int(slot), *map(float, data)


half = {(c, slot): np.interp(at, routes[c][1], routes[c][3])
        for c, slot, at, *_ in stations({})}
assert len(half) == 58
minimum = np.inf
for c, slot, at, side, edge, width in stations(half):
    xy, s, tangent, w = routes[c]
    center = np.array([np.interp(at, s, arr) for arr in xy.T])
    forward = np.array([np.interp(at, s, arr) for arr in tangent.T])
    forward /= np.linalg.norm(forward)
    right = np.array([-forward[1], forward[0]])
    # Enclose the full frame, support and concrete base in one rectangle.
    # The nearest point on it to each road sample must clear the barrier.
    rel = xy - center
    across = (rel @ right) * side
    dx = np.maximum(0, np.abs(rel @ forward - .15) - .34)
    dy = np.maximum(0, np.abs(across - (edge + width / 2)) - width / 2)
    gap = np.hypot(dx, dy) - w
    # At most half a sample interval can separate a point from its nearest
    # sample. Subdivide nearby segments to bound the error below 3 cm.
    nearby = np.flatnonzero(np.minimum(gap[1:], gap[:-1]) < 1 + np.diff(s))
    for i in nearby:
        t = np.linspace(0, 1, int(np.ceil((s[i+1] - s[i]) / .04)) + 1)
        p = rel[i] + t[:, None] * (rel[i+1] - rel[i])
        dx = np.maximum(0, np.abs(p @ forward - .15) - .34)
        dy = np.maximum(0, np.abs((p @ right) * side - (edge + width / 2)) - width / 2)
        clearance = np.min(np.hypot(dx, dy) - (w[i] + t * (w[i+1] - w[i])))
        assert clearance > .50, (courses[c]['id'], slot, i, clearance)
        minimum = min(minimum, clearance)
print(f'{len(half)} boards on {len(routes)} courses. Minimum sampled clearance {minimum:.3f} m.')
