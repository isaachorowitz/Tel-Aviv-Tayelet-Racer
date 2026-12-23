"""blender -b -P landmarks_north.py [-- Name Name ... | -- textures] : the landmark hotels on the north half of the seafront, built on their map outlines.
World metres: x east, y south, z up. A facade frame runs u to the viewer's right, d out of the wall, z up. Out: L_*.tlv, T_LN_*.png, landmarks/north.json."""
import sys,pathlib,json,math;sys.path.insert(0,str(pathlib.Path(__file__).parent))
from artkit import *
from mathutils import geometry,Vector
from mathutils.bvhtree import BVHTree
LM=ROOT/'world/race/landmarks';FP=json.loads((LM/'footprints.json').read_text())['north'];ARGS=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
# ---------------------------------------------------------------- materials
def srgb(r,g,b): return tuple(round(((c/255+.055)/1.055)**2.4 if c>10 else c/255/12.92,4) for c in(r,g,b))
MAT={}
def mat(k,rgb,rough=.8,tex=None,tile=None,metal=0,**sc):
    m=dict(mi='LN_'+k,master='M_Building');m.update({'tex':tex} if tex else {});m['vectors']=dict(Tint=[round(float(c),4) for c in rgb]);m['scalars']=dict(RoughScale=rough,Metal=metal,**({'Tile':tile} if tile else {}),**sc);MAT[k]=m
mat('White',(.80,.80,.77),.8,'LN_Plaster',6.);mat('Cream',(.70,.655,.56),.85,'LN_Plaster',6.);mat('Pale',(.62,.60,.55),.85,'LN_Plaster',6.);mat('Pink',(.70,.57,.47),.85,'LN_Relief',5.);mat('Concrete',(.44,.43,.41),.9,'LN_Plaster',5.)
mat('Panel',(.60,.62,.63),.7,'LN_Panel',6.);mat('Ribbed',(.64,.59,.51),.9,'LN_Ribbed',2.4);mat('RibbedWhite',(.74,.73,.70),.9,'LN_Ribbed',4.8);mat('Slab',(.66,.63,.57),.85,'LN_Courses',6.)
mat('Stone',(.56,.49,.39),.8,'LN_Stone',4.8);mat('StonePale',(.64,.60,.52),.8,'LN_Stone',4.8);mat('Brown',(.36,.22,.155),.75,'LN_Stone',4.8);mat('SheratonStone',(.43,.31,.225),.8,'LN_Stone',4.8);mat('Block',(.52,.42,.29),.9,'LN_Block',3.);mat('Tan',(.52,.41,.28),.85,'LN_Plaster',6.)
mat('Shutter',(.30,.26,.20),.65,'LN_Slats',1.2);mat('Blind',(.62,.62,.59),.6,'LN_Slats',1.2);mat('Wood',(.17,.075,.045),.75,'LN_Wood',1.2);mat('Brick',(.42,.13,.05),.85,'LN_Brick',1.6);mat('Screen',(.72,.72,.69),.7,'LN_Perf',1.6)
mat('Glass',(.02,.035,.045),.05);mat('GlassBronze',(.045,.036,.03),.06);mat('GlassTeal',(.022,.095,.105),.05);mat('GlassAqua',(.045,.19,.205),.06);mat('GlassLight',(.10,.15,.17),.08);mat('RailGlass',(.075,.115,.125),.06);mat('Curtain',(.46,.42,.35),.6);mat('CurtainTeal',(.03,.22,.25),.5);mat('Room',(.035,.032,.03),.9)
mat('Frame',(.72,.72,.70),.45);mat('FrameDark',(.03,.03,.032),.45);mat('FrameBrown',(.16,.05,.02),.5);mat('Steel',(.33,.34,.35),.35,None,None,1);mat('Rail',(.09,.09,.09),.5);mat('SkyBlue',(.03,.15,.36),.5);mat('Black',(.012,.012,.013),.5);mat('Sill',(.33,.39,.45),.7);mat('Roof',(.36,.35,.33),.95,'LN_Plaster',5.);mat('Plant',(.40,.41,.42),.6);mat('Pool',(.01,.30,.36),.08)
mat('SignOrange',(.80,.085,.02),.5,Glow=.25);mat('SignPink',(.34,.012,.12),.5,Glow=.6);mat('SignDark',(.03,.028,.027),.5);mat('SignWhite',(.85,.85,.83),.5);mat('SignBronze',(.22,.13,.05),.4);mat('SignRed',(.45,.02,.02),.5);mat('Lamp',(.9,.72,.45),.4,Glow=1.)
# ---------------------------------------------------------------- mesh builder
class F:
    """A wall frame: o is the left end seen from outside, n the outward normal."""
    def __init__(s,o,n):
        n=np.array(n,float);s.n=n/np.linalg.norm(n);s.o=np.array(o,float);s.u=np.array([s.n[1],-s.n[0]]);s.L=0
    def at(s,u,d,z): p=s.o+s.u*u+s.n*d;return (p[0],p[1],z)
    def shift(s,u=0,d=0): f=F(s.o+s.u*u+s.n*d,s.n);f.L=s.L-u;return f
    def side(s,u,right,d=0):
        """The return wall at u, facing right (or left) along the facade. Its own u=0 is at the viewer's left."""
        return F(s.o+s.u*u+s.n*d,s.u if right else -s.u)
def wall_of(a,b,inside):
    a,b=np.array(a,float),np.array(b,float);t=b-a;n=np.array([t[1],-t[0]])
    if np.dot(n,(a+b)/2-np.array(inside))<0: n=-n
    f=F(a,n)
    if np.dot(b-a,f.u)<0: f=F(b,n)
    f.L=float(np.hypot(*t));return f
def area(p): p=np.array(p);return .5*float(np.dot(p[:,0],np.roll(p[:,1],-1))-np.dot(p[:,1],np.roll(p[:,0],-1)))
def edges(poly,lo=0.):
    """Wall frames for every outline edge longer than lo; normals point away from the polygon whatever its winding."""
    p=np.array(poly,float);s=np.sign(area(p));r=[]
    for a,b in zip(p,np.roll(p,-1,0)):
        t=b-a;L=np.hypot(*t)
        if L<=lo: continue
        n=np.array([t[1],-t[0]])*s;f=F(a,n)
        if np.dot(t,f.u)<0: f=F(b,n)
        f.L=float(L);r.append(f)
    return r
def edge(poly,i,j=None):
    """One outline edge as a wall frame. The outward side comes from the winding, so it holds on concave corners too."""
    p=np.array(poly,float);s=np.sign(area(p));a,b=p[i],p[(i+1)%len(p)];t=b-a;n=np.array([t[1],-t[0]])*s;f=F(a,n)
    if np.dot(t,f.u)<0: f=F(b,n)
    f.L=float(np.hypot(*t));return f
def clip(poly,o,n):
    """Keep the part of a polygon where (p-o).n <= 0."""
    p=[np.array(q,float) for q in poly];r=[]
    for a,b in zip(p,p[1:]+p[:1]):
        x,y=np.dot(a-o,n),np.dot(b-o,n)
        if x<=0: r.append(a)
        if (x<0<y) or (y<0<x): r.append(a+(b-a)*x/(x-y))
    return r
def inset(poly,d):
    p=np.array(poly,float);s=np.sign(area(p));e=np.roll(p,-1,0)-p;L=np.linalg.norm(e,axis=1);k=L>.02;p=p[k];e=np.roll(p,-1,0)-p;e/=np.linalg.norm(e,axis=1)[:,None];n=np.c_[e[:,1],-e[:,0]]*s;m=n+np.roll(n,1,0);m/=np.maximum((m*n).sum(1),.5)[:,None];return p-m*d
def seen_from_behind(P,N):
    """Triangles whose back a player could see: rays from all round the building, started outside it at street level or higher."""
    k=len(P);zg=float(P[...,2].min())+2.2;V=P.reshape(-1,3).tolist()+[[-400,-400,zg],[400,-400,zg],[400,400,zg],[-400,400,zg]];t=BVHTree.FromPolygons(V,np.arange(k*3).reshape(-1,3).tolist()+[[k*3,k*3+1,k*3+2],[k*3,k*3+2,k*3+3]]);lo,hi=P.min((0,1)),P.max((0,1));c=(lo+hi)/2;rad=np.linalg.norm(hi-lo)/2+5;C=np.array([[x,q,z] for x in(lo[0],hi[0]) for q in(lo[1],hi[1]) for z in(lo[2],hi[2])])-c;up=Vector((.01,.02,1));hit=set()
    for el in(3,-12,30):
        for yw in range(0,360,15):
            e,y=np.radians([el,yw]);d=np.array([np.cos(e)*np.cos(y),np.cos(e)*np.sin(y),-np.sin(e)]);u=np.array([-np.sin(y),np.cos(y),0]);v=np.cross(d,u);w=np.abs(C@np.c_[u,v]).max(0);D=Vector(d)
            for a in np.linspace(-w[0],w[0],56):
                for q in np.linspace(-w[1],w[1],40):
                    S=c+u*a+v*q-d*rad
                    if S[2]<zg+.05:
                        if d[2]<=0: continue
                        S=S+d*((zg+.05-S[2])/d[2])
                        if t.ray_cast(Vector(S),up)[2] is not None: continue
                    h=t.ray_cast(Vector(S),D)[2]
                    if h is not None and h<k and N[h]@d>.01: hit.add(h)
    return np.array(sorted(hit),int)
