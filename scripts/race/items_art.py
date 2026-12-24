"""python items_art.py [look.png] : the food fight's own simple models and their pictures. Everything here is made from plain shapes, light enough for the browser as it is.
Model space is Unreal's in metres: X forward, Y right, Z up."""
import sys,pathlib,json;sys.path.insert(0,str(pathlib.Path(__file__).parent))
from artkit import *
from PIL import Image,ImageDraw,ImageFont,ImageFilter
I='/Game/Race/Items';F0='/System/Library/Fonts/Supplemental/';rng=np.random.default_rng(8)
def grid(P,N,U):
    """A sheet of points to triangles that face the way their normals do."""
    c=[(slice(None,-1),slice(None,-1)),(slice(1,None),slice(None,-1)),(slice(1,None),slice(1,None)),(slice(None,-1),slice(1,None))];out=[]
    for A in(P,N,U): out.append(np.concatenate([np.stack([A[c[k]].reshape(-1,A.shape[-1]) for k in t],1) for t in((0,1,2),(0,2,3))]))
    p,n,u=out;keep=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)>1e-9;p,n,u=p[keep],n[keep],u[keep];f=(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])*n.mean(1)).sum(1)<0
    for a in(p,n,u): a[f]=a[f][:,[0,2,1]]
    return p,n,u
def lathe(prof,seg=20,uv=(0,0,1,1),at=(0,0,0)):
    """Turned around Z. A point listed twice makes a hard edge."""
    r=np.array(prof,float);t=np.linspace(0,2*np.pi,seg+1);d=np.gradient(r,axis=0)
    for i in range(1,len(r)):
        if np.allclose(r[i],r[i-1]): d[i-1]=r[i-1]-r[max(i-2,0)];d[i]=r[min(i+1,len(r)-1)]-r[i]
    n=np.stack([d[:,1],-d[:,0]],-1);n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-12;L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(r,axis=0),axis=1))];L/=L[-1];C,S=np.cos(t),np.sin(t)
    P=np.stack([r[:,:1]*C,r[:,:1]*S,np.repeat(r[:,1:],seg+1,1)],-1)+np.array(at);N=np.stack([n[:,:1]*C,n[:,:1]*S,np.repeat(n[:,1:],seg+1,1)],-1);U=np.stack([uv[0]+(uv[2]-uv[0])*np.repeat(t[None]/(2*np.pi),len(r),0),uv[1]+(uv[3]-uv[1])*np.repeat(L[:,None],seg+1,1)],-1);return grid(P,N,U)
def sw(k): x,y=k%4,k//4;return((x+.3)/4,(y+.3)/4,(x+.7)/4,(y+.7)/4)      # one flat colour of a 4 x 4 card
def tube(pts,r,seg=10,k=0):
    pts=np.array(pts,float);d=np.gradient(pts,axis=0);d/=np.linalg.norm(d,axis=1,keepdims=True);up=np.array([0,1.,0]) if abs(d[:,1]).max()<.9 else np.array([1.,0,0]);a=np.cross(d,up);a/=np.linalg.norm(a,axis=1,keepdims=True);b=np.cross(d,a);t=np.linspace(0,2*np.pi,seg+1);u=sw(k)
    N=a[:,None]*np.cos(t)[None,:,None]+b[:,None]*np.sin(t)[None,:,None];U=np.zeros(N.shape[:2]+(2,));U[...,0]=(u[0]+u[2])/2;U[...,1]=(u[1]+u[3])/2;out=[grid(pts[:,None]+N*r,N,U)]
    for e,s in((0,-1),(-1,1)): q=np.stack([np.repeat(pts[e][None],seg+1,0),pts[e]+N[e]*r]);out.append(grid(q,np.broadcast_to(d[e]*s,q.shape).copy(),U[:2]))
    return join(*out)
def box(c,s,k=0,uv=None):
    out=[];c,s=np.array(c,float),np.array(s,float)/2;u=uv or sw(k)
    for a in range(3):
        for g in(-1,1):
            b,e=[(1,2),(0,2),(0,1)][a];w=np.array([-1,1]);A,B=np.meshgrid(w,w,indexing='ij');P=np.zeros((2,2,3));P[...,a]=g;P[...,b]=A;P[...,e]=B;N=np.zeros_like(P);N[...,a]=g;U=np.stack([np.where(A<0,u[0],u[2]),np.where(B<0,u[1],u[3])],-1);out.append(grid(P*s+c,N,U))
    return join(*out)
