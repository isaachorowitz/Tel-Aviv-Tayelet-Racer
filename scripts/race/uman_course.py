"""The Uman course: centre line, widths, heights, racing line and target speeds.
The lie of the land follows the map loosely (Pushkina Street, the lake, Sofiyivka park), pulled together into one lap-length drive.
Everything is authored round (0,0) and moved far south of Tel Aviv, so the two places never share a view.
In: nothing. Out: world/race/uman/course.json, and with --publish the last entry of unreal/Content/Survey/courses.json."""
import json,pathlib,sys,numpy as np
from scipy.ndimage import gaussian_filter1d
R=pathlib.Path(__file__).resolve().parents[2];OUT=R/'world/race/uman';HOME=np.array([0.,9000.])
# Corners as x east, y south, radius. Straights join them.
LINE=[(378,436,0),(322,272,70),(204,200,80),(112,122,60),(34,84,45),(-2,8,13),(86,-14,12.5),(94,-92,12.5),(176,-104,90),(326,-128,40),(366,-232,110),(352,-356,14),(262,-364,13),(256,-436,17),(338,-470,26),(372,-610,150),(376,-752,0)]
def step(p,s):
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p[:,:2],axis=0),axis=1))];n=int(d[-1]//s)+1;t=np.linspace(0,d[-1],n)
    return np.stack([np.interp(t,d,p[:,k]) for k in range(p.shape[1])],1)
def frame(p):
    t=np.gradient(p[:,:2],axis=0);t/=np.linalg.norm(t,axis=1)[:,None];return t,np.c_[-t[:,1],t[:,0]]   # right of travel in X east, Y south
def racing(p,w,mu=1.32,vmax=31.):
    """The same least-curvature line and speed pass the other courses use (scripts/course_data.py, which needs the city rasters)."""
    t,n=frame(p);N=len(p);o=np.zeros(N);lim=np.maximum(w-1.15,.2)
    for k in(32,16,8,4,2,1):
        for _ in range(220):
            q=p[:,:2]+n*o[:,None];m=np.r_[q[:1].repeat(k,0),q[:-k]];r=np.r_[q[k:],q[-1:].repeat(k,0)]
            d=(((m+r)*.5-q)*n).sum(1);d[:k]=0;d[-k:]=0;o=np.clip(o+d*.9,-lim,lim)
    o=gaussian_filter1d(o,2);q=p[:,:2]+n*o[:,None]
    a=np.gradient(q,axis=0);b=np.gradient(a,axis=0);k=np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])/np.maximum((a**2).sum(1)**1.5,1e-6);k=gaussian_filter1d(k,2)
    v=np.minimum(vmax,np.sqrt(mu*9.81/np.maximum(k,1e-4)));ds=np.linalg.norm(np.diff(q,axis=0),axis=1)
    for i in range(N-2,-1,-1): v[i]=min(v[i],np.sqrt(v[i+1]**2+2*8.2*ds[i]))
    return o,v,k
def fillet():
    P=np.array([a[:2] for a in LINE],float);out=[P[:1]]
    for i in range(1,len(P)-1):
        a,b=P[i-1]-P[i],P[i+1]-P[i];a/=np.linalg.norm(a);b/=np.linalg.norm(b);h=np.arccos(np.clip(a@b,-1,1))/2;r=LINE[i][2];c=P[i]+(a+b)/np.linalg.norm(a+b)*r/np.sin(h)
        u,v=P[i]+a*r/np.tan(h)-c,P[i]+b*r/np.tan(h)-c;g=np.pi-2*h;f=np.linspace(0,1,max(8,int(r*g*4)))[:,None];out.append(c+(u*np.sin((1-f)*g)+v*np.sin(f*g))/np.sin(g))
    return np.concatenate(out+[P[-1:]])
