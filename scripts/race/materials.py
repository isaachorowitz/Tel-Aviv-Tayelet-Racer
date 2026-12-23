"""Unreal commandlet: the hand-written materials. Paving laid in world space, the swaying crowd, smoke, skid marks."""
import sys;from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from matkit import *
ROOT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).parent;ART=ROOT/'world/race/art';F='/Game/Race/Materials';S=u.MaterialSamplerType;CT=u.CustomMaterialOutputType
def flags(m,*n):
    for f in n: m.set_editor_property(f,True)
def done(m): ME.recompile_material(m);L.save_loaded_asset(m,False);u.log('MAT_OK '+m.get_name())
NOISE='struct Q{float h(float2 p){p=frac(p*float2(.1031,.1030));p+=dot(p,p.yx+33.33);return frac((p.x+p.y)*p.x);}float n(float2 p){float2 i=floor(p),f=frac(p);f=f*f*(3-2*f);return lerp(lerp(h(i),h(i+float2(1,0)),f.x),lerp(h(i+float2(0,1)),h(i+1),f.x),f.y);}float f(float2 p){return n(p)*.5+n(p*2.03+17.)*.28+n(p*4.1+5.)*.22;}}q;'
# Loose sand, damp and rubber, as amounts from 0 to 1. On the course U is metres from the centre line, so sand gathers along the edges and rubber on the driven line.
WEAR=NOISE+"""float2 p=LWCToFloat(W).xy*.01+float2(4000,4000);float e=ON?saturate((abs(U.x)-2.3)/2.6):.25;float a=q.f(p*float2(.23,.11)),b=q.f(p*1.9),c=q.f(p*7.3);
float sand=smoothstep(.52-.26*e,.80-.22*e,a*.62+b*.28+c*.10);float wet=smoothstep(.735,.765,q.f(p*.16+71.)*.86+b*.14)*(1-sand);
float r=ON?exp(-pow((U.x-1.1*sin(U.y*.021)-.5*sin(U.y*.047+2.))/1.25,2))*(.55+.45*q.n(float2(U.x*5.,U.y*.25)))*smoothstep(.30,.62,q.f(p*.05+9.)):0;return float3(sand,wet,r);"""
def wear(m,w,on): return custom(m,-900,-820,WEAR.replace('ON','true' if on else 'false'),[('W',w,''),('U',node(m,'TextureCoordinate',-1200,-820),'')],CT.CMOT_FLOAT3)
def paving(name,tex,track=False):
    """8 by 16 m of floor, turned to run along the coast, so track, plaza and paths share one pattern without a seam."""
    t={k:texture(ART/('T_%s_%s.png'%(tex,k)),F,'T_%s_%s'%(tex,k),**KIND[k]) for k in 'CNO'}
    m=new(name,F,u.Material,u.MaterialFactoryNew());flags(m,'used_with_nanite','used_with_instanced_static_meshes');m.set_editor_property('tangent_space_normal',False)
    w=node(m,'WorldPosition',-1500,0);turn=node(m,'ScalarParameter',-1500,160,parameter_name='Turn',default_value=16.)
    uv=custom(m,-1240,0,'float2 p=LWCToFloat(W).xy*.01;float a=radians(T);return float2(dot(p,float2(cos(a),sin(a)))/8.,dot(p,float2(-sin(a),cos(a)))/16.);',[('W',w,''),('T',turn,'')],CT.CMOT_FLOAT2)
    def tx(k,y,s): e=node(m,'TextureSampleParameter2D',-900,y,parameter_name=dict(C='Color',N='Normal',O='Orm')[k],texture=t[k],sampler_type=s);link(uv,'',e,'UVs');return e
    c=tx('C',-300,S.SAMPLERTYPE_COLOR);n=tx('N',0,S.SAMPLERTYPE_NORMAL);o=tx('O',300,S.SAMPLERTYPE_MASKS);k=wear(m,w,track)
    # Slow drifts of tone tens of metres wide hide the repeat.
    v=custom(m,-900,-560,'float2 p=LWCToFloat(W).xy*.01;float n=sin(p.x*.071+1.7*sin(p.y*.043))*sin(p.y*.057+1.3*sin(p.x*.039));float k=sin(p.x*.31+2.1*sin(p.y*.19))*sin(p.y*.27+1.1);return 1.+.10*n+.05*k;',[('W',w,'')],CT.CMOT_FLOAT1)
    base=custom(m,-560,-300,'float3 b=C*V;b*=lerp(1,.42,K.y)*lerp(1,.62,K.z);float low=saturate((1-O.r)*1.6);float s=saturate(K.x*(.62+.9*low)+low*.16);return lerp(b,float3(.42,.335,.215)*(.86+.28*C.g/.15*.5),s*.46);',[('C',c,'RGB'),('V',v,''),('O',o,'RGB'),('K',k,'')],CT.CMOT_FLOAT3)
    nn=custom(m,-560,0,'float a=radians(T);float3 t=N;t.xy*=1-.65*max(K.x,K.y);t=normalize(t);return normalize(float3(t.x*cos(a)-t.y*sin(a),t.x*sin(a)+t.y*cos(a),t.z)*sign(G.z+.0001));',[('N',n,'RGB'),('T',turn,''),('G',node(m,'VertexNormalWS',-900,160),''),('K',k,'')],CT.CMOT_FLOAT3)
    ro=custom(m,-560,420,'return lerp(lerp(lerp(R,.20,K.y*.85),.48,K.z*.7),.92,K.x);',[('R',o,'G'),('K',k,'')],CT.CMOT_FLOAT1)
    out(base,'',MP.MP_BASE_COLOR);out(nn,'',MP.MP_NORMAL);out(ro,'',MP.MP_ROUGHNESS);out(o,'R',MP.MP_AMBIENT_OCCLUSION);sp=node(m,'Constant',-400,460,r=.42);out(sp,'',MP.MP_SPECULAR);done(m)