class Building:
    def __init__(s,name,origin,replaces,seed=1):
        s.name=name;s.o=[float(origin[0]),float(origin[1]),float(origin[2])];s.rep=replaces;s.mats=[];s.T=[];s.boxes={};s.r=np.random.default_rng(seed)
    def slot(s,k):
        if k not in s.mats: assert k in MAT,k;s.mats.append(k)
        return s.mats.index(k)
    def tris(s,m,P,N,U): s.T.append((np.asarray(P,float).reshape(-1,3,3),np.asarray(N,float).reshape(-1,3,3),np.asarray(U,float).reshape(-1,3,2),s.slot(m)))
    def quad(s,m,f,u0,u1,z0,z1,d=0.): s.boxes.setdefault(id(f),(f,[]))[1].append((u0,u1,d-1e-4,d,z0,z1,s.slot(m),1))
    def box(s,m,f,u0,u1,d0,d1,z0,z1,faces='flrtu'):
        k=sum(1<<'fblrtu'.index(c) for c in faces);s.boxes.setdefault(id(f),(f,[]))[1].append((min(u0,u1),max(u0,u1),min(d0,d1),max(d0,d1),min(z0,z1),max(z0,z1),s.slot(m),k))
    def poly(s,m,pts,up=1):
        """Horizontal polygon, any shape. pts are (x,y,z)."""
        v=[Vector(map(float,p)) for p in pts];t=geometry.tessellate_polygon([v]);P=np.array([[tuple(v[i]) for i in q] for q in t])
        if len(P): N=np.zeros_like(P);N[...,2]=up;s.tris(m,P,N,P[...,:2])
    def prism(s,m,poly,z0,z1,top=None,under=None,skip=None):
        c=0.
        for f in edges(poly,.01):
            if not(skip and skip(f)): s.quad(m,f,0,f.L,z0,z1)
        if top is not False: s.poly(top or m,[(*p,z1) for p in poly],1)
        if under: s.poly(under,[(*p,z0) for p in poly],-1)
    def parapet(s,m,poly,z,h=1.,t=.25,cap=None):
        q=inset(poly,t);s.prism(m,poly,z,z+h,top=False);e=edges(poly,.01);p=np.array(poly);k=len(q)
        for f in edges(q,.05): g=F(f.o+f.u*f.L,-f.n);s.quad(m,g,0,f.L,z,z+h)
        if k==len(p):
            for i in range(k):
                j=(i+1)%k;P=[(*p[i],z+h),(*p[j],z+h),(*q[j],z+h),(*q[i],z+h)];P=np.array([[P[0],P[1],P[2]],[P[0],P[2],P[3]]]);N=np.zeros_like(P);N[...,2]=1;s.tris(cap or m,P,N,P[...,:2])
    def wall(s,m,f,u0,u1,z0,z1,holes=(),d=0.,reveal=.25,rm=None,floor=None):
        """A wall with rectangular openings (u0,u1,z0,z1) and real reveals."""
        h=[(max(a,u0),min(b,u1),max(c,z0),min(e,z1)) for a,b,c,e in holes];h=[q for q in h if q[1]-q[0]>.02 and q[3]-q[2]>.02]
        us=sorted({round(x,3) for x in [u0,u1]+[q for w in h for q in w[:2]]});zs=sorted({round(x,3) for x in [z0,z1]+[q for w in h for q in w[2:]]});M=np.ones((len(us)-1,len(zs)-1),bool);uc=np.array([(a+b)/2 for a,b in zip(us,us[1:])]);zc=np.array([(a+b)/2 for a,b in zip(zs,zs[1:])])
        for a,b,c,e in h: M[np.ix_((uc>a)&(uc<b),(zc>c)&(zc<e))]=False
        for i in range(len(uc)):
            for j in range(len(zc)):
                if M[i,j]: s.quad(m,f,us[i],us[i+1],zs[j],zs[j+1],d)
        for a,b,c,e in h:
            r=rm or m;s.box(r,f,a-1e-4,a,d-reveal,d,c,e,'r');s.box(r,f,b,b+1e-4,d-reveal,d,c,e,'l');s.box(floor or r,f,a,b,d-reveal,d,c-1e-4,c,'t');s.box(r,f,a,b,d-reveal,d,e,e+1e-4,'u')
    def win(s,f,u0,u1,z0,z1,d=-.2,fr='Frame',split=(.62,),transom=None,glass='Glass',fw=.06,curt=.35,cm=('Curtain','Curtain','Blind'),open_=0.):
        """Glass, a drawn curtain or a blind now and then, and a real frame."""
        W,H=u1-u0,z1-z0;s.quad(glass,f,u0,u1,z0,z1,d);x=s.r.random()
        if x<curt:
            c=cm[s.r.integers(len(cm))];k=s.r.uniform(.25,1.)
            if 'Blind' in c: s.quad(c,f,u0,u1,z1-H*k,z1,d+.012)
            elif s.r.random()<.5: s.quad(c,f,u0,u0+W*k*.6,z0,z1,d+.012)
            else: s.quad(c,f,u1-W*k*.6,u1,z0,z1,d+.012)
        t=fw;p=d+.07
        s.box(fr,f,u0,u0+t,d,p,z0,z1,'fr');s.box(fr,f,u1-t,u1,d,p,z0,z1,'fl');s.box(fr,f,u0,u1,d,p,z1-t,z1,'fu');s.box(fr,f,u0,u1,d,p,z0,z0+t,'ft')
        for k in split: s.box(fr,f,u0+W*k-t/2,u0+W*k+t/2,d,p,z0,z1,'flr')
        if transom: s.box(fr,f,u0,u1,d,p,z0+H*transom-t/2,z0+H*transom+t/2,'ftu')
    def rail(s,f,u0,u1,z,h=1.05,d=0.,kind='glass',ends=0.,m='Rail'):
        """Balcony front at d, with returns of length ends."""
        if kind=='glass':
            s.box('RailGlass',f,u0,u1,d-.03,d,z+.06,z+h-.04,'fbt');s.box('Frame',f,u0,u1,d-.05,d+.02,z+h-.05,z+h,'fbtulr')
            for u in np.linspace(u0,u1,max(2,int((u1-u0)/1.4)+1)): s.box('Frame',f,u-.02,u+.02,d-.05,d+.015,z,z+h,'flr')
        else:
            for k in np.linspace(.18,h-.03,kind if isinstance(kind,int) else 5): s.box(m,f,u0,u1,d-.03,d,z+k-.022,z+k+.022,'fbtu')
            for u in np.linspace(u0+.02,u1-.02,max(2,int((u1-u0)/1.5)+1)): s.box(m,f,u-.02,u+.02,d-.04,d+.01,z,z+h,'flr')
        if ends:
            g='RailGlass' if kind=='glass' else m
            for u in(u0,u1): s.box(g,f,u-.015,u+.015,d-ends,d,z+.06,z+h-.02,'lrt')
    def lathe(s,m,c,prof,n=48,a0=0.,a1=360.,smooth=True,flip=False):
        a=np.radians(np.linspace(a0,a1,n+1));dr=np.array([np.cos(a),np.sin(a)]).T
        for (r0,z0),(r1,z1) in zip(prof,prof[1:]):
            L=math.hypot(r1-r0,z1-z0)
            if L<1e-6: continue
            nr,nz=(z1-z0)/L,-(r1-r0)/L
            if flip: nr,nz=-nr,-nz
            for i in range(n):
                x,y=dr[i],dr[i+1];q=[(*(c+x*r0),z0),(*(c+y*r0),z0),(*(c+y*r1),z1),(*(c+x*r1),z1)];nn=[(*(v*nr),nz) for v in((x,y,y,x) if smooth else [(x+y)/2]*4)];w=max(r0,r1);u=[(a[i]*w,0),(a[i+1]*w,0),(a[i+1]*w,L),(a[i]*w,L)]
                if abs(z1-z0)<1e-6: u=[p[:2] for p in q]
                else: u=[(p[0],p[1]+z0) for p in u]
                s.tris(m,[[q[0],q[1],q[2]],[q[0],q[2],q[3]]],[[nn[0],nn[1],nn[2]],[nn[0],nn[2],nn[3]]],[[u[0],u[1],u[2]],[u[0],u[2],u[3]]])
    def cyl(s,m,p,r,z0,z1,n=12): s.lathe(m,np.array(p,float),[(r,z0),(r,z1),(0,z1)],n)
    def text(s,m,f,t,u,z,h,d=.05,depth=.12,font='Arial Bold',align='CENTER',space=1.):
        """Lettering as real geometry, h is the cap height."""
        c=bpy.data.curves.new('t','FONT');p=pathlib.Path('/System/Library/Fonts/Supplemental/%s.ttf'%font);c.font=bpy.data.fonts.load(str(p),check_existing=True) if p.exists() else c.font
        c.body=t;c.size=h/.716;c.extrude=depth/2;c.align_x=align;c.resolution_u=3;c.space_character=space;o=bpy.data.objects.new('t',c);bpy.context.scene.collection.objects.link(o);e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());me=e.to_mesh();me.calc_loop_triangles()
        v=np.array([w.co[:] for w in me.vertices]).reshape(-1,3);q=np.array([w.vertices[:] for w in me.loop_triangles]);N=np.array([w.normal[:] for w in me.loop_triangles]);keep=N[:,2]>-.5;q,N=q[keep],N[keep];e.to_mesh_clear();bpy.data.objects.remove(o)
        g=lambda a,b,c:np.stack([f.o[0]+f.u[0]*a+f.n[0]*b,f.o[1]+f.u[1]*a+f.n[1]*b,c],-1);P=g(v[:,0]+u,v[:,2]+d+depth/2,v[:,1]+z)[q];n=np.stack([f.u[0]*N[:,0]+f.n[0]*N[:,2],f.u[1]*N[:,0]+f.n[1]*N[:,2],N[:,1]],-1);s.tris(m,P,np.repeat(n[:,None],3,1),v[q][...,:2])
    def surface(s,m,f,u,z,d,fld=None,back=False):
        """A height field over the wall, kept where fld>0 with its edge cut smoothly."""
        G=np.stack([u,z],-1);H=d;gu=np.gradient(H,u[:,0],axis=0);gz=np.gradient(H,z[0],axis=1);sg=-1 if back else 1;I=np.arange(u.size).reshape(u.shape);a,b,c,e=I[:-1,:-1].ravel(),I[1:,:-1].ravel(),I[1:,1:].ravel(),I[:-1,1:].ravel();T=np.r_[np.c_[a,b,c],np.c_[a,c,e]]
        X=np.c_[u.ravel(),z.ravel(),H.ravel(),(-gu*sg).ravel(),(-gz*sg).ravel(),np.full(u.size,sg*1.)];V=X[T]
        if fld is not None:
            q=fld.ravel()[T];pos=q>0;k=pos.sum(1);out=[V[k==3]]
            for t,w,o,cnt in zip(V[(k==1)|(k==2)],q[(k==1)|(k==2)],pos[(k==1)|(k==2)],k[(k==1)|(k==2)]):
                i=int(np.flatnonzero(o)[0] if cnt==1 else np.flatnonzero(~o)[0]);j,l=(i+1)%3,(i+2)%3;A=t[i]+(t[j]-t[i])*w[i]/(w[i]-w[j]);B=t[i]+(t[l]-t[i])*w[i]/(w[i]-w[l])
                out.append(np.array([[t[i],A,B]]) if cnt==1 else np.array([[A,t[j],t[l]],[A,t[l],B]]))
            V=np.concatenate(out)
        N=V[...,3:];N=N/np.linalg.norm(N,axis=-1,keepdims=True);P=np.stack([f.o[0]+f.u[0]*V[...,0]+f.n[0]*V[...,2],f.o[1]+f.u[1]*V[...,0]+f.n[1]*V[...,2],V[...,1]],-1);n=np.stack([f.u[0]*N[...,0]+f.n[0]*N[...,2],f.u[1]*N[...,0]+f.n[1]*N[...,2],N[...,1]],-1);s.tris(m,P,n,V[...,:2])
    def finish(s):
        P,N,U,K=[],[],[],[]
        for p,n,u,k in s.T: P.append(p);N.append(n);U.append(u);K.append(np.full(len(p),k))
        for f,rows in s.boxes.values():
            a=np.array(rows,float);u0,u1,d0,d1,z0,z1=a[:,:6].T;sl=a[:,6].astype(int);k=a[:,7].astype(int);u_,n_=np.r_[f.u,0],np.r_[f.n,0];uz=np.array([0,0,1.])
            pt=lambda u,d,z:np.stack([f.o[0]+f.u[0]*u+f.n[0]*d,f.o[1]+f.u[1]*u+f.n[1]*d,z],-1)
            for bit,q,nn,t in((0,((u0,d1,z0),(u1,d1,z0),(u1,d1,z1),(u0,d1,z1)),n_,(0,2)),(1,((u0,d0,z0),(u1,d0,z0),(u1,d0,z1),(u0,d0,z1)),-n_,(0,2)),(2,((u0,d0,z0),(u0,d1,z0),(u0,d1,z1),(u0,d0,z1)),-u_,(1,2)),(3,((u1,d0,z0),(u1,d1,z0),(u1,d1,z1),(u1,d0,z1)),u_,(1,2)),(4,((u0,d0,z1),(u1,d0,z1),(u1,d1,z1),(u0,d1,z1)),uz,(0,1)),(5,((u0,d0,z0),(u1,d0,z0),(u1,d1,z0),(u0,d1,z0)),-uz,(0,1))):
                m=(k>>bit)&1>0
                if not m.any(): continue
                c=[pt(*[x[m] for x in v]) for v in q];w=[np.stack([v[t[0]][m],v[t[1]][m]],-1) for v in q]
                for i in((0,1,2),(0,2,3)): P.append(np.stack([c[j] for j in i],1));U.append(np.stack([w[j] for j in i],1));N.append(np.broadcast_to(nn,(m.sum(),3,3)).copy());K.append(sl[m])
        P,N,U,K=map(np.concatenate,(P,N,U,K));g=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]);A=np.linalg.norm(g,axis=1);ok=A>1e-7;P,N,U,K,g=P[ok],N[ok],U[ok],K[ok],g[ok];b=(g*N.mean(1)).sum(1)<0
        P[b],N[b],U[b]=P[b][:,[0,2,1]],N[b][:,[0,2,1]],U[b][:,[0,2,1]];P=P-np.array(s.o)
        h=seen_from_behind(P,N.mean(1))      # give those a back face, so culling never opens a hole
        both=[s.mats.index(k) for k in{'L_CrazyHouse':('White','Block','Frame'),'L_Crowne':('White','Frame')}.get(s.name,()) if k in s.mats];h=np.union1d(h,np.flatnonzero(np.isin(K,both))).astype(int)      # rails too fine for the rays, and the open back of the web
        if len(h):               # the same wall on every other floor gets it too
            m=N.mean(1);key=np.c_[K,(m*50).round(),((P.mean(1)*m).sum(1)*40).round()].astype(int);_,g=np.unique(key,axis=0,return_inverse=True);g=g.ravel();q=np.bincount(g[h],minlength=g.max()+1);h=np.union1d(h,np.flatnonzero(q[g]>=3))
            P,N,U,K=np.r_[P,P[h][:,[0,2,1]]-N[h]*.002],np.r_[N,-N[h]],np.r_[U,U[h][:,[0,2,1]]],np.r_[K,K[h]]
        n=write(s.name,P,N,U,K);assert n<=150000,(s.name,n)
        return dict(name=s.name,origin=[round(c,3) for c in s.o],replaces=s.rep,mats=[MAT[k] for k in s.mats])
def out(n,i=0): return FP[n][i]['outline']
def org(n,g=None): b=FP[n][0];return (*b['center'],b['ground'] if g is None else g)
def side(poly,n,tol=.93,lo=1.9):
    """All outline edges that face n, on one frame: d=0 is the deepest of them. Gives the frame and (u0,u1,d) bays from left to right."""
    n=np.array(n,float)/np.hypot(*n);E=[e for e in edges(poly,lo) if e.n@n>tol];m=sum(e.n*e.L for e in E);g=F(E[0].o,m);r=[]
    for e in E: a=e.o-g.o;b=a+e.u*e.L;r.append((a@g.u,b@g.u,(a@g.n+b@g.n)/2))
    u0=min(q[0] for q in r);d0=min(q[2] for q in r);f=F(g.o+g.u*u0+g.n*d0,g.n);r=sorted((a-u0,b-u0,d-d0) for a,b,d in r);f.L=max(q[1] for q in r);return f,r
def roofkit(b,f,z,u0,u1,d0,d1,n=6,mast=0):
    """Plant, ducts and tanks on a roof."""
    for i in range(n):
        u=b.r.uniform(u0,u1-2);d=b.r.uniform(d0,d1-1.6);w,t,h=b.r.uniform(1.2,2.6),b.r.uniform(1.,1.8),b.r.uniform(.9,1.9);b.box('Plant',f,u,u+w,d,d+t,z+.15,z+h,'fblrt');b.box('FrameDark',f,u+.15,u+w-.15,d+t,d+t+.01,z+.35,z+h-.2,'f')
    if mast:
        p=f.at((u0+u1)/2,(d0+d1)/2,z);b.cyl('Steel',p[:2],.09,z,z+mast,8)
        for k in range(3): b.cyl('Steel',p[:2],.3,z+mast*(.45+.18*k),z+mast*(.45+.18*k)+.12,8)
# ---------------------------------------------------------------- the Dan
PAL=dict(purple=(88,66,155),blue=(22,112,198),sky=(66,158,222),pale=(118,186,226),teal=(16,160,158),aqua=(88,194,178),green=(18,172,128),mint=(128,210,178),frost=(188,222,204),cream=(238,214,142),milk=(238,238,232),yellow=(242,204,62),amber=(240,170,48),orange=(236,122,40),coral=(230,98,56),red=(222,76,52),rust=(178,72,50),navy=(38,52,128),olive=(196,188,96),straw=(222,206,130))
for k,v in PAL.items(): mat('Dan_'+k,srgb(*v),.42,'LN_Enamel',4.)
DAN_L=['purple','blue','sky','pale','teal','aqua','green','mint','frost','cream','milk','milk'];DAN_R=['milk','milk','cream','yellow','amber','orange','coral','red','coral','orange']
def dan_panel(i,r):
    """Colour of a panel: bay i from the north (0..20), row r from the top (0..5). The colours run down the facade on the diagonal."""
    if i<10: return DAN_L[min(11,i+r)]
    k=i-10-(1.35*r if r<5 else 5.4)
    if i==20 and r==0: return 'amber'
    if r==5 and k<1: return 'cream' if i>12 else 'milk'
    return DAN_R[int(np.clip(round(k),0,9))]
