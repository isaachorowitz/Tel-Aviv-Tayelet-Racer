"""blender -b -P pavilions.py : low beach buildings. The city drew every footprint on the sand side as a small apartment block;
on the real seafront they are single-storey cafes, kiosks and marina sheds: white walls, glass fronts, a timber pergola toward the sea.
Every footprint west of the walk that no modelled landmark covers gets one, sized from its own outline."""
import sys,pathlib,json,glob;sys.path.insert(0,str(pathlib.Path(__file__).parent))
from shapes import *
from mathutils import Matrix,Vector
M='/Game/City/Materials/M_'
def paint(n,c,r=.7,metal=0): return dict(mi=n,vectors=dict(Tint=c),scalars=dict(RoughScale=r,Metal=metal))
WALLS=[paint('BeachWhite',(.76,.74,.69),.72),paint('BeachCream',(.68,.60,.47),.76),paint('BeachConcrete',(.42,.41,.39),.8)]
ACCENT=[paint('BeachTeal',(.03,.26,.29),.55),paint('BeachCoral',(.62,.13,.06),.55),paint('BeachNavy',(.02,.055,.14),.5),paint('BeachSun',(.70,.42,.05),.55),paint('BeachSage',(.17,.27,.17),.6)]
FRAME=paint('BeachFrame',(.045,.048,.05),.4,.6);INSIDE=paint('BeachInside',(.20,.13,.075),.8);WARM=dict(mi='BeachWarm',vectors=dict(Tint=(1.,.62,.30)),scalars=dict(RoughScale=.6,Glow=900.));UNIT=paint('BeachUnit',(.55,.55,.54),.5,.4)
TIMBER='/Game/City/FrishmanArt/M_Wood';GLASS=M+'Glass'
S=json.load(open(ROOT/'world/race/seafront.json'));P=np.c_[S['x'],S['y']];T=np.gradient(P,axis=0);T/=np.linalg.norm(T,axis=1)[:,None];N=np.c_[-T[:,1],T[:,0]];D=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]
CO=[(np.c_[c['x'],c['y']],np.array(c['w'])) for c in json.load(open(ROOT/'world/race/courses.json'))]
ZS=np.array(S['z'])
def flat(x,y,z):
    """Same rule as seaside.settle: no false ridge between the walk and the marina."""
    q=np.array([x,y]);i=int(((P-q)**2).sum(1).argmin());o=float((q-P[i])@N[i]);z=float(z);return min(z,float(ZS[i])+.05) if 5.5<o<95 and 15<D[i]<1010 and z<ZS[i]+7 else z
low=np.load(ROOT/'world/raster.npz')['low']
def ground(x,y): return flat(x,y,low[int((y+1640)/.25),int((x+1320)/.25)])
taken=set()
for k in('north','south','places'):
    for r in json.load(open(ROOT/('world/race/landmarks/%s.json'%k))): taken|=set(r['replaces'])
def rect(p):
    """Smallest box round the outline: centre, two half sizes, angle."""
    best=None;e=np.roll(p,-1,0)-p
    for a in np.arctan2(e[:,1],e[:,0]):
        c,s=np.cos(a),np.sin(a);q=p@np.array([[c,-s],[s,c]]);lo,hi=q.min(0),q.max(0);A=np.prod(hi-lo)
        if best is None or A<best[0]: m=(lo+hi)/2;best=(A,m@np.array([[c,s],[-s,c]]),(hi-lo)/2,a)
    return best[1:]