def road():
    """The closed road: worn asphalt with square tar repairs, cracks, rubber on the line, drifted sand and a few damp patches."""
    m=new('M_Road',F,u.Material,u.MaterialFactoryNew());flags(m,'used_with_nanite');m.set_editor_property('tangent_space_normal',False);A='/Game/City/FrishmanArt/T_Street_'
    w=node(m,'WorldPosition',-1500,0);U=node(m,'TextureCoordinate',-1500,300)
    def uv(k,y): return custom(m,-1240,y,'float2 p=LWCToFloat(W).xy*.01/%s;return p;'%k,[('W',w,'')],CT.CMOT_FLOAT2)
    def tx(n,a,y):
        t=L.load_asset(A+n);e=node(m,'TextureSample',-900,y,texture=t,sampler_type=S.SAMPLERTYPE_NORMAL if 'nor' in n else S.SAMPLERTYPE_COLOR if 'diff' in n else (S.SAMPLERTYPE_MASKS if t.get_editor_property('compression_settings')==u.TextureCompressionSettings.TC_MASKS else S.SAMPLERTYPE_LINEAR_GRAYSCALE if t.get_editor_property('compression_settings')==u.TextureCompressionSettings.TC_GRAYSCALE else S.SAMPLERTYPE_LINEAR_COLOR));link(a,'',e,'UVs');return e
    a=uv('2.3',0);c=tx('diff_12621c0e',a,-300);n=tx('nor_dx_1c83798c',a,0);g=tx('rough_86b95e40',a,300);k=custom(m,-700,-820,'return float3(K.x*lerp(.07,.62,smoothstep(2.1,4.4,abs(U.x))),K.y,K.z);',[('K',wear(m,w,True),''),('U',U,'')],CT.CMOT_FLOAT3)
    # x: tar repair, y: its sealed edge, z: cracks.
    d=custom(m,-900,-1100,NOISE+"""float3 o=0;for(int i=0;i<2;i++){float L=i?11.:17.;float id=floor(U.y/L+i*.37);float r=q.h(float2(id,i*7.+3.));if(r<(i?.42:.50)){float2 c=float2(lerp(-2.6,2.6,q.h(float2(id,i+11.))),(id+.5-i*.37)*L);float2 h=float2(lerp(.45,1.5,q.h(float2(id,i+23.))),lerp(.8,L*.42,q.h(float2(id,i+31.))));float2 v=abs(U-c)-h;v+=.03*(q.n(U*3.)-.5);float s=max(v.x,v.y);o.x=max(o.x,smoothstep(.012,-.012,s));o.y=max(o.y,smoothstep(.055,.03,abs(s)));}}
float2 p=LWCToFloat(W).xy*.01+float2(4000,4000);p+=.9*float2(q.n(p*.5),q.n(p*.5+30.));float e=abs(q.n(p*.42)-.5)+.35*abs(q.n(p*1.7)-.5);o.z=smoothstep(.020,.006,e)*smoothstep(.45,.62,q.n(p*.12+5.));return o;""",[('W',w,''),('U',U,'')],CT.CMOT_FLOAT3)
    base=custom(m,-560,-300,NOISE+'float2 p=LWCToFloat(W).xy*.01;float l=dot(C,.3333);float3 b=lerp(l,C,.18)*float3(.965,.99,1.035);b=b/.16*lerp(.108,.146,q.f(p*.07+40.))*(.80+.40*q.f(p*.9+20.));b*=lerp(1,.60,D.x)*lerp(1,.34,D.y)*lerp(1,.38,D.z);b*=lerp(1,.45,K.y)*lerp(1,.52,K.z);return lerp(b,float3(.42,.335,.215)*(.8+l*1.3),K.x*.84);',[('W',w,''),('C',c,'RGB'),('D',d,''),('K',k,'')],CT.CMOT_FLOAT3)
    nn=custom(m,-560,0,'float3 t=N;t.xy*=.9*(1-.6*max(K.x,K.y));t=normalize(t);float3 g=normalize(G);return normalize(float3(t.x,t.y,0)+g*t.z);',[('N',n,'RGB'),('G',node(m,'VertexNormalWS',-900,160),''),('K',k,'')],CT.CMOT_FLOAT3)
    ro=custom(m,-560,420,'return lerp(lerp(lerp(lerp(.72,.94,R),.50,max(D.y,K.z*.6)),.20,K.y*.85),.93,K.x);',[('R',g,'R'),('D',d,''),('K',k,'')],CT.CMOT_FLOAT1)
    out(base,'',MP.MP_BASE_COLOR);out(nn,'',MP.MP_NORMAL);out(ro,'',MP.MP_ROUGHNESS);sp=node(m,'Constant',-400,560,r=.38);out(sp,'',MP.MP_SPECULAR);done(m)