FIN=[('blue','navy'),('sky','rust'),('sky','blue'),('pale','rust'),('pale','blue'),('pale','rust'),('frost','teal'),('milk','orange'),('milk','teal'),('straw','orange'),('straw','green'),('olive','orange'),('yellow','teal'),('amber','orange'),('orange','green'),('coral','orange'),('coral','rust'),('red','navy'),('coral','amber'),('orange','rust'),('yellow','teal'),('milk','milk')]
def Dan():
    o=out('Dan');b=Building('L_Dan',org('Dan'),['m45607','m41414'],7);zb,zt=9.05,28.05;f=wall_of(o[2],o[3],(-215,-600));N=21;W=(f.L-.5)/N;D=20.
    # sea wing: closed box behind the coloured front, open colonnade below it
    sea=[o[2],o[3],o[4],o[5],o[18],o[1]];g=wall_of(o[3],o[4],(-235,-600));n=wall_of(o[1],o[2],(-235,-600))
    for w,k in((n,0),(g,1)):
        hs=[(w.L-4.4,w.L-3.,zb+1.6+q*3.1+(1.3 if q else 0),zb+3.+q*3.1+(1.3 if q else 0)) for q in range(5)] if k==0 else [(3.,4.2,zb+13.6,zb+15.2)]
        if k==0: hs=[(2.3,4.,a,c) for _,_,a,c in hs]
        b.wall('Panel',w,0,w.L,zb-.5,zt,hs,reveal=.22)
        for h in hs: b.win(w,*h,d=-.2,curt=.6)
        for u in np.arange(1.5,w.L,1.5): b.box('Panel',w,u-.03,u+.03,0,.05,zb-.5,zt)
        b.box('White',w,-.3,w.L+.3,-.3,.3,zt,zt+.4,'fblrtu')
    e=wall_of(o[1],o[18],(-240,-640));b.wall('White',e,0,e.L,3,zt,[(1.+k*3.1,2.7+k*3.1,zb+1+q*3.1,zb+2.6+q*3.1) for k in range(int(e.L/3.1)) for q in range(5)],reveal=.2)
    for k in range(int(e.L/3.1)):
        for q in range(5): b.win(e,1.+k*3.1,2.7+k*3.1,zb+1+q*3.1,zb+2.6+q*3.1)
    e=wall_of(o[4],o[5],(-245,-590));b.wall('White',e,0,e.L,14,zt,[(1.+k*3.1,2.7+k*3.1,21.6+q*3.1,23.2+q*3.1) for k in range(14) for q in range(2)],reveal=.2)
    for k in range(14):
        for q in range(2): b.win(e,1.+k*3.1,2.7+k*3.1,21.6+q*3.1,23.2+q*3.1)
    b.poly('Roof',[(*p,zt-.05) for p in sea])
    rows=[zb,zb+.9];rows+=[rows[-1]+4.];           # bottom panel, tall window
    for k in range(4): rows+=[rows[-1]+.78,rows[-1]+.78+2.32]
    rows.append(zt)                                # top panel fills the rest
    panels=[(rows[10],rows[11]),(rows[8],rows[9]),(rows[6],rows[7]),(rows[4],rows[5]),(rows[2],rows[3]),(rows[0],rows[1])];wins=[(rows[9],rows[10]),(rows[7],rows[8]),(rows[5],rows[6]),(rows[3],rows[4]),(rows[1],rows[2])]
    P0=.25
    for i in range(N):
        a=P0+i*W+.17;c=P0+(i+1)*W-.17;line='Frame' if i<11 else 'Dan_yellow' if i<15 else 'Dan_cream';framed=6<=i<=9
        for r,(z0,z1) in enumerate(panels):
            if framed and r>=4: continue
            b.box('Dan_'+dan_panel(i,r),f,a,c,-.32,-.18,z0,z1,'ftu')
        for r,(z0,z1) in enumerate(wins):
            if framed and r==4: continue
            H=z1-z0;m1,m2=a+(c-a)*.12,a+(c-a)*.64;tr=z0+(.30 if r<4 else .21)*H;gl=['GlassBronze','GlassBronze','Glass'][b.r.integers(3)];b.quad(gl,f,a,c,z0,z1,-.34)
            x=b.r.random()
            if x<.34: q=b.r.uniform(.35,1.);b.quad('Curtain',f,m2,c,z0,z1,-.33) if x<.17 else b.quad('Curtain',f,m1,m1+(m2-m1)*q*.7,tr,z1,-.33)
            b.box('Frame',f,a,c,-.34,-.2,z0,z0+.07,'ftu');b.box('Frame',f,a,c,-.34,-.2,z1-.07,z1,'ftu');b.box('Frame',f,a,c,-.34,-.2,tr-.045,tr+.045,'ftu')
            b.box('Frame',f,a,a+.06,-.34,-.2,z0,z1,'fr');b.box('Frame',f,c-.06,c,-.34,-.2,z0,z1,'fl');b.box('Frame',f,m2-.045,m2+.045,-.34,-.2,z0,z1,'flr')
            if b.r.random()<.16 and r<4:       # an open hopper leans out of the frame
                g2=f;b.box('FrameDark',g2,m1+.1,m2-.1,-.3,-.06,z1-.5,z1-.44,'fblrtu');b.box('Frame',g2,m1+.06,m2-.06,-.12,-.05,tr+.1,tr+.18,'fblrtu')
        z0=rows[3] if framed else zb
        for t in(.12,.64): b.box(line,f,a+(c-a)*t-.022,a+(c-a)*t+.022,-.2,-.12,z0,zt,'flr')
    # fins: a solid front edge, patches of a second colour down the side that faces north
    for i in range(N+1):
        u=P0+i*W;hw=.17 if 0<i<N else .2;c,p=FIN[i-1] if 0<i<N else (('milk','milk') if i==0 else ('yellow','teal'));z0=rows[3]+.0 if 7<=i<=9 else zb-.02
        b.box('Dan_'+c,f,u-hw,u+hw,-.34,.42,z0,zt,'fr');z=z0;k=0
        cuts=[z0]+[q for r in range(4,-1,-1) for q in panels[r] if q>z0+.2 and q<zt-.1]+[zt];cuts=sorted(set(cuts))
        for q0,q1 in zip(cuts,cuts[1:]):
            isp=any(abs((q0+q1)/2-(w0+w1)/2)<.3 for w0,w1 in panels[1:5]) ;m=p if isp or (q0==cuts[-2]) else c
            b.box('Dan_'+m,f,u-hw,u-hw+.001,-.34,.42,q0,q1,'l')
        if p!=c and p!='milk':
            for q0,q1 in panels[1:4]:
                if q0>z0: b.box('Dan_'+p,f,u-hw+.001,u+hw,.42,.425,q0+.1,q0+.62,'f') if i%3==1 else None
        b.box('FrameDark',f,u-.22,u+.22,.75,1.0,zb+.02,zb+.16,'flrtu')
    # the big picture window: a white box frame over bays 7 to 10
    a,c=P0+6*W-.12,P0+10*W+.12;z0,z1=zb+.55,rows[3]+.25
    b.box('White',f,a,c,-.34,1.15,z1-.3,z1,'flrtu');b.box('White',f,a,c,-.34,1.15,z0,z0+.3,'flrtu');b.box('White',f,a,a+.3,-.34,1.15,z0,z1,'flr');b.box('White',f,c-.3,c,-.34,1.15,z0,z1,'flr');b.quad('White',f,a,c,zb-.02,z0,.0);b.quad('GlassBronze',f,a+.3,c-.3,z0+.3,z1-.3,.45)
    for k in(1,2,3): u=P0+(6+k)*W;b.box('White',f,u-.16,u+.16,.4,.95,z0+.3,z1-.3,'flr')
    for k in range(4): u=P0+(6.5+k)*W;b.box('FrameDark',f,u-.02,u+.02,.45,.5,z0+.3,z1-.3,'flr') if k==0 else None
    # cornice, slab, colonnade
    b.box('White',f,-.3,f.L+.3,-.5,.95,zt,zt+.36,'fblrtu');b.box('White',f,-.3,f.L+.3,-.4,.6,zt+.36,zt+.62,'fblrt')
    b.box('White',f,-.6,f.L+.4,-6,1.7,zb-.55,zb-.02,'fblrtu');b.box('White',f,-1.8,11*W,1.7,3.,zb-.5,zb-.2,'flrtu')
    b.wall('White',f,0,f.L,1.5,zb-.5,[(1.+k*W,1.+(k+.72)*W,1.6,zb-1.4) for k in(2,5,13,16)],d=-4.2,reveal=.3);[b.quad('Glass',f,1.+k*W,1.+(k+.72)*W,1.6,zb-1.4,-4.45) for k in(2,5,13,16)]
    b.box('Brick',f,2.4*W,7.4*W,-4.2,-3.2,1.5,zb-.5,'flr')
    for k in range(9): b.box('Screen',f,.4+k*.95,.55+k*.95,-4.2,-3.6,1.5,zb-.5,'flr')
    for i in range(N+1):
        u=P0+i*W;b.box('Black',f,u-.33,u+.33,-1.5,-.75,1.5,zb-.55,'fblr')
        if i%2: b.box('White',f,u-.9,u-.33,-3.2,-2.6,1.5,zb-.55,'fblr')
    for w in(n,g): b.wall('Panel' if w is n else 'StonePale',w,0,w.L,1.5,zb-.5,[(2.4+j*6.6+k*.8,2.9+j*6.6+k*.8,zb-2.6,zb-1.) for j in range(2) for k in range(5)] if w is n else [],d=-.4,reveal=.2);[b.quad('Glass',w,2.4+j*6.6+k*.8,2.9+j*6.6+k*.8,zb-2.6,zb-1.,-.58) for j in range(2) for k in range(5) if w is n]
    # penthouse behind the parapet with its shaded terrace
    b.wall('Cream',f,9*W,f.L-3,zt,zt+3.1,[(9*W+1+k*3.9,9*W+3.9+k*3.9,zt+.3,zt+2.6) for k in range(11)],d=-4.2,reveal=.25);[b.win(f,9*W+1+k*3.9,9*W+3.9+k*3.9,zt+.3,zt+2.6,d=-4.4,glass='GlassLight',split=(.33,.66)) for k in range(11)]
    b.box('Cream',f,9*W-.6,f.L-2.4,-17,-2.4,zt+3.1,zt+3.4,'fblrtu');b.box('Cream',f,9*W,f.L-3,-16,-4.4,zt,zt+3.1,'blr')
    for k in range(12): u=9*W+.4+k*3.9;b.box('Cream',f,u-.09,u+.09,-2.8,-2.6,zt,zt+3.1,'flrb')
    b.box('RailGlass',f,1,f.L-1,-.35,-.31,zt+.4,zt+1.35,'fbt');b.box('Cream',f,1.5,9*W-3,-13,-6,zt,zt+2.9,'fblrt');[b.quad('Glass',f,3+k*4.6,5.8+k*4.6,zt+.8,zt+2.2,-5.98) for k in range(6)]
    for u in(4,9,14.5,20,33,47,60): p=f.at(u,-1.6,0)[:2];b.cyl('Steel',p,.03,zt,zt+2.5,6);b.lathe('Cream',np.array(p),[(1.5,zt+2.35),(1.45,zt+2.45),(0,zt+2.85)],8,smooth=False);b.lathe('Cream',np.array(p),[(1.5,zt+2.35),(0,zt+2.75)],8,smooth=False,flip=True)
    # courtyard block, connecting block with the white screened plant tower, HaYarkon wing
    b.prism('White',out('Dan',1),3,20.8,'Roof');mid=[o[18],o[17],o[6],o[5]];b.prism('White',mid,3,34.6,'Roof');t=inset(mid,.6)
    c=[f.at(17.,-13.5,0)[:2],f.at(37.,-13.5,0)[:2],f.at(37.,-32,0)[:2],f.at(17.,-32,0)[:2]];b.prism('White',c,zt,38.6,'Roof')
    for w in edges(c,1): b.box('Screen',w,0,w.L,-.25,-.1,38.6,40.4,'fb');b.box('White',w,-.05,w.L+.05,-.4,0,40.4,40.7,'fblrtu');b.box('White',w,0,.3,-.3,0,38.6,40.4,'flr')
    ff=f.shift(0,-13.5);[b.win(ff,u,u+1.3,34.2,36.4,d=.02,glass='GlassLight',split=(.5,)) for u in(26.8,28.3,30.6,32.1)]
    b.prism('White',[f.at(20,-18,0)[:2],f.at(27,-18,0)[:2],f.at(27,-28,0)[:2],f.at(20,-28,0)[:2]],38.6,44.6,'Roof')
    y=wall_of(o[12],o[10],(-215,-600));east=[o[12],o[10],o[9],y.at(48,-14,0)[:2],y.at(0,-14,0)[:2]];zs=[15.6+k*2.95 for k in range(6)];ez=zs[-1]+.5
    end=[y.at(0,0,0)[:2],y.at(y.L,0,0)[:2],y.at(y.L,-13.5,0)[:2],y.at(0,-13.5,0)[:2]];b.prism('Panel',end,15.2,ez,'Roof','White',skip=lambda w:w.n@y.n>.9);low=inset(end,.5);b.prism('StonePale',low,3,14.4,'Roof')
    nb=26;bw=y.L/nb
    for i in range(nb+1): b.box('Tan' if 0<i<nb else 'White',y,i*bw-.14,i*bw+.14,-.3,.3,15.2,ez)
    for i in range(nb):
        for k in range(5):
            u0,u1=i*bw+.14,(i+1)*bw-.14;b.quad('GlassLight' if b.r.random()<.7 else 'Glass',y,u0,u1,zs[k],zs[k+1],-.2);b.box('Frame',y,u0,u1,-.2,-.08,zs[k]-.05,zs[k]+.05,'ftu');b.box('Frame',y,u0,u1,-.2,-.08,zs[k]+1.05,zs[k]+1.13,'ftu')
        for t in(.33,.66): b.box('Frame',y,i*bw+bw*t-.03,i*bw+bw*t+.03,-.2,-.08,zs[0],zs[5],'flr')
    b.box('White',y,-.4,y.L+.4,-.3,.7,ez,ez+.4,'fblrtu');b.box('White',y,-2,y.L+2,-13.6,3.2,14.4,15.0,'fblrtu');b.box('Ribbed',y,3,y.L-34,-.48,-.3,9,13.6,'flrt');b.box('Glass',y,y.L-32,y.L-6,-.48,-.4,9,13.6,'f')
    for u in np.arange(y.L-32,y.L-5,3.2): b.box('Black',y,u-.2,u+.2,1.6,2.1,8,14.4,'fblr')
    b.text('SignDark',y,'DAN',y.L-18,15.4,.9,d=2.9);roofkit(b,f,zt,10,70,-18,-14.5,7);roofkit(b,y,ez,8,80,-12,-3,9);return [b]
# ---------------------------------------------------------------- Carlton
def Carlton():
    o=out('Carlton');b=Building('L_Carlton',org('Carlton'),['m16417'],2);z0,z1=19.6,50.6;fl=10;h=2.97;c=np.array(FP['Carlton'][0]['center']);b.poly('Concrete',[(*p,z0) for p in o],-1);b.poly('Roof',[(*p,z1-1.0) for p in o])
    for e in edges(o,.02):
        if e.L<2.: b.quad('Pale',e,0,e.L,z0,z1);continue
        cham=abs(e.u[0]*e.u[1])<.46 and e.L>5 and e.L<7 and min(abs(e.n@np.array([.95,-.31])),abs(e.n@np.array([.31,.95])))>.3;k=1 if e.L<4.4 else 2;H=[]
        if cham: H=[(1.3+q*1.95,3.1+q*1.95,z1-6.4,z1-4.) for q in range(2)]
        elif e.L>2.4:
            m=.32;w=(e.L-m*(k+1))/k
            for q in range(k):
                for r in range(fl): H.append((m+q*(w+m),m+q*(w+m)+w,z0+.75+r*h,z0+.75+r*h+2.42))
        b.wall('White' if not cham else 'Pale',e,0,e.L,z0,z1,H,reveal=.9 if cham else 1.45,rm='Cream')
        for a,q,zz,zt in H:
            d=-.88 if cham else -1.43;b.win(e,a,q,zz,zt,d,'FrameBrown',split=(.5,),glass='Glass' if b.r.random()<.7 else 'GlassLight',curt=.45,cm=('Curtain',),fw=.09);b.rail(e,a,q,zz,1.05,-.1)
            if not cham: b.box('White',e,a-.02,q+.02,-.25,.12,zz-.32,zz,'flrtu')
        for r in range(1,fl+1):
            b.box('Concrete',e,.12,e.L-.12,0,.012,z0+.55+r*h-.02,z0+.55+r*h+.01,'f')
            if cham or e.L>2.4:
                for u in(.12,e.L-.12): b.box('Concrete',e,u-.06,u+.06,0,.05,z0+.9+r*h-.3,z0+.9+r*h-.18)
    q=inset(o,.4);b.parapet('White',o,z1-1.,1.0,.35)
    # splayed soffit down to four great legs and the lift core
    f=side(o,(.31,.95))[0]
    cx=[(-46.5,-1378.5),(-33.5,-1373.8),(-48.,-1403.5),(-27.5,-1397.)]
    for p in cx:
        g=F(p,f.n);b.box('Pale',g,-1.1,1.1,-3.8,3.8,0,z0,'fblr');b.box('Pale',g,-2.4,2.4,-4.6,4.6,z0-1.1,z0,'fblru')
        for sgn in(-1,1):          # raking strut
            P=[g.at(sgn*1.1,1.2,z0-7),g.at(sgn*5.4,1.2,z0),g.at(sgn*1.1,1.2,z0)];Q=[g.at(sgn*1.1,-1.2,z0-7),g.at(sgn*5.4,-1.2,z0),g.at(sgn*1.1,-1.2,z0)];n=(*f.n,0);b.tris('Pale',[P],[[n]*3],[[(0,0),(4,7),(0,7)]]);b.tris('Pale',[Q],[[[-x for x in n]]*3],[[(0,0),(4,7),(0,7)]]);r=np.array([sgn*f.u[0]*.85,sgn*f.u[1]*.85,-.52]);b.tris('Pale',[[P[0],P[1],Q[1]],[P[0],Q[1],Q[0]]],[[r]*3]*2,[[(0,0),(0,8),(2,8)],[(0,0),(2,8),(2,0)]])
    core=[(-44,-1398),(-32,-1394),(-28.5,-1383),(-40.5,-1379)];b.prism('Pale',core,0,z0,False)
    for w in edges(core,3): b.wall('StonePale',w,0,w.L,7,13,[(1,w.L-1,8.2,12)],d=.3,reveal=.25);b.win(w,1,w.L-1,8.2,12,d=.08,split=(.2,.4,.6,.8),transom=.7)
    # roof terrace and the crown block with the sign
    for e in edges(q,2.): b.rail(e,.1,e.L-.1,z1,1.0,-.3)
    R0=F(c,(-.45,.893));k=[R0.at(u,d,0)[:2] for u,d in((-7,12.5),(7,12.5),(7,-5),(-7,-5))];b.prism('Pale',k,z1-1,z1+8.6,'Roof');b.parapet('Pale',k,z1+8.6,.5)
    for w in edges(k,3):
        b.box('Slab',w,-1.2,w.L+1.2,-.1,1.8,z1+1.9,z1+2.3,'fblrtu');b.win(w,1,w.L-1,z1-.9,z1+1.8,.03,split=(.2,.4,.6,.8));b.box('Pale',w,-.4,w.L+.4,-.6,.35,z1+3.0,z1+9.3,'fblrtu')
        if abs(w.n@R0.n)>.9 or w.n[0]<-.5: b.text('SignOrange',w,'CARLTON',w.L/2,z1+5.6,2.5,.36,.4)
    for e in edges(inset(o,1.6),2.):       # sunbeds and closed parasols follow the roof edge
        for t in np.arange(.8,e.L-.6,2.6): b.box('SignWhite',e,t,t+.65,-2.2,-.4,z1-.62,z1-.42,'fblrtu');b.box('SignWhite',e,t,t+.65,-2.25,-2.1,z1-.5,z1+.25,'fblrt')
        if e.L>5: q_=e.at(e.L/2,-1.2,0)[:2];b.cyl('Steel',q_,.03,z1-1,z1+1.8,6);b.cyl('SignWhite',q_,.12,z1+.2,z1+1.7,8)
    b.box('Pool',R0,-14,-9.5,-6,3,z1-.9,z1-.55,'fblrt');roofkit(b,R0,z1+8.6,-6,6,-4,10,4,9);return [b]
