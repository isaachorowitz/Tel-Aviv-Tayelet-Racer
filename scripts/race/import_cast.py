"""Unreal commandlet: generated characters as skeletal meshes with the game's own material."""
from pathlib import Path
import json,sys,unreal as u
sys.path.insert(0,str(Path(__file__).parent))
ROOT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).parent;ART=ROOT/'world/race/art'
L=u.EditorAssetLibrary;T=u.AssetToolsHelpers.get_asset_tools();ME=u.MaterialEditingLibrary;C=u.TextureCompressionSettings
KIND={'C':dict(srgb=True,compression_settings=C.TC_BC7),'N':dict(srgb=False,compression_settings=C.TC_NORMALMAP),'O':dict(srgb=False,compression_settings=C.TC_MASKS)}
def task(path,folder,name=''):
    t=u.AssetImportTask()
    for k,v in dict(filename=str(path),destination_path=folder,destination_name=name,automated=True,replace_existing=True,save=False).items(): t.set_editor_property(k,v)
    T.import_asset_tasks([t]);return list(t.get_editor_property('imported_object_paths'))
for n,f in json.loads((ART/'cast.json').read_text()).items():
    F='/Game/Race/Cast/'+n;S=F+'/SK_'+n
    if L.does_asset_exist(S): continue
    got=task(f,F+'/In')
    ass=[L.load_asset(p) for p in L.list_assets(F+'/In',True)];sk=[a for a in ass if isinstance(a,u.SkeletalMesh)]
    u.log('CAST_IN %s %s'%(n,[(type(a).__name__,a.get_name()) for a in ass]))
    if not sk: u.log('CAST_BAD '+n);continue
    m=sk[0]
    for k in 'CNO':
        task(ART/('T_%s_%s.png'%(n,k)),F,'T_%s_%s'%(n,k));t=L.load_asset(F+'/T_%s_%s'%(n,k))
        for a,b in KIND[k].items(): t.set_editor_property(a,b)
        L.save_loaded_asset(t,False)
    if not L.does_asset_exist(F+'/MI_'+n): T.create_asset('MI_'+n,F,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    i=L.load_asset(F+'/MI_'+n);ME.set_material_instance_parent(i,L.load_asset('/Game/Race/Materials/M_Person'))
    for k,p in dict(C='Color',N='Normal',O='Orm').items(): ME.set_material_instance_texture_parameter_value(i,p,L.load_asset(F+'/T_%s_%s'%(n,k)))
    L.save_loaded_asset(i,False)
    m.set_editor_property('materials',[u.SkeletalMaterial(material_interface=i,material_slot_name=x.material_slot_name) for x in m.materials])  # structs read from the array are copies
    b=m.get_bounds();u.log('CAST_OK %s extent %s bones %s'%(n,b.box_extent,[str(x) for x in list(m.skeleton.get_reference_pose().get_bone_names())[:6]] if m.skeleton else None))
    for a in ass:
        if isinstance(a,(u.Texture,u.MaterialInterface)): L.delete_asset(a.get_path_name())
    sk_=m.skeleton;L.rename_asset(m.get_path_name(),S)
    if sk_: L.rename_asset(sk_.get_path_name(),F+'/SKEL_'+n)
    for a in ass:
        if isinstance(a,u.PhysicsAsset): L.rename_asset(a.get_path_name(),F+'/PHYS_'+n)
    L.save_directory(F,False,True)
u.log('CAST_READY')
