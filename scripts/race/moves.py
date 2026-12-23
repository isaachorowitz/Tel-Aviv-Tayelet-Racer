"""Street furniture that stands in the racing lane, moved clear of it or left out. Used by bake_race.py and clear_check.py, so the check sees what the map gets."""
import json,pathlib
MOVES=json.loads((pathlib.Path(__file__).resolve().parents[2]/'world/race/moves.json').read_text())
def fix(r,name,x,y,put):
    for m in MOVES:
        if m['name']==name and abs(m['at'][0]-x)<.3 and abs(m['at'][1]-y)<.3:
            m['used']=True
            if m['by'] is None: return None
            put(m['by'])
    return r
def apply(level,track):
    def row(r):
        def put(b): r[1]+=b[0];r[2]+=b[1]
        return fix(r,r[0],r[1],r[2],put)
    for c in level['cells']: c['instances']=[r for r in c['instances'] if row(r)]
    level['art']=[r for r in level['art'] if row(r)]
    for r in track.get('landmarks',[]):
        def put(b,r=r): r['origin']=[r['origin'][0]+b[0],r['origin'][1]+b[1],r['origin'][2]]
        fix(r,r['name'],*r['origin'][:2],put)
    lost=[m['name'] for m in MOVES if not m.get('used')]
    if lost: raise SystemExit('moves.json names things that are not there: %s'%lost)
