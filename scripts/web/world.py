"""Unreal commandlet, run only in the browser copy of the project, after lighten.py: what the menu shows stays in the first download, and the rest of the city goes to a second one.
The map is cut in two. Tayelet keeps the actors named in menu.txt; every other mesh goes to Tayelet_Rest, which RaceEnvironment.cpp brings in once the menu is up.
An actor that is not in menu.txt only appears a little later, so a changed map still works. MENU_LIST=file uses another list."""
import unreal as u,json,os,sys,time
from pathlib import Path
ROOT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
if not (ROOT/'BROWSER_COPY').exists(): raise RuntimeError('This changes content for good. It runs only in the browser copy.')
HERE=Path(os.environ.get('WEB_SCRIPTS') or Path(__file__).resolve().parent);t0=time.time();sys.path.insert(0,str(HERE));import join
MENU=set(Path(os.environ.get('MENU_LIST') or HERE/'menu.txt').read_text().splitlines())
MAP='/Game/Race/Tayelet';REST=MAP+'_Rest';L=u.EditorAssetLibrary;R=u.AssetRegistryHelpers.get_asset_registry();E=u.EditorLoadingAndSavingUtils;R.search_all_assets(True)
A=lambda: u.get_editor_subsystem(u.EditorActorSubsystem)
def meshes(a): return [m for m in a.get_components_by_class(u.StaticMeshComponent) if m.get_editor_property('static_mesh')]
# What the menu itself loads by name (Kart.cpp, Effects.cpp, RaceSound.cpp, RaceEnvironment.cpp). Anything missing here still works: it is read early, in pieces.
KART=['/Game/Race/Kart/'+n for n in ('KartBody','KartBumper','KartHelm','KartTireF','KartTireR','Topper_Savta')]
BY_NAME=['/Game/Race/Cast/Savta/SK_Savta','/Game/Race/Sky/HDRI_Day','/Game/Race/Sky/M_Sky_Day','/Game/City/Materials/MPC_City']+KART+['/Game/Race/Materials/'+n for n in ('M_Puff','M_Skid','M_Prop','M_Building','M_Road','M_PromTrack','M_Pool')]+['/Game/Race/Items/Item_'+n for n in ('Hummus','Scooter','Ticket','Chickpea')]+['/Game/Race/Audio/'+n for n in ('Skid','Wind','Sea','Crowd','Rumble','Engine_Idle','Engine_Low','Engine_Mid','Engine_High','Music_Menu')]
# RaceSound starts these before the rest of the city is mounted.
BY_NAME += ['/Game/Race/Audio/' + n for n in (
    'Motor_Idle','Motor_Low','Motor_Mid','Motor_High','Tarmac','Scrub',
    'Surf','Alley','Boulevard','DryWind',
)]
O=u.AssetRegistryDependencyOptions(include_soft_package_references=False,include_hard_package_references=True,include_searchable_names=False,include_soft_management_references=False,include_hard_management_references=False)
def closure(want):
    want=list(want);seen=set(want)
    while want:
        for d in R.get_dependencies(want.pop(),O) or []:
            d=str(d)
            if d.startswith('/Game/') and d not in seen: seen.add(d);want.append(d)
    return seen
# What the race loads by name the first time it is needed comes in with the rest of the city instead, so nothing stops the picture for it: hidden actors hold it.
TRAFFIC=['/Game/Race/%s/%s'%('Beach' if n.startswith('P_') else 'Street',n) for n in sorted({c[0] for c in json.loads((ROOT/'Content/Survey/traffic.json').read_text())['cars']})]
HOLD=sorted({str(a.package_name) for d in ('Items','Kart','Cast','Audio','NaNach') for a in R.get_assets_by_path('/Game/Race/'+d,True) if str(a.asset_class_path.asset_name) in ('StaticMesh','SkeletalMesh','SoundWave')}|set(TRAFFIC))
def hold():
    at=u.Vector(0,0,-50000);menu=closure([p for p in BY_NAME if L.does_asset_exist(p)]);n=0
    for p in HOLD:
        if p in menu or not L.does_asset_exist(p): continue
        o=L.load_asset(p);kind=type(o).__name__
        if kind=='StaticMesh': a=A().spawn_actor_from_class(u.StaticMeshActor,at);c=a.static_mesh_component;c.set_editor_property('static_mesh',o);c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        elif kind=='SkeletalMesh': a=A().spawn_actor_from_class(u.SkeletalMeshActor,at);c=a.skeletal_mesh_component;c.set_skinned_asset_and_update(o);c.set_editor_property('visibility_based_anim_tick_option',u.VisibilityBasedAnimTickOption.ONLY_TICK_POSE_WHEN_RENDERED)
        else: a=A().spawn_actor_from_class(u.AmbientSound,at);c=a.audio_component;c.set_editor_property('sound',o);c.set_editor_property('auto_activate',False)
        c.set_editor_property('visible',False);a.set_actor_hidden_in_game(True);a.set_actor_label('Hold_'+p.rsplit('/',1)[1]);n+=1
    return n
solid={}
def touch(a):
    k=meshes(a)
    for m in k:
        if m.get_collision_enabled()!=u.CollisionEnabled.NO_COLLISION: solid.setdefault(m.get_editor_property('static_mesh').get_path_name().split('.')[0],set()).add(str(m.get_collision_profile_name()))
    return a,k
