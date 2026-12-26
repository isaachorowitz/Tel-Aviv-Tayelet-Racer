"""Rebuild NLA strips from the seven editable actions. Write a new scene."""

import sys
from pathlib import Path

import bpy

if not bpy.app.background or "--" not in sys.argv:
    raise RuntimeError("Run in background with -- NEW.blend")
out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
if out.exists() or out.suffix != ".blend":
    raise ValueError("Choose a new .blend file")
tracks = {
    "DUMMY01_armadura": [(1, "DUMMY01_volante_barrido"), (98, "DUMMY01_gestos")],
    "Tire0": [(1, "Tire0Action")],
    "Tire1": [(1, "Tire1Action")],
    "volante_pivote": [(1, "volante_barrido")],
    "pivote_freno": [(98, "pedal_freno_gestos")],
    "pivote_acelerador": [(98, "pedal_acelerador_gestos")],
}
s = bpy.context.scene
for name, clips in tracks.items():
    obj = s.objects[name]
    obj.animation_data_clear()
    track = obj.animation_data_create().nla_tracks.new()
    track.name = name
    for start, action in clips:
        strip = track.strips.new(action, start, bpy.data.actions[action])
        strip.extrapolation = (
            "HOLD_FORWARD" if start == 98 and len(clips) > 1 else "HOLD"
        )
s.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
