"""own.py <finished build>: keeps Uman (pakchunk2) out of the downloads everybody gets.
The page fetches every late file behind the menu, except one that belongs to a renderer it is not running: that one it fetches, and stores, when the game
first reads it. This game always runs the deferred renderer, so Uman's file is marked as the forward one's."""
import json,os,shutil,subprocess,sys
from pathlib import Path
root=Path(sys.argv[1]);found=0
for name in ('wasm-manifest.json','wasm-cache.json'):
    f=root/name;text=f.read_text();rows=json.loads(text)
    for e in rows:
        if (e.get('url') or e.get('path','')).split('/')[-1].lower()=='pakchunk2-wasm.ucas' and e.get('late'): e['tier']='forward';found+=1
    if not found: continue
    f.write_text(json.dumps(rows,separators=(',',':')))
    small=root/(name+'.br')
    if small.exists():
        small.unlink();tool=shutil.which('brotli') or '/opt/homebrew/bin/brotli'
        if os.path.exists(tool): subprocess.run([tool,'-q','11','-o',str(small),str(f)],check=True);os.utime(small)   # brotli gives it the date of the file it came from
print('UMAN_APART' if found==2 else 'Uman has no file of its own in this build')
