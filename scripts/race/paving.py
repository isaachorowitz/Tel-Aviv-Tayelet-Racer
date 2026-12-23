"""python paving.py : the rebuilt promenade's floor (grey slabs, big rings and discs of dark cobbles) and the Clore Park sea path (charcoal and cream waves).
Both are 8 m across by 16 m along and tile in both directions. Writes colour, normal and occlusion-roughness-metal maps to world/race/art."""
import numpy as np,pathlib
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from PIL import Image
OUT=pathlib.Path(__file__).resolve().parents[2]/'world/race/art';W,H=2048,4096;PX=8/W;rng=np.random.default_rng(12)
Y,X=np.mgrid[0:H,0:W]*PX;wr=lambda a:nd.gaussian_filter(a,[1,1],mode='wrap')
def noise(cells,oct=4,seed=0):
    r=np.random.default_rng(seed);o=np.zeros((H,W));a=1
    for k in range(oct):
        c=cells*2**k;g=r.normal(size=(2*c,c));g=np.pad(g,((0,1),(0,1)),mode='wrap');yy=np.linspace(0,2*c,H,endpoint=False);xx=np.linspace(0,c,W,endpoint=False);o+=a*nd.map_coordinates(g,np.meshgrid(yy,xx,indexing='ij'),order=1);a*=.55
    return o/o.std()
def cells(jit,size,seed):
    """Irregular stones: nearest and second nearest site on a wrapped grid."""
    r=np.random.default_rng(seed);nx,ny=round(8/size),round(16/size);gx,gy=np.meshgrid(np.arange(nx),np.arange(ny));p=np.stack([(gx+.5+(gy%2)*.5+r.uniform(-jit,jit,gx.shape))*8/nx,(gy+.5+r.uniform(-jit,jit,gx.shape))*16/ny],-1).reshape(-1,2)
    A=np.concatenate([p+[i*8,j*16] for i in(-1,0,1) for j in(-1,0,1)]);d,i=cKDTree(A).query(np.c_[X.ravel(),Y.ravel()],k=2,workers=6);return ((d[:,1]-d[:,0])).reshape(H,W),(i[:,0]%len(p)).reshape(H,W),len(p)
def slabs(row=.5,sizes=(.5,.75,1.)):
    """Courses of broken bond slabs."""
    ed=np.full((H,W),9.);idn=np.zeros((H,W),int);n=0;rows=round(16/row);row=16/rows
    for k in range(rows):
        y0=k*row;a=slice(round(y0/PX),round((y0+row)/PX));L=[];t=0
        while t<7.4: l=rng.choice(sizes);L.append(l);t+=l
        L[-1]+=8-t;off=rng.uniform(0,8);e=(off+np.r_[0,np.cumsum(L)])
        x=(X[a]-off)%8+off;j=np.clip(np.searchsorted(e,x,side='right')-1,0,len(L)-1);dx=np.minimum(x-e[j],e[j+1]-x);dy=np.minimum(Y[a]-y0,y0+row-Y[a]);ed[a]=np.minimum(dx,dy);idn[a]=n+j;n+=len(L)
    return ed,idn,n
def save(n,C,h,rough,ao):
    gy=(np.roll(h,-1,0)-np.roll(h,1,0))/(2*PX);gx=(np.roll(h,-1,1)-np.roll(h,1,1))/(2*PX);N=np.stack([-gx,-gy,np.ones_like(gx)],-1);N/=np.linalg.norm(N,axis=-1,keepdims=True)
    s=np.where(C<=.0031308,C*12.92,1.055*np.clip(C,0,1)**(1/2.4)-.055);Image.fromarray((np.clip(s,0,1)*255).astype('u1')).save(OUT/('T_%s_C.png'%n));Image.fromarray(((N*.5+.5)*255).astype('u1')).save(OUT/('T_%s_N.png'%n))
    Image.fromarray((np.stack([np.clip(ao,0,1),np.clip(rough,.05,1),np.zeros_like(ao)],-1)*255).astype('u1')).save(OUT/('T_%s_O.png'%n));print(n,'mean',C.mean((0,1)).round(3))