# metres along: height, half width
Z=[(0,17.5),(120,16.6),(300,13.2),(470,11.6),(600,11.4),(700,11.1),(820,10.6),(853,10.5),(866,11.35),(866.9,11.35),(872,9.4),(893,6.5),(925,5.6),(1090,5.3),(1160,5.7),(1240,8.2),(1330,10.4),(1420,11.),(1450,11.2),(1545,11.2),(1585,10.6),(1800,10.)]
W=[(0,5.6),(90,5.6),(150,5.),(330,5.),(350,4.3),(380,4.3),(400,5.),(520,5.3),(600,5.4),(690,4.7),(770,4.8),(840,5.2),(930,5.6),(1100,5.6),(1180,5.2),(1260,4.8),(1340,4.8),(1400,4.5),(1446,2.75),(1452,2.6),(1532,2.6),(1540,2.8),(1580,5.4),(1800,6.)]
PLACES=[(0,'The airport bus'),(70,'Pushkina Street'),(345,'Security gate'),(560,'The courtyards'),(690,'The market'),(850,'The steps'),(915,'The lake'),(1180,'Sofiyivka park'),(1440,'The narrow bridge'),(1545,'Do not fear')]
def build():
    q=step(fillet(),.5);q=np.c_[gaussian_filter1d(q[:,0],4,mode='nearest'),gaussian_filter1d(q[:,1],4,mode='nearest')]
    q=step(q,1.);s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))]
    zz=np.array(Z);z=np.interp(s,zz[:,0],zz[:,1]);soft=gaussian_filter1d(z,9,mode='nearest');k=np.clip(np.minimum(np.abs(s-864)/16-.6,1),0,1);z=soft*k+gaussian_filter1d(z,.9,mode='nearest')*(1-k)   # the lip of the jump stays sharp
    w=gaussian_filter1d(np.interp(s,*np.array(W).T),2.5,mode='nearest');o,v,c=racing(np.c_[q,z],w)
    # Nobody takes off flat out: the landing is short of the lake bend.
    v=np.minimum(v,np.interp(s,[0,838,850,866,880,892,1800],[31,31,22,21,24,31,31]))
    for i in range(len(v)-2,-1,-1): v[i]=min(v[i],np.sqrt(v[i+1]**2+2*8.2))
    return q,z,w,o,v,c,s
def entry():
    q,z,w,o,v,c,s=build();f=lambda a,n:[round(float(x),n) for x in a];X=q+HOME
    road=np.where((s<560)|((s>690)&(s<850)),1,0)
    return dict(id='uman',title='Uman',x=f(X[:,0],3),y=f(X[:,1],3),z=f(z,4),w=f(w,3),o=f(o,3),v=f(v,2),r=road.tolist(),places=[list(a) for a in PLACES],z0=f(z,4))
if __name__=='__main__':
    OUT.mkdir(parents=True,exist_ok=True);e=entry();(OUT/'course.json').write_text(json.dumps(e));q,z,w,o,v,c,s=build()
    r=1/np.maximum(c,1e-4);print('length %.0f, tightest %.1f m, slowest %.1f, about %.0f s'%(s[-1],r.min(),v.min(),(1/np.maximum(v,1)).sum()))
    # The inside of a bend must never fold over itself.
    t,n=frame(q);k=np.gradient(np.unwrap(np.arctan2(t[:,1],t[:,0])),s);print('centre radius minus half width, least %.1f at %.0f'%min((1/max(abs(a),1e-4)-b-1,x) for a,b,x in zip(k,w,s)))
    print('hard corners',[(int(s[i]),round(float(v[i]),1)) for i in range(5,len(v)-5) if v[i]==v[max(0,i-25):i+26].min() and v[i]<19])
    for i,a in enumerate(q[::20]):
        d=np.linalg.norm(q-a,axis=1);far=np.abs(s-s[i*20])>70
        if d[far].min()<24: print('close to itself',int(s[i*20]),round(float(d[far].min()),1))
    if '--publish' in sys.argv:
        P=pathlib.Path(sys.argv[sys.argv.index('--publish')+1]) if len(sys.argv)>sys.argv.index('--publish')+1 else R/'unreal/Content/Survey/courses.json'
        C=[k for k in json.loads(P.read_text()) if k['id']!='uman']+[e];T=P.with_suffix('.new');T.write_text(json.dumps(C));T.replace(P);print('published',P,[k['id'] for k in C])
