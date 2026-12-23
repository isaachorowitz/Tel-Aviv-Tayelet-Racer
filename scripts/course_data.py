"""Racing courses: smoothed 3D centre line, lane widths, racing line, target speed, surface grid."""
import json,numpy as np
from scipy.ndimage import gaussian_filter1d,median_filter
from raster import *
L=np.load(R/'world/lines.npz');D=np.load(R/'world/raster.npz',allow_pickle=True);low=D['low'];top=D['top']
GAUGE=2.
def step(p,s): 
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p[:,:2],axis=0),axis=1))];n=int(d[-1]//s)+1;t=np.linspace(0,d[-1],n)
    return np.stack([np.interp(t,d,p[:,k]) for k in range(p.shape[1])],1)
def frame(p):
    t=np.gradient(p[:,:2],axis=0);t/=np.linalg.norm(t,axis=1)[:,None];return t,np.c_[-t[:,1],t[:,0]]   # right of travel in X east, Y south
def look(a,x,y): return a[np.clip(((y-Z0)/S).astype(int),0,a.shape[0]-1),np.clip(((x-X0)/S).astype(int),0,a.shape[1]-1)]
def heights(p,w):
    t,n=frame(p);o=np.linspace(-w,w,17);q=p[:,None,:2]+n[:,None]*o[None,:,None]
    h=np.median(look(low,q[...,0],q[...,1]),axis=1);h=median_filter(h,15,mode='nearest');return gaussian_filter1d(h,5,mode='nearest')
def racing(p,w,mu=1.32,vmax=31.,seed=0):
    """Least-curvature offset inside the lane, then a forward/backward speed pass."""
    t,n=frame(p);N=len(p);o=np.zeros(N);lim=np.maximum(w-1.15,.2)
    for k in(32,16,8,4,2,1):
        for _ in range(220):
            q=p[:,:2]+n*o[:,None];m=np.r_[q[:1].repeat(k,0),q[:-k]];r=np.r_[q[k:],q[-1:].repeat(k,0)]
            g=((m+r)*.5-q);d=(g*n).sum(1);d[:k]=0;d[-k:]=0;o=np.clip(o+d*.9,-lim,lim)
    o=gaussian_filter1d(o,2);q=p[:,:2]+n*o[:,None]
    a=np.gradient(q,axis=0);b=np.gradient(a,axis=0);k=np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])/np.maximum((a**2).sum(1)**1.5,1e-6);k=gaussian_filter1d(k,2)
    v=np.minimum(vmax,np.sqrt(mu*9.81/np.maximum(k,1e-4)));ds=np.linalg.norm(np.diff(q,axis=0),axis=1)
    for i in range(N-2,-1,-1): v[i]=min(v[i],np.sqrt(v[i+1]**2+2*8.2*ds[i]))
    return o,v,k
def course(name,title,xy,half,tight=3.55):
    p=step(xy,GAUGE);w=half+(tight-half)*gaussian_filter1d(p[:,2],4);p=p[:,:2]
    z=heights(p,float(np.median(w)));p=np.c_[p,z];o,v,k=racing(p,w)
    print(name,len(p),'points',round(np.linalg.norm(np.diff(p,axis=0),axis=1).sum()),'m; slowest',round(v.min(),1),'grade max',round(np.abs(np.diff(z)).max()/GAUGE,3))
    return dict(id=name,title=title,x=p[:,0].round(3).tolist(),y=p[:,1].round(3).tolist(),z=z.round(3).tolist(),w=w.round(2).tolist(),o=o.round(3).tolist(),v=v.round(2).tolist())
walk,road=L['walk'],L['road']
# Built chicanes. The seafront runs almost dead straight, so a flat-out lap has no driving in it: temporary barriers swing the track
# across the full width of the promenade, or over the empty lanes of the closed road. Each is (metres along, sideways shift with + to the sea, ramp, hold).
CHICANES=dict(
 boardwalk=[(420,-7.5,26,10),(765,-10,24,14),(900,-9.5,19,6),(1130,-10,30,22),(1340,-9,18,4),(1560,-11,24,14),(1760,-8.5,17,6),(1960,-9.3,26,16),(2320,9,24,8),(2520,-9,21,8),(2690,-8,26,10)],
 street=[(700,10,24,16),(900,-10,20,8),(1110,11,28,20),(1300,-9.5,18,5),(1490,11,24,14),(1690,-9.5,20,8),(1890,11,18,6),(2090,-10,28,18),(2330,12,22,10),(2530,-11,19,6),(2730,12,26,16),(2930,-10,18,5),(3190,9,24,10)],
 mixed=[(420,-7.5,26,10),(765,-9.5,20,6),(1130,11,24,14),(1330,-9.5,19,6),(1510,11,22,10),(1990,-9.5,22,10),(2330,9,24,8),(2520,-9,21,8),(2690,-8,26,10)])
