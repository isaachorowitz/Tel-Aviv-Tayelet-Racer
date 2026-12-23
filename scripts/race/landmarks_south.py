"""blender -b -P landmarks_south.py [-- Name Name ... textures] : the landmark buildings on the south half of the seafront, built on their map outlines.
World metres: x east, y south, z up. A wall frame runs u along the wall, w out of it, z above the building's ground. Out: L_*.tlv, T_LS_*.png, landmarks/south.json.
Heights: Opera Tower from the map; Kempinski and the slatted tower scaled against it in photos 132307623 and 192927699; Royal Beach from 191648079."""
import sys,pathlib,json,math;sys.path.insert(0,str(pathlib.Path(__file__).parent))
from artkit import *
from mathutils import geometry,Vector
LM=ROOT/'world/race/landmarks';FP=json.loads((LM/'footprints.json').read_text())['south'];ARGS=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
GROUND=dict(SlattedTower=4.5,Intercontinental=6.35)      # the sampled value sits below (or above) all the ground around these two
EXTRA=dict(OperaTower=['m41393'])                      # the tower's lower wing, a separate outline on the map
FONT='/System/Library/Fonts/Supplemental/'
# ---------------------------------------------------------------- materials
MAT={}
def mat(k,rgb,rough=.8,tex=None,tile=None,metal=0,**sc):
    m=dict(mi='LS_'+k,master='M_Building');m.update({'tex':'LS_'+tex} if tex else {});m['vectors']=dict(Tint=list(rgb));m['scalars']=dict(RoughScale=rough,Metal=metal,**({'Tile':tile} if tile else {}),**sc);MAT[k]=m
mat('White',(.80,.81,.82),.75,'Panel',3.15);mat('Plain',(.78,.78,.76),.7);mat('Soffit',(.55,.55,.54),.85);mat('Blue',(.085,.17,.30),.42);mat('BlueDark',(.022,.042,.075),.4);mat('PaleBlue',(.30,.42,.50),.4)
mat('Glass',(.02,.035,.045),.05);mat('GlassBlue',(.016,.055,.13),.05);mat('GlassTeal',(.022,.064,.069),.06);mat('GlassPale',(.10,.19,.20),.07);mat('GlassBlack',(.007,.009,.013),.05);mat('Curtain',(.34,.36,.35),.35);mat('CurtainTeal',(.075,.175,.172),.2);mat('Blind',(.42,.43,.42),.5)
mat('RailGlass',(.12,.20,.19),.06);mat('Frame',(.62,.64,.65),.4);mat('FrameDark',(.022,.026,.032),.4);mat('Steel',(.55,.56,.57),.35,None,None,1);mat('Room',(.03,.028,.026),.9);mat('Lit',(.075,.055,.037),.12,Glow=.25);mat('RailClear',(.045,.075,.078),.05)
mat('Pink',(.68,.53,.42),.8,'Ashlar',4.8);mat('Limestone',(.70,.66,.59),.8,'Ashlar',4.8);mat('WhiteStone',(.86,.85,.82),.75,'Ashlar',4.8);mat('GlassSlate',(.024,.044,.062),.05);mat('Olive',(.040,.048,.024),.6);mat('Bitumen',(.075,.072,.068),.9);mat('Hedge',(.035,.075,.025),.95,'Rough',2.);mat('Cream',(.78,.60,.37),.9,'Block',3.);mat('GlassLeaf',(.008,.028,.024),.08);mat('Beige',(.62,.56,.47),.8,'Courses',6.8);mat('Tan',(.50,.375,.235),.95,'Block',3.6);mat('TanTrim',(.52,.405,.275),.9);mat('Ruin',(.60,.42,.23),.95,'Rough',2.);mat('Dome',(.80,.80,.77),.7)
mat('Louvre',(.27,.29,.295),.55);mat('Grey',(.36,.37,.37),.8);mat('Roof',(.34,.33,.31),.95);mat('Green',(.012,.16,.12),.45);mat('Bronze',(.042,.056,.040),.5);mat('Sign',(.035,.037,.04),.45);mat('Wood',(.23,.13,.06),.7);mat('Tile',(.48,.21,.10),.85);mat('Pool',(.02,.10,.20),.1);mat('Flag',(.78,.79,.82),.8);mat('FlagBlue',(.02,.06,.36),.8)
# ---------------------------------------------------------------- mesh builder
class F:
    """Wall frame from a to b; the outward normal points away from `inside`."""
    def __init__(s,a,b,inside=None,flip=False):
        s.o=np.array(a,float);d=np.array(b,float)-s.o;s.L=float(np.hypot(*d));s.t=d/s.L;s.n=np.array([s.t[1],-s.t[0]])
        if inside is not None and s.n@(np.array(inside)-s.o)>0 or flip: s.n=-s.n
    def xy(s,u,w=0): return s.o+s.t*u+s.n*w
    def off(s,u=0,w=0): f=F.__new__(F);f.o=s.xy(u,w);f.t=s.t;f.n=s.n;f.L=s.L-u;return f
    def ret(s,u,sign,w=0):
        """The return wall at u, running inwards; it faces along +t (sign 1) or -t."""
        f=F.__new__(F);f.o=s.xy(u,w);f.t=-s.n;f.n=s.t*sign;f.L=99;return f
def inset(p,d):
    p=np.array(p,float);a=np.sum(p[:,0]*np.roll(p[:,1],-1)-np.roll(p[:,0],-1)*p[:,1]);s=np.sign(a);e=np.roll(p,-1,0)-p;e/=np.linalg.norm(e,axis=1)[:,None];n=np.c_[e[:,1],-e[:,0]]*s;m=n+np.roll(n,1,0);m/=np.maximum((m*n).sum(1),.4)[:,None];return p-m*d
def walls(p):
    p=np.array(p,float);s=np.sum(p[:,0]*np.roll(p[:,1],-1)-np.roll(p[:,0],-1)*p[:,1])>0;return [F(a,b,flip=not s) for a,b in zip(p,np.roll(p,-1,0))]
class B:
    def __init__(s,name,seed=1):
        s.name=name;o=FP[name][0];s.o=np.array([*o['center'],GROUND.get(name,o['ground'])]);s.rep=[x['id'] for x in FP[name]]+EXTRA.get(name,[]);s.m=[];s.q=[];s.nn=[];s.uv=[];s.k=[];s.c=[];s.r=np.random.default_rng(seed)
    def slot(s,k):
        if k not in s.m: assert k in MAT,k;s.m.append(k)
        return s.m.index(k)
    def quad(s,k,p,n,uv,c=1.): s.q.append(p);s.nn.append(n);s.uv.append(uv);s.k.append(s.slot(k));s.c.append(c)
    def face(s,f,k,u0,u1,z0,z1,w=0.,c=1.):
        if u1-u0<1e-4 or z1-z0<1e-4: return
        a,b=f.xy(u0,w),f.xy(u1,w);s.quad(k,((*a,z0),(*b,z0),(*b,z1),(*a,z1)),(*f.n,0),((u0,z0),(u1,z0),(u1,z1),(u0,z1)),c)
    def side(s,f,k,u,w0,w1,z0,z1,sg,c=1.):
        a,b=f.xy(u,w0),f.xy(u,w1);s.quad(k,((*a,z0),(*b,z0),(*b,z1),(*a,z1)),(*(f.t*sg),0),((w0,z0),(w1,z0),(w1,z1),(w0,z1)),c)
    def flat(s,f,k,u0,u1,w0,w1,z,sg,c=1.):
        s.quad(k,tuple((*f.xy(u,w),z) for u,w in((u0,w0),(u1,w0),(u1,w1),(u0,w1))),(0,0,sg),((u0,w0),(u1,w0),(u1,w1),(u0,w1)),c)
    def box(s,f,k,u0,u1,w0,w1,z0,z1,skip='b',c=1.):
        """Faces: f front, b back, l r sides, t top, d underside."""
        if 'f' not in skip: s.face(f,k,u0,u1,z0,z1,w1,c)
        if 'b' not in skip: a,b=f.xy(u0,w0),f.xy(u1,w0);s.quad(k,((*a,z0),(*b,z0),(*b,z1),(*a,z1)),(*-f.n,0),((u0,z0),(u1,z0),(u1,z1),(u0,z1)),c)
        if 'l' not in skip: s.side(f,k,u0,w0,w1,z0,z1,-1,c)
        if 'r' not in skip: s.side(f,k,u1,w0,w1,z0,z1,1,c)
        if 't' not in skip: s.flat(f,k,u0,u1,w0,w1,z1,1,c)
        if 'd' not in skip: s.flat(f,k,u0,u1,w0,w1,z0,-1,c)
    def poly(s,f,k,pts,w=0.,c=1.):
        """A flat polygon on the wall, pts in (u,z), convex."""
        q=[(*f.xy(u,w),z) for u,z in pts]
        for i in range(1,len(q)-1,2): j=min(i+2,len(q)-1);s.quad(k,(q[0],q[i],q[i+1],q[j]),(*f.n,0),(pts[0],pts[i],pts[i+1],pts[j]),c)
    def cap(s,k,p,z,sg=1,c=1.):
        p=[tuple(map(float,q)) for q in p]
        for t in geometry.tessellate_polygon([[Vector((*q,0)) for q in p]]):
            a=[p[i] for i in t];s.quad(k,tuple((*q,z) for q in(*a,a[2])),(0,0,sg),(*a,a[2]),c)
    def ext(s,k,p,z0,z1,top=None,bottom=None,c=1.):
        for f in walls(p): s.face(f,k,0,f.L,z0,z1,0,c)
        if top: s.cap(top,p,z1)
        if bottom: s.cap(bottom,p,z0,-1)
    def rod(s,k,a,b,r0,r1=None,n=8,cap=True):
        """A round bar with smooth sides."""
        a,b=np.array(a,float),np.array(b,float);r1=r0 if r1 is None else r1;d=b-a;L=np.linalg.norm(d);d/=L;x=np.cross(d,(0,0,1) if abs(d[2])<.9 else (1,0,0));x/=np.linalg.norm(x);y=np.cross(d,x);A=np.linspace(0,2*np.pi,n+1);R=[np.cos(t)*x+np.sin(t)*y for t in A]
        for i in range(n):
            v=[R[i]*r0,R[i+1]*r0,R[i+1]*r1,R[i]*r1];g=[R[i],R[i+1],R[i+1],R[i]];s.quad(k,(tuple(a+v[0]),tuple(a+v[1]),tuple(b+v[2]),tuple(b+v[3])),tuple(map(tuple,g)),((A[i]*r0,0),(A[i+1]*r0,0),(A[i+1]*r0,L),(A[i]*r0,L)))
            if cap:
                for p,r,sg in((a,r0,-1),(b,r1,1)):
                    if r>.01: s.quad(k,(tuple(p),tuple(p+R[i]*r),tuple(p+R[i+1]*r),tuple(p+R[i+1]*r)),tuple(d*sg),((0,0),(r,0),(r,r),(r,r)))
    def lathe(s,k,c,prof,n=48,a0=0.,a1=2*math.pi,smooth=True):
        """Turn (radius, z) pairs about a vertical axis; every pair of points is one hard-edged ring unless the profile is a curve."""
        A=np.linspace(a0,a1,n+1);P=np.array(prof,float);T=np.diff(P,axis=0);N=np.c_[T[:,1],-T[:,0]];N/=np.maximum(np.linalg.norm(N,axis=1),1e-9)[:,None]
        V=np.zeros_like(P);V[:-1]+=N;V[1:]+=N;V/=np.maximum(np.linalg.norm(V,axis=1),1e-9)[:,None]
        for j in range(len(T)):
            for i in range(n):
                q=[];g=[]
                for a,m in((A[i],j),(A[i+1],j),(A[i+1],j+1),(A[i],j+1)):
                    v=V[m] if smooth and V[m]@N[j]>.8 else N[j];b=a if smooth or n>16 else (A[i]+A[i+1])/2;q.append((c[0]+P[m][0]*math.cos(a),c[1]+P[m][0]*math.sin(a),P[m][1]));g.append((v[0]*math.cos(b),v[0]*math.sin(b),v[1]))
                R=max(P[j][0],.3);s.quad(k,tuple(q),tuple(g),((A[i]*R,P[j][1]),(A[i+1]*R,P[j][1]),(A[i+1]*R,P[j+1][1]),(A[i]*R,P[j+1][1])))
    def mesh(s,k,o):
        """Take a Blender mesh object already in local axes."""
        from shapes import corners
        p,n,u=corners(o,1.);j=s.slot(k);s.extra=getattr(s,'extra',[]);s.extra.append((p,n,u,np.full(len(p),j)))
    def text(s,k,f,txt,u,z,h,w=0.,depth=.12,font='Arial Bold.ttf',align='CENTER',slant=0.):
        """Raised lettering on a wall, reading correctly for someone facing it."""
        c=bpy.data.curves.new('t','FONT');c.body=txt;c.size=h/.72;c.extrude=depth/2;c.align_x=align;c.resolution_u=3;c.shear=slant;c.font=bpy.data.fonts.load(FONT+font,check_existing=True);o=bpy.data.objects.new('t',c);bpy.context.scene.collection.objects.link(o);bpy.context.view_layer.update()
        m=bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()));m.calc_loop_triangles();v=np.array([x.co for x in m.vertices]);t=np.array([x.vertices for x in m.loop_triangles]);bpy.data.objects.remove(o)
        r=np.array([f.n[1],-f.n[0]])                     # x east, y south: the viewer's right when facing the wall
        P=np.c_[f.xy(u,w)+v[:,:1]*r+(v[:,2:3]+depth/2)*f.n,z+v[:,1]];N=np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]]);k_=np.linalg.norm(N,axis=1)>1e-9;t,N=t[k_],N[k_];N/=np.linalg.norm(N,axis=1)[:,None];N=np.c_[N[:,:1]*r+N[:,2:3]*f.n,N[:,1]]
        s.extra=getattr(s,'extra',[]);s.extra.append((P[t],np.repeat(N[:,None],3,1),np.zeros((len(t),3,2)),np.full(len(t),s.slot(k))))
    def save(s):
        Q=np.array(s.q,float);N=np.array([np.broadcast_to(np.array(n,float),(4,3)) for n in s.nn]);U=np.array(s.uv,float);K=np.array(s.k);C=np.array(s.c,float)
        T=np.concatenate([Q[:,[0,1,2]],Q[:,[0,2,3]]]);TN=np.concatenate([N[:,[0,1,2]],N[:,[0,2,3]]]);TU=np.concatenate([U[:,[0,1,2]],U[:,[0,2,3]]]);K=np.r_[K,K];C=np.r_[C,C]
        if hasattr(s,'extra'):
            e=[np.concatenate(x) for x in zip(*s.extra)];T=np.concatenate([T,e[0]]);TN=np.concatenate([TN,e[1]]);TU=np.concatenate([TU,e[2]]);K=np.r_[K,e[3]];C=np.r_[C,np.ones(len(e[3]))]
        T[...,:2]-=s.o[:2];g=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]);ok=np.linalg.norm(g,axis=1)>1e-7;T,TN,TU,K,C,g=T[ok],TN[ok],TU[ok],K[ok],C[ok],g[ok]
        TN/=np.maximum(np.linalg.norm(TN,axis=-1,keepdims=True),1e-9);fl=(g*TN.mean(1)).sum(1)<0;T[fl]=T[fl][:,[0,2,1]];TN[fl]=TN[fl][:,[0,2,1]];TU[fl]=TU[fl][:,[0,2,1]]
        paint=np.full((len(T),3,4),255,'u1');paint[...,:3]=np.clip(C*255,0,255)[:,None,None].astype('u1')
        n=write('L_'+s.name,T,TN,TU,K.astype('i4'),paint);assert n<=150000,(s.name,n);return dict(name='L_'+s.name,origin=[round(float(v),3) for v in s.o],replaces=s.rep,mats=[MAT[k] for k in s.m])