def bx(c,s,b=.01): return solid(box(c,s),'b',b,1)
def model(name,L,W,H,seed,porch):
    """x runs along the beach, +y looks at the sea."""
    r=np.random.default_rng(seed);Q=[];wall,acc,frame,ins,warm,glass,timber,unit=range(8);t=.24
    Q+=[(wall,bx((0,0,-.68),(L+.5,W+.5,1.6),.02)),(wall,bx((0,0,H+.12),(L+1.5,W+1.6,.24),.03)),(wall,bx((0,0,H+.42),(L-.2,W-.2,.4),.03)),(ins,bx((0,0,.13),(L-.3,W-.3,.02),0)),(ins,bx((0,0,H-.03),(L-.3,W-.3,.04),0))]
    # Solid ends, a solid core, glass on the sea side and on most of the walk side.
    for s in(-1,1): Q.append((wall,bx((s*(L/2-t/2),0,H/2),(t,W,H),.02)))
    core=min(L*.45,7.);cx=(L/2-core/2-t)*(1 if r.random()<.5 else -1)
    Q+=[(ins,bx((cx,-W*.12,H/2),(core,W*.5,H-.1),.01)),(wall,bx((cx,-W/2+t/2,H/2),(core,t,H),.02))]
    for x in np.arange(cx-core/2+.08,cx+core/2,.17): Q.append((timber,bx((x,-W/2-.03,H/2),(.09,.05,H-.1),.004)))
    aw=min(L*.5,9.);ax=-cx*.7;Q+=[(acc,solid(prism([(-W/2-.1,2.75),(-W/2-1.7,2.32),(-W/2-1.7,2.25),(-W/2-.1,2.67)],ax-aw/2,ax+aw/2),'aw')),(acc,bx((ax,-W/2-1.7,2.18),(aw,.02,.2),.003))]
    for x in(-L/2+.6,L/2-.6): Q+=[(unit,bx((x,-W/2-.75,.32),(.9,.45,.62),.03))]
    for y,x0,x1 in((W/2-.1,-L/2+t,L/2-t),(-W/2+.1,-L/2+t if cx>0 else cx+core/2,cx-core/2 if cx>0 else L/2-t)):
        if x1-x0<.8: continue
        n=max(1,round((x1-x0)/1.7));xs=np.linspace(x0,x1,n+1);Q+=[(glass,bx(((x0+x1)/2,y,H/2),(x1-x0,.02,H-.2),0)),(frame,bx(((x0+x1)/2,y,H-.06),(x1-x0,.10,.12),.006)),(frame,bx(((x0+x1)/2,y,.18),(x1-x0,.10,.12),.006)),(frame,bx(((x0+x1)/2,y,2.35),(x1-x0,.07,.05),.004))]
        for x in xs: Q.append((frame,bx((x,y,H/2),(.055,.09,H),.004)))
    # Counter with a warm strip above it, seen through the glass.
    Q+=[(timber,bx((-cx*.5,-W*.12,.62),(min(L*.35,5.),.7,1.0),.02)),(warm,bx((-cx*.5,-W*.12,H-.35),(min(L*.35,5.),.12,.05),.01)),(warm,bx((cx,W*.14,H-.4),(core*.8,.05,.06),.01))]
    # Coloured fascia over the front and rear.
    Q+=[(acc,bx((0,W/2+.66,H+.12),(L+1.2,.08,.36),.01)),(acc,bx((0,-W/2-.82,H+.12),(L*.5,.05,.42),.01))]
    if porch:
        d=min(4.6,max(3.,W*.6));n=max(1,round((L+.8)/3.3));xs=np.linspace(-L/2-.2,L/2+.2,n+1);y1=W/2+.7+d
        Q.append((timber,bx((0,W/2+.4+d/2,-.42),(L+.9,d+.9,1.0),.01)))
        for x in xs: Q+=[(timber,bx((x,y1,1.45),(.14,.14,2.9),.01)),(timber,bx((x,W/2+.7+d/2,2.86),(.09,d+.4,.2),.008))]
        Q.append((timber,bx((0,y1,2.80),(L+.8,.12,.2),.008)))
        for y in np.arange(W/2+.95,y1+.1,.30): Q.append((timber,bx((0,y,2.99),(L+.9,.05,.09),.004)))
        # Tables and stools on the deck.
        for x in np.arange(-L/2+1.2,L/2-.9,2.7):
            y=W/2+1.1+r.uniform(.6,d-1.);Q+=[(acc,solid(tube((x,y,.8),(x,y,.84),.40,18),'t',.006,1)),(frame,solid(tube((x,y,.08),(x,y,.8),.03,8),'l'))]
            for a in r.uniform(0,6.28)+np.arange(3)*2.1: Q.append((timber,solid(tube((x+.72*np.cos(a),y+.72*np.sin(a),.08),(x+.72*np.cos(a),y+.72*np.sin(a),.52),.17,12),'s',.01,1)))
    for i in range(int(np.clip(L*W/45,1,5))): Q.append((unit,bx((r.uniform(-L*.38,L*.38),r.uniform(-W*.3,W*.3),H+.98),(.95,.42,.72),.03)))
    return Q
