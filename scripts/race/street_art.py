"""blender -b -P street_art.py : the promenade's standard parts, to the sizes in reference/tayelet/facts.md.
Local axes: +X runs along the walk (south), +Y points to the sea."""
import sys,pathlib,json;sys.path.insert(0,str(pathlib.Path(__file__).parent))
from shapes import *
import mathutils
S='/Game/Race/Street';A='/Game/City/FrishmanArt/M_'
STEEL=dict(mi='Steel',vectors=dict(Tint=(.045,.05,.055)),scalars=dict(RoughScale=.48));PALE=dict(mi='PaleSteel',vectors=dict(Tint=(.42,.43,.43)),scalars=dict(RoughScale=.42));WHITE=dict(mi='WhiteDisc',vectors=dict(Tint=(.80,.80,.77)),scalars=dict(RoughScale=.55))
GLOW=dict(mi='LampGlass',vectors=dict(Tint=(.86,.87,.85)),scalars=dict(RoughScale=.12,Glow=0.));CONC=dict(mi='PaleConcrete',vectors=dict(Tint=(.50,.48,.44)),scalars=dict(RoughScale=.8));STONE=dict(mi='Boulder',tex='Boulder');WOOD=A+'Wood'
parts={}
def add(name,rows,mats,**kw):
    """rows: (slot, blender object). Wood keeps its grain along the longest side."""
    P=[];N=[];U=[];K=[]
    for s,o in rows: p,n,t=corners(o,1.);P.append(p);N.append(n);U.append(t);K.append(np.full(len(p),s))
    write(name,np.concatenate(P),np.concatenate(N),np.concatenate(U),np.concatenate(K));parts[name]=dict(folder=S,mats=mats,**kw)
def sweep(pts,hx,hz,name='s'):
    """A flat bar bent in the YZ plane: half width hx along X, thickness hz across the bend."""
    bm=bmesh.new();p=np.array(pts,float);t=np.gradient(p,axis=0);t/=np.linalg.norm(t,axis=1)[:,None];n=np.c_[-t[:,1],t[:,0]];rings=[]
    for a,b in zip(p,n): rings.append([bm.verts.new((sx*hx,*(a+b*sz*hz))) for sx,sz in((-1,-1),(1,-1),(1,1),(-1,1))])
    for r,q in zip(rings,rings[1:]):
        for i in range(4): bm.faces.new((r[i],r[(i+1)%4],q[(i+1)%4],q[i]))
    bm.faces.new(rings[0][::-1]);bm.faces.new(rings[-1]);return solid(bm,name,.0025,1)
def cone(a,b,r0,r1,k=28,bev=.004):
    a,b=mathutils.Vector(a),mathutils.Vector(b);bm=bmesh.new();bmesh.ops.create_cone(bm,cap_ends=True,segments=k,radius1=r0,radius2=r1,depth=(b-a).length)
    bmesh.ops.transform(bm,matrix=mathutils.Matrix.Translation((a+b)/2)@(b-a).to_track_quat('Z','Y').to_matrix().to_4x4(),verts=bm.verts);return solid(bm,'c',bev,2)
def bx(c,s,b=.006): return solid(box(c,s),'b',b,2)
def shift(o,x):
    o.data.transform(mathutils.Matrix.Translation((x,0,0)));return o
bpy.ops.wm.read_factory_settings(use_empty=True)
# Railing, one 3 m bay: two curved flat posts that lean out over the sand, nine rods, a broad timber rail.
z=np.linspace(0,1.02,12);y=.02+.23*(z/1.02)**2.1;curve=np.c_[y,z];R=[]
for x in(-.75,.75): R+=[(0,shift(sweep(curve,.007,.032),x)),(0,bx((x,.03,.008),(.13,.15,.016),.003)),(0,bx((x,.25,1.03),(.05,.17,.012),.002))]
    