# ---------------------------------------------------------------- shared parts
def window(b,f,u0,u1,z0,z1,a0,a1,c0,c1,wall,glass,dep=.45,frame='FrameDark',bars=((.5,),(.33,)),reveal=None,fr=.07):
    """One wall bay with a real recessed window: wall round the hole, four reveals, framed panes."""
    b.face(f,wall,u0,a0,z0,z1);b.face(f,wall,a1,u1,z0,z1);b.face(f,wall,a0,a1,z0,c0);b.face(f,wall,a0,a1,c1,z1);hole(b,f,a0,a1,c0,c1,glass,dep,frame,bars,reveal or wall,fr)
def hole(b,f,a0,a1,c0,c1,glass,dep,frame='FrameDark',bars=((.5,),()),reveal='Plain',fr=.07):
    b.side(f,reveal,a0,-dep,0,c0,c1,1,.9);b.side(f,reveal,a1,-dep,0,c0,c1,-1,.9);b.flat(f,reveal,a0,a1,-dep,0,c0,1);b.flat(f,reveal,a0,a1,-dep,0,c1,-1,.8);pane(b,f,a0,a1,c0,c1,glass,-dep,frame,bars,fr)
def pane(b,f,a0,a1,c0,c1,glass,w,frame='FrameDark',bars=((.5,),()),fr=.07):
    b.face(f,glass,a0,a1,c0,c1,w,b.r.uniform(.8,1.));h=w+.06
    for x in(a0,a1-fr): b.box(f,frame,x,x+fr,w,h,c0,c1,'btd')
    for y in(c0,c1-fr): b.box(f,frame,a0+fr,a1-fr,w,h,y,y+fr,'blr')
    for t in bars[0]: x=a0+(a1-a0)*t;b.box(f,frame,x-fr/2,x+fr/2,w,h,c0,c1,'btd')
    for t in bars[1]: y=c0+(c1-c0)*t;b.box(f,frame,a0,a1,w,h-.005,y-fr/2,y+fr/2,'blr')
def rail(b,f,u0,u1,w,z,h=1.05,k='RailGlass',cap='Frame',step=0):
    if k=='RailClear':                                   # clear glass vanishes in daylight, so only its shoe, clips and handrail are built
        b.box(f,cap,u0,u1,w-.05,w+.02,z+h,z+h+.05,'');b.box(f,cap,u0,u1,w-.04,w+.01,z,z+.07,'d');n=max(1,round((u1-u0)/1.6))
        for x in np.linspace(u0+.02,u1-.02,n+1): b.box(f,cap,x-.018,x+.018,w-.035,w,z,z+h,'td')
        return
    b.box(f,k,u0,u1,w-.02,w,z,z+h,'btd');b.box(f,cap,u0,u1,w-.045,w+.025,z+h,z+h+.045,'')
    b.face(F(f.xy(u1,w-.02),f.xy(u0,w-.02),f.xy(u0,w+1)),k,0,u1-u0,z,z+h)
    if step:
        for x in np.arange(u0,u1+.01,(u1-u0)/max(1,round((u1-u0)/step))): b.box(f,cap,x-.02,x+.02,w-.05,w+.03,z,z+h,'t')
def ring_rail(b,p,z,h=1.05,**kw):
    for f in walls(p): rail(b,f,0,f.L,0,z,h,**kw)
def slab(b,k,p,z0,z1,top=None,bot=None): b.ext(k,p,z0,z1,top or k,bot or k)
def plant(b,f,u,w,z,n=3,k='Grey'):
    for i in range(n):
        x=u+i*2.6;b.box(f,k,x,x+2.,w-1.5,w,z+.2,z+1.7,'');b.lathe('FrameDark',f.xy(x+1,w-.75),[(.55,z+1.7),(.55,z+1.85),(0,z+1.85)],12)