def floorpaint():
    """White road paint worn through by feet and tyres."""
    m=new('M_FloorPaint',F,u.Material,u.MaterialFactoryNew());flags(m,'used_with_instanced_static_meshes');m.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED);w=node(m,'WorldPosition',-1200,0);c=node(m,'TextureSampleParameter2D',-900,0,parameter_name='Color',texture=eng('/Engine/EngineResources/WhiteSquareTexture'),sampler_type=S.SAMPLERTYPE_COLOR)
    a=custom(m,-500,0,NOISE+'float2 p=LWCToFloat(W).xy*.01+float2(4000,4000);float n=q.f(p*2.1)*.55+q.f(p*17.)*.45;return C.r-step(.60,n+.10*q.n(p*70.));',[('C',c,'RGB'),('W',w,'')],CT.CMOT_FLOAT1);out(a,'',MP.MP_OPACITY_MASK)
    b=node(m,'Constant3Vector',-500,-200,constant=u.LinearColor(.66,.65,.60,1));out(b,'',MP.MP_BASE_COLOR);r=node(m,'Constant',-500,200,r=.62);out(r,'',MP.MP_ROUGHNESS);done(m)
floorpaint()
def crowd():
    m=new('M_Crowd',F,u.Material,u.MaterialFactoryNew());flags(m,'used_with_nanite','used_with_instanced_static_meshes');W=L.load_asset(F+'/T_White_O')
    def tex(p,y,d,s): return node(m,'TextureSampleParameter2D',-900,y,parameter_name=p,texture=d,sampler_type=s)
    c=tex('Color',-300,eng('/Engine/EngineResources/WhiteSquareTexture'),S.SAMPLERTYPE_COLOR);n=tex('Normal',0,eng('/Engine/EngineMaterials/DefaultNormal'),S.SAMPLERTYPE_NORMAL);o=tex('Orm',300,W,S.SAMPLERTYPE_MASKS)
    r=node(m,'PerInstanceRandom',-1200,700);t=node(m,'Time',-1200,800);hop=node(m,'ScalarParameter',-1200,900,parameter_name='Hop',default_value=7.);sway=node(m,'ScalarParameter',-1200,1000,parameter_name='Sway',default_value=4.)
    lp=node(m,'LocalPosition',-1200,600)
    w=custom(m,-800,760,'float h=saturate(P.z/175.);float s=6.2831853*R;float f=lerp(5.2,8.4,frac(R*7.13));float g=sin(T*f*.5+s);S*=100.;H*=100.;float up=pow(abs(sin(T*f*.5+s)),1.6)*H*step(.35,frac(R*3.7));return float3(sin(T*f*.31+s*2.)*S*h*h,g*S*.8*h*h,up);',[('P',lp,''),('R',r,''),('T',t,''),('H',hop,''),('S',sway,'')],CT.CMOT_FLOAT3)
    out(w,'',MP.MP_WORLD_POSITION_OFFSET);out(c,'RGB',MP.MP_BASE_COLOR);out(n,'RGB',MP.MP_NORMAL);out(o,'G',MP.MP_ROUGHNESS);out(o,'B',MP.MP_METALLIC);fill(m,c);done(m)
def fill(m,c,k=.13):
    """A little light of its own, held at the same screen brightness in any exposure, so that nobody with the sun behind them turns into a silhouette."""
    e=node(m,'EyeAdaptation',-700,1100);f=custom(m,-400,1000,'return C*%.3f/max(E,1e-7);'%k,[('C',c,'RGB'),('E',e,'')],CT.CMOT_FLOAT3);out(f,'',MP.MP_EMISSIVE_COLOR)
def person():
    m=new('M_Person',F,u.Material,u.MaterialFactoryNew());flags(m,'used_with_nanite','used_with_instanced_static_meshes','used_with_skeletal_mesh');W=L.load_asset(F+'/T_White_O')
    def tex(p,y,d,s): return node(m,'TextureSampleParameter2D',-900,y,parameter_name=p,texture=d,sampler_type=s)
    c=tex('Color',-300,eng('/Engine/EngineResources/WhiteSquareTexture'),S.SAMPLERTYPE_COLOR);n=tex('Normal',0,eng('/Engine/EngineMaterials/DefaultNormal'),S.SAMPLERTYPE_NORMAL);o=tex('Orm',300,W,S.SAMPLERTYPE_MASKS)
    out(c,'RGB',MP.MP_BASE_COLOR);out(n,'RGB',MP.MP_NORMAL);out(o,'G',MP.MP_ROUGHNESS);out(o,'B',MP.MP_METALLIC);fill(m,c,.11)
    # People who stand and talk shift their weight a little. Anyone seated, riding or in mid stride keeps still.
    r=node(m,'PerInstanceRandom',-1200,700);ti=node(m,'Time',-1200,800);sw=node(m,'ScalarParameter',-1200,1000,parameter_name='Sway',default_value=0.);lp=node(m,'LocalPosition',-1200,600)
    w=custom(m,-800,760,'float h=saturate(P.z/175.);float s=6.2831853*R;return float3(sin(T*(.7+.5*R)+s)*h*h,cos(T*(.53+.4*R)+s*2.)*.7*h*h,0)*S;',[('P',lp,''),('R',r,''),('T',ti,''),('S',sw,'')],CT.CMOT_FLOAT3);out(w,'',MP.MP_WORLD_POSITION_OFFSET);done(m)
