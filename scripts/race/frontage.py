"""Which plain buildings stand in the front rows beside the road, with box size, height and distance."""
import json,glob,pathlib,sys,numpy as np
R=pathlib.Path(__file__).resolve().parents[2]
S=json.load(open(R/'world/race/seafront.json'));P=np.c_[S['x'],S['y']];T=np.gradient(P,axis=0);T/=np.linalg.norm(T,axis=1)[:,None];N=np.c_[-T[:,1],T[:,0]];D=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]
taken=set()
for f in glob.glob(str(R/'world/race/landmarks/*.json')):
    if pathlib.Path(f).stem=='frontage': continue
    q=json.load(open(f))
    if isinstance(q,list): taken|={i for r in q for i in r.get('replaces',[])}
def rect(p):
    best=None;e=np.roll(p,-1,0)-p
    for a in np.arctan2(e[:,1],e[:,0]):
        c,s=np.cos(a),np.sin(a);q=p@np.array([[c,-s],[s,c]]);lo,hi=q.min(0),q.max(0);A=np.prod(hi-lo)
        if best is None or A<best[0]: m=(lo+hi)/2;best=(A,m@np.array([[c,s],[-s,c]]),(hi-lo)/2,a)
    return best
def rows(reach=95):
    out=[]
    for f in sorted(glob.glob(str(R/'world/chunks/*.json'))):
        for b in json.load(open(f))['buildings']:
            p=np.array(b['p'],float).reshape(-1,2);d=np.hypot(P[:,None,0]-p[None,:,0],P[:,None,1]-p[None,:,1]);i,j=np.unravel_index(d.argmin(),d.shape);o=float(((p.mean(0)-P[i])*N[i]).sum())
            if o>0 or b['id'] in taken or d.min()>reach: continue
            A,c,h,a=rect(p);u=np.array([np.cos(a),np.sin(a)]);v=np.array([-u[1],u[0]])
            # +x of the model looks at the road.
            k=max(range(4),key=lambda j:float(np.array([np.cos(a+j*np.pi/2),np.sin(a+j*np.pi/2)])@N[i]));dep,wid=(h*2)[::1 if k%2==0 else -1]
            out.append(dict(id=b['id'],s=round(float(D[i])),gap=round(float(d.min()),1),wide=round(float(wid),1),deep=round(float(dep),1),h=b['h'],fill=round(b['area']/A,2),style=b['style'],yaw=float(np.degrees(a+k*np.pi/2)),c=[float(x) for x in c],keys=list(b)))
    return sorted(out,key=lambda r:r['s'])
# True size of each generated building: metres deep, wide, high once its plinth is gone (written by props_art.py), and the height it was drawn at.
def plan():
    V=np.load(R/'world/raster.npz');low=V['low']
    def ground(x,y): return float(low[int((y+1640)/.25),int((x+1320)/.25)])
    M=json.load(open(R/'world/race/art/buildings.json'));CO=[(np.c_[c['x'],c['y']],np.array(c['w'])) for c in json.load(open(R/'world/race/courses.json'))];out=[];last=[];used={}
    FORCE={'m41392':('R_SlabHotel',80.)}
    for r in rows():
        if r['h']<6 or r['style'] in('pavilion',) or min(r['wide'],r['deep'])<5.5 or r['fill']<.45: continue
        if r['h']<7.6 and min(r['wide'],r['deep'])>16: continue
        f=min(1.,max(r['fill'],.72)**.5);w,d,h=r['wide']*f,r['deep']*f,r['h'];best=None
        for n,(D,W,H) in M.items():
            if r['id'] in FORCE and n!=FORCE[r['id']][0]: continue
            for turn in(0,1):
                a,b=(d,w) if not turn else (w,d)
                for k in(1,2,3):
                    s=np.array([a/D,b/k/W,h/H])
                    if r['id'] in FORCE: s[2]=FORCE[r['id']][1]/H
                    l=np.log(s);c=1.3*(l.max()-l.min())+.9*abs(l[2])+.35*abs(l[:2]).mean()+.22*turn+.14*(k-1)+.30*sum(x==n for x in last[-3:])+.035*used.get(n,0)
                    if best is None or c<best[0]: best=(c,n,turn,k,s)
        c,n,turn,k,s=best
        if (np.log(s).max()-np.log(s).min()>.85) and r['id'] not in FORCE: continue
        yaw=r['yaw']+90*turn;v=np.array([-np.sin(np.radians(yaw)),np.cos(np.radians(yaw))]);u=np.array([np.cos(np.radians(yaw)),np.sin(np.radians(yaw))]);C=np.array(r['c']);b=(w if not turn else d)/k;a=d if not turn else w
        edge=[C+u*x*a/2+v*y*b*k/2 for x in np.linspace(-1,1,9) for y in np.linspace(-1,1,9)]
        near=min(float((np.hypot(*(q-e).T)-z).min()) for q,z in CO for e in edge)
        if near<1.2:
            if r['id'] not in FORCE: continue
# Straight away from the road, a step at a time, until every edge is clear of all three courses.
            side=None
            for _ in range(60):
                gap,q0,n0=min(((float(g[i]),q[i],np.array([-(q[min(i+1,len(q)-1)]-q[max(i-1,0)])[1],(q[min(i+1,len(q)-1)]-q[max(i-1,0)])[0]])) for q,w0 in CO for e in edge for g in [np.hypot(*(q-e).T)-w0] for i in [int(g.argmin())]),key=lambda t:t[0])
                if gap>13.: break   # its podium reaches some 12 m beyond the tower the plan measures
                n0=n0/np.hypot(*n0);side=side or (1. if (C-q0)@n0>0 else -1.);C=C+n0*side*.5;edge=[e+n0*side*.5 for e in edge]
            print('moved inland',r['id'],round(near,2),'to',round(gap,2))
        g=sorted(ground(*(C+(e-C)*1.06)) for e in edge);z=g[len(g)//4]
        for j in range(k):
            p=C+v*(j-(k-1)/2)*b;out.append(dict(id=r['id'],mesh=n,at=[round(float(q),2) for q in(*p,z)],yaw=round(yaw,2),scale=[round(float(q),3) for q in s]))
        last.append(n);used[n]=used.get(n,0)+1
    (R/'world/race/landmarks/frontage.json').write_text(json.dumps(dict(rows=out)));print('FRONTAGE',len(out),'models on',len({r['id'] for r in out}),'plots',used)
if __name__=='__main__':
    if 'list' in sys.argv:
        for r in rows(): print(*(r[k] for k in('id','s','gap','wide','deep','h','fill','style')))
    else: plan()
