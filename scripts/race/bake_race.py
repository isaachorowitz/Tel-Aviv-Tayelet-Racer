"""Unreal commandlet: place the race level from world/race/level.json. Every actor is always loaded."""
from pathlib import Path
from collections import defaultdict
import json,sys,unreal as u
ROOT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).parent
D=json.loads((ROOT/'world/race/level.json').read_bytes());TK=json.loads((ROOT/'world/race/track.json').read_text());CUT=TK['carved']
sys.path.insert(0,str(ROOT/'scripts/race'));import moves;moves.apply(D,TK)
MAP='/Game/Race/Tayelet'
ed=u.get_editor_subsystem(u.LevelEditorSubsystem);act=u.get_editor_subsystem(u.EditorActorSubsystem);lib=u.EditorAssetLibrary
if lib.does_asset_exist(MAP):
    if not ed.load_level(MAP): raise RuntimeError('load')
    for a in act.get_all_level_actors():
        if a.get_actor_label().startswith('TLV_'): act.destroy_actor(a)
elif not ed.new_level(MAP,False): raise RuntimeError('new')
def mesh(n):
    for f in('Race/World','Race/Dress','Race/Street','Race/Beach','Race/Landmarks','City/FrishmanMeshes','City/Meshes'):
        p='/Game/%s/%s'%(f,n)
        if lib.does_asset_exist(p): return lib.load_asset(p)
    return None
missing=[];count=0
# The city was built with waves everywhere. The real floor north of Clore Park is grey slabs with cobble circles.
FLOOR=[lib.load_asset('/Game/Race/Materials/'+k) for k in('M_Promenade','M_CloreWave')]
SWAP={k:lib.load_asset('/Game/Race/Materials/'+v) for k,v in dict(M_Grass='M_Lawn',M_Paving='M_Verge',M_Plaster='M_Render',M_Sea='M_Shore',M_Sand='M_Beach').items()}
def floor(c,m,y):
    for i,s in enumerate(m.static_materials):
        n=s.material_interface.get_name() if s.material_interface else ''
        if n in('M_Wave','MI_Wave'): c.set_material(i,FLOOR[y>690])
        elif n in SWAP: c.set_material(i,SWAP[n])
def place(r):
    global count
    if r['name'] in CUT:
        r=CUT[r['name']]
        if not r['name']: return
    n=r['name'];m=mesh(n)
    if not m: missing.append(n);return
    a=act.spawn_actor_from_class(u.StaticMeshActor,u.Vector(*[v*100 for v in r['origin']]),u.Rotator())
    a.set_actor_label('TLV_'+n);a.set_editor_property('tags',['City'])
    c=a.get_component_by_class(u.StaticMeshComponent);c.set_static_mesh(m);floor(c,m,r['origin'][1])
    water=n.endswith(('_Sea','_Horizon')) or n.startswith('F_Surf')
    c.set_collision_profile_name('BlockAll' if r['physics'] else 'NoCollision')
    c.set_editor_property('cast_shadow',not water and n!='F_Waymarks')
    c.set_editor_property('mobility',u.ComponentMobility.STATIC)
    if n.startswith('F_Surf') or n.endswith('_Sea'): a.set_editor_property('tags',['City','Water'])
    count+=1
# Better models stand in wherever the city used a simple one: new mesh, extra turn, scale, cull metres.
CF=ROOT/'world/race/landmarks/clear.json';CLEAR=[(k['p'],k['z'],min(p[0] for p in k['p']),max(p[0] for p in k['p']),min(p[1] for p in k['p']),max(p[1] for p in k['p'])) for k in json.loads(CF.read_text())] if CF.exists() else []
WALL={'Ribbon','Architrave','Balcony','GlassBalcony','Condenser','Aerial','Laundry','Solar'}
def gone(r):
    """Generic balconies and roof kit that belonged to a building a landmark replaces."""
    if r[0] not in WALL: return False
    x,y=r[1],r[2]
    for p,z,x0,x1,y0,y1 in CLEAR:
        if x0<x<x1 and y0<y<y1 and r[3]>z:
            n=False;j=len(p)-1
            for i in range(len(p)):
                if (p[i][1]>y)!=(p[j][1]>y) and x<(p[j][0]-p[i][0])*(y-p[i][1])/(p[j][1]-p[i][1])+p[i][0]: n=not n
                j=i
            if n: return True
    return False
BETTER=dict(RedBed=[('B_Lounger',0,1.,300)],SeaBed=[('B_Lounger',0,1.,300)],Umbrella=[('B_Umbrella',0,1.,420)],Shade=[('B_Shelter',0,.95,600)],Rescue=[('B_Hut',180,1.,1200)],RescueAviv=[('B_Hut',180,1.,1200)],Seat=[('S_Bench',180,1.,260)],Lamp=[('S_Lamp',0,1.,900)],Bars=[('B_Fitness',0,1.,420)])
def broad(n,x,y):
    """More than half of the palms are the short, wide kind. Trunk and crown share a position, so they agree."""
    return n.replace('F_Trunk','F_TrunkB').replace('F_Palm','F_PalmB') if n[:7] in('F_Trunk','F_Palm0','F_Palm1','F_Palm2','F_Palm3','F_Palm4') and int(abs(x*13.7+y*7.9))%100<58 else n
