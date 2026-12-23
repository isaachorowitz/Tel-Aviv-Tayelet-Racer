"""Top-down raster of every mesh in the racing corridor at 0.25 m.
Outputs: ground (highest upward face), low (lowest upward face above -1.5 m), material id and paint, props excluded."""
import json,numpy as np,sys
from pathlib import Path
from numba import njit
R=Path(__file__).resolve().parents[1]
X0,X1,Z0,Z1=-1320.,220.,-1640.,1880.; S=.25
W=int((X1-X0)/S);H=int((Z1-Z0)/S)
FACE=np.dtype([('p','<f4',(3,3)),('uv','<f4',(3,2)),('c','u1',(3,4)),('s','<i4')])
MATS=[]
def tris(path):
    b=Path(path).read_bytes(); n=int.from_bytes(b[4:8],'little'); return np.frombuffer(b,FACE,n,8)
@njit(cache=True)
def burn(P,M,C,top,low,mat,col,up_only):
    H,W=top.shape
    for t in range(P.shape[0]):
        ax,ay,az=P[t,0];bx,by,bz=P[t,1];cx,cy,cz=P[t,2]
        nz=(bx-ax)*(cy-ay)-(by-ay)*(cx-ax)
        if abs(nz)<1e-7: continue
        ux=(by-ay)*(cz-az)-(bz-az)*(cy-ay);uy=(bz-az)*(cx-ax)-(bx-ax)*(cz-az)
        l=(ux*ux+uy*uy+nz*nz)**.5
        if up_only and abs(nz)/l<.55: continue
        x0=max(0,int(np.floor(min(ax,bx,cx))));x1=min(W-1,int(np.ceil(max(ax,bx,cx))))
        y0=max(0,int(np.floor(min(ay,by,cy))));y1=min(H-1,int(np.ceil(max(ay,by,cy))))
        for j in range(y0,y1+1):
            for i in range(x0,x1+1):
                px=i+.5;py=j+.5
                w0=((bx-px)*(cy-py)-(by-py)*(cx-px))/nz
                w1=((cx-px)*(ay-py)-(cy-py)*(ax-px))/nz
                w2=1-w0-w1
                if w0<-1e-6 or w1<-1e-6 or w2<-1e-6: continue
                z=w0*az+w1*bz+w2*cz
                if z>top[j,i]:
                    top[j,i]=z;mat[j,i]=M[t]
                    col[j,i,0]=C[t,0];col[j,i,1]=C[t,1];col[j,i,2]=C[t,2]
                if z<low[j,i]: low[j,i]=z
def prep(a,origin,yaw=0,scale=(1,1,1)):
    p=a['p'].astype('f8')*.01
    if yaw or scale!=(1,1,1):
        p=p*np.array(scale); c,s=np.cos(np.radians(yaw)),np.sin(np.radians(yaw))
        x=p[...,0]*c-p[...,1]*s;y=p[...,0]*s+p[...,1]*c;p=np.stack([x,y,p[...,2]],-1)
    p=p+np.array(origin); p[...,0]=(p[...,0]-X0)/S;p[...,1]=(p[...,1]-Z0)/S
    return p
def new(): return np.full((H,W),-99.,'f4'),np.full((H,W),99.,'f4'),np.zeros((H,W),'u1'),np.zeros((H,W,3),'u1')
def mid(names):
    out=[]
    for n in names:
        if n not in MATS: MATS.append(n)
        out.append(MATS.index(n)+1)
    return np.array(out)
def world(frishman=True):
    s=json.load(open(R/'world/unreal/scene.json'))
    d=json.load(open(R/'world/frishman/district.json'))['blocks'] if frishman else {}
    for t in s['blocks']:
        a,b=map(int,t['key'].split('_'))
        if not(-7<=a<=1 and -9<=b<=9): continue
        yield d.get(t['key'],t)
    if frishman:
        art=json.load(open(R/'world/frishman/art.json'))
        yield dict(key='art',meshes=[p for p in art['parts'] if not p.get('prop')],instances=art['instances'])
def folder(n): return R/('world/frishman' if n.startswith('F_') or '_F_' in n else 'world/unreal')
if __name__=='__main__':
    top,low,mat,col=new(); 
    for t in world():
        for m in t['meshes']:
            n=m['name']
            if n.endswith(('_Horizon','_Sea')) or n.startswith('F_Surf'): continue
            tag=n.rsplit('_',1)[1]
            if tag in('Front','Trim','Signs'): continue
            a=tris(folder(n)/(n+'.tlv'));p=prep(a,m['origin'])
            burn(p,mid(m['materials'])[a['s']].astype('u1'),a['c'].mean(1).astype('u1'),top,low,mat,col,True)
    np.savez_compressed(R/'world/raster.npz',top=top,low=low,mat=mat,col=col,mats=np.array(MATS))
    print(MATS)
    print({MATS[i-1]:int(c) for i,c in zip(*np.unique(mat,return_counts=True)) if i})
