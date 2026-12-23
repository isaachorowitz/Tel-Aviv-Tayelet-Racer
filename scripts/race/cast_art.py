"""blender -b -P cast_art.py -- Name=file.glb ... : textures for each generated character."""
import sys,pathlib;sys.path.insert(0,str(pathlib.Path(__file__).parent))
import bpy
from artkit import *
for a in sys.argv[sys.argv.index('--')+1:]:
    n,f=a.split('=');bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=f)
    if (OUT/('T_%s_N.png'%n)).exists(): continue
    print('IMG',n,[(i.name,tuple(i.size)) for i in bpy.data.images]);textures(n,2048)