def join(*g): return tuple(np.concatenate([x[i] for x in g]) for i in range(3))
def turn(g,axis,deg,at=(0,0,0)):
    a=np.radians(deg);c,s=np.cos(a),np.sin(a);R={'x':[[1,0,0],[0,c,-s],[0,s,c]],'y':[[c,0,s],[0,1,0],[-s,0,c]],'z':[[c,-s,0],[s,c,0],[0,0,1]]}[axis];R=np.array(R);at=np.array(at);return (g[0]-at)@R.T+at,g[1]@R.T,g[2]
def move(g,d): return g[0]+np.array(d),g[1],g[2]
def noise(w,h,cells,wrap=True):
    a=rng.random((cells[1],cells[0]));a=np.tile(a,(1,3)) if wrap else a;i=Image.fromarray((a*255).astype('u1')).resize((w*3 if wrap else w,h),Image.BICUBIC);a=np.asarray(i)/255.;return a[:,w:2*w] if wrap else a
def picture(name,c,rough=.5,metal=0.):
    c=np.clip(np.asarray(c,float),0,1);h,w=c.shape[:2];o=np.ones((h,w,3));o[...,1]=rough;o[...,2]=metal;Image.fromarray((c*255).astype('u1')).save(OUT/('T_%s_C.png'%name));Image.fromarray((np.clip(o,0,1)*255).astype('u1')).save(OUT/('T_%s_O.png'%name))
def rgb(*c): return np.array(c)/255.
def card(name,cols):
    c=np.zeros((256,256,3));r=np.zeros((256,256));m=np.zeros((256,256))
    for k,(col,ro,me) in enumerate(cols): x,y=k%4,k//4;s=(slice(256-64*(y+1),256-64*y),slice(64*x,64*x+64));c[s]=rgb(*col);r[s]=ro;m[s]=me
    picture(name,c*(.97+.06*rng.random((256,256,1))),r,m)
def write_words(d,xy,t,size,fill,font='Arial Bold.ttf',rtl=True): d.text(xy,t[::-1] if rtl else t,font=ImageFont.truetype(F0+font,size),fill=fill,anchor='mm')
man={}
# A chickpea one metre across, so the game's scale is its size. A small beak on one side and the crease beside it.
def pea(a,b):
    t,f=np.meshgrid(np.linspace(0,np.pi,b+1),np.linspace(0,2*np.pi,a+1),indexing='ij');V=np.stack([np.sin(t)*np.cos(f),np.sin(t)*np.sin(f),np.cos(t)],-1);beak=np.exp(-((V-np.array([0,.32,.95]))**2).sum(-1)/.06);cleft=np.exp(-(V[...,0]/.24)**2)*np.clip(V[...,2]*.7+.5,0,1)*np.clip(.55-V[...,1]*1.6,0,1)
    r=.47*(1+.30*beak-.17*cleft+.03*np.sin(3*f)*np.sin(t));P=V*r[...,None]*np.array([1.04,1.,.95]);N=np.cross(np.gradient(P,axis=0),np.gradient(P,axis=1));N*=np.sign((N*V).sum(-1,keepdims=True)+1e-9);l=np.linalg.norm(N,axis=-1,keepdims=True);N=np.where(l>1e-7,N/np.maximum(l,1e-9),V);return grid(P,N,np.stack([f/(2*np.pi),1-t/np.pi],-1))
def skin(lo,hi):
    n=.55*noise(256,256,(9,7))+.30*noise(256,256,(28,22))+.15*rng.random((256,256));y=np.linspace(0,1,256)[:,None];w=np.clip((n-.25)*1.7,0,1)[...,None];c=rgb(*lo)*(1-w)+rgb(*hi)*w
    t,f=np.meshgrid((1-np.linspace(0,1,256))*np.pi,np.linspace(0,1,256)*2*np.pi,indexing='ij');X,Y,Z=np.sin(t)*np.cos(f),np.sin(t)*np.sin(f),np.cos(t);cut=np.exp(-(X/.10)**2)*np.clip(Z*.7+.5,0,1)*np.clip(.55-Y*1.6,0,1);tip=np.exp(-(X**2+(Y-.32)**2+(Z-.95)**2)/.03)
    c=c*(1-.55*np.clip(cut,0,1)[...,None])+rgb(255,236,190)*.0;return (c*(1-.5*tip[...,None])+rgb(150,96,44)*.5*tip[...,None])[::-1]
