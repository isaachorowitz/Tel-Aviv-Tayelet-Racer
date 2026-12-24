"""Flat pictures for Uman: walls, floors, cloth and the cut-out trees. In: the originals folder given as the argument. Out: world/race/uman/T_*.png."""
import sys,pathlib,numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter,binary_erosion,distance_transform_edt
A=pathlib.Path(sys.argv[1]);OUT=pathlib.Path(__file__).resolve().parents[2]/'world/race/uman'
def wrap(a,k=.10):
    """Blend each edge into its opposite so the picture repeats without a seam."""
    for ax in(0,1):
        a=np.moveaxis(a,ax,0);n=len(a);m=int(n*k);t=np.linspace(0,1,m)[:,None,None];b=a[:n-m].copy();b[:m]=a[n-m:]*(1-t)+a[:m]*t;a=np.moveaxis(b,0,ax)
    return a
def flat(a,s=90):
    """Take out broad light and dark patches, which would show as a pattern."""
    l=np.stack([gaussian_filter(a[...,i],s,mode='wrap') for i in range(3)],-1);return a*(a.mean((0,1))/np.maximum(l,8))
def put(n,a,size): Image.fromarray(np.clip(a,0,255).astype('u1')).resize(size,Image.LANCZOS).save(OUT/('T_%s.png'%n))
img=lambda n:np.asarray(Image.open(A/(n+'.png')).convert('RGB')).astype('f4')
put('Five',img('facade-five-storey')*1.12,(1024,1024));put('Nine',img('facade-nine-storey')*1.12,(1024,1024))
for n,f in dict(Setts='granite-setts',Rock='granite-cliff',Stone='bridge-stone',Planks='bridge-planks').items():
    if (A/(f+'.png')).exists(): put(n,flat(wrap(img(f))),(1024,1024))
y,x=np.mgrid[0:256,0:256]/256.;weave=1+.05*np.sin(x*256*1.6)*np.sin(y*256*1.6)
for n,a,b in(('Red',(178,34,36),(238,228,206)),('Blue',(34,72,138),(236,232,220)),('Green',(30,104,70),(236,230,208)),('White',(236,230,214),(206,184,140))):
    s=((x*4)%1<.5)[...,None];put('Cloth'+n,np.where(s,a,b)*weave[...,None],(256,256))
# Trees: the magenta goes, and its cast on the leaf edges with it.
t=img('trees-poplar-chestnut');r,g,b=np.moveaxis(t,-1,0);key=np.clip((np.minimum(r,b)-g)/110,0,1);al=1-np.clip((key-.18)/.5,0,1);t[...,0]=np.minimum(r,g*1.18+8);t[...,2]=np.minimum(b,g*.92+6);i=distance_transform_edt(al<.6,return_distances=False,return_indices=True);t=t[tuple(i)]
W=t.shape[1]
for n,x0,x1 in(('Poplar',0,int(W*.365)),('Chestnut',int(W*.365),W)):
    m=al[:,x0:x1]>.5;ys=np.where(m.sum(1)>3)[0];xs=np.where(m.sum(0)>3)[0];box=(slice(ys[0],ys[-1]+1),slice(x0+xs[0],x0+xs[-1]+1));c=np.dstack([t[box],al[box]*255]);print(n,'width over height %.3f'%(c.shape[1]/c.shape[0]));Image.fromarray(np.clip(c,0,255).astype('u1')).resize((512,1024) if n=='Poplar' else (1024,1024),Image.LANCZOS).save(OUT/('T_%s.png'%n))
# The far crowd: four rows of eight metres each, over their own edge colour.
if (OUT/'art/crowd0.png').exists():
    o=np.zeros((1024,1024,4),'f4')
    for i in range(4):
        a=np.asarray(Image.open(OUT/('art/crowd%d.png'%i)).convert('RGBA').resize((1024,256),Image.LANCZOS)).astype('f4');j=distance_transform_edt(a[...,3]<200,return_distances=False,return_indices=True);a[...,:3]=a[...,:3][tuple(j)];o[i*256:i*256+256]=a
    Image.fromarray(np.clip(o,0,255).astype('u1')).save(OUT/'T_Crowd.png')