def puff():
    m=new('M_Puff',F,u.Material,u.MaterialFactoryNew());flags(m,'used_with_instanced_static_meshes');m.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT);m.set_editor_property('two_sided',True);m.set_editor_property('translucency_lighting_mode',u.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    d=[node(m,'PerInstanceCustomData',-1100,i*110,data_index=i,const_default_value=v) for i,v in enumerate((.8,.8,.8,.4,0.))];uv=node(m,'TextureCoordinate',-1100,600)
    a=custom(m,-700,400,'''struct Q{float h(float2 p){return frac(sin(dot(p,float2(127.1,311.7)))*43758.5453);}float n(float2 p){float2 i=floor(p),f=frac(p);f=f*f*(3-2*f);return lerp(lerp(h(i),h(i+float2(1,0)),f.x),lerp(h(i+float2(0,1)),h(i+1),f.x),f.y);}}q;
float2 p=U*2-1;float c=cos(R),s=sin(R);p=float2(c*p.x-s*p.y,s*p.x+c*p.y);float r=length(p);float2 k=p*2.3+R*9.;float z=q.n(k)*.55+q.n(k*2.1+3.)*.28+q.n(k*4.3+7.)*.17;return saturate(smoothstep(1.,.15,r+(.5-z)*.9))*saturate(1-r*r)*O;''',[('U',uv,''),('R',d[4],''),('O',d[3],'')],CT.CMOT_FLOAT1)
    col=custom(m,-700,0,'return float3(R,G,B);',[('R',d[0],''),('G',d[1],''),('B',d[2],'')],CT.CMOT_FLOAT3)
    fade=node(m,'DepthFade',-400,400,fade_distance_default=35.);link(a,'',fade,'');out(fade,'',MP.MP_OPACITY);out(col,'',MP.MP_BASE_COLOR);x=node(m,'Constant',-400,200,r=1.);out(x,'',MP.MP_ROUGHNESS);done(m)
def skid():
    m=new('M_Skid',F,u.Material,u.MaterialFactoryNew());flags(m,'used_with_instanced_static_meshes');m.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT);m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
    d=node(m,'PerInstanceCustomData',-900,0,data_index=0,const_default_value=0.);uv=node(m,'TextureCoordinate',-900,200);w=node(m,'WorldPosition',-900,320)
    a=custom(m,-500,100,'float e=smoothstep(0.,.16,U.y)*smoothstep(1.,.84,U.y);float2 p=LWCToFloat(W).xy;float g=frac(sin(dot(floor(p*.7),float2(12.99,78.23)))*43758.5);float r=.72+.28*step(.14,abs(frac(U.y*3.)-.5));return saturate(O*e*r*(.55+.45*g));',[('U',uv,''),('O',d,''),('W',w,'')],CT.CMOT_FLOAT1)
    k=node(m,'Constant3Vector',-500,-100,constant=u.LinearColor(110.,104.,100.,1));out(k,'',MP.MP_EMISSIVE_COLOR);out(a,'',MP.MP_OPACITY);done(m)
if not L.does_asset_exist(F+'/T_White_O'): texture(ART/'T_White_O.png',F,'T_White_O',**KIND['O'])
paving('M_Promenade','Promenade');paving('M_CloreWave','CloreWave');paving('M_PromTrack','Promenade',True);paving('M_CloreTrack','CloreWave',True);road();crowd();person();puff();skid()
def building():
    """Facades: vertex paint times tint times an optional texture laid in metres, with slow weathering down the wall."""
    m=new('M_Building',F,u.Material,u.MaterialFactoryNew());flags(m,'used_with_nanite','used_with_instanced_static_meshes');W=L.load_asset(F+'/T_White_O')
    uv=node(m,'TextureCoordinate',-1500,0);tile=node(m,'ScalarParameter',-1500,120,parameter_name='Tile',default_value=4.);q=node(m,'Divide',-1250,40);link(uv,'',q,'A');link(tile,'',q,'B')
    def tex(p,y,d,s): e=node(m,'TextureSampleParameter2D',-950,y,parameter_name=p,texture=d,sampler_type=s);link(q,'',e,'UVs');return e
    c=tex('Color',-300,eng('/Engine/EngineResources/WhiteSquareTexture'),S.SAMPLERTYPE_COLOR);n=tex('Normal',0,eng('/Engine/EngineMaterials/DefaultNormal'),S.SAMPLERTYPE_NORMAL);o=tex('Orm',300,W,S.SAMPLERTYPE_MASKS)
    t=node(m,'VectorParameter',-950,-520,parameter_name='Tint',default_value=u.LinearColor(1,1,1,1));v=node(m,'VertexColor',-950,-700);w=node(m,'WorldPosition',-1250,-700);rs=node(m,'ScalarParameter',-950,560,parameter_name='RoughScale',default_value=.85);me=node(m,'ScalarParameter',-950,660,parameter_name='Metal',default_value=0.);gl=node(m,'ScalarParameter',-950,760,parameter_name='Glow',default_value=0.)
    b=custom(m,-560,-360,'float3 p=LWCToFloat(W)*.01;float s=sin(p.x*1.9+sin(p.y*2.3)*1.4+p.z*.05)*sin(p.y*1.3+p.x*.7);float a=1.-.055*saturate(s)-.03*sin(p.z*.11+p.x*.07);return C*T.rgb*V*lerp(1.,a,step(.3,R));',[('C',c,'RGB'),('T',t,''),('V',v,''),('W',w,''),('R',rs,'')],CT.CMOT_FLOAT3)
    r=node(m,'Multiply',-560,420);link(o,'G',r,'A');link(rs,'',r,'B');k=node(m,'Multiply',-560,600);link(o,'B',k,'A') ;me2=node(m,'Max',-400,600);link(k,'',me2,'A');link(me,'',me2,'B');one=node(m,'Constant',-700,680,r=0.);link(one,'',k,'B')
    g=node(m,'Multiply',-300,760);link(b,'',g,'A');link(gl,'',g,'B')
    out(b,'',MP.MP_BASE_COLOR);out(n,'RGB',MP.MP_NORMAL);out(r,'',MP.MP_ROUGHNESS);out(me2,'',MP.MP_METALLIC);out(o,'R',MP.MP_AMBIENT_OCCLUSION);out(g,'',MP.MP_EMISSIVE_COLOR);done(m)
