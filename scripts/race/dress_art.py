"""blender -b -P dress_art.py : barrier modules, truss arches and board frames. Local axes are Unreal's: +X along the track, -Y faces it."""
import sys,pathlib,json;sys.path.insert(0,str(pathlib.Path(__file__).parent))
from shapes import *
from signs_list import ARCH,BOARD
D='/Game/Race/Dress'
bpy.ops.wm.read_factory_settings(use_empty=True)
# Barrier: a rotationally moulded block, 1.96 m long and 0.58 m high, with a recessed waist, two fork slots and a joining pin.
prof=[(-.185,.0),(-.185,.10),(-.115,.20),(-.098,.34),(-.098,.44),(-.118,.47),(-.118,.58),(.118,.58),(.118,.47),(.098,.44),(.098,.34),(.115,.20),(.185,.10),(.185,.0)]
bm=prism(prof,-.98,.98)
b=solid(bm,'barrier',.016,3)
cut=[]
for x in(-.48,.48): cut.append(solid(box((x,0,.035),(.2,.5,.09)),'c',.012,2))
for c in cut:
    m=b.modifiers.new('b','BOOLEAN');m.object=c;m.operation='DIFFERENCE';m.solver='EXACT'
e=b.evaluated_get(bpy.context.evaluated_depsgraph_get());b.data=bpy.data.meshes.new_from_object(e);b.modifiers.clear()
Q=[corners(b)]
for x in(-.93,.93): Q.append(corners(solid(tube((x,0,.56),(x,0,.63),.035,20),'p',.006,2)))
for x in(-.55,.55): Q.append(corners(solid(tube((x,0,.575),(x,0,.598),.05,20),'p',.006,2)))
P,N,U=join(Q)
for n in('Barrier_White','Barrier_Blue','Barrier_Red'): write(n,P,N,U)
# Scuffed plastic: base near white so the tint decides the colour.
z=1024;r=np.random.default_rng(4)
def noise(k,o=5):
    a=np.zeros((z,z))
    f=np.fft.fftfreq(z)[:,None]**2+np.fft.fftfreq(z)[None]**2;f=np.sqrt(f);s=np.fft.fft2(r.standard_normal((z,z)));a=np.fft.ifft2(s*np.exp(-(f*k)**2)).real;return (a-a.min())/np.ptp(a)
g=noise(180);h=noise(24);fine=noise(3);sc=np.zeros((z,z))
for i in range(260):
    x,y=r.integers(0,z,2);l=int(r.integers(12,130));t=r.normal(0,.12);k=np.arange(l);sc[(y+(k*t).astype(int))%z,(x+k)%z]=np.maximum(sc[(y+(k*t).astype(int))%z,(x+k)%z],r.uniform(.2,.9))
base=.90-.10*g-.05*h;C_=np.stack([base*(1-.45*sc)]*3,-1);C_*=np.array([1.,.99,.965]);save('T_Barrier_C',C_)
ht=.35*h+.3*fine-.5*sc;gx=(np.roll(ht,-1,1)-np.roll(ht,1,1))*.9;gy=(np.roll(ht,-1,0)-np.roll(ht,1,0))*.9;n=np.stack([-gx,gy,np.ones_like(ht)],-1);n/=np.linalg.norm(n,axis=-1,keepdims=True);save('T_Barrier_N',n*.5+.5)
save('T_Barrier_O',np.stack([np.ones((z,z)),np.clip(.40+.22*g+.12*h+.3*sc,0,1),np.zeros((z,z))],-1))
# Box truss arch: clear span 11.2 m, underside 5.0 m.
Q=[]
def truss(a,b,w=.34,bay=.68,r1=.026,r2=.013):
    a,b=np.array(a,float),np.array(b,float);L=np.linalg.norm(b-a);d=(b-a)/L;u=np.cross(d,[1,0,0] if abs(d[0])<.9 else [0,1,0]);u/=np.linalg.norm(u);v=np.cross(d,u);k=[(u*i+v*j)*w/2 for i,j in((1,1),(1,-1),(-1,-1),(-1,1))]
    for c in k: Q.append(corners(solid(tube(a+c,b+c,r1,14),'t')))
    m=int(round(L/bay))
    for i in range(m):
        p,q=a+d*L*i/m,a+d*L*(i+1)/m
        for s in range(4):
            c,e=k[s],k[(s+1)%4]
            Q.append(corners(solid(tube(p+(c if i%2 else e),q+(e if i%2 else c),r2,8),'t')));Q.append(corners(solid(tube(p+c,p+e,r2,8),'t')))
