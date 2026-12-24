"""Builds Uman: road, ground, blocks, stalls, lights, lake, park and bridge, with the lamplight baked into the corner colours.
In: uman_course.py, world/race/uman/signs.json. Out: world/race/uman/mesh/*.tlv and level.json (meshes, instances)."""
import json,math,pathlib,random,struct,sys,numpy as np
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter1d,gaussian_filter
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from uman_course import build,frame,HOME,OUT
MESH=OUT/'mesh'
FACE=np.dtype([('p','<f4',(3,3)),('uv','<f4',(3,2)),('c','u1',(3,4)),('s','<i4')])
Q,Z,W,O,V,_,S=build();T,N=frame(Q);END=float(S[-1]);TREE=cKDTree(Q);R=random.Random(5785)
SIGN=json.loads((OUT/'signs.json').read_text())
def at(s,off=0.,up=0.):
    """A point beside the course: metres along, metres to the right, metres up."""
    s=min(max(s,0),END);x=np.array([np.interp(s,S,Q[:,i]) for i in(0,1)]);n=np.array([np.interp(s,S,N[:,i]) for i in(0,1)]);n/=np.linalg.norm(n);return np.r_[x+n*off,np.interp(s,S,Z)+up]
def yaw(s): return math.degrees(math.atan2(np.interp(s,S,T[:,1]),np.interp(s,S,T[:,0])))
def half(s): return float(np.interp(s,S,W))
def clear(p,need):
    """Is this ground point at least `need` metres outside every stretch of the course?"""
    d,i=TREE.query(np.asarray(p)[...,:2]);return bool(np.all(d>W[i]+need))
# ---- light: every lamp in town, baked once
LAMPS=[]
def lamp(p,power=1.,color=(1.,.70,.36),reach=11.): LAMPS.append((*p[:3],*(np.array(color)*power),reach))
class Mesh:
    """Triangles gathered under material names. glow: how much the surface shines by itself."""
    def __init__(s): s.P=[];s.U=[];s.G=[];s.K=[];s.M=[]
    def tris(s,P,U,mat,glow=0.,tint=(1,1,1),nrm=None):
        P=np.asarray(P,float).reshape(-1,3,3);n=len(P);s.P.append(P);s.U.append(np.asarray(U,float).reshape(-1,3,2));s.G.append(np.full(n,glow));s.K+= [mat]*n;s.M.append(np.zeros((n,3,3)) if nrm is None else np.asarray(nrm,float).reshape(-1,3,3))
    def quad(s,a,b,c,d,uv,mat,glow=0.,cut=0.,n=None):
        """Corners go round clockwise as seen from the front, or either way round when n says where the front looks. cut: split into pieces this many metres long, so light can fall off across it."""
        a,b,c,d=(np.asarray(v,float) for v in(a,b,c,d))
        if n is not None and np.cross(c-a,d-b)@np.asarray(n,float)<0: a,b,c,d=d,c,b,a;uv=uv[::-1]
        nu=max(1,math.ceil(np.linalg.norm(b-a)/cut)) if cut else 1;nv=max(1,math.ceil(np.linalg.norm(d-a)/cut)) if cut else 1
        i,j=np.meshgrid(np.arange(nu),np.arange(nv),indexing='ij');i=i.ravel();j=j.ravel();uv=np.asarray(uv,float)
        def f(k,u,v): u=(u/nu)[:,None];v=(v/nv)[:,None];return k[0]*(1-u)*(1-v)+k[1]*u*(1-v)+k[2]*u*v+k[3]*(1-u)*v
        c4=[(i,j),(i+1,j),(i+1,j+1),(i,j+1)];P=[f((a,b,c,d),*q) for q in c4];X=[f(uv,*q) for q in c4]
        for t in((0,1,2),(0,2,3)): s.tris(np.stack([P[k] for k in t],1),np.stack([X[k] for k in t],1),mat,glow)
    def box(s,o,ax,ay,az,mat,scale=1.,glow=0.,cut=0.,faces='xXyYZ',uvw=None):
        """A box from corner o along three edge vectors (right-handed in x east, y south, z up means ax, ay clockwise from above)."""
        o,ax,ay,az=(np.asarray(v,float) for v in(o,ax,ay,az));L=[np.linalg.norm(v)/scale for v in(ax,ay,az)]
        F=dict(y=(o+ax,o,ax*0+o+az,o+ax+az,L[0],L[2]),Y=(o+ay,o+ay+ax,o+ay+ax+az,o+ay+az,L[0],L[2]),x=(o,o+ay,o+ay+az,o+az,L[1],L[2]),X=(o+ax+ay,o+ax,o+ax+az,o+ax+ay+az,L[1],L[2]),Z=(o+az+ay,o+az+ax+ay,o+az+ax,o+az,L[0],L[1]),z=(o,o+ax,o+ax+ay,o+ay,L[0],L[1]))
        for k in faces: a,b,c,d,u,v=F[k];s.quad(a,b,c,d,[(0,v),(u,v),(u,0),(0,0)] if uvw is None else uvw,mat,glow,cut,(a+c)/2-(o+(ax+ay+az)/2))
    def beam(s,a,b,r,mat,glow=0.):
        """A square bar from a to b."""
        a,b=np.asarray(a,float),np.asarray(b,float);d=b-a;d/=max(np.linalg.norm(d),1e-6);u=np.cross(d,(0,0,1.) if abs(d[2])<.9 else (1.,0,0));u/=np.linalg.norm(u);v=np.cross(d,u);L=np.linalg.norm(b-a)
        c=[a+(u*x+v*y)*r for x,y in((-1,-1),(1,-1),(1,1),(-1,1))];e=[k+b-a for k in c]
        for i in range(4): j=(i+1)%4;s.quad(c[i],c[j],e[j],e[i],[(0,0),(r*2,0),(r*2,L),(0,L)],mat,glow,n=(c[i]+c[j])/2-a)
    def bulb(s,p,r=.09,glow=1.,mat='Bulb'):
        p=np.asarray(p,float);nu,nv=(6,3) if r<.1 else (8,5);f=lambda i,j:p+np.array([math.cos(i/nu*2*math.pi)*math.sin(j/nv*math.pi),math.sin(i/nu*2*math.pi)*math.sin(j/nv*math.pi),math.cos(j/nv*math.pi)*1.1])*r
        for i in range(nu):
            for j in range(nv):
                a,b,c,d=f(i,j),f(i+1,j),f(i+1,j+1),f(i,j+1);q=[t for t in((a,b,c),(a,c,d)) if np.linalg.norm(np.cross(t[1]-t[0],t[2]-t[0]))>1e-7]
                for t in q: n=np.cross(t[1]-t[0],t[2]-t[0])@(sum(t)/3-p);s.tris(t if n>0 else t[::-1],[(0,0)]*3,mat,glow)
    def save(s,name,origin=None,flat=True,light=True,smooth=False,base=0.):
        P=np.concatenate(s.P);U=np.concatenate(s.U);G=np.concatenate(s.G);M=np.concatenate(s.M);b=P.reshape(-1,3);o=np.round((b.min(0)+b.max(0))/2*[1,1,0],1) if origin is None else np.asarray(origin,float)
        g=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]);l=np.linalg.norm(g,axis=1);ok=l>1e-7;P,U,G,M,g=P[ok],U[ok],G[ok],M[ok],g[ok]/l[ok][:,None];K=[k for k,i in zip(s.K,ok) if i]
        nr=np.repeat(g[:,None],3,1);has=np.abs(M).sum((1,2))>0;nr[has]=M[has]
        L=glowlight(P.reshape(-1,3),nr.reshape(-1,3)).reshape(-1,3,3)+base if light else np.full(P.shape,base)
        order=list(dict.fromkeys(K));slot=np.array([order.index(k) for k in K],int);F=np.zeros(len(P),FACE);F['p']=(P-o)*100;F['uv']=U;F['s']=slot
        F['c'][...,:3]=np.sqrt(np.clip(L/2.,0,1))*255;F['c'][...,3]=(255*(1-np.clip(G,0,1)))[:,None]
        (MESH/(name+'.tlv')).write_bytes(b'TLV2'+struct.pack('<i',len(F))+F.tobytes()+nr.astype('<f4').tobytes());return dict(name=name,origin=o.tolist(),mats=order,faces=len(F))
