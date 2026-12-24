"""sync.py <unreal/Content> <browser copy>: brings new and changed content into the browser copy and says what has to be lightened again.
originals.json keeps the size and date of every original as it was copied. changed.txt lists the packages still to be lightened; build.sh deletes it once they are.
NAMES='C_ D_' also takes the models and pictures whose names start like that, changed or not. SINCE=<date, as in 2026-12-23T13:00> is for a copy older than this script."""
import datetime,json,os,subprocess,sys
from pathlib import Path
A=Path(sys.argv[1]).resolve();C=Path(sys.argv[2]).resolve();B=C/'Content';J=C/'originals.json';T=C/'changed.txt'
if not (C/'BROWSER_COPY').exists(): sys.exit('not a browser copy: '+str(C))
now={}
for d,_,files in os.walk(A):
    for f in files:
        if f!='.DS_Store': p=os.path.join(d,f);s=os.stat(p);now[os.path.relpath(p,A)]=[s.st_size,int(s.st_mtime)]
some=tuple(os.environ.get('NAMES','').split())
if J.exists(): old=json.loads(J.read_text())
else:   # what was there before the copy was made came with it
    t=datetime.datetime.fromisoformat(os.environ['SINCE']).timestamp() if os.environ.get('SINCE') else B.stat().st_birthtime
    old={k:v for k,v in now.items() if v[1]<t and (B/k).exists()}
new=[k for k,v in now.items() if old.get(k)!=v or (some and k.endswith('.uasset') and os.path.basename(k).startswith(some))];gone=[k for k in old if k not in now]
todo=set(T.read_text().split()) if T.exists() else set()
for k in new:
    (B/k).parent.mkdir(parents=True,exist_ok=True);subprocess.run(['cp','-c',str(A/k),str(B/k)],check=True)
    if k.endswith(('.uasset','.umap')): todo.add('/Game/'+k.rsplit('.',1)[0])
for k in gone:
    (B/k).unlink(missing_ok=True);todo.discard('/Game/'+k.rsplit('.',1)[0])
if gone and not todo: todo.add('/Game/Race/Tayelet')   # the list of late packages has to be made again
if todo: T.write_text('\n'.join(sorted(todo))+'\n')
J.write_text(json.dumps(now));print('content: %d new or changed, %d gone, %d to lighten'%(len(new),len(gone),len(todo)))