pick=lambda b,ks,ps:ks[int(b.r.choice(len(ks),p=ps))]
# ---------------------------------------------------------------- Opera Tower
def opera():
    b=B('OperaTower',7);NW,SW,SE,NE=(-414.29,-26.17),(-418.98,-8.59),(-361.98,10.06),(-356.9,-8.44);mid=(-388,-8);S=F(SW,SE,mid);N=F(NW,NE,mid);W=F(NW,SW,mid);E=F(SE,NE,mid)
    C0,FH,Z0=4.,3.15,15.;BW=(S.L-C0)/17;z=lambda r:Z0+FH*r;U=lambda c:0. if c<0 else C0+BW*c;SC=lambda r:0 if r<9 else min(r-8,9) if r<17 else 9;EC=lambda r:8 if r<5 else r+4 if r<10 else 17;ROWS=21;top=z(ROWS)
    gl=lambda:pick(b,['GlassBlue','Glass','Curtain','PaleBlue'],[.72,.17,.05,.06])
    def cell(f,u0,u1,r,ww=2.08,hh=2.1,tall=0):
        m=(u0+u1)/2;z0=z(r)
        if r==0: window(b,f,u0,u1,z0,z(1),m-ww/2,m+ww/2,z0+.15,z0+2.65,'White',gl(),.5,'BlueDark',((.5,),()))
        elif tall: window(b,f,u0,u1,z0,z(r+2),m-.7,m+.7,z0+.55,z(r+1)+2.6,'White',gl(),.5,'BlueDark',((.5,),(.25,.5,.75)))
        else: window(b,f,u0,u1,z0,z(r+1),m-ww/2,m+ww/2,z0+.55,z0+.55+hh,'White',gl(),.5,'BlueDark',((.5,),(.3,)))
    for f,south in((S,1),(N,0)):
        for r in range(ROWS):
            for c in range(SC(r),EC(r) if south else 17):
                if r==19 and c>=10: continue
                cell(f,U(c),U(c+1),r,tall=r==18 and c>=10)
    vb=(W.L-C0)/4
    for r in range(9):
        for c in range(4): cell(W,c*vb,(c+1)*vb,r,1.65,2.1)
    b.box(W,'White',0,4*vb,-.35,0,z(9),z(9)+1.,'');b.flat(W,'Roof',0,W.L,-U(1),0,z(9),1)
    for r in range(ROWS):
        for c in range(5):
            eb=E.L/5
            if c in(0,4):
                b.face(E,'BlueDark',c*eb,(c+1)*eb,z(r),z(r+1),-1.4);b.box(E,'Blue',c*eb,(c+1)*eb,-1.4,.5,z(r)-.3,z(r)+1.05,'b')
            else: cell(E,c*eb,(c+1)*eb,r)
    # The open corner under the first step, with its nine blue balconies.
    cor=[S.xy(-.9,-C0+.1),S.xy(-.9,-.6),S.xy(.2,.9),S.xy(C0-.1,.9),S.xy(C0-.1,-C0+.1)]
    IW=S.ret(C0,-1);IB=F(S.xy(0,-C0),S.xy(C0,-C0),mid)
    for r in range(9):
        for f,L in((IW,C0),(IB,C0)):
            b.face(f,'BlueDark',0,L,z(r),z(r+1),0);pane(b,f,.5,L-.3,z(r)+.1,z(r)+2.5,gl(),.03,'Frame',((.5,),()))
        b.ext('Blue',cor,z(r)-.42,z(r)+.92,None,'Soffit');b.cap('Grey',inset(cor,.12),z(r));b.ext('Blue',inset(cor,.1)[::-1],z(r),z(r)+.92);ring_rail(b,inset(cor,.05)[:4],z(r)+.92,.16)
        for f in walls(cor)[:3]:
            for x in np.arange(1.2,f.L-.3,1.25): b.box(f,'BlueDark',x-.015,x+.015,0,.008,z(r)-.42,z(r)+.92,'btd')
    # Terraces climbing east, one bay a floor, each a blue tray across the whole tower.
    D=W.L
    for r in range(9,18):
        a,e=(U(SC(r-1)) if r>9 else 0.),U(SC(r));nb,out=(-C0-.1,.4) if r==9 else (-D-.7,1.5);t=[S.xy(a-out,nb),S.xy(a-out,.7),S.xy(e+.05,.7),S.xy(e+.05,nb)]
        b.ext('Blue',t,z(r)-.45,z(r)+.95,None,'Soffit');b.cap('Grey',t,z(r)+.05);b.cap('Blue',t,z(r)+.95) if 0 else None;ring_rail(b,inset(t,.06)[:3],z(r)+.95,.2)
        for f in walls(t)[:3]: b.face(F(f.xy(f.L,-.15),f.xy(0,-.15),f.xy(0,5)),'Blue',0,f.L,z(r),z(r)+.95)
        f=S.ret(e,-1);h=z(r+1) if r<17 else top
        for q in range(1 if r<17 else 4):
            y=z(r+q);b.face(f,'BlueDark',0,D,y,y+FH)
            for k in range(6): pane(b,f,.5+k*2.95,.5+k*2.95+2.6,y+.1,y+2.6,gl(),.04,'Blue',((.5,),()))
            if q: b.box(f,'Blue',-.7,D+.7,0,2.6-.5*q,y-.35,y+.9,'b')
        for w in(-5.6,-11.4): b.box(S,'BlueDark',e-1.3,e+.02,w-.15,w+.15,z(r),h if r<17 else z(r+1),'')
    # Blue roof canopy that reaches back over the last terraces, and the blue crown band.
    e=U(9);b.box(S,'Blue',e-2.3,e+.3,-D-.8,.8,top-.1,top+1.75,'');b.box(S,'Soffit',e-2.,e,-D-.5,.5,top-.13,top-.1,'tlrfb');b.box(S,'Blue',e,S.L+.25,-D-.25,.25,top,top+2.2,'d');b.flat(S,'Roof',e,S.L,-D,0,top+2.2,1);b.box(S,'BlueDark',e+6,S.L-9,-D+4,-4,top+2.2,top+4.6,'d');plant(b,S,e+9,-7,top+4.6,5)
    for f,w in((S,.26),(N,.26)):
        for x in np.arange(e+BW,S.L,BW): b.box(f,'BlueDark',x-.02,x+.02,w-.01,w+.005,top,top+2.2,'btd')
    # Dark glass cut below the overhang, stepped white underside and blue balconies on its edge.
    rd=6.;RB_=S.off(0,-rd)
    b.face(RB_,'GlassBlack',U(8)-1,S.L,Z0-.5,z(10))
    for x in np.arange(U(8),S.L,1.45): b.box(RB_,'Louvre',x-.035,x+.035,0,.05,Z0,z(10),'btd')
    for y in np.arange(Z0,z(10),1.575): b.box(RB_,'Louvre',U(8)-1,S.L,0,.045,y-.035,y+.035,'blr')
    for r in range(10):
        f=S.ret(U(EC(r)),1);b.face(f,'White',0,rd,z(r),z(r+1),0,.85);pane(b,f,1.8,5.2,z(r)+.1,z(r)+2.5,gl(),.03,'BlueDark')
        a=U(EC(r));b.box(S,'Blue',a,a+1.45,-3.4,.35,z(r)-.4,z(r)+.95,'l')
        if r>=5: b.flat(S,'Soffit',U(EC(r-1)),a,-rd,0,z(r),-1)
    b.flat(S,'Soffit',U(13),S.L,-rd,0,z(10),-1)
    # Lower wing beside Allenby: terraces step down to the south.
    w0,w1,w2,w3=(-378.893,5.11),(-387.2275,30.8536),(-369.6614,37.0334),(-361.4667,10.3126);wm=(-374,21);VW=F(w0,w1,wm);VE=F(w3,w2,wm);X=18.6;bw=VW.L/10;WC=lambda r:3+(7-r)
    for r in range(8):
        for c in range(WC(r)):
            cell(VW,c*bw,(c+1)*bw,r,1.55)
            if c*bw<VE.L-bw: cell(VE,c*bw,(c+1)*bw,r,1.55)
        e=WC(r)*bw;f=VW.ret(e,1)
        b.face(f,'BlueDark',0,X-.1,z(r),z(r+1))
        for k in range(6): pane(b,f,.4+k*3.,.4+k*3.+2.6,z(r)+.1,z(r)+2.6,gl(),.04,'Blue')
        g=WC(r)*bw;t=[VW.xy(g-.05,.6),VW.xy(g+bw+(.9 if r else -1.6),.6),VW.xy(g+bw+(.9 if r else -1.6),-X-.4),VW.xy(g-.05,-X-.4)]
        if r:
            b.ext('Blue',t,z(r)-.45,z(r)+.95,None,'Soffit');b.cap('Grey',t,z(r)+.05);ring_rail(b,inset(t,.06)[:3],z(r)+.95,.2)
            for f in walls(t)[:3]: b.face(F(f.xy(f.L,-.15),f.xy(0,-.15),f.xy(0,5)),'Blue',0,f.L,z(r),z(r)+.95)
    e=3*bw;b.box(VW,'Blue',-.2,e+2.4,-X-.4,.5,z(8),z(8)+1.1,'');b.flat(VW,'Roof',0,e,-X,0,z(8)+1.12,1);plant(b,VW,2,-6,z(8)+1.1,2);b.face(VW.ret(0,-1),'White',0,X,Z0,z(8))
    # Podium: an arcade of pointed openings, then two set-back floors behind glass balcony rails.
    P=[(-422.58,-28.62),(-432.91,5.14),(-418.1,33.03),(-373.26,46.78),(-356.9,-8.44)];L1,L2,L3=5.7,10.3,Z0
    def arcade(f,L,n,zs,za,zt,pw=.75,dep=.7,fold=2.4,back=3.4,sh=True):
        bay=L/n
        for i in range(n):
            u0,u1=i*bay,(i+1)*bay;m=(u0+u1)/2;a,c=u0+pw/2,u1-pw/2
            for x0,x1 in((u0,a),(c,u1)): b.face(f,'White',x0,x1,0,zt)
            b.side(f,'White',a,-dep,0,-1.5,zs,1,.9);b.side(f,'White',c,-dep,0,-1.5,zs,-1,.9)
            for x,sg in((a,1),(c,-1)): 
                b.poly(f,'White',[(x,zs),(m,za),(m,zt),(x,zt)]);p,q=f.xy(x),f.xy(m);pi,qi=f.xy(x,-fold),f.xy(m,-fold);d=np.array([*(q-p),za-zs]);nn=np.cross(d,(*f.n,0));nn=nn if nn[2]<0 else -nn;b.quad('White',((*p,zs),(*q,za),(*qi,za),(*pi,zs)),tuple(nn/np.linalg.norm(nn)),((0,0),(1.5,0),(1.5,fold),(0,fold)),.82)
                b.poly(f,'White',[(x,zs),(m,za),(m,zt),(x,zt)],-fold,.8)
            g=f.off(0,-back);b.face(g,'Room',u0,u1,0,zt)
            if sh:
                k=pick(b,['Glass','GlassTeal','Lit'],[.6,.25,.15]);pane(b,g,u0+.1,u1-.1,.1,2.7,k,.03,'FrameDark',((.33,.66),()));b.face(g,'FrameDark',u0,u1,2.7,3.3,.05)
        b.flat(f,'Grey',0,L,-back,0,.03,1);b.flat(f,'Soffit',0,L,-back,-fold,zs+.1,-1)
        for i in range(n+1): x=min(max(i*bay,pw/2),L-pw/2);b.box(f,'White',x-pw/2,x+pw/2,-dep,0,-1.5,zs,'ftdlr',.9);b.face(F(f.xy(x+pw/2,-dep),f.xy(x-pw/2,-dep),f.xy(x,1)),'White',0,pw,-1.5,zs,0,.8);b.face(f,'White',x-pw/2,x+pw/2,-1.5,0)
    for f,n in zip(walls(P),(13,11,17,22,24)): arcade(f,f.L,n,3.15,4.15,L1)
    P1,P2=inset(P,2.5),inset(P,3.7);b.cap('Grey',P,L1+.02);ring_rail(b,inset(P,.12)[:4] if 0 else inset(P,.12),L1,1.15,k='RailClear')
    for p,za,zb in((P1,L1,L2),(P2,L2,L3)):
        for f in walls(p):
            n=max(1,round(f.L/3.3));bay=f.L/n
            for i in range(n): m=(i+.5)*bay;window(b,f,i*bay,(i+1)*bay,za,zb,m-1.15,m+1.15,za+.12,za+3.2,'White',pick(b,['GlassBlue','Curtain','PaleBlue'],[.8,.08,.12]),.4,'BlueDark',((.5,),(.72,)))
    b.cap('Grey',P1,L2+.02);ring_rail(b,inset(P1,.1),L2,1.15,k='RailClear')
    for f in walls(P1)[:3]:
        for x in np.arange(3.3,f.L-1,6.6): b.box(f,'RailGlass',x-.03,x+.03,.1,2.3,L1,L1+1.9,'')
    b.cap('Grey',P2,L3+.02);ring_rail(b,inset(P2,.1),L3,1.15,k='RailClear')
    # Entrance portico with three tall pointed arches, the name, the pool edge and two green figures.
    a,c=(-432.01,15.26),(-425.99,26.58);q=F(a,c,(-420,18));T=9.7;arcade(q,q.L,3,6.0,7.4,T,.85,.85,3.6,6.5,False);g=q.off(0,-6.4)
    for i in range(6): pane(b,g,.3+i*2.05,.3+i*2.05+1.9,.1,5.8,'Glass' if i%5 else 'GlassTeal',0,'FrameDark',((.5,),(.45,.8)))
    for u,sg in((0,-1),(q.L,1)): r=q.ret(u,sg);b.face(r,'White',0,6.6,-1.5 if 0 else 6.,T);b.face(r,'White',0,.85,-1.5,6.);b.face(r,'White',4.6,6.6,-1.5,6.)
    b.flat(q,'Plain',0,q.L,-6.6,0,T,1);b.box(q,'White',0,q.L,-.4,0,T,T+.35,'d');b.box(q,'Pool',1.4,q.L-1.4,-3.4,-.45,T+.02,T+.95,'d');rail(b,q,0,q.L,-.1,T+.35,.95,k='RailClear')
    b.text('Sign',q,'OPERA HERBERT SAMUEL',q.L/2+.65,8.72,.52,.02,.08,'Arial.ttf');b.text('Sign',q,'Tel Aviv',q.L/2+.65,8.05,.4,.02,.08,'Arial.ttf')
    for u in(.75,q.L-.75):
        o=np.array([*q.xy(u,-.75),T]);b.rod('Plain',o,o+(0,0,2.0),.42,.36,20);b.rod('Plain',o+(0,0,2.0),o+(0,0,2.15),.5,.5,20);h=o+(0,0,2.15);t=np.array([*q.t,0])*(1 if u<5 else -1)
        J=[(h+t*-.55+(0,0,.25),h+t*.35+(0,0,.3),.3,.26),(h+t*.35+(0,0,.3),h+t*.1+(0,0,1.15),.27,.33),(h+t*.1+(0,0,1.15),h+t*-.25+(0,0,2.0),.3,.2),(h+t*-.25+(0,0,2.0),h+t*.15+(0,0,2.75),.17,.09),(h+t*-.2+(0,0,1.9),h+t*-.6+(0,0,2.65),.15,.08),(h+t*.2+(0,0,1.),h+t*.75+(0,0,.55),.13,.1),(h+t*.55+(0,0,.75),h+t*.75+(0,0,1.0),.19,.16)]
        for x,y,r0,r1 in J: b.rod('Bronze',x,y,r0,r1,12)
    return b.save()
# ---------------------------------------------------------------- Kempinski
def kempinski():
    b=B('Kempinski',11);P=[(-384.53,-48.05),(-359.67,-40.18),(-351.72,-65.24),(-376.8,-73.13)];FH=3.3;NF=35;base=2.;H=base+FH*NF;NOT=range(19,23);LOG=range(32,35);fs=walls(P)
    def skin(f,z0,L,w,s_):
        """One storey of pale curtain wall: a white floor band, staggered white posts and teal or clear panes."""
        b.box(f,'Frame',0,L,w-.12,w,z0,z0+.42,'blr');b.box(f,'Frame',0,L,w-.12,w,z0+1.02,z0+1.1,'blr');n=6;bay=L/n;zb,zt=z0+.42,z0+FH
        for i in range(n):
            u=i*bay;x=[0,.34,.52,.86,1.] if (i+s_)%2 else [0,.14,.48,.66,1.]
            for j in range(4):
                k=pick(b,['GlassPale','GlassTeal','CurtainTeal','Curtain','Glass'],[.38,.22,.18,.10,.12]);b.face(f,k,u+x[j]*bay,u+x[j+1]*bay,zb,zt,w-.13,b.r.uniform(.85,1.))
                t=.16 if j==0 else .055;q=u+x[j]*bay;b.box(f,'Plain' if j==0 else 'Frame',q-t,q+t,w-.13,w+(.06 if j==0 else 0),zb,zt,'btd')
            if b.r.random()<.35: q=u+x[1+(i+s_)%2]*bay;b.face(f,'Plain',q,q+.5,zb,zt,w-.03)
        b.box(f,'Plain',L-.18,L,w-.13,w+.06,z0,zt,'btd')
    for k,f in enumerate(fs):
        sea=k==3
        for r in range(NF):
            z0=base+r*FH
            if r in LOG and sea: continue
            skin(f,z0,f.L,-1.5 if r in NOT and k in(0,3) else 0.,r)
        if k in(0,3):
            a,e=base+NOT[0]*FH,base+(NOT[-1]+1)*FH;b.flat(f,'Plain',0,f.L,-1.5,0,a,1);b.flat(f,'Soffit',0,f.L,-1.5,0,e,-1)
            for x in np.linspace(.35,f.L-.35,7): b.box(f,'Plain',x-.35,x+.35,-1.4,.02,a,e,'btd')
    W=fs[3]
    a=base+NOT[0]*FH;b.box(W,'Plain',-.3,W.L+.3,-1.5,2.4,a-.55,a,'b');rail(b,W,-.2,W.L+.2,2.3,a,1.1,step=2.)
    for u in(-.2,W.L+.2): b.box(W,'RailGlass',u-.02,u+.02,0,2.3,a,a+1.1,'')
    for x in np.arange(.3,W.L,.85): b.box(W,'Plain',x-.05,x+.05,-1.3,2.2,a+2.65,a+2.85,'')
    b.box(W,'Plain',0,W.L,2.,2.12,a+2.45,a+2.65,'')
    for x in np.linspace(.3,W.L-.3,7): b.box(W,'Plain',x-.05,x+.05,2.,2.12,a,a+2.5,'')
    # Open loggia facing the sea at the top.
    a=base+LOG[0]*FH;b.face(W,'GlassPale',0,W.L,a,H,-6.);b.flat(W,'Wood',0,W.L,-6,0,a+.02,1);b.flat(W,'Soffit',0,W.L,-6,0,H-1.4,-1);b.box(W,'Plain',0,W.L,-.5,.05,H-1.4,H+1.1,'');b.face(W.ret(0,1),'Soffit',0,6,a,H);b.face(W.ret(W.L,-1),'Soffit',0,6,a,H);rail(b,W,0,W.L,-.1,a,1.2,step=2.5)
    for x in np.linspace(.35,W.L-.35,6): b.box(W,'Plain',x-.32,x+.32,-.65,0,a,H-1.4,'')
    for x in np.linspace(0,W.L,17): b.box(W,'Frame',x-.03,x+.03,-6.,-5.93,a,H-1.4,'btd')
    for f in fs[:3]:
        b.box(f,'Frame',0,f.L,-.4,.04,H,H+1.1,'')
    b.cap('Roof',P,H+.2);S=fs[0];b.box(S,'Plain',7,20,-20,-8,H,H+3.4,'d');b.box(S,'Frame',7,20,-7.99,-7.95,H+.4,H+3.,'b');plant(b,S,8,-10,H+3.4,4)
    x=np.array([*S.xy(22,-5),H]);b.rod('Plain',x,x+(0,0,4.2),.5,.4,14);v=np.array([*S.t,0]);b.rod('Plain',x+(0,0,4.2)-v*2.5,x+(0,0,4.6)+v*4.5,.42,.25,12);b.box(S,'Plain',18.4,20.6,-5.8,-4.2,H+3.7,H+5.2,'')
    b.box(S,'Plain',8.6,S.L-.15,-.1,.09,H-5.6,H+.05,'b');b.text('Sign',S,'Kempinski',(8.6+S.L)/2,H-3.9,2.7,.1,.2,'Georgia Italic.ttf',slant=.12);b.text('Sign',W,'Kempinski',5.4 if W.o[1]<-60 else W.L-5.4,H+1.35,1.9,.05,.18,'Georgia Italic.ttf',slant=.12)
    # Street base: columns and lobby glass under the tower, and the low pavilion on the promenade.
    b.ext('Frame',inset(P,-.02),-1.5,.35);b.ext('GlassTeal',inset(P,.0),.35,base)
    Q=[(-417.32,-53.49),(-388.9,-44.24),(-384.6,-48.1),(-377.2,-72.2),(-379.43,-72.73),(-377.67,-78.09),(-406.68,-87.92)]
    for f in walls(Q):
        n=max(1,round(f.L/4.2));bay=f.L/n
        b.face(f,'White',0,f.L,-1.5,.3)
        if f.L<8: b.face(f,'White',0,f.L,0,7.1);continue
        for i in range(n):
            m=(i+.5)*bay;window(b,f,i*bay,(i+1)*bay,.3,5.3,m-1.75,m+1.75,.32,4.6,'White',pick(b,['Glass','GlassTeal','Curtain'],[.6,.3,.1]),.6,'Frame',((.33,.66),(.72,)))
        b.face(f,'White',0,f.L,6.1,7.1)
    b.ext('White',inset(Q,-.5),5.3,6.1,'White','White');b.cap('Roof',Q,6.6);b.cap('Plain',Q,7.1) if 0 else None
    for f in walls(inset(Q,.35)): rail(b,f,0,f.L,0,6.6,1.5)
    return b.save()
