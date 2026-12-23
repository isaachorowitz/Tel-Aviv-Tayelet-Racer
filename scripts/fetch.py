"""fetch.py <folder> name=url ... : save generated files, with a contact sheet in Cleanup."""
import sys,urllib.request,pathlib
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
o=pathlib.Path(sys.argv[1]);o.mkdir(parents=True,exist_ok=True);ims=[]
def get(a):
    n,u=a.split('=',1);p=o/n
    p.write_bytes(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'curl/8'}),timeout=120).read());return p
for p in ThreadPoolExecutor(8).map(get,sys.argv[2:]):
    if p.suffix in('.png','.jpg','.webp'): ims.append(Image.open(p).convert('RGB'))
    print(p.name,p.stat().st_size)
if ims:
    h=700;ims=[i.resize((int(i.width*h/i.height),h)) for i in ims];W=sum(i.width for i in ims[:6])
    s=Image.new('RGB',(W,h));x=0
    for i in ims[:6]: s.paste(i,(x,0));x+=i.width
    if s.width>2400: s=s.resize((2400,int(h*2400/s.width)))
    s.save(pathlib.Path.home()/'Cleanup/Tel-Aviv-Tayelet-Racer/2026-12-23-build/sheet.jpg')
