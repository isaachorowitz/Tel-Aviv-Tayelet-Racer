"""blender -b -P faces.py -- cast|items [Name ...] : menu portraits and item icons with alpha, rendered from the game's own models."""
import sys,pathlib,json;sys.path.insert(0,str(pathlib.Path(__file__).parent))
from artkit import *
import mathutils
kind=sys.argv[sys.argv.index('--')+1];some=sys.argv[sys.argv.index('--')+2:];UI=pathlib.Path(__file__).resolve().parents[2]/'unreal/Content/Survey/UI';UI.mkdir(exist_ok=True)
def stage(cam,look,lens,w,h):
    sc=bpy.context.scene;wd=bpy.data.worlds.new('w');sc.world=wd;wd.use_nodes=True;wd.node_tree.nodes['Background'].inputs[0].default_value=(.62,.78,.95,1);wd.node_tree.nodes['Background'].inputs[1].default_value=.55
    for rot,e,c in(((.85,.1,-.75),4.2,(1,.92,.78)),((1.1,0,2.4),5.0,(1,.72,.45)),((1.2,0,.9),1.0,(.6,.85,1))):
        l=bpy.data.lights.new('l','SUN');l.energy=e;l.color=c;l.angle=.15;o=bpy.data.objects.new('l',l);o.rotation_euler=rot;sc.collection.objects.link(o)
    c=bpy.data.cameras.new('c');o=bpy.data.objects.new('c',c);sc.collection.objects.link(o);sc.camera=o;c.lens=lens;o.location=cam;o.rotation_euler=(mathutils.Vector(look)-mathutils.Vector(cam)).to_track_quat('-Z','Y').to_euler()
    sc.render.film_transparent=True;sc.render.resolution_x=w;sc.render.resolution_y=h;sc.render.engine='BLENDER_EEVEE';sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast';sc.render.image_settings.color_mode='RGBA'
def shot(p): bpy.context.scene.render.filepath=str(p);bpy.ops.render.render(write_still=True);print('FACE',p.name,flush=True)
if kind=='cast':
    CAST=json.loads((OUT/'cast.json').read_text())
    for w in some or ('Savta','Shuki','Avi','Motti','Gila','Dudu','Noga','Kobi','Coalition','Podium','Defectors','SoloLane','Ticket','Detour'):
        bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=CAST[w]);arm=next(o for o in bpy.data.objects if o.type=='ARMATURE');mesh=max((o for o in bpy.data.objects if o.type=='MESH'),key=lambda o:len(o.data.polygons))
        if arm.animation_data: arm.animation_data_clear()
        pb=arm.pose.bones;A=arm.matrix_world.to_3x3().normalized();Ai=A.inverted()
        for b in pb: b.matrix_basis=mathutils.Matrix()
        bpy.context.view_layer.update()
        for sd,s in(('_l',1),('_r',-1)):
            for a,b,d in(('upperarm','lowerarm',(s*.42,.12,-.90)),('lowerarm','hand',(-s*.75,-.62,.10))):
                p=pb[b+sd].head-pb[a+sd].head;q=p.normalized().rotation_difference((Ai@mathutils.Vector(d)).normalized());m=pb[a+sd].matrix.copy();M=(q@m.to_quaternion()).to_matrix().to_4x4();M.translation=m.to_translation();pb[a+sd].matrix=M@mathutils.Matrix.Diagonal((*m.to_scale(),1));bpy.context.view_layer.update()
        e=mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh();v=np.empty(len(e.vertices)*3);e.vertices.foreach_get('co',v);W=np.array(mesh.matrix_world);v=v.reshape(-1,3)@W[:3,:3].T+W[:3,3];top=v[:,2].max();H=top-v[:,2].min()
        nk=arm.matrix_world@pb['neck_01'].head;head=top-nk.z;z=nk.z+head*.40
        stage((.55*H,-2.6*H,z+.10*H),(0,nk.y,z),min(300,36*2.66*H/(head*1.75)),512,512);shot(UI/('Face_%s.png'%w))
else:
    POSE={'Item_Ticket':((-12,-62,24),1.12),'Item_Scooter':((0,0,28),1.25),'Item_Chickpeas':((0,0,8),1.12)}   # turned and enlarged to read at a glance
    man=json.loads((OUT/'manifest.json').read_text())['parts']
    for n in ('Item_Hummus','Item_Falafel','Item_Matkot','Item_Limonana','Item_Krembo','Item_Kafkaf','Item_Cooler','Trophy','Item_Schug','Item_Chickpeas','Item_Watermelon','Item_Ticket','Item_Scooter'):
        if some and n not in some: continue
        bpy.ops.wm.read_factory_settings(use_empty=True);b=(OUT/(n+'.tlv')).read_bytes();k=int.from_bytes(b[4:8],'little');F=np.frombuffer(b,FACE,k,8);P=F['p'].astype(float)*[.01,-.01,.01];q=P.reshape(-1,3);c=(q.min(0)+q.max(0))/2;P=(P-c)/np.linalg.norm(np.ptp(q,axis=0))
        m=bpy.data.meshes.new(n);m.from_pydata(P.reshape(-1,3).tolist(),[],np.arange(k*3).reshape(-1,3).tolist());U=F['uv'].copy();U[...,1]=1-U[...,1];m.uv_layers.new().data.foreach_set('uv',U.reshape(-1).astype('f4'))
        bm=__import__('bmesh').new();bm.from_mesh(m);__import__('bmesh').ops.remove_doubles(bm,verts=bm.verts,dist=1e-5);bm.to_mesh(m);m.polygons.foreach_set('use_smooth',np.ones(len(m.polygons),bool))
        o=bpy.data.objects.new(n,m);bpy.context.scene.collection.objects.link(o);a,z=POSE.get(n,((0,0,0),1));o.rotation_euler=np.radians(a);o.scale=(z,)*3;t=man.get(n,{}).get('tex',n);p=OUT/('T_%s_C.png'%t);M=bpy.data.materials.new(n);M.use_nodes=True;B=M.node_tree.nodes['Principled BSDF'];B.inputs['Roughness'].default_value=.42
        if p.exists(): i=M.node_tree.nodes.new('ShaderNodeTexImage');i.image=bpy.data.images.load(str(p));M.node_tree.links.new(i.outputs[0],B.inputs[0])
        else: B.inputs[0].default_value=(1,.32,.02,1)
        m.materials.append(M);up=2.6 if n=='Item_Hummus' else 1.1;d=mathutils.Vector((2.2,-1.6,up)).normalized()*3.4;stage(d,(0,0,0),118,256,256);shot(UI/(n+'.png'))