building()

def pool():
    """A shallow turquoise pool: rings running out from the jets, bright caustic lines, a wet mirror finish."""
    m=new('M_Pool',F,u.Material,u.MaterialFactoryNew());flags(m,'used_with_nanite');w=node(m,'WorldPosition',-1300,0);t=node(m,'Time',-1300,200)
    n=custom(m,-900,0,"""float2 p=LWCToFloat(W).xy*.01;float2 g=0;for(int i=0;i<7;i++){float a=i*2.399+.3;float2 d=float2(cos(a),sin(a));float k=3.1+i*1.7;g+=d*cos(dot(p,d)*k+T*(1.9+i*.55)+i)*(.055/(1+i*.18));}return normalize(float3(-g,1));""",[('W',w,''),('T',t,'')],CT.CMOT_FLOAT3)
    c=custom(m,-900,300,"""float2 p=LWCToFloat(W).xy*.013;float v=1;float2 q=p;for(int i=0;i<4;i++){float s=T*.55*(1.-3.5/(i+2.));q=p+float2(cos(s-q.x)+sin(s+q.y),sin(s-q.y)+cos(s+q.x));v+=1./length(float2(p.x/(sin(q.x+s)/.02),p.y/(cos(q.y+s)/.02))+1e-3);}float l=pow(saturate(abs(sin(p.x*2.3+q.x)*sin(p.y*2.1+q.y))),6.);return lerp(float3(.012,.23,.27),float3(.10,.52,.54),l*.75);""",[('W',w,''),('T',t,'')],CT.CMOT_FLOAT3)
    r=node(m,'Constant',-600,500,r=.06);out(c,'',MP.MP_BASE_COLOR);out(n,'',MP.MP_NORMAL);out(r,'',MP.MP_ROUGHNESS);done(m)
def jet():
    """Falling water as broken white strands. U runs along the arc in metres."""
    m=new('M_Jet',F,u.Material,u.MaterialFactoryNew());flags(m,'used_with_nanite');m.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED);m.set_editor_property('two_sided',True);w=node(m,'WorldPosition',-1300,0);t=node(m,'Time',-1300,200)
    a=custom(m,-900,0,"""struct Q{float h(float3 p){p=frac(p*.3183+.1);p*=17.;return frac(p.x*p.y*p.z*(p.x+p.y+p.z));}float n(float3 x){float3 i=floor(x),f=frac(x);f=f*f*(3-2*f);return lerp(lerp(lerp(h(i),h(i+float3(1,0,0)),f.x),lerp(h(i+float3(0,1,0)),h(i+float3(1,1,0)),f.x),f.y),lerp(lerp(h(i+float3(0,0,1)),h(i+float3(1,0,1)),f.x),lerp(h(i+float3(0,1,1)),h(i+float3(1,1,1)),f.x),f.y),f.z);}}q;
float3 p=LWCToFloat(W)*.01;p.z+=T*4.2;return q.n(p*float3(19,19,7))*.65+q.n(p*float3(41,41,17))*.35-.06;""",[('W',w,''),('T',t,'')],CT.CMOT_FLOAT1)
    c=node(m,'Constant3Vector',-600,200,constant=u.LinearColor(.80,.88,.90,1));r=node(m,'Constant',-600,400,r=.25);out(a,'',MP.MP_OPACITY_MASK);out(c,'',MP.MP_BASE_COLOR);out(r,'',MP.MP_ROUGHNESS);done(m)
