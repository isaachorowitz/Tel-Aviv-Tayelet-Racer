"""Where everything of Na Nach stands on each course. Every spot is tested against the real scenery: vans and dancers on free level ground behind the fence, paint on flat walls that can be seen from the road.
Two steps: `python nanach_place.py` gathers the triangles beside each course (needs scipy), then `blender -b -P nanach_place.py` shoots the rays. Out: unreal/Content/Survey/nanach.json."""
import sys,json,math,pathlib,numpy as np;sys.path.insert(0,str(pathlib.Path(__file__).parent))
R=pathlib.Path(__file__).resolve().parents[2];NEAR=R/'world/race/art/nanach_near';WIDE=14.
try: import bpy
except ImportError: bpy=None
FLOOR=('Track','F_Sand','F_Walk','F_Surf','G_')
def gather():
    import clear_check as K;from collections import defaultdict
    G=defaultdict(list);one=(1.,1.,1.);L,T,D=K.L,K.T,K.D
    for r in [m for c in L['cells'] for m in c['meshes']]+L['far']+L['parts']:
        r=K.CUT.get(r['name'],r)
        if r['name'] and not r['name'].endswith(('_Sea','_Horizon')): G[r['name'],''].append((r['origin'],0,one))
    for r in T.get('landmarks',[]): G[r['name'],''].append((r['origin'],0,one))
    for k in('tiles','track','pieces'):
        for r in T.get(k,[]) if isinstance(T.get(k),list) else []:
            if isinstance(r,dict) and 'origin' in r: G[r['name'],''].append((r['origin'],0,one))
    for r in [i for c in L['cells'] for i in c['instances']]+L['art']: G[r[0],''].append((r[1:4],r[4],r[5:8]))
    for k in D:
        for r in k['at']: G[k['mesh'],k['tag'][5:] if k.get('tag','').startswith('Only_') else ''].append((r[:3],r[3],r[5:8] if len(r)>7 else [r[5]]*3 if len(r)>5 else one))
    out={k:([],[]) for k in K.line};names=[]
    for (n,only),at in G.items():
        P=K.tris(n)
        if P is None or not len(P): continue
        if len(P)>400 and np.ptp(P.reshape(-1,3),0).max()<14:
            # A spectator or a parked car only has to be in the way: its shape on a coarse grid does that with a fiftieth of the triangles.
            q=np.round(P.reshape(-1,3)/.14).astype('i4');u,i=np.unique(q,axis=0,return_inverse=True);f=np.sort(i.reshape(-1,3),1);f=f[(f[:,0]!=f[:,1])&(f[:,1]!=f[:,2])];P=(u*.14)[np.unique(f,axis=0)]
        v=P.reshape(-1,3);c=(v.min(0)+v.max(0))/2;rad=float(np.linalg.norm(v-c,axis=1).max());names.append(n);O=np.array([K.spin(c[None],*a)[0] for a in at]);S=np.array([max(a[2]) for a in at])*rad
        for k,(l,t) in K.line.items():
            if only not in('',k): continue
            d,at_=K.tree[k].query(O[:,:2]);ground=l[at_,2]
            # Balconies, solar panels and roofs far above the street drop out before anything is moved.
            for j in np.flatnonzero((d<S+WIDE)&(O[:,2]-S<ground+8)&(O[:,2]+S>ground-3)):
                Q=K.spin(P,*at[j]).astype('f4');z=ground[j]
                if S[j]>6:
                    m=Q.mean(1);e=np.linalg.norm(Q-m[:,None],axis=2).max(1);dd,i=K.tree[k].query(m[:,:2],distance_upper_bound=WIDE+30);ok=np.isfinite(dd);z=l[np.where(ok,i,0),2];Q=Q[ok&(dd<WIDE+e)&(Q[...,2].min(1)<z+8)&(Q[...,2].max(1)>z-3)]
                if len(Q): out[k][0].append(Q);out[k][1].append(np.full(len(Q),len(names)-1,'i4'))
    NEAR.mkdir(exist_ok=True)
    for k,(a,b) in out.items(): l,t=K.line[k];np.savez(NEAR/(k+'.npz'),P=np.concatenate(a),W=np.concatenate(b),names=np.array(names),line=l,t=t);print('NEAR',k,sum(map(len,a)),flush=True)
