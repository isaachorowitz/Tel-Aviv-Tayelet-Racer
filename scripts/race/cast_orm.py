"""Unreal commandlet: refresh the characters' roughness and metal maps from world/race/art."""
import sys,unreal as u
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
ROOT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).parent;ART=ROOT/'world/race/art';L=u.EditorAssetLibrary
for d in sorted(L.list_assets('/Game/Race/Cast',True)):
    n=d.split('.')[-1]
    if not(n.startswith('T_') and n.endswith('_O')): continue
    t=u.AssetImportTask()
    for k,v in dict(filename=str(ART/(n+'.png')),destination_path=d.rsplit('/',1)[0],destination_name=n,automated=True,replace_existing=True,save=False).items(): t.set_editor_property(k,v)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]);x=L.load_asset(d.split('.')[0]);x.set_editor_property('srgb',False);x.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS);L.save_loaded_asset(x,False);u.log('CAST_ORM '+n)