# ---------------------------------------------------------------- slatted tower
def slatted():
    b=B('SlattedTower',5);MP=[(-394.97,-108.12),(-370.06,-100.22),(-363.08,-122.23),(-388.02,-130.17)];sea=np.array([-.9532,-.3023]);west=lambda m:[tuple(np.array(MP[0])+sea*m),MP[1],MP[2],tuple(np.array(MP[3])+sea*m)]
    P=west(9.5)                                          # three photos put the sea edge 8 to 10 m past the map outline; the legs stop 3 m short of it, clear of the street
    O=inset(P,-1.7);G=inset(P,.9);Z0=13.4;FH=3.4;n1=17;z1=Z0+n1*FH;D=6.6;z2=z1+2*D;S=walls(P)[0];W=walls(P)[3];T=.5
    lv=[Z0+i*FH for i in range(n1+1)]+[z1+D,z2]
    def glaze(p,z0,z1_,tall=False):
        for f in walls(p):
            n=max(2,round(f.L/1.55));bay=f.L/n
            for i in range(n):
                k=pick(b,['Glass','GlassPale','Curtain','Blind','GlassTeal'],[.36,.24,.17,.13,.10]);b.face(f,k,i*bay,(i+1)*bay,z0,z1_,-.02 if k!='Blind' else 0,b.r.uniform(.8,1));b.box(f,'Frame',i*bay-.035,i*bay+.035,-.02,.06,z0,z1_,'btd')
            b.box(f,'Frame',0,f.L,-.02,.05,z0+2.45,z0+2.53,'blr')
    for i,z in enumerate(lv):
        o=O if i%3 else inset(P,-1.95);b.ext('Plain',o,z-T,z,'Grey','Soffit')
        if i<len(lv)-1:
            h=lv[i+1]-z;g=G if i<n1 else [S.xy(12.5,-.9),G[1],G[2],S.xy(12.5,-W.L+.9)]
            glaze(g,z,z+h-T);ring_rail(b,inset(o,.1),z,1.05,k='RailClear')
            for f in walls(P):
                for u in np.arange(6.5,f.L-3,b.r.uniform(6,8)): b.box(f,'Blind' if b.r.random()<.5 else 'RailGlass',u-.03,u+.03,-.8,1.4,z,z+min(h,FH)-T,'td')
            if i>=n1:
                f=S;b.box(f,'Plain',18.,f.L+1.7,-.9,1.7,z+D/2-.45,z+D/2,'b');rail(b,f,18.1,f.L+1.6,1.6,z+D/2,k='RailClear')
                for x in(1.0,6.4,11.8,17.2,22.): b.rod('Plain',(*W.xy(min(x,W.L-.6),-.6),z),(*W.xy(min(x,W.L-.6),-.6),z+h-T),.36,.36,16)
                b.rod('Plain',(*S.xy(1.,-.9),z),(*S.xy(1.,-.9),z+h-T),.36,.36,16)
    # Penthouse block in white and glass panels, and the white frame that carries on west of it.
    H=z2+20.4;f0=[S.xy(13.,-.6),S.xy(S.L,-.6),S.xy(S.L,-W.L+.6),S.xy(13.,-W.L+.6)]
    for r in range(6):
        z=z2+3.4*r;p=f0 if r<5 else [S.xy(22.,-.6),f0[1],f0[2],S.xy(22.,-W.L+.6)]
        for j,f in enumerate(walls(p)):
            n=max(2,round(f.L/1.3));bay=f.L/n
            for i in range(n):
                k='Louvre' if j==2 else pick(b,['Glass','GlassPale','Plain','Blind','CurtainTeal'],[.42,.24,.17,.12,.05] if r else [.3,.1,.42,.18,0]);b.face(f,k,i*bay,(i+1)*bay,z+.3,z+3.4,-.05 if 'lass' in k else 0,b.r.uniform(.85,1));b.box(f,'Frame',i*bay-.04,i*bay+.04,-.05,.08,z,z+3.4,'btd')
            b.box(f,'Plain',0,f.L,-.05,.1,z,z+.3,'b');b.box(f,'Frame',0,f.L,-.05,.05,z+1.35,z+1.43,'blr')
        b.cap('Roof',p,z+3.4)
    b.cap('Wood',f0,z2+17.05);t=.62;ww=S.L;yy=W.L
    X=[5.,13.,18.,22.]
    for w in(-.6,-yy+.6):
        for x in X[:1]: b.box(S,'Plain',x-t/2,x+t/2,w-t/2,w+t/2,z2,H,'')
        for x in X[1:]: b.box(S,'Plain',x-t/2,x+t/2,w-t/2,w+t/2,z2+17,H,'')
        b.box(S,'Plain',X[0],X[-1]+.3,w-t/2,w+t/2,H-t,H+.02,'')
        for h in(3.4,6.8,10.2,13.6,17.): b.box(S,'Plain',X[0],X[1],w-.2,w+.2,z2+h-.4,z2+h,'')
    for x in(X[0],X[1]): b.box(S,'Plain',x-t/2,x+t/2,-yy+.6,-.6,H-t,H+.02,'')
    for w in(-yy/3,-yy*2/3): b.box(S,'Plain',X[0],X[1],w-.2,w+.2,H-.5,H,'');b.box(S,'Plain',X[0]-t/2,X[0]+t/2,w-.3,w+.3,z2,H,'')
    b.box(S,'Plain',X[0]-.25,X[0]+.25,-yy+.6,-.6,z2+9.8,z2+10.2,'');plant(b,S,24,-9,H,3)
    # Tall round legs over an open lobby, and the round drum on the street side.
    for f in walls(inset(west(6.5),.6)):
        for u in np.linspace(.3,f.L-.3,1+round(f.L/4.6))[:-1]: b.rod('Plain',(*f.xy(u,0),-1.5),(*f.xy(u,0),Z0-T),.5,.5,20,False)
    core=inset(MP,4.);b.ext('Limestone',inset(MP,6.),0,Z0-T);
    for f in walls(core):
        n=round(f.L/2.3);bay=f.L/n
        for i in range(n): pane(b,f,i*bay,(i+1)*bay,.1,6.4,pick(b,['Glass','GlassTeal','Lit'],[.6,.25,.15]),0,'Frame',((),(.45,)))
        b.box(f,'Plain',-.6,f.L+.6,-3,.7,6.4,6.9,'')
    b.cap('Plain',inset(core,-.7),6.9);b.ext('Grey',inset(west(6.5),-.35),-1.5,.05,'Grey')
    c=(-357.3,-109.36);b.lathe('Plain',c,[(4.25,-1.5),(4.25,.4)],40);b.lathe('GlassPale',c,[(4.1,.4),(4.1,6.6)],40);b.lathe('Plain',c,[(4.45,6.4),(4.45,7.4),(0,7.4)],40)
    for a in np.linspace(0,2*np.pi,20,endpoint=False): x=(c[0]+4.14*math.cos(a),c[1]+4.14*math.sin(a));b.rod('Frame',(*x,.4),(*x,6.5),.07,.07,6,False)
    return b.save()
