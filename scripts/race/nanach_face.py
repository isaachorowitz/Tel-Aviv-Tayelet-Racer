"""blender -b -P nanach_face.py : the ninth racer's portrait for the menu, framed and lit like the other eight."""
import sys,pathlib,json;sys.path.insert(0,str(pathlib.Path(__file__).parent))
from artkit import *
import mathutils
UI=pathlib.Path(__file__).resolve().parents[2]/'unreal/Content/Survey/UI'
def stage(cam,look,lens,w,h):
    sc=bpy.context.scene;wd=bpy.data.worlds.new('w');sc.world=wd;wd.use_nodes=True;wd.node_tree.nodes['Background'].inputs[0].default_value=(.62,.78,.95,1);wd.node_tree.nodes['Background'].inputs[1].default_value=.55
    for rot,e,c in(((.85,.1,-.75),4.2,(1,.92,.78)),((1.1,0,2.4),5.0,(1,.72,.45)),((1.2,0,.9),1.0,(.6,.85,1))):
        l=bpy.data.lights.new('l','SUN');l.energy=e;l.color=c;l.angle=.15;o=bpy.data.objects.new('l',l);o.rotation_euler=rot;sc.collection.objects.link(o)
    c=bpy.data.cameras.new('c');o=bpy.data.objects.new('c',c);sc.collection.objects.link(o);sc.camera=o;c.lens=lens;o.location=cam;o.rotation_euler=(mathutils.Vector(look)-mathutils.Vector(cam)).to_track_quat('-Z','Y').to_euler()
    sc.render.film_transparent=True;sc.render.resolution_x=w;sc.render.resolution_y=h;sc.render.engine='BLENDER_EEVEE';sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast';sc.render.image_settings.color_mode='RGBA'
def shot(p): bpy.context.scene.render.filepath=str(p);bpy.ops.render.render(write_still=True);print('FACE',p.name,flush=True)
CAST=json.loads((OUT/'cast.json').read_text());w='Simcha'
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
