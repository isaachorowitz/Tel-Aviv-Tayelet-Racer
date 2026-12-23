"""blender -b -P place_art.py : one-off structures that make a stop recognisable. Allenby's fountain, the pavilion on the Dolphinarium site, the slanted masts in Charles Clore Park.
Local axes are the world's, in metres; the turn is baked in."""
import sys,pathlib,json;sys.path.insert(0,str(pathlib.Path(__file__).parent))
from shapes import *
import mathutils
from mathutils import Matrix,Vector
A='/Game/City/FrishmanArt/M_';M='/Game/City/Materials/M_';F='/Game/Race/Materials/M_'
def paint(n,c,r=.7,metal=0): return dict(mi=n,vectors=dict(Tint=c),scalars=dict(RoughScale=r,Metal=metal))
DARK=paint('BasaltRim',(.055,.053,.052),.42);WHITE=paint('PavilionWhite',(.78,.77,.74),.5);STEEL=paint('PavilionSteel',(.30,.31,.32),.38,.8);TIMBER=A+'Wood';GLASS=M+'Glass';TILE=paint('PoolTile',(.03,.36,.42),.25);TUBE=paint('MastTube',(.36,.37,.38),.45,.3);INSIDE=paint('PavilionInside',(.10,.085,.07),.7)
rows=[]
def add(name,parts,mats,origin,replaces=(),yaw=0,prop=None):
    P=[];N=[];U=[];K=[]
    for s,o in parts:
        o.data.transform(Matrix.Rotation(np.radians(yaw),4,'Z'));p,n,t=corners(o,1.);P.append(p);N.append(n);U.append(t);K.append(np.full(len(p),s))
    write(name,np.concatenate(P),np.concatenate(N),np.concatenate(U),np.concatenate(K))
    if prop:
        m=json.loads((OUT/'manifest.json').read_text());m['parts'][name]=dict(folder=prop,mats=mats);(OUT/'manifest.json').write_text(json.dumps(m,indent=1))
    else: rows.append(dict(name=name,origin=origin,replaces=list(replaces),mats=mats))
def bx(c,s,b=.01): return solid(box(c,s),'b',b,2)
def ring(r0,r1,z0,z1,k=96,bev=.03):
    bm=bmesh.new();V=[[bm.verts.new((r*np.cos(a),r*np.sin(a),z)) for a in np.linspace(0,2*np.pi,k,endpoint=False)] for r,z in((r0,z0),(r1,z0),(r1,z1),(r0,z1))]
    for a,b in((0,1),(1,2),(2,3),(3,0)):
        for i in range(k): j=(i+1)%k;bm.faces.new((V[a][i],V[a][j],V[b][j],V[b][i]))
    return solid(bm,'r',bev,2)
def disc(r,z0,z1,k=96,bev=.03):
    bm=bmesh.new();bmesh.ops.create_cone(bm,cap_ends=True,segments=k,radius1=r,radius2=r,depth=z1-z0);bmesh.ops.translate(bm,vec=(0,0,(z0+z1)/2),verts=bm.verts);return solid(bm,'d',bev,2)
def flat(r,z,k=96):
    bm=bmesh.new();v=[bm.verts.new((r*np.cos(a),r*np.sin(a),z)) for a in np.linspace(0,2*np.pi,k,endpoint=False)];bm.faces.new(v);return solid(bm,'f')
def jet(a,r0,r1,h,z,k=26,rad=.022):
    """One arc of water: thickens and breaks up as it falls."""
    bm=bmesh.new();c,s=np.cos(a),np.sin(a);R=[]
    for i,t in enumerate(np.linspace(0,1,k)):
        r=r0+(r1-r0)*t;y=z+4*h*t*(1-t);q=rad*(.55+1.5*t);R.append([bm.verts.new((r*c-q*np.cos(b)*s,r*s+q*np.cos(b)*c,y+q*np.sin(b))) for b in np.linspace(0,2*np.pi,7,endpoint=False)])
    for u,v in zip(R,R[1:]):
        for i in range(7): bm.faces.new((u[i],u[(i+1)%7],v[(i+1)%7],v[i]))
    return solid(bm,'j')