for h in np.linspace(.13,.93,9): R.append((0,solid(tube((-1.5,.02+.23*(h/1.02)**2.1-.036,h),(1.5,.02+.23*(h/1.02)**2.1-.036,h),.0055,8),'r')))
for x in(-.75,.75): R.append((1,bx((x,.235,1.065),(1.492,.19,.055),.009)))
add('S_Rail',R,[STEEL,WOOD])
# Promenade lamp: a plain grey cylinder with a glowing glass head.
add('S_Lamp',[(0,cone((0,0,.0),(0,0,.02),.19,.19)),(0,cone((0,0,.02),(0,0,6.85),.082,.078)),(1,cone((0,0,6.86),(0,0,7.86),.074,.074)),(0,cone((0,0,7.87),(0,0,7.95),.084,.08)),(0,bx((0,-.081,.9),(.09,.012,.32),.004))],[PALE,GLOW])
# Road lamp: a T with two flat heads.
Q=[(0,cone((0,0,0),(0,0,.03),.24,.24)),(0,cone((0,0,.03),(0,0,9.),.105,.07)),(0,bx((0,0,8.93),(.09,4.2,.07),.01))]
for s in(-1,1): Q+=[(0,bx((0,s*2.2,8.95),(.30,.85,.085),.02)),(1,bx((0,s*2.2,8.903),(.24,.70,.012),.003))]
add('S_RoadLamp',Q,[STEEL,GLOW])
# Pergola: 20 m long, very flat, slats laid across steel joists on square posts. The wide one spans the whole upper promenade.
def pergola(name,half,over,h):
    Q=[]
    for x in(-8.6,-2.9,2.9,8.6):
        for s in(-1,1): Q+=[(0,bx((x,s*half,h/2),(.16,.16,h),.008)),(0,bx((x,s*half,.01),(.36,.36,.02),.004))]
        Q.append((0,bx((x,0,h+.10),(.12,2*over-.2,.22),.006)))
    for s in np.linspace(-over+.25,over-.25,max(5,int(over*1.35))): Q.append((0,bx((0,s,h+.27),(19.8,.07,.12),.006)))
    r=np.random.default_rng(3)
    for i,x in enumerate(np.arange(-9.95,10.,.155)): Q.append((1,bx((x,r.normal(0,.012),h+.36),(.095,2*over,.042),.005)))
    add(name,Q,[STEEL,WOOD])
pergola('S_Pergola',2.2,3.2,3.);pergola('S_PergolaWide',5.95,6.5,3.55)
# White disc parasol, 2.5 m.
Q=[(0,cone((0,0,0),(0,0,.035),.27,.26)),(0,cone((0,0,.03),(0,0,2.72),.028,.026)),(1,cone((0,0,2.60),(0,0,2.665),1.25,1.22,64,.012)),(0,cone((0,0,2.52),(0,0,2.60),.10,.16))]
for a in np.linspace(0,2*np.pi,12,endpoint=False): Q.append((0,solid(tube((.1*np.cos(a),.1*np.sin(a),2.57),(1.2*np.cos(a),1.2*np.sin(a),2.592),.009,8),'t')))
add('S_Disc',Q,[PALE,WHITE])
# Bike rack, bollard, cube bench, dome-head park lamp.
arc=[(-.38,.0)]+[(-.38+.0*k,h) for k,h in((0,.55),)]+[(-.22-.16*np.cos(a)*1.,.68+.16*np.sin(a)) for a in np.linspace(0,np.pi/2,8)]+[(.22+.16*np.sin(a),.68+.16*np.cos(a)) for a in np.linspace(0,np.pi/2,8)]+[(.38,.0)]
Q=[(0,solid(tube((0,a[0],a[1]),(0,b[0],b[1]),.024,14),'t')) for a,b in zip(arc,arc[1:]) if np.hypot(a[0]-b[0],a[1]-b[1])>1e-4];add('S_BikeRack',Q,[PALE])
add('S_Bollard',[(0,cone((0,0,0),(0,0,.86),.055,.055)),(0,cone((0,0,.86),(0,0,.89),.058,.045)),(1,cone((0,0,.70),(0,0,.76),.0565,.0565,28,.001))],[PALE,WHITE])
Q=[(0,cone((0,0,0),(0,0,.03),.17,.17)),(0,cone((0,0,.03),(0,0,4.1),.055,.045)),(0,cone((0,0,4.42),(0,0,4.52),.34,.06,40)),(1,cone((0,0,4.38),(0,0,4.42),.30,.33,40))]
for a in np.linspace(0,2*np.pi,3,endpoint=False): Q.append((0,solid(tube((.04*np.cos(a),.04*np.sin(a),4.05),(.28*np.cos(a),.28*np.sin(a),4.42),.011,8),'t')))
add('S_DomeLamp',Q,[STEEL,GLOW])
# Timber bench facing the sea on two concrete feet.
Q=[]
for x in(-.8,.8): Q+=[(0,bx((x,0,.2),(.12,.46,.40),.012)),(0,sweep([(-.16,.38),(-.22,.62),(-.30,.88)],.035,.02))];shift(Q[-1][1],x)
for k,yy in enumerate(np.linspace(-.18,.20,5)): Q.append((1,bx((0,yy,.425),(2.1,.078,.04),.007)))
for k in range(4): h=.54+k*.095;Q.append((1,bx((0,-.185-.13*(h-.5)/.4+.03,h),(2.1,.03,.078),.007)))
add('S_Bench',Q,[CONC,WOOD])
# Beach totem: a charcoal navy slab with one printed face each side.
def totem(n):
    a=bx((0,0,1.15),(.17,.72,2.3),.012);p,nn,u=corners(a,1.);b=(np.abs(nn[...,0]).mean(1)>.9);v=p[b];s=np.sign(nn[b][:,0,0])[:,None];uu=np.stack([.5+v[...,1]/.72*s*1.,(v[...,2])/2.3],-1);u[b]=uu
    write(n,p,nn,u,np.where(b,0,1));parts[n]=dict(folder=S,mats=[dict(mi=n,tex=n,scalars=dict(RoughScale=.5)),dict(mi='Navy',vectors=dict(Tint=(.018,.028,.055)),scalars=dict(RoughScale=.5))])