pool();jet()
def ground(name,planted):
    """The city's own paving or lawn, laid in world space. Paving on a steep bank turns into the planting that is really there."""
    m=new(name,F,u.Material,u.MaterialFactoryNew());flags(m,'used_with_nanite','used_with_instanced_static_meshes');m.set_editor_property('tangent_space_normal',False);G='/Game/City/Materials/T_'
    w=node(m,'WorldPosition',-1700,0);gn=node(m,'VertexNormalWS',-1700,200);vc=node(m,'VertexColor',-1700,400)
    def uv(k,y): return custom(m,-1450,y,'float2 p=LWCToFloat(W).xy*.01/%s;return p;'%k,[('W',w,'')],CT.CMOT_FLOAT2)
    def tx(n,k,a,y): 
        t=L.load_asset(G+n+'_'+k);e=node(m,'TextureSample',-1150,y,texture=t,sampler_type=S.SAMPLERTYPE_NORMAL if 'nor' in k else S.SAMPLERTYPE_COLOR if 'diff' in k else (S.SAMPLERTYPE_LINEAR_COLOR if t.get_editor_property('compression_settings')!=u.TextureCompressionSettings.TC_MASKS else S.SAMPLERTYPE_MASKS));link(a,'',e,'UVs');return e
    a=uv('2.7',0);b=uv('11.3',200);gd=tx('Grass','diff',a,-300);gf=tx('Grass','diff',b,-100);gnm=tx('Grass','nor_dx',a,100)
    noise='struct Q{float h(float2 p){return frac(sin(dot(p,float2(127.1,311.7)))*43758.5453);}float n(float2 p){float2 i=floor(p),f=frac(p);f=f*f*(3-2*f);return lerp(lerp(h(i),h(i+float2(1,0)),f.x),lerp(h(i+float2(0,1)),h(i+1),f.x),f.y);}}q;float2 p=LWCToFloat(W).xy*.01;'
    lawn=custom(m,-760,-300,noise+'float l=dot(A,float3(.3,.55,.15))*.62+dot(B,float3(.3,.55,.15))*.38;l=saturate(l*2.6);float z=q.n(p*.09)*.6+q.n(p*.31+7.)*.4;float d=smoothstep(.46,.80,q.n(p*.17+31.)*.6+q.n(p*1.3)*.25+q.n(p*5.1)*.15);float e=smoothstep(.70,.80,q.n(p*.23+90.)*.62+q.n(p*1.9+4.)*.38);float3 g=lerp(float3(.046,.066,.016),float3(.135,.150,.044),l);g*=lerp(.72,1.18,z);g=lerp(g,float3(.27,.215,.085)*(.5+l*.8),d*.72);return lerp(g,float3(.30,.225,.135)*(.75+l*.5),e*.85);',[('A',gd,'RGB'),('B',gf,'RGB'),('W',w,'')],CT.CMOT_FLOAT3)
    gnw=custom(m,-760,100,'float3 g=normalize(G);float3 t=N;float3 x=normalize(cross(float3(0,1,0),g)+float3(1e-4,0,0));float3 y=cross(g,x);return normalize(x*t.x+y*t.y+g*max(t.z,.3));',[('N',gnm,'RGB'),('G',gn,'')],CT.CMOT_FLOAT3)
    if not planted:
        out(lawn,'',MP.MP_BASE_COLOR);out(gnw,'',MP.MP_NORMAL);r=node(m,'Constant',-500,500,r=.88);out(r,'',MP.MP_ROUGHNESS);sp=node(m,'Constant',-500,600,r=.22);out(sp,'',MP.MP_SPECULAR);done(m);return
    t=node(m,'TextureCoordinate',-1450,600);q=custom(m,-1450,600,'float2 p=LWCToFloat(W).xy*.01;float a=radians(16.);return float2(dot(p,float2(cos(a),sin(a)))/8.,dot(p,float2(-sin(a),cos(a)))/16.);',[('W',w,'')],CT.CMOT_FLOAT2);st={k:texture(ART/('T_Sidewalk_%s.png'%k),F,'T_Sidewalk_%s'%k,**KIND[k]) for k in 'CNO'}
    def sw(k,y,s): e=node(m,'TextureSample',-1150,y,texture=st[k],sampler_type=s);link(q,'',e,'UVs');return e
    pd=sw('C',500,S.SAMPLERTYPE_COLOR);pn=sw('N',700,S.SAMPLERTYPE_NORMAL);pr=sw('O',900,S.SAMPLERTYPE_MASKS)
    k=custom(m,-1000,300,noise+'float z=G.z;return smoothstep(.955,.90,z)*step(.22,z);',[('G',gn,''),('W',w,'')],CT.CMOT_FLOAT1)
    shrub=custom(m,-760,-520,noise+'float a=q.n(p*1.7)*.5+q.n(p*4.1+3.)*.3+q.n(p*9.7)*.2;float3 g=lerp(float3(.022,.048,.012),float3(.085,.135,.038),saturate(a*1.7-.35));float f=step(.80,q.n(p*6.3+50.))*step(.5,q.n(p*.23));return lerp(L*.8,g,.72)+f*float3(.20,.03,.10);',[('L',lawn,''),('W',w,'')],CT.CMOT_FLOAT3)
    base=custom(m,-420,-300,'float v=dot(V.rgb,float3(.3,.59,.11));float up=step(.7,abs(G.z));return lerp(lerp(V.rgb*.62,P*lerp(1.,V.rgb/max(v,.05),.45)*lerp(.8,1.12,saturate(v)),up),S,K);',[('P',pd,'RGB'),('V',vc,''),('S',shrub,''),('K',k,''),('G',gn,'')],CT.CMOT_FLOAT3)
    nn=custom(m,-420,100,'float3 g=normalize(G);float a=radians(16.);float3 t=N;float3 z=normalize(float3(t.x*cos(a)-t.y*sin(a),t.x*sin(a)+t.y*cos(a),t.z)*sign(g.z+.0001));return normalize(lerp(lerp(g,z,step(.7,abs(g.z))),L,K));',[('N',pn,'RGB'),('G',gn,''),('L',gnw,''),('K',k,'')],CT.CMOT_FLOAT3)
    r=custom(m,-420,500,'return lerp(R.g,.9,K);',[('R',pr,'RGB'),('K',k,'')],CT.CMOT_FLOAT1);out(base,'',MP.MP_BASE_COLOR);out(nn,'',MP.MP_NORMAL);out(r,'',MP.MP_ROUGHNESS);sp=node(m,'Constant',-420,650,r=.35);out(sp,'',MP.MP_SPECULAR);done(m)
