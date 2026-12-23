"""Take the city's generic blocks out from under the modelled landmarks, and list the landmarks for import and placement.
In: world/race/landmarks/{north,south}.json, world/race/level.json, track.json. Out: X_ meshes, track.json, landmarks/clear.json, manifest parts. Run after track.py."""
import json,pathlib,glob,struct,numpy as np
from concurrent.futures import ThreadPoolExecutor
from matplotlib.path import Path as MP
R=pathlib.Path(__file__).resolve().parents[2];W=R/'world/race/world';A=R/'world/race/art';FACE=np.dtype([('p','<f4',(3,3)),('uv','<f4',(3,2)),('c','u1',(3,4)),('s','<i4')])
B={b['id']:np.array(b['p']).reshape(-1,2) for f in glob.glob(str(R/'world/chunks/*.json')) for b in json.load(open(f))['buildings']}
def grow(p,d=1.3):
    """Push an outline out by d metres."""
    a=np.sum(p[:,0]*np.roll(p[:,1],-1)-np.roll(p[:,0],-1)*p[:,1]);q=p if a>0 else p[::-1];e=np.roll(q,-1,0)-q;L=np.linalg.norm(e,axis=1);k=L>.02;q=q[k];e=np.roll(q,-1,0)-q;e/=np.linalg.norm(e,axis=1)[:,None];n=np.c_[e[:,1],-e[:,0]];m=n+np.roll(n,1,0);m/=np.maximum((m*n).sum(1),.35)[:,None];return q+m*d
def unit(f):
    """The importer refuses normals that are not unit length, so put them right in the file."""
    b=f.read_bytes();k=int.from_bytes(b[4:8],'little')
    if b[:4]!=b'TLV2': return
    n=np.frombuffer(b,'<f4',k*9,8+k*76).reshape(-1,3);l=np.linalg.norm(n,axis=1)
    if (abs(l-1)>.002).any(): f.write_bytes(b[:8+k*76]+(n/np.maximum(l,1e-6)[:,None]).astype('<f4').tobytes());print('normals',f.stem)
rows=[];polys=[];wide=[]
for k in('north','south','places','beach'):
    f=R/('world/race/landmarks/%s.json'%k)
    if not f.exists(): continue
    D=json.load(open(f));D=D if isinstance(D,list) else D.get('meshes') or list(D.values())
    for r in D:
        if not (A/(r['name']+'.tlv')).exists(): print('no mesh',r['name']);continue
        unit(A/(r['name']+'.tlv'));rows.append(r)
        for i in r.get('replaces',[]):
            if i in B: polys.append((grow(B[i],1.3),-50. if k=='beach' else r['origin'][2]));wide.append((grow(B[i],3.4),-50. if k=='beach' else r['origin'][2]+3.))
            else: print('unknown id',i)
# Blocks the city data puts across the road: taken away whole, with nothing in their place.
for r in json.load(open(R/'world/race/landmarks/open.json')):
    for i in r['replaces']: polys.append((grow(B[i],1.3),-50.));wide.append((grow(B[i],3.4),-50.))
# Plots that take a generated building: same clearing, no landmark mesh of their own.
f=R/'world/race/landmarks/frontage.json'
if f.exists():
    for i,z in {r['id']:r['at'][2] for r in json.load(open(f))['rows']}.items(): polys.append((grow(B[i],1.3),z));wide.append((grow(B[i],2.6),z+3.))
V=np.load(R/'world/raster.npz')
def ground(x,y): i,j=int((x+1320)/.25),int((y+1640)/.25);return float(V['low'][j,i])
json.dump([dict(p=p.round(2).tolist(),z=z) for p,z in polys+wide],open(R/'world/race/landmarks/clear.json','w'))
L=json.load(open(R/'world/race/level.json'));T=json.load(open(R/'world/race/track.json'));C=T['carved'];paths=[(MP(p),p.min(0),p.max(0),z) for p,z in polys];broad=[(MP(p),p.min(0),p.max(0),z) for p,z in wide]
def one(m):
    n=m['name'];was=C.get(n)
    if was and not was['name']: return None
    src=W/('X_'+n+'.tlv') if was and not was.get('landmark') else next((R/'world'/d/(n+'.tlv') for d in('frishman','unreal') if (R/'world'/d/(n+'.tlv')).exists()),None)
    if was and was.get('landmark') and was.get('under'): src=W/('X_'+n+'.tlv')
    if not src or not src.exists(): return None
    b=src.read_bytes();k=int.from_bytes(b[4:8],'little');F=np.frombuffer(b,FACE,k,8);o=np.array(m['origin']);c=F['p'].mean(1)/100+o;lo,hi=c.min(0),c.max(0);hit=np.zeros(k,bool)
    # Shopfronts go whole: every pane in front of a replaced building, down to the pavement, so no half panes are left standing.
    front=n.endswith('_Front');top=F['p'][:,:,2].max(1)/100+o[2]
    for q,a,z,g in(broad if front else paths):
        if a[0]>hi[0] or z[0]<lo[0] or a[1]>hi[1] or z[1]<lo[1]: continue
        s=(c[:,0]>a[0])&(c[:,0]<z[0])&(c[:,1]>a[1])&(c[:,1]<z[1])&((top>g-2.4) if front else (c[:,2]>g+.35))
        i=np.flatnonzero(s);hit[i[q.contains_points(c[i,:2])]]=True
    if not hit.any(): return None
    keep=~hit;name='Y_'+n;H=F[keep]
    # A handful of faces left over is a sign or a ledge hanging in the air.
    if len(H)<14: return n,dict(m,name=None,landmark=True)
    out=b[:4]+struct.pack('<i',len(H))+H.tobytes()
    if b[:4]==b'TLV2': out+=np.frombuffer(b,'<f4',k*9,8+k*76).reshape(k,9)[keep].tobytes()
    (W/(name+'.tlv')).write_bytes(out);return n,dict(m,name=name,landmark=True,under=bool(was),faces=len(H))
ms=[m for c in L['cells'] for m in c['meshes'] if m['name'].endswith(('_Shell','_Front','_Signs','_Public','_Landmark','_Trim','_Horizon'))]+[m for m in L['parts'] if m['name'].startswith(('F_Dan','F_Prism','F_Mullions','F_Sheraton','F_Orchid','F_Corner','F_Portico','F_Prima','F_Arcade')) and m['name']!='F_Corners']
base=json.loads(json.dumps(C))
if paths:
    with ThreadPoolExecutor(6) as ex:
        for r in ex.map(one,ms):
            if r: C[r[0]]=r[1]
T['landmarks']=[dict(name=r['name'],origin=r['origin']) for r in rows];json.dump(T,open(R/'world/race/track.json','w'))
M=json.loads((A/'manifest.json').read_text())
for r in rows: M['parts'][r['name']]=dict(folder='/Game/Race/Landmarks',mats=[dict(m,master=m.get('master','M_Building')) if isinstance(m,dict) else m for m in r['mats']],field=.4)
(A/'manifest.json').write_text(json.dumps(M,indent=1));print('landmarks',len(rows),'outlines',len(polys),'cut meshes',sum(1 for v in C.values() if v.get('landmark')))
