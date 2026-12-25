"""Compare built native resources to the published instant race, without devices."""
import argparse
from pathlib import Path
from zipfile import ZipFile

parser = argparse.ArgumentParser()
parser.add_argument("--apk", type=Path, required=True)
parser.add_argument("--app", type=Path, required=True)
args = parser.parse_args()
base = Path(__file__).resolve().parents[3] / "site/public/quick"
files = [p for p in base.rglob("*") if p.is_file() and not p.name.startswith(".")]
size = sum(p.stat().st_size for p in files)
if size >= 2_000_000:
    raise SystemExit(f"Quick assets exceed budget: {size}")
with ZipFile(args.apk) as apk:
    for path in sorted(files):
        name = path.relative_to(base)
        expected = path.read_bytes()
        if (args.app / "quick" / name).read_bytes() != expected:
            raise SystemExit(f"iOS bundle differs: {name}")
        if apk.read(f"assets/{name}") != expected:
            raise SystemExit(f"Android bundle differs: {name}")
print(f"Web, iOS and Android have {len(files)} matching resources ({size:,} bytes).")