_LT=None
def glowlight(P,n,k=10):
    """Lamplight on points with normals: the nearest lamps, falling to nothing at their reach."""
    global _LT
    A=np.array(LAMPS);out=np.zeros((len(P),3))
    if not len(A): return out
    if _LT is None or _LT[1]!=len(A): _LT=(cKDTree(A[:,:3]),len(A))
    d,i=_LT[0].query(P,k=min(k,len(A)),distance_upper_bound=24.)
    for c in range(d.shape[1]):
        m=np.isfinite(d[:,c]);L=A[i[m,c]];v=L[:,:3]-P[m];r=np.maximum(d[m,c],.05);w=np.clip(1-(r/L[:,6])**2,0,1)**2/(1+(r/3.2)**2);face=np.clip((v*n[m]).sum(1)/r*.75+.30,0,1);out[m]+=L[:,3:6]*(w*face)[:,None]
    return out
ART=[];INST={}
def put(mesh,p,y=0.,scale=1.,cull=260,pitch=0.): INST.setdefault((mesh,cull),[]).append([round(float(v),3) for v in(*p[:3],y,pitch)]+([scale]*3 if np.isscalar(scale) else list(scale)))
def sign(m,name,c,y,w,back=True,glow=.55,frame_=None):
    """A board w metres wide centred at c, read by someone who looks along yaw y."""
    sh,u0,v0,u1,v1=SIGN[name];a=math.radians(y);r=np.array([-math.sin(a),math.cos(a),0]);f=np.array([math.cos(a),math.sin(a),0]);h=w/8;c=np.asarray(c,float);up=np.array([0,0,1.])
    tl,tr=c-r*w/2+up*h,c+r*w/2+up*h;bl,br=c-r*w/2-up*h,c+r*w/2-up*h
    m.quad(tl,tr,br,bl,[(u0,v0),(u1,v0),(u1,v1),(u0,v1)],sh,glow)
    if back: e=f*.06;m.quad(tr+e,tl+e,bl+e,br+e,[(0,0),(w/2,0),(w/2,h),(0,h)],'Wood');m.quad(tl+e,tr+e,tr,tl,[(0,0),(1,0),(1,.1),(0,.1)],'Wood');m.quad(br+e,bl+e,bl,br,[(0,0),(1,0),(1,.1),(0,.1)],'Wood')
def smooth(e0,e1,x): t=np.clip((x-e0)/(e1-e0),0,1);return t*t*(3-2*t)
# ---- the town in stretches
GATE=365.;LAKE=np.array([262.,-236.]);LAKER=(70.,72.);WATER=4.7;BRIDGE=(1448.,1536.);FALL=np.array([228.,-371.])
def paving(s): return 'Asphalt' if s<560 else 'Yard' if s<690 else 'Setts' if s<850 else 'Slabs' if s<900 else 'Yard' if s<1175 else 'Setts' if s<BRIDGE[0] else 'Planks' if s<BRIDGE[1] else 'Setts'
def pavement(s): return float(np.interp(s,[0,340,350,385,395,560,600,690,700,850,900,1160,1190,1435,1444,1540,1550,END],[5,5,2.4,2.4,4.5,4.5,3.2,3.2,3.6,3.6,3.2,3.2,1.6,1.6,.5,.5,5,8]))
def shore(p):
    """Under 1 on the lake: the open ground inside the bend, kept back from the road and from the town across the water."""
    p=np.asarray(p,float)[...,:2];d,i=TREE.query(p);left=((p-Q[i])*N[i]).sum(-1)<0;w=2.4*np.sin(p[...,0]*.07)+2.*np.sin(p[...,1]*.09+1)
    return 1-np.where(left,np.minimum(np.minimum(d-W[i]-13+w,p[...,0]-198+w),np.minimum(p[...,1]+338+w,-104-p[...,1])),-40.)/60
def bank(a,k=1.08):
    """Where a line from the middle of the lake reaches the shore."""
    v=np.array([math.cos(a),math.sin(a)]);r=np.arange(20,170,1.);h=np.nonzero(shore(LAKE+v*r[:,None])>k)[0];return LAKE+v*r[h[0] if len(h) else -1]
BZ=gaussian_filter1d(Z,14,mode='nearest')
def ground(p):
    """The lie of the land away from the road."""
    p=np.asarray(p,float).reshape(-1,p.shape[-1] if hasattr(p,'shape') else 2)[:,:2];d,i=TREE.query(p,k=24,workers=4);w=1/(d+4)**3;z=(BZ[i]*w).sum(1)/w.sum(1);near=d[:,0]-W[i[:,0]];z=z-.12
    z+=smooth(20,140,near)*2.2*np.sin(p[:,0]*.021+1)*np.cos(p[:,1]*.017)
    k=shore(p);z=np.where(k<1.35,WATER-1.6+(z-WATER+1.6)*smooth(.86,1.16,k),z)
    # The gorge under the bridge runs from the falls side to the open side.
    a,b=at((BRIDGE[0]+BRIDGE[1])/2),at((BRIDGE[0]+BRIDGE[1])/2,1.);n=(b-a)[:2];t=np.array([n[1],-n[0]]);r=p-a[:2];al=np.abs(r@t);z=np.where((np.abs(r@n)<120)&(al<60),z-(1-smooth(17,39,al))*10.9*(1-smooth(70,120,r@n))*(1-smooth(47,56,-(r@n))),z)
    # Rock rises behind the falls.
    f=np.hypot(*((p-(FALL+[-31,0]))*[1,.62]).T);z=z+10.5*(1-smooth(12,30,f))*smooth(4,13,near);return z