if __name__=='__main__':
    big=noise(3,5,1);fine=noise(160,3,2);grit=rng.normal(size=(H,W));stain=np.clip(noise(5,5,3)-.9,0,2)
    ed,idn,n=slabs();tone=rng.normal(size=n)[idn];g=np.clip(ed/.006,0,1);bev=np.clip(ed/.014,0,1)
    base=.235*(1+.075*tone+.035*big+.05*fine*.5+.03*grit)[...,None]*np.array([.985,1.0,1.035]);base*=(1-.16*stain)[...,None];base=base*(.42+.58*g[...,None]);hs=.0022*bev**.5+.00035*fine+.0008*tone*g;rs=.62+.06*fine-.05*stain;ao=.55+.45*bev
    # Town sidewalks: the same broken bond in warm grey concrete.
    save('Sidewalk',base*1.12*np.array([1.09,1.,.86]),hs,rs+.08,ao)
    # The walk itself: small staggered charcoal slabs in two close tones. Wide faint circles of cobbles, and curving bands of broken flagstone between them.
    sd,ids_,ns=slabs(.33,(.33,.5,.66));two=rng.choice([-1.,1.],ns,p=[.42,.58])[ids_];st=rng.normal(size=ns)[ids_];sg=np.clip(sd/.005,0,1);sb=np.clip(sd/.012,0,1)
    base=.142*(1+.105*two+.05*st+.05*big+.03*fine+.035*grit)[...,None]*np.array([1.0,1.0,1.012]);base*=(1-.20*stain)[...,None];base=base*(.46+.54*sg[...,None]);hs=.0018*sb**.5+.00035*fine+.0007*st*sg;rs=.60+.06*fine-.05*stain;ao=.55+.45*sb
    f,idc,m=cells(.36,.095,7);ct=rng.normal(size=m)[idc];k=np.clip((f-.005)/.016,0,1);dome=np.clip(f/.04,0,1)**.5
    cob=.108*(1+.20*ct+.06*fine+.05*grit)[...,None]*np.array([1.035,1.,.955]);cob=cob*(.46+.54*k[...,None]);hc=.0060*dome*k-.002+.0005*fine;rc=.70-.10*dome+.05*fine
    ff,idf,mf=cells(.40,.42,17);ft=rng.normal(size=mf)[idf];fk=np.clip((ff-.016)/.02,0,1);flag=.175*(1+.13*ft+.05*big+.04*grit)[...,None]*np.array([1.06,1.,.90]);flag=flag*(.40+.60*fk[...,None]);hf=.0030*np.clip(ff/.05,0,1)**.5+.0010*fine+.0010*ft*fk;rf=.68+.05*fine
    M=np.zeros((H,W));wob=.035*nd.gaussian_filter(rng.normal(size=(H,W)),14,mode='wrap')/ .0113*.35
    for cx,cy,a,b,hole in((1.6,3.0,3.1,2.75,1.75),(5.9,8.2,3.3,2.9,0),(2.4,13.0,2.9,2.6,1.55)):
        dx=(X-cx+4)%8-4;dy=(Y-cy+8)%16-8;r=np.hypot(dx/a,dy/b)*min(a,b)+wob;D=np.clip((min(a,b)-r)/.012,0,1)
        if hole: D*=np.clip((r-hole)/.012,0,1)
        M=np.maximum(M,D)
    dx=(X-(4.6+1.5*np.sin(2*np.pi*Y/16+.8)+.35*np.sin(2*np.pi*Y/8))+4)%8-4;B=np.clip((.62+.10*np.sin(2*np.pi*Y/16*3)-np.abs(dx)+.10*(ft))/.012,0,1)
    q=M[...,None];C=base*(1-q)+cob*q;h=hs*(1-M)+hc*M;R=rs*(1-M)+rc*M;A=ao*(1-M)+(.5+.5*dome)*M;q=B[...,None]
    # Chewing gum, drips and rust runs that every busy pavement collects.
    spots=np.zeros((H,W))
    for x_,y_,s_ in zip(rng.uniform(0,8,420),rng.uniform(0,16,420),rng.uniform(.010,.026,420)):
        i,j=int(y_/PX),int(x_/PX);n_=int(s_/PX)+2;yy,xx=np.mgrid[-n_:n_+1,-n_:n_+1]*PX;v=np.clip((s_-np.hypot(xx,yy*rng.uniform(.7,1.3)))/.004,0,1);ii=(np.arange(i-n_,i+n_+1))%H;jj=(np.arange(j-n_,j+n_+1))%W;spots[np.ix_(ii,jj)]=np.maximum(spots[np.ix_(ii,jj)],v)
    C=C*(1-q)+flag*q;C*=(1-.38*spots)[...,None];save('Promenade',C,h*(1-B)+hf*B,R*(1-B)+rf*B,A*(1-B)+(.5+.5*fk)*B)
    # Clore Park: wide pools of exposed aggregate, warm tan and soft charcoal, that swell and pinch along the path like the photographs.
    u=X+1.05*np.sin(2*np.pi*Y/16)+.38*np.sin(2*np.pi*Y/8+1.)+.10*wr(noise(3,2,21));v=(u/4.0)%1;wd=.25+.085*np.sin(2*np.pi*Y/16+2.2)*np.where((u/8)%1<.5,1,-1);w=np.clip((np.abs(v-.5)-wd)/.003+.5,0,1);jt=np.minimum(Y%4,4-Y%4);jn=np.clip(jt/.007,0,1);p,idp,m2=cells(.45,.018*2.2,9);pt=rng.normal(size=m2)[idp]
    dark=.092*(1+.34*pt+.10*big)[...,None]*np.array([1.03,1.,.97]);cream=.36*(1+.20*pt+.07*big)[...,None]*np.array([1.13,.985,.80]);c=dark*(1-w[...,None])+cream*w[...,None];c*=(1-.18*stain)[...,None]*(.6+.4*jn[...,None])*(1+.05*grit)[...,None]
    save('CloreWave',c,.0022*np.clip(p/.016,0,1)*jn+.0004*fine,.72+.05*fine,.7+.3*jn)
