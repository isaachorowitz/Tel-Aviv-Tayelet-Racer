"""own.py <finished build>: keeps Uman (pakchunk2) out of the downloads everybody gets.
The page fetches every late file behind the menu, except one that belongs to a renderer it is not running: that one it fetches, and stores, when the game
first reads it. This game always runs the deferred renderer, so Uman's file is marked as the forward one's."""
import json,os,shutil,subprocess,sys
from pathlib import Path
root=Path(sys.argv[1]);found=0
def refresh(f):
    small=f.with_name(f.name+'.br')
    if small.exists():
        tool=shutil.which('brotli') or '/opt/homebrew/bin/brotli'
        subprocess.run([tool,'-f','-q','11','-o',str(small),str(f)],check=True)
        os.utime(small)

# Epic's cache reconstructs headers on every hit. A cached stylesheet served as
# application/octet-stream is ignored by Chromium, including the touch controls.
worker=root/'sw.js'
source=worker.read_text()
marker="function typeOf(url) {"
if "return 'text/css'" not in source:
    if source.count(marker)!=1: raise ValueError("Check the Wasm cache MIME types after the engine update")
    worker.write_text(source.replace(marker,marker+"""
  if (url.endsWith('.css')) return 'text/css';
  if (url.endsWith('.woff2')) return 'font/woff2';
  if (url.endsWith('.webp')) return 'image/webp';
  if (url.endsWith('.png')) return 'image/png';"""))
    refresh(worker)

# The engine reads the inline format list. Expose its machine-readable companion
# for deployment tools without requiring another request on the startup path.
page=root/'index.html'
html=page.read_text()
# Load the cover before first paint, including when the GPU check fails.
tags=['<link rel="stylesheet" href="shell/cover.css">', '<script defer src="shell/audience.js" data-full-game></script>']
if (root/'wasm-texture-sets.json').exists():
    tags.append('<link rel="alternate" type="application/json" title="Texture sets" href="wasm-texture-sets.json">')
missing=[tag for tag in tags if tag not in html]
if missing:
    if '</head>' not in html: raise ValueError('Missing page head')
    page.write_text(html.replace('</head>','\n'.join(missing)+'\n</head>',1))
    refresh(page)
for name in ('wasm-manifest.json','wasm-cache.json'):
    f=root/name;text=f.read_text();rows=json.loads(text)
    for e in rows:
        if (e.get('url') or e.get('path','')).split('/')[-1].lower() in ('pakchunk2-wasm.ucas','pakchunk2-wasm_astc.ucas') and e.get('late'): e['tier']='forward';found+=1
    if not found: continue
    f.write_text(json.dumps(rows,separators=(',',':')))
    refresh(f)
print('UMAN_APART' if found>=2 else 'Uman has no file of its own in this build')
