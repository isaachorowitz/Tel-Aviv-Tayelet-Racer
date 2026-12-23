"""blender -b -P look.py -- model.glb out.png : neutral turntable sheet plus a structure report."""
import bpy,sys,math,mathutils
a=sys.argv[sys.argv.index('--')+1:];src,out=a[0],a[1];views=[float(v) for v in(a[2].split(',') if len(a)>2 else '35,145,250'.split(','))]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
ms=[o for o in bpy.data.objects if o.type=='MESH' and not o.name.startswith('Icosphere')]
for o in ms: print('MESH',o.name,len(o.data.polygons),[m.name for m in o.data.materials],[round(d,3) for d in o.dimensions])
for o in bpy.data.objects:
    if o.type=='ARMATURE': print('ARM',len(o.data.bones),[b.name for b in o.data.bones][:80])
print('IMG',[(i.name,tuple(i.size)) for i in bpy.data.images],'ACT',[x.name for x in bpy.data.actions])
P=[o.matrix_world@mathutils.Vector(c) for o in ms for c in o.bound_box]
lo=mathutils.Vector([min(p[i] for p in P) for i in range(3)]);hi=mathutils.Vector([max(p[i] for p in P) for i in range(3)]);c=(lo+hi)/2;r=(hi-lo).length/2
print('BOUNDS',[round(v,3) for v in lo],[round(v,3) for v in hi])
sc=bpy.context.scene;sc.render.engine='BLENDER_EEVEE' if 'BLENDER_EEVEE' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'BLENDER_EEVEE_NEXT'
w=bpy.data.worlds.new('w');sc.world=w;w.use_nodes=True;w.node_tree.nodes['Background'].inputs[0].default_value=(.75,.8,.85,1);w.node_tree.nodes['Background'].inputs[1].default_value=.8
s=bpy.data.lights.new('s','SUN');s.energy=3;so=bpy.data.objects.new('s',s);so.rotation_euler=(.8,.2,.6);sc.collection.objects.link(so)
cam=bpy.data.cameras.new('c');co=bpy.data.objects.new('c',cam);sc.collection.objects.link(co);sc.camera=co;cam.lens=60
sc.render.resolution_x=sc.render.resolution_y=640;sc.view_settings.view_transform='AgX'
import os
files=[]
for i,v in enumerate(views):
    d=mathutils.Vector((math.sin(math.radians(v)),-math.cos(math.radians(v)),.35)).normalized()
    co.location=c+d*r*3.6;co.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
    f=out.replace('.png','_%d.png'%i);sc.render.filepath=f;bpy.ops.render.render(write_still=True);files.append(f)
