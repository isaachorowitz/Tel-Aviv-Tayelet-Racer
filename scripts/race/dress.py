"""Where everything trackside stands. In: courses, track rails, raster. Out: world/race/dress.json and place names in courses.json.
Tag Only_<course> marks things shown for one course; Dress is always there."""
import json,math,pathlib,sys,numpy as np
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from seaside import settle
R=pathlib.Path(__file__).resolve().parents[2];rng=np.random.default_rng(7)
p=R/'world/race/courses.json';CS=json.load(open(p));T=json.load(open(R/'world/race/track.json'))
from signs_list import BOARD
Z=np.load(R/'world/raster.npz');top=Z['top'];mat=Z['mat'];M=[None]+list(Z['mats']);X0,Z0,S=-1320.,-1640.,.25
def at(x,y): 
    i,j=int((x-X0)/S),int((y-Z0)/S);return (float(settle(x,y,top[j,i])),M[mat[j,i]]) if 0<=i<top.shape[1] and 0<=j<top.shape[0] else (-99.,None)
class Line:
    def __init__(s,c):
        s.P=np.c_[c['x'],c['y'],c['z']].astype(float);s.w=np.array(c['w']);s.s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(s.P,axis=0),axis=1))];t=np.gradient(s.P[:,:2],axis=0);t/=np.linalg.norm(t,axis=1)[:,None];s.t=t
        h=np.unwrap(np.arctan2(t[:,1],t[:,0]));k=np.gradient(h,s.s);s.k=np.convolve(np.pad(k,4,'edge'),np.ones(9)/9,'valid')
    def f(s,a):
        i=lambda v:np.interp(a,s.s,v);t=np.array([i(s.t[:,0]),i(s.t[:,1])]);t/=np.linalg.norm(t);return np.array([i(s.P[:,k]) for k in range(3)]),t,np.array([-t[1],t[0]]),float(i(s.w)),float(i(s.k))
