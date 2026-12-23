"""Unreal commandlet: puts each character's own material on its mesh. The import leaves the slot pointing at a deleted one."""
import unreal as u
L=u.EditorAssetLibrary
for d in L.list_assets('/Game/Race/Cast',True):
    n=d.split('.')[-1]
    if not n.startswith('SK_'): continue
    i=L.load_asset('/Game/Race/Cast/%s/MI_%s'%(n[3:],n[3:]));m=L.load_asset(d.split('.')[0]);old=[x.material_interface for x in m.materials]
    if i and i.parent.get_name()!='M_Person': u.MaterialEditingLibrary.set_material_instance_parent(i,L.load_asset('/Game/Race/Materials/M_Person'));L.save_loaded_asset(i,False)
    if i and any(x!=i for x in old):
        out=[]
        for x in m.materials: out.append(u.SkeletalMaterial(material_interface=i,material_slot_name=x.material_slot_name))
        m.set_editor_property('materials',out);L.save_loaded_asset(m,False)
    u.log('CAST_PAINT %s %s -> %s'%(n,old,[x.material_interface.get_name() if x.material_interface else None for x in L.load_asset(d.split('.')[0]).materials]))
