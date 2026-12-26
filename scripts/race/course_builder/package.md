[Course builder](README.md) · [Unreal preview](unreal.md) · [Your city](city.md)

# Package a standalone Mac app

Use this optional last step to turn a completed builder output into a local driving demo. The recipient needs an Apple Silicon Mac with Metal. The editor, Xcode and Python are needed only on the build machine.

## 1. Prepare the input

From the repository root, try the [synthetic terrain](examples/terrain/config.json) first. Use fresh output directories. The build host needs Python 3.9+, Xcode with Metal and the repository's [UE 5.9 installation](../../ue.sh) at `/Users/Shared/Epic Games/UE_5.9`. Allow several GB of temporary storage.

```bash
tool=scripts/race/course_builder
python3 "$tool/build.py" --config "$tool/examples/terrain/config.json" --output hill
```

Open `hill/report.html`. This small example has a corner-cut warning. Inspect any warnings before packaging. The input folder must contain a valid `course.json` and nonempty `ATTRIBUTION.txt`. Keep `route.geojson` and `validation.json` with them for [place labels](unreal.md#show-place-names). Use the files from the same build.

## 2. Build the app

```bash
python3 "$tool/package.py" --input hill --platform Mac --name "Hill Circuit" --output "$HOME/dist-hill"
```

Replace `hill` with your own build directory. The name controls the Finder display name and ZIP filename. The course ID comes from the row. Use 1–60 ASCII letters, numbers, spaces, underscores or hyphens, beginning with a letter or digit. Choose a new destination for each build. Only Mac is supported.

[package.py](package.py) stages an isolated project under a short temporary path, compiles the editor, bakes the preview map, builds the game and invokes the project's [packaging script](../package.sh). It sets the preview map and game mode only in the copy. [PreviewMode](PreviewMode.cpp) launches the selected course with one kart and a small display using the engine font. The build signs the app ad hoc, verifies it, archives it with macOS ditto, extracts the archive and verifies the signature again. The temporary project is removed when the command ends. Use [the editor workflow](unreal.md) if you need to keep an editable level.

## 3. Check the result

- `dist-hill/Hill Circuit/Hill Circuit.app` opens directly into the race.
- `dist-hill/Hill Circuit/` also includes the controls, MIT license and input credits.
- `dist-hill/Hill-Circuit-Mac.zip` contains that complete folder.

Extract the ZIP and open the app. Expect the controls, **3, 2, 1, GO!**, then speed and distance to the next named point or finish. Try accelerating, steering and pressing **R** to recover. **Cmd+Q** closes the app. Signature verification alone does not test driving.

This is a local Development build, signed without Apple notarization. Gatekeeper may block it on another Mac. Public distribution requires its own signing, notarization and rights review. Retain the course credits. The repository MIT license does not cover engine files or third-party data. Keep generated binaries and archives out of Git.
