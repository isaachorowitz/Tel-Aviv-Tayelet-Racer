"""Unreal commandlet: textures, materials and meshes for everything in world/race/art, plus the two HDR skies.
`-only=Name,Name` limits the pass; without it, anything whose source is newer than the last import is refreshed."""
from pathlib import Path
import json,sys,unreal as u
sys.path.insert(0,str(Path(__file__).parent))
from matkit import *
ROOT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).parent;ART=ROOT/'world/race/art'
import os;STAMP=ART/(os.environ.get('RACE_STAMP','imported')+'.json');done=json.loads(STAMP.read_text()) if STAMP.exists() else {}
MAN=json.loads((ART/'manifest.json').read_text());WANT=os.environ.get('RACE_WANT','');MAN['parts']={k:v for k,v in MAN['parts'].items() if k.startswith(WANT)}
def fresh(p): return done.get(p.name)!=p.stat().st_mtime
def mark(p): done[p.name]=p.stat().st_mtime
def masters():
    F='/Game/Race/Materials'
    for name,coat in(('M_Prop',False),('M_Paint',True)):
        m=new(name,F,u.Material,u.MaterialFactoryNew())
        for f in('used_with_instanced_static_meshes','used_with_nanite','used_with_skeletal_mesh'): m.set_editor_property(f,True)
        S=u.MaterialSamplerType
        def tex(p,y,d,s): return node(m,'TextureSampleParameter2D',-900,y,parameter_name=p,texture=eng(d),sampler_type=s)
        c=tex('Color',-300,WHITE,S.SAMPLERTYPE_COLOR);n=tex('Normal',0,FLAT,S.SAMPLERTYPE_NORMAL);o=tex('Orm',300,WHITE,S.SAMPLERTYPE_COLOR)
        o.set_editor_property('sampler_type',S.SAMPLERTYPE_MASKS);o.set_editor_property('texture',L.load_asset(ORM0))
        tint=node(m,'VectorParameter',-900,-520,parameter_name='Tint',default_value=u.LinearColor(1,1,1,1));base=node(m,'Multiply',-560,-360);link(c,'RGB',base,'A');link(tint,'',base,'B')
        rs=node(m,'ScalarParameter',-900,560,parameter_name='RoughScale',default_value=1.);rough=node(m,'Multiply',-560,420);link(o,'G',rough,'A');link(rs,'',rough,'B')
        if coat:
            k=tex('Mask',700,BLACK,S.SAMPLERTYPE_MASKS);k.set_editor_property('texture',L.load_asset(ORM0))
            prev=base
            for i,(p,ch,dv) in enumerate((('Paint','R',u.LinearColor(.02,.36,.4,1)),('Trim','G',u.LinearColor(1,.32,.04,1)))):
                v=node(m,'VectorParameter',-900,-760-i*200,parameter_name=p,default_value=dv);a=node(m,'Multiply',-620,-760-i*200);link(c,'RGB',a,'A');link(v,'',a,'B')
                # The bodywork is stored at 26 percent grey in linear light, so bring it back to full strength.
                g=node(m,'Multiply',-460,-760-i*200,const_b=3.8);link(a,'',g,'A');q=node(m,'LinearInterpolate',-260+i*160,-500);link(prev,'',q,'A');link(g,'',q,'B');link(k,ch,q,'Alpha');prev=q
            base=prev;m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_CLEAR_COAT);out(k,'R',MP.MP_CUSTOM_DATA0);r=node(m,'Constant',-200,760,r=.09);out(r,'',MP.MP_CUSTOM_DATA1)
            met=node(m,'LinearInterpolate',-200,560,const_b=.35);link(o,'B',met,'A');link(k,'R',met,'Alpha');out(met,'',MP.MP_METALLIC)
            ro=node(m,'LinearInterpolate',-200,420,const_b=.38);link(rough,'',ro,'A');link(k,'R',ro,'Alpha');out(ro,'',MP.MP_ROUGHNESS)
        else: out(o,'B',MP.MP_METALLIC);out(rough,'',MP.MP_ROUGHNESS)
        glow=node(m,'ScalarParameter',-560,200,parameter_name='Glow',default_value=0.);e=node(m,'Multiply',-200,200);link(base,'',e,'A');link(glow,'',e,'B');out(e,'',MP.MP_EMISSIVE_COLOR)
        out(base,'',MP.MP_BASE_COLOR);out(n,'RGB',MP.MP_NORMAL);out(o,'R',MP.MP_AMBIENT_OCCLUSION)
        ME.recompile_material(m);L.save_loaded_asset(m,False)
