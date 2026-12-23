"""Along each racing line: clear width either side, surface, step heights. Prints the trouble spots."""
import numpy as np
from raster import X0,Z0,S,R
d=np.load(R/'world/raster.npz',allow_pickle=True);L=np.load(R/'world/lines.npz')
top,low,mat,mats=d['top'],d['low'],d['mat'],[str(m) for m in d['mats']]
print(top.shape,len(mats))
def at(a,p): 
    i=np.clip(((p[...,1]-Z0)/S).astype(int),0,a.shape[0]-1);j=np.clip(((p[...,0]-X0)/S).astype(int),0,a.shape[1]-1);return a[i,j]
for n in('walk','road'):
    p=L[n];t=np.gradient(p,axis=0);t/=np.linalg.norm(t,axis=1)[:,None];nrm=np.c_[-t[:,1],t[:,0]]
    h=at(low,p);W=[]
    for side in(1,-1):
        o=np.arange(0,16,.25);q=p[:,None]+nrm[:,None]*o[None,:,None]*side;g=at(low,q)
        bad=(np.abs(np.diff(g,axis=1))>.12)|np.isnan(g[:,1:]);W.append(np.where(bad.any(1),bad.argmax(1)*.25,16))
    tot=W[0]+W[1]
    print(n,'height',np.nanmin(h),np.nanmax(h),'nan',np.isnan(h).sum(),'steps along',[(int(i),round(float(h[i+1]-h[i]),2)) for i in np.where(np.abs(np.diff(h))>.12)[0]][:40])
    print(' width per 100m left/right',[(int(i),round(float(np.median(W[0][i:i+100])),1),round(float(np.median(W[1][i:i+100])),1),round(float(tot[i:i+100].min()),1)) for i in range(0,len(p),100)])
    m=at(mat,p);u,c=np.unique(m,return_counts=True);print(' surfaces',sorted([(int(b),mats[a] if a>=0 else '-') for a,b in zip(u,c)],reverse=True)[:12])