def sets(key,rows):
    global count
    g=defaultdict(list)
    for r in rows:
        n=r[0]
        if gone(r): continue
        if n=='Palm':
            # The detailed palms: five shapes, each a trunk and a crown.
            k=int(abs(r[1]*7.3+r[2]*3.1))%5;z=[.95*v for v in r[5:8]]
            for part in('F_Trunk%d'%k,'F_Palm%d'%k): g[part].append([part,*r[1:5],*z])
        elif n in BETTER:
            for b,t,z,c in BETTER[n]: g[b].append([b,r[1],r[2],r[3],r[4]+t,z,z,z])
        else: g[n].append(r)
    h=defaultdict(list)
    for n,rr in g.items():
        for r in rr: h[broad(n,r[1],r[2])].append(r)
    g=h
    CULL={b[0]:b[3] for v in BETTER.values() for b in v}
    for n,rr in g.items():
        m=mesh(n);data=D['props'].get(n) or dict(physics=False,cull=CULL.get(n,300))
        if not m: missing.append(n);continue
        o=rr[0]
        a=act.spawn_actor_from_class(u.StreetInstances,u.Vector(o[1]*100,o[2]*100,o[3]*100),u.Rotator())
        a.set_actor_label('TLV_Set_%s_%s'%(key,n));a.set_editor_property('tags',['City'])
        a.populate(m,[u.Transform(location=[r[1]*100,r[2]*100,r[3]*100],rotation=u.Rotator(roll=0,pitch=0,yaw=r[4]),scale=r[5:8]) for r in rr],data['physics'],int(100*(CULL[n] if n in CULL else 700 if n.startswith(('F_Trunk','F_Palm')) else max(data.get('cull') or 340,420))))
        count+=1
for i,t in enumerate(D['cells']):
    for r in t['meshes']: place(r)
    sets(t['key'],t['instances'])
    if i%20==0: u.log('RACE_CELL %d/%d %d'%(i,len(D['cells']),count))
for r in D['far']: place(r)
for r in D['parts']: place(r)
g=defaultdict(list)
for r in D['art']: g['Beach_%d_%d'%(r[1]//120,r[2]//120)].append(r)
for k,v in g.items(): sets(k,v)
for r in TK['track']:
    m=mesh(r['name'])
    if not m: missing.append(r['name']);continue
    a=act.spawn_actor_from_class(u.StaticMeshActor,u.Vector(*[v*100 for v in r['origin']]),u.Rotator());a.set_actor_label('TLV_'+r['name']);a.set_editor_property('tags',['Track'])
    c=a.get_component_by_class(u.StaticMeshComponent);c.set_static_mesh(m);c.set_collision_profile_name('RaceTrack');count+=1
for r in TK.get('landmarks',[]):
    m=mesh(r['name'])
    if not m: missing.append(r['name']);continue
    a=act.spawn_actor_from_class(u.StaticMeshActor,u.Vector(*[v*100 for v in r['origin']]),u.Rotator());a.set_actor_label('TLV_'+r['name']);a.set_editor_property('tags',['City'])
    c=a.get_component_by_class(u.StaticMeshComponent);c.set_static_mesh(m);c.set_collision_profile_name('NoCollision');count+=1
DRESS=ROOT/'world/race/dress.json'
if DRESS.exists():
    rows=[]
    for k in json.loads(DRESS.read_text()):
        h=defaultdict(list)
        for r in k['at']: h[broad(k['mesh'],r[0],r[1])].append(r)
        rows+=[dict(k,mesh=n,at=v) for n,v in h.items()]
    for k in rows:
        m=mesh(k['mesh'])
        if not m: missing.append(k['mesh']);continue
        g=defaultdict(list)
        for r in k['at']: g[(int(r[0]//150),int(r[1]//150))].append(r)
        for kk,rr in g.items():
            o=rr[0];a=act.spawn_actor_from_class(u.StreetInstances,u.Vector(o[0]*100,o[1]*100,o[2]*100),u.Rotator());a.set_actor_label('TLV_Dress_%s_%s_%d_%d'%(k['tag'],k['mesh'],*kk));a.set_editor_property('tags',[k['tag']])
            a.populate(m,[u.Transform(location=[r[0]*100,r[1]*100,r[2]*100],rotation=u.Rotator(roll=0,pitch=r[4],yaw=r[3]),scale=r[5:8] if len(r)>7 else [r[5]]*3 if len(r)>5 else [1,1,1]) for r in rr],False,int(k.get('cull',500)*100));count+=1
            if k['mesh'].startswith(('Fan_','P_')):
                # The sway is a shader effect: only near the camera, and shadows keep the resting pose so the shadow cache holds.
                c=a.get_component_by_class(u.InstancedStaticMeshComponent);c.set_editor_property('world_position_offset_disable_distance',9000);c.set_editor_property('shadow_cache_invalidation_behavior',u.ShadowCacheInvalidationBehavior.RIGID)
if not ed.save_current_level(): raise RuntimeError('save')
u.log('RACE_READY actors=%d missing=%s'%(count,sorted(set(missing))[:30]))