for w in R.get_assets_by_path('/Game/Race',True):   # courses with a level of their own
    if str(w.asset_class_path.asset_name)=='World' and str(w.package_name) not in (MAP,REST,MAP+'_Joined'): E.load_map(str(w.package_name));[touch(a) for a in A().get_all_level_actors()]
world=E.load_map(MAP);actors=[touch(a) for a in A().get_all_level_actors()];stays=[];goes=[]
for a,k in actors: (goes if k and a.get_actor_label() not in MENU else stays).append(a)
if not goes or len(goes)==len(actors): raise RuntimeError('menu.txt does not match the map')
PLACED={m.get_editor_property('static_mesh').get_path_name().split('.')[0] for a,k in actors for m in k}
u.load_module('StaticMeshEditor');u.load_module('MeshMergeUtilities');joined=join.join([a for a,k in actors if k],MENU,A(),u.get_editor_subsystem(u.StaticMeshEditorSubsystem));JOINED=set()
for m,how,b,menu in joined:
    p=m.get_path_name().split('.')[0];JOINED.add(p);L.save_loaded_asset(m,False)
    if how: solid.setdefault(p,set()).add(how)
    if menu: MENU.add(b.get_actor_label())
WHOLE=MAP+'_Joined'   # both halves are cut from this one
if not E.save_map(world,WHOLE): raise RuntimeError('could not save '+WHOLE)
actors=[(a,meshes(a)) for a in A().get_all_level_actors()];stays=[a for a,k in actors if not k or a.get_actor_label() in MENU];goes=[a for a,k in actors if k and a.get_actor_label() not in MENU]
stays_n=[a.get_actor_label() for a in stays if meshes(a)];keep=[a for a in stays if meshes(a)]
# The rest first, saved under its own name; then the menu's half.
A().destroy_actors(keep);held=hold()
if not E.save_map(world,REST): raise RuntimeError('could not save '+REST)
world=E.load_map(WHOLE);A().destroy_actors([a for a in A().get_all_level_actors() if meshes(a) and a.get_actor_label() not in MENU])
if not E.save_map(world,MAP): raise RuntimeError('could not save '+MAP)
L.delete_asset(WHOLE);(ROOT/'Content/Race/Tayelet_Joined.umap').unlink(missing_ok=True);R.scan_modified_asset_files([MAP,REST]);u.log('WORLD menu=%d rest=%d held=%d %.0fs'%(len(keep),len(goes),held,time.time()-t0))
# Nothing collides with most of these meshes, so their collision copies are only weight. The road keeps every triangle; walls the camera must not enter keep their simple shapes.
every=closure([str(a.package_name) for a in R.get_assets_by_path('/Game/Race',True) if str(a.package_name)!=WHOLE])-{WHOLE};cut=0;FLAG=u.CollisionTraceFlag;save=[]
def flush():
    for m in save: L.save_loaded_asset(m,False)
    save.clear();u.SystemLibrary.collect_garbage()
CHANGED=set(Path(os.environ['CHANGED']).read_text().split()) if os.environ.get('CHANGED') else every
for p in sorted(every&(CHANGED|JOINED)):
    i=R.get_assets_by_package_name(p)
    if not i or str(i[0].asset_class_path.asset_name)!='StaticMesh': continue
    m=L.load_asset(p);b=m.get_editor_property('body_setup');how=solid.get(p)
    if not b or (how and 'RaceTrack' in how): continue
    if not how:
        if b.get_editor_property('never_needs_cooked_collision_data'): continue
        b.set_editor_property('never_needs_cooked_collision_data',True)
    elif b.get_editor_property('collision_trace_flag') in (FLAG.CTF_USE_DEFAULT,FLAG.CTF_USE_SIMPLE_AND_COMPLEX): b.set_editor_property('collision_trace_flag',FLAG.CTF_USE_SIMPLE_AS_COMPLEX)
    else: continue
    m.modify();cut+=1;save.append(m)
    if len(save)>=80: flush()
flush()
boot=closure([MAP]+[p for p in BY_NAME if L.does_asset_exist(p)]);late=sorted(every-boot)
# Everything under Race is packed whether the game uses it or not, so what was joined into something else is named here and left out (build.sh).
used=closure([str(a.package_name) for a in R.get_assets_by_path('/Game/Race',True) if str(a.package_name) not in PLACED|{WHOLE}]);dead=sorted(p for p in PLACED-used if p.startswith('/Game/Race/'));late=[p for p in late if p not in dead]
(ROOT/'Build').mkdir(exist_ok=True)
# Uman is a download of its own, for those who race there (own.py keeps it out of everybody else's).
own=[p for p in late if p.startswith('/Game/Race/Uman/')];late=[p for p in late if p not in own];(ROOT/'Build/UmanChunk.txt').write_text('\n'.join(own)+'\n')
(ROOT/'Build/LateChunk.txt').write_text('\n'.join(late)+'\n');(ROOT/'Build/Joined.txt').write_text(''.join(p+'\n' for p in dead))
(ROOT/'world.json').write_text(json.dumps(dict(menu=sorted(stays_n),boot=sorted(boot),late=late)))
u.log('WORLD_READY boot=%d late=%d joined=%d collision=%d %.0fs'%(len(boot),len(late),len(dead),cut,time.time()-t0))
