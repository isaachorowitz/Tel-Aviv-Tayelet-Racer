# Kart & driver reference

Open kart_driver.blend in Blender 5.3.1. Press Space to play, Numpad 0 for the camera, and Home in the NLA editor to frame the strips. Work on a copy. No external textures, add-ons or game installation are needed for playback.

- Frames 1–97 show steering. Inspect both hands at 25 and 73.
- Frames 98–225 show head turns.
- Frames 234–283 show throttle and 292–337 show braking.
- Frames 346–471 show a wave. Frame 481 returns to the starting pose.

The .blend contains the rig, kart, hinged pedals and seven editable actions. driver/ contains baked driver-only FBX and GLB files. kart/kart.glb is static with fixed pedals. kart/parts/ contains five component meshes in local frames. See the [fitting guide](../../../../docs/driver-kit.md) for scale, replacement and export limitations. The [Blender tools](../../../../scripts/race/driver_kit/) can regenerate the static kart and export the animated driver. The two PNGs under `textures/` are editable copies of the packed maps.

For Unreal Engine 5.9, import driver/dummy.glb and kart/kart.glb together. The driver animation starts at time zero. FBX remains an optional interchange format. The companion assets use the MIT license.

The Blender scene and driver GLB include two 2048 × 2048 maps for base color and metallic roughness. Use Material Preview to see the yellow suit, black gloves and visor. Switch to Solid shading to inspect the silhouette.
