"""blender -b -P glbshot.py -- out.png file.glb ... : each generated model from two sides, with its size and triangle count."""
import bpy,sys,math,mathutils
a=sys.argv[sys.argv.index('--')+1:];bpy.ops.wm.read_factory_settings(use_empty=True);x=0;top=0
for f in a[1:]:
    before=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=f);new=[o for o in bpy.data.objects if o not in before];M=[o for o in new if o.type=='MESH'];bpy.context.view_layer.update()
    V=[o.matrix_world@mathutils.Vector(c) for o in M for c in o.bound_box];lo=[min(v[i] for v in V) for i in range(3)];hi=[max(v[i] for v in V) for i in range(3)];s=2/max(hi[i]-lo[i] for i in range(3))
    print('GLB',f.split('/')[-1],[round(hi[i]-lo[i],3) for i in range(3)],'tris',sum(len(p.vertices)-2 for o in M for p in o.data.polygons),'mats',len({m.name for o in M for m in o.data.materials}))
    for yaw in (35,215):
        e=bpy.data.objects.new('e',None);bpy.context.scene.collection.objects.link(e)
        for o in M: c=bpy.data.objects.new('c',o.data);bpy.context.scene.collection.objects.link(c);c.parent=e;c.matrix_local=mathutils.Matrix.Translation([-(lo[0]+hi[0])/2,-(lo[1]+hi[1])/2,-lo[2]])@o.matrix_world
        e.scale=(s,)*3;e.rotation_euler=(0,0,math.radians(yaw));e.location=(x+1.2,0,0);x+=2.4;top=max(top,(hi[2]-lo[2])*s)
    for o in M:o.hide_render=True
sc=bpy.context.scene;w=bpy.data.worlds.new('w');sc.world=w;w.use_nodes=True;w.node_tree.nodes['Background'].inputs[0].default_value=(.75,.82,.92,1)
l=bpy.data.lights.new('s','SUN');l.energy=3;so=bpy.data.objects.new('s',l);so.rotation_euler=(.7,.3,.5);sc.collection.objects.link(so);cam=bpy.data.cameras.new('c');co=bpy.data.objects.new('c',cam);sc.collection.objects.link(co);sc.camera=co;cam.type='ORTHO';cam.ortho_scale=x
co.location=(x/2,-20,top/2+6);co.rotation_euler=(mathutils.Vector((x/2,0,top/2))-co.location).to_track_quat('-Z','Y').to_euler()
sc.render.resolution_x=2000;sc.render.resolution_y=max(500,int(2000*(top+.7)/x));sc.render.engine='BLENDER_EEVEE';sc.view_settings.view_transform='AgX';sc.render.filepath=a[0];bpy.ops.render.render(write_still=True)