# ---------------------------------------------------------------- Crazy House
def CrazyHouse():
    o=out('CrazyHouse');b=Building('L_CrazyHouse',org('CrazyHouse'),['m16362'],5);G=12.0;c=np.array([68.6,-1439.]);f=wall_of(o[2],o[4],c);W=f.L;z0=G+4.6;H=5.68;NF=4;zt=z0+NF*H+.3   # four double-height storeys over a tall open base
    bw=W/4;P=lambda u,d:f.at(u,d,0)[:2];body=[P(0,-1.9),P(W,-1.9),P(W,-16.5),P(0,-16.5)];b.prism('Pink',body,z0,zt,'Roof','Tan',skip=lambda w:w.n@f.n>.9)
    for w in edges(body,5):
        if w.n@f.n<-.9:       # the back: tan bays and a mosaic spine
            for k in range(5): u=1.2+k*3.2;b.box('Block',w,u,u+2.3,0,.5,z0+1,zt-1,'flrtu');[b.win(w,u+.7,u+1.6,z0+2+q*3,z0+3.6+q*3,.52,split=()) for q in range(7)]
        elif abs(w.n@f.n)<.2:
            m=w.L*.72 if w.n@f.u>0 else w.L*.28;b.box('White',w,m-1.5,m+1.5,0,.55,z0,zt-6);[ (b.quad('Shutter',w,m-1.1+k*.8,m-.5+k*.8,zt-5.6,zt-4.5,.02),b.box('White',w,m-1.7,m-1.45,.3,1.0,z0+1.5+k*5,z0+2.9+k*5)) for k in range(3)]
            b.box('White',w,-.1,w.L+.3,-.2,.5,zt-.2,zt+1.6,'fblrtu')
    b.box('Tan',f,0,W,-1.9,-1.2,z0-.7,z0,'flrtu')
    for q in range(NF):
        for s_ in range(2):
            z=z0+q*H+s_*3.0
            for k in range(4):
                a,e=k*bw+.12,(k+1)*bw-.12;left=k%2==0;g0,g1=(a+.1,a+bw*.58) if left else (e-bw*.58,e-.1);s0,s1=(g1,e) if left else (a,g0);b.quad('Block',f,s0,s1,z,z+3.0,-1.75);kind=b.r.random()
                if s_: b.box('Sill',f,g0,g1,-1.9,-1.35,z-.18,z+.14,'flrtu')
                if kind<.5: b.box('Shutter',f,g0,g1,-1.9,-1.62,z+.14,z+2.85,'flr')
                elif s_: b.quad('Sill',f,g0,g1,z+.1,z+2.9,-1.8);cx=(g0+g1)/2;b.box('Frame',f,cx-.5,cx+.5,-1.8,-1.7,z+1.1,z+2.5,'flrtu');b.quad('Glass',f,cx-.42,cx+.42,z+1.2,z+2.4,-1.69);b.quad('GlassLight',f,g0+.15,cx-.6,z+.5,z+2.5,-1.78);b.quad('GlassLight',f,cx+.6,g1-.15,z+.5,z+2.5,-1.78)
                else: b.win(f,g0,g1,z+.12,z+2.85,-1.78,'Sill',split=(.5,),glass='GlassLight',curt=.3)
                if s_ and k%2==0:             # shared perforated box for the air conditioners
                    x=(k+1)*bw;b.box('Screen',f,x-1.35,x-.08,-1.75,-.75,z-.05,z+.85,'flrt');b.box('Screen',f,x+.08,x+1.35,-1.75,-.75,z-.05,z+.85,'flrt');b.box('Tan',f,x-1.45,x+1.45,-1.75,-.68,z-.25,z-.05,'flrtu');b.box('Plant',f,x-.95,x-.15,-1.5,-.95,z+.85,z+1.25,'flrt')
        for k in range(5): b.box('Block',f,k*bw-.16,k*bw+.16,-1.9,-.95,z0+q*H,z0+(q+1)*H,'flr')
        b.box('Tan',f,0,W,-1.9,-.95,z0+(q+1)*H-.3,z0+(q+1)*H,'flrtu')
    # the stretched plaster web: everything that is not a hole
    X=lambda x,y:(x-(135-115*(y-180)/1150))/(825+190*(y-180)/1150)*W;Y=lambda y:zt+.9-(y-205)*(zt+.9-z0+.9)/1125.
    OUT_=[(15,1352),(14,1240),(34,1150),(30,1020),(84,1000),(92,900),(74,770),(84,690),(112,655),(128,600),(118,570),(100,520),(112,420),(128,285),(138,205),(128,170),(150,155),(210,153),(330,151),(385,163),(420,148),(520,126),(600,128),(642,148),(670,118),(720,95),(800,92),(860,140),(960,150),(966,205),(990,216),(955,238),(980,328),(945,318),(938,480),(925,600),(950,640),(1000,628),(1002,755),(978,775),(975,900),(1002,930),(1008,1030),(1004,1070),(1036,1225),(1042,1322),(1000,1338),(880,1330),(760,1342),(610,1322),(480,1334),(300,1326),(170,1345),(80,1338)]
    HO=[[(175,315),(200,292),(245,287),(284,298),(293,335),(291,400),(270,482),(235,494),(165,484),(156,450),(163,380)],
     [(358,315),(385,278),(440,264),(560,257),(710,244),(850,224),(932,230),(990,330),(1000,480),(1000,632),(945,642),(880,665),(812,650),(803,580),(806,480),(813,430),(800,392),(735,378),(650,398),(560,415),(480,452),(400,466),(368,447),(354,380)],
     [(20,560),(125,572),(150,502),(245,498),(266,522),(267,600),(280,660),(274,722),(200,732),(140,714),(120,690),(60,670)],
     [(320,572),(345,522),(400,498),(468,492),(504,506),(511,560),(495,650),(460,690),(380,710),(302,712),(290,690),(312,640)],
     [(525,532),(550,502),(640,480),(730,473),(798,482),(806,560),(800,636),(745,622),(690,632),(620,680),(560,702),(540,690),(522,610)],
     [(642,684),(700,654),(755,642),(794,660),(762,674),(738,696),(714,677),(670,692)],
     [(95,800),(120,766),(190,758),(250,771),(284,810),(289,870),(302,925),(285,935),(245,948),(190,985),(120,1010),(97,1000),(108,900)],
     [(306,840),(325,792),(380,752),(448,740),(488,766),(501,830),(494,930),(478,976),(420,985),(380,964),(335,961),(312,984),(302,925)],
     [(530,812),(555,757),(610,730),(668,737),(716,770),(733,820),(730,888),(690,912),(662,928),(660,976),(560,980),(526,968),(513,900)],
     [(746,802),(775,752),(830,724),(900,714),(962,727),(966,830),(960,930),(900,950),(822,974),(812,890),(738,900)],
     [(85,1042),(200,1037),(272,1022),(288,1052),(268,1100),(254,1200),(233,1280),(150,1291),(80,1265),(64,1200),(72,1120)],
     [(278,1165),(290,1110),(310,1057),(370,1020),(470,1007),(600,1024),(718,1030),(740,1052),(734,1130),(714,1200),(684,1262),(610,1284),(590,1234),(460,1241),(440,1274),(340,1275),(290,1225)],
     [(770,1072),(790,1027),(850,1007),(930,1010),(973,1022),(978,1120),(972,1210),(948,1245),(850,1270),(790,1264),(756,1225),(758,1150)],
     [(44,1040),(66,1050),(56,1140),(46,1110)],[(40,1160),(56,1170),(50,1240),(28,1230)],[(988,1035),(1000,1060),(1018,1180),(996,1175),(984,1110)],[(86,800),(92,860),(86,890)],
     [(150,190),(180,172),(212,176),(208,196),(168,216)],[(226,172),(300,167),(350,176),(364,192),(320,200),(240,205)],[(416,184),(470,159),(560,151),(602,168),(598,191),(520,194),(430,190)],[(618,194),(662,166),(702,120),(750,112),(774,132),(768,168),(715,184)]]
    def smooth(q,k=2):
        q=np.array([(X(x,y),Y(y)) for x,y in q],float)
        for _ in range(k): r=np.roll(q,-1,0);q=np.stack([q*.75+r*.25,q*.25+r*.75],1).reshape(-1,2)
        return q
    def sdf(q,U,Z):
        """Signed distance to a closed outline, positive inside."""
        D=np.full(U.shape,1e9);I=np.zeros(U.shape,bool)
        for (ax,az),(bx,bz) in zip(q,np.roll(q,-1,0)):
            ex,ez=bx-ax,bz-az;t=np.clip(((U-ax)*ex+(Z-az)*ez)/(ex*ex+ez*ez+1e-12),0,1);D=np.minimum(D,np.hypot(U-ax-t*ex,Z-az-t*ez));I^=((az>Z)!=(bz>Z))&(U<ax+(Z-az)*ex/(ez if abs(ez)>1e-9 else 1e-9))
        return np.where(I,D,-D)
    n=135;m=243;u=np.linspace(-1.6,W+1.6,n);z=np.linspace(z0-1.4,zt+3.4,m);U,Z=np.meshgrid(u,z,indexing='ij');S=sdf(smooth(OUT_),U,Z)
    for q in HO: S=np.minimum(S,-sdf(smooth(q),U,Z))
    S=np.maximum(S,sdf(smooth([(652,990),(660,930),(692,914),(752,904),(816,884),(808,930),(824,985),(740,1000)],1),U,Z)+.02)      # the loose flap over the third storey
    # a broad stretched skin: rounded lip, soft hollows, and brows that flare out over the openings
    S=S+.13;e=np.clip(S+.03,0,.45)/.45;pil=e*(2-e);dn=np.roll(S,6,1);lip=.30*np.clip(-dn,0,.45)/.45;d=-.60+.52*pil+lip+.13*np.sin(U*1.1+Z*.55)+.10*np.sin(U*2.3-Z*1.35)+.045*np.sin(Z*3.1+U*1.7)
    b.surface('White',f,U,Z,d,S);b.surface('White',f,U,Z,-.66+0*d+lip*.8-.12*pil+.13*np.sin(U*1.1+Z*.55),S,True)
    for x,y in((290,255),(530,235),(705,217),(290,487),(455,470),(612,457),(753,443),(205,740),(425,728),(620,712),(830,692),(962,677),(170,1010),(368,1000),(620,990),(808,982),(965,970),(228,1305),(367,1307),(640,1305),(768,1302),(957,1295)):
        b.box('Plant',f,X(x,y)-.09,X(x,y)+.09,-.2,.34,Y(y)-.09,Y(y)+.09)
    # round lookout at the south corner of the roof
    cu=X(886,140);p=np.array(P(cu,-1.45));y0,y1=Y(172),Y(100);b.lathe('White',p,[(1.75,Y(218)),(1.68,y0-.5),(1.55,y0)],28);b.lathe('White',p,[(1.55,y0),(1.2,y0)],28);b.lathe('Room',p,[(1.22,y0),(1.22,y1+.1)],20)
    b.lathe('White',p,[(1.62,y1),(1.5,y1+.45),(1.0,y1+.85),(0,y1+1.)],28);b.lathe('White',p,[(1.62,y1),(1.2,y1+.02)],28,flip=True)
    for t in range(0,360,24): a=np.array([math.cos(math.radians(t)),math.sin(math.radians(t))]);g=F(p+a*1.5,a);b.box('White',g,-.12,.12,-.2,.06,y0,y1+.08,'flr');b.box('White',g,-.3,.3,-.12,.1,y1-.22,y1+.1,'flru')
    b.box('Block',f,0,W,-1.9,-1.55,zt-.1,zt+1.25,'fbtlr')
    # open base on tan piers with their shelves
    b.prism('Room',[P(1,-6),P(W-1,-6),P(W-1,-16),P(1,-16)],G-1,z0,False)
    for k in range(5):
        u=.7+k*(W-1.4)/4;b.box('Tan',f,u-.75,u+.35,-3.2,-1.2,G-1,z0-.7,'fblr');b.box('Tan',f,u+.35,u+1.2,-3.2,-3.0,G-1,z0-.7,'fb');b.box('Tan',f,u+1.1,u+1.25,-3.2,-1.3,G-1,z0-.7,'fblr');b.box('Tan',f,u-.85,u+1.35,-3.3,-1.0,z0-1.,z0-.7,'fblru')
        for j in range(3): b.box('Tan',f,u+.35,u+1.2,-3.,-1.4,G+1.3+j*1.2,G+1.4+j*1.2,'ftu')
        if k<4: b.box('Screen',f,u+1.4,u+(W-1.4)/4-.9,-1.7,-1.55,G,G+1.15,'fbt')
        p=P(u,-7);b.box('Tan',f,u-.4,u+.4,-11,-9.8,G-1,z0,'fblr')
    b.box('Block',f,-.3,W+.3,-3.4,-.8,G-1.2,G,'flrt')
    # roof: raked solar racks and a plaster flourish
    for k in range(5):
        u=2+k*2.6;a=[f.at(u,-5,zt+.6),f.at(u+2.3,-5,zt+.6),f.at(u+2.3,-9.5,zt+3.1),f.at(u,-9.5,zt+3.1)];nn=(f.n[0]*.49,f.n[1]*.49,.87);b.tris('Glass',[[a[0],a[1],a[2]],[a[0],a[2],a[3]]],[[nn]*3]*2,[[(0,0),(2,0),(2,5)],[(0,0),(2,5),(0,5)]]);b.box('Steel',f,u,u+.06,-9.5,-9.4,zt,zt+3.1,'fblr')
    b.box('Block',f,W*.68,W*.80,-7.,-4.,zt,zt+5.4,'fblrt');g=f.shift(W*.35,-13);uu,zz=np.meshgrid(np.linspace(0,7,50),np.linspace(zt,zt+7,50),indexing='ij');S=np.minimum(zt+4.6+1.5*np.sin(uu*1.5)+.7*np.sin(uu*3.3)-zz,np.minimum(uu-.2-.4*np.sin(zz),6.8-uu+.5*np.sin(zz*1.4)))
    for cu,cz,r in((1.8,2.3,.7),(3.6,3.,.9),(5.4,2.1,.75)): S=np.minimum(S,np.hypot(uu-cu,(zz-zt-cz)*.7)-r)
    dd=.5*np.sin(uu*1.2)+.4*np.sin(zz*.9);b.surface('White',g,uu,zz,dd+.18*np.sqrt(np.clip(S,0,.4)/.4),S);b.surface('White',g,uu,zz,dd-.18*np.sqrt(np.clip(S,0,.4)/.4),S,True);return [b]