# ---------------------------------------------------------------- Royal Beach
def royal():
    b=B('RoyalBeach',3);A,C=(-554.72,381.94),(-560.6,400.75);BK=[(-512.08,424.36),(-501.5,391.77)];P=[A,C,*BK];mid=(-530,400);f=F(A,C,mid);m=f.L/2;PT=13.5;FH=3.2;Z1=24.6;NF=14;top=Z1+NF*FH
    g=lambda:pick(b,['GlassTeal','CurtainTeal','Glass'],[.45,.42,.13])
    # Glass drum: dark ribbed foot, stone ring, then bands of teal panes.
    R=4.;c=f.xy(m,.1);ang=math.atan2(f.n[1],f.n[0]);n=24;a0,a1=ang-math.pi*.52,ang+math.pi*.52
    b.lathe('GlassBlack',c,[(R-.35,PT),(R-.35,Z1-2.2)],n*2,a0,a1);b.lathe('Pink',c,[(R-.4,Z1-2.3),(R+.1,Z1-2.2),(R+.35,Z1-1.5),(R+.35,Z1-.35),(R+.05,Z1-.3),(R-.1,Z1-.3)],n*2,a0,a1,False)
    for z in np.arange(PT+.5,Z1-2.4,.95): b.lathe('Steel',c,[(R-.36,z),(R-.28,z+.03),(R-.36,z+.06)],n,a0,a1)
    A_=np.linspace(a0,a1,9);nt=5
    for i in range(NF+1):
        z=Z1-.3+i*FH
        if i==NF: break
        b.lathe('BlueDark',c,[(R,z),(R,z+.85)],n,a0,a1)
        for j in range(8): b.lathe(g(),c,[(R,z+.85),(R,z+FH)],3,A_[j],A_[j+1])
        for h in(0,.85): b.lathe('Frame',c,[(R,z+h-.03),(R+.05,z+h-.03),(R+.05,z+h+.03),(R,z+h+.03)],n,a0,a1,False)
    zt=Z1-.3+NF*FH
    for a in A_: p=np.array([c[0]+(R+.02)*math.cos(a),c[1]+(R+.02)*math.sin(a)]);b.rod('Frame',(*p,Z1-.3),(*p,zt),.045,.045,6,False)
    b.lathe('Pink',c,[(R,zt),(R+.55,zt+.1),(R+.55,zt+.5),(0,zt+.5)],n*2,a0,a1,False)
    for a in A_[1::2]: p=c+np.array([math.cos(a),math.sin(a)])*(R+.4);b.rod('Frame',(*p,zt+.5),(*p,zt+1.2),.05,.05,6)
    b.face(f,'Pink',m-5.6,m+5.6,PT,top,-.6)
    # Either side: slot balconies, a full height stone pier, then two bays of staggered trays.
    for sg in(-1,1):
        q=lambda x0,x1:(m+sg*x0,m+sg*x1) if sg>0 else (m-x1,m-x0)
        u0,u1=q(5.45,6.55);b.box(f,'Pink',u0,u1,-3.5,.75,0,top+.2,'d')
        a,e=q(4.0,5.45)
        for i in range(NF):
            z=Z1+i*FH;b.box(f,'Pink',a,e,-.6,.75,z-.75,z+.1,'b');b.face(f,g(),a,e,z+.1,z+FH-.75,-.5);b.box(f,'Frame',(a+e)/2-.03,(a+e)/2+.03,-.5,-.45,z+.1,z+FH-.75,'btd')
        for x0,x1,w,ph,zt_ in((6.55,9.0,-.6,0,top),(9.0,11.0,-3.4,1,top-2*FH)):
            a,e=q(x0,x1);b.face(f,'Pink',a,e,Z1-4,zt_,w-1.9);k=0;z=Z1-1.6
            while z<zt_-1:
                i=round((z-Z1+1.6)/FH);up=min(z+FH,zt_);pane(b,f,a+.15,e-.15,z+.1,up-.05,g(),w-1.8,'Frame',((.5,),(.36,)))
                big=(i+ph)%2==0;d=1.55 if big else .55;h=.95 if i else 2.
                b.box(f,'Pink',a-(.0 if sg>0 else .35),e+(.35 if sg>0 else 0.),w-1.9,w+d,z-h+.1,z+.1,'b')
                if big: rail(b,f,a+.05,e-.05,w+d-.1,z+.1,1.05)
                else:
                    x=(a+.55*(e-a)) if sg>0 else a;b.box(f,'Pink',x,x+.45*(e-a),w,w+1.1,z-1.5,z-.85,'b')
                z+=FH
            u=e if sg>0 else a;b.side(f,'Pink',u,w-2.2,w-.9,Z1-4,zt_,sg);b.box(f,'Pink',a-.2,e+.2,-9,w-.5,zt_,zt_+.55,'b');rail(b,f,a,e,w-.6,zt_+.55,1.2)
    # Portal frame over the drum, roof terrace and the leaning steel crown.
    T2=top+5.8
    for x0,x1 in((m-6.6,m-4.9),(m+4.9,m+6.6)):
        b.box(f,'Pink',x0-(.0),x1,-3.5,1.5,top-1.6,T2-.0,'')
        pane(b,f,x0+.25,x1-.25,top,T2-.9,'GlassTeal',1.5,'Frame',((.5,),(.33,.66)))
    b.box(f,'Pink',m-6.8,m+6.8,-3.6,1.7,T2-.8,T2,'');b.box(f,'Pink',m-4.95,m+4.95,-3,.5,top-1.2,T2-.8,'bt');b.flat(f,'Soffit',m-5,m+5,-2.6,1.6,T2-.8,-1);b.box(f,'Pink',m-9,m+9,-22,-3.4,top,T2-1,'d');b.flat(f,'Roof',m-9,m+9,-22,-3.4,T2-1,1);rail(b,f,m-6.7,m+6.7,1.5,T2,1.1)
    V=lambda u,w,z:np.array([*f.xy(u,w),z]);k0,k1=m-6.2,m+7.4;zc=T2+3.4;c0,c1,c2=V(k0,3.2,zc),V(k1,3.2,zc),V(k1+1.,-26,zc);c3=V(k0-1,-26,zc)
    for x,y in((c0,c1),(c1,c2),(c0,c3)): b.rod('Plain',x,y,.2,.2,12)
    for t in np.linspace(0,1,6): b.rod('Plain',c0+(c1-c0)*t,V(m-5.5+11*t,.8,T2),.13,.13,8)
    for t in np.linspace(.1,1,7):
        b.rod('Plain',c1+(c2-c1)*t,V(m+6.,.5-22*t,T2-.8),.13,.13,8);b.rod('Plain',c0+(c3-c0)*t,V(m-6.,.5-22*t,T2-.8),.13,.13,8)
    # Long sides: continuous stone balconies with round columns, square stone grid towards the back.
    for a,e in((A,BK[1]),(C,BK[0])):
        h=F(a,e,mid);s0,s1=6.,h.L;gd=s1-15
        for i in range(NF):
            z=Z1-1.6+i*FH;up=z+FH;b.box(h,'Pink',s0-1.4,gd,-2.,.35,z-.75,z+.1,'b');rail(b,h,s0-1.3,gd,.25,z+.1,1.05);n=round((gd-s0)/3.6);bay=(gd-s0)/n
            for j in range(n):
                pane(b,h,s0+j*bay+.12,s0+(j+1)*bay-.12,z+.1,up-.75,g(),-2.,'Frame',((.5,),()));b.rod('Limestone',(*h.xy(s0+j*bay,-.6),z),(*h.xy(s0+j*bay,-.6),up-.7),.2,.2,10,False)
            b.face(h,'Pink',s0,gd,z,up,-2.05)
            for j in range(4):
                x=gd+j*15/4;window(b,h,x,x+3.75,z,up,x+.55,x+3.2,z+.75,up-.25,'Pink',g(),.5,'Frame',((.5,),()))
        b.box(h,'Pink',s0-1.4,s1,-4,.4,Z1-1.6+NF*FH-.1,Z1-1.6+NF*FH+.9,'b');b.face(h,'Pink',0,s0,Z1-4,top,-3.5);b.box(h,'Pink',s0-.3,s1,-2.2,0,PT,Z1-2.3,'')
        for x in np.arange(s0+2,s1-3,3.6): pane(b,h,x,x+2.6,PT+.6,Z1-3.2,g(),.0,'Frame',((.5,),(.5,)))
    e=F(BK[1],BK[0],mid)
    n=9;bay=e.L/n
    for i in range(NF):
        for j in range(n): window(b,e,j*bay,(j+1)*bay,Z1-1.6+i*FH,Z1-1.6+(i+1)*FH,j*bay+.8,(j+1)*bay-.8,Z1-.8+i*FH,Z1+1.1+i*FH,'Pink',g(),.35,'Frame')
    b.face(e,'Pink',0,e.L,0,Z1-1.6);b.cap('Roof',inset(P,3.4),top-.8);b.box(f,'Limestone',m-5,m+5,-36,-26,top-.8,T2,'d');plant(b,f,m-4,-28,T2,3);b.cap('Soffit',inset(P,.5),Z1-2.4,-1)
    # Podium: square stone frame, three storeys, with a deep two-storey porch in the middle.
    D=[(-560.66,369.21),(-572.51,405.81),(-564.74,408.23),(-565.73,411.09),(-517.89,426.63),(-501.5,391.77),(-504.08,384.6),(-551.77,368.53),(-552.86,371.79)];d=walls(D);q=d[0];n=9;bay=q.L/n;pw=.95
    b.cap('Grey',D,PT)
    for i in range(n+1): x=min(max(i*bay,pw/2),q.L-pw/2);lo=8.4 if 3<i<6 else -1.5;b.box(q,'Pink',x-pw/2,x+pw/2,-1.2,0,lo,PT-.9,'dt')
    b.box(q,'Pink',0,q.L,-1.2,.05,PT-.9,PT+.15,'')
    for za,zb,skip in((9.3,PT-.9,()),(5.2,8.4,(3,4,5))):
        for i in range(n):
            if i in skip: continue
            b.box(q,'Pink',i*bay+pw/2,(i+1)*bay-pw/2,-1.2,-.05,za-.9 if za>6 else za-.8,za,'b');pane(b,q,i*bay+pw/2,(i+1)*bay-pw/2,za,zb,pick(b,['CurtainTeal','GlassPale','GlassTeal'],[.5,.3,.2]),-.7,'Frame',((.18,.82),()))
    for i in range(n):
        dp=-3.2 if i not in(3,4,5) else -6.5;h=4.4 if i not in(3,4,5) else 8.4;b.flat(q,'Soffit',i*bay,(i+1)*bay,dp,-1.2,h,-1);b.flat(q,'Grey',i*bay,(i+1)*bay,dp,-.1,.05,1);b.face(q,'Grey',i*bay,(i+1)*bay,-1.5,.05,-.1)
        if i!=4: pane(b,q,i*bay+.1,(i+1)*bay-.1,.05,h,'GlassTeal' if i%2 else 'Glass',dp,'FrameDark',((.33,.66),(.62,) if i not in(3,5) else(.3,.55,.8)))
    b.box(q,'Limestone',4*bay-.6,5*bay+.6,-6.6,-5.9,0,8.4,'btd')
    for x in(3*bay,6*bay): b.box(q,'Pink',x-1.,x+1.,-6.5,-1.2,0,8.4,'btd')
    for x in(3.75*bay,5.25*bay): b.box(q,'Pink',x-.55,x+.55,-3.2,-2.1,0,8.4,'td')
    b.text('Sign',q,'ROYAL BEACH',4.5*bay,6.6,.55,-5.85,.08,'Arial.ttf');b.text('Sign',q,'Tel Aviv',4.5*bay,6.05,.32,-5.85,.06,'Arial.ttf');rail(b,q,.1,q.L-.1,-.3,PT+.15,1.2,step=2.1)
    for h in d[1:]:
        k=max(1,round(h.L/4.2));bb=h.L/k;b.face(h,'Pink',0,h.L,-1.5,.6)
        for i in range(k):
            for za,zb in((.6,4.6),(4.6,9.),(9.,PT)):
                if h.L<5: b.face(h,'Pink',0,h.L,za,zb)
                else: window(b,h,i*bb,(i+1)*bb,za,zb,i*bb+.55,(i+1)*bb-.55,za+.35,zb-.75,'Pink',g(),.6,'Frame',((.18,.82),()))
        rail(b,h,.1,h.L-.1,-.3,PT,1.2)
    return b.save()
# ---------------------------------------------------------------- white grid tower
def grid():
    b=B('WhiteGrid',9);NE,NW,SW,SE=(-585.7,560.88),(-614.27,550.86),(-620.28,568.46),(-591.54,577.96);P=[NE,NW,SW,SE];mid=(-603,564);Z0=7.4;FH=3.55;NF=19;H=Z0+NF*FH
    S=F(SW,SE,mid);N=F(NW,NE,mid);W=F(NW,SW,mid);E=F(NE,SE,mid);cuts=[0,.86,9.3,10.1,16.9,17.7,23.9,24.7,30.3]
    for f in(S,N):
        k=f.L/cuts[-1]
        for i in range(0,8,2): b.box(f,'WhiteStone',cuts[i]*k,cuts[i+1]*k,-.7,.18,Z0-.1,H+1.,'d')
        b.box(f,'WhiteStone',f.L-.45,f.L,-.7,.18,Z0,H+1.,'d')
        for r in range(NF+1): b.box(f,'WhiteStone',0,f.L,-.7,.1,Z0+r*FH-.28,Z0+r*FH+.27,'b')
        for r in range(NF):
            z0,z1=Z0+r*FH+.27,Z0+(r+1)*FH-.28
            for i in range(4):
                a,e=cuts[2*i+1]*k,cuts[2*i+2]*k if i<3 else f.L-.45
                if i==0:   # sea bay: tall glass behind a short solid balcony front
                    cut=a+.6*(e-a);b.face(f,'GlassPale',a,e,z0,z1,-.62)
                    for j in range(7): x=a+j*(e-a)/7;b.face(f,pick(b,['Glass','GlassPale','Curtain','GlassTeal'],[.4,.42,.14,.04]),x,x+(e-a)/7,z0,z1,-.6);b.box(f,'FrameDark',x-.035,x+.035,-.6,-.52,z0,z1,'btd')
                    b.box(f,'FrameDark',a,e,-.6,-.53,z0+.95,z0+1.02,'blr');b.box(f,'WhiteStone',a,cut,-.5,.45,z0-.5,z0-.1,'b');b.box(f,'WhiteStone',cut-.02,cut+.4,-.5,.2,z0-.2,z0+.35,'b')
                    for h in np.arange(z1-.55,z1-.02,.18): b.box(f,'Louvre',a,e,-.3,.05,h,h+.05,'blr')
                else:
                    b.face(f,'FrameDark',a,e,z0,z1,-.55);n=3 if i<3 else 2;w=(e-a);t=b.r.random();ow=w*b.r.choice([.28,.5,.72]);x0=a+t*(w-ow);x1=x0+ow
                    pane(b,f,x0,x1,z0,z1-.1,pick(b,['Glass','GlassPale','Curtain'],[.5,.3,.2]),-.45,'Frame',((.33,.66) if ow>2.5 else (.5,),(.3,)))
                    for h in np.arange(z0+.08,z1-.05,.27):
                        for p,q in((a,x0),(x1,e)):
                            if q-p>.05: b.box(f,'Louvre',p,q,-.34,-.12,h,h+.07,'blrt')
                            
    for r in range(NF+1):
        z=Z0+r*FH;w=2.1 if r<NF else 1.;b.box(W,'WhiteStone',-.2,W.L+.2,-.3,w,z-.36,z+.1,'bd');b.flat(W,'Soffit',-.2,W.L+.2,-.3,w,z-.36,-1)
        if r==NF: break
        rail(b,W,-.1,W.L+.1,w-.1,z+.1,1.05,k='RailClear')
        for u in(-.1,W.L+.1): b.box(W,'RailGlass',u-.02,u+.02,0,w-.1,z+.1,z+1.15,'')
        for i in range(8): x=i*W.L/8;pane(b,W,x+.05,x+W.L/8-.05,z+.1,z+FH-.36,pick(b,['Glass','GlassPale','Curtain','GlassTeal'],[.45,.25,.15,.15]),-.4,'FrameDark',((),(.3,)))
        x=(4.4,9.3,14.2);
        for u in x: b.box(W,'WhiteStone',u-.25,u+.25,-.4,.0,z,z+FH,'btd')
        n=5;bay=E.L/n
        for i in range(n): window(b,E,i*bay,(i+1)*bay,z,z+FH,i*bay+.6,(i+1)*bay-.6,z+.9,z+2.8,'WhiteStone',pick(b,['Glass','GlassPale','Blind'],[.5,.3,.2]),.35,'Frame')
    b.cap('Roof',P,H+.3);b.ext('WhiteStone',inset(P,.5),H,H+1.);b.box(N,'Plain',7,20,-14,-5,H+.3,H+4.4,'d');b.box(N,'Louvre',8,19,-5,-4.95,H+1.,H+3.6,'b');plant(b,N,8,-7,H+4.4,4);b.rod('Frame',(*N.xy(10,-10),H+4),(*N.xy(10,-10),H+9),.06,.03,6)
    # Lobby floor with columns.
    b.ext('Grey',P,-1.5,.12,'Grey');b.cap('Soffit',P,Z0-.3,-1);I=inset(P,2.2)
    for f in walls(I):
        n=round(f.L/2.4);bay=f.L/n
        for i in range(n): pane(b,f,i*bay,(i+1)*bay,.12,Z0-.3,pick(b,['Glass','GlassTeal','Lit'],[.55,.35,.1]),0,'FrameDark',((),(.42,)))
    for f in(S,N): 
        for i in range(0,8,2): b.box(f,'WhiteStone',cuts[i]*f.L/30.3,cuts[i+1]*f.L/30.3,-.8,.18,-1.5,Z0,'t' if 0 else '')
        b.box(f,'WhiteStone',f.L-.8,f.L,-.8,.18,-1.5,Z0,'')
    for u in(6.,12.3): b.box(W,'WhiteStone',u-.4,u+.4,-.8,0,-1.5,Z0,'')
    return b.save()
