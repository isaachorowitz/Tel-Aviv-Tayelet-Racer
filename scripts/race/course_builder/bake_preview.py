"""Run in the staged project with scripts/ue.sh python bake_preview.py."""

import json
import math
from pathlib import Path

import unreal as u

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).parent
level = "/Game/Race/CoursePreview"
asset = "/Game/Race/PreviewRoad"
editor = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
if any(u.EditorAssetLibrary.does_asset_exist(p) for p in (level, asset)):
    raise RuntimeError("stage a fresh preview first")
material = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
mesh = u.CityBuilder.import_survey_mesh(
    asset, str(root / "road.tlv"), [material], False, False, 0.0
)
if not mesh or not editor.new_level(level, False):
    raise RuntimeError("could not create road or level")
actor = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(), u.Rotator())
actor.set_actor_label("Preview road")
component = actor.get_component_by_class(u.StaticMeshComponent)
component.set_static_mesh(mesh)
component.set_collision_profile_name("NoCollision")
cube = u.load_asset("/Engine/BasicShapes/Cube")
for label, x, y, z, width, yaw in json.loads((root / "preview.json").read_text())[
    "gates"
]:
    for side in (-1, 1, 0):
        offset = side * (width + 0.25)
        pos = u.Vector(
            100 * (x - offset * math.sin(yaw)),
            100 * (y + offset * math.cos(yaw)),
            100 * (z + (2 if side else 4)),
        )
        gate = actors.spawn_actor_from_class(
            u.StaticMeshActor, pos, u.Rotator(yaw=math.degrees(yaw))
        )
        gate.set_actor_label(f"{label}_{side}")
        part = gate.get_component_by_class(u.StaticMeshComponent)
        part.set_static_mesh(cube)
        part.set_collision_profile_name("NoCollision")
        gate.set_actor_scale3d(
            u.Vector(0.25, 0.25, 4)
            if side
            else u.Vector(0.25, 2 * width + 0.75, 0.25 if label == "Start" else 0.6)
        )
if not editor.save_current_level():
    raise RuntimeError("could not save preview")
u.log("COURSE_PREVIEW_SAVED " + level)
