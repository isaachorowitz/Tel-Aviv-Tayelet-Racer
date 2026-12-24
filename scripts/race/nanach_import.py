"""Unreal commandlet: materials, pictures, meshes and sounds of Na Nach. The racer himself comes in with import_cast.py.
NANACH_ONLY=materials|meshes|audio does one part."""
from pathlib import Path
import os,sys,unreal as u
sys.path.insert(0,str(Path(__file__).parent))
from matkit import *
ROOT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).parent;ART=ROOT/'world/race/art';F='/Game/Race/NaNach';S=u.MaterialSamplerType;CT=u.CustomMaterialOutputType;ONLY=os.environ.get('NANACH_ONLY','')
def flags(m,*n):
    for f in n: m.set_editor_property(f,True)
def done(m): ME.recompile_material(m);L.save_loaded_asset(m,False);u.log('NANACH_MAT '+m.get_name())
def lit(m,c,k):
    """The same small light of its own that the other people on the course have."""
    e=node(m,'EyeAdaptation',-700,1100);out(custom(m,-400,1000,'return C*(%s)/max(E,1e-7);'%k,[('C',*c),('E',e,'')],CT.CMOT_FLOAT3),'',MP.MP_EMISSIVE_COLOR)
def data(m,vals): return [node(m,'PerInstanceCustomData',-1500,i*90,data_index=i,const_default_value=v) for i,v in enumerate(vals)]
def sheet(t):
    """Stickers, paint, banners and flying paper: one quad, one sheet, and four numbers that say which part of it. In the sun the colours need more depth than on paper. The tint is next, and last how much it glows."""
    m=new('M_NaNachPrint',F,u.Material,u.MaterialFactoryNew());flags(m,'used_with_instanced_static_meshes','two_sided');m.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED);d=data(m,(0,0,1,1,1,1,1,0))
    uv=custom(m,-1150,0,'return float2(X,Y)+U*float2(W,H);',[('U',node(m,'TextureCoordinate',-1500,-120),''),('X',d[0],''),('Y',d[1],''),('W',d[2],''),('H',d[3],'')],CT.CMOT_FLOAT2)
    c=node(m,'TextureSample',-900,0,texture=t,sampler_type=S.SAMPLERTYPE_COLOR);link(uv,'',c,'UVs');b=custom(m,-600,0,'return lerp(pow(C,1.45),C,saturate(K*4.))*float3(R,G,B);',[('K',d[7],''),('C',c,'RGB'),('R',d[4],''),('G',d[5],''),('B',d[6],'')],CT.CMOT_FLOAT3)
    out(b,'',MP.MP_BASE_COLOR);out(c,'A',MP.MP_OPACITY_MASK);r=node(m,'Constant',-600,300,r=.62);out(r,'',MP.MP_ROUGHNESS)
    e=node(m,'EyeAdaptation',-700,1100);out(custom(m,-400,1000,'return C*(.05+K)/max(E,1e-7);',[('C',b,''),('K',d[7],''),('E',e,'')],CT.CMOT_FLOAT3),'',MP.MP_EMISSIVE_COLOR);done(m)
def dance():
    """Two poses in one still mesh. The second is an offset in the vertex paint; the swing between them, the hop, the landing and the flying curls all run on the beat of the song."""
    m=new('M_NaNachDance',F,u.Material,u.MaterialFactoryNew());flags(m,'used_with_instanced_static_meshes');C_='/Game/Race/Cast/Simcha/T_Simcha_';W='/Game/Race/Materials/T_White_O'
    def tex(k,y,d,s): return node(m,'TextureSample',-900,y,texture=L.load_asset(C_+k) if L.does_asset_exist(C_+k) else d,sampler_type=s)
    c=tex('C',-300,None,S.SAMPLERTYPE_COLOR);n=tex('N',0,None,S.SAMPLERTYPE_NORMAL);o=tex('O',300,None,S.SAMPLERTYPE_MASKS);p=lambda k,v,y:node(m,'ScalarParameter',-1500,y,parameter_name=k,default_value=v)
    w=custom(m,-800,760,"""float b=(T-Ph)*2.3333333*Q+O;float s=abs(sin(3.14159265*b));float m=smoothstep(0,1,.5-.5*cos(3.14159265*b));
float3 c=(V.rgb*255.-128.)/127.;float3 q=P+c*abs(c)*120.*m;float air=pow(s,.75);q.z*=1.-.06*pow(1.-s,4.)*step(1.,H);q.z+=air*H;
float l=abs(sin(3.14159265*b-.75));q.y+=V.a*sign(P.y)*(3.+13.*l)*saturate(H*.1);q.z+=V.a*V.a*17.*l*saturate(H*.1);
float a=.30*sin(1.5707963*b+O*2.)*saturate(H*.1);float2 r=float2(cos(a),sin(a));q.xy=float2(q.x*r.x-q.y*r.y,q.x*r.y+q.y*r.x);return q-P;""",
        [('P',node(m,'LocalPosition',-1500,600),''),('V',vertex(m),''),('T',node(m,'Time',-1500,800),''),('Ph',p('Phase',0.,880),''),('Q',p('Quick',1.,960),''),('H',p('Hop',26.,1040),''),('O',node(m,'PerInstanceCustomData',-1500,1120,data_index=0,const_default_value=0.),'')],CT.CMOT_FLOAT3)
    t=node(m,'Transform',-500,760,transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD);link(w,'',t,'');out(t,'',MP.MP_WORLD_POSITION_OFFSET)
    out(c,'RGB',MP.MP_BASE_COLOR);out(n,'RGB',MP.MP_NORMAL);out(o,'G',MP.MP_ROUGHNESS);lit(m,(c,'RGB'),'.12');done(m)
