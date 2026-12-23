"""Does anything stand in the racing lane? Lists every placed mesh with faces between bumper and head height on a course.
In: world/race/level.json, track.json, dress.json, courses.json and the .tlv meshes. Exit code 1 when something is in the way."""
import json,math,pathlib,sys,numpy as np
from collections import defaultdict
from scipy.spatial import cKDTree
from concurrent.futures import ProcessPoolExecutor
R=pathlib.Path(__file__).resolve().parents[2];FACE=np.dtype([('p','<f4',(3,3)),('uv','<f4',(3,2)),('c','u1',(3,4)),('s','<i4')])
LOW,HIGH,EDGE=.45,2.8,.35      # metres above the road, and in from the fence
rd=lambda f:json.load(open(R/'world/race'/f));L,T,D,CO=rd('level.json'),rd('track.json'),rd('dress.json'),rd('courses.json')
import moves;moves.apply(L,T)
SKIP=('Track','F_Surf');DIRS=('race/world','race/art','frishman','unreal')
line={}
for c in CO:
    p=np.c_[c['x'],c['y'],c['z']].astype(float);s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p[:,:2],axis=0),axis=1))];t=np.arange(0,s[-1],.25)
    line[c['id']]=(np.c_[[np.interp(t,s,a) for a in(*p.T,c['w'])]].T,t)
tree={k:cKDTree(v[0][:,:2]) for k,v in line.items()};cache={}
def tris(n):
    if n not in cache:
        f=next((R/'world'/d/(n+'.tlv') for d in DIRS if (R/'world'/d/(n+'.tlv')).exists()),None)
        if f is None: cache[n]=None
        else: b=f.read_bytes();cache[n]=np.frombuffer(b,FACE,int.from_bytes(b[4:8],'little'),8)['p'].astype('f8')/100
    return cache[n]
def points(P):
    """Points spread over each triangle, at most half a metre apart, so that a wall made of two triangles is still seen."""
    e=np.linalg.norm(P-np.roll(P,1,1),axis=2).max(1);out=[]
    for lo,hi,n in((0,1,1),(1,3,5),(3,8,14),(8,20,34),(20,1e9,90)):
        q=P[(e>=lo)&(e<hi)]
        if not len(q): continue
        i,j=np.meshgrid(range(n+1),range(n+1));k=(i+j)<=n;w=np.c_[i[k],j[k],n-i[k]-j[k]]/n;out.append(np.einsum('ij,tjk->tik',w,q).reshape(-1,3))
    return np.concatenate(out) if out else np.zeros((0,3))
def lane(X,ks=None):
    out={}
    for k in ks or line:
        l,t=line[k];d,i=tree[k].query(X[:,:2],distance_upper_bound=9.);ok=np.isfinite(d);x,d,i=X[ok],d[ok],i[ok]
        h=x[:,2]-l[i,2];hit=(d<l[i,3]-EDGE)&(h>LOW)&(h<HIGH)&(i>4)&(i<len(t)-5)
        if hit.any(): out[k]=np.unique(np.round(t[i[hit]])).tolist()
    return out
def test(P):
    out={}
    for k,(l,t) in line.items():
        a,b=P.min(1),P.max(1);mid=(a+b)[:,:2]/2;rad=np.linalg.norm((b-a)[:,:2],axis=1)/2;d,i=tree[k].query(mid)
        # Floors and roofs drop out first: only faces that reach into the lane's height are looked at closely.
        slope=.12*(rad+8);q=P[(d<rad+l[i,3])&(b[:,2]>l[i,2]+LOW-slope)&(a[:,2]<l[i,2]+HIGH+slope)]
        if not len(q): continue
        out.update(lane(points(q),(k,)))
    return out
def spin(P,at,yaw,scale):
    c,s=math.cos(math.radians(yaw)),math.sin(math.radians(yaw));return P*np.array(scale)@np.array([[c,s,0],[-s,c,0],[0,0,1]])+np.array(at)
CUT=T['carved']
def job(a):
    """One mesh and every place it stands."""
    (n,only),at=a;P=tris(n)
    if P is None or not len(P): return n,None
    # Dressing marked for one course is hidden on the other two.
    v=P.reshape(-1,3);reach=float(np.hypot(v[:,0],v[:,1]).max());o=np.array([r[0][:2] for r in at]);big=np.array([max(r[2]) for r in at])*reach;near=np.zeros(len(at),bool);out=defaultdict(set)
    for k,(l,t) in line.items(): d,i=tree[k].query(o);near|=d-l[i,3]<big
    J=np.flatnonzero(near)
    if len(J)>3 and reach<14:
        # Street furniture stands in hundreds of places: a spread of points from one copy is moved to each of them.
        X=points(P);X=X[np.random.default_rng(1).permutation(len(X))[:300]];X=np.concatenate([spin(X,*at[j]) for j in J]);hits=lane(X)
    else: hits={}
    for k,s in hits.items(): out[k].update(s)
    for j in ([] if len(J)>3 and reach<14 else J):
        for k,s in test(spin(P,*at[j])).items(): out[k].update(s)
    return n,{k:sorted(s) for k,s in out.items() if only in('',k)}
if __name__=='__main__':
    G=defaultdict(list);one=(1.,1.,1.)
    for r in [m for c in L['cells'] for m in c['meshes']]+L['far']+L['parts']:
        r=CUT.get(r['name'],r)
        if r['name'] and not r['name'].startswith(SKIP) and not r['name'].endswith(('_Sea','_Horizon')): G[r['name'],''].append((r['origin'],0,one))
    for r in T.get('landmarks',[]): G[r['name'],''].append((r['origin'],0,one))
    for r in [i for c in L['cells'] for i in c['instances']]+L['art']: G[r[0],''].append((r[1:4],r[4],r[5:8]))
    for k in D:
        for r in k['at']: G[k['mesh'],k['tag'][5:] if k.get('tag','').startswith('Only_') else ''].append((r[:3],r[3],r[5:8] if len(r)>7 else [r[5]]*3 if len(r)>5 else one))
    found=defaultdict(dict);none=[]
    with ProcessPoolExecutor(6) as ex:
        for n,r in ex.map(job,G.items(),chunksize=8):
            if r is None: none.append(n)
            else:
                for k,s in r.items(): found[k][n]=sorted({*found[k].get(n,[]),*s})
    for k,v in found.items():
        print('==',k)
        for n,s in sorted(v.items(),key=lambda x:x[1][0]):
            s=np.array(s);g=np.split(s,np.flatnonzero(np.diff(s)>4)+1);print('  %-26s'%n,' '.join('%d-%d'%(a[0],a[-1]) for a in g))
    print('no mesh file',sorted(none)[:30]);sys.exit(1 if found else 0)