# ---------------------------------------------------------------- Hassan Bek
def mosque():
    b=B('HassanBek',13);O=np.array([-626.05,822.24]);d=np.array([-643.12,854.2])-O;W=float(np.hypot(*d));s=d/W;e=np.array([-s[1],s[0]]);e=-e if e@(np.array([-599.22,836.3])-O)<0 else e
    X=lambda p,q:O+s*p+e*q;rect=lambda p0,p1,q0,q1:[X(p0,q0),X(p1,q0),X(p1,q1),X(p0,q1)]
    def round_hole(f,k,u0,u1,z0,z1,pts,dep,glass,ring=0.,seg=None):
        """Wall panel with a star-shaped opening, pts in (u,z) about its middle; fans the wall out to the panel border."""
        P=np.array(pts);c=P.mean(0);A=np.arctan2(P[:,1]-c[1],P[:,0]-c[0]);P=P[np.argsort(A)];n=len(P);bd=[]
        for p in P:
            v=p-c;t=min([((u1 if v[0]>0 else u0)-c[0])/v[0] if abs(v[0])>1e-9 else 9e9,((z1 if v[1]>0 else z0)-c[1])/v[1] if abs(v[1])>1e-9 else 9e9]);bd.append(c+v*t)
        for i in range(n):
            j=(i+1)%n;a,q,x,y=P[i],P[j],bd[j],bd[i];corner=None
            if abs(x[0]-y[0])>1e-6 and abs(x[1]-y[1])>1e-6: corner=(u1 if (x[0]+y[0])/2>c[0] else u0,z1 if (x[1]+y[1])/2>c[1] else z0)
            L=lambda *t:tuple((*f.xy(r[0],0),r[1]) for r in t);b.quad(k,L(a,q,x,y),(*f.n,0),tuple(map(tuple,(a,q,x,y))))
            if corner: b.quad(k,L(y,x,corner,corner),(*f.n,0),(tuple(y),tuple(x),corner,corner))
            g=np.array([c[0]-(a[0]+q[0])/2,c[1]-(a[1]+q[1])/2]);pa,pq=f.xy(a[0]),f.xy(q[0]);ia,iq=f.xy(a[0],-dep),f.xy(q[0],-dep);b.quad('TanTrim',((*pa,a[1]),(*pq,q[1]),(*iq,q[1]),(*ia,a[1])),(*(f.t*g[0]),g[1]),((0,0),(.2,0),(.2,dep),(0,dep)),.8)
            gm=(*f.xy(c[0],-dep),c[1]);b.quad(glass,((*ia,a[1]),(*iq,q[1]),gm,gm),(*f.n,0),((0,0),)*4)
            if ring:
                o=[c+(r-c)*(1+ring/np.linalg.norm(r-c)) for r in(a,q)];b.quad('TanTrim',tuple((*f.xy(r[0],.07),r[1]) for r in(a,q,o[1],o[0])),(*f.n,0),((0,0),)*4);h=o[0]-c;b.quad('TanTrim',tuple((*f.xy(r[0],w),r[1]) for r,w in((o[0],.07),(o[1],.07),(o[1],0),(o[0],0))),(*(f.t*h[0]),h[1]),((0,0),)*4)
    def trefoil(u,z,r):
        out=[]
        for a in np.linspace(0,2*np.pi,48,endpoint=False):
            best=.0;v=np.array([math.cos(a),math.sin(a)])
            for k in range(3): c=np.array([math.cos(math.pi/2+k*2*math.pi/3),math.sin(math.pi/2+k*2*math.pi/3)])*r*.52;h=v@c;g=h*h-(c@c-(r*.5)**2);best=max(best,h+math.sqrt(g)) if g>0 else best
            out.append((u+v[0]*max(best,r*.3),z+v[1]*max(best,r*.3)))
        return out
    def horseshoe(u,z,r,foot):
        a=np.linspace(-math.pi*.30,math.pi*1.30,30);k=.588;return [(u+r*math.cos(t),z+r*math.sin(t)) for t in a]+[(u+q*r*k,z-r*.81+(foot-z+r*.81)*h) for q in(-1,1) for h in(.33,.66,1.)]+[(u-r*.2,foot),(u+r*.2,foot)]
    def arch(u,z,r,foot): a=np.linspace(0,math.pi,14);return [(u+r*math.cos(t),z+r*math.sin(t)*1.15) for t in a]+[(u-r,(z+foot)/2),(u-r,foot),(u,foot),(u+r,foot),(u+r,(z+foot)/2)]
    def bay(f,u0,u1,H):
        """Hall bay: two horseshoe windows under a trefoil rose."""
        m=(u0+u1)/2;z1=6.1
        round_hole(f,'Tan',u0,u1,z1,H,trefoil(m,7.45,.72),.4,'FrameDark');A=np.linspace(0,2*np.pi,33)
        for i in range(32):
            for r0,r1,w in((1.05,1.4,.09),): p=[(m+r*math.cos(t),7.45+r*math.sin(t)) for r,t in((r0,A[i]),(r0,A[i+1]),(r1,A[i+1]),(r1,A[i]))];b.quad('TanTrim',tuple((*f.xy(x,w),y) for x,y in p),(*f.n,0),((0,0),)*4);b.quad('TanTrim',tuple((*f.xy(x,v),y) for (x,y),v in zip((p[3],p[2],p[2],p[3]),(w,w,0,0))),(*(f.t*math.cos(A[i])),math.sin(A[i])),((0,0),)*4)
        for x0,x1,c in((u0,m,m-1.45),(m,u1,m+1.45)):
            round_hole(f,'Tan',x0,x1,.9,z1,horseshoe(c,4.5,1.12,1.3),.45,'GlassLeaf',.3)
            for x in(-.3,0,.3): b.box(f,'Green',c+x-.025,c+x+.025,-.42,-.37,1.35,5.5,'btd')
            for y in(2.,2.8,3.6): b.box(f,'Green',c-.64,c+.64,-.42,-.37,y-.025,y+.025,'blr')
            for t in np.arange(3)*math.pi/3: p=np.array([math.cos(t),math.sin(t)])*1.05;b.rod('Green',(*f.xy(c-p[0],-.4),4.5-p[1]),(*f.xy(c+p[0],-.4),4.5+p[1]),.025,.025,4,False)
    def cop(p,z,h=.28,o=.12): b.ext('TanTrim',inset(p,-o),z,z+h,'TanTrim','TanTrim')
    # Prayer hall.
    HH=9.6;hall=rect(15,W,0,22.);hf=walls(hall)
    for f in hf:
        n=max(1,round(f.L/7.2));bb=f.L/n;b.face(f,'Tan',0,f.L,-1.5,.9)
        for i in range(n): bay(f,i*bb,(i+1)*bb,HH)
        for i in range(n+1): x=min(max(i*bb,.45),f.L-.45);b.box(f,'Tan',x-.45,x+.45,0,.42,-1.5,HH+.35,'b')
    b.cap('Cream',hall,HH-.35);cop(hall,HH,.22,.05)
    f=hf[1];c=f.xy(f.L*.5,.25);a=math.atan2(f.n[1],f.n[0]);b.lathe('Tan',c,[(1.3,-1.5),(1.3,5.2)],16,a-1.7,a+1.7);b.lathe('TanTrim',c,[(1.4*math.cos(t),5.2+1.4*math.sin(t)) for t in np.linspace(0,math.pi/2,8)],16,a-1.7,a+1.7)
    dc=X(23.5,10.5);oc=[dc+4.6*np.array([math.cos(t),math.sin(t)]) for t in np.arange(8)*math.pi/4+math.atan2(s[1],s[0])+math.pi/8];b.ext('Dome',oc,HH-.4,HH+1.5,'Dome')
    for f in walls(oc): b.box(f,'GlassLeaf',f.L/2-.35,f.L/2+.35,0,.02,HH+.1,HH+1.05,'b')
    b.lathe('Dome',dc,[(4.25*math.cos(t),HH+1.5+4.1*math.sin(t)) for t in np.linspace(0,math.pi/2,20)],56)
    def finial(p,z,h=1.6): 
        b.rod('Bronze',(*p,z-.1),(*p,z+h),.05,.03,8)
        for y,r in((.25,.17),(.6,.12),(.9,.08)): b.lathe('Bronze',p,[(r*math.cos(t),z+y+r*math.sin(t)) for t in np.linspace(-math.pi/2,math.pi/2,7)],12)
        A=np.linspace(math.pi*.7,math.pi*2.3,12)
        for t,u in zip(A,A[1:]): b.rod('Bronze',(*(p+e*.2*math.cos(t)),z+h+.15+.2*math.sin(t)),(*(p+e*.2*math.cos(u)),z+h+.15+.2*math.sin(u)),.035,.035,6)
    finial(dc,HH+5.6)
    # East rooms, portal, low court walls with small windows, tiled north range.
    an=rect(4.6,18.3,22,30.4)
    for f in walls(an):
        n=max(1,round(f.L/4.2));bb=f.L/n;b.face(f,'Tan',0,f.L,-1.5,1.)
        for i in range(n): round_hole(f,'Tan',i*bb,(i+1)*bb,1.,7.4,arch((i+.5)*bb,4.4,.62,2.),.35,'GlassLeaf',.25)
    cop(an,7.4);b.cap('Cream',an,7.45)
    def low(p,h):
        for f in walls(p):
            n=max(1,round(f.L/2.1));bb=f.L/n;b.face(f,'Cream',0,f.L,-1.5,1.2)
            for i in range(n):
                if i%4==3: b.face(f,'Cream',i*bb,(i+1)*bb,1.2,h)
                else: round_hole(f,'Cream',i*bb,(i+1)*bb,1.2,h,arch((i+.5)*bb,2.75,.36,1.65),.3,'GlassLeaf',.12)
        cop(p,h,.25,.12)
        for f in walls(p):
            for x in np.arange(.2,f.L-.5,1.05): b.box(f,'Cream',x,x+.55,-.35,.05,h+.25,h+.7,'d')
    low(rect(18.3,W,22,30.4),4.4);b.cap('Cream',rect(18.3,W,22,30.4),4.45);low(rect(0,4.5,0,30.4),4.2)
    r0,r1=X(0,0),X(0,30.4);f=F(r0,r1,X(5,5));zz=lambda w:4.45+(1.5 if w==-2.25 else 0)
    for w0,w1 in((.25,-2.25),(-2.25,-4.75)):
        p=[(*f.xy(0,w0),zz(w0)),(*f.xy(f.L,w0),zz(w0)),(*f.xy(f.L,w1),zz(w1)),(*f.xy(0,w1),zz(w1))];g=np.cross(np.subtract(p[1],p[0]),np.subtract(p[2],p[0]));g=g if g[2]>0 else -g;b.quad('Tile',tuple(p),tuple(g/np.linalg.norm(g)),((0,0),)*4)
    for x in np.arange(0,f.L,.5): 
        for w0,w1 in((.25,-2.25),(-2.25,-4.75)): b.rod('Tile',(*f.xy(x,w0),zz(w0)+.02),(*f.xy(x,w1),zz(w1)+.02),.1,.1,6,False)
    for u in(0,f.L): b.poly(f.ret(u,-1 if u==0 else 1),'Cream',[(-.25,4.4),(4.75,4.4),(4.75,4.45),(2.25,5.95),(-.25,4.45)])
    low(rect(4.5,15,0,.5),4.2)
    b.cap('Cream',rect(0,15,0,30.4),.06);f=F(X(17.3,30.4),X(24.3,30.4),X(20,20));b.box(f,'TanTrim',1.3,5.7,-.6,.35,-1.5,6.4,'');b.box(f,'TanTrim',1.1,5.9,-.7,.5,6.4,6.75,'')
    P_=arch(3.5,3.6,1.25,.05);c=np.mean(P_,0)
    for i in range(len(P_)): p,q=P_[i],P_[(i+1)%len(P_)];b.quad('GlassLeaf',tuple((*f.xy(x[0],.37),x[1]) for x in(p,q,c,c)),(*f.n,0),((0,0),)*4)
    for x in np.arange(1.4,5.7,.8): b.box(f,'TanTrim',x,x+.45,-.5,.3,6.75,7.2,'')
    # Little domed stair turret.
    tc=X(16.2,24.1)
    def octo(c,r,z0,z1,k,top=None,rot=math.pi/8): p=[c+r*np.array([math.cos(t),math.sin(t)]) for t in np.arange(8)*math.pi/4+math.atan2(s[1],s[0])+rot];b.ext(k,p,z0,z1,top,None);return p
    octo(tc,2.,0,12.2,'Tan','TanTrim');octo(tc,2.15,12.2,12.5,'TanTrim','TanTrim');b.lathe('Dome',tc,[(1.75*math.cos(t),12.5+1.55*math.sin(t)) for t in np.linspace(0,math.pi/2,10)],32)
    # Minaret: a square foot, four tapering octagonal stages, corbelled balcony with green rail, lantern and pointed cap.
    mc=X(12.4,3.4);sq=[mc+s*a+e*c_ for a,c_ in((-3.1,-3.1),(3.1,-3.1),(3.1,3.1),(-3.1,3.1))];b.ext('Tan',sq,-1.5,5.6,'TanTrim');cop(sq,5.4,.3,.1);Z=[5.5,12.2,18.3,24.4,29.4];RR=[1.82,1.68,1.55,1.44]
    for i in range(4):
        p=octo(mc,RR[i],Z[i],Z[i+1],'Tan')
        if i<3: octo(mc,RR[i]+.09,Z[i+1]-.3,Z[i+1]-.12,'TanTrim','TanTrim');octo(mc,RR[i]+.17,Z[i+1]-.12,Z[i+1]+.1,'TanTrim','TanTrim')
        for j,f in enumerate(walls(p)):
            if (j+i)%4==0: h=(Z[i]*.35+Z[i+1]*.65);b.box(f,'TanTrim',f.L/2-.32,f.L/2+.32,0,.06,h-.12,h+1.15,'b');b.box(f,'GlassBlack',f.L/2-.2,f.L/2+.2,0,.075,h,h+.95,'b')
    for k in range(5): r=1.5+k*.17;octo(mc,r,29.3+k*.32,29.3+(k+1)*.32,'Tan' if k%2 else 'TanTrim','TanTrim');p=octo(mc,r,29.3+k*.32-.001,29.3+k*.32,'TanTrim');b.cap('TanTrim',p,29.3+k*.32,-1)
    zb=30.9;p=octo(mc,2.28,zb,zb+.12,'TanTrim','Cream');octo(mc,1.22,zb,33.6,'Tan')
    for f in walls(inset(p,.12)):
        b.rod('Green',(*f.o,zb+.1),(*f.o,33.4),.06,.06,8);
        for h in(.15,.65,1.1): b.box(f,'Green',0,f.L,-.03,.03,zb+h,zb+h+.05,'')
        for x in np.arange(.15,f.L,.16): b.box(f,'Green',x-.012,x+.012,-.012,.012,zb+.15,zb+1.1,'td')
        b.box(f,'Green',0,f.L,-.03,.03,33.05,33.4,'')
    r=octo(mc,2.4,33.4,33.6,'Cream','Cream');b.cap('Wood',r,33.4,-1);octo(mc,1.38,33.6,35.4,'Tan');octo(mc,1.5,35.4,35.6,'TanTrim','TanTrim');b.lathe('Tan',mc,[(1.48,35.6),(0.02,36.6)],8,math.atan2(s[1],s[0])+math.pi/8,math.atan2(s[1],s[0])+math.pi/8+2*math.pi,False);finial(mc,36.5,.9)
    return b.save()