def weave(cid,xy):
    """Swing the line sideways through each chicane and pinch the lane so the kerbs cannot simply be straight-lined."""
    p=step(xy,1.);t,n=frame(p);s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p[:,:2],axis=0),axis=1))];o=np.zeros(len(p));q=np.zeros(len(p));N=np.c_[gaussian_filter1d(n[:,0],9),gaussian_filter1d(n[:,1],9)];N/=np.linalg.norm(N,axis=1)[:,None]
    for a,d,r,h in CHICANES[cid]:
        u=np.clip((np.abs(s-a)-h/2)/r,0,1);f=.5+.5*np.cos(np.pi*u);o+=d*f;q=np.maximum(q,np.clip(1.35-np.clip((np.abs(s-a)-h/2)/(r*1.25),0,1.35),0,1))
    return np.c_[p[:,:2]+N*o[:,None],q]
def turn(a,b,via,s=7):
    q=np.concatenate([a,np.array(via,float).reshape(-1,2),b]);q=step(q,1.);return step(np.c_[gaussian_filter1d(q[:,0],s,mode='nearest'),gaussian_filter1d(q[:,1],s,mode='nearest')],1.)
def upto(l,z): return l[l[:,1]<z]
def after(l,z): return l[l[:,1]>z]
if __name__=='__main__':
    base=step(np.asarray(walk,float),GAUGE);json.dump(dict(x=base[:,0].round(3).tolist(),y=base[:,1].round(3).tolist(),z=heights(base,4.6).round(3).tolist(),w=[4.6]*len(base)),open(R/'world/race/seafront.json','w'))
    out=[course('boardwalk','The Boardwalk',weave('boardwalk',walk),4.6),course('street','The Street',weave('street',road),4.4)]
    # Zigzag: boardwalk to the Dan, across to the street, back to the boardwalk by the Opera, through the park.
    a=upto(walk,-590);b=road[(road[:,1]>-545)&(road[:,1]<150)];c=after(walk,205)
    out.append(course('mixed','Sea to Street',weave('mixed',turn(turn(a,b,[]),c,[],7)),4.3))
    json.dump(out,open(R/'world/race/courses.json','w'))
    # Surface grid at 0.5 m: 0 asphalt 1 paving 2 cycle track 3 wood 4 grass 5 sand 6 water
    names=[str(m) for m in D['mats']];mat=D['mat'][::2,::2];h=low[::2,::2]
    table=np.ones(len(names)+1,'u1')
    for i,n in enumerate(names,1):
        table[i]={'Asphalt':0,'Solid':0,'Cycle':2,'Wood':3,'Timber':3,'Deck':3,'Grass':4,'Leaf':4,'Sand':5}.get(n,1)
    g=table[mat];g[(h>90)|(h<-.15)]=6
    import struct
    (R/'unreal/Content/Survey').mkdir(exist_ok=True)
    open(R/'unreal/Content/Survey/surface.bin','wb').write(struct.pack('<iifff',g.shape[1],g.shape[0],X0,Z0,.5)+g.tobytes())
    print('surface',g.shape,np.bincount(g.ravel()).tolist(),names)
    # A strip of the walk's own atlas colours tells grass from stone where the material is a shared atlas.
    c=D['col'][::2,::2].astype(int)
    for n in('walk','road'):
        p=L[n];ii=((p[:,1]-Z0)/.5).astype(int);jj=((p[:,0]-X0)/.5).astype(int);print(n,np.bincount(g[ii,jj],minlength=7).tolist(),np.median(c[ii,jj],axis=0))
    import shutil;shutil.copy(R/'world/race/courses.json',R/'unreal/Content/Survey/courses.json')

    # How each course drives: the slowest target speed in every hundred metres.
    import glob
    for c in out:
        P=np.c_[c['x'],c['y']];d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))];v=np.array(c['v']);print(c['id'],round(d[-1]),'m',[int(v[(d>=a)&(d<a+100)].min()*3.6) for a in range(0,int(d[-1])-50,100)],'time',round(float((np.diff(d)/v[1:]).sum()),1))