import hashlib;RECIPE=hashlib.md5(Path(__file__).read_text().split('def sky')[1].split('ORM0=')[0].encode()).hexdigest()
def sky():
    F='/Game/Race/Sky'
    for k,s in MAN['skies'].items():
        p=Path(s['file']).expanduser();q=Path(s['light']).expanduser()
        if fresh(p) or done.get('sky_recipe_'+k)!=RECIPE or not L.does_asset_exist(F+'/M_Sky_'+k):
            # Imported once as a flat panorama for the dome and once as a cube for the light.
            j=ART/('Sky_%s_8k.exr'%k)
            t=texture(j,F,'Sky_'+k,compression_settings=C.TC_HDR_COMPRESSED,srgb=False,mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS,address_x=u.TextureAddress.TA_WRAP,address_y=u.TextureAddress.TA_CLAMP,max_texture_size=8192)
            texture(q,F,'HDRI_'+k)
            m=new('M_Sky_'+k,F,u.Material,u.MaterialFactoryNew());m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT);m.set_editor_property('two_sided',True);m.set_editor_property('is_sky',True)
            d=node(m,'CameraVectorWS',-1100,0);turn=node(m,'ScalarParameter',-1100,160,parameter_name='Turn',default_value=s['turn']/360.);gain=node(m,'ScalarParameter',-1100,240,parameter_name='Gain',default_value=s['gain'])
            uv=node(m,'Custom',-820,0,code='float3 d=-normalize(D);float u=atan2(d.y,d.x)/6.2831853+.5+T;float v=acos(clamp(d.z,-1,1))/3.14159265;return float2(frac(u),min(v,.499));',output_type=u.CustomMaterialOutputType.CMOT_FLOAT2)
            i=[];
            for n_ in('D','T'): z=u.CustomInput();z.set_editor_property('input_name',n_);i.append(z)
            uv.set_editor_property('inputs',i);link(d,'',uv,'D');link(turn,'',uv,'T')
            x=node(m,'TextureSample',-560,0,texture=t,sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR,mip_value_mode=u.TextureMipValueMode.TMVM_MIP_LEVEL);link(uv,'',x,'UVs')
            z=node(m,'Constant',-700,200,r=0.);link(z,'',x,'Level');g=node(m,'Multiply',-300,0);link(x,'RGB',g,'A');link(gain,'',g,'B')
            q=node(m,'Custom',-60,0,code='float l=dot(X,float3(.3,.59,.11));float k=saturate((X.b-X.r)/max(X.b,1e-4)*2.6);float3 c=max(0,lerp(l,X,1.5));return c*lerp(1,float3(.50,.80,1.16),k);' if k=='Day' else 'return X;',output_type=u.CustomMaterialOutputType.CMOT_FLOAT3);z=u.CustomInput();z.set_editor_property('input_name','X');q.set_editor_property('inputs',[z]);link(g,'',q,'X');out(q,'',MP.MP_EMISSIVE_COLOR)
            ME.recompile_material(m);L.save_loaded_asset(m,False);mark(p);done['sky_recipe_'+k]=RECIPE;u.log('ART_SKY '+k)
ORM0='/Game/Race/Materials/T_White_O'
made={}
def pictures(s,name):
    tx=s.get('tex',name);ims={k:ART/('T_%s_%s.png'%(tx,k)) for k in 'CNOM'};return tx,{k:p for k,p in ims.items() if p.exists()}