L={c['id']:Line(c) for c in CS}
from scipy.spatial import cKDTree
def dense(l): a=np.arange(0,l.s[-1],.5);return np.c_[np.interp(a,l.s,l.P[:,0]),np.interp(a,l.s,l.P[:,1])]
ALL=cKDTree(np.concatenate([dense(l) for l in L.values()]))
out={}
def put(mesh,tag,x,y,z,yaw,pitch=0,scale=1,cull=500): out.setdefault((mesh,tag,cull),[]).append([round(float(v),3) for v in(x,y,z,yaw,pitch,*(scale if isinstance(scale,(list,tuple)) else (scale,)))])
PLACES=[(-1420,'Carlton Hotel',None),(-1300,'Atarim Square',None),(-1010,'Gordon Beach','Arch_Gordon'),(-640,'Frishman Beach','Arch_Frishman'),(-330,'Bograshov Beach','Arch_Bograshov'),(-40,'Jerusalem Beach','Arch_Jerusalem'),(360,'Banana Beach','Arch_Banana'),(660,'Aviv Beach',None),(900,'Charles Clore Park','Arch_Clore'),(1560,'Etzel House',None)]
for c in CS:
    l=L[c['id']];tag='Only_'+c['id']
    # What lines the course. Bends: red tyres outside, red and white blocks inside, arrow boards to read on the way in.
    # Straights: see-through steel fence towards the sea, with three long stretches of nothing but a low kerb; banners, blocks and fence by turns towards the town.
    RL_=T['rails'][c['id']];SM=l.s[-1];low=[(f*SM-62,f*SM+62) for f in(.235,.505,.775)];tree=cKDTree(l.P[:,:2]);run=0;last=None
    for x,y,z,yaw,pit in RL_:
        i=int(tree.query((x,y))[1]);s=float(l.s[i]);n_=np.array([-l.t[i,1],l.t[i,0]]);sd=1 if (np.array([x,y])-l.P[i,:2])@n_>0 else -1;w_=l.k[max(i-5,0):i+6];bend=np.abs(w_).max()>1/42.;kk=float(w_[np.abs(w_).argmax()]);blk=int(s//72);j=int(s//2)
        if bend: kind='tyre' if sd==-np.sign(kk) else 'red'
        elif s<64 or s>SM-52: kind='steel' if sd>0 else 'banner'
        elif sd>0: kind='kerb' if any(u<s<v for u,v in low) else 'block' if blk%5==3 else 'steel'
        else: kind=('banner','block','banner','steel')[blk%4]
        if (kind,sd,blk)!=last: run=0;last=(kind,sd,blk)
        if kind=='banner': b_=('Tayelet','Yalla','Sababa','Balagan')[(blk//2)%4] if s>=64 else 'Tayelet';n='E_Banner%s%d'%(b_,2-run%3 if sd>0 else run%3)
        else: n=dict(tyre='E_TyresRed',steel='E_Steel',kerb='E_Kerb').get(kind) or ('Barrier_White' if j%4<2 else 'Barrier_Red' if kind=='red' else 'Barrier_Blue')
        run+=1;put(n,tag,x,y,z,yaw,pit,cull=260 if n.startswith('E_St') else 500)
    s=30.
    while s<SM-30:
        q,t,n,w,kk=l.f(s)
        if abs(kk)>1/42.:
            sd=-np.sign(kk);e=q[:2]+n*sd*(w+1.75);h,m=at(*e)
            if abs(h-q[2])<.5 and h>-50: put('E_ArrowR' if kk>0 else 'E_ArrowL',tag,*e,max(h,q[2]-.05),math.degrees(math.atan2(t[1],t[0]))-sd*32,cull=420)
            s+=5.5
        else: s+=1.5
    def arch(name,s):
        q,t,n,w,_=l.f(s);y=math.degrees(math.atan2(t[1],t[0]))
        for m in(name,'ArchTruss'): put(m,tag,*q,y,cull=900)
    arch('Arch_Start',36.);arch('Arch_Finish',l.s[-1]-26.)
    def paint(mesh,s):
        a,q,b_=[l.f(s+d)[0] for d in(-2.5,0,2.5)];t=b_-a;put(mesh,tag,q[0],q[1],max(q[2],(a[2]+b_[2])/2)+.022,math.degrees(math.atan2(t[1],t[0])),math.degrees(math.atan2(t[2],np.hypot(t[0],t[1]))),cull=220)
    paint('G_Line',36.);paint('G_Line',l.s[-1]-26.)
    # A tyre wall closes the road at the very end, with the course banner behind it.
    q,t,n,w,_=l.f(l.s[-1]-.6);y=math.degrees(math.atan2(t[1],t[0]))-90
    for i,o in enumerate(np.arange(-w+.6,w+.2,2.)): put('E_TyresRed',tag,*(q[:2]+n*o),q[2],y);put('E_BannerTayelet%d'%(i%3),tag,*(q[:2]+n*o+t*1.3),q[2]+.02,y)
    c['places']=[]
    for z,name,a in PLACES:
        i=np.flatnonzero(l.P[:,1]>=z);
        if not len(i): continue
        s=float(l.s[i[0]]);c['places'].append([round(s,1),name])
        if a and 60<s<l.s[-1]-60:
            # Slide the arch to a straight bit nearby.
            best=min(np.arange(s-30,s+31,5),key=lambda v:abs(l.f(v)[4])*60+abs(v-s)/60);arch(a,float(best));paint('G_'+a[5:],float(best)+11.)
    # Sponsor boards on the town side, where they never hide the sea, on ground that is actually there.
    k=0
    for s in np.arange(58,l.s[-1]-60,52):
        q,t,n,w,_=l.f(s);e=q[:2]-n*(w+1.15);h,m=at(*e)
        if abs(h-q[2])>.5: continue
        put(BOARD[k%len(BOARD)],tag,*e,q[2] if abs(h-q[2])<.12 else h,math.degrees(math.atan2(t[1],t[0]))+180+9,cull=350);put('BoardFrame',tag,*e,q[2] if abs(h-q[2])<.12 else h,math.degrees(math.atan2(t[1],t[0]))+180+9,cull=350);k+=1
json.dump(CS,open(p,'w'));json.dump(CS,open(R/'unreal/Content/Survey/courses.json','w'))
# Generated buildings: the front rows along the road, and the bars, cafes and huts on the sand side.
gen=json.load(open(R/'world/race/landmarks/frontage.json'))['rows'];sea=json.load(open(R/'world/race/beach_props.json'))
for g in gen: put(g['mesh'],'City',*g['at'],g['yaw'],0,g['scale'],cull=6000)
for g in sea: put(g['mesh'],'City',*g['at'],g['yaw'],0,g['scale'],cull=2500)
# Jokes painted as big as buildings, on walls that would otherwise be blank. The mesh is 16 by 9 metres.
for m,x,y,z_,yw,k_ in(('Mural_Savta',-20.3,-1354.0,32.,17.5,1.9),('Mural_Hummus',-39.3,-1090.8,27.,15.7,1.3),('Mural_Cats',-642.3,698.45,18.,-66.46,1.45),('Mural_Hummus',-583.4,511.0,at(-583.4,505.)[0]+3.75,18.4,.70)): put(m,'City',x,y,z_,yw,0,k_,cull=6000)
print('buildings',len(gen),'beach buildings',len(sea))
# Street life along the promenade. Everything keeps clear of all three corridors and of each other.
b=Line(json.load(open(R/'world/race/seafront.json')));used=[]   # the seafront itself, which the chicanes swing away from
flat=('Paving','Wave','Slab','Terrazzo','Boardwalk','Wood','Cycle','Plaza')
def spot(s,lo,hi,sd,need,mats=None):
    q,t,n,w,_=b.f(s)
    for o in np.linspace(lo,hi,9):
        e=q[:2]+n*sd*(w+o);h,m=at(*e)
        if h<-50 or abs(h-q[2])>1.2 or ALL.query(e)[0]<5.2+need*.5 or (mats and m not in mats): continue
        ring=[at(e[0]+need*.5*math.cos(a),e[1]+need*.5*math.sin(a))[0] for a in np.linspace(0,6.28,8,endpoint=False)]
        if max(ring)-min(ring)>.16 or any((e[0]-u)**2+(e[1]-v)**2<(need*.5+r)**2 for u,v,r in used): continue
        used.append((*e,need*.5));return e,h,math.degrees(math.atan2(t[1],t[0]))
    return None
def scatter(mesh,gap,start,sides,lo,hi,need,face=0,jit=20,scale=1,cull=260,mats=None):
    n=0
    for i,s in enumerate(np.arange(start,b.s[-1]-30,gap)):
        for sd in sides:
            r=spot(s+rng.uniform(-6,6),lo,hi,sd,need,mats)
            if r: e,h,y=r;put(mesh,'Dress',*e,h,(y+90 if sd<0 else y-90)+face+rng.uniform(-jit,jit),0,scale*rng.uniform(.97,1.03),cull);n+=1;break
    return n
print('mats',[m for m in M if m]);print({m:scatter(m,*a) for m,a in dict(D_JuiceKiosk=(430,150,(-1,1),1.6,9,3.),D_CornCart=(390,90,(-1,1),1.3,8,1.9),D_IceCreamTrike=(410,260,(1,-1),1.3,8,2.2),D_Backgammon=(120,70,(-1,1),1.5,9,2.2),D_Scooter=(46,40,(-1,1),1.2,9,1.),D_Watermelon=(210,120,(1,-1),1.4,10,.9),D_CatGinger=(150,60,(-1,1),1.0,8,.6),D_CatLounge=(170,140,(1,-1),1.0,8,.8)).items()})
# ---- The promenade's own furniture, in the order the photographs show it: road, palms, lamps, walk, rail, steps, sand.
def off(s,o): q,t,n,w,k=b.f(s);e=q[:2]+n*o;h,m=at(*e);return e,h,m,q,math.degrees(math.atan2(t[1],t[0])),w,k
def free(e,r): return not any((e[0]-u)**2+(e[1]-v)**2<(r+q)**2 for u,v,q in used)
def clear(e,m=5.35): return ALL.query(e)[0]>=m
END=b.s[-1];zs=lambda s:float(np.interp(s,b.s,b.P[:,1]))
# Rail at the top of the steps: eleven bays, then an opening wide enough for a crowd to come up from the sand.
i=0;s=300.;rails=0
while s<END-40:
    e,h,m,q,y,w,k=off(s,w0:=5.62);drop=q[2]-min(off(s,o)[1] for o in(7.5,8.5,10.))
    if zs(s)<690 and drop>.38 and clear(e,5.5) and not -690<zs(s)<-640 and i%15<11 and abs(k)<1/25.: put('S_Rail','Dress',*e,q[2],y,cull=320);rails+=1
    i+=1;s+=3.0/(1-k*w0)
# The palm row between the road and the walk: the survey has gaps where every photograph shows a tall palm each ten metres.
PALMS=[r[1:3] for c in json.load(open(R/'world/race/level.json'))['cells'] for r in c['instances'] if r[0]=='Palm'];nt=0
for s in np.arange(330,END-60,5.):
    if not -1120<zs(s)<700: continue
    for o in(-5.85,-6.3,-6.9,-7.6,-8.4):
        e,h,m,q,y,w,k=off(s,o)
        if m in('Asphalt','Cycle',None) or abs(h-q[2])>.5 or not clear(e,5.55) or not free(e,.45) or min(math.hypot(e[0]-u,e[1]-v) for u,v in PALMS)<6.8: continue
        a=int(rng.integers(5));z=[float(rng.uniform(.86,.98)),float(rng.uniform(.86,.98)),float(rng.uniform(.98,1.28))];PALMS.append(e);used.append((*e,.45));nt+=1
        turn=float(rng.uniform(0,360))
        for part in('F_Trunk%d','F_Palm%d'): put(part%a,'Dress',*e,h-.05,turn,0,z,cull=700)
        break
print('palms added',nt)
# Lamps on the town side, T lamps along the road, dome lamps in the park.
nl=0
for s in np.arange(24,END-20,27.):
    for o in(-5.75,-6.2,-6.8,5.9,6.6):
        e,h,m,q,y,w,k=off(s,o)
        if m in('Asphalt','Cycle') or abs(h-q[2])>.5 or not clear(e,5.5) or not free(e,.5): continue
        put('S_DomeLamp' if zs(s)>820 else 'S_Lamp','Dress',*e,h,y,cull=900);used.append((*e,.3));nl+=1;break
r=L['street'];nr=0
for s in np.arange(30,r.s[-1]-20,34.):
    q,t,n,w,k=r.f(s)
    for o in(-(w+1.0),-(w+1.6),w+1.0,w+1.6,w+2.4):
        e=q[:2]+n*o;h,m=at(*e)
        if abs(h-q[2])>.6 or not clear(e,w+.75) or not free(e,.5): continue
        put('S_RoadLamp','Dress',*e,h,math.degrees(math.atan2(t[1],t[0])),cull=1000);used.append((*e,.3));nr+=1;break
# Pergolas over the walk, in runs of two or three as at Trumpeldor and Jerusalem beach.
np_=0
for z0,c in((-1010,2),(-900,2),(-520,2),(-330,3),(-165,3),(-70,3),(110,2),(330,2),(470,2)):
    s0=float(b.s[np.flatnonzero(b.P[:,1]>=z0)[0]])
    for j in range(c):
        s=s0+j*20.4;q,t,n,w,k=b.f(s);y=math.degrees(math.atan2(t[1],t[0]));P=[b.f(s+d)[0] for d in(-9,0,9)];posts=[q[:2]+t*x+n*sd*5.95 for x in(-8.6,-2.9,2.9,8.6) for sd in(-1,1)]
        if abs(k)>1/160. or max(abs(p[2]-q[2]) for p in P)>.25 or min(ALL.query(p)[0] for p in posts)<5.3 or max(at(*p)[0]-q[2] for p in posts)>2.5: continue
        pit=math.degrees(math.atan2(P[2][2]-P[0][2],18.));put('S_PergolaWide','Dress',*q,y,pit,cull=1400);np_+=1
        for p in posts: used.append((*p,.3))
# Benches, racks with electric bikes, bollards, disc parasols, totems, fitness stations, bar tables.
def line(mesh,z0,n,gap,o,turn=0,r=.6,cull=260,tol=.45,jit=0):
    s=float(b.s[np.flatnonzero(b.P[:,1]>=z0)[0]]);c=0
    for j in range(n):
        for oo in(o,o*1.12,o*1.25,o*1.45):
            e,h,m,q,y,w,k=off(s+j*gap,oo)
            if m=='Asphalt' or abs(h-q[2])>tol or not clear(e,5.3+r*.4) or not free(e,r): continue
            put(mesh,'Dress',*e,h,y+turn+rng.uniform(-jit,jit),cull=cull);used.append((*e,r));c+=1;break
    return c
cnt={}
for z0 in range(-1080,640,85):
    cnt['bench']=cnt.get('bench',0)+line('S_Bench',z0,3,3.4,-6.1);cnt['rack']=cnt.get('rack',0)+line('S_BikeRack',z0+32,5,1.1,-6.2,90,.3)
    cnt['bike']=cnt.get('bike',0)+line('B_Ebike',z0+41,3,1.5,-6.5,70,.5,jit=10);cnt['disc']=cnt.get('disc',0)+line('S_Disc',z0+55,4,3.1,-7.4,0,1.2)
def near(mesh,z0,r,cull,offs,spread=60,need=5.6,tol=.7,turn=0,bad=('Asphalt','Cycle')):
    # The first clear spot walking outward from a place along the route.
    s0=float(b.s[np.flatnonzero(b.P[:,1]>=z0)[0]])
    for d in sorted(np.arange(-spread,spread+.1,3.),key=abs):
        for o in offs:
            e,h,m,q,y,w,k=off(s0+d,o)
            if m in bad or abs(h-q[2])>tol or not clear(e,need) or not free(e,r): continue
            put(mesh,'Dress',*e,h,y+turn,cull=cull);used.append((*e,r));return 1
    return 0
for z0,n in((-1040,'Gordon'),(-655,'Frishman'),(-345,'Bograshov'),(-60,'Jerusalem'),(170,'Geula'),(345,'Banana'),(880,'Clore')): cnt['totem']=cnt.get('totem',0)+near('Totem_'+n,z0,.4,420,(-5.9,-6.4,-7.2,5.9,6.6,7.6,-8.5,9.))
for z0 in(-1020,-960,-640,-600,-420,-100,60,200,340,365,520): cnt['bar']=cnt.get('bar',0)+near('B_BarSet',z0,1.4,260,(-7.2,-8.4,-9.6,7.4,8.8,-11),spread=36,need=6.6)
# Charles Clore Park: boulders in groups on the grass, low limestone walls.
g=0
for s in np.arange(float(b.s[np.flatnonzero(b.P[:,1]>=850)[0]]),END-30,19.):
    for sd in(-1,1):
        if rng.random()<.35: continue
        o=sd*rng.uniform(7.2,17.);e,h,m,q,y,w,k=off(s+rng.uniform(-6,6),o)
        if abs(h-q[2])>1.6 or not clear(e,6.4) or not free(e,1.6) or m not in('Grass','Sand','Paving'): continue
        for j in range(int(rng.integers(1,4))):
            p=e+rng.normal(0,1.1,2)*(j>0);hh=at(*p)[0]
            if abs(hh-h)<.6 and clear(p,6.2): put('S_Boulder%d'%rng.integers(4),'Dress',*p,hh-.05,rng.uniform(0,360),0,rng.uniform(.45,1.25)*(1 if j==0 else .6),cull=520);g+=1
        used.append((*e,2.))
for z0,n in((960,8),(1110,9),(1290,7)): cnt['wall']=cnt.get('wall',0)+line('S_StoneWall',z0,n,4.,-6.6,0,.6,420,.8)
cnt['fit']=sum(line('B_Fitness',z,1,1,-8.6,20,2.6,420,.8) for z in(-960,-430,980,1180))
# The park's slanted masts, block benches, and the dark square shelters on its beach. Pedal boats pulled up near the waterline.
cnt['mast']=sum(near('S_Masts',z,3.,1500,(-13,-15,-17,-20,12,14),spread=60,need=10.,tol=1.6,turn=t) for z,t in((985,8),(1180,-12),(1330,4)))
for z0 in(905,1010,1085,1160,1235,1300,1375): cnt['block']=cnt.get('block',0)+near('S_BlockBench',z0,1.,320,(-6.5,-7.4,-8.6,6.6,7.6),spread=30,need=6.2,tol=.8)
def shore(mesh,z0,lo,hi,n,gap,turn,r,cull,mats=('Sand',),o0=14):
    s0=float(b.s[np.flatnonzero(b.P[:,1]>=z0)[0]]);c=0
    for j in range(n):
        hit=[o for o in np.arange(o0,110,.75) if (lambda v:v[2] in mats and lo<v[1]<hi)(off(s0+j*gap,o))]
        if hit:
            e,h,m,q,y,w,k=off(s0+j*gap,hit[len(hit)//2])
            if free(e,r): put(mesh,'Dress',*e,h,y+turn+rng.uniform(-9,9),cull=cull);used.append((*e,r));c+=1
    return c
cnt['boat']=sum(shore('B_PedalBoat',z,.35,.95,5,3.1,90,1.2,500) for z in(-985,-560,-120,300))
cnt['shade']=sum(shore('S_CloreShade',z,.55,1.3,7,7.,0,2.4,900,('Plaster','Grass','Sand'),9) for z in(1040,1210))
print('rails',rails,'lamps',nl,'road lamps',nr,'pergolas',np_,'boulders',g,cnt)
# ---- People. Those at the fence watch and cheer; everyone else is out for a walk. The same person never turns up twice in one view.
FANS=[('Fan_%s_%s'%(a,b_),a) for a in('Linen','Swimmer','Jogger','Tourist','Retiree') for b_ in('Cheer','Clap','Film','Fist')]
KEEN=[('P_'+a,a) for a in('CheerYellow','ClapBlack','ShoutGreen','FistOrange','Filming','ArmsFolded','HandsBack','IceCream','Falafel')];seen={};nc={}
def pick(pool,e,near):
    """Someone who is not already standing close by. Pool rows: mesh, person."""
    o=[(m,w) for m,w in pool if all((e[0]-x)**2+(e[1]-y)**2>near**2 for x,y in seen.get(w,()))]
    if not o: return None
    m,w=o[int(rng.integers(len(o)))];seen.setdefault(w,[]).append(tuple(e));return m
def level(e,r=.2):
    v=[at(e[0]+r*x,e[1]+r*y_)[0] for x,y_ in((1,0),(-1,0),(0,1),(0,-1))];return max(v)-min(v)<.12
def people(cid,tag,rate,sides=(-1,1),lo=1.15,hi=3.4):
    l=L[cid];hot=[36.,l.s[-1]-26.]+[p[0] for p in next(c for c in CS if c['id']==cid)['places']];s=16.;c=0
    while s<l.s[-1]-8:
        near=min(abs(s-h) for h in hot);dens=rate*(.16+1.9*math.exp(-(near/30.)**2)+.35*max(0,math.sin(s*.021+1.)));s+=rng.exponential(1/max(dens,.02))
        if s>l.s[-1]-6: break
        q,t,n,w,_=l.f(s);sd=int(rng.choice(sides));o=w+lo+min(rng.exponential(.75),hi);e=q[:2]+n*sd*o;h,m=at(*e)
        if h<-50 or not -.40<h-q[2]<.7 or m in('Grass',) and rng.random()<.3 or not clear(e,w+.95) or not free(e,.36) or not level(e): continue
        who=pick(FANS+KEEN*2,e,24)
        if not who: continue
        face=math.degrees(math.atan2(-n[1]*sd,-n[0]*sd))+rng.normal(0,16)-sd*12;put(who,tag,*e,h,face,0,rng.uniform(.95,1.05),cull=280);used.append((*e,.32));c+=1
    return c
nc['boardwalk']=people('boardwalk','Dress',.62);nc['street']=people('street','Dress',.34)
# Marshals with yellow flags on the outside of the hard bends.
def marshals(cid):
    l=L[cid];s=40.;c=0
    while s<l.s[-1]-40:
        q,t,n,w,kk=l.f(s)
        if abs(kk)>1/42.:
            sd=-np.sign(kk);e=q[:2]+n*sd*(w+2.7);h,m=at(*e)
            if abs(h-q[2])<.6 and clear(e,w+1.) and free(e,.5) and all((e[0]-x)**2+(e[1]-y)**2>70**2 for x,y in seen.get('Marshal',())): put('P_Marshal','Dress',*e,h,math.degrees(math.atan2(-t[1],-t[0]))+sd*30,cull=320);used.append((*e,.5));seen.setdefault('Marshal',[]).append(tuple(e));c+=1
            s+=12
        else: s+=2.
    return c
nc['marshal']=sum(marshals(k) for k in('boardwalk','street'))
# Walkers, talkers and riders along the promenade and the paths behind it. Movers face along the walk.
MOVE=[('P_'+a,a) for a in('PhoneWalk','DogMan','Stroller','Couple','Jogger','DogWalker','Bicycle','Escooter')];TALK=[('P_'+a,a) for a in('Friends','Argue','IceCream','Falafel','HandsBack','ArmsFolded')];nc['walk']=nc['talk']=0
for s in np.arange(20,END-14,4.2):
    s+=rng.uniform(-1.6,1.6)
    if rng.random()<.16: continue
    mv=rng.random()<.62
    for o in rng.permutation([-6.6,-7.4,-8.4,-9.6,-11.,6.6,7.4,8.6,10.,12.])[:6]:
        e,h,m,q,y,w,k=off(s,float(o))
        if m not in flat or abs(h-q[2])>1.5 or not clear(e,6.0) or not free(e,.75) or not level(e,.45): continue
        who=pick(MOVE if mv else TALK,e,52)
        if not who: break
        put(who,'Dress',*e,h,(y+180*int(rng.integers(2))+rng.normal(0,9)) if mv else rng.uniform(0,360),0,rng.uniform(.96,1.04),cull=300);used.append((*e,.8));nc['walk' if mv else 'talk']+=1;break
for z0 in(-1010,-330,1000): nc['dance']=nc.get('dance',0)+near('P_Dancers',z0,1.2,320,(-7.4,-8.6,7.6,9.,-10.),spread=50,need=6.4,turn=float(rng.uniform(0,360)))
# Somebody on about half of the benches, looking out to sea.
nc['bench']=0
for r in out.get(('S_Bench','Dress',next(k[2] for k in out if k[0]=='S_Bench')),[]):
    if rng.random()>.55: continue
    who=pick([('P_BenchWoman','BenchWoman'),('P_BenchMan','BenchMan')],r[:2],38)
    if who: a_=math.radians(r[3]);g_=rng.choice([-.5,.5]);put(who,'Dress',r[0]+math.cos(a_)*g_-math.sin(a_)*.10,r[1]+math.sin(a_)*g_+math.cos(a_)*.10,r[2]-.01,r[3]+90,cull=300);nc['bench']+=1
for r in out.get(('S_BlockBench','Dress',320),[]):
    who=pick([('P_WallPair','WallPair')],r[:2],90)
    if who: put(who,'Dress',*r[:3],r[3]+90,cull=300);nc['pair']=nc.get('pair',0)+1
# Cars: a kerbside row wherever the road has a free edge, and still traffic in the lanes when nobody races there.
FLEET=dict(Hatch=(4.02,6),Hatch_Silver=(4.02,4),Hatch_Blue=(4.02,1.6),Hatch_Red=(4.02,1.3),Hatch_Black=(4.02,2),Sedan=(4.72,4),Sedan_White=(4.72,5),Sedan_Sand=(4.72,1.5),Sedan_Navy=(4.72,1.5),Suv=(4.48,3),Suv_Wine=(4.48,1),Suv_Green=(4.48,1),Taxi=(4.65,4),Van=(5.4,1.8),Bus=(9.2,1.1))
CAR={k:v[0] for k,v in FLEET.items()};ids=list(CAR);pw=np.array([v[1] for v in FLEET.values()],float);pk=pw*np.array([k!='Bus' for k in ids]);pk/=pk.sum();pw/=pw.sum();rd=np.load(R/'world/lines.npz')['road'];from scipy.ndimage import gaussian_filter1d as gf
RL=Line(dict(x=gf(rd[:,0],6),y=gf(rd[:,1],6),z=[at(*q)[0] for q in rd],w=[4.4]*len(rd)));nc['parked']=nc['traffic']=0;BW=cKDTree(dense(L['boardwalk']));wide={c['id']:max(c['w']) for c in CS}
def flatcar(e,t,n,l):
    q=[at(*(e+t*x+n*y)) for x in(-l/2,0,l/2) for y in(-.85,.85)];h=[v[0] for v in q];return max(h)-min(h)<.3 and all(v[1]=='Asphalt' for v in q),float(np.median(h)),float(np.mean(h[4:])-np.mean(h[:2]))
for sd in(-1,1):
    s=12.
    while s<RL.s[-1]-12:
        q,t,n,w,k=RL.f(s);i=ids[rng.choice(len(ids),p=pk)];l=CAR[i];hit=None
        for o in np.arange(15.,3.4,-.35):
            e=q[:2]+n*sd*o
            if at(*(e+n*sd*1.15))[1]=='Asphalt': continue
            ok,h,g=flatcar(e,t,n,l*.9)
            if ok and ALL.query(e)[0]>6.7 and free(e,1.9): hit=(e,h,g);break
        if hit and rng.random()<.80: e,h,g=hit;put('C_'+i,'Dress',*e,h,math.degrees(math.atan2(t[1],t[0]))+(0 if sd>0 else 180)+rng.normal(0,1.1),math.degrees(math.atan2(g,l*.9))*(1 if sd>0 else -1),cull=900);used.append((*e,1.8));nc['parked']+=1
        s+=l+rng.uniform(.7,1.6)
    if sd<0: continue   # the town side lane moves: lane() below
    s=20.+rng.uniform(0,12)
    while s<RL.s[-1]-20:
        q,t,n,w,k=RL.f(s);i=ids[rng.choice(len(ids),p=pw)];l=CAR[i];e=q[:2]+n*sd*1.75;h=[float(np.interp(s+x,L['street'].s,L['street'].P[:,2])) for x in(0,)][0];j=ALL.query(e)[1]
        d,ii=min(((np.hypot(*(L['street'].P[:,:2]-e).T)).min(),0) for _ in(0,));kk=int(np.argmin(np.hypot(*(L['street'].P[:,:2]-e).T)));hh=float(L['street'].P[kk,2]) if d<4.6 else at(*e)[0]
        if BW.query(e)[0]>6.9 and free(e,1.9) and (d<4.6 or at(*e)[1]=='Asphalt'): put('C_'+i,'Only_boardwalk',*e,hh,math.degrees(math.atan2(t[1],t[0]))+(0 if sd>0 else 180),cull=900);nc['traffic']+=1
        s+=l+rng.choice([1.8,3.,7.,16.,30.],p=[.3,.2,.2,.15,.15])+rng.uniform(0,2)
def lane():
    """The northbound lane as a path that swings wide of the boardwalk course wherever its chicanes come onto the road, and the cars that run along it."""
    c=L['boardwalk'];KD=cKDTree(c.P[:,:2]);S=np.arange(6,RL.s[-1]-6,2.);off_=np.full(len(S),-1.75)
    for i,x in enumerate(S):
        q,t,n,w,k=RL.f(x)
        for o in np.arange(-1.75,-7.6,-.25):
            d,j=KD.query(q[:2]+n*o);off_[i]=o
            if d-c.w[j]>1.75: break
    from scipy.ndimage import minimum_filter1d
    off_=gf(minimum_filter1d(off_,13),5);P=[]
    for x,o in zip(S,off_):
        q,t,n,w,k=RL.f(x);e=q[:2]+n*o;d=np.hypot(*(L['street'].P[:,:2]-e).T);kk=int(d.argmin());P.append([*e,float(L['street'].P[kk,2]) if d[kk]<5.5 else at(*e)[0]])
    P=np.array(P);P[:,2]=gf(P[:,2],2);P=P[::-1];D=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))];cars=[];s=0
    while s<D[-1]-14:
        i=ids[rng.choice(len(ids),p=pw)];cars.append(['C_'+i,round(float(s),1)] if rng.random()>.16 else [str(rng.choice(['P_Escooter','P_Bicycle','P_Escooter'])),round(float(s),1)]);s+=CAR[i]+float(rng.choice([6.,11.,20.,36.],p=[.32,.33,.22,.13]))+rng.uniform(0,3)
    (R/'unreal/Content/Survey/traffic.json').write_text(json.dumps(dict(path=[[round(float(v),2) for v in p] for p in P],cars=cars)));print('moving traffic',len(cars),'lane',round(float(off_.min()),1));return P
LN=cKDTree(lane()[:,:2]);
for (m,tag,cu),rr in out.items():
    # Nothing parks in the moving lane, or up on the ramps and decks of Atarim Square, where the survey's floor is not the one that is drawn.
    if m.startswith('C_') and tag=='Dress': rr[:]=[r for r in rr if LN.query(r[:2])[0]>2.15 and abs(r[2]-L['street'].P[int(np.hypot(*(L['street'].P[:,:2]-r[:2]).T).argmin()),2])<1.6 and not(-1300<r[1]<-985 and r[0]<float(np.interp(r[1],L['street'].P[:,1],L['street'].P[:,0])))]
# ---- The beach itself: sunbathers, chairs, matkot pairs by the water, surfers, and a few characters on the promenade.
SEA=b.s[-1];bn=dict(reader=0,chair=0,matkot=0,melon=0,surfer=0,umb=0,thatch=0,hut=0);water=lambda s,o:off(s,o)[1]
def sandrow(s):
    """Offsets from the walk that are dry sand here."""
    return [o for o in np.arange(9,120,1.5) if (lambda v:v[2]=='Sand' and .45<v[1]<4)(off(s,o))]
beaches=[(-1010,-700),(-690,-380),(-370,-120),(-110,250),(260,620),(1060,1420)]
for z0,z1 in beaches:
    s0,s1=[float(b.s[np.flatnonzero(b.P[:,1]>=z)[0]]) for z in(z0,z1)]
    # One thatched bar and one hut on open sand per beach.
    for m,r0,fr,kind in(('R_Thatch',5.6,.30,'thatch'),('R_SurfHut',5.4,.72,'hut')):
        for ds in np.arange(0,120,6):
            s=s0+(s1-s0)*fr+ds;O=sandrow(s)
            if not O: continue
            o=O[0]+8.5;e,h,g,q,y,w,k=off(s,o);ring=[at(e[0]+r0*math.cos(a),e[1]+r0*math.sin(a)) for a in np.linspace(0,6.28,12)]
            if g=='Sand' and all(v[1]=='Sand' for v in ring) and max(v[0] for v in ring)-min(v[0] for v in ring)<.7 and clear(e,12) and free(e,r0+.6): put(m,'Dress',*e,min(v[0] for v in ring)-.02,y-90+(180 if m=='R_SurfHut' else 0)+rng.uniform(-12,12),cull=1600);used.append((*e,r0));bn[kind]+=1;break
    n=int((s1-s0)*.50)
    for j in range(n):
        s=rng.uniform(s0,s1);O=sandrow(s)
        if len(O)<4: continue
        o=O[0]+(O[-1]-O[0])*rng.beta(2.0,1.5);e,h,g,q,y,w,k=off(s,o);u=rng.random();cl=420
        if g!='Sand' or not clear(e,7.) or not free(e,1.25): continue
        sea_=y+90
        if u<.40:
            a=sea_+180+rng.normal(0,28);put('B_Towel','Dress',*e,h+.012,a,cull=cl);put('P_Reader','Dress',*e,h+.01,a,0,rng.uniform(.93,1.05),cull=cl);bn['reader']+=1
        elif u<.72: put('P_Chair','Dress',*e,h-.03,sea_+rng.normal(0,24),0,rng.uniform(.95,1.04),cull=cl);bn['chair']+=1
        elif u<.93: put('P_Watermelon','Dress',*e,h-.03,sea_+rng.normal(0,45),0,rng.uniform(.96,1.05),cull=cl);bn['melon']+=1
        else: put('P_Surfer','Dress',*e,h-.02,rng.choice([y,y+180,sea_])+rng.normal(0,20),0,rng.uniform(.95,1.05),cull=cl);bn['surfer']+=1
        used.append((*e,1.1))
        if u<.80 and rng.random()<.45:
            f=e+rng.normal(0,.3,2)+np.array([math.cos(math.radians(y)),math.sin(math.radians(y))])*1.35;hh,gg=at(*f)
            if gg=='Sand' and free(f,.3): put('B_Umbrella','Dress',*f,hh-.05,rng.uniform(0,360),cull=600);used.append((*f,.5));bn['umb']+=1
    # Matkot on the hard sand: two players facing each other along the shore.
    for s in np.arange(s0+15,s1-15,42.):
        O=sandrow(s)
        if len(O)<4: continue
        o=O[-1]-2.;A=off(s-3.2,o);Z=off(s+3.2,o)
        if A[2]=='Sand' and Z[2]=='Sand' and clear(A[0],7) and free(A[0],1.) and free(Z[0],1.): put('P_MatkotA','Dress',*A[0],A[1]-.02,A[4],cull=520);put('P_MatkotB','Dress',*Z[0],Z[1]-.02,Z[4]+180,cull=520);used+=[(*A[0],1.),(*Z[0],1.)];bn['matkot']+=1
for z0 in(-900,-560,-250,60,420,980): bn['guitar']=bn.get('guitar',0)+near('P_Guitar',z0,1.,260,(6.3,-6.6,7.2,-7.6,8.6),spread=40,need=6.,turn=-90)
for z0 in range(-1040,1450,150): bn['dog']=bn.get('dog',0)+near('P_Dog',z0,.8,260,(-6.4,-7.2,6.6,7.6,-8.6),spread=40,need=5.9,turn=float(rng.choice([0,180])))
for z0 in range(-1000,1300,210): bn['moped']=bn.get('moped',0)+near('D_DeliveryScooter',z0,.8,260,(-6.6,-7.4,-8.6,-10),spread=40,need=5.9,turn=70)
pq=json.load(open(R/'world/race/pool.json'));ca,sa=math.cos(pq['a']),math.sin(pq['a'])
for (m,tag,cu),rr in out.items():
    if tag=='Dress': rr[:]=[r for r in rr if not(abs((r[0]-pq['c'][0])*ca+(r[1]-pq['c'][1])*sa)<pq['half'][0]+.8 and abs(-(r[0]-pq['c'][0])*sa+(r[1]-pq['c'][1])*ca)<pq['half'][1]+.8)]
print('beach',bn)
# Pigeons in loose flocks just off the racing line.
for s in np.arange(70,END-40,95.):
    e,h,m,q,y,w,k=off(s+rng.uniform(-20,20),rng.choice([-6.6,6.4]))
    for j in range(int(rng.integers(4,11))):
        p=e+rng.normal(0,.9,2);hh=at(*p)[0]
        if clear(p,5.35) and abs(hh-q[2])<.5: put('B_Pigeon','Dress',*p,hh,rng.uniform(0,360),0,rng.uniform(.9,1.1),cull=70)
print('people',nc)
json.dump([dict(mesh=m,tag=t,cull=c,at=v) for (m,t,c),v in out.items()],open(R/'world/race/dress.json','w'))
print({k[0]+'/'+k[1]:len(v) for k,v in out.items()})
