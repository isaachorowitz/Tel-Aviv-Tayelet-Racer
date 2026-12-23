"""Choose every tile, art part and prop for the race level. Drops props standing in either racing lane."""
import json,collections,numpy as np
from scipy.spatial import cKDTree
from pathlib import Path
from seaside import settle
R=Path(__file__).resolve().parents[1]
s=json.load(open(R/'world/unreal/scene.json'));d=json.load(open(R/'world/frishman/district.json'))['blocks'];art=json.load(open(R/'world/frishman/art.json'))
LANES=[]
for c in json.load(open(R/'world/race/courses.json')):
    q=np.c_[c['x'],c['y']];t=np.linspace(0,len(q)-1,len(q)*4);q=np.c_[np.interp(t,range(len(q)),q[:,0]),np.interp(t,range(len(q)),q[:,1])];LANES.append((cKDTree(q),np.interp(t,range(len(c['w'])),c['w'])))
props={r['name']:r for r in s['props']}
props|={p['name']:p for p in art['parts'] if p.get('prop')}
for t in d.values():
    for m in t['meshes']:
        if m.get('replacement'): props[m['name']]=m
cells=[];far=[];drop=collections.Counter();keep=collections.Counter()
def clear(r):
    n,x,y=r[0],r[1],r[2]
    for k,w in LANES:
        a,i=k.query((x,y))
        if a<w[i]+.95: return False
    return True
def rows(inst):
    out=[]
    for r in inst:
        if clear(r):
            if len(r)>3: z=float(settle(r[1],r[2],r[3]));r[3]=z if abs(z-r[3])<6 else r[3]
            out.append(r);keep[r[0]]+=1
        else: drop[r[0]]+=1
    return out
for t in s['blocks']:
    a,b=map(int,t['key'].split('_'))
    if -7<=a<=1 and -9<=b<=9:
        q=d.get(t['key'],t);cells.append(dict(key=t['key'],meshes=q['meshes'],instances=rows(q['instances'])))
    else:
        # Jaffa's hill, church and clock tower close every view south, so the skyline keeps its buildings.
        jaffa=-12<=a<=-4 and 8<=b<=14
        far+=[m for m in t['meshes'] if m['name'].endswith(('_Horizon','_Sea')+(('_Shell','_Front','_Trim','_Land','_Edge','_Boardwalk','_Landmark') if jaffa else ()))]
out=dict(cells=cells,far=far,parts=[p for p in art['parts'] if not p.get('prop') and not p['name'].startswith('F_Yafa')],
    art=rows(art['instances']),props=props)
(R/'world/race').mkdir(exist_ok=True)
json.dump(out,open(R/'world/race/level.json','w'))
print('cells',len(cells),'far',len(far),'parts',len(out['parts']));print('dropped',dict(drop));print('kept',dict(keep.most_common(80)))