write('Item_Chickpea',*pea(18,12));picture('Item_Chickpea',skin((206,166,112),(243,222,176)),.42);man['Item_Chickpea']=dict(folder=I)
write('Item_ChickpeaGold',*pea(18,12));picture('Item_ChickpeaGold',skin((232,150,10),(255,214,70)),.22,.55);man['Item_ChickpeaGold']=dict(folder=I,scalars=dict(Glow=2600.))
def heap(spots,a,b): return join(*[move(turn(turn((p*s,n,u),'x',q[0]),'z',q[1]),(x,y,z)) for (x,y,z),s,q in spots for p,n,u in(pea(a,b),)])
sp=[]
while len(sp)<27:
    a,r=rng.random()*6.283,1.12*rng.random()**.6;s=.15*rng.uniform(.85,1.2);q=(r*np.cos(a)*1.15,r*np.sin(a),s*.44)
    if all((q[0]-o[0][0])**2+(q[1]-o[0][1])**2>.024 for o in sp): sp.append((q,s,rng.random(2)*360))
write('Item_Spill',*heap(sp,8,6));man['Item_Spill']=dict(folder=I,tex='Item_Chickpea',mi='Item_Chickpea')
pile=[];
for z,n in enumerate((4,3,2,1)):
    for i in range(n):
        for j in range(n): pile.append((((i-(n-1)/2)*.9+rng.uniform(-.06,.06),(j-(n-1)/2)*.9+rng.uniform(-.06,.06),z*.68),rng.uniform(.95,1.1),rng.random(2)*360))
write('Item_Chickpeas',*heap(pile,16,11));[(OUT/('T_Item_Chickpeas_%s.png'%k)).write_bytes((OUT/('T_Item_Chickpea_%s.png'%k)).read_bytes()) for k in 'CO']   # only for its picture in the item box
# The watermelon lies on its side and rolls around Y.
t,f=np.meshgrid(np.linspace(0,np.pi,19),np.linspace(0,2*np.pi,33),indexing='ij');V=np.stack([np.sin(t)*np.cos(f),np.cos(t),np.sin(t)*np.sin(f)],-1);k=np.array([.43,.49,.43]);N=V/k;N/=np.linalg.norm(N,axis=-1,keepdims=True)
g=grid(V*k,N,np.stack([f/(2*np.pi),1-t/np.pi],-1));stem=turn(tube([(0,0,.46),(.01,0,.51),(.04,0,.55)],.022,7),'x',-90);stem=(stem[0],stem[1],stem[2]*0+np.array([.5,.997]));write('Item_Watermelon',*join(g,stem))
x=np.linspace(0,1,1024,endpoint=False)[None];y=np.linspace(0,1,512)[:,None];wob=.020*(noise(1024,512,(26,22))-.5)*2+.010*(noise(1024,512,(70,60))-.5)*2;s=np.abs(((x+wob)*11)%1-.5)*2;band=1/(1+np.exp((s-.42+.22*(noise(1024,512,(60,40))-.5))*26));vein=(noise(1024,512,(120,60))>.62)*.18
c=rgb(150,190,84)*(1-vein[...,None])+rgb(96,150,54)*vein[...,None];c=c*(1-band[...,None])+rgb(20,62,26)*band[...,None];pole=np.exp(-(np.minimum(y,1-y)/.018)**2)[...,None];c=c*(1-pole)+rgb(150,120,60)*pole;picture('Item_Watermelon',c*(.95+.1*noise(1024,512,(200,100))[...,None]),.28);man['Item_Watermelon']=dict(folder=I)
# Schug: a jar with a red lid and a hand-made label. Around the jar is the green stuff itself.
body=lathe([(.0,.0),(.105,.0),(.105,.0),(.125,.012),(.13,.03),(.13,.225),(.12,.25),(.098,.265)],24,(0,0,1,.70));lid=lathe([(.108,.262),(.112,.268),(.112,.315),(.105,.323),(.105,.323),(0,.325)],24,(0,.75,1,.98));g=turn(move(join(body,lid),(0,0,-.162)),'z',126);g=(g[0],g[1],np.stack([1-g[2][...,0],g[2][...,1]],-1));write('Item_Schug',*g)   # read from outside, the words run the other way round
W,H=1024,1024;n=.5*noise(W,H,(40,40))+.5*noise(W,H,(110,110));c=rgb(38,84,14)*(1-n[...,None])+rgb(122,158,38)*n[...,None];im=Image.fromarray((c*255).astype('u1'));d=ImageDraw.Draw(im)
for _ in range(420): a,b=rng.integers(0,W),rng.integers(300,H);r=rng.integers(3,9);d.ellipse((a-r,b-r*.7,a+r,b+r*.7),fill=[(196,30,18),(214,196,110),(24,58,10),(168,196,70)][rng.integers(0,4)])
d.rectangle((0,0,W,264),fill=(196,22,18));[d.line((q,60,q,250),fill=(150,12,10),width=5) for q in range(0,W,24)];d.rectangle((0,262,W,300),fill=(120,150,60))
for q in(0,512):
    d.rounded_rectangle((q+60,470,q+452,820),26,fill=(250,240,214),outline=(196,22,18),width=12);write_words(d,(q+256,590),'סחוג',170,(196,22,18),'Arial Black.ttf' if 0 else 'Arial Bold.ttf');write_words(d,(q+256,735),'אש!',84,(34,84,20))
    for sx in(-1,1): d.polygon([(q+256+sx*150,705),(q+256+sx*96,735),(q+256+sx*150,765),(q+256+sx*118,735)],fill=(214,40,20))
