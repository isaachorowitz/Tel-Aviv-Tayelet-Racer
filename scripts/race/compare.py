"""Photo beside game, from the photo's own solved camera.
compare.py views <out.csv> [filter]        writes the camera list for -RaceViewFile
compare.py pair <shots folder> <out folder> crops each capture to its photo's frame and builds pairs and contact sheets."""
import json,sys,math,pathlib
from PIL import Image
R=pathlib.Path(__file__).resolve().parents[2];T=R/'reference/tayelet';P=json.load(open(T/'photos.json'));A=16/9
def key(p): return pathlib.Path(p['file']).stem
def fit(p,w,h):
    """Horizontal angle of a 16:9 view that contains the photo's whole frame, and the crop that recovers it."""
    t=math.tan(math.radians(p['camera'][5])/2);v=t*h/w;W=max(t,v*A);return math.degrees(2*math.atan(W)),t/W,v/(W/A)
if sys.argv[1]=='views':
    q=sys.argv[3] if len(sys.argv)>3 else '';o=[]
    for p in P:
        c=p.get('camera')
        if not c or q not in key(p): continue
        w,h=Image.open(T/p['file']).size;f,_,_=fit(p,w,h);o.append('%s,%s,%.2f'%(key(p),','.join('%.3f'%v for v in c[:5]),f))
    pathlib.Path(sys.argv[2]).write_text('\n'.join(o)+'\n');print(len(o),'views')
else:
    S,O=map(pathlib.Path,sys.argv[2:4]);O.mkdir(parents=True,exist_ok=True);done=[]
    for p in P:
        f=S/(key(p)+'.png')
        if not f.exists(): continue
        a=Image.open(T/p['file']).convert('RGB');g=Image.open(f).convert('RGB');_,cw,ch=fit(p,*a.size);w,h=g.size;g=g.crop((int(w*(1-cw)/2),int(h*(1-ch)/2),int(w*(1+cw)/2),int(h*(1+ch)/2)))
        H=620;a=a.resize((int(a.width*H/a.height),H),Image.LANCZOS);g=g.resize((a.width,H),Image.LANCZOS);m=Image.new('RGB',(a.width*2+8,H),'white');m.paste(a,(0,0));m.paste(g,(a.width+8,0));m.save(O/(key(p)+'.jpg'),quality=90);done.append(m)
    for i in range(0,len(done),8):
        c=done[i:i+8];s=Image.new('RGB',(2000,4*340),'#222')
        for j,m in enumerate(c): m=m.copy();m.thumbnail((990,330));s.paste(m,(j%2*1000+5,j//2*340+5))
        s.save(O/('sheet_%02d.jpg'%(i//8)),quality=88)
    print(len(done),'pairs')
