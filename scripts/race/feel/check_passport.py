"""Run with python3 check_passport.py. No Unreal, live clock or player files."""
import datetime
import json
import math
from pathlib import Path
import subprocess
import tempfile

here = Path(__file__).resolve().parent
unreal = here.parents[2] / 'unreal'
race = unreal / 'Source/TayeletRacer/Race'
courses = json.loads((unreal / 'Content/Survey/courses.json').read_text())
# Save slots and the daily rotation use array indices, not route names.
expected = 'boardwalk street mixed uman jerusalem haifa rothschild eilat deadsea intercity'
assert [c['id'] for c in courses] == expected.split()
rows = []
for c in courses:
    n = len(c['x'])
    assert n > 1 and c['title']
    for key in ('x', 'y', 'z', 'w', 'o', 'v', *(['r'] if 'r' in c else [])):
        assert len(c[key]) == n and all(map(math.isfinite, c[key])), (c['id'], key)
    rows.append(f"{c['id']} {n}")
    for sample in zip(*(c[key] for key in 'xyzwov')):
        rows.append(' '.join(map(str, sample)))

scratch = Path.home() / 'Cleanup/Tel-Aviv-Tayelet-Racer' / f'{datetime.date.today()}-passport'
scratch.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(dir=scratch) as work:
    out = Path(work)
    (out / 'Misc').mkdir()
    for header in ('FileHelper.h', 'Paths.h'):
        (out / 'Misc' / header).touch()  # In-memory substitutes in passport.cpp.
    # Link the actual sampler without bringing Unreal's JSON loader into the test.
    code = (race / 'Course.cpp').read_text()
    sampler = code[code.index('FSpot FCourse::At('):code.index('float FCourse::Along(')]
    (out / 'sample.inc').write_text('namespace Race {\n' + sampler + '\n}\n')
    for name in ('series', 'passport'):
        binary = out / name
        subprocess.run(['clang++', '-std=c++17', '-Wall', '-Wextra', '-Werror',
                        '-I', here, '-I', race, '-I', out, here / f'{name}.cpp',
                        '-o', binary], check=True)
        subprocess.run([binary], input='\n'.join(rows) if name == 'passport' else '',
                       text=True, check=True)