picture('Item_Schug',np.asarray(im)/255.,.22);man['Item_Schug']=dict(folder=I)
# The parking ticket, curled at the ends, printed on both sides.
w,h=.30,.46;a=np.linspace(-1,1,9);X=np.repeat(a[:,None],2,1);Y=np.repeat(np.array([[-1.,1.]]),9,0);curl=.05*np.abs(a)**2.4*np.sign(a)+.012*np.sin(a*5);P=np.stack([X*h/2,Y*w/2,np.repeat(curl[:,None],2,1)],-1);sl=np.gradient(curl,a*h/2);N0=np.stack([-sl,0*sl,1+0*sl],-1);N0/=np.linalg.norm(N0,axis=1,keepdims=True);N=np.repeat(N0[:,None],2,1)
U=np.stack([(Y+1)/2,(X+1)/2],-1);B=np.stack([1-(Y+1)/2,(X+1)/2],-1);write('Item_Ticket',*join(grid(P+N*.0015,N,U),grid(P-N*.0015,-N,B)))
im=Image.new('RGB',(512,784),(255,250,232));d=ImageDraw.Draw(im);d.rectangle((0,0,512,150),fill=(214,24,28));write_words(d,(256,76),'דו״ח חניה',96,(255,255,255));write_words(d,(256,214),'עצרת? שילמת!',54,(30,30,40));write_words(d,(256,322),'₪ 250',118,(214,24,28),rtl=False)
for i in range(4): d.line((50,420+i*42,462-i%2*70,420+i*42),fill=(120,126,140),width=9)
xx=50
while xx<452: q=int(rng.integers(3,12));d.rectangle((xx,612,min(xx+q,462),716),fill=(20,20,24));xx+=q+int(rng.integers(4,10))
d.rectangle((6,6,505,777),outline=(214,24,28),width=12);picture('Item_Ticket',np.asarray(im)/255.,.72);man['Item_Ticket']=dict(folder=I)
# The rented scooter, long enough to sit on. The bars come back to the driver's hands.
card('Item_Scooter',[((124,226,30),.35,0),((30,32,36),.55,0),((18,18,20),.85,0),((190,196,204),.28,1),((235,40,30),.3,0),((255,250,225),.3,0),((60,64,70),.5,.4),((255,130,10),.4,0),((250,250,250),.45,0)])
def wheel(x,r):
    q=lathe([(r*.72,-.035),(r*.93,-.035),(r,-.018),(r,.018),(r*.93,.035),(r*.72,.035)],20,sw(2));q=join(q,lathe([(0,-.03),(r*.74,-.026),(r*.74,-.026),(r*.74,.026),(r*.74,.026),(0,.03)],12,sw(3)));return move(turn(q,'x',90),(x,0,r))
