"""Unreal commandlet, run only in the browser copy of the project (scripts/web/build.sh makes it): fewer triangles, levels of detail, smaller pictures.
The Mac game draws every triangle through Nanite. A browser has no Nanite, so each mesh gets a budget here."""
import unreal as u,json,os,time
from pathlib import Path
ROOT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
if not (ROOT/'BROWSER_COPY').exists(): raise RuntimeError('This changes content for good. It runs only in the browser copy.')
u.load_module('StaticMeshEditor');u.load_module('SkeletalMeshEditor')
L=u.EditorAssetLibrary;R=u.AssetRegistryHelpers.get_asset_registry();S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem);K=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
if not S: raise RuntimeError('no mesh tools')
R.search_all_assets(True)
# What the map and the game's own folder need, and nothing else.
O=u.AssetRegistryDependencyOptions(include_soft_package_references=True,include_hard_package_references=True,include_searchable_names=False,include_soft_management_references=False,include_hard_management_references=False)
want=[str(a.package_name) for a in R.get_assets_by_path('/Game/Race',True)];seen=set(want)
while want:
    for d in R.get_dependencies(want.pop(),O) or []:
        d=str(d)
        if d.startswith('/Game/') and d not in seen: seen.add(d);want.append(d)
u.log('LIGHT_ASSETS %d'%len(seen))
def budget(n,t):
    """Triangles close up."""
    if n.startswith(('Track','Rail')): return t
    if n.startswith(('K_','Kart')): return 24000
    if n.startswith('C_'): return 8000
    if n.startswith(('P_','D_','E_Tyres')): return 5000
    if n.startswith('R_'): return 14000
    if n.startswith('L_'): return 24000
    if n.startswith(('Carob','Ficus','Fan_')): return 7000
    if n.startswith(('F_Palm','F_Trunk','Palm')): return 4500
    if n.startswith('B_'): return 4000
    if n.startswith(('E_','I_')): return 2500
    if n.endswith(('_Sea','_Horizon')): return 3000
    if n.endswith('_Land'): return 6000
    if n.endswith(('_Front','_Trim','_Landmark')): return 9000
    if n.endswith(('_Shell','_Foreshore')): return 5000
    return 6000
SCANNED=('C_','D_','B_','P_','E_Tyres')   # their pictures tear when too few triangles are left, so they keep more of them far away
CHANGED=set(Path(os.environ['CHANGED']).read_text().split()) if os.environ.get('CHANGED') else None   # only these packages, freshly copied: reducing a reduced model again would only make it worse
t0=time.time();count=faces=0;save=[];report={};dims={}
def flush():
    for a in save: L.save_loaded_asset(a,False)
    save.clear();u.SystemLibrary.collect_garbage()
for p in sorted(seen):
    if CHANGED is not None and p not in CHANGED: continue
    a=R.get_assets_by_package_name(p)
    if not a: continue
    kind=str(a[0].asset_class_path.asset_name)
    if kind=='StaticMesh':
        n=p.rsplit('/',1)[1]
        m=L.load_asset(p);t=m.get_num_triangles(0)
        if m.get_editor_property('nanite_settings').enabled: s=m.get_editor_property('nanite_settings');s.set_editor_property('enabled',False);m.set_editor_property('nanite_settings',s);t=m.get_static_mesh_description(0).get_triangle_count() if m.get_static_mesh_description(0) else t
        b=min(budget(n,t),t);o=u.StaticMeshReductionOptions();o.set_editor_property('auto_compute_lod_screen_size',False)
        steps=[(b/max(t,1),1.)]
        if b>600 and not n.startswith(('Track','Rail')): steps+=[(b/t*.5,.18),(b/t*.24,.05)] if n.startswith(SCANNED) else [(b/t*.32,.22),(b/t*.08,.07)]
        o.set_editor_property('reduction_settings',[u.StaticMeshReductionSettings(percent_triangles=x,screen_size=y) for x,y in steps])
        if len(steps)>1 or b<t: S.set_lods(m,o)
        m.set_editor_property('generate_mesh_distance_field',False);faces+=b;count+=1;report[n]=(t,b);save.append(m)
    elif kind=='Texture2D':
        # The size on record: a picture that is still being built reports a stand-in's size.
        n=p.rsplit('/',1)[1];w=max(int(v) for v in str(a[0].get_tag_value('Dimensions')).split('x'))
        cap=4096 if n.startswith('Sky_') else 256 if n.endswith(('_N','_O','_M')) and any(q in p for q in('/Race/Beach/','/Race/Street/','/Race/Dress/','/Race/Landmarks/')) else 512 if '/Race/Items' in p and n.endswith(('_N','_O','_M')) else 2048 if '/Interface/' in p or n.startswith(('UI_','Title','Logo')) else 1024 if any(q in p for q in('/Race/Cast','/Race/Kart','/Race/Materials','/Race/Items')) else 512
        if w>cap: x=L.load_asset(p);x.set_editor_property('max_texture_size',cap);save.append(x);dims[n]=(w,cap)
    if len(save)>=60: flush();u.log('LIGHT %d meshes %d faces %.0fs'%(count,faces,time.time()-t0))
flush();J=ROOT/'light.json';old=json.loads(J.read_text()) if J.exists() else {}
[old.setdefault(k,{}).update(v) for k,v in dict(meshes=report,textures=dims).items()];J.write_text(json.dumps(old));u.log('LIGHT_READY meshes=%d faces=%d textures=%d %.0fs'%(count,faces,len(dims),time.time()-t0))
