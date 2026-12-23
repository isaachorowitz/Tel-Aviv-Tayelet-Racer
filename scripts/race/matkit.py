"""Shared Unreal helpers for textures and material graphs."""
import unreal as u
L=u.EditorAssetLibrary;T=u.AssetToolsHelpers.get_asset_tools();ME=u.MaterialEditingLibrary
def texture(path,folder,name,**kw):
    t=u.AssetImportTask()
    for k,v in dict(filename=str(path),destination_path=folder,destination_name=name,automated=True,replace_existing=True,save=False).items(): t.set_editor_property(k,v)
    T.import_asset_tasks([t]);a=L.load_asset(folder+'/'+name)
    if not a: raise RuntimeError('texture '+str(path))
    for k,v in kw.items(): a.set_editor_property(k,v)
    L.save_loaded_asset(a,False);return a
C=u.TextureCompressionSettings
KIND={'C':dict(srgb=True,compression_settings=C.TC_BC7),'N':dict(srgb=False,compression_settings=C.TC_NORMALMAP),'O':dict(srgb=False,compression_settings=C.TC_MASKS),'M':dict(srgb=False,compression_settings=C.TC_MASKS)}
def new(name,folder,cls,fac):
    p=folder+'/'+name
    if L.does_asset_exist(p): L.delete_asset(p)
    return T.create_asset(name,folder,cls,fac)
MP=u.MaterialProperty
def node(m,k,x,y,**kw):
    e=ME.create_material_expression(m,getattr(u,'MaterialExpression'+k),x,y)
    for a,b in kw.items(): e.set_editor_property(a,b)
    return e
def eng(p):
    a=u.load_object(None,p+'.'+p.split('/')[-1])
    if not a: raise RuntimeError('engine asset '+p)
    return a
def link(a,ao,b,bi):
    if not ME.connect_material_expressions(a,ao,b,bi): raise RuntimeError('link %s.%s to %s.%s'%(a.get_name(),ao,b.get_name(),bi))
def out(a,ao,p):
    if not ME.connect_material_property(a,ao,p): raise RuntimeError('out '+str(p))
WHITE='/Engine/EngineResources/WhiteSquareTexture';BLACK='/Engine/EngineResources/Black';FLAT='/Engine/EngineMaterials/DefaultNormal'
def custom(m,x,y,code,ins,out_type):
    """A small HLSL node. ins: list of (name, source node, source pin)."""
    e=node(m,'Custom',x,y,code=code,output_type=out_type);i=[]
    for n,_,_ in ins: z=u.CustomInput();z.set_editor_property('input_name',n);i.append(z)
    e.set_editor_property('inputs',i)
    for n,a,p in ins: link(a,p,e,n)
    return e
