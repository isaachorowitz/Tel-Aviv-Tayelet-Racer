"""Bake the driver for interchange. Run on a copy of the reference scene."""

import sys
from pathlib import Path

import bpy
from mathutils import Matrix

if not bpy.app.background or "--" not in sys.argv:
    raise RuntimeError("Run in background with -- OUTPUT")
out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
out.mkdir(parents=True, exist_ok=True)
if any(out.iterdir()):
    raise FileExistsError("Use an empty output directory")
# Append in a fresh session so FBX cannot embed the local source filename.
source = bpy.data.filepath
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(source, link=False) as (available, loaded):
    loaded.scenes = [available.scenes[0]]
bpy.context.window.scene = loaded.scenes[0]
bpy.context.scene.frame_set(1)
mesh = bpy.data.objects["DUMMY01_malla"]
world = mesh.matrix_world.copy()
mesh.parent = None
mesh.data.transform(world)
mesh.matrix_world = Matrix.Identity(4)
bpy.context.view_layer.update()
bpy.ops.object.select_all(action="DESELECT")
for n in ["DUMMY01_armadura", "DUMMY01_malla"]:
    o = bpy.data.objects[n]
    o.hide_set(False)
    o.select_set(True)
arm = bpy.data.objects["DUMMY01_armadura"]
bpy.context.view_layer.objects.active = arm
# Keep the optional FBX independent of local texture paths.
materials = list(mesh.data.materials)
mesh.data.materials.clear()
bpy.ops.export_scene.fbx(
    filepath=str(out / "dummy.fbx"),
    use_selection=True,
    object_types={"ARMATURE", "MESH"},
    add_leaf_bones=False,
    bake_anim=True,
    bake_anim_use_all_actions=False,
    bake_anim_use_nla_strips=False,
    bake_anim_simplify_factor=0.0,
    mesh_smooth_type="FACE",
    axis_forward="-Y",
    axis_up="Z",
    path_mode="STRIP",
    apply_scale_options="FBX_SCALE_UNITS",
)
for material in materials:
    mesh.data.materials.append(material)

# Keep the skin hierarchy explicit for glTF. The driver material uses image maps.
mesh.parent = arm
mesh.matrix_parent_inverse = arm.matrix_world.inverted()
bpy.context.view_layer.update()
bpy.ops.export_scene.gltf(
    export_vertex_color="NONE",
    filepath=str(out / "dummy.glb"),
    export_format="GLB",
    use_selection=True,
    export_animation_mode="SCENE",
    export_anim_slide_to_zero=True,
    export_force_sampling=True,
)