bpy.ops.wm.read_factory_settings(use_empty=True)
# Fountain: turquoise round pool, broad dark stone rim to sit on, dark round island, jets arching in from the rim.
Q=[(0,ring(9.3,10.15,-1.2,.46)),(1,ring(9.28,9.32,-.3,.36,bev=0)),(1,flat(9.3,-.05)),(2,flat(9.3,.28)),(0,disc(2.35,-.1,.62)),(0,disc(1.1,.6,.86))]
for a in np.linspace(0,2*np.pi,28,endpoint=False): Q.append((3,jet(a,9.05,3.0,2.5,.34)))
for a in np.linspace(0,2*np.pi,12,endpoint=False): Q.append((3,jet(a+.13,.5,2.0,3.4,.8,rad=.026)))
add('L_AllenbyFountain',Q,[DARK,TILE,F+'Pool',F+'Jet'],[-449.2,33.2,4.72])
# Pavilion: clear glass box under a thin white louvred roof with a deep overhang.
L_,W_,H=17.6,10.4,3.35;Q=[(0,bx((0,0,H+.56),(23.4,15.6,.16),.02))]
for s in(-1,1): Q+=[(0,bx((0,s*7.72,H+.42),(23.4,.16,.40),.015)),(0,bx((s*11.62,0,H+.42),(.16,15.3,.40),.015))]
for x in np.arange(-11.4,11.41,.30): Q.append((0,bx((x,0,H+.34),(.035,15.3,.22),.004)))
for x in np.linspace(-L_/2,L_/2,7):
    for s in(-1,1): Q.append((1,bx((x,s*W_/2,H/2+.1),(.07,.12,H+.2),.006)))
for y in np.linspace(-W_/2,W_/2,5)[1:-1]:
    for s in(-1,1): Q.append((1,bx((s*L_/2,y,H/2+.1),(.12,.07,H+.2),.006)))
for s in(-1,1):
    Q+=[(2,bx((0,s*(W_/2-.02),H/2+.1),(L_-.1,.02,H-.1),0)),(2,bx((s*(L_/2-.02),0,H/2+.1),(.02,W_-.1,H-.1),0)),(1,bx((0,s*W_/2,H+.1),(L_+.1,.10,.12),.006)),(1,bx((0,s*W_/2,1.05),(L_,.05,.05),.004))]
    for x in(-10.6,-3.6,3.6,10.6): Q.append((0,solid(tube((x,s*7.0,0),(x,s*7.0,H+.4),.055,20),'t')))
Q+=[(4,bx((0,0,-.35),(20.6,13.2,.84),.03)),(3,bx((-3,0,1.55),(6.4,2.6,2.6),.02)),(3,bx((4.6,-2.4,.62),(4.2,.7,1.05),.02)),(5,bx((4.6,-2.4,1.17),(4.4,.9,.05),.01)),(5,bx((-3,1.36,1.9),(6.2,.04,1.5),.01))]
add('L_ClorePavilion',Q,[WHITE,STEEL,GLASS,INSIDE,'/Game/City/Materials/M_Paving',TIMBER],[-739.7,700.0,3.88],['m38684'],153.4)
# Two grey tubes cut on the slant with one long level beam between them.
Q=[]
for x in(-7.,7.):
    bm=tube((x,0,-.5),(x,0,9.6),.23,32);bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],plane_co=(x,0,9.),plane_no=(np.sign(x)*.72,0,.69),clear_outer=True);bmesh.ops.holes_fill(bm,edges=bm.edges);Q+=[(0,solid(bm,'m',.008,1)),(0,disc(.42,0,.03,40,.005))];Q[-1][1].data.transform(Matrix.Translation((x,0,0)))
Q+=[(0,solid(tube((-11.5,0,6.35),(11.5,0,6.35),.15,28),'b',.006,1))]
for x in np.linspace(-9.5,9.5,8): Q.append((0,solid(tube((x,0,6.2),(x,0,5.9),.03,10),'h')))
add('S_Masts',Q,[TUBE],None,prop='/Game/Race/Street')
# Dark square beach shelter of Charles Clore beach, and a chunky timber block bench.
Q=[(0,bx((0,0,2.62),(3.5,3.5,.12),.01)),(1,bx((0,0,2.72),(3.6,3.6,.07),.01))]
for x in(-1.5,1.5):
    for y in(-1.5,1.5): Q.append((0,bx((x,y,1.1),(.14,.14,3.0),.01)))
for x in np.linspace(-1.6,1.6,9): Q.append((0,bx((x,0,2.52),(.06,3.4,.1),.005)))
add('S_CloreShade',Q,[TIMBER,paint('ShadeRoof',(.05,.045,.04),.7)],None,prop='/Game/Race/Street')
add('S_BlockBench',[(0,bx((x,0,.23),(.58,.55,.46),.02)) for x in(-.62,0,.62)],[TIMBER],None,prop='/Game/Race/Street')
(ROOT/'world/race/landmarks/places.json').write_text(json.dumps(rows,indent=1));print('PLACE_DONE',[r['name'] for r in rows])