# ---------------------------------------------------------------- InterContinental David
def david():
    b=B('Intercontinental',17);T=[(-570.74,933.6),(-589.09,943.1),(-620.01,931.23),(-637.81,939.72),(-633.16,949.8),(-601.19,961.31),(-589.34,986.18),(-571.49,977.11),(-578.72,963.44),(-576.71,958.11),(-562.14,951.34)];Z0=4.6;FH=3.42;NF=21;H=Z0+NF*FH+3.6;fs=walls(T);STR=(0,1,2,3,4,5)
    g=lambda:pick(b,['Glass','GlassSlate','GlassBlack','GlassPale'],[.66,.16,.14,.04])
    for i,f in enumerate(fs):
        if i in STR:
            n=max(3,round(f.L/1.35));bay=f.L/n
            for r in range(NF):
                z=Z0+r*FH;b.box(f,'Beige',-.0,f.L,-.45,0,z,z+1.12,'blr');zz=z+1.12;zt=z+FH
                for j in range(n):
                    b.face(f,g(),j*bay,(j+1)*bay,zz,zt,-.38,b.r.uniform(.75,1.));b.box(f,'FrameDark',j*bay-.03,j*bay+.03,-.38,-.3,zz,zt,'btd')
                    if j%3==1: b.box(f,'FrameDark',j*bay,(j+1)*bay,-.38,-.31,zz+.95,zz+1.02,'blr')
            b.face(f,'Beige',0,f.L,H-3.6,H)
        else:
            b.face(f,'Beige',0,f.L,-1.5,H)
            if f.L>14: 
                for m in(f.L*.5,): b.box(f,'Beige',m-1.6,m-.7,0,.35,0,H,'b');b.box(f,'Beige',m+.7,m+1.6,0,.35,0,H,'b');b.face(f,'GlassTeal',m-.7,m+.7,6,H-2,.06)
    b.cap('Roof',T,H-.9)
    for f in fs: b.face(F(f.xy(f.L,-.3),f.xy(0,-.3),f.xy(0,5)),'Beige',0,f.L,H-.9,H);b.flat(f,'Beige',0,f.L,-.3,0,H,1)
    core=[(-589,950),(-576,944),(-571.5,953.5),(-584.5,959.5)];b.ext('Beige',core,H-1,H+4.6,'Roof');q=walls(core)[0];plant(b,q,2,-4,H+4.6,3)
    for x in(-583,-580): b.rod('Frame',(x,951,H+4),(x,951,H+11),.07,.03,6)
    b.text('Sign',fs[1],'DAVID INTERCONTINENTAL',fs[1].L/2,H-2.5,1.45,.02,.2,'Times New Roman Bold.ttf')
    # Stepped block towards the mosque: six terraces of glass and stone rising to a stone corner.
    a,c=(-604.8,918.4),(-640.0,935.15);f=F(a,c,(-620,945));L=f.L;st=4.;B0,B1=6*st,L;dp=lambda u:max(9.,21-12*u/15);BT=Z0+7*FH+1.9
    for k in range(6):
        z=Z0+k*FH;u0=k*st;D=dp(u0);w=(B0-u0)/max(1,round((B0-u0)/1.5));b.box(f,'Beige',u0,B0,-D,0,z,z+1.2,'br')
        for x in np.arange(u0,B0-.1,w): b.face(f,g(),x,x+w,z+1.2,z+FH,-.4,b.r.uniform(.75,1));b.box(f,'FrameDark',x-.03,x+.03,-.4,-.33,z+1.2,z+FH,'btd')
        s=f.ret(u0,-1);b.face(s,'Glass',0,D,z+1.2,z+FH,-.3)
        for x in np.arange(0,D,1.5): b.box(s,'FrameDark',x-.03,x+.03,-.3,-.23,z+1.2,z+FH,'btd')
        u1=u0+st;b.box(f,'Beige',u0,u1,-D,0,z+FH-.25,z+FH+.02,'b');b.flat(f,'Grey',u0,u1,-D,0,z+FH+.05,1);rail(b,f,u0+.1,u1,-.15,z+FH,1.05,k='RailClear');rail(b,s,.15,D,-.15,z+FH,1.05,k='RailClear')
    s=f.ret(B1,1);SD=15.;b.box(f,'Beige',B0,B1,-SD,-.95,0,BT-.4,'fr',.9);b.side(f,'Beige',B0,-dp(20),0,Z0,BT,-1);b.face(f,'Beige',B0,B0+4.4,0,BT);b.face(f,'Beige',B1-.3,B1,0,BT);b.face(f,'Beige',B0+4.4,B1-.3,Z0+7*FH-.6,BT);b.face(f,'Beige',B0+4.4,B1-.3,-1.5,Z0);b.flat(f,'Beige',B0,B1,-.95,0,BT,1);w=(B1-B0-4.7)/3
    for k in range(7):
        z=Z0+k*FH-.6;b.box(f,'Beige',B0+4.4,B1-.3,-.9,0,z,z+1.,'blr')
        for j in range(3): x=B0+4.4+j*w;b.box(f,'Plain',x,x+.35,-.6,-.1,z+1.,z+FH,'btd');pane(b,f,x+.35,x+w,z+1.,z+FH,'CurtainTeal' if b.r.random()<.6 else 'GlassTeal',-.6,'Frame',((),()))
        for j in range(4): x=j*SD/4;window(b,s,x,x+SD/4,z,z+FH,x+.3,x+SD/4-.3,z+1.,z+FH-.02,'Beige','CurtainTeal' if j<2 else 'GlassTeal',.6,'Frame',((.5,),()))
    b.face(s,'Beige',0,SD,Z0+7*FH-.6,BT);b.face(s,'Beige',0,SD,-1.5,Z0-.6);b.face(F(f.xy(B1,-SD),f.xy(B0,-SD),f.xy(B0,0)),'Beige',0,B1-B0,0,BT)
    # Low base all round the site.
    P=[(-570.96,933.67),(-613.86,918.7),(-616.1,915.),(-651.12,901.31),(-656.45,900.87),(-660.24,902.53),(-663.67,907.04),(-680.08,960.31),(-605.44,986.63),(-576.95,996.58),(-573.83,991.53),(-545.39,1001.54),(-522.93,970.37)]
    for h in walls(P):
        if h.L<9 or h.n[1]<-.5:                                 # street side: a stepped retaining wall with a planted ledge
            b.box(h,'Grey',-.27,h.L+.27,-.4,.9,-2,1.5,'b');b.box(h,'Beige',-.3,h.L+.3,.55,1.,1.5,1.62,'');b.box(h,'Hedge',-.1,h.L+.1,-.1,.55,1.4,2.25,'bd');b.face(h,'Beige',0,h.L,1.4,Z0);b.box(h,'Beige',0,h.L,0,.12,Z0-.3,Z0+.05,'b')
        else:
            n=round(h.L/4.8);bb=h.L/n;b.face(h,'Beige',0,h.L,-2,.3)
            for i in range(n): window(b,h,i*bb,(i+1)*bb,.3,Z0,i*bb+.5,(i+1)*bb-.5,.35,3.6,'Beige',pick(b,['GlassTeal','Glass','CurtainTeal'],[.4,.3,.3]),.7,'Frame',((.33,.66),()))
        rail(b,h,.05,h.L-.05,-.2,Z0,1.1,k='RailClear')
    b.cap('Grey',P,Z0);h=F((-663.67,907.04),(-680.08,960.31),(-620,940));b.box(h,'Pool',10,40,-14,-6,Z0,Z0+.35,'d')
    for u in np.arange(8,46,5.): p=np.array([*h.xy(u,-3),Z0]);b.rod('Frame',p,p+(0,0,2.6),.04,.04,6);b.rod('Flag',p+(0,0,2.3),p+(0,0,3.),1.6,.05,8)
    return b.save()