# ---------------------------------------------------------------- Leonardo / Herods tower at Atarim
def LeonardoHerods():
    o=out('LeonardoHerods');b=Building('L_LeonardoHerods',org('LeonardoHerods'),['m19208','m41172'],3);z0,z1=19.8,80.6;h=3.02;nf=20;c=np.mean(o,0);core=[o[36],o[35],o[34],o[33],o[32],o[31],o[30],o[15],o[14],o[2],o[0],o[43],o[42],o[41],o[40],o[39],o[38],o[37]]
    def balconies(f,u0,u1,nb,deep,z0,nf):
        """Rooms behind a continuous timber balcony band, a glass panel in the middle of each bay."""
        w=(u1-u0)/nb;b.wall('Pale',f,u0,u1,z0,z0+nf*h,[(u0+k*w+.18,u0+(k+1)*w-.18,z0+r*h+.08,z0+r*h+2.62) for k in range(nb) for r in range(nf)],d=-deep,reveal=.2)
        for r in range(nf):
            z=z0+r*h;b.box('Slab',f,u0,u1,-deep,.0,z-.2,z,'ftu');b.box('Wood',f,u0-.1,u1+.1,-.06,.12,z-.34,z+.02,'flrtu')
            for j in range(4): b.box('Wood',f,u0-.05,u1+.05,-.0,.06,z+.2+j*.2,z+.34+j*.2,'fbtu')
            for k in range(nb):
                a=u0+k*w;b.win(f,a+.18,a+w-.18,z+.08,z+2.62,-deep-.18,split=(.5,),glass='GlassLight' if b.r.random()<.5 else 'Glass',curt=.6,cm=('Curtain','Curtain','Blind'));b.box('RailGlass',f,a+w*.26,a+w*.74,.06,.14,z+.08,z+1.05,'flrt')
            for k in range(nb+1): b.box('Slab',f,u0+k*w-.1,u0+k*w+.1,-deep,-.12,z,z+h-.2,'flr')
    N_=wall_of(o[31],o[32],c);S_=wall_of(o[43],o[0],c);W_=wall_of(o[36],o[37],c);E_=wall_of(o[15],o[14],c)
    b.poly('Roof',[(*p,z1) for p in core]);b.poly('Slab',[(*p,z0) for p in core],-1)
    balconies(N_,0,N_.L,7,1.9,z0,nf);balconies(S_,0,S_.L,8,1.9,z0,nf)
    for f in(N_,S_): b.box('Slab',f,0,f.L,-2.1,0,z1-.4,z1+.9,'fblrtu')
    # the sea wall: two corduroy piers, a smooth panel between them with one stack of paired windows
    pw=3.9;b.wall('Pale',W_,pw,W_.L-pw,z0-9,z1+.9,[(W_.L/2-1.95+q*2.02,W_.L/2-.1+q*2.02,z0+.9+r*h,z0+2.45+r*h) for q in(0,1) for r in range(1,nf)],reveal=.14)
    for r in range(nf+1): b.box('Slab',W_,pw,W_.L-pw,0,.02,z0+r*h-.03,z0+r*h+.03,'f')
    for r in range(1,nf):
        for q in(0,1): b.win(W_,W_.L/2-1.95+q*2.02,W_.L/2-.1+q*2.02,z0+.9+r*h,z0+2.45+r*h,-.13,split=(.5,),glass='GlassTeal',cm=('CurtainTeal',),curt=.75)
    for a in(0,W_.L-pw):
        b.box('Ribbed',W_,a,a+pw,-1.2,.7,4,z1+1.9,'fblrt')
        for u in np.arange(a+.12,a+pw,.3): b.box('Ribbed',W_,u-.05,u+.05,.7,.76,13,z1+1.9,'flr')
    for f in(N_,S_):     # returns at both ends of the balcony faces: banded brown and cream
        for k in(0,1):
            u=(f.L if k else 0);w=f.side(u,bool(k));w=F(f.at(u,0 if not k else 0,0)[:2],w.n);r0,r1=(-1.9,0) if w.u@f.n>0 else (0,1.9);b.quad('Ribbed',w,r0,r1,z0,z1+.9,.0)
    for i in(32,33,34,35,37,38,39,40,41,42):
        e=edge(o,i);b.quad('Ribbed',e,0,e.L,4,z1+.9)
        if e.L>2.2: [b.box('Wood',e,0,e.L,-.02,.14,z0+r*h-.34,z0+r*h+.02,'flrtu') for r in range(nf+1)]
    for i in list(range(15,31))+list(range(0,14)):
        e=edge(o,i);b.quad('Pale',e,0,e.L,4,z1+.9)
        if e.L>1.7 and e.L<2.2: [(b.win(e,.2,e.L-.2,z0+.8+r*h,z0+2.4+r*h,.02,split=()),b.box('Wood',e,0,e.L,0,.25,z0+r*h+.0,z0+r*h+.5,'flrtu')) for r in range(nf)]
    b.wall('Ribbed',E_,0,E_.L,4,z1+.9,[(E_.L/2-1.8+q*2.,E_.L/2-.1+q*2.,z0+.9+r*h,z0+2.4+r*h) for q in(0,1) for r in range(nf)],reveal=.14);[b.win(E_,E_.L/2-1.8+q*2.,E_.L/2-.1+q*2.,z0+.9+r*h,z0+2.4+r*h,-.13,split=(.5,),cm=('Curtain',)) for q in(0,1) for r in range(nf)]
    k=[N_.at(6,-7,0)[:2],N_.at(18,-7,0)[:2],N_.at(18,-26,0)[:2],N_.at(6,-26,0)[:2]];b.prism('Ribbed',k,z1,z1+4.6,'Roof');b.parapet('Pale',core,z1,.95,.3);roofkit(b,N_,z1,2,21,-30,-4,6);roofkit(b,N_,z1+4.6,8,15,-20,-9,3,8)
    # curved teal glass bay over the terrace
    m=W_.L/2;R=8.4;hw=6.1;sag=R-math.sqrt(R*R-hw*hw);cc=np.array(W_.at(m,.7+sag+.35-R,0)[:2]);a0=math.degrees(math.atan2(W_.n[1],W_.n[0]));da=math.degrees(math.asin(hw/R));bay=lambda k,r0,z0,z1,n=22:b.lathe(k,cc,[(r0,z0),(r0,z1)],n,a0-da,a0+da)
    zb=13.0;bay('Pale',R+.25,zb-.2,zb+.9);bay('GlassAqua',R,zb+.9,zb+5.5);bay('Pale',R+.25,zb+5.5,zb+7.)
    for z,s_ in((zb+.9,1),(zb+5.5,-1),(zb+7.,1)): b.lathe('Pale',cc,[(R+.25,z),(R-3,z)],22,a0-da,a0+da,flip=s_<0)
    b.lathe('Pale',cc,[(R-3,zb-.2),(R+.25,zb-.2)],22,a0-da,a0+da)
    for t in np.linspace(-da,da,9)[1:-1]:
        g=F(cc+R*np.array([math.cos(math.radians(a0+t)),math.sin(math.radians(a0+t))]),(math.cos(math.radians(a0+t)),math.sin(math.radians(a0+t))));b.box('Steel',g,-.018,.018,0,.03,zb+.9,zb+5.5,'flr')
    for s_ in(-1,1):
        g=W_.side(m+s_*hw,s_>0,0);x=W_.at(m+s_*hw,.0,0)[:2];g=F(x,s_*W_.u);r=(0,1.1) if g.u@W_.n>0 else (-1.1,0);b.quad('Pale',g,*r,zb-.2,zb+7.);b.box('Pale',W_,m+s_*hw-.15,m+s_*hw+.15,.6,1.25,zb-.2,zb+7.,'flrt')
    # rounded white terrace tray, lobby glass, legs
    T=11.2;b.box('Cream',W_,-1.,W_.L+1.5,-.5,T-6.2,zb-1.15,zb-.2,'flrtu');b.box('Cream',W_,-1.,W_.L+1.5,-1,T-5.,7.2,7.95,'flrtu');b.box('Cream',W_,-1.4,-.4,-1,T-6.,7.2,zb-.2,'fblrt');b.box('Cream',W_,W_.L+.9,W_.L+1.5,-1,T-6.,7.2,zb-.2,'flr')
    b.wall('Ribbed',W_,-1,W_.L+1,7.9,zb-1.1,[(2.5,W_.L-2.5,8.,zb-1.4)],d=1.,reveal=.6);[b.win(W_,2.5+k*2.44,2.5+(k+1)*2.44,8.,zb-1.4,.42,'FrameBrown',split=(),transom=.68,glass='GlassTeal' if k%2 else 'Glass',curt=.1) for k in range(5)]
    for j in range(3): b.box('Wood',W_,-1,W_.L+1.3,T-5.12,T-5.,8.02+j*.17,8.15+j*.17,'fbt')
    b.rail(W_,-1,W_.L+1.4,8.0,1.35,T-4.95)
    for u in np.linspace(1,W_.L-1,8): b.box('Lamp',W_,u-.12,u+.12,3.2,3.44,zb-1.17,zb-1.15,'u')
    for u in(3.,W_.L-4.): b.box('Cream',W_,u-1.4,u+1.4,2.2,4.2,1.5,7.2,'fblr')
    b.quad('Tan',W_,-1,W_.L+1,1.5,7.2,.6)
    rp=[(-92.6,-1131.6),(-83.,-1128.9),(-75.,-1153.5),(-96.8,-1160.),(-105.1,-1135.6)];q=wall_of(rp[3],rp[4],np.mean(rp,0));k=wall_of(rp[4],rp[0],np.mean(rp,0));rc=np.mean(rp,0)
    b.prism('Ribbed',rp,7.2,13.0,'Roof','Cream',skip=lambda w:w.n@q.n>.95);b.wall('Cream',q,0,q.L,7.2,13.,[(1.4,q.L-5.,8.2,12.)],reveal=.7);ng=9;gw=(q.L-6.4)/ng
    for i in range(ng): b.win(q,1.4+i*gw,1.4+(i+1)*gw,8.2,12.,-.68,'FrameDark',split=(),transom=.66,glass='GlassAqua' if i%3 else 'GlassTeal',cm=('CurtainTeal',),curt=.5)
    b.prism('Cream',inset(rp,1.6),1.5,7.2,False)
    for i in range(24): b.box('CurtainTeal',q,.8+i*1.02,1.1+i*1.02,-1.6,-1.57,2,7.,'f')
    for i in range(8): b.box('Wood',q,1.5+i*3.2,1.8+i*3.2,-.5,-.2,13.,14.7,'fblrt')
    b.box('Wood',q,1.3,q.L-1.5,-.45,-.25,14.3,14.5,'fbtu')
    # glazed block on the deck side
    dk=[N_.at(-3,8.,0)[:2],N_.at(N_.L,8.,0)[:2],N_.at(N_.L,-1.9,0)[:2],N_.at(-3,-1.9,0)[:2]]
    for f in edges(dk,2.):
        b.quad('Black',f,0,f.L,4,z0-1.9);b.box('Cream',f,-.2,f.L+.2,-.2,.35,12.2,13.6,'fblrtu');b.box('Black',f,-.1,f.L+.1,-.1,.3,z0-2.9,z0-1.9,'fblrtu');k=max(2,int(f.L/2.3));w=f.L/k
        for i in range(k):
            for z,y in((8.4,12.1),(13.7,16.8)): b.win(f,i*w+.1,(i+1)*w-.1,z,y,.03,'FrameDark',split=(.5,),glass='GlassBronze',curt=.5)
        for j in range(5): b.box('Wood',f,-.1,f.L+.1,.1,.2,z0-1.8+j*.34,z0-1.56+j*.34,'fbtu')
    b.poly('Roof',[(*p,z0-1.9) for p in dk]);return [b]
# ---------------------------------------------------------------- the white Crowne tower
def Crowne():
    o=out('Crowne');b=Building('L_Crowne',org('Crowne'),['m15528','m41441'],4);z0,z1=20.4,75.0;nf=18;h=(z1-1.9-z0)/nf;N_,nb=side(o,(.31,-.95));S_,sb=side(o,(-.31,.95));W_,wb=side(o,(-.95,-.31));E_,eb=side(o,(.95,.31))
    hull=[o[0],o[13],o[15],o[57],o[67],o[71]];hull=inset(hull,.55);hull=[tuple(p) for p in hull];b.poly('Roof',[(*p,z1-.8) for p in hull])
    def bays(f,bl,L0,L1,skip=lambda u:False):
        bl=[(a,e,d) for a,e,d in bl if 2.2<e-a<3.4];H=[(a+.22,e-.22,z0+.12+r*h,z0+.12+r*h+2.3) for a,e,d in bl for r in range(nf)];b.wall('White',f,L0,L1,z0,z1,H,reveal=.3)
        for a,e,x,y in H: b.win(f,a,e,x,y,-.28,split=(.36,),transom=None,glass='Glass' if b.r.random()<.6 else 'GlassLight',curt=.55)
        for a,e,d in bl:
            for r in range(nf): z=z0+.1+r*h;b.box('White',f,a,e,0,1.15,z-.2,z,'flrtu');b.rail(f,a+.04,e-.04,z,1.02,1.1,ends=1.05)
            b.box('White',f,a-.1,e+.1,-.5,.42,z1-1.35,z1+.75,'fblrtu')
        xs=[L0]+[v for a,e,d in bl for v in(a-.18,e+.18)]+[L1]
        for i in range(0,len(xs),2):
            if xs[i+1]-xs[i]>.1: b.box('White',f,xs[i],xs[i+1],0,.12,z0,z1-1.4,'flrt')
        for r in range(0,nf,1): [b.box('Concrete',f,L0+.35,L0+.5,.12,.17,z0+r*h+.7,z0+r*h+.85,'flrtu')]
    bays(N_,nb,0,N_.L);bays(S_,sb,0,S_.L)
    for f,bl in((W_,wb),(E_,eb)):     # end walls: broad buttresses with a slot of small windows between
        bl=[q for q in bl if q[1]-q[0]>1.9];b.quad('White',f,-.3,f.L+.3,z0,z1)
        for a,e,d in bl: b.box('White',f,a,e,0,d+.55,z0-1.5,z1-1.6,'flrtu');[b.box('Concrete',f,a+(e-a)*t-.05,a+(e-a)*t+.05,d+.55,d+.56,z0-1.4,z1-3.,'f') for t in(.33,.67)];b.box('White',f,a-.12,e+.12,-.6,d+.95,z1-2.2,z1+.9,'fblrtu');b.box('White',f,a+.1,e-.1,0,d+.75,z1-3.,z1-2.2,'flru')
        for (a,e,d),(a2,e2,d2) in zip(bl,bl[1:]):
            for r in range(nf): b.box('Glass',f,e+.06,a2-.06,0,.18,z0+.8+r*h,z0+2.1+r*h,'f');b.box('White',f,e,a2,0,.35,z0+2.1+r*h,z0+3.0+r*h,'ftu')
    # lift shaft that rises past the roof with its slatted box
    p=[o[36],o[39],o[40],o[43]];b.prism('Cream',p,4,78.6,'Roof');e=wall_of(o[39],o[40],(-101,-1090));b.box('White',e,-.55,e.L+.55,-4.6,.4,76.2,79.8,'fblrtu')
    for k in range(6): b.box('FrameDark',e,.35+k*.6,.55+k*.6,.4,.43,77.1,78.9,'f')
    b.prism('White',[N_.at(12,-3.5,0)[:2],N_.at(30,-3.5,0)[:2],N_.at(30,-13,0)[:2],N_.at(12,-13,0)[:2]],z1-.8,z1+3.6,'Roof');roofkit(b,N_,z1+3.6,14,27,-12,-4,6,7);roofkit(b,N_,z1-.8,4,34,-17,-14,4)
    # base: white band, big sea window, glazed low wing
    lo=inset(hull,-1.1);b.prism('Cream',lo,1.8,z0,'White');b.poly('White',[(*q,z0) for q in lo])
    for f in edges(lo,6):
        b.box('White',f,-.15,f.L+.15,-.1,.35,z0-2.6,z0+.1,'fblrtu');b.box('White',f,-.1,f.L+.1,0,.2,12.4,13.2,'flrtu');sea=f.n@W_.n>.9;m=f.L/2
        if sea:
            b.box('White',f,m-5.4,m+5.4,0,1.2,5.6,z0-2.4,'flrt');b.win(f,m-4.2,m+4.2,13.6,z0-3.1,1.24,'Frame',split=(.25,.5,.75),glass='GlassAqua',curt=0)
            for k in range(2): b.win(f,m-4.2,m+4.2,6.2+k*3.4,8.8+k*3.4,1.24,'Frame',split=(.2,.4,.6,.8),glass='GlassBronze',curt=.2)
            for s_ in(-1,1): b.win(f,m+s_*7.2-1.4,m+s_*7.2+1.4,13.6,16.8,.04,split=(.5,))
        else:
            for k in range(int(f.L/3.4)): b.win(f,1.+k*3.4,3.7+k*3.4,14.,16.8,.04,split=(.5,),glass='GlassBronze');b.win(f,1.+k*3.4,3.7+k*3.4,8.8,11.6,.04,split=(.5,),glass='GlassBronze')
    lw=out('Crowne',1);b.prism('White',lw,1.8,13.6,'Roof');b.parapet('White',lw,13.6,.9)
    for f in edges(lw,8):
        b.box('White',f,-.2,f.L+.2,0,.9,9.6,10.2,'flrtu');b.box('White',f,-.2,f.L+.2,0,.6,5.3,6.1,'flrtu')
        for k in range(int((f.L-1.)/3)):
            b.win(f,.8+k*3,3.6+k*3,10.6,12.6,.03,split=(),glass='GlassBronze',curt=.3);b.win(f,.8+k*3,3.6+k*3,6.5,9.1,.03,split=(),glass='GlassBronze',curt=.3)
            if f.n@W_.n>.5: b.win(f,.8+k*3,3.6+k*3,2.6,5.1,.03,'FrameDark',split=(.5,),glass='Glass',curt=.1)
        b.rail(f,.2,f.L-.2,14.5,.6,-.3)
    return [b]