for n in('Totem_Gordon','Totem_Frishman','Totem_Bograshov','Totem_Jerusalem','Totem_Geula','Totem_Banana','Totem_Clore'): totem(n)
# Tan boulders for Clore Park and a coursed limestone wall.
from mathutils import noise as mn
for k in range(4):
    bm=bmesh.new();bmesh.ops.create_icosphere(bm,subdivisions=5,radius=1.);q=np.random.default_rng(40+k);ax=q.uniform(.62,1.15,3)*np.array([1.15,.9,.72]);cuts=[(mathutils.Vector(q.normal(size=3)).normalized(),q.uniform(.66,.9)) for _ in range(9)];o=mathutils.Vector(q.uniform(0,50,3))
    for v in bm.verts:
        d=v.co.normalized();h=1.
        for n,c in cuts:
            t=d.dot(n)
            if t>1e-3: h=min(h,c/t)
        h*=1+.09*mn.noise(d*1.7+o)+.045*mn.noise(d*4.1+o)+.018*mn.noise(d*11+o)+.007*mn.noise(d*27+o);v.co=mathutils.Vector((d.x*h*ax[0],d.y*h*ax[1],d.z*h*ax[2]+.45*ax[2]))
    m=bpy.data.meshes.new('r');bm.to_mesh(m);ob=bpy.data.objects.new('r',m);bpy.context.scene.collection.objects.link(ob)
    for f in m.polygons: f.use_smooth=True
    p,n,u=corners(ob,.5);write('S_Boulder%d'%k,p,n,u);parts['S_Boulder%d'%k]=dict(folder=S,mats=[STONE])
Q=[];q=np.random.default_rng(9)
for r_ in range(3):
    x=-2.+(r_%2)*-.0
    while x<1.99:
        l=min(q.uniform(.38,.78),2.-x)
        if 2.-x-l<.2: l=2.-x
        Q.append((0,bx((x+l/2,q.normal(0,.008),.17+r_*.345),(l-.012,.44+q.normal(0,.012),.333),.022)));x+=l
add('S_StoneWall',Q,[STONE])
# Boulder texture: warm limestone, pitted and stained.
z_=1024;r=np.random.default_rng(14)
def field(k):
    f=np.fft.fftfreq(z_)[:,None]**2+np.fft.fftfreq(z_)[None]**2;a=np.fft.ifft2(np.fft.fft2(r.standard_normal((z_,z_)))*np.exp(-f*k*k)).real;return (a-a.mean())/a.std()
g,h,f1,f2=field(260),field(70),field(16),field(4);pit=np.clip(f1-1.2,0,2);b=.44*(1+.10*g+.09*h+.06*f1+.04*f2-.22*pit);C_=np.stack([b*1.10,b*.93,b*.69],-1);C_=np.where(C_<.0031308,C_*12.92,1.055*np.clip(C_,0,1)**(1/2.4)-.055);save('T_Boulder_C',C_)
ht=.5*h+.35*f1+.12*f2-.9*pit;gx=(np.roll(ht,-1,1)-np.roll(ht,1,1))*2.2;gy=(np.roll(ht,-1,0)-np.roll(ht,1,0))*2.2;n=np.stack([-gx,gy,np.ones_like(ht)],-1);n/=np.linalg.norm(n,axis=-1,keepdims=True);save('T_Boulder_N',n*.5+.5);save('T_Boulder_O',np.stack([np.clip(1-.4*pit,0,1),np.clip(.80+.05*f1,0,1),np.zeros((z_,z_))],-1))
man=json.loads((OUT/'manifest.json').read_text());man['parts'].update(parts);(OUT/'manifest.json').write_text(json.dumps(man,indent=1));print('STREET_DONE',len(parts))