Y=5.75
for y in(-Y,Y):
    truss((0,y,.12),(0,y,6.5));Q.append(corners(solid(box((0,y,.06),(1.05,1.05,.12)),'f',.012,2)));Q.append(corners(solid(box((0,y,.2),(.46,.46,.06)),'f',.008,2)));Q.append(corners(solid(box((0,y,6.55),(.42,.42,.06)),'f',.008,2)))
truss((0,-Y+.17,6.3),(0,Y-.17,6.3));truss((0,-Y+.17,5.1),(0,Y-.17,5.1))
P,N,U=join(Q);write('ArchTruss',P,N,U)
def face(p,n,uv): return np.array(p,float)[[[0,1,2],[0,2,3]]],np.broadcast_to(np.array(n,float),(2,3,3)).copy(),np.array(uv,float)[[[0,1,2],[0,2,3]]]
def fix(P,N,U):
    g=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]);k=(g*N[:,0]).sum(1)<0;P[k]=P[k][:,[0,2,1]];U[k]=U[k][:,[0,2,1]];return P,N,U
# Panels hang on both faces of the beam; each side reads the right way round.
hw=5.4;z0,z1=5.03,6.38;x=.215;q=[fix(*face([(-x,-hw,z0),(-x,hw,z0),(-x,hw,z1),(-x,-hw,z1)],(-1,0,0),[(0,0),(1,0),(1,1),(0,1)])),fix(*face([(x,hw,z0),(x,-hw,z0),(x,-hw,z1),(x,hw,z1)],(1,0,0),[(0,0),(1,0),(1,1),(0,1)]))]
P,N,U=join(q)
for a in ARCH: write(a,P,N,U)
# Sponsor board: 3.0 by 1.0 m vinyl on a tube frame, leaning back slightly.
w,b0,b1,l=1.5,.62,1.62,.06;q=[fix(*face([(w,-.02,b0),(-w,-.02,b0),(-w,-.02+l,b1),(w,-.02+l,b1)],(0,-.998,-.06),[(0,0),(1,0),(1,1),(0,1)]))];P,N,U=join(q)
for a in BOARD: write(a,P,N,U)
Q=[]
for x in(-1.5,1.5): Q.append(corners(solid(tube((x,0,0),(x,l,b1+.02),.024,12),'t')));Q.append(corners(solid(tube((x,l*.8,1.35),(x,.62,.02),.018,10),'t')));Q.append(corners(solid(box((x,.3,.02),(.07,.8,.04)),'t',.006,2)))
for zz in(b0-.02,b1+.02): Q.append(corners(solid(tube((-1.5,l*(zz-b0),zz),(1.5,l*(zz-b0),zz),.02,12),'t')))
Q.append(corners(solid(box((0,l*.5+.012,1.12),(2.98,.006,.98)),'t')))
P,N,U=join(Q);write('BoardFrame',P,N,U)
man=json.loads((OUT/'manifest.json').read_text());p=man['parts']
for n,c in dict(Barrier_White=(.86,.87,.88),Barrier_Blue=(.012,.13,.52),Barrier_Red=(.62,.025,.02)).items(): p[n]=dict(folder=D,tex='Barrier',mi=n,vectors=dict(Tint=c))
for n in('ArchTruss','BoardFrame'): p[n]=dict(folder=D,tex='Alloy',mi='Alloy')
for a in ARCH+BOARD: p[a]=dict(folder=D,nanite=False,scalars=dict(RoughScale=.55))
save('T_Alloy_C',np.stack([.62-.10*g[::4,::4]]*3,-1));save('T_Alloy_O',np.stack([np.ones((256,256)),.34+.2*h[::4,::4],np.ones((256,256))],-1))
(OUT/'manifest.json').write_text(json.dumps(man,indent=1))
