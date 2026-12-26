"""Build a local, ad hoc signed driving demo for Apple Silicon."""

import argparse
import os
import platform
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import stage_unreal

HERE = Path(__file__).resolve().parent
MAP = "/Game/Race/CoursePreview"


def app_slug(name):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,59}", name) or name.endswith(" "):
        raise ValueError(
            "use 1–60 letters, digits, spaces, underscores or hyphens, starting with a letter or digit"
        )
    return re.sub(r"[ _-]+", "-", name).strip("-")


def configure(root, name):
    slug = app_slug(name)
    config = root / "unreal/Config"
    engine = config / "DefaultEngine.ini"
    game = config / "DefaultGame.ini"
    settings = engine.read_text(encoding="utf-8")
    bundle = "local.coursepreview." + slug.lower()
    for key, value in (("GameDefaultMap", MAP), ("BundleIdentifier", bundle)):
        settings, count = re.subn(
            "^" + key + "=.*$", key + "=" + value, settings, flags=re.MULTILINE
        )
        if count != 1:
            raise ValueError(f"expected one {key} in {engine}")
    engine.write_text(settings, encoding="utf-8")
    lines = [
        line
        for line in game.read_text(encoding="utf-8").splitlines()
        if not line.startswith("+MapsToCook=")
    ]
    lines = [
        f"ProjectName={name}" if line.startswith("ProjectName=") else line
        for line in lines
    ]
    index = lines.index("[/Script/UnrealEd.ProjectPackagingSettings]")
    lines.insert(index + 1, f'+MapsToCook=(FilePath="{MAP}")')
    game.write_text("\n".join(lines) + "\n", encoding="utf-8")
    scripts = root / "scripts/race"
    scripts.mkdir()
    shutil.copy2(HERE.parent / "package.sh", scripts)
    return bundle


def archived_app(directory):
    """RunUAT may include a Mac platform subdirectory in the archive."""
    matches = [
        p / "TayeletRacer.app"
        for p in (directory, directory / "Mac")
        if (p / "TayeletRacer.app").is_dir()
    ]
    if len(matches) != 1:
        raise RuntimeError(f"expected exactly one Mac app in {directory}")
    return matches[0]


def package(folder, output, name, landmarks=None):
    slug = app_slug(name)
    if sys.platform != "darwin" or platform.machine() != "arm64":
        raise RuntimeError("requires an Apple Silicon Mac with UE 5.9, Xcode and Metal")
    if not (folder / "ATTRIBUTION.txt").read_text(encoding="utf-8").strip():
        raise ValueError("provide source credits in ATTRIBUTION.txt before packaging")
    import fcntl

    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, RELEASE="", CONFIG="Development")
    # Keep Unreal's filesystem cache under its path length limit.
    with tempfile.TemporaryDirectory(prefix="course-", dir="/tmp") as tmp:
        root = Path(tmp) / "stage"
        stage_unreal.stage(folder, root, landmarks)
        bundle = configure(root, name)

        def run(*cmd):
            print("+", *cmd, flush=True)
            subprocess.run(cmd, cwd=root, env=env, check=True)

        run("bash", "scripts/ue.sh", "build")
        run("bash", "scripts/ue.sh", "python", "bake_preview.py")
        run("bash", "scripts/ue.sh", "game")
        # AutomationTool accepts only one cook at a time for this engine.
        lock = Path.home() / "Library/Caches/tayelet-racer/course-package.lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        with lock.open("a") as guard:
            fcntl.flock(guard, fcntl.LOCK_EX)
            run("bash", "scripts/race/package.sh", "--cook")
        release = output / name
        release.mkdir()
        app = release / (name + ".app")
        run("ditto", archived_app(root / "unreal/Output"), app)
        info = app / "Contents/Info.plist"
        props = plistlib.loads(info.read_bytes())
        props.update(
            CFBundleName=name, CFBundleDisplayName=name, CFBundleIdentifier=bundle
        )
        info.write_bytes(plistlib.dumps(props))
        run("codesign", "--force", "--deep", "--sign", "-", app)
        run("codesign", "--verify", "--strict", "--deep", app)
        shutil.copy2(HERE.parents[2] / "LICENSE", release)
        shutil.copy2(root / "ATTRIBUTION.txt", release)
        (release / "README.txt").write_text(
            f"{name} · Local development build for Apple Silicon\n"
            f"Extract the complete folder and open {name}.app. No editor required.\n"
            "Wait for GO! W/S accelerate and brake, A/D steer, R recovers. Cmd+Q quits.\n"
            "Signed locally, without Apple notarization. Keep LICENSE and ATTRIBUTION.txt.\n",
            encoding="utf-8",
        )
        archive = output / (slug + "-Mac.zip")
        run("ditto", "-c", "-k", "--keepParent", "--norsrc", release, archive)
        check = Path(tmp) / "check"
        run("ditto", "-x", "-k", archive, check)
        unpacked = check / name / app.name
        run("codesign", "--verify", "--strict", "--deep", unpacked)
        print("Verified", archive)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--platform", choices=["Mac"], default="Mac")
    parser.add_argument("--name", default="Course Preview")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--landmarks", type=Path)
    args = parser.parse_args()
    package(args.input, args.output, args.name, args.landmarks)
