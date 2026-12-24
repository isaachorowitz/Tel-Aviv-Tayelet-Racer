"""Play the race a moment at a time, for whoever cannot play it live.

  turns.py start <folder> [course] [more switches]   opens a game with no window; it waits at the start signal
  turns.py go <folder> <seconds> [every=0.5] W:0-1.5 D:0.2-0.9 SpaceBar:0.3-0.9
      plays that long with those keys, prints what the kart did ten times a second, and names one picture sheet of the turn
  turns.py stop <folder>

Run it with pictures: uv run --no-project --with pillow python scripts/race/turns.py ...
Keys: W S A D, SpaceBar (slide), E (item), H, C, R. A key held to the end stays down if the next turn names it from 0.
"""
import os, pathlib, subprocess, sys, time

ROOT = pathlib.Path(os.environ.get("GAME", pathlib.Path(__file__).resolve().parents[2]))
what, folder, rest = sys.argv[1], pathlib.Path(sys.argv[2]).resolve(), sys.argv[3:]
do, seen, log = folder / "do.txt", folder / "seen.txt", folder / "log.txt"

def alive():
    try: os.kill(int((folder / "pid").read_text()), 0); return True
    except (OSError, ValueError): return False

def wait(done, most, why):
    end = time.time() + most
    while not done():
        if not alive(): sys.exit(f"The game has stopped. The end of {log}:\n" + "\n".join(log.read_text(errors="ignore").splitlines()[-12:]))
        if time.time() > end: sys.exit(f"No answer in {most} s while {why}.")
        time.sleep(.1)

def play(rows):
    seen.unlink(missing_ok=True); part = folder / "do.part"; part.write_text("\n".join(rows + ["end"]) + "\n"); part.rename(do)

if what == "start":
    course, more = (rest[0], rest[1:]) if rest and not rest[0].startswith("-") else ("boardwalk", rest)
    folder.mkdir(parents=True, exist_ok=True)
    if alive(): sys.exit("A game is already open in this folder.")
    for old in [do, seen, *folder.glob("turn*.png")]: old.unlink(missing_ok=True)
    env = dict(os.environ, W=os.environ.get("W", "960"), H=os.environ.get("H", "540"), LOG="turns_" + folder.name)
    with open(log, "w") as out:
        p = subprocess.Popen([str(ROOT / "scripts/ue.sh"), "play", "-UseFixedTimeStep", "-FPS=60", "-benchmark", "-FIXEDSEED", "-RaceSeed=7", f"-RaceDrive={course}", f"-RaceTurns={folder}", f"-RaceOut={folder}", *more], stdout=out, stderr=out, stdin=subprocess.DEVNULL, env=env, start_new_session=True)
    (folder / "pid").write_text(str(p.pid)); play(["for 0.05 every 1"]); wait(seen.exists, 600, "opening"); print("Ready at the start signal. Pid", p.pid)
elif what == "go":
    every = next((x.split("=")[1] for x in rest if x.startswith("every=")), "0.5"); long = float(rest[0]); rows = [f"for {long} every {every}"]
    for k in rest[1:]:
        if k.startswith("every="): continue
        name, _, span = k.partition(":"); a, _, b = (span or f"0-{long}").partition("-"); rows.append(f"{name} {a} {b or long}")
    before = set(folder.glob("turn*.png")); play(rows); wait(seen.exists, 300, "playing"); time.sleep(.6); print(seen.read_text())
    new = sorted(set(folder.glob("turn*.png")) - before)
    if new:
        from PIL import Image
        cols = min(3, len(new)); pics = [Image.open(p).convert("RGB").resize((640, 360)) for p in new]; sheet = Image.new("RGB", (640 * cols, 360 * -(-len(pics) // cols)))
        for i, p in enumerate(pics): sheet.paste(p, (640 * (i % cols), 360 * (i // cols)))
        name = folder / f"sheet_{new[0].name[4:7]}.jpg"; sheet.save(name, quality=88); print("pictures, left to right and down:", name)
elif what == "stop":
    if alive(): play(["quit"]); end = time.time() + 40
    while alive() and time.time() < end: time.sleep(.3)
    print("stopped" if not alive() else "still closing")
else: sys.exit(__doc__)
