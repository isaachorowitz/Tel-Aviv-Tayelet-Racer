import json,glob,math
from shapely.geometry import Polygon,LineString,Point
B={}
for f in glob.glob('world/chunks/*.json'):
    for b in json.load(open(f))['buildings']: B[b['id']]=b
import sys; sys.path.insert(0,'scripts')
H={'royal':['m35814'],'opera':['m42662','m42954'],'promenade':['m41171','m38415'],'park':['m21258'],'orchid':['m45609','m41397'],'sheraton':['m41361'],'ren':['m20932','m19739'],'crowne':['m15528'],'herods':['m19208'],'carlton':['m16417'],'hilton':['m20874','m20875','m41517'],'dan':['m45607'],'etzel':['m3022'],'hassan':['m12783'],'surfclub':['m38684','m45439'],'atarim':['m15945','m20325']}
for k,v in H.items():
    for i in v:
        b=B.get(i); 
        if b:
            P=[(b['p'][j],b['p'][j+1]) for j in range(0,len(b['p']),2)]; q=Polygon(P).bounds
            print(k,i,'x %.0f z %.0f h %.0f'%(b['x'],b['z'],b['h']),[round(t) for t in q])
r=json.load(open('world/roads.json')); coast=json.load(open('world/coast.json'))
pts=r['points']; ways=r['ways']
C=[]
for s in coast:
    n=int(s['id'][1:])
    if 18<=n<=57: C+=s['path']
L=LineString(C); print('coast len',L.length)
seg={}
for a,b,w,_ in r['edges']:
    A=pts[a];Bq=pts[b]
    d=L.distance(LineString([A[:2],Bq[:2]]))
    if d<130: seg.setdefault(w,[]).append((A,Bq,d))
for w,es in sorted(seg.items(),key=lambda t:-t[1][0][0][1]):
    y=ways[w]; zs=[e[0][1] for e in es]+[e[1][1] for e in es]; xs=[e[0][0] for e in es]
    ln=sum(math.dist(e[0][:2],e[1][:2]) for e in es)
    if ln>60: print(w,y['kind'],y['name'] or y.get('he'),'lanes',y['lanes'],'w',y['width'],'dir',y['dir'],'z %.0f..%.0f x %.0f len %.0f'%(max(zs),min(zs),sum(xs)/len(xs),ln))
g=json.load(open('world/ground.json'))
for i,w in enumerate(g['walk']): print(i,len(w),w[0],w[-1])