ground('M_Lawn',False);ground('M_Verge',True)
def plaster():
    """Painted render on walls; where the city used it as a floor (ramps, terraces) it becomes brushed concrete."""
    m=new('M_Render',F,u.Material,u.MaterialFactoryNew());flags(m,'used_with_nanite','used_with_instanced_static_meshes');m.set_editor_property('tangent_space_normal',False);w=node(m,'WorldPosition',-1300,0);g=node(m,'VertexNormalWS',-1300,200);v=node(m,'VertexColor',-1300,400)
    n='struct Q{float h(float2 p){return frac(sin(dot(p,float2(127.1,311.7)))*43758.5453);}float n(float2 p){float2 i=floor(p),f=frac(p);f=f*f*(3-2*f);return lerp(lerp(h(i),h(i+float2(1,0)),f.x),lerp(h(i+float2(0,1)),h(i+1),f.x),f.y);}}q;float3 p=LWCToFloat(W)*.01;'
    c=custom(m,-800,0,n+'float up=smoothstep(.55,.8,abs(G.z));float2 a=abs(G.x)>abs(G.y)?p.yz:p.xz;a=lerp(a,p.xy,up);float s=q.n(a*.35)*.5+q.n(a*1.3)*.3+q.n(a*7.)*.2;float run=q.n(float2(a.x*2.6,a.y*.12))*(1-up);float t1=q.n(p.xy*.031+3.),t2=q.n(p.xy*.027+57.);float3 tone=lerp(float3(1,1,.98),float3(.93,.865,.75),smoothstep(.40,.52,t1));tone=lerp(tone,float3(.80,.725,.60),smoothstep(.62,.72,t1));tone=lerp(tone,float3(.77,.76,.73),smoothstep(.62,.72,t2));tone=lerp(1.,tone,smoothstep(.25,.45,dot(V.rgb,.3333)));float3 b=V.rgb*tone*(.86+.17*s-.15*smoothstep(.45,.8,run));float2 j=abs(frac(p.xy/2.4)-.5);float seam=smoothstep(.4985,.4965,max(j.x,j.y));float3 f=float3(.335,.325,.30)*(.78+.40*s)*lerp(.62,1.,seam);return lerp(b,f,up);',[('W',w,''),('G',g,''),('V',v,'')],CT.CMOT_FLOAT3)
    r=node(m,'Constant',-500,300,r=.82);out(c,'',MP.MP_BASE_COLOR);out(r,'',MP.MP_ROUGHNESS);out(g,'',MP.MP_NORMAL);sp=node(m,'Constant',-500,400,r=.35);out(sp,'',MP.MP_SPECULAR);done(m)
