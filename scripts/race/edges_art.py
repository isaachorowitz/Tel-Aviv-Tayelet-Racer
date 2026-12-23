"""blender -b -P edges_art.py : what lines the course besides plastic blocks. Steel crowd fence, printed banners on it, tyre walls, a low painted kerb, corner arrows.
Every module is 2 m long. Local axes are Unreal's: +X along the track, -Y faces it."""
import sys,pathlib,json;sys.path.insert(0,str(pathlib.Path(__file__).parent))
from shapes import *
import mathutils
D='/Game/Race/Dress';BANNERS=('Yalla','Tayelet','Sababa','Balagan')
bpy.ops.wm.read_factory_settings(use_empty=True)
GALV=dict(mi='Galvanised',tex='Alloy',vectors=dict(Tint=(.74,.76,.78)),scalars=dict(RoughScale=1.05));RUB=dict(mi='Rubber',vectors=dict(Tint=(.022,.022,.024)),scalars=dict(RoughScale=.92))
RW=dict(mi='RubberWhite',vectors=dict(Tint=(.70,.69,.65)),scalars=dict(RoughScale=.72));RR=dict(mi='RubberRed',vectors=dict(Tint=(.55,.028,.022)),scalars=dict(RoughScale=.72));KW=dict(mi='KerbWhite',tex='Barrier',vectors=dict(Tint=(.80,.80,.78)),scalars=dict(RoughScale=1.4));KR=dict(mi='KerbRed',tex='Barrier',vectors=dict(Tint=(.60,.03,.025)),scalars=dict(RoughScale=1.4));VINYL=dict(mi='VinylBack',vectors=dict(Tint=(.62,.61,.58)),scalars=dict(RoughScale=.6))
parts={}
def add(name,rows,mats,**kw):
    P=[];N=[];U=[];K=[]
    for s,o in rows: p,n,t=corners(o,1.) if not isinstance(o,tuple) else o;P.append(p);N.append(n);U.append(t);K.append(np.full(len(p),s))
    write(name,np.concatenate(P),np.concatenate(N),np.concatenate(U),np.concatenate(K));parts[name]=dict(folder=D,mats=mats,**kw)
def bx(c,s,b=.004): return solid(box(c,s),'b',b,2)
def tb(a,b,r,k=10): return solid(tube(a,b,r,k),'t')
def arc(c,r0,a0,a1,r,k=6):
    q=[(c[0]+r0*np.cos(a),0,c[1]+r0*np.sin(a)) for a in np.linspace(a0,a1,k)];return [tb(a,b,r) for a,b in zip(q,q[1:])]
def fence():
    h=np.pi/2;x,z0,z1,c,r=.96,.17,1.08,.09,.0185;Q=[tb((-x+c,0,z1),(x-c,0,z1),r),tb((-x+c,0,z0),(x-c,0,z0),r),tb((-x,0,z0+c),(-x,0,z1-c),r),tb((x,0,z0+c),(x,0,z1-c),r)]
    for cx,cz,a in((x-c,z1-c,0),(-x+c,z1-c,h),(-x+c,z0+c,2*h),(x-c,z0+c,3*h)): Q+=arc((cx,cz),c,a,a+h,r)
    for u in np.linspace(-x+.12,x-.12,14): Q.append(tb((u,0,z0),(u,0,z1),.0075,8))
    for u in(-.66,.66): Q+=[bx((u,0,.012),(.055,.60,.014)),tb((u,0,.012),(u,0,z0),.0165)]+[tb((u,s*.26,.015),(u,s*.02,.20),.009,8) for s in(-1,1)]
    for u in(-x-.02,x+.02): Q+=[tb((u,-.012,.88),(u,-.012,.95),.012,8)]
    return [(0,q) for q in Q]