# ---------------------------------------------------------------- Renaissance
def Renaissance():
    o=out('Renaissance');b=Building('L_Renaissance',org('Renaissance'),['m20932','m19739','m41440'],6);z0,z1=18.6,77.5;nf=19;h=(z1-1.6-z0)/nf;c=np.array([-131,-1010]);b.poly('Roof',[(*p,z1-.6) for p in o]);b.poly('Cream',[(*p,z0) for p in o],-1);blank=[]
    for e in edges(o,.02):
        north=e.n[1]<-.97;south=e.n[1]>.75 and e.n[0]>-.1 or e.n@np.array([-.53,.85])>.96
        if 2.3<e.L<3.7 and (north or south):       # a stack of deep open boxes
            H=[(.13,e.L-.13,z0+.22+r*h,z0+r*h+h-.02) for r in range(nf)];b.wall('Cream',e,0,e.L,z0,z1,H,reveal=1.5)
            for r,(a,q,x,y) in enumerate(H):
                b.win(e,a,q,x,y,-1.48,split=(.5,.75),transom=.72,glass='Glass' if b.r.random()<.9 else 'GlassLight',curt=.24)
                if b.r.random()<.24: b.rail(e,a,q,x,1.,-.06)
                else: b.rail(e,a,q,x,.95,-.06,kind=4)
            b.box('Cream',e,0,e.L,-.1,.16,z1-1.55,z1,'flrtu')
        elif e.L<1.4: b.quad('Cream',e,0,e.L,z0,z1)
        else: blank.append(e);b.quad('Cream',e,0,e.L,z0-9,z1)
    for e in blank:
        for r in range(nf+1): b.box('Concrete',e,0,e.L,0,.018,z0+r*h-.03,z0+r*h+.03,'f')
        if e.n@np.array([-.95,-.31])>.9 and e.L>4:    # the sea end: one stack of small deep windows
            m=e.L*.30 if e.o[1]<-1010 else e.L*.5
        if e.n[1]>.8 and e.L>4.5:                       # toothed spine beside the south balconies
            b.box('Cream',e,0,e.L,-6,1.3,z0-1,z1+6.2,'fblrt')
            for r in range(nf): b.box('Cream',e,-1.05,0,-.5,1.3,z0+r*h+.9,z0+r*h+2.35,'fblrtu')
    w=wall_of(o[55],o[1],(-120,-1005));
    for r in range(nf):
        if r%2==0: z=z0+1.+r*h;b.box('Concrete',w,8.,9.5,-.9,.5,z-.2,z+2.1,'flrtu');b.win(w,8.15,9.35,z,z+1.9,.52,'FrameDark',split=(),transom=.4,curt=.2)
    b.box('Cream',w,7.75,8.,-.9,.62,z0-2,z1+.0,'flrt');b.box('Cream',w,9.5,9.75,-.9,.62,z0-2,z1,'flrt')
    b.parapet('Cream',o,z1-.6,1.3,.3);k=[(-137,-1016),(-122,-1011.5),(-119.5,-1003),(-134.5,-1006)];b.prism('Cream',k,z1-.6,z1+3.8,'Roof');roofkit(b,w,z1+3.8,5,11,-24,-12,3,6);roofkit(b,w,z1-.6,3,16,-32,-26,4)
    # brackets that carry the tower, then the stepped podium
    for e in edges(o,2.3):
        if e.L<3.7: b.box('Cream',e,.0,.35,-2.4,.0,z0-2.4,z0,'flr');b.quad('GlassBronze',e,.35,e.L,z0-2.6,z0,-2.4)
    b.prism('Cream',inset([o[25],o[31],o[54],o[1],o[10]],2.3),2,z0,False)
    def deck(poly,z0,z1,over,rows,m='Cream'):
        big=inset(poly,-over);b.prism(m,big,z1-3.9,z1,'Roof',m);b.prism(m,poly,z0,z1-3.9,False)
        for f in edges(big,5):
            n=int((f.L-1)/2.6);w=(f.L-1)/n
            for k in range(n): b.box('GlassBronze',f,.5+k*w+.2,.5+(k+1)*w-.2,0,.02,z1-3.3,z1-1.3,'f');b.box(m,f,.5+k*w-.18,.5+k*w+.18,0,.75,z1-3.5,z1-1.1,'flrtu')
            b.box(m,f,-.0,f.L+.0,0,.8,z1-1.2,z1+.55,'fblrtu');b.box(m,f,0,f.L,0,.8,z1-3.9,z1-3.35,'flrtu');b.rail(f,.3,f.L-.3,z1+.5,.9,-.3)
        for f in edges(poly,5):
            n=int((f.L-1)/3.2);w=(f.L-1)/n
            for r in range(rows):
                for k in range(n): b.win(f,.5+k*w+.25,.5+(k+1)*w-.25,z0+1.9+r*3.6,z0+4.7+r*3.6,.03,'FrameDark' if r==0 else 'Frame',split=(.5,),glass='Glass' if r==0 else 'GlassBronze',curt=.2)
    pd=out('Renaissance',1);deck([pd[2],pd[4],pd[7],pd[17],pd[23],pd[25]],2.4,14.6,1.4,2);deck(out('Renaissance',2),2.4,12.2,.8,1)
    e=wall_of(o[53],o[31],c);b.text('SignDark',e,'RENAISSANCE',11.5,z0-1.9,1.35,1.2,.2,'Georgia');s_=wall_of(pd[4],pd[2],np.mean(pd,0));b.text('SignDark',s_,'RENAISSANCE TEL AVIV',s_.L/2,15.4,1.0,1.8,.2,'Georgia');return [b]
# ---------------------------------------------------------------- Sheraton
def Sheraton():
    o=out('Sheraton');G=6.5;b=Building('L_Sheraton',org('Sheraton',G),['m41361','m41479'],8);z0,z1=20.5,86.0;nf=21;h=(z1-2.2-z0)/nf;q=[o[0],o[3],o[8],o[11]];c=np.mean(q,0);b.poly('Roof',[(*p,z1-.8) for p in q]);b.poly('SheratonStone',[(*p,z0) for p in q],-1)
    for f in edges(q,5):
        west=f.n[0]<-.9;north=f.n[1]<-.9;south=f.n[1]>.9
        lo,hi=(8.4,f.L) if west else (0,f.L-2.) if north else (9.6,f.L) if south else (0,f.L-8.)     # blank brown stone, seen from outside left to right
        for a,e in((0,lo),(hi,f.L)):
            if e-a>.1: b.box('SheratonStone',f,a,e,-1.,.35,0,z1,'flrt')
        n=int(round((hi-lo)/2.85));w=(hi-lo)/n;b.quad('SheratonStone',f,lo,hi,z1-2.2,z1,.1)
        for r in range(nf):
            z=z0+r*h;b.box('White',f,lo+.05,hi-.05,-.4,.22,z,z+1.28,'ftu');b.box('White',f,lo+.05,hi-.05,-.3,.34,z+1.2,z+1.32,'ftu')
            for k in range(n):
                a=lo+k*w;b.quad('Glass' if b.r.random()<.75 else 'GlassLight',f,a+.1,a+w-.1,z+1.3,z+h,-.62);x=b.r.random()
                if x<.3: b.quad('Curtain',f,a+.1,a+w*(.35 if x<.15 else .6),z+1.3,z+h,-.6)
                b.box('Frame',f,a+w*.5-.03,a+w*.5+.03,-.62,-.52,z+1.3,z+h,'flr')
                b.box('Concrete',f,a+w*.5-.02,a+w*.5+.02,.22,.225,z+.05,z+1.2,'f')
            b.box('SheratonStone',f,lo,hi,-.65,.1,z+h-.1,z+h,'fu')
        for k in range(n+1): b.box('SheratonStone',f,lo+k*w-.09,lo+k*w+.09,-.65,.3,z0,z1-2.2,'flr')
        # flared feet and the recessed storey below them
        for k in range(n+1):
            a=lo+k*w;p=[f.at(a,.2,z0),f.at(a,-2.2,z0),f.at(a,-2.2,z0-3.2)]
            for s_ in(-.12,.12):
                P=[f.at(a+s_,.2,z0),f.at(a+s_,-2.2,z0),f.at(a+s_,-2.2,z0-3.2)];n_=np.sign(s_)*f.u;b.tris('SheratonStone',[P],[[(*n_,0)]*3],[[(0,0),(2,0),(2,3)]])
            v=np.array([*(f.n*.8),-.6]);A,B_,C_,D_=f.at(a-.12,.2,z0),f.at(a+.12,.2,z0),f.at(a+.12,-2.2,z0-3.2),f.at(a-.12,-2.2,z0-3.2);b.tris('SheratonStone',[[A,B_,C_],[A,C_,D_]],[[v]*3]*2,[[(0,0),(.2,0),(.2,4)],[(0,0),(.2,4),(0,4)]])
        b.quad('GlassBronze',f,2.2,f.L-2.2,z0-3.4,z0,-2.2);b.quad('SheratonStone',f,2.2,f.L-2.2,2,z0-3.4,-2.2);b.box('SheratonStone',f,0,f.L,-2.4,.2,z0-.35,z0-.01,'fu')
        for k in range(int(f.L/5.6)): b.win(f,3+k*5.6,7+k*5.6,z0-9.5,z0-5,-2.15,'FrameDark',split=(.33,.66),transom=.7,curt=.2)
        for u in(1.1,f.L-1.1): b.box('SheratonStone',f,u-1.1,u+1.1,-2.2,0,2,z0,'fblr')
    # brown crown block, plain lettering, mast
    n_=wall_of(o[11],o[8],c);k=[n_.at(5,-4,0)[:2],n_.at(25,-4,0)[:2],n_.at(25,-24,0)[:2],n_.at(5,-24,0)[:2]];b.prism('SheratonStone',k,z1-.8,z1+7.4,'Roof');b.parapet('SheratonStone',q,z1-.8,.9);b.parapet('SheratonStone',k,z1+7.4,.6)
    for f in edges(k,5): b.text('SignDark',f,'SHERATON',f.L/2,z1+3.6,2.1,.04,.2,'Georgia Bold')
    p=n_.at(15,-13,0)[:2]
    for s_ in((-.4,-.4),(.4,-.4),(0,.5)): b.cyl('Steel',(p[0]+s_[0],p[1]+s_[1]),.05,z1+7.4,G+105,6)
    for z in np.arange(z1+8.4,G+105,1.1): b.lathe('Steel',np.array(p),[(.6,z),(.6,z+.07)],6,smooth=False)
    b.cyl('Steel',p,.04,G+105,G+109,6);roofkit(b,n_,z1+7.4,7,22,-22,-6,6);roofkit(b,n_,z1-.8,26,32 if n_.L>32 else 28,-24,-3,3)
    # terrace building toward Gordon
    pd=out('Sheraton',1);zt=17.4;b.prism('SheratonStone',inset(pd,1.8),1.8,zt,'Roof');cp=np.mean(pd,0)
    for r,z in enumerate((9.4,13.4,zt)):
        b.prism('White' if r==2 else 'Cream',inset(pd,-.3-(.5 if r==2 else 0)),z-.55,z,'Slab','White')
    for f in edges(inset(pd,1.8),8):
        k=int(f.L/3.);w=f.L/k
        for z,y in((5.3,8.7),(9.5,12.7),(13.5,16.7)):
            for i in range(k): b.win(f,i*w+.12,(i+1)*w-.12,z,y,.03,'FrameDark',split=(.5,),glass='GlassBronze' if z>6 else 'Glass',curt=.2)
    for f in edges(pd,8):
        for z in(9.4,13.4,zt): b.rail(f,.1,f.L-.1,z,1.,.1)
        for i in range(int(f.L/6)+1): b.box('White',f,.4+i*6,.8+i*6,-.5,-.1,1.8,zt-.5,'fblr')
    return [b]
