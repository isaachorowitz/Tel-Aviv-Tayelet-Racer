# Fitting a driver to the stock kart

Start with the [Blender commands](../scripts/race/driver_kit/README.md). Use a copy of the scene. The kit is independent of the game build and needs no Unreal installation.

## Dimensions

The origin is on the ground under the center of mass. Blender uses meters, +X right, +Y forward and +Z up. For the kart actor in centimeters, use (100 y, 100 x, 100 z). The stock anchors come from Kart.cpp and KartSim.h. The reference JSON records these measurements for comparison when the game changes.

| Reference | Actor coordinates or dimension |
|---|---|
| Seat | (−15, −1, 29) cm |
| Steering column | (27, −1, 57) cm, pitch −38° |
| Steering wheel | 14.5 cm radius |
| Front hubs | (60, ±55, 13.5) cm |
| Rear hubs | (−45, ±61, 15) cm |

The static generator keeps pedals in KartBody. The animated source separates them onto hinges. Replacing the complete animated body with the static one would duplicate pedals. Keep the parent hierarchy under raiz_kart intact.

## Edit a pose

| Frames | Action | Inspect |
|---|---|---|
| 1–97 | Right at 25, center at 49, left at 73 | volante_pivote, Tire0, Tire1 and both hands |
| 98–225 | Look left and right | head and neck |
| 234–283 | Throttle | right foot and pivote_acelerador |
| 292–337 | Brake | left foot and pivote_freno |
| 346–471 | Wave | right hand, fingers and shoulder |
| 472–481 | Return to center | loop boundary |

Steering and gestures run in sequence. The front wheels use a symmetric preview sweep, with a 3.1 steering wheel ratio. Runtime steering also depends on speed, the inside wheel and smoothing. The pedal travel and gestures are examples. To change timing, edit the corresponding strips together. Running animate.py restores the reference strip layout from the named actions in the input file and saves a new copy. It replaces animation data for the six animated objects, so keep custom drivers and edits in a separate file.

## Try a different driver

1. Append your posed mesh and armature into a copy. Align the pelvis with anchor_Seat and face +Y. Match the rig scale before posing.
2. Position the wrists on opposite sides of the rim, then adjust elbows, knees and ankles. Check both steering extremes and the two pedal poses. A different skeleton needs manual mapping and new weights.
3. Save the pose and run the README's driver command with your mesh object name instead of DUMMY01_malla. Compare the FIT report at each pose. A high face-pair count at the chassis suggests a seating problem. A gap at the wheel may mean the arms are too short. Vertex distances are unsigned approximations. A zero overlap count cannot exclude containment.
4. Use validate.py on the reference rig only. It samples 481 poses at 24 fps and checks steering, pedal motion, head motion, mount positions and return to center. During steering it measures hand vertices against a 10 mm tube. Negative clearance means penetration. The minimum sampled clearance during steering is −9.3 mm on the left and −9.7 mm on the right. The hands are intended for a general camera view. Triangle intersections can remain between sampled vertices. Inspect close shots manually.

## Interchange

Use driver/dummy.glb with kart/kart.glb in Unreal Engine 5.9. The driver GLB starts at time zero and plays for 20 seconds. The editable .blend is the source. export.py bakes the driver alone to GLB and FBX. Use the complete kart.glb for static fitting or the local component files for pivot-based assembly. In the tested UE 5.9 Interchange import, the complete kart and the animated driver GLBs share a frame with forward along −Y. A common +90° yaw maps that direction to actor +X. Check the hub locations before applying any further conversion.

FBX is an optional untextured mesh and animation export. Use the GLB for the full materials. UE 5.9 reported differing FBX cluster and pose bind matrices. Sampled joint translations matched in the local test, but inspect the skin after import. A successful import does not establish runtime retargeting or collision behavior. The game has its own driver animation system.