F=fence();add('E_Steel',F,[GALV])
def sheet(x0,x1,z0,z1,u0,u1,front,sag=.012):
    """Vinyl laced to the fence: bellies out a little between its ties. Reads left to right for someone on the track."""
    n=16;X=np.linspace(x0,x1,n+1);Z=np.linspace(z0,z1,7);P=[];U=[];N=[];y=lambda x,z:(-.030 if front else .030)*1+(-1 if front else 1)*sag*(np.sin(np.pi*4*(x-x0)/(x1-x0))**2)*np.sin(np.pi*(z-z0)/(z1-z0))
    for i in range(n):
        for j in range(6):
            q=[(X[i],Z[j]),(X[i+1],Z[j]),(X[i+1],Z[j+1]),(X[i],Z[j+1])];f=lambda p:(u0+(u1-u0)*((x1-p[0])/(x1-x0) if front else (p[0]-x0)/(x1-x0)),(p[1]-z0)/(z1-z0))
            for t in((0,1,2),(0,2,3)):
                P.append([(q[k][0],y(*q[k]),q[k][1]) for k in t]);U.append([f(q[k]) for k in t]);nn=[]
                for k in t: x,z=q[k];e=1e-3;s=-1 if front else 1;v=np.array([-(y(x+e,z)-y(x-e,z))/(2*e)*s,s,-(y(x,z+e)-y(x,z-e))/(2*e)*s]);nn.append(v/np.linalg.norm(v))
                N.append(nn)
    P,N,U=np.array(P,float),np.array(N),np.array(U,float);g=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]);k=(g*N[:,0]).sum(1)<0;P[k]=P[k][:,[0,2,1]];N[k]=N[k][:,[0,2,1]];U[k]=U[k][:,[0,2,1]];return P,N,U
for b in BANNERS:
    for k in range(3): add('E_Banner%s%d'%(b,k),F+[(1,sheet(-.99,.99,.20,1.06,k/3,(k+1)/3,True)),(2,sheet(-.99,.99,.20,1.06,0,1,False))],[GALV,dict(mi='Banner_'+b,tex='Banner_'+b,scalars=dict(RoughScale=.62)),VINYL])
def tyre(c,R=.225,r=.088,m=26,k=12):
    """A used kart and car tyre: square shoulders, hollow middle."""
    a=np.linspace(0,2*np.pi,m+1);b=np.linspace(0,2*np.pi,k+1);sq=lambda v,p:np.sign(v)*np.abs(v)**p;P=np.array([[[(R+r*1.05*sq(np.cos(j),.62))*np.cos(i),(R+r*1.05*sq(np.cos(j),.62))*np.sin(i),r*sq(np.sin(j),.62)] for j in b] for i in a])+np.array(c);bm=bmesh.new();V=[[bm.verts.new(P[i,j]) for j in range(k)] for i in range(m)]
    for i in range(m):
        for j in range(k): bm.faces.new((V[i][j],V[(i+1)%m][j],V[(i+1)%m][(j+1)%k],V[i][(j+1)%k]))
    return solid(bm,'t')
r=np.random.default_rng(5)
for name,alt in(('E_TyresRed',2),('E_TyresPlain',0)):
    Q=[]
    for i,x in enumerate((-.665,0,.665)):
        for z in range(4): Q.append(((1+(i+z)%2) if alt and True else 0,tyre((x+r.normal(0,.012),.06+r.normal(0,.014),.09+z*.178))))
    for i,x in enumerate((-.99,-.33,.33)):
        for z in range(4): Q.append((0,tyre((x+r.normal(0,.012),.60+r.normal(0,.014),.09+z*.178))))
    add(name,Q,[RUB,RW,RR])
