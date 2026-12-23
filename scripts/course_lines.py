"""Extract the two racing lines from the surveyed ways, smooth, resample and measure clear width."""
import json,math,heapq,numpy as np
from scipy.ndimage import gaussian_filter1d
from raster import *
r=json.load(open(R/'world/roads.json'));P=r['points']
GAP=34
def graph(ways):
    g={}
    for a,b,w,_ in r['edges']:
        if w in ways:
            A=tuple(np.round(P[a][:2],2));B=tuple(np.round(P[b][:2],2));d=math.dist(A,B)
            g.setdefault(A,[]).append((B,d));g.setdefault(B,[]).append((A,d))
    # bridge small gaps between way ends
    ks=list(g)
    for i,A in enumerate(ks):
        for B in ks[i+1:]:
            d=math.dist(A,B)
            if 0<d<GAP: g[A].append((B,d*3));g[B].append((A,d*3))
    return g
def route(ways,s,e):
    g=graph(ways);near=lambda q:min(g,key=lambda k:math.dist(k,q));s,e=near(s),near(e)
    D={s:0};prev={};h=[(0,s)]
    while h:
        d,u=heapq.heappop(h)
        if u==e:break
        if d>D[u]:continue
        for v,w in g[u]:
            if d+w<D.get(v,1e9):D[v]=d+w;prev[v]=u;heapq.heappush(h,(d+w,v))
    if e not in D: raise SystemExit(f'no route; reached {max(D,key=lambda k:k[1])}')
    o=[e]
    while o[-1]!=s:o.append(prev[o[-1]])
    return np.array(o[::-1])
def resample(p,step=1.):
    d=np.r_[0,np.cumsum(np.hypot(*np.diff(p,axis=0).T))];t=np.arange(0,d[-1],step)
    return np.c_[np.interp(t,d,p[:,0]),np.interp(t,d,p[:,1])]
def smooth(p,s):
    q=np.c_[gaussian_filter1d(p[:,0],s,mode='nearest'),gaussian_filter1d(p[:,1],s,mode='nearest')]
    return resample(q)
def chain(*legs): return np.concatenate([route(*l) for l in legs])
WALK=smooth(resample(chain(({3145,3146,6401},(-62,-1430),(-659,634)),({10446,7,1985},(-672,650),(-1145,1745)))),6)
N={2045,945,2046,1017,4990,948};H={946,6795,6794,3501,1505,3512,3102,9997}
def attempt(w,s,e):
    try: return route(w,s,e)
    except SystemExit as x: print(w,s,e,x); raise
ROAD=smooth(resample(chain((N,(10,-1420),(-108,-963)),(H,(-150,-937),(-1090,1768)))),7)
if __name__=='__main__':
    import sys; sys.path.insert(0,'.')
    from planview import draw
    for n,L in(('walk',WALK),('road',ROAD)): print(n,len(L),L[0],L[-1])
    print('separation',[round(float(np.hypot(*(ROAD-p).T).min()),1) for p in WALK[::150]])
    import os;O=os.path.expanduser('~')+'/Cleanup/Tel-Aviv-Tayelet-Racer/2026-12-23-build/'
    draw(-1300,220,-1560,1860,O+'plan_all.png',.16,[(WALK,(255,0,255)),(ROAD,(0,0,255))])
    np.savez(R/'world/lines.npz',walk=WALK,road=ROAD)
