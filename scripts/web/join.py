"""Used by world.py, in the browser copy only: neighbours that share their materials become one mesh, and neighbours that repeat one mesh become one set of instances.
A browser pays for every single thing it is told to draw, and the city is thousands of small tiles. Joined, it is the same triangles in far fewer pieces."""
import unreal as u,hashlib,json,math
from pathlib import Path
CELL=40000;WATER=160000;FAR=90000;TO='/Game/Race/Joined'   # centimetres
VERSION=2   # raise it after changing how pieces are joined, and all of them are made again
L=u.EditorAssetLibrary
def where(a,size): o,_=a.get_actor_bounds(False);return math.floor(o.x/size),math.floor(o.y/size)
def slots(c): return [m.get_path_name() if m else '' for m in c.get_materials()]
def profile(c): return '' if c.get_collision_enabled()==u.CollisionEnabled.NO_COLLISION else str(c.get_collision_profile_name())
def groups(actors,menu):
    one={};many={}
    for a in actors:
        k=[c for c in a.get_components_by_class(u.StaticMeshComponent) if c.get_editor_property('static_mesh')]
        if len(k)!=1: continue
        c=k[0];m=c.get_editor_property('static_mesh');p=m.get_path_name();tags=tuple(sorted(str(t) for t in a.tags));key=(a.get_actor_label() in menu,tags,profile(c),bool(c.get_editor_property('cast_shadow')))
        if isinstance(c,u.InstancedStaticMeshComponent): many.setdefault(key+(p,tuple(slots(c)),c.get_editor_property('instance_end_cull_distance'),c.get_editor_property('num_custom_data_floats'))+where(a,CELL),[]).append((a,c))
        elif isinstance(a,u.StaticMeshActor) and '/Landmarks/' not in p: one.setdefault(key+where(a,WATER if 'Water' in tags else CELL),[]).append((a,c))
    return one,many
def make(name,key,g,mesh_tools):
    s=u.MeshMergingSettings()   # 'bake vertex data' is what keeps vertex colours, and the sea reads its depth from them
    for k,v in dict(generate_light_map_uv=False,computed_light_map_resolution=False,merge_physics_data=bool(key[2]),merge_materials=False,bake_vertex_data_to_mesh=True,merge_equivalent_materials=True,allow_distance_field=False,lod_selection_type=u.MeshLODSelectionType.SPECIFIC_LOD,specific_lod=0,pivot_type=u.MeshMergePivotType.WORLD_ORIGIN).items(): s.set_editor_property(k,v)
    b=mesh_tools.merge_static_mesh_actors([a for a,_ in g],u.MergeStaticMeshActorsOptions(destroy_source_actors=False,spawn_merged_actor=True,base_package_name=TO+'/'+name,mesh_merging_settings=s))
    if not b: raise RuntimeError('could not join '+str(key))
    m=b.static_mesh_component.get_editor_property('static_mesh');old=[x.get_editor_property('static_mesh') for _,x in g]
    t=m.get_num_triangles(0);want=sum(x.get_num_triangles(0) for x in old)
    if t<want*.995: raise RuntimeError('%s lost triangles: %d of %d'%(name,t,want))
    if key[2]: m.get_editor_property('body_setup').set_editor_property('collision_trace_flag',old[0].get_editor_property('body_setup').get_editor_property('collision_trace_flag'))
    if 'Track' not in key[1]:   # far away a quarter of the triangles is plenty
        r=u.StaticMeshReductionOptions();r.set_editor_property('auto_compute_lod_screen_size',False);e=m.get_bounds().sphere_radius
        r.set_editor_property('reduction_settings',[u.StaticMeshReductionSettings(percent_triangles=1.,screen_size=1.),u.StaticMeshReductionSettings(percent_triangles=.25,screen_size=min(.9,2.195*e/(FAR+e)))]);mesh_tools.set_lods(m,r)
    p=m.get_path_name().split('.')[0]   # the merge tool puts SM_ in front of the name it was given
    u.get_editor_subsystem(u.EditorActorSubsystem).destroy_actor(b)
    if p!=TO+'/'+name:
        if not L.rename_asset(p,TO+'/'+name): raise RuntimeError('could not name '+name)
    m=L.load_asset(TO+'/'+name);L.save_loaded_asset(m,False);return m
def join(actors,menu,actor_tools,mesh_tools):
    """Returns the actors that are left, and the new meshes."""
    one,many=groups(actors,menu);gone=set();new=[];was=now=0
    f=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/'originals.json';dates=json.loads(f.read_text()) if f.exists() else {}
    def sign(a,c):   # which mesh, as it was when it was copied, and where it stands
        p=c.get_editor_property('static_mesh').get_path_name().split('.')[0];w=c.get_world_transform();return [p,dates.get(p[6:]+'.uasset'),slots(c)]+[round(x,2) for v in (w.translation,w.rotation.rotator(),w.scale3d) for x in v.to_tuple()]
    for g in many.values():
        if len(g)<2: continue
        a,c=g[0];floats=c.get_editor_property('num_custom_data_floats');c.modify()
        for b,d in g[1:]:
            n=d.get_instance_count();own=list(d.get_editor_property('per_instance_sm_custom_data')) if floats else []
            at=c.add_instances([d.get_instance_transform(i,True) for i in range(n)],True,True,False)
            for i in range(n):
                for f in range(floats): c.set_custom_data_value(at[i],f,own[i*floats+f],False)
            gone.add(b)
        was+=len(g);now+=1
    u.log('JOIN instances %d -> %d'%(was,now));was=now=made=0;kept=set()
    for key,g in sorted(one.items(),key=lambda x:str(x[0])):
        before=sum(len(slots(c)) for _,c in g);after=len({s for _,c in g for s in slots(c)})
        if len(g)<2 or after>before*.75: continue
        name='J_'+hashlib.sha1(json.dumps([VERSION,key,sorted(sign(a,c) for a,c in g)],default=str).encode()).hexdigest()[:12]
        m=L.load_asset(TO+'/'+name) if L.does_asset_exist(TO+'/'+name) else None
        if not m: m=make(name,key,g,mesh_tools);made+=1
        b=actor_tools.spawn_actor_from_class(u.StaticMeshActor,u.Vector(0,0,0));b.set_actor_label('TLV_'+name);c=b.static_mesh_component;c.set_editor_property('static_mesh',m);kept.add(name)
        b.set_editor_property('tags',list(g[0][0].tags));c.set_mobility(u.ComponentMobility.STATIC);c.set_editor_property('cast_shadow',key[3])
        c.set_collision_profile_name(key[2] or 'NoCollision')
        new.append((m,key[2],b,key[0]));gone.update(a for a,_ in g);was+=before;now+=m.get_num_sections(0)
    actor_tools.destroy_actors(list(gone))
    for p in L.list_assets(TO,True,False) if L.does_directory_exist(TO) else []:
        if p.rsplit('/',1)[1].split('.')[0] not in kept: L.delete_asset(p.split('.')[0])
    u.log('JOIN meshes %d (%d new) sections %d -> %d'%(len(new),made,was,now));return new