plaster()
def sea():
    """The Mediterranean off Tel Aviv: deep blue out past the breakwaters, green over the sand bar, broken white lines rolling in.
    UV holds metres; vertex red is nearness to the waterline, green is shelter behind a breakwater (both stored in sRGB)."""
    m=new('M_Shore',F,u.Material,u.MaterialFactoryNew());m.set_editor_property('two_sided',True)
    uv=node(m,'TextureCoordinate',-1500,0);vc=node(m,'VertexColor',-1500,200);t=node(m,'Time',-1500,400);I=[('P',uv,''),('V',vc,''),('T',t,'')]
    base="""struct Q{float h(float2 p){p=frac(p*float2(.1031,.1030));p+=dot(p,p.yx+33.33);return frac((p.x+p.y)*p.x);}float n(float2 p){float2 i=floor(p),f=frac(p);f=f*f*(3-2*f);return lerp(lerp(h(i),h(i+float2(1,0)),f.x),lerp(h(i+float2(0,1)),h(i+1),f.x),f.y);}
float f(float2 p){return n(p)*.5+n(p*2.03+17.)*.25+n(p*4.1+5.)*.15+n(p*8.3+41.)*.1;}}q;
float2 p=P.xy+float2(4000,4000);float sh=pow(max(V.r,1e-5),.4545);float lee=pow(max(V.g,1e-5),.4545);float D=(1-sh)*28.5;float open=1-.82*saturate(lee);
const float2 W[6]={float2(.16,.03),float2(.30,-.07),float2(.52,.21),float2(.95,-.44),float2(1.7,.9),float2(3.1,-1.2)};const float A[6]={.17,.11,.06,.032,.017,.008};const float S[6]={1.25,1.7,2.3,3.2,4.3,5.6};
"""
    move=custom(m,-900,700,base+"float h=0;for(int i=0;i<4;i++)h+=A[i]*sin(dot(p,W[i])-T*S[i]+1.7*i);return float3(0,0,h*100.*open*lerp(1.,.45,sh));",I,CT.CMOT_FLOAT3)
    nor=custom(m,-900,300,base+"""float px=max(length(fwidth(P.xy)),1e-3);float2 g=0;for(int i=0;i<6;i++){float k=length(W[i]);g+=W[i]*A[i]*cos(dot(p,W[i])-T*S[i]+1.7*i)*saturate(1.6-px*k*.9);}
float fine=saturate(1.3-px*1.6),e=.06;float2 a=p*1.35+float2(T*.5,T*.16),b=p*2.9+float2(T*.75,-T*.42);float n0=q.f(a)+.5*q.f(b);g+=float2(q.f(a+float2(e,0))+.5*q.f(b+float2(e,0))-n0,q.f(a+float2(0,e))+.5*q.f(b+float2(0,e))-n0)/e*.17*fine;
return normalize(float3(-g*lerp(.45,1.,open),1));""",I,CT.CMOT_FLOAT3)
    foam=custom(m,-900,0,base+"""float px=max(length(fwidth(P.xy)),1e-3);float y=p.y;float bend=2.6*q.n(float2(y*.021,3.))+1.1*q.n(float2(y*.083,9.));
float ph=D/8.5+T*.105+bend*.55;float w=frac(ph);float id=floor(ph);float gap=smoothstep(.30,.52,q.n(float2(y*.034+id*7.3,id*3.1)));
float2 k=p*float2(1.,1.)+float2(-T*.35,0);float lace=1-abs(q.f(k*1.5+2.*q.n(k*.6))*2-1);float cell=q.f(k*3.7);float tail=saturate(1-(w)/.62);
float crest=smoothstep(.0,.035,w)*smoothstep(.16,.05,w)*smoothstep(.22,.5,cell+.12);float web=smoothstep(.80-.10*tail,.95,lace+.12*cell)*tail*smoothstep(.0,.05,w);
float zone=smoothstep(26.,15.,D)*open;float f=(crest*.95+web*.85)*gap*zone;
float edge=smoothstep(3.4+1.1*sin(T*.6+y*.05)+1.6*q.n(float2(y*.11,T*.12)),.4,D);f=max(f,edge*smoothstep(.34,.62,lace*.6+cell*.5)*.95);
float cap=smoothstep(.735,.80,q.f(p*float2(.21,.09)+float2(-T*.16,0)))*smoothstep(.45,.62,cell)*open*smoothstep(12.,60.,D+40*(1-sh)*(sh<.01));f=max(f,cap*.7);
float far=saturate((px-.35)/2.2);return lerp(f,(zone*gap*.20*smoothstep(.0,.05,w)*smoothstep(.5,.1,w)+edge*.35),far);""",I,CT.CMOT_FLOAT1)
    col=custom(m,-450,0,base+"""float patch=q.n(p*.012+4.)*.6+q.n(p*.045)*.4;float3 deep=lerp(float3(.0035,.036,.088),float3(.006,.058,.118),patch);float3 bar=float3(.018,.150,.168);float3 sand=float3(.155,.150,.098);
float3 c=lerp(deep,bar,smoothstep(0.,.75,sh)*.92);c=lerp(c,sand,smoothstep(.80,1.,sh)*.75);c=lerp(c,lerp(float3(.006,.064,.104),float3(.024,.150,.158),sh),saturate(lee)*.8);return lerp(c,float3(.70,.735,.73),saturate(F));""",I+[('F',foam,'')],CT.CMOT_FLOAT3)
    ro=custom(m,-450,300,"float px=length(fwidth(P.xy));return lerp(lerp(.07,.24,saturate(px*.45)),.62,saturate(F));",[('P',uv,''),('F',foam,'')],CT.CMOT_FLOAT1)
    sp=node(m,'Constant',-450,450,r=.255);out(col,'',MP.MP_BASE_COLOR);out(ro,'',MP.MP_ROUGHNESS);out(nor,'',MP.MP_NORMAL);out(move,'',MP.MP_WORLD_POSITION_OFFSET);out(sp,'',MP.MP_SPECULAR);done(m)
sea()
def beach():
    """The city's sand, a little warmer: the coast here is quartz sand with a honey tone, and the scan it came from is grey."""
    a='/Game/City/FrishmanArt/M_Sand';b='/Game/Race/Materials/M_Beach'
    if L.does_asset_exist(b): L.delete_asset(b)
    m=L.duplicate_asset(a,b);src=ME.get_material_property_input_node(m,MP.MP_BASE_COLOR);pin=ME.get_material_property_input_node_output_name(m,MP.MP_BASE_COLOR)
    t=node(m,'Constant3Vector',300,-300,constant=u.LinearColor(1.12,.985,.76,1));x=node(m,'Multiply',500,-200);link(src,pin,x,'A');link(t,'',x,'B');out(x,'',MP.MP_BASE_COLOR);done(m)
beach()