def flat(g,k): u=sw(k);return g[0],g[1],np.broadcast_to(np.array([(u[0]+u[2])/2,(u[1]+u[3])/2]),g[2].shape).copy()
sc=[wheel(.80,.15),wheel(-.72,.15),box((.0,0,.155),(1.12,.24,.05),1),box((.0,0,.186),(1.06,.20,.014),6),box((.0,.124,.158),(1.12,.012,.034),0),box((.0,-.124,.158),(1.12,.012,.034),0),tube([(.50,0,.16),(.62,0,.24),(.74,0,.36)],.045,10,0),tube([(.80,0,.15),(.755,0,.33),(.66,0,.43)],.034,10,1),tube([(.70,0,.39),(.50,0,.50),(.30,0,.615)],.030,10,0),
 tube([(.30,-.30,.625),(.29,0,.61),(.30,.30,.625)],.016,8,1),tube([(.30,.18,.62),(.30,.32,.626)],.024,8,2),tube([(.30,-.18,.62),(.30,-.32,.626)],.024,8,2),box((.325,0,.645),(.06,.12,.05),1),flat(lathe([(0,0),(.034,0),(.034,.02),(0,.034)],10,at=(.33,.10,.635)),3),turn(box((.80,0,.325),(.30,.10,.016),1),'y',0),box((-.72,0,.325),(.30,.11,.016),1),box((-.885,0,.29),(.02,.09,.05),4),box((-.60,0,.20),(.16,.10,.10),0),flat(turn(lathe([(0,0),(.04,0),(.032,.03),(0,.032)],12),'y',90),5)]
sc[-1]=move(sc[-1],(.70,0,.44));fl=turn(box((-.70,0,.70),(.012,.012,.80),8),'y',-7,(-.70,0,.33));pn=turn(box((-.86,0,1.03),(.30,.008,.18),7),'y',-7,(-.70,0,.33));write('Item_Scooter',*join(*sc,fl,pn));man['Item_Scooter']=dict(folder=I)
# A beach shower. The arm reaches out over the road and the water falls as a loose curtain.
card('Item_Shower',[((16,150,170),.32,.1),((240,244,240),.4,0),((200,206,212),.22,1),((150,146,138),.9,0)])
pl=[flat(lathe([(0,.10),(.24,.10),(.24,.10),(.26,0)],16),3),tube([(0,0,.08),(0,0,1.),(0,0,2.42)],.058,12,0),tube([(0,0,2.40),(.05,0,2.58),(.18,0,2.68),(.9,0,2.72),(1.50,0,2.70),(1.64,0,2.64),(1.67,0,2.52)],.042,10,0),flat(lathe([(0,2.53),(.05,2.53),(.24,2.44),(.25,2.41),(.25,2.41),(0,2.41)],18,at=(1.67,0,0)),2),tube([(0,-.10,1.12),(0,0,1.12),(0,.10,1.12)],.03,8,2)]
for z in(.5,1.1,1.7,2.2): pl.append(flat(lathe([(.061,z),(.0615,z),(.0615,z+.16),(.061,z+.16)],12),1))
m=join(*pl);wt=[];
for i in range(34):   # thin threads with air between them, each turned its own way
    a,r=i*2.39996,.21*((i+.5)/34)**.5;h=np.linspace(0,1,6);q=1.+1.5*h**1.4;x,y=1.67+r*np.cos(a)*q,r*np.sin(a)*q;z=2.41-2.38*h**1.25;b=a+rng.random()*3;wd=(.010+.012*h)[:,None]*np.array([-1.,1.]);P=np.stack([x[:,None]+np.cos(b)*wd,y[:,None]+np.sin(b)*wd,np.repeat(z[:,None],2,1)],-1);n=np.array([-np.sin(b),np.cos(b),0.]);wt.append(grid(P,np.broadcast_to(n,P.shape).copy(),np.stack([np.repeat(2.41-z[:,None],2,1),np.tile([0.,1.],(6,1))],-1)))
wt=join(*wt);sg=box((.36,0,1.98),(.56,.02,.34),uv=(0,0,1,1));sl=np.r_[np.zeros(len(m[0]),int),np.ones(len(wt[0]),int),np.full(len(sg[0]),2)]
def three(name,*g): a=join(*g);write(name,*a,slot=sl)
three('Item_Shower',m,wt,sg);im=Image.new('RGB',(512,312),(14,86,170));d=ImageDraw.Draw(im);d.rounded_rectangle((12,12,499,299),30,outline=(255,255,255),width=10);write_words(d,(256,150),'שוטפים!',118,(255,255,255));picture('Item_ShowerSign',np.asarray(im)/255.,.4)
man['Item_Shower']=dict(folder=I,mats=[dict(tex='Item_Shower'),'/Game/Race/Materials/M_Jet',dict(tex='Item_ShowerSign')])
q=json.loads((OUT/'manifest.json').read_text());q['parts'].update(man);(OUT/'manifest.json').write_text(json.dumps(q,indent=1))
