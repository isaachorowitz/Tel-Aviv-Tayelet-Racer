"""Cut the racing corridors out of the city meshes and lay one continuous surface through them.
In: world/race/level.json, courses.json. Out: world/race/world/*.tlv and world/race/track.json."""
import json,struct,sys,pathlib,math,numpy as np
from numba import njit
from scipy.spatial import cKDTree
from concurrent.futures import ThreadPoolExecutor
R=pathlib.Path(__file__).resolve().parents[2];OUT=R/'world/race/world';OUT.mkdir(exist_ok=True,parents=True)
FACE=np.dtype([('p','<f4',(3,3)),('uv','<f4',(3,2)),('c','u1',(3,4)),('s','<i4')])
C={c['id']:c for c in json.load(open(R/'world/race/courses.json'))}
MARGIN=.45
sys.path.insert(0,str(R/'scripts'))
from seaside import settle,GROUND
WAVES=690.      # south of here the seafront floor changes from grey slabs and cobble circles to black and cream waves
def spine(c):
    p=np.c_[c['x'],c['y'],c['z']].astype(float);t=np.gradient(p[:,:2],axis=0);t/=np.linalg.norm(t,axis=1)[:,None];n=np.c_[-t[:,1],t[:,0]];s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p[:,:2],axis=0),axis=1))]
    return p,n,s,np.array(c['w'],float)
# Where two courses share ground they share one surface. Each course keeps its surveyed height in z0; z is what the track is built to.
class Field:
    def __init__(s): s.D={k:s.dense(c) for k,c in C.items()};s.T={k:cKDTree(d[:,:2]) for k,d in s.D.items()}
    def dense(s,c): p,_,a,w=spine(c);t=np.arange(0,a[-1],.25);return np.c_[[np.interp(t,a,v) for v in(*p.T,w)]].T
    def z(s,q,own):
        """Height at points q: every course that covers a point has a say, fading to nothing at its edge."""
        q=np.asarray(q,float).reshape(-1,np.shape(q)[-1])[:,:2];num=np.zeros(len(q));den=np.zeros(len(q));mine=s.D[own][s.T[own].query(q)[1],2]
        for k in C:
            d,i=s.T[k].query(q);f=s.D[k][i];g=f[:,3]+.6-d;w=np.where(g>0,np.clip(g/1.8,.01,1),0);w=w*w*(3-2*w);num+=w*f[:,2];den+=w
        return np.where(den>1e-6,num/np.maximum(den,1e-6),mine)
def agree():
    for c in C.values(): c['z']=list(c.setdefault('z0',list(c['z'])))
    for _ in range(8):
        F=Field();new={}
        for k,c in C.items():
            p,_,a,_=spine(c);t=np.arange(0,a[-1],.5);z=np.interp(t,a,F.z(p,k));z=np.convolve(np.pad(z,10,'edge'),np.hanning(23)[1:-1]/np.hanning(23).sum(),'valid');new[k]=np.interp(a,t,z)
        for k in C: C[k]['z']=[round(float(v),4) for v in new[k]]
    return Field()
FIELD=agree()
if __name__=='__main__': json.dump(list(C.values()),open(R/'world/race/courses.json','w'))
LIFT=dict(boardwalk=0.,street=-.012,mixed=-.024)   # so that two floors never fight for the same pixels
def quads(c,keep=None):
    p,n,s,w=spine(c);h=w+MARGIN;a=p[:,:2]-n*h[:,None];b=p[:,:2]+n*h[:,None]
    Q=np.stack([a[:-1],b[:-1],b[1:],a[1:]],1);z=(p[:-1,2]+p[1:,2])/2
    return (Q,z) if keep is None else (Q[keep[:-1]],z[keep[:-1]])
def connectors():
    """Stretches of the mixed course that are on neither the boardwalk nor the street ribbon."""
    from scipy.spatial import cKDTree
    def dense(k): q,_,s,_=spine(C[k]);t=np.arange(0,s[-1],.1);return cKDTree(np.c_[np.interp(t,s,q[:,0]),np.interp(t,s,q[:,1])])
    p=spine(C['mixed'])[0];d=np.minimum(dense('boardwalk').query(p[:,:2])[0],dense('street').query(p[:,:2])[0])
    return d>.45