def load_mat(F,name,s):
    """One material instance: textures named after `tex`, plus any scalars and vectors."""
    tx,ims=pictures(s,name);mi='MI_'+s.get('mi',tx)
    if F+mi in made: return made[F+mi]
    master='/Game/Race/Materials/'+s.get('master','M_Paint' if 'M' in ims else 'M_Prop')
    if not L.does_asset_exist(F+'/'+mi): T.create_asset(mi,F,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    i=L.load_asset(F+'/'+mi);ME.set_material_instance_parent(i,L.load_asset(master))
    for k,p in dict(C='Color',N='Normal',O='Orm',M='Mask').items():
        if k in ims: ME.set_material_instance_texture_parameter_value(i,p,L.load_asset(F+'/T_%s_%s'%(tx,k)))
    for k,v in s.get('scalars',{}).items(): ME.set_material_instance_scalar_parameter_value(i,k,v)
    for k,v in s.get('vectors',{}).items(): ME.set_material_instance_vector_parameter_value(i,k,u.LinearColor(*v,1))
    L.save_loaded_asset(i,False);made[F+mi]=i;return i
def all_textures(parts):
    """Everything new in one import, so the compressor works on many at once."""
    todo={}
    for name,s in parts:
        for k in s.get('mats',[s]):
            if isinstance(k,dict):
                for c,p in pictures(k,name)[1].items():
                    if fresh(p) or not L.does_asset_exist(s['folder']+'/'+p.stem): todo[(s['folder'],p)]=c
    rows=list(todo.items())
    for i in range(0,len(rows),24):
        g=rows[i:i+24];ts=[]
        for (F,p),c in g:
            t=u.AssetImportTask()
            for k,v in dict(filename=str(p),destination_path=F,destination_name=p.stem,automated=True,replace_existing=True,save=False).items(): t.set_editor_property(k,v)
            ts.append(t)
        T.import_asset_tasks(ts)
        for (F,p),c in g:
            a=L.load_asset(F+'/'+p.stem)
            if not a: raise RuntimeError('texture '+str(p))
            for k,v in KIND[c].items(): a.set_editor_property(k,v)
        for (F,p),c in g: L.save_loaded_asset(L.load_asset(F+'/'+p.stem),False);mark(p)
        STAMP.write_text(json.dumps(done));u.log('ART_TEX %d/%d'%(min(i+24,len(rows)),len(rows)))
def run():
    if not L.does_asset_exist(ORM0): texture(ART/'T_White_O.png','/Game/Race/Materials','T_White_O',**KIND['O'])
    if not L.does_asset_exist('/Game/Race/Materials/M_Paint') or MAN.get('masters')!=done.get('masters'): masters();done['masters']=MAN.get('masters')
    sky();bad=[n for n in MAN['parts'] if not (ART/(n+'.tlv')).exists()];parts=[(n,s) for n,s in MAN['parts'].items() if n not in bad];all_textures(parts);wait=[]
    def flush():
        if not wait: return
        f=u.CityBuilder.close_survey_batch();bad.extend(f)
        for q in wait: mark(q)
        STAMP.write_text(json.dumps(done));wait.clear();u.log('ART_MESH %d/%d'%(i+1,len(parts)))
    for i,(name,s) in enumerate(parts):
        f=ART/(name+'.tlv');F=s['folder'];mats=[load_mat(F,name,k) if isinstance(k,dict) else L.load_asset(k) for k in s.get('mats',[s])]
        if not fresh(f) and L.does_asset_exist(F+'/'+name): continue
        if not wait: u.CityBuilder.open_survey_batch()
        if u.CityBuilder.import_survey_mesh(F+'/'+name,str(f),mats,bool(s.get('solid')),bool(s.get('nanite',True)),float(s.get('field',.5))): wait.append(f)
        else: bad.append(name)
        if len(wait)>=24: flush()
    flush();STAMP.write_text(json.dumps(done));u.log('ART_READY ok=%d bad=%s'%(len(parts),bad))
run()