def place():
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector as V
    out={'prints':json.loads((R/'world/race/art/nanach_prints.json').read_text()),'courses':{}}
    for k in('boardwalk','street','mixed'):
        Z=np.load(NEAR/(k+'.npz'));P,W,names,l,t=Z['P'].astype(float),Z['W'],[str(n) for n in Z['names']],Z['line'],Z['t'];base=P.reshape(-1,3).min(0);tree=BVHTree.FromPolygons((P-base).reshape(-1,3).tolist(),np.arange(len(P)*3).reshape(-1,3).tolist());end=t[-1]
        def spot(a): i=min(int(a*4),len(l)-9);d=l[i+8,:2]-l[max(i-8,0),:2];d/=np.linalg.norm(d);return l[i,:3],np.array([*d,0]),l[i,3]
        def ray(o,d,far=40.): h=tree.ray_cast(V(np.asarray(o)-base),V(d),far);return (np.array(h[0])+base,np.array(h[1]),names[W[h[2]]],h[3]) if h[0] else None
        # Side is positive to the right of the way the race runs, in the map's own left-handed axes.
        right=lambda d:np.array([d[1],-d[0],0])*HAND
        def level(a,o,along,across):
            """Free and flat: the height of the ground, or nothing."""
            c,d,_=spot(a);r=right(d);zs=[]
            for u in np.arange(-along/2,along/2+.01,.45):
                for v in np.arange(-across/2,across/2+.01,.45):
                    h=ray(c+r*(o+v)+d*u+np.array([0,0,3.6]),(0,0,-1),6.)
                    if not h or abs(h[0][2]-c[2])>1.3: return None
                    zs.append(h[0][2])
            return float(np.median(zs)) if np.ptp(zs)<.22 else None
        def fenced(a,s):
            """Is there a barrier at the edge that stops a kart?"""
            c,d,h=spot(a);return any(ray(c+right(d)*s*(h-.6)+np.array([0,0,z]),right(d)*s,2.2) for z in(.35,.6))
        def seen(p,a0,a1):
            """Can the driver see it on the way there?"""
            n=0
            for a in np.linspace(a0,a1,6):
                c,_,_=spot(max(a,1));e=c+np.array([0,0,1.7]);d=p-e;q=np.linalg.norm(d);h=ray(e,d/q,q-.6);n+=h is None
            return n/6
        # Where people stand, so that the man who wants to be alone is.
        who=np.array([n.startswith('P_') for n in names]);folk=P[who[W],0][::40]
        class crowd:
            query_ball_point=staticmethod(lambda p,r:np.flatnonzero(np.hypot(folk[:,0]-p[0],folk[:,1]-p[1])<r))
        res=dict(vans=[],talk=None,walls=[],poles=[],benches=[],stop=None,span=None,sign=None,card=None);busy=[]
        clear=lambda a,gap:all(abs(a-b)>gap for b in busy)
        def standing(a,o,z,yaw=None): c,d,_=spot(a);p=c+right(d)*o;return [*np.round(p[:2],2).tolist(),round(z,2)]
        for lo,hi in((.10,.34),(.52,.80)):
            best=None
            for a in np.arange(end*lo,end*hi,4.):
                for s in(-1,1):
                    h=spot(a)[2]
                    if sum(fenced(a+x,s) for x in np.arange(-10,10.1,2))<11: continue
                    for o in np.arange(h+2.0,h+7.5,.5):
                        z=level(a,s*o,6.2,2.7)
                        if z is None: continue
                        c,d,_=spot(a);v=seen(np.array([*(c+right(d)*s*o)[:2],z+2.2]),a-60,a-12);q=v*2-(o-h)*.12
                        if v>.5 and (best is None or q>best[0]): best=(q,a,s,o,z)
                        break
            if not best: print('NO VAN',k,lo);continue
            _,a,s,o,z=best;c,d,h=spot(a);dan=[]
            for da in(-4.6,4.6,-5.9,5.9,-7.3,7.3,-8.7,8.7,0,-10,10):
                for q in np.arange(h+1.0,h+4.6,.4):
                    g=level(a+da,s*q,.9,.9)
                    if g is not None and len(dan)<7: dan.append(standing(a+da,s*q,g));break
            busy.append(a);res['vans'].append(dict(along=round(float(a),1),side=int(s),at=standing(a,s*o,z),dir=np.round(d[:2],4).tolist(),dancers=dan));print('VAN',k,round(a),s,round(o-h,1),len(dan),'dancers')
        # One man alone where the course is quietest: as near the water as the open ground allows, between the last beach and the flag.
        best=None
        for a in np.arange(end*.80,end*.955,4.):
            for s in(-1,1):
                h=spot(a)[2]
                for o in np.arange(h+1.6,h+9,.6):
                    z=level(a,s*o,1.2,1.2)
                    if z is None: continue
                    c,d,_=spot(a);p=c+right(d)*s*o;v=seen(np.array([*p[:2],z+1.3]),a-55,a-8);near=len(crowd.query_ball_point(p[:2],7.));q=v*2+min(o-h,5)*.12-(p[0]-c[0])*.05-min(near,40)*.05
                    if v>.6 and (best is None or q>best[0]): best=(q,a,s,o,z)
        if best: _,a,s,o,z=best;res['talk']=dict(along=round(float(a),1),side=int(s),at=standing(a,s*o,z));busy.append(a);print('TALK',k,round(a),s,round(o-spot(a)[2],1))
        def stand(lo,hi,along,across,start,far=7,gap=30):
            best=None
            for a in np.arange(end*lo,end*hi,4.):
                if not clear(a,gap): continue
                for s in(-1,1):
                    h=spot(a)[2]
                    for o in np.arange(h+start,h+far,.5):
                        z=level(a,s*o,along,across)
                        if z is None: continue
                        c,d,_=spot(a);v=seen(np.array([*(c+right(d)*s*o)[:2],z+1.6]),a-50,a-8);q=v*2-(o-h)*.12
                        if v>.5 and (best is None or q>best[0]): best=(q,a,s,o,z)
                        break
            if best: busy.append(best[1])
            return best
        for n,args in(('stop',(.36,.62,4.4,1.9,1.5)),('card',(.03,.30,1.,1.,1.0)),('sign',(.38,.75,.7,.7,.8))):
            b=stand(*args)
            if b: _,a,s,o,z=b;res[n]=dict(along=round(float(a),1),side=int(s),at=standing(a,s*o,z),dir=np.round(spot(a)[1][:2],4).tolist());print(n.upper(),k,round(a),s)
        for a in np.arange(end*.40,end*.92,3.):
            if not clear(a,45): continue
            c,d,h=spot(a);g=[next(((o,z) for o in np.arange(h+.7,h+3.2,.3) if (z:=level(a,s*o,.75,.75)) is not None),None) for s in(-1,1)];up=[ray(c+right(d)*x+np.array([0,0,4.2]),(0,0,1),2.4) for x in(-3,0,3)]
            if all(g) and not any(up) and seen(c+np.array([0,0,5.2]),a-60,a-15)>.8:
                res['span']=dict(along=round(float(a),1),left=standing(a,-g[0][0],g[0][1]),right=standing(a,g[1][0],g[1][1]),dir=np.round(d[:2],4).tolist());busy.append(a);print('SPAN',k,round(a));break
        # Paint. From the middle of the road look out to each side for flat upright faces, and give each the largest piece that fits.
        BAD=('Arch','Board','E_Banner','Mural','Totem','C_','P_','Fan_','D_','Palm','F_Palm','Ficus','Carob','F_Trunk','B_','Umbrella','Shade','Laundry','GlassBalcony');KINDS=(('Wet',8.4),('Bubble',7.6),('Alley',5.2),('Wet',5.8),('Bubble',4.8),('Joy',3.4),('Good',3.2),('Alley',2.7),('Wet',3.0),('Joy',1.9),('Good',1.9),('Phrase',1.3),('Despair',1.3),('Mitzvah',1.3));last=-99;used={}
        for a in np.arange(20,end-15,2.):
            if a-last<12: continue
            c,d,h=spot(a);r=right(d);got=None
            for s in(-1,1):
                for up in(2.0,1.5,2.7,1.05):
                    e=c+np.array([0,0,up]);q=ray(e,r*s,WIDE)
                    if not q or q[2].startswith(BAD) or abs(q[1][2])>.12: continue
                    n=q[1]*np.array([1,1,0]);n/=np.linalg.norm(n);n=n if n@(r*s)<0 else -n
                    if n@(r*s)>-.72: continue
                    u=np.array([-n[1],n[0],0])          # to the right on the wall, for someone who faces it
                    for name,w in KINDS:
                        if used.get(name,-999)>a-(60 if w>2 else 40): continue
                        pr=out['prints'][name];ht=w*pr[3]/pr[2];dep=[]
                        for i in np.linspace(-.5,.5,7):
                            for j in(-.5,0,.5):
                                o=q[0]+u*w*i+np.array([0,0,ht*j])+n*1.2;x=ray(o,-n,2.);dep.append(x[3]-1.2 if x else 9.)
                        if np.ptp(dep)<.05 and seen(q[0]+n*.1,a-34,a-3)>.45:
                            v=w-(q[3]-h)*.05
                            if got is None or v>got[0]: got=(v,name,w,q[0]+n*(.02-min(dep)*0+.012),n,q[2])
                            break
            if got: _,name,w,p,n,on=got;last=a;used[name]=a;res['walls'].append(dict(print=name,w=w,at=np.round(p,3).tolist(),out=np.round(n[:2],4).tolist(),on=on))
        import collections;print('WALLS',k,len(res['walls']),collections.Counter(x['print'] for x in res['walls']),collections.Counter(x['on'].split('_')[-1] if x['on'][0]=='B' else x['on'] for x in res['walls']).most_common(9))
        # Stickers on posts: round the side that meets the driver, standing upright as people stick them.
        POST=('S_Lamp','S_DomeLamp','S_RoadLamp','Lamp','ArchTruss');turn=0;last=-99
        for a in np.arange(15,end-10,1.5):
            if a-last<16: continue
            c,d,h=spot(a);r=right(d)
            for s in(-1,1):
                hit=None
                for o in np.arange(h+.3,h+6,.07):
                    q=ray(c+r*s*o+np.array([0,0,1.55])-d*1.5,d,3.)
                    if q and q[2] in POST:
                        # Both edges first, so that the sticker sits in the middle of the post.
                        e=o
                        while e<o+.7 and (x:=ray(c+r*s*e+np.array([0,0,1.55])-d*1.5,d,3.)) and x[2]==q[2]: e+=.02
                        m=ray(c+r*s*(o+e-.07)/2+np.array([0,0,1.8])-d*1.5,d,3.);hit=(m,o) if m and m[2]==q[2] else None;break
                if hit:
                    q,o=hit;n=-d
                    if ray(q[0]+n*2.,d,1.93): continue
                    res['poles'].append(dict(print=('Phrase','Smile','Despair','Phrase','Mitzvah')[turn%5],at=np.round(q[0]+n*.03,3).tolist(),out=np.round(n[:2],4).tolist()));turn+=1;last=a;break
        # And the back rests and blocks of the benches, on the side that shows from the road.
        for a in np.arange(15,end-10,.5):
            c,d,h=spot(a);r=right(d)
            for s in(-1,1):
                q=ray(c+r*s*(h+.4)+np.array([0,0,1.9]),(np.array([*(r*s)[:2],-.32])/math.hypot(1,.32)).tolist(),7.)
                if not q or q[2] not in('S_Bench','S_BlockBench','F_BacklessBench') or any(np.hypot(*(np.array(b['at'][:2])-q[0][:2]))<9 for b in res['benches']): continue
                n=q[1]*(1 if q[1]@(r*s)<0 else -1)
                if n@(r*s)<-.7: res['benches'].append(dict(print=('Phrase','Despair','Mitzvah')[len(res['benches'])%3],at=np.round(q[0]+n*.03,3).tolist(),out=np.round(-(r*s)[:2],4).tolist(),w=.62))
        print('BENCHES',k,len(res['benches']));print('POLES',k,len(res['poles']),flush=True)
        for w in res['walls']: w.pop('on')
        out['courses'][k]=res
    (R/'unreal/Content/Survey/nanach.json').write_text(json.dumps(out,separators=(',',':'),ensure_ascii=False))
HAND=-1
if bpy: place()
else: gather()
