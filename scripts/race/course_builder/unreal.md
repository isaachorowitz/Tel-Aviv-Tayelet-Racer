[Course builder](README.md) · [Galicia](galicia.md) · [Your city](city.md)

# Drive the generated road in Unreal

This optional macOS step builds a separate development project. It uses the game's own CityBuilder importer, race mode, camera and kart physics. The view is a plain road in the sky with two gates and the game's fallback kart. There is no city, HUD, audio or opponent. No generated Unreal assets belong in the repository.

## Run the reference course

Use Python 3.9+, Xcode with Metal and the same Unreal Engine 5.9 installation as [scripts/ue.sh](../../ue.sh). Allow several GB for the build and shader cache. From the repository root, choose a **new folder outside the checkout**:

```bash
tool=scripts/race/course_builder
demo="$HOME/CoursePreview-Pasaxe"
python3 "$tool/stage_unreal.py" "$tool/examples/galicia/expected" "$demo"
bash "$demo/drive_preview.sh"
```

The first launch builds the editor module, bakes the road and opens a game window. Later launches reuse the saved level. Wait about five seconds for the start, then use **W / Up** to accelerate, **A / D** to steer, **S / Down** to brake and **R** to recover. Take the tight bends slowly. Close the window to end the preview.

To edit the level instead, close the game and run:

```bash
bash "$demo/drive_preview.sh" editor
```

Press **Play** in the level editor. The launcher passes the course ID to `-RaceDrive` and sets a one-kart field. Opening the project file by itself uses the game's regular startup settings. The road and gates are saved in the level. The kart and lighting appear at play time. Use Unlit mode and focus the **Preview road** actor with **F** to see the mesh before Play.

## Use your own output

Replace the first argument to [stage_unreal.py](stage_unreal.py) with the output directory from [build.py](usage.md) and choose another fresh destination. The stage reads `course.json`, checks for a unique ID and a length of at least 50 m, rebuilds and audits the mesh, and stops on mesh errors. Review any warnings yourself. The example still has an inside-edge compression warning. A hand-edited OBJ is ignored.

The stage copies source and configuration, retains the original Survey rows, and appends the new row only in the copy. It writes the triangles in the game's TLV1 format in centimeters, reversing the preview winding for [CityBuilder](../../../unreal/Source/TayeletRacer/Kit/CityBuilder.cpp). [The bake script](bake_preview.py) creates two local files:

- `unreal/Content/Race/PreviewRoad.uasset` contains the visual surface.
- `unreal/Content/Race/CoursePreview.umap` contains the road and markers at 8 m and 26 m before the end.

Only the preview mesh is placed, so the reference route can stay at the origin. [RaceMode](../../../unreal/Source/TayeletRacer/Race/RaceMode.cpp) uses an analytic floor for the appended row. The visual mesh and gates have collision disabled. Moving a gate or the mesh in the editor does not move the driving line. Edit the source and rebuild into a new directory to keep them aligned. If a bake is interrupted, use a fresh destination.

Keep `ATTRIBUTION.txt` with the results. The staged project is for local development. Engine content is subject to Unreal's terms and the example data retains its [source licenses](examples/galicia/README.md).

## Testing the finish

The reference AI target is 7 m/s. The automated race harness stops at 420 seconds, before the kart reaches the finish. To cover the last section in a separate run, pass `-RaceAuto=pasaxe -RaceFrom=2800`. This timeout belongs to the automated harness. It does not stop manual driving.
