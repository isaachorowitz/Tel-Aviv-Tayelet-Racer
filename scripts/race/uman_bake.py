"""Unreal commandlet: textures, materials, meshes and the level /Game/Race/Uman/Uman. Touches nothing outside /Game/Race/Uman.
UMAN_ONLY=materials,meshes,art,level limits the pass. The city's own level is never opened."""
from pathlib import Path
import json,os,sys,unreal as u
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
from matkit import *
ROOT=HERE.parents[1];SRC=ROOT/'world/race/uman';F='/Game/Race/Uman';MAP=F+'/Uman'
ONLY=os.environ.get('UMAN_ONLY','textures,materials,meshes,art,audio,level').split(',')
CT=u.CustomMaterialOutputType;S=u.MaterialSamplerType;CITY='/Game/City/Materials/'
D=json.loads((SRC/'level.json').read_text());ART=json.loads((SRC/'art.json').read_text()) if (SRC/'art.json').exists() else {}
def flags(m,*n):
    for f in n: m.set_editor_property(f,True)
def done(m): ME.recompile_material(m);L.save_loaded_asset(m,False)
if 'textures' in ONLY:
    for p in sorted(SRC.glob('T_*.png')):
        k=p.stem.rsplit('_',1)[1];kw=dict(KIND['N']) if k=='N' else dict(KIND['C'])
        if p.stem in('T_Poplar','T_Chestnut','T_Crowd'): kw=dict(srgb=True,compression_settings=C.TC_BC7,mip_gen_settings=u.TextureMipGenSettings.TMGS_SHARPEN4)
        if k=='N': kw['max_texture_size']=512   # small things, seen in passing
        texture(p,F,p.stem,**kw)
LIT='''float3 A=V.rgb*V.rgb*2.;float w=saturate((C.r-C.b*1.45-.06)*3.2)*W;return C*(A*1.7+w+(1-V.a)*G+F)/max(E,1e-7);'''
def lit(name,masked=False,ring=False,people=False):
    """Paint times baked lamplight, plus whatever shines by itself. Held at the same screen brightness in any exposure, as the crowd is."""
    m=new(name,F,u.Material,u.MaterialFactoryNew());flags(m,'used_with_instanced_static_meshes','used_with_nanite')
    c=node(m,'TextureSampleParameter2D',-1000,-300,parameter_name='Color',texture=eng(WHITE),sampler_type=S.SAMPLERTYPE_COLOR);n=node(m,'TextureSampleParameter2D',-1000,0,parameter_name='Normal',texture=eng(FLAT),sampler_type=S.SAMPLERTYPE_NORMAL)
    uv=node(m,'TextureCoordinate',-1400,-200);ti=node(m,'ScalarParameter',-1400,-100,parameter_name='Tile',default_value=1.);mu=node(m,'Multiply',-1200,-200);link(uv,'',mu,'A');link(ti,'',mu,'B')
    link(mu,'',c,'UVs');link(mu,'',n,'UVs')
    t=node(m,'VectorParameter',-1000,-520,parameter_name='Tint',default_value=u.LinearColor(1,1,1,1));b=node(m,'Multiply',-700,-360);link(c,'RGB',b,'A');link(t,'',b,'B');out(b,'',MP.MP_BASE_COLOR);
    if masked:   # a card is lit the same from both sides
        m.set_editor_property('tangent_space_normal',False);vn=node(m,'VertexNormalWS',-900,150);nn=custom(m,-700,100,'return normalize(float3(N.xy*.35,.8));',[('N',vn,'')],CT.CMOT_FLOAT3);out(nn,'',MP.MP_NORMAL);z0=node(m,'Constant',-700,200,r=0.);out(z0,'',MP.MP_SPECULAR)
    else: out(n,'RGB',MP.MP_NORMAL)
    P={k:node(m,'ScalarParameter',-1000,300+i*90,parameter_name=k,default_value=v) for i,(k,v) in enumerate(dict(Rough=.85,Warm=0.,Glow=3.2,Fill=.0).items())};out(P['Rough'],'',MP.MP_ROUGHNESS)
    v=node(m,'VertexColor',-1000,700);v4=node(m,'AppendVector',-820,700);link(v,'',v4,'A');link(v,'A',v4,'B');e=node(m,'EyeAdaptation',-1000,850)
    x=custom(m,-400,400,LIT,[('C',b,''),('V',v4,''),('W',P['Warm'],''),('G',P['Glow'],''),('F',P['Fill'],''),('E',e,'')],CT.CMOT_FLOAT3);out(x,'',MP.MP_EMISSIVE_COLOR)
    if masked: m.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED);m.set_editor_property('two_sided',True);out(c,'A',MP.MP_OPACITY_MASK)
    if ring or people:
        lp=node(m,'LocalPosition',-1000,1100);cl=node(m,'Time',-1000,1200);r=node(m,'PerInstanceRandom',-1000,1300)
        if ring: k=custom(m,-600,1150,'float a=T*.42+R*6.2832;float c=cos(a),s=sin(a);float g=floor((atan2(P.y,P.x)/6.2832+.5)*15.99);float h=pow(abs(sin(T*3.3+g*1.3)),1.5)*11.;return float3(c*P.x-s*P.y-P.x,s*P.x+c*P.y-P.y,h);',[('P',lp,''),('T',cl,''),('R',r,'')],CT.CMOT_FLOAT3)
        else: k=custom(m,-600,1150,'float h=saturate(P.z/175.),s=6.2832*R;return float3(sin(T*2.1+s)*4.*h,cos(T*1.7+s)*3.*h,pow(abs(sin(T*3.1+s)),1.6)*7.*step(.45,frac(R*3.7)));',[('P',lp,''),('T',cl,''),('R',r,'')],CT.CMOT_FLOAT3)
        out(k,'',MP.MP_WORLD_POSITION_OFFSET)
    done(m);return m