# ---------------------------------------------------------------- King David tower on its curved podium
def KingDavid():
    o=out('KingDavid');b=Building('L_KingDavid',org('KingDavid'),['m41397','m45609'],9);P0,P1,P2,P3,P7,P8,P9=[np.array(o[i]) for i in(0,1,2,3,7,8,9)];c=np.array([-234,-536.]);A=wall_of(P0,P1,c);plan=[P0,P1,P2,P3,P7,P8,P9];zp=18.6;h=3.5
    # nine window strips across the sea front; each has its own roof height, so the outline steps like the real one
    n=9;w=A.L/n;fl=[15,17,19,18,17,16,15,14,14];H=[zp+4.2+k*h for k in fl];low=zp+4.2+9*h
    sl=[clip(clip(plan,A.at(i*w,0,0)[:2],-A.u),A.at((i+1)*w,0,0)[:2],A.u) for i in range(n)];N_=wall_of(P9,P8,c)
    for i,s in enumerate(sl):
        s=[tuple(q) for q in s];zt=H[i]
        for f in edges(s,.05):
            mid=f.o+f.u*f.L/2;onA=abs((mid-A.o)@A.n)<.05 and f.n@A.n>.99;cut=abs(f.n@A.u)>.99 and min(abs((mid-A.o)@A.u-i*w),abs((mid-A.o)@A.u-(i+1)*w))<.05
            if cut:
                j=i+int(np.sign(f.n@A.u))
                if 0<=j<n and H[j]<zt: b.quad('White',f,0,f.L,H[j]-.1,zt+1)
                continue
            if onA:
                nf=int((zt-zp-4.2)/h+.1);k=[(.62,f.L-.62,zp+4.2+r*h+.85,zp+4.2+r*h+2.75) for r in range(nf)]+[(.5,f.L-.5,zp+.3,zp+3.4)];b.wall('White',f,0,f.L,zp,zt+1,k,reveal=.42)
                for r,q in enumerate(k): b.win(f,*q,-.4,'FrameDark' if b.r.random()<.75 else 'Frame',split=(.5,),transom=.32 if r<nf else None,glass='Glass' if b.r.random()<.72 else 'GlassLight',curt=.42,cm=('Curtain','Blind','Blind'),fw=.07)
                continue
            nf=int((zt-zp-4.2)/h+.1);k=[]
            if f.n@N_.n>.97 and f.L>2.4: q=max(1,int(f.L/2.65));k=[((j+.5)*f.L/q-.88,(j+.5)*f.L/q+.88,zp+4.2+r*h+.8,zp+4.2+r*h+2.7) for j in range(q) for r in range(nf)]
            elif f.L>8 and i==0: k=[(1.,2.9,zp+4.2+r*h+.8,zp+4.2+r*h+2.6) for r in range(9,nf)]
            elif f.L>6: k=[(f.L-2.6,f.L-.9,zp+4.2+r*h+.8,zp+4.2+r*h+2.6) for r in range(nf)]
            b.wall('White',f,0,f.L,zp,zt+1,k,reveal=.35);[b.win(f,*q,-.33,'FrameDark',split=(.5,),transom=.34,curt=.3) for q in k]
        b.poly('Roof',[(*q,zt) for q in s]);
        f=A.shift(i*w,0);b.rail(f,.05,w-.05,zt+1,1.0,-.15)
    # the lower prow at the sea corner: three bays pushed forward, with a blank flank
    pr=[A.at(-.6,-1,0)[:2],A.at(-.6,.7,0)[:2],A.at(2.2*w,2.3,0)[:2],A.at(3*w-.4,1.1,0)[:2],A.at(3*w-.4,-1,0)[:2]]
    for f in edges(pr,.4):
        if f.n@A.n<.3: b.quad('White',f,0,f.L,zp,low);continue
        k=max(1,int(round(f.L/w)));q=f.L/k;Hh=[(j*q+.5,(j+1)*q-.5,zp+4.2+r*h+.85,zp+4.2+r*h+2.75) for j in range(k) for r in range(9)]+[(j*q+.4,(j+1)*q-.4,zp+.3,zp+3.4) for j in range(k)];b.wall('White',f,0,f.L,zp,low,Hh,reveal=.42);[b.win(f,*x,-.4,'Frame' if b.r.random()<.4 else 'FrameDark',split=(.5,),transom=.32,glass='Glass' if b.r.random()<.72 else 'GlassLight',curt=.45,cm=('Curtain','Blind'),fw=.07) for x in Hh]
        b.rail(f,.1,f.L-.1,low,1.05,-.1)
    b.poly('Roof',[(*p,low) for p in pr])
    # setback penthouse with its round glass stair
    f=A.shift(0,-3.4);b.box('White',f,2*w,4.6*w,-6,0,H[2]-1,zp+4.2+19.6*h,'flrt');b.box('White',f,3*w,5.6*w,-6.4,-1.2,H[3]-1,zp+4.2+18.6*h,'flrt')
    for k in range(4): b.win(f,2*w+.6+k*2.3,2*w+2.4+k*2.3,zp+4.2+18.9*h,zp+4.2+19.5*h,.03)
    x=np.array(A.at(4.9*w,-3.6,0)[:2]);b.lathe('Glass',x,[(1.9,H[4]-1),(1.9,zp+4.2+20*h)],20,smooth=True);b.lathe('White',x,[(2.05,zp+4.2+20*h),(2.05,zp+4.2+20*h+.4),(0,zp+4.2+20*h+.4)],20)
    for t in range(12): a=t*math.pi/6;g=F(x+1.9*np.array([math.cos(a),math.sin(a)]),(math.cos(a),math.sin(a)));b.box('Frame',g,-.05,.05,0,.08,H[4]-1,zp+4.2+20*h,'flr')
    # brown stone spine, two heights
    q4,q5,q6=[np.array(o[i]) for i in(4,5,6)];Eu=(q5-q6)/np.linalg.norm(q5-q6);e_=wall_of(q5,q6,c);sp=[e_.at(-1.2,0,0)[:2],e_.at(e_.L+.8,0,0)[:2],e_.at(e_.L+.8,-8.6,0)[:2],e_.at(-1.2,-8.6,0)[:2]];b.prism('Brown',sp,4,77.,'Roof');t2=[e_.at(4.2,-.2,0)[:2],e_.at(12.6,-.2,0)[:2],e_.at(12.6,-10.4,0)[:2],e_.at(4.2,-10.4,0)[:2]];b.prism('Brown',t2,76.5,95.,'Roof');b.parapet('Brown',t2,95,.7);b.rail(e_,-1.2,4.2,77.,1.05,-.2)
    for f in edges(sp,1):
        for z in np.arange(22,76,3.5): b.box('Black',f,0,f.L,0,.012,z,z+.05,'f')
    for f in edges(t2,5):
        if f.n@A.n>.5 or f.n@N_.n>.5 or f.n@A.u>.5: [b.text('SignWhite' if f.n@A.n>.5 else 'SignBronze',f,t,f.L/2,z,1.75,.03,.2,'Georgia Bold') for t,z in(('KING',92.2),('DAVID',89.7))]
    p=e_.at(8,-5,0)[:2];b.cyl('Steel',p,.07,95,103,8);roofkit(b,e_,95,5,11,-9,-2,3)
    # podium: white ribbon parapet with the pool deck, dark recessed glass, brown stone foot
    pd=[tuple(q) for q in out('Orchid')];pd=[pd[0]]+[q for a,q in zip(pd,pd[1:]) if math.dist(a,q)>.05];deck=zp;b.poly('StonePale',[(*q,deck) for q in pd])
    for f in edges(pd,.02): b.quad('White',f,-.02,f.L+.02,deck-2.7,deck+.9);b.box('White',f,-.02,f.L+.02,-.45,0,deck+.9,deck+1.,'t');b.quad('White',F(f.o+f.u*f.L-f.n*.45,-f.n),0,f.L,deck,deck+.95);b.box('RailGlass',f,0,f.L,-.3,-.27,deck+1.,deck+1.7,'fb')
    b.poly('White',[(*q,deck-2.7) for q in pd],-1);m=inset(pd,2.6)
    for f in edges(m,.02):
        b.quad('GlassBronze',f,0,f.L,deck-6.2,deck-2.7)
        for u in np.arange(0,f.L,1.6): b.box('FrameDark',f,u-.04,u+.04,0,.08,deck-6.2,deck-2.7,'flr')
    m=inset(pd,.9);b.prism('Brown',m,2,deck-6.2,'Brown')
    for f in edges(m,.02):
        b.box('Brown',f,0,f.L,-.3,.25,deck-6.2,deck-5.5,'fblrtu')
        for u in np.arange(2,f.L-1,5.2): b.box('Brown',f,u-.35,u+.35,-1.2,-.5,deck-6.2,deck-2.7,'fblr');b.win(f,u+.6,u+3.8,6.6,9.6,.03,'FrameDark',split=(.5,),glass='GlassBronze',curt=.1) if f.L>12 else None
    g=A.shift(0,3.6);b.box('Pool',g,14,A.L+1,-2.4,2.2,deck,deck+.12,'t');b.box('White',g,13.6,A.L+1.4,-2.8,2.6,deck,deck+.1,'flrt')
    safe=inset(pd,2.2);inside=lambda q:all((np.array(q)-e.o)@e.n<0 for e in edges(safe,3)) 
    for k in range(12):
        x=A.at(1+k*2.6,5.2,0)[:2]
        if not inside(x): continue
        b.box('SignWhite',A,1+k*2.6,1.7+k*2.6,4.,5.8,deck+.2,deck+.4,'fblrt');b.cyl('Steel',x,.03,deck,deck+2.4,6);b.lathe('SignWhite' if k%3 else 'SkyBlue',np.array(x),[(1.35,deck+2.2),(0,deck+2.75)],8,smooth=False)
    return [b]
# ---------------------------------------------------------------- Orchid, on its own outline
ORCHID=dict(id='m21258',center=(-300.9,-370.3),ground=6.0,a=[(-313.8,-381.7),(-317.8,-368.9),(-322.1,-355.0),(-315.7,-353.0),(-313.7,-359.6),(-311.9,-366.9),(-288.6,-358.3),(-284.3,-372.1)])
def arch(b,m,f,u0,u1,z0,z1,rise,d,rev,n=7):
    """Close the top corners of an opening to a flat arch and give it a curved soffit."""
    t=np.linspace(0,math.pi,2*n+1);cu,hw=(u0+u1)/2,(u1-u0)/2;x=cu-hw*np.cos(t);z=z1-rise+rise*np.sin(t)**.8;N=(*f.n,0)
    for i in range(2*n):
        k=u0 if i<n else u1;A,B,C=f.at(k,d,z1),f.at(x[i],d,z[i]),f.at(x[i+1],d,z[i+1]);b.tris(m,[[A,B,C]],[[N]*3],[[(k,z1),(x[i],z[i]),(x[i+1],z[i+1])]])
        q=[f.at(x[i],d,z[i]),f.at(x[i+1],d,z[i+1]),f.at(x[i+1],d-rev,z[i+1]),f.at(x[i],d-rev,z[i])];v=np.array([cu-(x[i]+x[i+1])/2,-1.2]);v/=np.linalg.norm(v);w=(f.u[0]*v[0],f.u[1]*v[0],v[1]);b.tris(m,[[q[0],q[1],q[2]],[q[0],q[2],q[3]]],[[w]*3]*2,[[(0,0),(.4,0),(.4,rev)],[(0,0),(.4,rev),(0,rev)]])
def Orchid():
    a=[np.array(p) for p in ORCHID['a']];b=Building('L_Orchid',(*ORCHID['center'],ORCHID['ground']),['m21258','m20386'],10);z0,z1=17.4,67.4;nf=14;h=3.2;c=np.array([-303,-368.]);b.poly('Roof',[(*p,z1-.7) for p in a]);b.poly('StonePale',[(*p,z0) for p in a],-1)
    def stack(f,us,L0,L1,lamps=True):
        """Columns of arched loggias. The same wall carries the plain stretches."""
        H=[(u0,u1,z0+.75+r*h,z0+.75+r*h+2.3) for u0,u1 in us for r in range(nf)];b.wall('White',f,L0,L1,z0,z1,H,reveal=.62,d=0)
        for u0,u1,x,y in H:
            arch(b,'White',f,u0,u1,x,y,.72,0,.62);b.win(f,u0,u1,x,y,-.6,'FrameDark',split=(.33,.66),transom=None,glass='Glass' if b.r.random()<.75 else 'GlassLight',curt=.45,cm=('Curtain',),fw=.05)
            b.box('White',f,u0-.2,u1+.2,0,.42,x-.42,x-.02,'flrtu');b.box('White',f,u0-.14,u1+.14,0,.3,x-.6,x-.42,'flru')
            for k in(.32,.62,.92): b.box('Rail',f,u0,u1,.3,.34,x+k-.02,x+k+.02,'fbtu')
            for u in(u0+.02,(u0+u1)/2,u1-.02): b.box('Rail',f,u-.02,u+.02,.3,.34,x,x+.94,'flr')
            # raised hood over the arch
            t=np.linspace(0,math.pi,11);cu,hw=(u0+u1)/2,(u1-u0)/2+.1;X=cu-hw*np.cos(t);Z=y-.72+.82*np.sin(t)**.8
            for i in range(10):
                p,q=(X[i],Z[i]),(X[i+1],Z[i+1]);v=np.array([-(q[1]-p[1]),q[0]-p[0]]);v/=np.linalg.norm(v)+1e-9;A,B,C,D=f.at(*[p[0],0,p[1]]),f.at(q[0],0,q[1]),f.at(q[0]+v[0]*.16,.24,q[1]+v[1]*.16),f.at(p[0]+v[0]*.16,.24,p[1]+v[1]*.16);T=[f.at(p[0]+v[0]*.2,0,p[1]+v[1]*.2),f.at(q[0]+v[0]*.2,0,q[1]+v[1]*.2)];w=(f.n[0],f.n[1],-.2);b.tris('White',[[A,B,C],[A,C,D]],[[w]*3]*2,[[(0,0),(.4,0),(.4,.2)],[(0,0),(.4,.2),(0,.2)]]);w=(f.u[0]*v[0]+f.n[0]*.2,f.u[1]*v[0]+f.n[1]*.2,v[1]);b.tris('White',[[D,C,T[1]],[D,T[1],T[0]]],[[w]*3]*2,[[(0,0),(.4,0),(.4,.2)],[(0,0),(.4,.2),(0,.2)]])
        for (p0,p1),(q0,q1) in zip(us,us[1:]):
            m=(p1+q0)/2;b.box('White',f,m-.2,m+.2,0,.34,z0,z0+nf*h+.5,'flrt')
            for r in range(nf): b.box('Steel',f,m-.09,m+.09,.34,.5,z0+.95+r*h,z0+1.2+r*h,'flrtu')
        b.box('Black',f,L0+1.,L1-1.,0,.01,z1-3.9,z1-3.3,'f') if len(us)>4 else None
    fN=edge(a,7);p=(fN.L-.5)/8;stack(fN,[(.25+k*p+.4,.25+(k+1)*p-.4) for k in range(8)],0,fN.L);b.text('SignPink',fN,'Orchid Tel Aviv',fN.L/2,z1-3.0,2.5,.12,.3,'Georgia Bold',space=1.1)
    fW=edge(a,0);stack(fW,[(.55,3.3)],0,fW.L);f2=edge(a,1);stack(f2,[(.7,2.7),(3.5,5.5),(11.3,13.6)],0,f2.L);b.text('SignDark',f2,'ORCHID',3.2,z1-2.4,1.0,.05,.12)
    b.box('White',f2,6.1,10.6,-6,.8,z0-7.1,z1+3.2,'fblrtu')
    for r in range(nf+1): b.win(f2,8.9,9.9,z0+1.+r*h,z0+2.3+r*h,.82,'Frame',split=(),curt=.2)
    b.box('White',f2,5.6,11.1,-6.4,1.1,z1+2.6,z1+3.6,'fblrtu')
    fs=edge(a,5);p=(fs.L-.6)/6;stack(fs,[(.3+k*p+.6,.3+(k+1)*p-.6) for k in range(6)],0,fs.L)
    for i,j in((2,3),(3,4),(4,5)): e=edge(a,i);b.quad('White',e,0,e.L,z0,z1)
    e=edge(a,6);stack(e,[(e.L-3.6,e.L-.7)],0,e.L);b.box('White',e,2,7,-1,1.8,2,z1+1.5,'flrt');[b.box('Concrete',e,2.4,6.6,1.8,1.82,z0+r*h+.6,z0+r*h+1.5,'f') for r in range(nf)]
    b.parapet('White',a,z1-.7,1.,.3);b.prism('White',[fN.at(9,-4,0)[:2],fN.at(18,-4,0)[:2],fN.at(18,-11,0)[:2],fN.at(9,-11,0)[:2]],z1-.7,z1+3.4,'Roof');hh=[fN.at(u,d,0)[:2] for u,d in((10.6,-3),(16.4,-3),(16.4,-9.5),(10.6,-9.5))];b.prism('White',hh,z1+3.3,z1+8.2,'Roof');[b.box('White',w,-.3,w.L+.3,-.6,.35,z1+7.6,z1+8.6,'fblrtu') for w in edges(hh,2)];[b.win(fN.shift(0,-3),u,u+1.,z1+4.6,z1+6.6,.03,'FrameDark',split=()) for u in(11.6,13.,14.4)];roofkit(b,fN,z1-.7,18.5,27,-11,-2,6);t=fN.at(13,-7,0)[:2]
    for s_ in(-1,1): b.cyl('Steel',(t[0]+s_*.9,t[1]),.06,z1+8.2,z1+11.,6)
    b.cyl('Steel',t,.05,z1+8.2,z1+14,6)
    # stone lobby floor on square piers
    b.prism('StonePale',inset(a,3.2),1.8,z0,False)
    for f in edges(a,4):
        b.box('StonePale',f,-.4,f.L+.4,-1.,.5,z0-2.3,z0-.05,'fblrtu');b.box('StonePale',f,-.4,f.L+.4,-3.4,.9,z0-7.1,z0-6.2,'fblrtu');n=max(1,int(round(f.L/5.8)));w=f.L/n
        for k in range(n+1): u=min(max(k*w,.55),f.L-.55);b.box('StonePale',f,u-.55,u+.55,-1.2,.0,1.8,z0-2.2,'fblr')
        for k in range(int((f.L-6.4)/3.2)): b.win(f,3.4+k*3.2,6.4+k*3.2,z0-6.1,z0-2.5,-3.15,'FrameBrown',split=(.5,),transom=.75,glass='GlassLight',curt=.25);b.win(f,3.4+k*3.2,6.4+k*3.2,z0-11.,z0-7.4,-3.15,'FrameDark',split=(.5,),glass='Glass',curt=.1)
        [b.box('Lamp',f,u-.1,u+.1,-.1,.1,z0-2.32,z0-2.3,'u') for u in np.arange(2,f.L-1,2.4)]
    return [b]