def vertex(m):
    v=node(m,'VertexColor',-1700,680);a=node(m,'AppendVector',-1550,680);link(v,'',a,'A');link(v,'A',a,'B');return a
def note():
    m=new('M_NaNachNote',F,u.Material,u.MaterialFactoryNew());flags(m,'used_with_instanced_static_meshes');d=data(m,(1,.3,.2));c=custom(m,-900,0,'return float3(R,G,B);',[('R',d[0],''),('G',d[1],''),('B',d[2],'')],CT.CMOT_FLOAT3);f=node(m,'Fresnel',-900,400)
    out(c,'',MP.MP_BASE_COLOR);r=node(m,'Constant',-600,300,r=.22);out(r,'',MP.MP_ROUGHNESS);e=node(m,'EyeAdaptation',-700,1100);out(custom(m,-400,1000,'return (C*.55+(C*.6+.4)*pow(Z,1.5)*1.6)/max(E,1e-7);',[('C',c,''),('Z',f,''),('E',e,'')],CT.CMOT_FLOAT3),'',MP.MP_EMISSIVE_COLOR);done(m)
def prop(name,folder,tex,size):
    """One instance of the shared prop material. The pictures are called UI_ so that the browser build keeps their size."""
    ims={k:texture(ART/('T_%s_%s.png'%(tex,k)),folder,'%sT_%s_%s'%('UI_' if folder==F else '',tex,k),max_texture_size=size,**KIND[k]) for k in 'CNO'}
    mi='MI_'+tex
    if not L.does_asset_exist(folder+'/'+mi): T.create_asset(mi,folder,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    i=L.load_asset(folder+'/'+mi);ME.set_material_instance_parent(i,L.load_asset('/Game/Race/Materials/M_Prop'))
    for k,p in dict(C='Color',N='Normal',O='Orm').items(): ME.set_material_instance_texture_parameter_value(i,p,ims[k])
    L.save_loaded_asset(i,False);return i
def mesh(folder,name,mats):
    if not u.CityBuilder.import_survey_mesh(folder+'/'+name,str(ART/(name+'.tlv')),mats,False,False,.0): raise RuntimeError('mesh '+name)
if ONLY in('','materials'):
    sheet(texture(ART/'T_NaNachPrint_C.png',F,'UI_NaNachPrint',srgb=True,compression_settings=C.TC_BC7,address_x=u.TextureAddress.TA_CLAMP,address_y=u.TextureAddress.TA_CLAMP));dance();note()
if ONLY in('','meshes'):
    M=lambda n:L.load_asset(F+'/'+n)
    mesh(F,'E_NaNachQuad',[M('M_NaNachPrint')]);mesh(F,'I_NaNachNote',[M('M_NaNachNote')]);mesh(F,'L_NaNachVan',[prop('NaNachVan',F,'NaNachVan',1024),M('M_NaNachPrint')]);mesh('/Game/Race/Kart','Topper_Simcha',[prop('Topper_Simcha','/Game/Race/Kart','Topper_Simcha',512)])
    for n in('Leap','Swing','Clap','Talk'): mesh(F,'Fan_NaNach_'+n,[M('M_NaNachDance')])
    for n in('E_NaNachStop','E_NaNachPost'): mesh(F,n,[L.load_asset('/Game/Race/Materials/M_Building')])
if ONLY in('','audio'):
    D=ROOT/'world/race/audio';G='/Game/Race/Audio';W=sorted([*D.glob('NaNach_*.wav'),*D.glob('V_Simcha_*.wav')]);tasks=[]
    for p in W:
        t=u.AssetImportTask()
        for k,v in dict(filename=str(p),destination_path=G,destination_name=p.stem,automated=True,replace_existing=True,save=False).items(): t.set_editor_property(k,v)
        tasks.append(t)
    T.import_asset_tasks(tasks);LONG=('NaNach_Song','NaNach_Traffic','NaNach_Savta')
    for p in W:
        w=L.load_asset(G+'/'+p.stem);w.set_editor_property('looping',p.stem in LONG);w.set_editor_property('sound_asset_compression_type',u.SoundAssetCompressionType.BINK_AUDIO);w.set_editor_property('loading_behavior',u.SoundWaveLoadingBehavior.PRIME_ON_LOAD if p.stem in LONG else u.SoundWaveLoadingBehavior.RETAIN_ON_LOAD);L.save_loaded_asset(w,False)
    u.log('NANACH_AUDIO %d'%len(W))
u.log('NANACH_READY')