# Low precast kerb, sloped towards the track, one metre white and one metre red.
def kerb(x0,x1): return solid(prism([(-.17,0),(-.17,.05),(.02,.21),(.16,.21),(.16,0)],x0,x1),'k',.012,2)
add('E_Kerb',[(0,kerb(-.995,-.005)),(1,kerb(.005,.995))],[KW,KR])
# Corner arrows: a board on two posts, facing -X so that drivers read it on the way in.
def board(name,flip):
    w,z0,z1=.62,.86,1.66;P=np.array([[[-.03,-w,z0],[-.03,w,z0],[-.03,w,z1]],[[-.03,-w,z0],[-.03,w,z1],[-.03,-w,z1]]]);U=np.array([[[0,0],[1,0],[1,1]],[[0,0],[1,1],[0,1]]],float)
    if flip: U[...,0]=1-U[...,0]
    N=np.tile([-1.,0,0],(2,3,1));g=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]);k=(g*N[:,0]).sum(1)<0;P[k]=P[k][:,[0,2,1]];U[k]=U[k][:,[0,2,1]]
    add(name,[(0,(P,N,U)),(1,bx((0,0,(z0+z1)/2),(.05,2*w+.02,z1-z0+.02)))]+[(1,bx((.035,s*.42,.80),(.05,.05,1.6))) for s in(-1,1)]+[(1,bx((.05,s*.42,.02),(.62,.09,.04))) for s in(-1,1)],[dict(mi='Arrow',tex='Arrow',scalars=dict(RoughScale=.5)),GALV])
board('E_ArrowR',False);board('E_ArrowL',True)
# Painted walls. Sixteen metres by nine; placed at whatever size the wall wants.
def mural(name):
    w,h=8.,4.5;P=np.array([[[-w,-.10,-h],[w,-.10,-h],[w,-.10,h]],[[-w,-.10,-h],[w,-.10,h],[-w,-.10,h]]]);U=np.array([[[1,0],[0,0],[0,1]],[[1,0],[0,1],[1,1]]],float);N=np.tile([0,-1.,0],(2,3,1));g=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]);k=(g*N[:,0]).sum(1)<0;P[k]=P[k][:,[0,2,1]];U[k]=U[k][:,[0,2,1]]
    add('Mural_'+name,[(0,(P,N,U)),(1,bx((0,0,0),(2*w+.24,.18,2*h+.24),.02))],[dict(mi='Mural_'+name,tex='Mural_'+name,scalars=dict(RoughScale=.78)),GALV])
for a in('Savta','Hummus','Cats'): mural(a)
# Road paint: beach names to read at speed, and the chequered line.
def ground(name,w,l,tex):
    n=8;P=[];U=[]
    for i in range(n):
        a,b=-l/2+l*i/n,-l/2+l*(i+1)/n;q=[(a,-w/2),(a,w/2),(b,w/2),(b,-w/2)]
        for t in((0,1,2),(0,2,3)): P.append([(*q[k],0) for k in t]);U.append([(q[k][1]/w+.5,q[k][0]/l+.5) for k in t])
    P,U=np.array(P,float),np.array(U,float);N=np.tile([0,0,1.],(len(P),3,1));g=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]);k=(g*N[:,0]).sum(1)<0;P[k]=P[k][:,[0,2,1]];U[k]=U[k][:,[0,2,1]]
    write(name,P,N,U);parts[name]=dict(folder=D,mats=[dict(mi=name,tex=tex,master='M_FloorPaint')],nanite=False)
for a in('Gordon','Frishman','Bograshov','Jerusalem','Banana','Clore'): ground('G_'+a,6.4,6.4,'Floor_'+a)
ground('G_Line',8.8,1.4,'Floor_Line');q_=np.indices((448,2816))//224;c_=((q_[0]+q_[1])%2).astype(float);save('T_Floor_Line_C',np.stack([c_]*3,-1))
z=512;y,x=np.mgrid[0:z,0:z]/z;v=(x*2.2-np.abs(y-.5)*1.1)%1.1;C_=np.where((v<.55)[...,None],np.array([.90,.90,.87]),np.array([.80,.07,.05]));C_*=(.94+.06*np.random.default_rng(3).random((z,z)))[...,None];save('T_Arrow_C',C_)
man=json.loads((OUT/'manifest.json').read_text());man['parts'].update(parts);(OUT/'manifest.json').write_text(json.dumps(man,indent=1));print('EDGES',len(parts))