rows=[];skip=[];gen=[];seen=0
for f in sorted(glob.glob(str(ROOT/'world/chunks/*.json'))):
    for b in json.load(open(f))['buildings']:
        p=np.array(b['p']).reshape(-1,2);m=p.mean(0);i=int(np.argmin(((P-m)**2).sum(1)));o=float(((m-P[i])*N[i]).sum())
        if b['id'] in taken or not(0<o<140 and 20<D[i]<D[-1]-5) or b['style']=='rescue': continue
        if b['area']<20 or b['h']<2: skip.append(b['id']);continue
        c,h,a=rect(p);u=np.array([np.cos(a),np.sin(a)]);v=np.array([-u[1],u[0]])
        # Turn so that +y faces the sea.
        k=max(range(4),key=lambda j:float((np.array([-np.sin(a+j*np.pi/2),np.cos(a+j*np.pi/2)])*N[i]).sum()));a+=k*np.pi/2;L_,W_=(h*2)[::1 if k%2==0 else -1]
        L_,W_=max(L_-.4,3.4),max(W_-.4,3.);u=np.array([np.cos(a),np.sin(a)]);v=np.array([-u[1],u[0]])
        edge=[c+u*x+v*y for x in np.linspace(-L_/2,L_/2,13) for y in(-W_/2,W_/2)]+[c+u*x+v*y for x in(-L_/2,L_/2) for y in np.linspace(-W_/2,W_/2,9)]
        room=min(float((np.hypot(*(q-e).T)-w).min()) for q,w in CO for e in edge)
        if room<1.1: skip.append(b['id']);continue
        porch=True;far=[c+u*x+v*(W_/2+5.) for x in np.linspace(-L_/2,L_/2,9)];zf=[ground(*q) for q in far];g=[ground(*(c+(e-c)*1.12)) for e in edge];z=float(np.median(g))
        if min(float((np.hypot(*(q-e).T)-w).min()) for q,w in CO for e in far)<1. or min(zf)<z-2. or max(zf)>z+1.: porch=False
        # Most plots take one of the generated beach buildings; the rest keep the plain cafe, so the row is not all one kind.
        seen+=1;pick=None;ratio=L_/W_
        if L_>=13 and W_>=7 and ratio>1.1: pick=('R_Restaurant',(W_/13.,L_/22.,min(1.05,(W_/13.*L_/22.)**.5)))
        elif 42<L_*W_<330 and ratio<1.6 and seen%3: k_=min(L_,W_)/8.9*1.05;pick=('R_Thatch',(k_,k_,k_**.6))
        elif L_*W_<=62: k_=float(np.clip(min(L_,W_)/5.2,.8,1.15));pick=('R_Kiosk',(k_,k_,k_))
        elif ratio>=1.4 and W_<8: pick=('R_SurfHut',(L_/8.8,W_/5.1,(L_/8.8*W_/5.1)**.5))
        if pick and all(.55<q<1.75 for q in pick[1]) and seen%5:
            gen.append(dict(id=b['id'],mesh=pick[0],at=[round(float(q),2) for q in(*c,z)],yaw=round(float(np.degrees(a)+(0 if pick[0]=='R_SurfHut' else 90)),2),scale=[round(float(q),3) for q in pick[1]]));skip.append(b['id']);continue
        H=3.3 if b['area']<120 else 3.7 if b['area']<600 else 4.6;n='L_Beach_%02d'%len(rows);q=model(n,L_,W_,H,len(rows),porch);R=Matrix.Rotation(a,4,'Z');A=[[],[],[],[]]
        for s,ob in q:
            ob.data.transform(R);x,y,t=corners(ob,.4);A[0].append(x);A[1].append(y);A[2].append(t);A[3].append(np.full(len(x),s));bpy.data.objects.remove(ob)
        write(n,*[np.concatenate(x) for x in A]);k=len(rows);rows.append(dict(name=n,origin=[round(float(c[0]),2),round(float(c[1]),2),round(z,2)],replaces=[b['id']],mats=[WALLS[(k*7)%3 if k%4 else 0],ACCENT[k%5],FRAME,INSIDE,WARM,GLASS,TIMBER,UNIT]))