def road():
    """The driven surface: columns across, a row every metre, in the very heights the karts are simulated on."""
    s=np.arange(0,END,1.);s=np.unique(np.r_[s,865.5,866,866.5,867,867.5]);X=np.array([at(a) for a in s]);n=np.array([at(a,1.)[:2]-at(a)[:2] for a in s]);H=np.array([half(a) for a in s])
    out=[]
    for a in range(0,len(s)-1,90):
        g=Mesh();r=range(a,min(a+90,len(s)-1))
        for i in r:
            h0,h1=H[i]+.5,H[i+1]+.5;m=paving(s[i]);cols=max(6,math.ceil(h0*2/1.5));f=lambda k,h,j:X[j]+np.r_[n[j]*(-h+2*h*k/cols),0]
            for k in range(cols):
                x0,x1=-h0+2*h0*k/cols,-h0+2*h0*(k+1)/cols;y0,y1=-h1+2*h1*k/cols,-h1+2*h1*(k+1)/cols;g.quad(f(k,h1,i+1),f(k+1,h1,i+1),f(k+1,h0,i),f(k,h0,i),[(y0/4,s[i+1]/4),(y1/4,s[i+1]/4),(x1/4,s[i]/4),(x0/4,s[i]/4)],m)
            for sd in(-1,1) if not BRIDGE[0]-3<s[i]<BRIDGE[1]+2 else():   # a skirt, so no light shows under the edge
                e0,e1=X[i]+np.r_[n[i]*h0*sd,0],X[i+1]+np.r_[n[i+1]*h1*sd,0];d=np.array([0,0,-1.2]);q=(e1,e0,e0+d,e1+d) if sd>0 else (e0,e1,e1+d,e0+d);g.quad(*q,[(0,0),(.25,0),(.25,.3),(0,.3)],'Kerb',n=np.r_[n[i]*sd,0])
        out.append(dict(g.save('TrackU_Road_%02d'%(a//90)),track=True))
    return out
def paint():
    """Centre dashes and edge lines, a hair above the road."""
    g=Mesh();s=0
    def strip(a,b,x0,x1,m='Paint'):
        while a<b-.01:
            e=min(a+2,b);g.quad(at(e,x0,.012),at(e,x1,.012),at(a,x1,.012),at(a,x0,.012),[(0,0)]*4,m);a=e
    for a in range(44,560,9):
        if abs(a-GATE)>22: strip(a,a+3,-.07,.07)
    for sd in(-1,1):
        for a in range(4,560,4): h=(half(a)+half(a+4))/2-.45;strip(a,a+4,sd*h-.06,sd*h+.06)
    for i in range(9): x=-half(36)+.4+i*1.18;strip(35.2,36.8,x,x+.6)
    return g.save('TrackU_Paint')
def pavements():
    """Walks along both sides, with a kerb. They end in a skirt that sinks into the ground."""
    out=[];s=np.arange(0,END,2.)
    for a in range(0,len(s)-1,110):
        g=Mesh()
        for i in range(a,min(a+110,len(s)-1)):
            m=paving(s[i]);m={'Asphalt':'Yard','Slabs':'Dirt','Yard':'Yard','Setts':'Setts' if s[i]<900 else 'Dirt','Planks':'Rock'}.get(m,m)
            for sd in(-1,1) if not BRIDGE[0]-2<s[i]<BRIDGE[1] else():
                p0,p1=pavement(s[i]),pavement(s[i+1]);h0,h1=half(s[i])+.5,half(s[i+1])+.5;u=.12 if s[i]<1175 or s[i]>1545 else .03;A,B=at(s[i],sd*h0),at(s[i+1],sd*h1);C,D=at(s[i],sd*(h0+p0)),at(s[i+1],sd*(h1+p1));up=np.array([0,0,u]);zc,zd=ground(np.array([C,D]))
                if abs(s[i]-866)<34: up=np.array([0,0,.02])
                q=(B+up,D+up,C+up,A+up) if sd>0 else (D+up,B+up,A+up,C+up);uv=[(0,s[i+1]/3),(p1/3,s[i+1]/3),(p0/3,s[i]/3),(0,s[i]/3)];uv=uv if sd>0 else [uv[1],uv[0],uv[3],uv[2]];g.quad(*q,uv,m,cut=2.,n=(0,0,1));o_=(at(s[i],sd)-at(s[i]))*[1,1,0]
                k=(A,B,B+up,A+up) if sd<0 else (B,A,A+up,B+up);k=(k[3],k[2],k[1],k[0]);g.quad(*k,[(0,0),(.5,0),(.5,.05),(0,.05)],'Kerb',n=-o_)
                dn=np.array([0,0,-1.6]);q=(D+up,C+up,C+dn,D+dn) if sd>0 else (C+up,D+up,D+dn,C+dn);g.quad(*q,[(0,0),(.6,0),(.6,.6),(0,.6)],'Kerb',n=o_)
        out.append(g.save('TrackU_Walk_%02d'%(a//110)))
    return out
def land():
    c=7.;x=np.arange(-190,600,c);y=np.arange(-900,600,c);X,Y=np.meshgrid(x,y,indexing='ij');p=np.c_[X.ravel(),Y.ravel()];z=ground(p);d,i=TREE.query(p);need=W[i]+.5+np.array([pavement(a) for a in S[i]]);z=z-.9*(1-smooth(.5,6.5,d-need));z=z.reshape(X.shape);G=np.gradient(z,c);nn=np.stack([-G[0],-G[1],np.ones_like(z)],-1);nn/=np.linalg.norm(nn,axis=-1,keepdims=True);D=d.reshape(X.shape);SS=S[i].reshape(X.shape);out=[]
    P=np.stack([X,Y,z],-1);cells=[]
    for a in range(0,len(x)-1,38):
        for b in range(0,len(y)-1,38):
            I,J=np.meshgrid(np.arange(a,min(a+38,len(x)-1)),np.arange(b,min(b+38,len(y)-1)),indexing='ij');I=I.ravel();J=J.ravel();g=Mesh();town=((SS[I,J]<860)&(D[I,J]<34));rock=(nn[I,J,2]<.80)
            for m,k in(('Yard',town&~rock),('Grass',~town&~rock),('Rock',rock)):
                if not k.any(): continue
                q=[(I[k]+u,J[k]+v) for u,v in((0,0),(1,0),(1,1),(0,1))]
                for t in((0,1,2),(0,2,3)): V3=np.stack([P[q[e]] for e in t],1);g.tris(V3,V3[...,:2]/4.,m,0,nrm=np.stack([nn[q[e]] for e in t],1))
            out.append(g.save('TrackU_Land_%d_%d'%(a//38,b//38)))
    # Fields beyond, so the horizon is ground and not sky.
    g=Mesh();mid=np.array([205.,-150.]);step=35.;ex=np.arange(x[0],x[-1]+1e-6,step);ex[-1]=x[-1];ey=np.arange(y[0],y[-1]+1e-6,step);ey[-1]=y[-1]
    edge=np.r_[[(a,y[0]) for a in ex],[(x[-1],b) for b in ey[1:]],[(a,y[-1]) for a in ex[::-1][1:]],[(x[0],b) for b in ey[::-1][1:]]];ez=ground(edge)-.9
    def ringat(k,j): v=edge[j]-mid;q=mid+v*k;return np.r_[q,ez[j]*(1-min(1,(k-1)/2))+(13+k)*min(1,(k-1)/2)]
    for k0,k1 in((1.,1.5),(1.5,2.6),(2.6,5.5)):
        for j in range(len(edge)-1):
            q=(ringat(k0,j),ringat(k0,j+1),ringat(k1,j+1),ringat(k1,j));g.quad(*q,[(v[0]/11,v[1]/11) for v in q],'Grass',n=(0,0,1))
    return out+[dict(g.save('TrackU_Fields'),shadow=False)]
# ---- buildings. Where the picture has a balcony the wall really comes forward.
def _rows(e): return list(zip(e,e[1:]))
KIND=dict(Five=dict(w=26.,h=14.6,d=12.,cols=[(.017,.135),(.266,.382),(.617,.733),(.866,.985)],rows=_rows([.055,.236,.432,.626,.818]),out=1.05),Nine=dict(w=25.6,h=25.6,d=13.,cols=[(.0,.252),(.624,.882)],rows=[(.045,1.)],out=1.15))
def block(g,kind,c,y,z,sections=1,lit=.0):
    """c: middle of the front at ground level; the front looks along yaw y."""
    k=KIND[kind];a=math.radians(y);f=np.array([math.cos(a),math.sin(a),0]);r=np.array([math.sin(a),-math.cos(a),0]);w,h,d=k['w'],k['h'],k['d'];up=np.array([0,0,1.]);base=np.array([c[0],c[1],z]);tex=kind
    # Seen from the street, left to right runs along r.
    L=r;tot=w*sections;p=lambda u,v,o=0.:base+L*(u-.5)*tot+up*(1-v)*h+f*o
    for i in range(sections):
        q=lambda u,v,o=0.:p((i+u)/sections,v,o);g.quad(q(0,0),q(1,0),q(1,1),q(0,1),[(0,0),(1,0),(1,1),(0,1)],tex,cut=5.2,n=f)
        for u0,u1 in k['cols']:
            for v0,v1 in k['rows']:
                o=k['out'];g.quad(q(u0,v0,o),q(u1,v0,o),q(u1,v1,o),q(u0,v1,o),[(u0,v0),(u1,v0),(u1,v1),(u0,v1)],tex,cut=5.2,n=f);e=.012
                for A,B,s0 in((u1,u1-e,1),(u0,u0+e,-1)):
                    j=(q(A,v0,o),q(A,v0,0),q(A,v1,0),q(A,v1,o));j=j if s0>0 else (j[1],j[0],j[3],j[2]);g.quad(*j,[(A,v0),(B,v0),(B,v1),(A,v1)],tex,n=L*s0)
                g.quad(q(u0,v0,0),q(u1,v0,0),q(u1,v0,o),q(u0,v0,o),[(0,0),(1,0),(1,.3),(0,.3)],'Roof',n=up);g.quad(q(u0,v1,o),q(u1,v1,o),q(u1,v1,0),q(u0,v1,0),[(0,0),(1,0),(1,.3),(0,.3)],'Roof',n=-up)
    b=-f*d;tl,tr,br,bl=p(0,0),p(1,0),p(1,1),p(0,1);dn=-up*3
    g.quad(tr,tr+b,br+b,br,[(.40,0),(.58,0),(.58,1),(.40,1)] if kind=='Nine' else [(.14,0),(.26,0),(.26,1),(.14,1)],tex,cut=6.,n=L);g.quad(tl+b,tl,bl,bl+b,[(.40,0),(.58,0),(.58,1),(.40,1)] if kind=='Nine' else [(.40,0),(.60,0),(.60,1),(.40,1)],tex,cut=6.,n=-L)
    g.quad(tr+b,tl+b,bl+b,br+b,[(0,0),(sections,0),(sections,1),(0,1)],tex,n=-f);e=.45
    g.quad(tl+b-L*e-f*e+up*.3,tr+b+L*e-f*e+up*.3,tr+L*e+f*e+up*.3,tl-L*e+f*e+up*.3,[(0,0),(tot/4,0),(tot/4,3),(0,3)],'Roof',n=up);g.quad(tl-L*e+f*e+up*.3,tr+L*e+f*e+up*.3,tr+L*e+f*e-up*.15,tl-L*e+f*e-up*.15,[(0,0),(tot/4,0),(tot/4,.1),(0,.1)],'Roof',n=f)
    g.quad(bl+f*.08,br+f*.08,br+dn+f*.08,bl+dn+f*.08,[(0,0),(tot/3,0),(tot/3,1),(0,1)],'Kerb',n=f)
BLOCKS=[]
SQUARES=[(118,1),(300,-1),(486,1),(640,-1)]   # gaps in the rows, each with a circle of dancers
def fits(c,y,w,d,need):
    a=math.radians(y);f=np.array([math.cos(a),math.sin(a)]);r=np.array([math.sin(a),-math.cos(a)]);pts=np.array([c[:2]+r*u*w-f*v*d for u in np.linspace(-.5,.5,9) for v in(0,.5,1)])
    if not clear(pts,need) or (shore(pts)<1.25).any(): return False
    m=c[:2]-f*d/2
    for o,rr in BLOCKS:
        if np.hypot(*(o-m))<(rr+math.hypot(w,d)/2)*.82: return False
    BLOCKS.append((m,math.hypot(w,d)/2));return True
def street_blocks():
    """The rows along Pushkina and round the courtyards, then taller ones behind, then the town's edge."""
    rows=[]
    def tryat(s,sd,back,kind,n=1):
        if back<20 and any(b==sd and abs(s-a)<21 for a,b in SQUARES): return
        k=KIND[kind];p=at(s,sd*(half(s)+pavement(s)+back));y=yaw(s)+(-90 if sd>0 else 90)
        if fits(p,y,k['w']*n,k['d'],3.): rows.append((kind,p,y,n,s))
    for s in np.arange(18,570,3.):
        for sd in(-1,1): tryat(s,sd,2.6,'Five')
    for s in np.arange(600,700,3.):
        for sd in(-1,1): tryat(s,sd,2.2,'Five' if sd>0 else 'Nine')
    for s in np.arange(700,840,3.):
        for sd in(-1,1): tryat(s,sd,7.5,'Five')
    for s in np.arange(10,840,9.):
        for sd in(-1,1): tryat(s,sd,27.,'Nine')
    for s in np.arange(10,840,13.):
        for sd in(-1,1): tryat(s,sd,60.,'Nine')
    # Across the lake and behind the park: the town that the glow and the singing come from.
    for x,y_,a in((178,-190,0),(172,-222,0),(177,-254,0),(172,-288,4),(150,-324,24),(440,-190,185),(446,-250,180),(440,-310,175),(452,-130,200)):
        c=np.array([x,y_,0.])
        if fits(c,a,25.6,13,6): rows.append(('Nine',c,a,1,1000))
    out=[];groups={}
    for r in rows: groups.setdefault((int(r[1][0]//130),int(r[1][1]//130)),[]).append(r)
    for (i,j),rr in groups.items():
        g=Mesh()
        for kind,p,y,n,s in rr: block(g,kind,p,y,float(ground(np.array([p[:2]]))[0])+(.1),n);K_=['','B','C'][int(abs(p[0]*7+p[1]*3))%3];g.K=[kind+K_ if k==kind else k for k in g.K]
        out.append(('Blocks_%d_%d'%(i+3,j+8),g))
    return rows,out
# ---- street furniture
G={}
def part(s,kind='Street'): return G.setdefault('%s_%02d'%(kind,int(s//150)),Mesh())
def wire(m,a,b,sag,n,bulbs=True,power=.0,color=(1.,.72,.38)):
    a,b=np.asarray(a,float),np.asarray(b,float);t=np.linspace(0,1,n+1);P=a+(b-a)*t[:,None];P[:,2]-=sag*4*t*(1-t);h=np.array([0,0,.012])
    for i in range(n):
        for w_ in(1,-1): m.quad(*( (P[i]+h,P[i+1]+h,P[i+1]-h,P[i]-h) if w_>0 else (P[i+1]+h,P[i]+h,P[i]-h,P[i+1]-h)),[(0,0)]*4,'Black')
        if bulbs and i: m.bulb(P[i]-[0,0,.10],.085)
    return P
def pole(m,p,h=6.6): m.beam(p-np.array([0,0,1.]),p+np.array([0,0,h]),.07,'Black')
def lights():
    """Bulbs strung over the street from pole to pole."""
    for s in np.arange(30,556,17):
        if abs(s-GATE)<14: continue
        h=half(s);m=part(s,'Lights');a,b=at(s,-(h+1.5)),at(s,h+1.5);pole(m,a);pole(m,b);e=at(s+17,-(half(s+17)+1.5));up=np.array([0,0,6.5]);P=wire(m,a+up,b+up,.75,14);wire(m,b+up,e+up,.9,16)
        for q,pw in((P[3],1.8),(P[7],2.1),(P[11],1.8)): lamp(q-[0,0,.4],pw,reach=13.)
        q=(b+e)/2+up;lamp(q-[0,0,1.2],1.1,reach=12.)
    for s in np.arange(612,690,13):
        m=part(s,'Lights');h=half(s)+1.4;a,b=at(s,-h),at(s,h);pole(m,a,5.6);pole(m,b,5.6);P=wire(m,a+[0,0,5.5],b+[0,0,5.5],.5,11);lamp(P[4]-[0,0,.4],1.3);lamp(P[8]-[0,0,.4],1.1)
    for s in np.arange(912,1176,22):   # lake: single lamps on the water side
        m=part(s,'Lights');p=at(s,half(s)+1.3);pole(m,p,4.4);q=p+[0,0,4.5];m.bulb(q,.22);lamp(q,2.2,(1.,.78,.48),15.)
    for s in np.arange(1190,1440,19):
        m=part(s,'Lights');sd=1 if int(s/19)%2 else -1;p=at(s,sd*(half(s)+1.1));pole(m,p,3.1);q=p+[0,0,3.2];m.bulb(q,.17);lamp(q,1.9,(1.,.72,.40),13.)
    for s in np.arange(1556,END-2,15):
        m=part(s,'Lights');h=half(s)+1.2;a,b=at(s,-h),at(s,h);pole(m,a);pole(m,b);P=wire(m,a+[0,0,6.5],b+[0,0,6.5],.8,15);e=at(min(s+15,END),h);wire(m,a+[0,0,6.5],e+[0,0,6.5],.8,16)
        for i in(3,8,12): lamp(P[i]-[0,0,.4],1.25,reach=13.)
STALLS=[]
def stall(s,sd,name,roof,w=3.6,goods=None,off=1.35):
    """A frame with a cloth roof, a lettered front and its own bulb, looking at the road."""
    m=part(s,'Stalls');c=at(s,sd*(half(s)+off+1.2),.12);y=yaw(s)+(-90 if sd>0 else 90);a=math.radians(y);f=np.array([math.cos(a),math.sin(a),0]);l=np.array([-math.sin(a),math.cos(a),0]);d=2.3;up=np.array([0,0,1.])
    F,B=c+f*d/2,c-f*d/2
    for q in(F-l*w/2,F+l*w/2): m.beam(q,q+up*2.65,.035,'Metal')
    for q in(B-l*w/2,B+l*w/2): m.beam(q,q+up*2.25,.035,'Metal')
    fl,fr=F+l*w/2+f*.35+up*2.62,F-l*w/2+f*.35+up*2.62;bl,br=B+l*w/2+up*2.25,B-l*w/2+up*2.25   # as seen from the road, l points left
    uv=[(0,0),(w/1.2,0),(w/1.2,2),(0,2)];m.quad(bl,br,fr,fl,uv,roof,.12,n=up);m.quad(fl,fr,br,bl,uv,roof,.30,n=-up)
    m.quad(fl,fr,fr-up*.25,fl-up*.25,[(0,0),(w/1.2,0),(w/1.2,.2),(0,.2)],roof,.15,n=f);m.quad(bl,br,br-up*2.2,bl-up*2.2,[(0,0),(w/1.2,0),(w/1.2,1.6),(0,1.6)],roof,.10,n=f);e_=f*.03;m.quad(bl-e_,br-e_,br-e_-up*2.2,bl-e_-up*2.2,[(0,0),(w/1.2,0),(w/1.2,1.6),(0,1.6)],roof,.04,n=-f)
    sign(m,name,F+f*.42+up*2.86,y+180,w*.98);b=c+up*2.15+f*.3;m.bulb(b,.10);lamp(b,1.7,(1.,.70,.36),7.5)
    if goods: put(goods,c-f*.15,y,1.,220)
    else: m.box(c-l*w*.36+f*.35,l*w*.72,-f*.6,[0,0,.86],'Wood',scale=1.);m.box(c-l*w*.30+f*.30+up*.86,l*w*.60,-f*.45,[0,0,.07],'ClothWhite');put('P_UYoung',c-f*.55,y,1.,200)
    if goods=='P_UKugel': put('P_UTraveller' if len(STALLS)%2 else 'P_UYoung',c-f*.72-l*.4,y,1.,200)
    STALLS.append((s,sd))
def banner(s,name,w,h,cloth=True):
    """Across the road between two poles."""
    m=part(s,'Lights');H=half(s)+1.1;a,b=at(s,-H),at(s,H);pole(m,a,h+.9);pole(m,b,h+.9);c=at(s,0,h);sign(m,name,c,yaw(s),w,glow=.42)
    for v in(.5,-.5):
        up=np.array([0,0,w/8*2*v]);l=at(s,-w/2,h)+up;r=at(s,w/2,h)+up;m.beam(a+[0,0,h+up[2]],l,.012,'Black');m.beam(r,b+[0,0,h+up[2]],.012,'Black')
    lamp(at(s-1.6,0,h+.2),.9,reach=9.)
def dress():
    lights()
    # Bus stop: the race begins between two buses that have just arrived.
    for s,sd,n in((17,1,'bus1'),(27,-1,'bus2')):
        p=at(s,sd*(half(s)+2.7),.1);put('P_UBus',p,yaw(s),1.,500);BUS.append((s,sd));m=part(s,'Stalls')
        q=at(s-1.0,sd*(half(s)+1.27),1.05);sign(m,n,q,yaw(s)+(90 if sd>0 else -90),3.0)
    for s,sd in((8,-1),(38,1),(44,-1),(60,1),(236,-1),(470,1)): put('P_UBags',at(s,sd*(half(s)+2.4),.12),R.uniform(0,360),R.uniform(.92,1.08),260)
    banner(62,'welcome',8.4,5.7);banner(196,'uman',8.4,5.8);banner(480,'year',8.4,5.8)
    names=['cholent','kugel','coffee','sim','bags','soup','fruit'];goods=dict(cholent='P_UCholent',kugel='P_UKugel',coffee='P_UKugel',soup='P_UCholent',fruit='P_UKugel',bags='P_UBags',sim=None);roofs=['ClothRed','ClothBlue','ClothGreen','ClothWhite'];i=0
    for s in np.arange(74,552,13.5):
        if abs(s-GATE)<24: continue
        for sd in(-1,1):
            n=names[(i*3+(sd>0))%7];stall(s+(5 if sd>0 else 0),sd,n,roofs[(i+(sd>0)*2)%4],goods=goods[n]);i+=1
    # The market: roofs shoulder to shoulder on both sides.
    ms=['scarves','fruit','fur','today','scarves','kugel','fur','fruit'];i=0
    for s in np.arange(700,838,5.2):
        for sd in(-1,1):
            if sd>0 and s>826: continue
            n=ms[(i+(sd>0)*3)%8];stall(s,sd,n,roofs[(i*3+(sd>0))%4],w=4.4,goods={'scarves':'P_UBabushka','fur':'P_UBabushka','today':'P_UBabushka','fruit':'P_UKugel','kugel':'P_UKugel'}[n],off=.95)
        i+=1
    for s in np.arange(704,836,8.5): m=part(s,'Lights');h=half(s)+.9;P=wire(m,at(s,-h,3.4),at(s+4,h,3.4)+[0,0,.9],.4,10);lamp(P[5]-[0,0,.3],1.1,reach=9)
    banner(846,'steps',6.8,4.9)
    gate();steps();lakeside();park();bridge();plaza();fronts()
BUS=[]
def fronts():
    """Notices on the blocks: rooms, balconies and hot water, at the height someone taped them."""
    k=['rooms','balcony','hot','street','bags','sim','rooms','hot','balcony']
    for i,(kind,p,y,n,s) in enumerate(ROWS):
        if s>=1000 or not clear(p[:2]+0,0) or TREE.query(p[:2])[0]>half(s)+9.5: continue
        a=math.radians(y);f=np.array([math.cos(a),math.sin(a),0]);l=np.array([-math.sin(a),math.cos(a),0]);z=float(ground(np.array([p[:2]]))[0]);b=np.array([p[0],p[1],z])
        for u,h,nm,w in((R.uniform(-9,-4),4.3 if kind=='Five' else 4.6,k[i%9],4.6),(R.uniform(3,9),7.3 if i%2 else 4.3,k[(i*2+4)%9],3.6)): sign(part(s,'Stalls'),nm,b+f*1.22+l*u+[0,0,h],y+180,w,glow=.22)
def gate():
    s=GATE;m=part(s,'Gate');H=half(s)
    for sd in(-1,1):
        for d in(-1.2,1.2): p=at(s+d,sd*(H+.75));m.beam(p-np.array([0,0,.5]),p+np.array([0,0,5.2]),.11,'Metal')
        # Walk-through frames and a tent for the queue.
        for j in range(2):
            c=at(s,sd*(H+1.75+j*1.25),.12);t=at(s,sd*(H+1.75+j*1.25)+.42,.12)-c;y_=at(s+.6,sd*(H+1.75+j*1.25),.12)-c;m.box(c-t-y_/2,t*.22,y_,[0,0,2.2],'White');m.box(c+t*.78-y_/2,t*.22,y_,[0,0,2.2],'White');m.box(c-t-y_/2+np.array([0,0,2.2]),t*2,y_,[0,0,.22],'White',faces='xXyYZz');m.bulb(c+[0,0,2.52],.07,mat='BulbGreen')
        lamp(at(s-1.5,sd*(H+2),3.2),1.5,(.85,.95,1.),8.)
    a,b=at(s-1.2,-(H+.9),5.0),at(s-1.2,H+.9,5.0);e=at(s+1.2,-(H+.9),5.0)-a;m.box(a,b-a,e,[0,0,.35],'Metal',faces='xXyYZz')
    sign(m,'gate',at(s-1.35,0,5.75),yaw(s),6.6);sign(m,'gate2',at(s+30,-(half(s+30)+1.4),2.3),yaw(s+30)-28,3.2)
    for i in range(7): m.bulb(at(s-1.45,-3.3+i*1.1,4.92),.07)
    lamp(at(s,0,4.6),1.7,(.95,.95,1.),11.)
def steps():
    """Broad stairs beside the jump, for everyone with more sense."""
    m=part(866,'Gate')
    for sd in(-1,1):
        for i in range(22):
            s=860+i*1.55;h=half(s)+.52;z=at(s)[2];z=float(np.interp(s,[850,895],[10.55,6.4]));A,B=at(s,sd*h),at(s,sd*(h+4.2));C=at(s+1.55,sd*h);D=at(s+1.55,sd*(h+4.2))
            for q in(A,B,C,D): q[2]=z
            d=np.array([0,0,-1.6]);q=(C,D,B,A) if sd>0 else (D,C,A,B);m.quad(*q,[(0,0),(1.4,0),(1.4,.5),(0,.5)],'Slabs',cut=2.2,n=(0,0,1));q=(D,C,C+d,D+d) if sd>0 else (C,D,D+d,C+d);m.quad(*q,[(0,0),(1.4,0),(1.4,.5),(0,.5)],'Kerb',n=(C-A)*[1,1,0]);q=(C,A,A+d,C+d) if sd>0 else (A,C,C+d,A+d);m.quad(*q,[(0,0),(.5,0),(.5,.5),(0,.5)],'Kerb',n=(A-B)*[1,1,0])
        lamp(at(868,sd*(half(868)+2),3.6),2.0,reach=13.);m.bulb(at(868,sd*(half(868)+2),3.6),.16);pole(m,at(868,sd*(half(868)+2)),3.5)
def lakeside():
    g=Mesh();c=np.r_[LAKE,WATER]
    for x in np.arange(180,352,8.):
        for y_ in np.arange(-352,-104,8.):
            if shore(np.array([x+4,y_+4]))<1.2: g.quad((x,y_,WATER),(x+8,y_,WATER),(x+8,y_+8,WATER),(x,y_+8,WATER),[(x/6,y_/6),(x/6+1.33,y_/6),(x/6+1.33,y_/6+1.33),(x/6,y_/6+1.33)],'Water',n=(0,0,1))
    EXTRA.append(dict(g.save('TrackU_Lake',light=False),shadow=False))
    sign(part(925,'Stalls'),'lake',at(922,half(922)+2.2,2.3),yaw(922)+24,3.6);m=part(925,'Stalls')
    for d in(-1.3,1.3): p=at(922,half(922)+2.2)+np.array([0,0,0]);
    # A wooden landing on the far bank side of the walk, and lights along the other shore.
    for k in range(40):
        p=bank(math.radians(k*9));z=max(float(ground(np.array([p]))[0]),WATER)
        if not clear(p,9): continue
        q=np.array([*p,z+3.4]);m=part(1000,'Shore');pole(m,q-[0,0,3.4],3.3);m.bulb(q,.26);lamp(q,2.0,reach=14.)
def rail_wall(m,a,b,sd,h=.85,t=.35,mat='Rock',step=2.5):
    s=a
    while s<b-.1:
        e=min(s+step,b);p,q=at(s,sd*(half(s)+.14)),at(e,sd*(half(e)+.14));P,X=at(s,sd*(half(s)+.14+t)),at(e,sd*(half(e)+.14+t));u=np.array([0,0,h]);d=np.array([0,0,-.4]);uv=[(s/2,0),(e/2,0),(e/2,h/2),(s/2,h/2)]
        m.quad(p+u,q+u,q+d,p+d,uv,mat,n=p-P);m.quad(P+u,X+u,X+d,P+d,uv,mat,n=P-p);m.quad(p+u,q+u,X+u,P+u,[(s/2,0),(e/2,0),(e/2,.2),(s/2,.2)],mat,n=u);s=e
def rocks(c,r,n,lo,hi,zoff=0.):
    for _ in range(n):
        a=R.uniform(0,2*math.pi);d=r*math.sqrt(R.random());p=np.array([c[0]+math.cos(a)*d,c[1]+math.sin(a)*d]);k=R.uniform(lo,hi)
        if not clear(p,k*1.25+.6): continue
        put('S_Boulder%d'%R.randrange(4),np.r_[p,float(ground(np.array([p]))[0])-k*.3+zoff],R.uniform(0,360),k,420)
def park():
    m=part(1200,'Park');sign(part(1200,'Stalls'),'park',at(1186,-(half(1186)+2.),3.4),yaw(1186)-20,5.2);sign(part(1290,'Stalls'),'rocks',at(1268,half(1268)+1.5,2.2),yaw(1268)+18,3.2)
    for s,sd,nm in((1186,-1,3.4),(1268,1,2.2),(922,1,2.3)):
        for d in(-.9,.9): p=at(s,sd*(half(s)+(2. if s!=1268 else 1.5))+d*.9);part(s,'Stalls').beam(p-np.array([0,0,.5]),p+np.array([0,0,nm]),.06,'Wood')
    for sd in(-1,1): rail_wall(part(1200,'Park') if sd<0 else part(1350,'Park'),1178,1446,sd)
    # Boulders pile up on the outside of the bends and round the falls.
    for s in np.arange(1185,1446,7.):
        for sd in(-1,1): p=at(s,sd*(half(s)+R.uniform(4,9)));rocks(p[:2],4,3,.5,1.7)
    for sd in(-1,1): rocks(FALL+[3,sd*13.],7,16,1.,2.6);rocks(FALL+[-3,sd*20.],7,12,2.,4.)
    falls(FALL,yaw_=0.,w=13.,h=9.6,z0=at(1300)[2]-1.5,name='A');cliff(np.r_[FALL,at(1300)[2]-3.],0.,42.,12.4)
    a=at((BRIDGE[0]+BRIDGE[1])/2,-46.);falls(a[:2],yaw_=yaw(1490)+90,w=12.,h=8.8,z0=1.9,name='B');cliff(np.r_[a[:2],.4],yaw(1490)+90,40.,11.);rocks(a[:2]+(at(1490)[:2]-a[:2])*.2,16,22,1.2,3.)
    [lamp(np.r_[FALL+[6,k],at(1290)[2]+2.],3.0,(.62,.84,1.),20.) for k in(-7,0,7)];lamp(np.r_[a[:2]+(at(1490)[:2]-a[:2])*.12,8.],2.6,(.62,.84,1.),24.)
def cliff(p,y,w,h,name=[]):
    name.append(1)
    """A broken granite face that the water comes over, lower towards its ends."""
    a=math.radians(y);f=np.array([math.cos(a),math.sin(a),0]);l=np.array([-math.sin(a),math.cos(a),0]);nu,nv=30,9;g=Mesh();rr=np.random.default_rng(3);J=gaussian_filter(rr.normal(size=(nu+1,nv+1)),.8)*3.2
    def v(i,j):
        u=i/nu*2-1;t=j/nv;top=h*(1-.55*abs(u)**2.2);return p+l*u*w/2+f*(-.9-t*2.6-6*u*u+J[i,j]*(.9 if abs(u)>.36 else .35))+np.array([0,0,t*top+(J[i,j]*.35 if j else 0)])
    for i in range(nu):
        for j in range(nv): q=(v(i,j+1),v(i+1,j+1),v(i+1,j),v(i,j));g.quad(*q,[(i*.7,(nv-j-1)*.7),(i*.7+.7,(nv-j-1)*.7),(i*.7+.7,(nv-j)*.7),(i*.7,(nv-j)*.7)],'Rock',n=f)
        a_,b=v(i,nv),v(i+1,nv);g.quad(a_,b,b-f*9,a_-f*9,[(i*.7,0),(i*.7+.7,0),(i*.7+.7,4),(i*.7,4)],'Grass',n=(0,0,1))
    EXTRA.append(g.save('TrackU_Cliff%d'%len(name)))
def falls(p,yaw_,w,h,z0,name):
    """Sheets of water over ledges, and the pool below. The water looks along yaw_."""
    a=math.radians(yaw_);f=np.array([math.cos(a),math.sin(a),0]);l=np.array([-math.sin(a),math.cos(a),0]);g=Mesh();b=np.r_[p,z0];rr=np.random.default_rng(len(name)+ord(name[0]))
    # Three streams, each breaking over two ledges and spreading as it falls.
    for m0,wd,top in((-.34,.20,.93),(.02,.38,1.),(.37,.17,.86)):
        k=max(4,int(wd*w));jit=rr.uniform(-.25,.25,(k+1,6));e=[(-.8,h*top+.15),(.5,h*top),(1.1,h*top-.7),(1.5,h*.55),(2.9,h*.50),(3.5,h*.40),(3.9,-.1)]
        def v(i,n):
            o,z_=e[n];u=(m0+(i/k-.5)*wd*(1+.10*n))*w;edge=(i in(0,k));return b+f*(o+(jit[i,min(n,5)] if n else 0)*.8-(.35 if edge else 0))+l*(u+jit[i,min(n,5)]*.5)+np.array([0,0,z_])
        for n in range(6):
            for i in range(k): L=n*.35;g.quad(v(i,n),v(i+1,n),v(i+1,n+1),v(i,n+1),[(i/2+m0*9,L),(i/2+.5+m0*9,L),(i/2+.5+m0*9,L+.35),(i/2+m0*9,L+.35)],'Falls',.4,n=f+[0,0,.5])
    for i in range(9):   # spray where it lands
        c=b+f*rr.uniform(3.9,5.2)+l*rr.uniform(-.45,.45)*w;R0=rr.uniform(.7,1.4)
        for q in range(7): A,B=(c+np.array([math.cos(t)*R0,math.sin(t)*R0,-.1]) for t in(q/7*2*math.pi,(q+1)/7*2*math.pi));T_=c+[0,0,rr.uniform(.5,.9)];g.tris([A,B,T_] if np.cross(B-A,T_-A)@(A-c)>0 else [B,A,T_],[(q,0),(q+1,0),(q+.5,.5)],'Falls')
    EXTRA.append(dict(g.save('TrackU_Falls'+name),shadow=False));g=Mesh();c=b+f*8+[0,0,.35];n=28;q=[c+f*math.cos(t)*9.+l*math.sin(t)*(w*.9+2)+0 for t in np.linspace(0,2*math.pi,n+1)]
    for i in range(n): x,y=q[i],q[i+1];v=[x,y,c];x2=np.cross(y-x,c-x)[2]>0;v=v if x2 else [y,x,c];g.tris(v,[(t[0]/6,t[1]/6) for t in v],'Water')
    EXTRA.append(dict(g.save('TrackU_Pool'+name,light=False),shadow=False))
def bridge():
    """A narrow stone bridge over the gorge, and the two lines everyone knows."""
    a,b=BRIDGE;m=part(1490,'Bridge')
    for sd in(-1,1):
        s=a-3
        while s<b+2.9:   # iron railing between stone posts
            e=min(s+3.,b+3);p,q=at(s,sd*(half(s)+.42)),at(e,sd*(half(e)+.42));u=np.array([0,0,1.])
            t=at(s+.25,0)-at(s,0);n=at(s,1.)-at(s,0);n[2]=0;t[2]=0;t/=np.linalg.norm(t);m.box(p-t*.17-n*.17-u*.6,n*.34,-t*-.34,u*1.85,'Stone',scale=2.);m.bulb(p+u*1.42,.12);lamp(p+u*1.45,.75,(1.,.70,.36),7.5)
            for h in(.25,.95): m.beam(p+u*h,q+u*h,.028,'Black')
            for k in range(1,9): c=p+(q-p)*k/9;m.beam(c+u*.2,c+u*.97,.013,'Black')
            s=e
        for s in np.arange(a-2,b+2,2.):   # the side wall and arches read as piers over the drop
            p,q=at(s,sd*(half(s)+.5)),at(s+2,sd*(half(s+2)+.5));k=(s-a)/(b-a)*4%1;k2=(s+2-a)/(b-a)*4;k2=1. if abs(k2-round(k2))<1e-6 else k2%1;d0,d1=(1.0+7.6*(1-math.sqrt(max(0,1-(2*v-1)**2))) for v in(k,k2));A,B=np.array([0,0,-d0]),np.array([0,0,-d1]);r=(q,p,p+A,q+B) if sd>0 else (p,q,q+B,p+A);r=(r[1],r[0],r[3],r[2]);m.quad(*r,[(s/2,0),(s/2+1,0),(s/2+1,d1/2),(s/2,d0/2)],'Stone',n=p-at(s,0,0))
    for s in np.arange(a-2,b+2,2.):   # underneath
        k=(s-a)/(b-a)*4%1;k2=((s+2-a)/(b-a)*4);k2=1. if abs(k2-round(k2))<1e-6 else k2%1;d0,d1=(1.0+7.6*(1-math.sqrt(max(0,1-(2*v-1)**2))) for v in(k,k2));A,B=at(s,-half(s)-.5,-d0),at(s,half(s)+.5,-d0);C,D=at(s+2,half(s+2)+.5,-d1),at(s+2,-half(s+2)-.5,-d1);m.quad(A,B,C,D,[(0,0),(2.5,0),(2.5,1),(0,1)],'Stone',n=(0,0,-1))
    for k in(1,2,3):   # piers where the arches meet, down into the water
        s=a+(b-a)*k/4;u=np.array([0,0,1.]);f=at(s+1.1,0)-at(s-1.1,0);c=at(s-1.1,-half(s)-.52);m.box(c-u*12.5,f*[1,1,0],(at(s-1.1,half(s)+.52)-c)*[1,1,0],u*10.4,'Stone')
    for s,n,h in((a+5,'bridge',4.5),(b-6,'fear',4.5)):
        H=half(s)+.42;p,q=at(s,-H),at(s,H);u=np.array([0,0,1.])
        for c in(p,q): m.beam(c-u*.5,c+u*(h+.9),.13,'Wood')
        w=7.2;sign(m,n,at(s,0,h+.15),yaw(s),w,glow=.62);t=at(s-.12,0)-at(s,0)
        for v in(h+1.2,h-.9): m.beam(at(s,-w/2-.2,v),at(s,w/2+.2,v),.10,'Wood')
        for i in range(9): m.bulb(at(s-.25,-w/2+.2+i*(w-.4)/8,h+1.36),.075)
        lamp(at(s-2.2,0,h+.4),1.7,reach=10.)
    w=Mesh();c=at(1490);n=at(1490,1.)-c;t=np.array([n[1],-n[0],0]);z=np.array([0,0,1.9-c[2]])   # the stream below
    w.quad(c-n*46+t*23+z,c+n*90+t*23+z,c+n*90-t*23+z,c-n*46-t*23+z,[(0,0),(23,0),(23,7),(0,7)],'Water',n=(0,0,1))
    EXTRA.append(dict(w.save('TrackU_Stream',light=False),shadow=False));g=at(1490,14);rocks(g[:2],26,60,.8,2.6)
def plaza():
    for s in np.arange(1552,1738,6.): lamp(at(s,0,4.4),.45,reach=14.)   # the strings overlap here, so no dark patches between them
    banner(1562,'year',8.6,6.1)
    for s,sd,n in((1600,-1,'home'),(1640,1,'coffee'),(1668,-1,'kugel'),(1690,1,'cholent')): stall(s,sd,n,['ClothRed','ClothWhite','ClothBlue','ClothGreen'][int(s)%4],goods=dict(home='P_UBags',coffee='P_UKugel',kugel='P_UKugel',cholent='P_UCholent')[n],off=1.6)
def cloud(m,name):
    return m.save('TrackU_'+name)
# ---- people: near ones are models, the thousands are cards
def crowds():
    men=['P_UElder','P_UTraveller','P_UYoung'];busy=[(a,b) for a,b in STALLS]
    free=lambda s,sd,r=2.7:all(abs(s-a)>r or sd!=b for a,b in busy) and all(abs(s-a)>6.2 or sd!=b for a,b in BUS)
    ringed=lambda s,sd:any(b==sd and abs(s-a)<5 for a,b in SQUARES+PLAZA)
    for a,b,gap in((4,560,3.0),(604,690,5.),(1185,1300,14.),(1546,END-3,2.2)):
        s=a
        while s<b:
            s+=R.uniform(.5,1.5)*gap
            for sd in(-1,1):
                if s>b or not free(s,sd) or ringed(s,sd) or abs(s-GATE)<3.5: continue
                k=men[0] if R.random()<.52 else men[1] if R.random()<.55 else men[2];o=half(s)+R.uniform(1.15,3.4);y=yaw(s)+(-90 if sd>0 else 90)+R.uniform(-35,35)
                if k==men[1]: y=yaw(s)+R.choice((0,180))+R.uniform(-15,15);o=half(s)+R.uniform(1.9,3.9)
                put(k,at(s,sd*o,.12 if s<1175 or s>1545 else .03),y,R.uniform(.93,1.05),150)
    # Circles of dancers: the whole ring turns in the shader.
    for s,sd in SQUARES+PLAZA:
        p=at(s,sd*(half(s)+(6.8 if s<700 else 5.6)));q=np.r_[p[:2],0]
        if not clear(q,3.4): continue
        q[2]=max(float(ground(np.array([q[:2]]))[0]),at(s)[2]+.02);RINGS.append(q);put('TrackU_Ring',q,0,1.,320);lamp(q+[0,0,4.6],2.6,reach=13.);m=part(s,'Lights');c=q+[0,0,5.4]
        for k in range(6):   # a wheel of bulbs over their heads
            e=q+np.array([math.cos(k*math.pi/3+.3)*6.2,math.sin(k*math.pi/3+.3)*6.2,4.4])
            if TREE.query(e[:2])[0]>half(s)+.8: wire(m,c,e,.35,7);pole(m,e-[0,0,4.4],4.4)
    # Far away, a sea of white shirts: the other shore, the side streets, the hill behind the finish.
    def field(c,rx,ry,n,yaw_,cull=900,need=7.):
        for _ in range(n):
            a=R.uniform(0,2*math.pi);d=math.sqrt(R.random());p=np.array([c[0]+math.cos(a)*d*rx,c[1]+math.sin(a)*d*ry])
            if clear(p,need) and shore(p)>1.06 and not any(np.hypot(*(p-o))<r*.80 for o,r in BLOCKS): put('TrackU_Crowd%d'%R.randrange(4),np.r_[p,float(ground(np.array([p]))[0])-.05],yaw_+R.uniform(-14,14),R.uniform(.92,1.06),cull)
    field((190,-215),9,70,110,0);field((205,-330),26,12,40,60)
    # Pushkina: shoulder to shoulder against the walls, and deep in the squares.
    for s in np.arange(6,560,4.6):
        for sd in(-1,1):
            if abs(s-GATE)<9 or any(b==sd and abs(s-a)<7 for a,b in SQUARES+BUS): continue
            for o in(4.5,6.1): put('TrackU_Crowd%d'%R.randrange(4),at(s+R.uniform(-1.5,1.5),sd*(half(s)+o+R.uniform(-.3,.3)),.02),yaw(s)+(-90 if sd>0 else 90)+R.uniform(-9,9),R.uniform(.92,1.04),320)
    for s,sd in SQUARES:
        for k in range(26): u=R.uniform(-15,15);o=R.uniform(12.5,20) if abs(u)<8 else R.uniform(7,20);p=at(s+u,sd*(half(s)+o));put('TrackU_Crowd%d'%R.randrange(4),np.r_[p[:2],float(ground(np.array([p[:2]]))[0])],yaw(s)+(-90 if sd>0 else 90)+R.uniform(-25,25),R.uniform(.92,1.04),260)
    for s in np.arange(1548,END-2,5.2):
        for sd in(-1,1):
            if any(b==sd and abs(s-a)<8 for a,b in PLAZA): continue
            for o in(5.,7.5,10.5): p=at(s+R.uniform(-2,2),sd*(half(s)+o));put('TrackU_Crowd%d'%R.randrange(4),np.r_[p[:2],float(ground(np.array([p[:2]]))[0])],yaw(s)+(-90 if sd>0 else 90)+R.uniform(-12,12),R.uniform(.92,1.05),420)
    p=at(END-6);field((p[0]-6,p[1]-52),62,26,210,90);p=at(1650,-44);field(p[:2],22,40,70,yaw(1650)+90);p=at(1650,44);field(p[:2],22,40,70,yaw(1650)-90)
RINGS=[];EXTRA=[];PLAZA=[(1580,-1),(1614,1),(1655,-1),(1706,1),(1716,-1)]
def hides(p):
    """Keep the water in sight: the falls ahead of the bend, the gorge under the bridge, and the lake from the road."""
    d,i=TREE.query(p);s=S[i];c=at(1492);n=(at(1492,1.)-c)[:2];r=p-c[:2]
    if abs(r@np.array([n[1],-n[0]]))<24 and abs(r@n)<62: return True
    if FALL[0]-14<p[0]<FALL[0]+34 and abs(p[1]-FALL[1])<24: return True
    if 1205<s<1300 and d<W[i]+13: return True
    return 885<s<1185 and (p-Q[i])@N[i]<0 and d<48
def trees():
    def tree(p,kind=None,k=None):
        p=np.asarray(p)[:2]
        if not clear(p,2.6) or shore(p)<1.08 or hides(p) or any(np.hypot(*(p-o))<r*.86 for o,r in BLOCKS) or any(np.hypot(*(p-q[:2]))<6 for q in RINGS): return
        k=k or R.uniform(.85,1.2);put(kind or R.choice(('TrackU_Poplar','TrackU_Chestnut','TrackU_Chestnut')),np.r_[p,float(ground(np.array([p]))[0])-.15],R.uniform(0,360),k,1200)
    for s in np.arange(6,560,15):
        for sd in(-1,1): tree(at(s+R.uniform(-4,4),sd*(half(s)+pavement(s)+1.1)),'TrackU_Chestnut',R.uniform(.55,.75))
    for s in np.arange(890,1180,8): tree(at(s,half(s)+R.uniform(7,20)));tree(at(s,half(s)+R.uniform(20,60)),'TrackU_Poplar')
    for s in np.arange(1180,END,5):
        for sd in(-1,1): tree(at(s,sd*(half(s)+R.uniform(9,26))));tree(at(s,sd*(half(s)+R.uniform(26,70))))
    for k in range(48): a=math.radians(k*7.5);tree(LAKE+(bank(a)-LAKE)*R.uniform(1.03,1.2),R.choice(('TrackU_Poplar','TrackU_Chestnut')))
    for _ in range(420):
        a=R.uniform(0,2*math.pi);d=R.uniform(260,560);p=np.array([200+math.cos(a)*d*.9,-150+math.sin(a)*d*1.35]);tree(p,'TrackU_Poplar' if R.random()<.6 else 'TrackU_Chestnut',R.uniform(1.,1.5))
def barriers():
    """What stands on the edge the karts are held to."""
    def line(a,b,kinds,gap=2.):
        for sd in(-1,1):
            s=np.arange(a,b,.25);e=np.array([at(x,sd*(half(x)+.24)) for x in s]);d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(e[:,:2],axis=0),axis=1))];k=max(1,round(d[-1]/gap));t=np.linspace(0,d[-1],k+1);q=np.stack([np.interp(t,d,e[:,i]) for i in range(3)],1)
            for j,(u,v) in enumerate(zip(q,q[1:])): m=(u+v)/2;y=math.degrees(math.atan2(v[1]-u[1],v[0]-u[0]));pt=math.degrees(math.atan2(v[2]-u[2],np.hypot(*(v-u)[:2])));put(kinds[j%len(kinds)],m,y if sd>0 else y+180,1.,420,pt if sd>0 else -pt)
    line(0,572,['E_Steel']);line(572,618,['E_TyresRed']);line(618,664,['E_Steel']);line(664,698,['E_TyresRed']);line(698,742,['E_Steel']);line(742,772,['E_TyresRed']);line(772,858,['E_Steel']);line(893,1178,['E_Steel']);line(1540,END,['E_Steel'])
    for a,b,sd,n in((580,604,-1,'E_ArrowR'),(668,690,1,'E_ArrowL'),(745,766,-1,'E_ArrowR'),(1206,1226,1,'E_ArrowL'),(1296,1314,-1,'E_ArrowR')):
        for s in np.arange(a,b,4.): put(n,at(s,sd*(half(s)+1.)),yaw(s)+(0),1.,400)
    for n,s in(('Arch_Start',36.),('Arch_Finish',END-26.)):
        for k in(n,'ArchTruss'): put(k,at(s),yaw(s),1.,900)
    put('G_Line',at(36,0,.02),yaw(36),1.,300);put('G_Line',at(END-26,0,.02),yaw(END-26),1.,300)
if __name__=='__main__':
    MESH.mkdir(parents=True,exist_ok=True)
    for f in MESH.glob('*.tlv'): f.unlink()
    ROWS,bl=street_blocks();dress();crowds();trees();barriers()
    out=road()+pavements()+land()+[paint()]+EXTRA
    for n,g in bl: out.append(g.save('TrackU_'+n))
    for n,g in G.items(): out.append(dict(g.save('TrackU_'+n),shadow=not n.startswith('Lights')))
    L=dict(home=HOME.tolist(),meshes=out,sets=[dict(mesh=m,cull=c,at=v) for (m,c),v in INST.items()],rings=[q.tolist() for q in RINGS],glow=[[128.,-236.,16.]],song=[138.,-236.,12.])
    (OUT/'level.json').write_text(json.dumps(L));print('meshes',len(out),'faces',sum(m['faces'] for m in out),'draws about',sum(len(m['mats']) for m in out),'lamps',len(LAMPS),'blocks',len(ROWS));print({m:len(v) for (m,c),v in INST.items()})
