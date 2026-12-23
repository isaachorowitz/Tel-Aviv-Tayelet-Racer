"""blender -b -P clay.py -- out.png [yaw] name name ... : quick look at .tlv art with its textures, side by side."""
import sys,pathlib,json,math;sys.path.insert(0,str(pathlib.Path(__file__).parent))
from artkit import *
import mathutils
a=sys.argv[sys.argv.index('--')+1:];out=a[0];yaw=float(a[1]);man=json.loads((OUT/'manifest.json').read_text())['parts'];bpy.ops.wm.read_factory_settings(use_empty=True);x=0;top=0
for n in a[2:]:
    b=(OUT/(n+'.tlv')).read_bytes();k=int.from_bytes(b[4:8],'little');F=np.frombuffer(b,FACE,k,8);P=F['p'].astype(float)*.01;P=P*[1,-1,1];c,s=math.cos(math.radians(yaw)),math.sin(math.radians(yaw));P=np.stack([P[...,0]*c-P[...,1]*s,P[...,0]*s+P[...,1]*c,P[...,2]],-1);q=P.reshape(-1,3);w=np.ptp(q[:,0]);P=P+[x-q[:,0].min(),0,0];x+=w*1.12+.05;top=max(top,q[:,2].max())
    m=bpy.data.meshes.new(n);m.from_pydata(P.reshape(-1,3).tolist(),[],np.arange(k*3).reshape(-1,3).tolist());u=m.uv_layers.new();U=F['uv'].copy();U[...,1]=1-U[...,1];u.data.foreach_set('uv',U.reshape(-1).astype('f4'));o=bpy.data.objects.new(n,m);bpy.context.scene.collection.objects.link(o)
    t=man.get(n,{}).get('tex',n);p=OUT/('T_%s_C.png'%t);M=bpy.data.materials.new(n);M.use_nodes=True;B=M.node_tree.nodes['Principled BSDF'];B.inputs['Roughness'].default_value=.6
    if p.exists(): i=M.node_tree.nodes.new('ShaderNodeTexImage');i.image=bpy.data.images.load(str(p));M.node_tree.links.new(i.outputs[0],B.inputs[0])
    m.materials.append(M);m.polygons.foreach_set('use_smooth',np.ones(k,bool))
sc=bpy.context.scene;w=bpy.data.worlds.new('w');sc.world=w;w.use_nodes=True;w.node_tree.nodes['Background'].inputs[0].default_value=(.7,.78,.9,1)
s=bpy.data.lights.new('s','SUN');s.energy=3;so=bpy.data.objects.new('s',s);so.rotation_euler=(.7,.3,.5);sc.collection.objects.link(so);cam=bpy.data.cameras.new('c');co=bpy.data.objects.new('c',cam);sc.collection.objects.link(co);sc.camera=co;cam.type='ORTHO';cam.ortho_scale=max(x,top*1.8)*1.04
co.location=(x/2,-20,top/2+3);co.rotation_euler=(mathutils.Vector((x/2,0,top/2))-co.location).to_track_quat('-Z','Y').to_euler();sc.render.resolution_x=1800;sc.render.resolution_y=max(500,int(1800*top*1.3/max(x,top*1.8)));sc.view_settings.view_transform='AgX';sc.render.engine='BLENDER_EEVEE';sc.render.filepath=out;bpy.ops.render.render(write_still=True)