def inst(name,parent,tex=None,nor=None,tint=None,**sc):
    p=F+'/'+name
    if not L.does_asset_exist(p): T.create_asset(name,F,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    i=L.load_asset(p);ME.set_material_instance_parent(i,L.load_asset(F+'/'+parent))
    for k,v in(('Color',tex),('Normal',nor)):
        if v: ME.set_material_instance_texture_parameter_value(i,k,L.load_asset(v if v.startswith('/') else F+'/'+v))
    if tint: ME.set_material_instance_vector_parameter_value(i,'Tint',u.LinearColor(*tint,1))
    for k,v in sc.items(): ME.set_material_instance_scalar_parameter_value(i,k,v)
    L.save_loaded_asset(i,False);return i
def waters():
    m=new('M_UWater',F,u.Material,u.MaterialFactoryNew());flags(m,'used_with_nanite');t=node(m,'Time',-1200,300);w=node(m,'WorldPosition',-1200,0);cam=node(m,'CameraVectorWS',-1200,500);e=node(m,'EyeAdaptation',-1200,600)
    n=custom(m,-700,0,'float2 p=P.xy*.01;float2 g=0;float a=1;for(int i=0;i<5;i++){float t=i*2.4+.7;float2 d=float2(cos(t),sin(t));float f=.9+i*.83;float q=dot(p,d)*f+T*(.8+.25*i);g+=d*cos(q)*a*.045;a*=.82;}return normalize(float3(-g,1));',[('P',w,''),('T',t,'')],CT.CMOT_FLOAT3)
    m.set_editor_property('tangent_space_normal',False);out(n,'',MP.MP_NORMAL);c=node(m,'Constant3Vector',-500,-200,constant=u.LinearColor(.012,.022,.026,1));out(c,'',MP.MP_BASE_COLOR);r=node(m,'Constant',-500,-100,r=.09);out(r,'',MP.MP_ROUGHNESS)
    # The evening sky lies on the water even where nothing traces reflections.
    k=custom(m,-300,300,'float f=pow(1-saturate(dot(N,V)),4);float3 s=lerp(float3(.55,.30,.26),float3(.20,.22,.36),saturate(N.x*6+.5));return s*(.035+f*.42)/max(E,1e-7);',[('N',n,''),('V',cam,''),('E',e,'')],CT.CMOT_FLOAT3);out(k,'',MP.MP_EMISSIVE_COLOR);done(m)
    m=new('M_UFalls',F,u.Material,u.MaterialFactoryNew());m.set_editor_property('two_sided',True);uv=node(m,'TextureCoordinate',-1200,0);t=node(m,'Time',-1200,300);e=node(m,'EyeAdaptation',-1200,600)
    k=custom(m,-700,0,'struct Q{float h(float2 p){return frac(sin(dot(p,float2(127.1,311.7)))*43758.5453);}float n(float2 p){float2 i=floor(p),f=frac(p);f=f*f*(3-2*f);return lerp(lerp(h(i),h(i+float2(1,0)),f.x),lerp(h(i+float2(0,1)),h(i+1),f.x),f.y);}}q;float a=q.n(float2(U.x*9,U.y*1.3-T*2.6)),b=q.n(float2(U.x*23+3,U.y*2.1-T*3.7));float w=saturate(a*.75+b*.55-.12);return lerp(float3(.22,.27,.29),float3(.92,.96,.97),smoothstep(.1,.8,w));',[('U',uv,''),('T',t,'')],CT.CMOT_FLOAT3);out(k,'',MP.MP_BASE_COLOR);r=node(m,'Constant',-300,200,r=.35);out(r,'',MP.MP_ROUGHNESS)
    k2=custom(m,-300,400,'return C*float3(.24,.29,.34)/max(E,1e-7);',[('C',k,''),('E',e,'')],CT.CMOT_FLOAT3);out(k2,'',MP.MP_EMISSIVE_COLOR);done(m)
    # A glow behind the roofs across the lake.
    m=new('M_UGlow',F,u.Material,u.MaterialFactoryNew());m.set_editor_property('blend_mode',u.BlendMode.BLEND_ADDITIVE);m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
    # Seen square on, from the water. From the town's side it fades away, or it would stand over the roofs like a moon.
    m.set_editor_property('two_sided',True);uv=node(m,'TextureCoordinate',-1200,0);v=node(m,'CameraVectorWS',-1200,150);t=node(m,'Time',-1200,300);e=node(m,'EyeAdaptation',-1200,600)
    k=custom(m,-500,0,'float g=saturate(1-length(U*2-1));g=g*g*(3-2*g)*smoothstep(.62,.88,V.x)*(.92+.08*sin(T*1.3));return float3(1.,.52,.20)*g*1.5/max(E,1e-7);',[('U',uv,''),('V',v,''),('T',t,''),('E',e,'')],CT.CMOT_FLOAT3);out(k,'',MP.MP_EMISSIVE_COLOR);done(m)
if 'materials' in ONLY:
    lit('M_ULit');lit('M_UCard',True);lit('M_URing',ring=True);lit('M_UMan',people=True);waters()
G=dict(Asphalt=dict(tex=CITY+'T_Asphalt_diff',nor=CITY+'T_Asphalt_nor_dx',Tile=1.,Rough=.88,tint=(.85,.85,.9)),Yard=dict(tex=CITY+'T_Asphalt_diff',nor=CITY+'T_Asphalt_nor_dx',Tile=.6,Rough=.92,tint=(1.35,1.22,1.08)),Setts=dict(tex='T_Setts',Tile=1.6,Rough=.7),Slabs=dict(tex=CITY+'T_Paving_diff',nor=CITY+'T_Paving_nor_dx',Tile=1.2,Rough=.8,tint=(.62,.78,.95)),Grass=dict(tex=CITY+'T_Grass_diff',nor=CITY+'T_Grass_nor_dx',Tile=1.,Rough=.95,tint=(.8,.85,.6)),Dirt=dict(tex=CITY+'T_Asphalt_diff',Tile=.8,Rough=.95,tint=(1.2,.95,.7)),
 Kerb=dict(tint=(.36,.35,.33)),Roof=dict(tint=(.10,.095,.09)),Paint=dict(tint=(.72,.71,.66),Rough=.6,Fill=.05),Rock=dict(tex='T_Rock',Tile=.6,Rough=.85),Stone=dict(tex='T_Stone',Tile=.5,Rough=.8),Planks=dict(tex='T_Planks',Tile=1.,Rough=.7),Wood=dict(tint=(.16,.095,.05)),Metal=dict(tint=(.42,.43,.45),Rough=.45),Black=dict(tint=(.02,.02,.022),Rough=.5),White=dict(tint=(.74,.75,.76),Rough=.5),
 Five=dict(tex='T_Five',Warm=2.1,Rough=.9),Nine=dict(tex='T_Nine',Warm=2.1,Rough=.9),FiveB=dict(tex='T_Five',Warm=2.1,Rough=.9,tint=(1.12,.98,.84)),FiveC=dict(tex='T_Five',Warm=2.1,Rough=.9,tint=(.80,.88,.94)),NineB=dict(tex='T_Nine',Warm=2.1,Rough=.9,tint=(1.1,1.02,.92)),NineC=dict(tex='T_Nine',Warm=2.1,Rough=.9,tint=(.82,.92,1.)),Bulb=dict(tint=(1.,.70,.34),Glow=5.5),BulbGreen=dict(tint=(.1,1.,.3),Glow=3.),ClothRed=dict(tex='T_ClothRed',Glow=2.),ClothBlue=dict(tex='T_ClothBlue',Glow=2.),ClothGreen=dict(tex='T_ClothGreen',Glow=2.),ClothWhite=dict(tex='T_ClothWhite',Glow=1.4))
for i in range(7): G['Signs%d'%i]=dict(tex='T_Signs%d'%i,Rough=.6,Glow=.62)
MATS={k:'MI_U'+k for k in G};MATS.update(Water='M_UWater',Falls='M_UFalls')
if 'materials' in ONLY:
    for k,v in G.items(): inst('MI_U'+k,'M_ULit',**v)
    for k,v in dict(Poplar=dict(tex='T_Poplar',Fill=.035),Chestnut=dict(tex='T_Chestnut',Fill=.035),Crowd=dict(tex='T_Crowd',Fill=.26)).items(): inst('MI_U'+k,'M_UCard',**v)
    for k,v in ART.items():
        if v.get('tex'): inst('MI_U'+k,v.get('parent','M_ULit'),tex='T_%s_C'%v['tex'],nor='T_%s_N'%v['tex'] if v.get('nor') else None,Fill=v.get('fill',.10),Rough=.8)
def mats(names): return [L.load_asset(F+'/'+(MATS.get(n) or 'MI_U'+n)) for n in names]
def bring(rows,nanite):
    u.CityBuilder.open_survey_batch()
    for n,p,m,solid in rows:
        if not u.CityBuilder.import_survey_mesh(F+'/'+n,str(p),mats(m),solid,nanite,0. if not solid else .5): raise RuntimeError('mesh '+n)
    bad=u.CityBuilder.close_survey_batch()
    if bad: raise RuntimeError(str(bad))
if 'meshes' in ONLY: bring([(m['name'],SRC/'mesh'/(m['name']+'.tlv'),m['mats'],bool(m.get('track'))) for m in D['meshes']],False)
if 'art' in ONLY: bring([(k,SRC/'art'/(k+'.tlv'),v['mats'],False) for k,v in ART.items() if v.get('mats')],False)
if 'audio' in ONLY:
    t=u.AssetImportTask()
    for k,v in dict(filename=str(SRC/'audio/Uman_Niggun.wav'),destination_path=F,destination_name='Uman_Niggun',automated=True,replace_existing=True,save=False).items(): t.set_editor_property(k,v)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]);w=L.load_asset(F+'/Uman_Niggun')
    for k,v in dict(looping=True,sound_asset_compression_type=u.SoundAssetCompressionType.BINK_AUDIO,loading_behavior=u.SoundWaveLoadingBehavior.PRIME_ON_LOAD).items(): w.set_editor_property(k,v)
    L.save_loaded_asset(w,False)