# ---- Gordon pool: a lap pool in a raised timber deck, cream square umbrellas, green banners on the fence, dark rail toward the walk.
def pool():
    i=int(np.argmin(np.abs(P[:,1]+1297)));L_,W_=43.,20.;pl,pw=34.,13.;c=P[i]+N[i]*37.5+T[i]*1.2;z=ground(*c)-.02;a=np.arctan2(N[i][1],N[i][0]);h=.52
    (ROOT/'world/race/pool.json').write_text(json.dumps(dict(c=[float(v) for v in c],a=float(a),half=[L_/2+.8,W_/2+.8])))
    deck,rim,water,rope,red,cloth,post,green,towel=range(9);Q=[]
    for y0,y1 in((-W_/2,-pw/2),(pw/2,W_/2)): Q.append((deck,bx((0,(y0+y1)/2,h/2-.4),(L_,y1-y0,h+.8),.02)))
    for x0,x1 in((-L_/2,-pl/2),(pl/2,L_/2)): Q.append((deck,bx(((x0+x1)/2,0,h/2-.4),(x1-x0,pw,h+.8),.02)))
    Q.append((water,bx((0,0,h-.17),(pl,pw,.02),0)))
    for y in(-pw/2,pw/2): Q.append((rim,bx((0,y,h-.03),(pl+.7,.36,.14),.02)))
    for x in(-pl/2,pl/2): Q.append((rim,bx((x,0,h-.03),(.36,pw+.7,.14),.02)))
    # Five ropes, six lanes: floats in blue and white, red at both ends.
    for k in range(5):
        y=(k-2)*pw/6
        for j in range(48):
            x=-pl/2+.45+j*(pl-.9)/47;Q.append((red if j<7 or j>40 else rope if j%2 else rim,solid(tube((x-.30,y,h-.13),(x+.30,y,h-.13),.075,8),'f')))
    r=np.random.default_rng(5)
    def shade(x,y,w=3.3):
        Q.append((post,solid(tube((x,y,h),(x,y,h+2.95),.045,8),'p')));Q.append((rim,bx((x,y,h+.05),(.8,.8,.1),.02)));bm=bmesh.new();t=bm.verts.new((x,y,h+3.05));e=[bm.verts.new((x+u*w/2,y+v*w/2,h+2.35)) for u,v in((-1,-1),(1,-1),(1,1),(-1,1))];f=[bm.verts.new(q.co-Vector((0,0,.16))) for q in e]
        for k in range(4): bm.faces.new((e[k],e[(k+1)%4],t));bm.faces.new((f[k],f[(k+1)%4],e[(k+1)%4],e[k]))
        bm.faces.new((t,e[1],e[0])) if False else None
        Q.append((cloth,solid(bm,'u')))
        bm=bmesh.new();t=bm.verts.new((x,y,h+3.0));e=[bm.verts.new((x+u*w/2,y+v*w/2,h+2.34)) for u,v in((-1,-1),(-1,1),(1,1),(1,-1))]
        for k in range(4): bm.faces.new((e[k],e[(k+1)%4],t))
        Q.append((cloth,flip(bm)))
    def flip(bm):
        m=bpy.data.meshes.new('i');bm.to_mesh(m);o=bpy.data.objects.new('i',m);bpy.context.scene.collection.objects.link(o);return o
    def lounger(x,y,s):
        Q.append((rim,bx((x,y,h+.30),(.62,1.35,.05),.01)))
        q=solid(prism([(-.68*s,.30),(-1.22*s,.72),(-1.25*s,.68),(-.68*s,.25)],-.31,.31),'b');q.data.transform(Matrix.Translation((x,y,h)));Q.append((towel if r.random()<.35 else rim,q))
        for u in(-.26,.26):
            for v in(-.55,.55): Q.append((post,bx((x+u,y+v,h+.15),(.035,.035,.3),0)))
    for y,s in((-W_/2+1.75,1),(W_/2-1.75,-1)):
        for x in np.arange(-L_/2+3,L_/2-2,5.1): shade(x,y+.35*s)
        for x in np.arange(-L_/2+1.6,L_/2-1.2,1.28):
            if r.random()<.80: lounger(x,y+.25*s,s)
    # Fence: green banners on the three far sides, a dark open rail toward the walk.
    for y in(-W_/2+.06,W_/2-.06):
        Q.append((green,bx((3,y,h+.62),(L_-6,.02,.95),0)));Q.append((post,bx((0,y,h+1.32),(L_,.05,.05),0)))
        for x in np.linspace(-L_/2+.05,L_/2-.05,20): Q.append((post,bx((x,y,h+.68),(.055,.055,1.36),0)))
    Q.append((green,bx((L_/2-.06,0,h+.62),(.02,W_,.95),0)))
    for x in(-L_/2+.06,L_/2-.06):
        for zz in(.45,.88,1.32): Q.append((post,bx((x,0,h+zz),(.045,W_,.045),0)))
        for y in np.linspace(-W_/2+.05,W_/2-.05,10): Q.append((post,bx((x,y,h+.68),(.055,.055,1.36),0)))
    for k in range(3): Q.append((deck,bx((-L_/2-.25-.3*k,0,h-.13*(k+1)-.4),(.32,5,.8),.01)))
    R=Matrix.Rotation(a,4,'Z');A=[[],[],[],[]]
    for s,ob in Q:
        ob.data.transform(R);x,y,t=corners(ob,.4);A[0].append(x);A[1].append(y);A[2].append(t);A[3].append(np.full(len(x),s));bpy.data.objects.remove(ob)
    write('L_GordonPool',*[np.concatenate(x) for x in A])
    return dict(name='L_GordonPool',origin=[round(float(c[0]),2),round(float(c[1]),2),round(z,2)],replaces=[],mats=[TIMBER,paint('PoolRim',(.72,.71,.67),.6),'/Game/Race/Materials/M_Pool',paint('PoolRope',(.02,.07,.32),.4),paint('PoolRed',(.55,.03,.02),.4),paint('PoolCloth',(.74,.68,.56),.85),paint('PoolPost',(.05,.055,.06),.45,.5),paint('PoolGreen',(.03,.30,.06),.7),paint('PoolTowel',(.50,.05,.05),.9)])
rows.append(pool());pq=json.load(open(ROOT/'world/race/pool.json'));ca,sa=np.cos(pq['a']),np.sin(pq['a'])
def inpool(x,y,m=0): x,y=x-pq['c'][0],y-pq['c'][1];return abs(x*ca+y*sa)<pq['half'][0]+m and abs(-x*sa+y*ca)<pq['half'][1]+m
print('POOL',pq,'took the place of',[g['id'] for g in gen if inpool(*g['at'][:2],3)]);gen=[g for g in gen if not inpool(*g['at'][:2],3)]
if rows: rows[0]['replaces']+=skip
(ROOT/'world/race/beach_props.json').write_text(json.dumps(gen));print('BEACH_GEN',len(gen),{m:sum(g['mesh']==m for g in gen) for m in {g['mesh'] for g in gen}})
(ROOT/'world/race/landmarks/beach.json').write_text(json.dumps(rows,indent=1));print('BEACH_DONE',len(rows),'removed',len(skip),[(r['name'],r['origin']) for r in rows[:6]])