# ---------------------------------------------------------------- Isrotel tower
def Isrotel():
    o=out('Isrotel');b=Building('L_Isrotel',org('Isrotel'),['m20943','m21260'],11);c=np.array([-241.5,-298.]);R=15.6;z0=29.0;h=3.3;nf=17;zt=z0+nf*h;K=15;da=360/K;sea=196.;ang=lambda t:np.array([math.cos(math.radians(t)),math.sin(math.radians(t))])
    def seg(t0,t1,z0,z1,holes,m='StonePale',r=R,sub=6,cap=True):
        """Curved wall over an arc, flat strips fine enough to read as round."""
        n=max(1,int(round((t1-t0)/(da/sub))));T=np.linspace(t0,t1,n+1)
        for p,q in zip(T,T[1:]):
            A,B=c+ang(p)*r,c+ang(q)*r;f=wall_of(A,B,c);y0=z0
            hs=[w for w in holes if w[0]-.01<=p and q<=w[1]+.01]
            for _,_,x0,x1 in sorted(hs,key=lambda w:w[2]):
                if x0>y0: b.quad(m,f,0,f.L,y0,x0)
                y0=x1;b.box(m,f,0,f.L,-.4,0,x0-1e-4,x0,'t');b.box(m,f,0,f.L,-.4,0,x1,x1+1e-4,'u')
            if z1>y0: b.quad(m,f,0,f.L,y0,z1)
    def bay(i,k,z):
        """One window of the drum: two curved strips of teal glass, and on every other floor a rounded balcony."""
        t=i*da;s=da/6;w0,w1=t-1.5*s,t+1.5*s;y0,y1=z+(.35 if (i+k)%2==0 else .95),z+2.55
        A,B=c+ang(w0)*(R-.4),c+ang(w1)*(R-.4);g=wall_of(A,B,c);b.win(g,0,g.L,y0,y1,0,'Frame' if b.r.random()<.5 else 'FrameDark',split=(.34,.67),transom=None,glass='GlassTeal' if b.r.random()<.75 else 'Glass',curt=.35,cm=('Curtain','CurtainTeal'),fw=.05)
        for q,s_ in((w0,1),(w1,-1)): v=c+ang(q)*R;f=F(v,s_*np.array([-ang(q)[1],ang(q)[0]]));r=(-.4,0) if f.u@ang(q)>0 else (0,.4);b.quad('StonePale',f,*r,y0,y1)
        if (i+k)%2==0:
            e=c+ang(t)*(R-.35);a=ang(t);tn=np.array([-a[1],a[0]]);th=np.linspace(-90,90,11);P=[e+a*1.75*math.cos(math.radians(x))+tn*1.95*math.sin(math.radians(x)) for x in th];b.poly('White',[(*p,z+.28) for p in P],1);b.poly('White',[(*(e+(p-e)*.8),z-.12) for p in P],-1)
            for p,q in zip(P,P[1:]):
                f=wall_of(p,q,e);b.quad('White',f,0,f.L,z+.02,z+.3);A_,B_=e+(p-e)*.8,e+(q-e)*.8;pt=[(*p,z+.02),(*q,z+.02),(*B_,z-.12),(*A_,z-.12)];N=[(*(f.n*.4),-.9)]*3;b.tris('White',[[pt[0],pt[1],pt[2]],[pt[0],pt[2],pt[3]]],[N,N],[[(0,0),(.6,0),(.6,.4)],[(0,0),(.6,.4),(0,.4)]]);b.box('RailGlass',f,0,f.L,-.03,0,z+.34,z+1.2,'fb');b.box('Frame',f,0,f.L,-.05,.02,z+1.2,z+1.26,'fbtu')
        return (w0,w1,y0,y1)
    H=[bay(i,k,z0+k*h) for i in range(K) for k in range(nf)]
    off=da/4;seg(-1.5*da/6,360-1.5*da/6,z0,zt,[(w[0],w[1],w[2],w[3]) for w in H]+[(w[0]+360,w[1]+360,w[2],w[3]) for w in H if w[1]<=0])
    # the top steps back in white terraces either side of the sea shaft
    for k in range(5):
        z=zt+k*3.1;g=(24,46,72,104,140)[k];t0,t1=sea+g,sea+360-g*.8;n=int((t1-t0)/6);T=np.linspace(t0,t1,n+1);r=R-.3*k
        for i,(p,q) in enumerate(zip(T,T[1:])):
            f=wall_of(c+ang(p)*r,c+ang(q)*r,c);b.quad('StonePale' if i%3==2 else 'GlassTeal',f,0,f.L,z+.9,z+2.7,-.25);b.quad('StonePale',f,0,f.L,z,z+.9);b.box('White',f,-.05,f.L+.05,-1.,.45,z+2.55,z+3.1,'ftu');b.box('White',f,-.02,f.L+.02,-.3,.1,z,z+.35,'ft')
        for q,s_ in((t0,-1),(t1,1)): v=ang(q);f=F(c+v*r,s_*np.array([-v[1],v[0]]));rr=(-7,0) if f.u@v>0 else (0,7);b.quad('White',f,*rr,z,z+3.1)
        pts=[c]+[c+ang(t)*(r+.0) for t in T];b.poly('Roof',[(*p,z+3.1) for p in pts]);v=np.linspace(t1,t0+360,8)
        for p,q in zip(v,v[1:]):
            f=wall_of(c+ang(p)*(r+.2),c+ang(q)*(r+.2),c);b.box('White',f,-.03,f.L+.03,-.6,.35,z-.35,z+.75,'fbtu') if k<4 else None;b.box('RailGlass',f,0,f.L,-.1,-.07,z+.75,z+1.3,'fb') if k<4 else None
    b.lathe('Roof',c,[(R,zt),(0,zt)],48,smooth=False);b.lathe('White',c,[(8.6,zt),(8.6,zt+22)],36)
    f=F(c+ang(sea)*11.6,ang(sea));b.box('White',f,-4.2,4.2,-8,0,zt-3.,zt+22.2,'flrt');b.box('White',f,-3.2,3.2,-1,.35,zt-3,zt+22.2,'flrt')
    for k in range(6): [b.win(f,s_*2.5-.4,s_*2.5+.4,zt+1+k*3.1,zt+2.1+k*3.1,.37,'FrameDark',split=(),curt=0) for s_ in(-1,1)]
    b.text('SignDark',f,'ISROTEL',0,zt+17.6,1.25,.36,.16);b.text('SignDark',f,'לטורשי',0,zt+19.4,1.35,.36,.16)
    # saucer, blue maintenance ring, mast
    zd=zt+21.2;b.lathe('White',c,[(8.4,zd),(11.8,zd+4.6)],48);b.lathe('White',c,[(11.8,zd+4.6),(11.8,zd+5.7),(0,zd+5.7)],48,smooth=False);b.lathe('RailGlass',c,[(11.5,zd+5.7),(11.5,zd+6.8)],48)
    for r,z in((13.6,zd+1.9),(13.6,zd+2.9),(12.4,zd+1.9)): b.lathe('SkyBlue',c,[(r,z),(r,z+.18)],40);b.lathe('SkyBlue',c,[(r-.18,z),(r-.18,z+.18)],40,flip=True);b.lathe('SkyBlue',c,[(r,z+.18),(r-.18,z+.18)],40)
    for t in range(0,360,18): v=ang(t);g=F(c+v*13.5,v);b.box('SkyBlue',g,-.08,.08,-5.4,0,zd+1.9,zd+2.08,'lrtu');b.box('SkyBlue',g,-.05,.05,-.1,0,zd+1.9,zd+2.9,'fblr')
    g=F(c,ang(sea));b.box('SkyBlue',g,-3,3,-3,3,zd+5.7,zd+8.2,'fblrt');b.cyl('Steel',c,.08,zd+8,zd+17,8);roofkit(b,g,zd+5.7,-8,7,-7,5,5)
    # flared brown underside on a drum, then the low commercial base
    b.lathe('White',c,[(R+.5,z0-.5),(R+.5,z0+.05),(R-.1,z0+.05)],60,smooth=False);b.lathe('Tan',c,[(9.4,z0-4.6),(12.4,z0-2.6),(R+.5,z0-.5)],48);b.lathe('Brown',c,[(9.4,8),(9.4,z0-4.6)],36)
    for t in range(0,360,20): v=ang(t);g=F(c+v*9.4,v);b.box('Glass',g,-.9,.9,0,.05,17.6,22.5,'flrtu')
    pd=[tuple(p) for p in o];zp=17.;b.prism('StonePale',pd,3,zp,'Roof');b.parapet('White',pd,zp,1.,.3)
    for f in edges(pd,6):
        b.box('White',f,-.1,f.L+.1,-.1,1.4,12.2,12.8,'flrtu');n=max(1,int(f.L/4));w=f.L/n
        for k in range(n):
            if w>2: b.win(f,k*w+.4,(k+1)*w-.4,8.4,11.9,.03,'FrameDark',split=(.33,.66),transom=.75,glass='GlassLight' if b.r.random()<.3 else 'Glass',curt=.1);b.win(f,k*w+.7,(k+1)*w-.7,13.6,15.9,.03,split=(.5,),glass='Glass',curt=.3)
    return [b]
# ---------------------------------------------------------------- textures
def tex_all():
    n=1024;r=np.random.default_rng(21)
    def blur(ax,ay): f=np.fft.fftfreq(n)[:,None]**2*ay*ay+np.fft.fftfreq(n)[None]**2*ax*ax;a=np.fft.ifft2(np.fft.fft2(r.standard_normal((n,n)))*np.exp(-20*f)).real;return (a-a.mean())/a.std()
    Y,X=np.mgrid[0:n,0:n]/n;fine,mid,big,streak=blur(1,1),blur(8,8),blur(60,60),blur(3,70)
    def emit(k,col,ht,rough,s=2.,ao=None):
        c=np.clip(col,0,1);c=c if c.ndim==3 else np.repeat(c[...,None],3,2);save('T_LN_%s_C'%k,c);gx=(np.roll(ht,-1,1)-np.roll(ht,1,1))*s;gy=(np.roll(ht,-1,0)-np.roll(ht,1,0))*s;q=np.stack([-gx,gy,np.ones_like(ht)],-1);q/=np.linalg.norm(q,axis=-1,keepdims=True);save('T_LN_%s_N'%k,q*.5+.5);save('T_LN_%s_O'%k,np.stack([np.ones((n,n)) if ao is None else np.clip(ao,0,1),np.clip(rough,0,1),np.zeros((n,n))],-1))
    line=lambda x,w:np.clip(1-np.minimum(x%1,1-x%1)/w,0,1)        # 1 on the joint
    emit('Plaster',.945-.012*np.clip(streak,0,3)-.010*big-.004*mid-.004*fine,.25*fine+.5*mid,.9+.03*mid,.35)
    e=line(X*4,.012);emit('Panel',.95-.35*e-.012*np.clip(streak,-1,3),-6*e+.1*fine,.85+.04*mid,.5,1-.5*e)
    w=.5+.5*np.cos(X*2*np.pi*16);w=w**.6;emit('Ribbed',.70+.25*w-.02*streak+.02*fine,14*w+.5*fine,np.full((n,n),.95),.35,.55+.45*w)
    e=line(Y*4,.012);emit('Courses',.94-.22*e-.02*np.clip(streak,0,3)-.008*mid,-4*e+.3*fine,.9+.03*mid,.4,1-.4*e)
    def ash(nx,ny,jw,var,amp,k,rough,warm=0.):
        row=np.floor(Y*ny).astype(int);xx=X*nx+.5*(row%2);col=np.floor(xx).astype(int)%nx;t=r.normal(0,1,(ny,nx))[row,col];e=np.maximum(line(xx,jw*nx),line(Y*ny,jw*ny));c=.90+var*t-.02*np.clip(streak,0,3)-.25*e+.012*fine+.02*mid;c=np.stack([c,c*(1-.02*warm-.012*warm*t),c*(1-.05*warm-.02*warm*t)],-1);emit(k,c,-5*e+amp*(.5*fine+1.2*mid),rough,.5,1-.5*e)
    ash(4,8,.0028,.022,.25,'Stone',.85+.04*mid);ash(6,12,.005,.065,1.5,'Block',.92+.03*mid,1.);ash(8,24,.007,.09,.8,'Brick',.9+.03*mid)
    s=(Y*20)%1;w=np.sin(np.pi*s)**.5;emit('Slats',.58+.38*w-.015*streak,9*w,.8+.02*mid,.4,.5+.5*w)
    s=(Y*8)%1;e=line(Y*8,.04);g=blur(80,1.5);emit('Wood',.80-.45*e+.07*g+.05*r.normal(0,1,8)[np.floor(Y*8).astype(int)],-5*e+.6*g,.85+.05*g,.4,1-.6*e)
    row=np.floor(Y*14);xx=(X*12+.5*(row%2))%1-.5;yy=(Y*14)%1-.5;d=np.hypot(xx,yy*12/14*1.0);k=np.clip((d-.27)/.03,0,1);emit('Perf',.10+.85*k-.01*streak,8*k,np.full((n,n),.85),.4,.3+.7*k)
    emit('Enamel',.965-.012*np.clip(streak,0,3)-.008*big,.08*mid,.85+.06*big,.2)
    sw=np.sin(9*big+5*np.sin(3*blur(40,40)));e=np.clip(1-np.abs(sw)/.12,0,1);emit('Relief',.95-.05*e-.01*np.clip(streak,0,3),-3*e+.3*mid,.92+.02*mid,.4);print('TEXTURES')
# ---------------------------------------------------------------- build
ALL=[Carlton,CrazyHouse,LeonardoHerods,Crowne,Renaissance,Sheraton,Dan,Orchid,KingDavid,Isrotel]
if __name__=='__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True);J=LM/'north.json';old={r['name']:r for r in json.loads(J.read_text())} if J.exists() else {}
    if not ARGS or 'textures' in ARGS: tex_all()
    for g in ALL:
        if ARGS and g.__name__ not in ARGS: continue
        for b in g(): old[b.name]=b.finish()
    order=['L_'+g.__name__ for g in ALL];J.write_text(json.dumps([old[k] for k in order if k in old],indent=1));print('LANDMARKS_DONE',len(old))