if 'level' in ONLY:
    ed=u.get_editor_subsystem(u.LevelEditorSubsystem);act=u.get_editor_subsystem(u.EditorActorSubsystem);n=0;missing=set()
    if L.does_asset_exist(MAP):
        if not ed.load_level(MAP): raise RuntimeError('load')
        for a in act.get_all_level_actors():
            if a.get_actor_label().startswith('U_'): act.destroy_actor(a)
    elif not ed.new_level(MAP,False): raise RuntimeError('new')
    H=D['home']
    def mesh(k):
        for f in('Race/Uman','Race/Dress','Race/Street','Race/Beach','City/FrishmanMeshes','City/Meshes'):
            p='/Game/%s/%s'%(f,k)
            if L.does_asset_exist(p): return L.load_asset(p)
        missing.add(k)
    def solo(k,m,o,rot=None,scale=None):
        global n
        a=act.spawn_actor_from_class(u.StaticMeshActor,u.Vector((o[0]+H[0])*100,(o[1]+H[1])*100,o[2]*100),rot or u.Rotator());a.set_actor_label('U_'+k);a.set_editor_property('tags',['Uman']);c=a.get_component_by_class(u.StaticMeshComponent);c.set_static_mesh(m);c.set_editor_property('mobility',u.ComponentMobility.STATIC);n+=1
        if scale: a.set_actor_scale3d(u.Vector(*scale))
        return c
    for r in D['meshes']:
        c=solo(r['name'],mesh(r['name']),r['origin']);c.set_collision_profile_name('RaceTrack' if r.get('track') else 'NoCollision');c.set_editor_property('cast_shadow',bool(r.get('shadow',not r.get('track'))))
        if r['name'].startswith('TrackU_Lights'): c.set_editor_property('ld_max_draw_distance',28000)
    for k in D['sets']:
        m=mesh(k['mesh'])
        if not m: continue
        cells={}
        for r in k['at']: cells.setdefault((int(r[0]//170),int(r[1]//170)),[]).append(r)
        for kk,rr in cells.items():
            o=rr[0];a=act.spawn_actor_from_class(u.StreetInstances,u.Vector((o[0]+H[0])*100,(o[1]+H[1])*100,o[2]*100),u.Rotator());a.set_actor_label('U_%s_%d_%d'%(k['mesh'],*kk));a.set_editor_property('tags',['Uman'])
            a.populate(m,[u.Transform(location=[(r[0]+H[0])*100,(r[1]+H[1])*100,r[2]*100],rotation=u.Rotator(roll=0,pitch=r[4],yaw=r[3]),scale=r[5:8]) for r in rr],False,int(k['cull']*100));n+=1
            c=a.get_component_by_class(u.InstancedStaticMeshComponent)
            if k['mesh'].startswith(('P_U','TrackU_Ring')): c.set_editor_property('world_position_offset_disable_distance',14000);c.set_editor_property('shadow_cache_invalidation_behavior',u.ShadowCacheInvalidationBehavior.RIGID)
            if k['mesh'].startswith('TrackU_Crowd') or (k['mesh'].startswith('TrackU_') and k['cull']>1000): c.set_editor_property('cast_shadow',False)
    for g in D['glow']:
        c=solo('Glow',L.load_asset('/Engine/BasicShapes/Plane'),g,u.Rotator(roll=0,pitch=90,yaw=0),(110,250,1));c.set_material(0,L.load_asset(F+'/M_UGlow'));c.set_editor_property('cast_shadow',False);c.set_collision_profile_name('NoCollision')
    # The singing comes from behind those houses: nothing at the bus, plain across the lake, gone in the park.
    g=D['song'];w=L.load_asset(F+'/Uman_Niggun')
    if not w: missing.add('Uman_Niggun')
    else:
        a=act.spawn_actor_from_class(u.AmbientSound,u.Vector((g[0]+H[0])*100,(g[1]+H[1])*100,g[2]*100));a.set_actor_label('U_Niggun');a.set_editor_property('tags',['Uman']);c=a.get_component_by_class(u.AudioComponent);c.set_editor_property('sound',w);c.set_editor_property('volume_multiplier',.55)
        k=u.SoundAttenuationSettings()
        for q,v in dict(attenuate=True,spatialize=True,distance_algorithm=u.AttenuationDistanceModel.NATURAL_SOUND,d_b_attenuation_at_max=-40.,attenuation_shape_extents=u.Vector(9000,0,0),falloff_distance=42000.).items(): k.set_editor_property(q,v)
        c.set_editor_property('override_attenuation',True);c.set_editor_property('attenuation_overrides',k);n+=1
    if not ed.save_current_level(): raise RuntimeError('save')
    u.log('UMAN_BAKED actors=%d missing=%s'%(n,sorted(missing)))
