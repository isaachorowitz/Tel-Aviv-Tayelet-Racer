"""Headless contact views of the exact geometry emitted by inspect.cpp. No game shaders or HUD.
blender -b -t 4 --python-exit-code 1 -P scripts/race/cities/render.py -- <scratch> jerusalem 35 285 835
"""
import sys
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

folder,route,*views = sys.argv[sys.argv.index('--')+1:]
folder = Path(folder)
a = np.fromfile(folder/(route+'.bin'),dtype=[('p','f4',(3,3)),('c','u4')])
line = np.loadtxt(folder/(route+'.csv'))
night = route=='rothschild'

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine='CYCLES'
scene.cycles.samples=2
scene.cycles.use_denoising=True
scene.cycles.max_bounces=1
scene.render.resolution_x=768
scene.render.resolution_y=432
scene.render.resolution_percentage=100
scene.render.use_persistent_data=True
scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Medium High Contrast'
world = bpy.data.worlds.new('Sky')
scene.world=world
world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(.05,.04,.12,1) if night else (.46,.69,1,1)
world.node_tree.nodes['Background'].inputs[1].default_value=1.28
sun=bpy.data.lights.new('Sun','SUN')
sun.energy=.53 if night else 3.1
sun.color=(.62,.53,1) if night else (1,.84,.66)
sun_obj=bpy.data.objects.new('Sun',sun)
scene.collection.objects.link(sun_obj)
sun_obj.rotation_euler=(.45,-.62,-.58)
cam=bpy.data.cameras.new('Inspection')
cam.lens=22
cam.clip_end=5500
camera=bpy.data.objects.new('Camera',cam)
scene.collection.objects.link(camera)
scene.camera=camera

mesh=bpy.data.meshes.new(route)
n=len(a)
mesh.vertices.add(3*n)
# Mirror Y so Blender's right-handed camera sees the same road as Unreal.
mesh.vertices.foreach_set('co',(a['p']*[1,-1,1]).astype('f4').ravel())
mesh.loops.add(3*n)
mesh.loops.foreach_set('vertex_index',np.arange(n*3,dtype='i4').reshape((-1,3))[:,::-1].copy().ravel())
mesh.polygons.add(n)
mesh.polygons.foreach_set('loop_start',np.arange(n,dtype='i4')*3)
mesh.update()
attr=mesh.color_attributes.new(name='Paint',type='FLOAT_COLOR',domain='POINT')
c=a['c']
rgb=np.stack([(c>>i)&255 for i in (16,8,0)],axis=1)/255
color=np.column_stack((np.power(rgb,2.2),np.ones(n)))
attr.data.foreach_set('color',np.repeat(color.astype('f4'),3,axis=0).ravel())
obj=bpy.data.objects.new(route,mesh)
scene.collection.objects.link(obj)
for glow in [False,True]:
    m=bpy.data.materials.new('Glow' if glow else 'Diffuse')
    m.use_nodes=True
    nodes=m.node_tree.nodes
    v=nodes.new('ShaderNodeVertexColor')
    v.layer_name='Paint'
    b=nodes.get('Principled BSDF')
    m.node_tree.links.new(v.outputs[0],b.inputs['Base Color'])
    if glow:
        m.node_tree.links.new(v.outputs[0],b.inputs['Emission Color'])
        b.inputs['Emission Strength'].default_value=3
    mesh.materials.append(m)
mesh.polygons.foreach_set('material_index',((c>>24)==1).astype('i4'))

def at(s):
    return Vector([np.interp(s,line[:,0],line[:,i])*(-1 if i==2 else 1) for i in [1,2,3]])
for view in views:
    s=float(view)
    camera.location=at(s)+Vector((0,0,2.35))
    camera.rotation_euler=(at(s+16)+Vector((0,0,1.6))-camera.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(folder/(route+'-'+view+'.png'))
    bpy.ops.render.render(write_still=True)
