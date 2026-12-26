# Kart and driver reference

Build a kart at the stock game's mounting points, or inspect a seated driver before importing it into Unreal. The procedural kart works from a source checkout alone. Tested with Blender 5.3.1 and its bundled NumPy and glTF exporter.

Run from the repository root with Blender on PATH. Use a new output directory. The scripts run in background mode and leave the input files alone.

```sh
kit=scripts/race/driver_kit
work=$(mktemp -d)
python3 -B -m unittest discover -s "$kit/tests"
blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
  -P "$kit/kart.py" -- "$work/kart"
```

Open `$work/kart/kart.blend`. The output also includes a static kart.glb and five reusable component meshes under parts/. The two wheels on each axle share a mesh.

## Optional driver scene

![Driver at the wheel](../../../docs/driver-kit/overview.webp)

| Driving position | Rig and mounting points |
|---|---|
| ![Side view of the reclined driver reaching the wheel](../../../docs/driver-kit/driving-position.webp) | ![Driver joint hierarchy in the kart](../../../docs/driver-kit/skeleton.webp) |

The driver leans back six degrees from the initial seated pose. The elbows and wrists follow the steering wheel while the seat and steering column stay fixed.

Open [kart_driver.blend](../../../world/race/source/driver-kit/kart_driver.blend) from the [included assets](../../../world/race/source/driver-kit/). Press Space to play and Numpad 0 for the camera. The NLA editor holds seven actions in six tracks. Select a strip and press Tab to edit it.

```sh
scene="$PWD/world/race/source/driver-kit/kart_driver.blend"
run_kit() {
  blender -b --factory-startup --disable-autoexec "$1" --python-exit-code 1 -P "$kit/$2.py" -- "$3"
}
run_kit "$scene" driver DUMMY01_malla
run_kit "$scene" animate "$work/rebuilt.blend"
run_kit "$work/rebuilt.blend" validate reference
run_kit "$scene" export "$work/driver"
```

The FIT line reports overlaps for the current frame. DRIVER_CHECK covers the reference timeline. A missing pivot, broken steering ratio or lost grip fails the check. Small hand intersections are reported separately. See the [editing and export guide](../../../docs/driver-kit.md) for tolerances and examples.

For Unreal Engine 5.9, import `driver/dummy.glb` and `kart/kart.glb` together from `world/race/source/driver-kit/`. The driver animation starts at time zero. FBX remains an optional interchange format. The companion assets use the MIT license.

The Blender scene and driver GLB include two 2048 × 2048 maps for base color and metallic roughness. Use Material Preview to see the yellow suit, black gloves and visor. Switch to Solid shading to inspect the silhouette.