@njit(cache=True)
def cut(P,Q,QZ,start,items,gx0,gy0,cell,nx,ny,lo,hi):
    """Subtract every corridor quad from every triangle. Polygons are kept as barycentric weights."""
    outT=[];outW=[];hitlist=np.zeros(P.shape[0],np.uint8)
    for t in range(P.shape[0]):
        x0=min(P[t,0,0],P[t,1,0],P[t,2,0]);x1=max(P[t,0,0],P[t,1,0],P[t,2,0]);y0=min(P[t,0,1],P[t,1,1],P[t,2,1]);y1=max(P[t,0,1],P[t,1,1],P[t,2,1])
        i0=int((x0-gx0)//cell);i1=int((x1-gx0)//cell);j0=int((y0-gy0)//cell);j1=int((y1-gy0)//cell)
        if i1<0 or j1<0 or i0>=nx or j0>=ny: continue
        i0=max(i0,0);j0=max(j0,0);i1=min(i1,nx-1);j1=min(j1,ny-1)
        polys=[np.eye(3)];seen=set();changed=False
        for j in range(j0,j1+1):
            for i in range(i0,i1+1):
                for k in range(start[j*nx+i],start[j*nx+i+1]):
                    q=items[k]
                    if q in seen: continue
                    seen.add(q)
                    A=Q[q]
                    if max(A[0,0],A[1,0],A[2,0],A[3,0])<=x0 or min(A[0,0],A[1,0],A[2,0],A[3,0])>=x1 or max(A[0,1],A[1,1],A[2,1],A[3,1])<=y0 or min(A[0,1],A[1,1],A[2,1],A[3,1])>=y1: continue
                    new=[np.eye(3)];new.pop()
                    for poly in polys:
                        rest=poly;outs=[np.eye(3)];outs.pop();alive=True
                        for e in range(4):
                            ex,ey=A[(e+1)%4,0]-A[e,0],A[(e+1)%4,1]-A[e,1];m=rest.shape[0];d=np.zeros(m)
                            for v in range(m):
                                px=rest[v,0]*P[t,0,0]+rest[v,1]*P[t,1,0]+rest[v,2]*P[t,2,0];py=rest[v,0]*P[t,0,1]+rest[v,1]*P[t,1,1]+rest[v,2]*P[t,2,1]
                                d[v]=ex*(py-A[e,1])-ey*(px-A[e,0])          # positive is inside for this winding
                            ins=np.zeros((m+4,3));ni=0;ous=np.zeros((m+4,3));no=0
                            for v in range(m):
                                w=(v+1)%m
                                if d[v]>=-1e-7: ins[ni]=rest[v];ni+=1
                                if d[v]<=1e-7: ous[no]=rest[v];no+=1
                                if (d[v]>1e-7 and d[w]<-1e-7) or (d[v]<-1e-7 and d[w]>1e-7):
                                    f=d[v]/(d[v]-d[w]);x=rest[v]+(rest[w]-rest[v])*f
                                    ins[ni]=x;ni+=1;ous[no]=x;no+=1
                            if no>=3: outs.append(ous[:no].copy())
                            if ni<3: alive=False;break
                            rest=ins[:ni].copy()
                        if not alive: new.append(poly);continue
                        z=0.;zmin=1e9
                        for v in range(rest.shape[0]): h=rest[v,0]*P[t,0,2]+rest[v,1]*P[t,1,2]+rest[v,2]*P[t,2,2];z+=h;zmin=min(zmin,h)
                        z/=rest.shape[0]
                        if z-QZ[q]<lo or zmin-QZ[q]>hi: new.append(poly);continue
                        changed=True
                        for o in outs: new.append(o)
                    polys=new
        if changed:
            hitlist[t]=1
            for poly in polys:
                for v in range(1,poly.shape[0]-1):
                    outT.append(t);outW.append(np.stack((poly[0],poly[v],poly[v+1])))
    return hitlist,outT,outW
def index(Q,cell=12.):
    lo=Q.reshape(-1,2).min(0)-1;hi=Q.reshape(-1,2).max(0)+1;nx,ny=(np.ceil((hi-lo)/cell)).astype(int);b=[[] for _ in range(nx*ny)]
    for k,q in enumerate(Q):
        a=((q.min(0)-lo)//cell).astype(int);z=((q.max(0)-lo)//cell).astype(int)
        for j in range(a[1],z[1]+1):
            for i in range(a[0],z[0]+1): b[j*nx+i].append(k)
    st=np.r_[0,np.cumsum([len(x) for x in b])];return st.astype(np.int64),np.array([k for x in b for k in x],np.int64),lo[0],lo[1],cell,int(nx),int(ny)
def source(n):
    for f in('frishman','unreal'):
        p=R/'world'/f/(n+'.tlv')
        if p.exists(): return p
def carve(m,Q,QZ,ix):
    p=source(m['name']);b=p.read_bytes();n=int.from_bytes(b[4:8],'little');F=np.frombuffer(b,FACE,n,8);smooth=b[:4]==b'TLV2'
    N=np.frombuffer(b,'<f4',n*9,8+n*FACE.itemsize).reshape(n,3,3) if smooth else None
    P=F['p'].astype('f8')*.01+np.array(m['origin'],float);moved=False
    if m['name'].endswith(GROUND):
        z=settle(P[...,0],P[...,1],P[...,2]);moved=(np.abs(z-P[...,2])>.02).any()
        if moved: F=F.copy();P[...,2]=z;F['p'][...,2]=(z-m['origin'][2])*100
    hit,T,W=cut(P,Q,QZ,*ix,-.75,2.9)
    if not hit.any() and not moved: return None
    T=np.array(T,int);W=np.array(W) if len(T) else np.zeros((0,3,3))
    G=np.zeros(len(T),FACE)
    if len(T):
        G['p']=np.einsum('tij,tjk->tik',W,F['p'][T]);G['uv']=np.einsum('tij,tjk->tik',W,F['uv'][T]);G['c']=np.einsum('tij,tjk->tik',W,F['c'][T].astype(float)).round();G['s']=F['s'][T]
        area=np.linalg.norm(np.cross(G['p'][:,1]-G['p'][:,0],G['p'][:,2]-G['p'][:,0]),axis=1);ok=area>.6
    else: ok=np.zeros(0,bool)
    H=np.concatenate([F[hit==0],G[ok]]);name='X_'+m['name']
    if len(H)==0: return dict(m,name=None,was=m['name'])
    out=(b'TLV2' if smooth else b'TLV1')+struct.pack('<i',len(H))+H.tobytes()
    if smooth:
        n2=np.concatenate([N[hit==0],np.einsum('tij,tjk->tik',W,N[T].astype(float))[ok]]);n2/=np.maximum(np.linalg.norm(n2,axis=2,keepdims=True),1e-6)  # a cut corner's blended normal is short
        out+=n2.astype('<f4').tobytes()
    (OUT/(name+'.tlv')).write_bytes(out)
    return dict(m,name=name,was=m['name'],faces=len(H))
class Part:
    def __init__(s): s.P=[];s.U=[];s.C=[];s.S=[]
    def quad(s,a,b,c,d,uv,col,slot):
        for t in((0,2,1),(0,3,2)):  # clockwise seen from above in x east, y south, so the top faces up
            q=(a,b,c,d);s.P.append([q[i] for i in t]);s.U.append([uv[i] for i in t]);s.C.append(col);s.S.append(slot)
def hexa(h): return (int(h[:2],16),int(h[2:4],16),int(h[4:],16),255)
_V=None
def beside(q):
    """Ground height at points beside the track, after the same settling the terrain gets."""
    global _V
    if _V is None: _V=np.load(R/'world/raster.npz')['top']
    i=np.clip(((q[:,0]+1320)/.25).astype(int),0,_V.shape[1]-1);j=np.clip(((q[:,1]+1640)/.25).astype(int),0,_V.shape[0]-1);return settle(q[:,0],q[:,1],_V[j,i].astype(float))
def crossing(cid,q):
    """True where a point beside this course lies on another course: no wall may stand there."""
    r=np.zeros(len(q))
    for k in C:
        if k==cid: continue
        p,_,_,w=spine(C[k]);d,i=cKDTree(p[:,:2]).query(q);r[d<w[i]+.95]=1
    return r
def joined(cid,q):
    """True where a point of this course's edge lies well inside another course: the edge stone stops there."""
    r=np.zeros(len(q),bool)
    for k in C:
        if k!=cid: p,_,_,w=spine(C[k]);d,i=cKDTree(p[:,:2]).query(q);r|=d<w[i]-.3
    return r
def ribbon(cid,prefix,style,keep=None,step=100):
    """Columns run across the track, rows every metre. Slot 0 base, 1 line paint, 2 edge stone."""
    c=C[cid];p,n,s,w=spine(c);S=np.arange(0,s[-1],1.);f=lambda a:np.interp(S,s,a);X=np.c_[f(p[:,0]),f(p[:,1]),f(p[:,2])];M=np.c_[f(n[:,0]),f(n[:,1])];M/=np.linalg.norm(M,axis=1)[:,None];Wd=f(w)
    K=np.ones(len(S),bool) if keep is None else np.interp(S,s,keep.astype(float))>.01
    # Where the cut leaves a bank standing over the track, or the track over a drop, a stone wall closes the side.
    bank={}
    for sd in(-1,1):
        hs=np.stack([beside(X[:,:2]+M*((Wd+o)*sd)[:,None]) for o in(.6,.85,1.1)]);dz=np.median(hs,0)-X[:,2];dz=np.where(dz>3.4,0,dz);up=np.maximum.reduce([np.roll(dz,k) for k in(-1,0,1)]);up[np.convolve(crossing(cid,X[:,:2]+M*((Wd+.6)*sd)[:,None]),np.ones(3),'same')>0]=0;bank[sd]=(np.where(up>.10,up+.14,0),np.clip(np.where(dz<-1.,-dz+.3,1.3),1.3,6.))
    open_={sd:joined(cid,X[:,:2]+M*((Wd+.1)*sd)[:,None]) for sd in(-1,1)};plain=next(t[2] for t in style(0,3.) if t[3]==0)
    parts=[]
    for a in range(0,len(S)-1,step):
        g=Part();o=np.array([round(X[min(a+step//2,len(S)-1),0]),round(X[min(a+step//2,len(S)-1),1]),0.])
        for i in range(a,min(a+step,len(S)-1)):
            if not(K[i] and K[i+1]): continue
            h,k=Wd[i]+.55,Wd[i+1]+.55;cols=[(x0+(x1-x0)*j/m,x0+(x1-x0)*(j+1)/m,y0+(y1-y0)*j/m,y0+(y1-y0)*(j+1)/m,col,sl) for(x0,x1,col,sl),(y0,y1,_,_) in zip(style(S[i],h),style(S[i],k)) for m in(max(1,math.ceil((x1-x0)/1.05)),) for j in range(m)]   # both ends of a row follow the width
            for x0,x1,y0,y1,col,slot in cols:
                if slot and abs(x0+x1)>h and open_[1 if x0+x1>0 else -1][i]: col,slot=plain,0
                q=[X[i]+np.r_[M[i]*x0,0],X[i]+np.r_[M[i]*x1,0],X[i+1]+np.r_[M[i+1]*y1,0],X[i+1]+np.r_[M[i+1]*y0,0]]
                g.quad(*[(v-o)*100 for v in q],[(x0,S[i]),(x1,S[i]),(y1,S[i+1]),(y0,S[i+1])],hexa(col),slot)
            for sd in(-1,1):
                e0,e1=X[i]+np.r_[M[i]*h*sd,0],X[i+1]+np.r_[M[i+1]*k*sd,0];D=max(bank[sd][1][i],bank[sd][1][i+1]);d=np.array([0,0,-D]);q=[e0,e1,e1+d,e0+d] if sd>0 else [e1,e0,e0+d,e1+d]
                g.quad(*[(v-o)*100 for v in q],[(S[i],0),(S[i+1],0),(S[i+1],D),(S[i],D)],hexa('d2cdc0'),2)
                u0,u1=bank[sd][0][i],bank[sd][0][i+1]
                if u0 or u1:
                    u0,u1=max(u0,.02),max(u1,.02);z=lambda v:np.array([0,0,v]);b0,b1=X[i]+np.r_[M[i]*(Wd[i]+.44)*sd,0],X[i+1]+np.r_[M[i+1]*(Wd[i+1]+.44)*sd,0];c0,c1=X[i]+np.r_[M[i]*(Wd[i]+.86)*sd,0],X[i+1]+np.r_[M[i+1]*(Wd[i+1]+.86)*sd,0]
                    face=[b1+z(u1),b0+z(u0),b0+z(-.1),b1+z(-.1)] if sd>0 else [b0+z(u0),b1+z(u1),b1+z(-.1),b0+z(-.1)];cap=[b0+z(u0),c0+z(u0),c1+z(u1),b1+z(u1)] if sd>0 else [c0+z(u0),b0+z(u0),b1+z(u1),c1+z(u1)];back=[c0+z(u0),c1+z(u1),c1+z(-.3),c0+z(-.3)] if sd>0 else [c1+z(u1),c0+z(u0),c0+z(-.3),c1+z(-.3)]
                    for q_ in(face,back): g.quad(*[(v-o)*100 for v in q_],[(S[i],0),(S[i+1],0),(S[i+1],u1),(S[i],u0)],hexa('cdbf9f'),2)
                    g.quad(*[(v-o)*100 for v in cap],[(0,S[i]),(.42,S[i]),(.42,S[i+1]),(0,S[i+1])],hexa('d8ccb0'),2)
        if not g.P: continue
        P=np.array(g.P);sh=P.reshape(-1,3);ii=cKDTree(X[:,:2]).query(sh[:,:2]/100+o[:2])[1];sh[:,2]+=(FIELD.z(sh/100+o,cid)-X[ii,2]+LIFT[cid])*100;P=sh.reshape(P.shape);F=np.zeros(len(P),FACE);F['p']=P;F['uv']=np.array(g.U);F['c']=np.array(g.C,'u1')[:,None];F['s']=g.S
        nm='%s_%02d'%(prefix,a//step);kind='TrackWave' if prefix=='TrackWalk' and o[1]>WAVES else prefix;(OUT/(nm+'.tlv')).write_bytes(b'TLV1'+struct.pack('<i',len(F))+F.tobytes());parts.append(dict(name=nm,origin=o.tolist(),faces=len(F),style=kind))
    return parts
def walk(s,h):
    return [(-h,-h+.32,'c9c2b3',2),(-h+.32,h-.32,'e6e0d3',0),(h-.32,h,'c9c2b3',2)]
def road(s,h):
    L=[(-h,-h+.62,'8f8f8e',0),(-h+.62,-h+.74,'f0eee6',1),(-h+.74,-.07,'8f8f8e',0),(-.07,.07,'f0eee6',1) if (s%9)<3 else (-.07,.07,'8f8f8e',0),(.07,h-.74,'8f8f8e',0),(h-.74,h-.62,'f0eee6',1),(h-.62,h,'8f8f8e',0)]
    return L
def link(s,h):
    """Joins between sea and street: bare asphalt, no lane paint across the racing line."""
    return [(-h,-h+.32,'c9c2b3',2),(-h+.32,h-.32,'8f8f8e',0),(h-.32,h,'c9c2b3',2)]
def rail(cid,gap=2.0,off=.24):
    """Barrier module positions on both edges: x,y,z,yaw."""
    p,n,s,w=spine(C[cid]);out=[]
    for sd in(-1,1):
        e=p.copy();e[:,:2]+=n*((w+off)*sd)[:,None];e[:,2]=FIELD.z(e,cid);d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(e[:,:2],axis=0),axis=1))];k=int(d[-1]//gap);t=np.arange(k+1)*d[-1]/(k+.0001)
        q=np.stack([np.interp(t,d,e[:,i]) for i in range(3)],1)
        for a,b in zip(q,q[1:]):
            m=(a+b)/2;y=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]));pit=math.degrees(math.atan2(b[2]-a[2],np.hypot(b[0]-a[0],b[1]-a[1])))
            out.append([round(float(v),3) for v in(*m,y if sd>0 else y+180,pit if sd>0 else -pit)])
    return out
if '--ribbons' in sys.argv:
    # Only the surface; the city meshes stay as they were cut.
    con=connectors();D=json.load(open(R/'world/race/track.json'));D['track']=ribbon('boardwalk','TrackWalk',walk)+ribbon('street','TrackRoad',road)+ribbon('mixed','TrackLink',link,con);json.dump(D,open(R/'world/race/track.json','w'));print('track parts',len(D['track']))
elif __name__=='__main__':
    con=connectors();print('connector points',int(con.sum()))
    parts=[quads(C['boardwalk']),quads(C['street']),quads(C['mixed'],con)];Q=np.concatenate([a for a,_ in parts]);QZ=np.concatenate([b for _,b in parts])
    area=((Q[:,1]-Q[:,0])[:,0]*(Q[:,2]-Q[:,1])[:,1]-(Q[:,1]-Q[:,0])[:,1]*(Q[:,2]-Q[:,1])[:,0]);print('winding',np.sign(area).min(),np.sign(area).max())
    if area.mean()<0: Q=Q[:,::-1].copy()
    ix=index(Q);L=json.load(open(R/'world/race/level.json'));rows=[]
    for c in L['cells']: rows+=c['meshes']
    rows+=L['parts'];rows=[m for m in rows if not m['name'].endswith(('_Horizon','_Sea')) and not m['name'].startswith('F_Surf') and source(m['name'])]
    carve(rows[0],Q,QZ,ix);new={}
    with ThreadPoolExecutor(6) as ex:
        for m,r in zip(rows,ex.map(lambda m:carve(m,Q,QZ,ix),rows)):
            if r: new[m['name']]=r
    print('carved',len(new),'faces',sum(m['faces'] for m in rows if m['name'] in new),'to',sum(r['faces'] for r in new.values() if r['name']))
    T=ribbon('boardwalk','TrackWalk',walk)+ribbon('street','TrackRoad',road)+ribbon('mixed','TrackLink',link,con)
    new['F_Approaches']=dict(new['F_Approaches'],name='')  # The signals at Frishman stand over the race lane; half a signal is worse than none.
    json.dump(dict(carved=new,track=T,rails={k:rail(k) for k in C}),open(R/'world/race/track.json','w'));print('track parts',len(T),{k:len(rail(k)) for k in C})