# ---------------------------------------------------------------- Etzel museum
def etzel():
    b=B('EtzelMuseum',21);O=np.array([-951.3,1398.6]);d=np.array([-963.4,1424.4])-O;L=float(np.hypot(*d));d/=L;c=np.array([-d[1],d[0]]);c=-c if c[0]>0 else c;WD=13.2;X=lambda u,w:O+d*u+c*w;mid=X(L/2,WD/2);E=F(X(0,0),X(L,0),mid);N=F(X(0,0),X(0,WD),mid);S=F(X(L,0),X(L,WD),mid);Wf=F(X(0,WD),X(L,WD),mid);H=7.3
    for f,n in((E,17),(N,9),(S,9),(Wf,17)):
        bay=f.L/n
        for i in range(n):
            for z0,z1 in((.1,2.75),(2.75,5.1),(5.1,H-.25)): b.face(f,'GlassBlack',i*bay,(i+1)*bay,z0,z1,b.r.uniform(-.012,.0),b.r.uniform(.8,1.))
            for h in(2.75,5.1): b.box(f,'FrameDark',i*bay,(i+1)*bay,0,.03,h-.02,h+.02,'blr')
        for i in range(n+1): x=min(max(i*bay,.04),f.L-.04);b.box(f,'Frame',x-.045,x+.045,0,.13,0,H-.2,'bd')
        b.box(f,'Frame',-.15,f.L+.15,-.3,.2,H-.25,H,'b')
    for i in range(7): x=E.L*.36+i*1.05;pane(b,E,x,x+1.,.95,2.1,'GlassPale',.05,'Plain',((),()),.08)
    Q=[X(0,0),X(L,0),X(L,WD),X(0,WD)];b.cap('Bitumen',Q,H-.05);b.ext('Grey',inset(Q,-.4),-1.5,.05,'Grey')
    for u,w,l,m in((3,3,6,1.),(11,2.6,7,1.),(11.5,9.,6.5,1.),(20,6,1.6,1.2)): b.box(E,'Plain',u,u+l,-w-m,-w,H-.05,H+.3,'d')
    b.box(E,'Grey',23,24.2,-9,-8,H,H+1.,'d');b.rod('Frame',(*E.xy(17,-5),H),(*E.xy(17,-5),H+1.),.05,.05,6);b.lathe('Plain',E.xy(17,-5),[(.05,H+1.),(.6,H+1.35),(.55,H+1.38)],16)
    def masonry(f,u0,u1,top,w0,w1,holes=(),lean=0.):
        """Old wall laid block by block; `top(u)` is the broken outline, holes are (u, sill, half width, spring) arches."""
        h=0.;row=0;r=b.r
        while h<9:
            ch=r.uniform(.27,.36);u=u0-(row%2)*.2
            while u<u1:
                l=r.uniform(.36,.78);a,e=max(u,u0),min(u+l,u1);u+=l;m=(a+e)/2
                if e-a<.06 or h+ch*.6>top(m)+r.normal(0,.08): continue
                cut=False
                for hu,hs,hw,hz in holes:
                    zm=h+ch/2;ww=hw if zm<hz else math.sqrt(max(0,hw*hw-(zm-hz)**2)) if zm-hz<hw else 0.
                    if zm>hs and ww>0 and a<hu+ww and e>hu-ww:
                        if a<hu-ww-.08: e=hu-ww
                        elif e>hu+ww+.08: a=hu+ww
                        else: cut=True
                if cut: continue
                j=r.normal(0,.028);t=.012;b.box(f,'Ruin',a+t,e-t,w0+r.normal(0,.03),w1+j-lean*h,h+t-(1.5 if h==0 else 0),h+ch-t,'',r.uniform(.66,1.))
            h+=ch;row+=1
        for hu,hs,hw,hz in holes:                           # cut stone round each arch: jambs, ring and reveal
            q=.17 if hw<.6 else .3;o=w1+.05
            for sg in(-1,1): b.box(f,'Ruin',*sorted((hu+sg*hw,hu+sg*(hw+q))),w0,o,max(hs-.1,0),hz,'b',.95)
            b.box(f,'Ruin',hu-hw-q,hu+hw+q,w0,o+.03,hs-.14,hs,'b',.9)
            A=np.linspace(0,math.pi,9 if hw<.6 else 13);pt=lambda t,r,w:(*f.xy(hu+r*math.cos(t),w),hz+r*math.sin(t))
            for x,y in zip(A,A[1:]):
                m=(x+y)/2;v=np.array([*(f.t*math.cos(m)),math.sin(m)]);k=r.uniform(.78,1.);b.quad('Ruin',(pt(x,hw,o),pt(y,hw,o),pt(y,hw+q,o),pt(x,hw+q,o)),(*f.n,0),((x,0),(y,0),(y,q),(x,q)),k)
                for rr,sg in((hw,-1),(hw+q,1)): b.quad('Ruin',(pt(x,rr,w0),pt(y,rr,w0),pt(y,rr,o),pt(x,rr,o)),tuple(v*sg),((x,0),(y,0),(y,.6),(x,.6)),k*.9)
        g=np.arange(u0,u1,.25)
        for x in g:
            z=top(x+.12)-.35
            if z>.2 and not any(abs(x+.12-hu)<hw+.2 for hu,hs,hw,hz in holes): b.box(f,'Ruin',x,x+.25,w0+.07,w1-.06-lean*z,-1.5,z,'',.42)
    P=lambda xs,ys:(lambda u:float(np.interp(u,xs,ys)+.12*math.sin(u*7.3)+.08*math.sin(u*17.1)))
    masonry(E,-.6,E.L+.4,P([-.6,3.6,4.8,6.3,7.3,17.5,19.,20.5,22,24.4,26,E.L+.4],[2.75,2.75,2.35,1.55,1.0,.95,1.4,1.9,2.3,2.55,2.75,2.8]),.12,.75,((1.6,.8,.32,1.6),(3.2,.8,.32,1.6),(E.L-1.7,.6,.3,1.35)))
    masonry(S,-.7,S.L+.5,P([0,5,10,14],[2.8,1.6,1.2,1.7]),.12,.7);masonry(Wf,0,Wf.L,P([0,4,9,15,22,27],[3.,1.6,1.,1.3,.9,2.4]),.12,.7)
    # North ruin: the tall broken front with its pointed doorway, thick returns and a rubble slope.
    masonry(N,-.75,5.4,P([-.8,1.,3.,5.4],[2.8,2.7,3.6,5.2]),.12,.85,((2.7,.8,.38,1.9),));R=N.off(0,4.6)
    masonry(R,5.,13.6,P([5.,6.2,7.4,8.4,9.6,11.,12.6,13.6],[4.8,6.3,6.7,5.9,6.5,6.6,5.4,3.6]),-.9,.1,((8.3,.05,.95,3.6),),.03)
    K=N.ret(5.,-1,4.6);masonry(K,0.,4.5,P([0,2,4.5],[4.9,5.9,6.8]),-.1,.75);K=N.ret(13.6,1,4.6);masonry(K,0,5.4,P([0,2,4,5.4],[3.6,5.2,6.2,5.]),-.75,.1,((2.4,1.2,.5,3.),))
    pane(b,N,6.6,10.4,.1,4.2,'GlassBlack',2.2,'FrameDark',((.33,.66),(.6,)));b.box(R,'FrameDark',7.35,9.25,-.6,-.55,.05,4.4,'b')
    for x in np.arange(6.9,9.9,.16): b.rod('Steel',(*R.xy(x,1.2),.05),(*R.xy(x,1.2),1.1),.018,.018,6,False)
    b.box(R,'Steel',6.8,9.9,1.17,1.23,1.08,1.13,'')
    b.box(N,'Limestone',3.4,5.2,.86,1.,.7,1.9,'b');b.text('Sign',N,'ETZEL MUSEUM',4.3,1.45,.15,1.0,.02,'Arial Bold.ttf');b.text('Sign',N,'1947 - 1948',4.3,1.05,.13,1.0,.02,'Arial.ttf')
    # Flagpoles, boulders and the field gun on the lawn side.
    for i,(u,w) in enumerate(((-1.6,2.),(-2.7,1.4))):
        p=np.array([*E.xy(u,w),0.]);b.rod('Grey',p-(0,0,1),p+(0,0,.15),.35,.35,16);b.rod('Frame',p,p+(0,0,9.2),.065,.04,12);b.rod('Frame',p+(0,0,9.2),p+(0,0,9.3),.08,.02,8)
        if i:
            v=np.array([*c,0]);n=(*np.cross(v,(0,0,1)),);fz=lambda t:np.array([d[0],d[1],0])*.16*math.sin(t*6.)
            for k in range(12):
                a,e=k/12,(k+1)/12
                for sg in(1,-1):
                    for z0,z1,m in((0,.2,'Flag'),(.2,.38,'FlagBlue'),(.38,1.02,'Flag'),(1.02,1.2,'FlagBlue'),(1.2,1.4,'Flag')):
                        q=lambda t,z:tuple(p+v*t*2.+fz(t)+(0,0,7.6+z-.25*t));mm=m if not(m=='Flag' and .38<z0+.01<1. and 4<k<7) else m;b.quad(mm,(q(a,z0),q(e,z0),q(e,z1),q(a,z1)),tuple(np.array(n)*sg),((0,0),)*4)
    from mathutils import noise as mn
    import bmesh
    for u,w,sx,sy,sz in((-5.,3.,1.5,1.,.55),(-3.4,5.6,1.7,1.1,.6),(-.5,6.8,1.5,1.2,.5),(3.,6.4,1.8,1.,.55),(6.8,6.,1.4,1.1,.5),(-6.,-1.,1.3,.9,.6),(-7.2,-4.,1.1,.9,.5),(10.3,5.4,1.5,1.,.5)):
        bm=bmesh.new();bmesh.ops.create_icosphere(bm,subdivisions=4,radius=1.);o=Vector(b.r.uniform(0,60,3));y=b.r.uniform(0,6)
        for v in bm.verts:
            q=v.co.copy();h=1+.28*mn.noise(q*1.3+o)+.1*mn.noise(q*3.7+o)+.035*mn.noise(q*10+o);q=q*h;q=Vector((q.x*sx,q.y*sy,max(min(q.z*sz*1.2,sz*.8+.05*mn.noise(q*3+o)),-.6)));g=E.xy(u,w);v.co=Vector((g[0]+q.x*math.cos(y)-q.y*math.sin(y),g[1]+q.x*math.sin(y)+q.y*math.cos(y),q.z+.15))
        bmesh.ops.recalc_face_normals(bm,faces=bm.faces);m=bpy.data.meshes.new('r');bm.to_mesh(m);ob=bpy.data.objects.new('r',m);bpy.context.scene.collection.objects.link(ob)
        for p in m.polygons: p.use_smooth=True
        b.mesh('Ruin',ob)
    p=np.array([*E.xy(-4.2,8.6),0.]);v=np.array([*-d,0]);t=np.array([*c,0]);ax=p+(0,0,.55)
    b.rod('Olive',ax-t*.75,ax+t*.75,.06,.06,8);b.rod('Olive',ax-v*.5+(0,0,.35),ax+v*2.1+(0,0,.8),.11,.07,14);b.rod('FrameDark',ax-v*.7+(0,0,.3),ax-v*.3+(0,0,.4),.17,.15,12)
    for sg in(-1,1): b.rod('FrameDark',ax+t*sg*.7,ax+t*sg*.88,.52,.52,24);b.rod('Olive',ax+t*sg*.68,ax+t*sg*.9,.27,.27,16);b.rod('Olive',ax+t*sg*.2,p-v*2.4+t*sg*.7+(0,0,.12),.07,.05,8)
    for sg in(-1,1): q=[ax+t*sg*.12+v*.25+(0,0,z) for z in(-.1,.85)]+[ax+t*sg*.62+v*.3+(0,0,z) for z in(.75,-.1)];[b.quad('Olive',tuple(map(tuple,q)),tuple(v*k),((0,0),)*4) for k in(1,-1)]
    return b.save()
# ---------------------------------------------------------------- textures
def textures_():
    z=1024;r=np.random.default_rng(4);yy,xx=np.mgrid[0:z,0:z]/z
    def field(k): f=np.fft.fftfreq(z)[:,None]**2+np.fft.fftfreq(z)[None]**2;a=np.fft.ifft2(np.fft.fft2(r.standard_normal((z,z)))*np.exp(-f*k*k)).real;return (a-a.mean())/a.std()
    N1,N2,N3,N4=field(240),field(60),field(14),field(3)
    def put(n,tone,ht,rough,ao=None,s=2.,warm=None):
        c=np.repeat(np.clip(tone,0,1)[...,None],3,2)
        if warm is not None: c=c*np.stack([1+.05*warm,np.ones_like(warm),1-.09*warm],-1)
        c=np.clip(c,0,1);c=np.where(c<.0031308,c*12.92,1.055*c**(1/2.4)-.055);save('T_LS_'+n+'_C',c);gx=(np.roll(ht,-1,1)-np.roll(ht,1,1))*s;gy=(np.roll(ht,-1,0)-np.roll(ht,1,0))*s;m=np.stack([-gx,gy,np.ones_like(ht)],-1);m/=np.linalg.norm(m,axis=-1,keepdims=True);save('T_LS_'+n+'_N',m*.5+.5);save('T_LS_'+n+'_O',np.stack([ao if ao is not None else np.ones_like(ht),np.clip(rough,0,1),np.zeros_like(ht)],-1))
    def courses(rows,cols,joint,size,jitter=0.,offs=.5):
        """Returns joint mask (1 on a joint) and a per-stone random value."""
        J=np.zeros((z,z));V=np.zeros((z,z));e=np.linspace(0,1,rows+1)
        for i in range(rows):
            a,b_=int(round(e[i]*z)),int(round(e[i+1]*z));x=(np.arange(cols)+((i*offs)%1)+(r.uniform(-jitter,jitter,cols) if jitter else 0))/cols;x=np.sort(x%1);u=np.arange(z)/z;d=np.min(np.abs(((u[:,None]-x[None]+.5)%1)-.5),axis=1);k=np.searchsorted(x,u)%cols;v=r.normal(0,1,cols)[k]
            y=np.arange(a,b_);dy=np.minimum(y-a,b_-1-y)/z;m=np.minimum(d[None],dy[:,None]);J[a:b_]=np.clip(1.5-m*size/joint,0,1);V[a:b_]=v[None]
        return J,V
    J,V=courses(2,2,.012,3.15,0,0);put('Panel',.95+.012*N2+.012*V-.36*J,-J*2.,.78+.04*N3,1-.3*J)
    J,V=courses(8,5,.012,4.8,0,0);put('Ashlar',.92+.02*N2+.035*V+.02*N3-.38*J,-J*1.6+.05*N3,.86+.04*N3,1-.4*J,warm=V*.5)
    J,V=courses(8,4,.012,6.8,0,.5);band=(np.floor(yy*8)%4==1)*1.;put('Courses',.93+.015*N2+.025*V-.05*band-.32*J,-J*1.4,.84+.04*N3,1-.35*J,warm=.7*band+.3*V)
    J,V=courses(12,6,.02,3.6,.16,.5);V=np.clip(V,-1.5,1.5);put('Block',.85+.045*N2+.07*V+.05*N3+.02*N4-.24*J-.04*np.clip(N1,0,3),-J*2.4+.35*N3+.12*N4,.94+0*J,1-.5*J,1.4,warm=.6+.5*V+.3*N2)
    pit=np.clip(N3-1.,0,2);put('Rough',.80+.07*N2+.07*N3+.035*N4-.2*pit,.6*N3+.2*N4-1.2*pit,.95+0*N3,np.clip(1-.35*pit,0,1),1.8,warm=.6*N2)
# ----------------------------------------------------------------
ALL=dict(OperaTower=opera,Kempinski=kempinski,SlattedTower=slatted,RoyalBeach=royal,WhiteGrid=grid,HassanBek=mosque,Intercontinental=david,EtzelMuseum=etzel)
bpy.ops.wm.read_factory_settings(use_empty=True);todo=[a for a in ARGS if a in ALL] or ([] if ARGS==['textures'] else list(ALL));J=LM/'south.json';rows={r['name']:r for r in json.loads(J.read_text())} if J.exists() else {}
if not ARGS or 'textures' in ARGS: textures_()
for n in todo:
    r=ALL[n]();rows[r['name']]=r;J.write_text(json.dumps([rows['L_'+k] for k in ALL if 'L_'+k in rows],indent=1))
print('SOUTH_DONE',todo)
