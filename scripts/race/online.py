"""Drive three Unreal games against a local room worker, with one optionally on the jitter proxy."""
import argparse, os, pathlib, re, subprocess, time
from contextlib import ExitStack

def race(args, course):
    output = args.output.resolve() / course
    output.mkdir(parents=True, exist_ok=False)
    root = pathlib.Path(__file__).resolve().parents[2]
    clients, logs = [], []
    with ExitStack() as files:
        try:
            for i in range(3):
                folder = output / str(i)
                folder.mkdir()
                port = args.proxy if i == 1 and args.proxy else args.port
                logs.append(folder / "game.log")
                cmd = [str(args.binary.resolve()), "-stdout", "-FullStdOutLogOutput", "-unattended", "-nosound", "-NoTrace", "-NoAnalytics", "-NoCount"] if args.binary else ["scripts/ue.sh", "play"]
                cmd += ["-NullRHI", "-ExecCmds=t.MaxFPS 60", f"-RaceOut={folder}", f"-RaceAuto={course}", f"-RaceRoom={code if i else 'create'}", "-RaceWait=3", f"-RaceRacer={(10 + (args.courses.index(course) % 6),9,3)[i]}", f"-RoomTo=http://127.0.0.1:{port}"]
                clients.append(subprocess.Popen(cmd, cwd=root, env=dict(os.environ, LOG=f"online-{course}-{i}"), stdout=files.enter_context(logs[i].open("w")), stderr=subprocess.STDOUT))
                if i == 0:
                    for _ in range(180):
                        result = folder / "result.txt"
                        m = re.search(r"RACE_ROOM (\d{5})", result.read_text()) if result.exists() else None
                        if m:
                            code = m[1]
                            break
                        if clients[0].poll() is not None: raise RuntimeError("Host exited")
                        time.sleep(.5)
                    else: raise TimeoutError("No room")
                    print(course, "host joined", flush=True)
            end = time.monotonic() + 360
            while any(c.poll() is None for c in clients):
                if time.monotonic() >= end: raise TimeoutError(course)
                if any("RACE_NET_LOST" in p.read_text() for p in output.glob("*/result.txt")): raise RuntimeError("Lost room")
                time.sleep(2)
            tables = set()
            for c, l in zip(clients, logs):
                result = l.with_name("result.txt").read_text()
                print(result.strip(), flush=True)
                table = re.search(rf"RACE_ONLINE {course} .* karts (.+)", result)
                if c.returncode or not table or "RACE_NET_LOST" in result: raise RuntimeError(l)
                rows = table[1].split()
                if len(rows) != 8 or any(float(row.split(":")[2]) <= 0 for row in rows): raise RuntimeError("Incomplete field")
                tables.add(tuple(rows))
            if len(tables) != 1: raise RuntimeError("Results differ across games")
            subprocess.run(["python3", "scripts/net_compare.py", *logs], cwd=root, check=True)
        finally:
            for c in clients:
                if c.poll() is None: c.terminate()
            for c in clients:
                try: c.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    c.kill()
                    c.wait()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("courses", nargs="+", choices=["boardwalk", "street", "mixed", "uman", "jerusalem", "haifa", "rothschild", "eilat", "deadsea", "intercity"])
    parser.add_argument("--port", type=int, default=8879)
    parser.add_argument("--proxy", type=int)
    parser.add_argument("--binary", type=pathlib.Path)
    args = parser.parse_args()
    for course in args.courses: race(args, course)
