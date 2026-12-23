"""The elevation survey north of Gordon mistakes roofs and boats for ground, so a false ridge stands between the walk and the marina.
settle() presses anything on the sea side there, and the forecourt of the Renaissance, down to the level of the walk."""
import json,pathlib,numpy as np
from scipy.spatial import cKDTree
_R=pathlib.Path(__file__).resolve().parents[1];_f=_R/'world/race/seafront.json'
_S=json.load(open(_f));_P=np.c_[_S['x'],_S['y']];_Z=np.array(_S['z']);_T=np.gradient(_P,axis=0);_T/=np.linalg.norm(_T,axis=1)[:,None];_N=np.c_[-_T[:,1],_T[:,0]];_K=cKDTree(_P);_D=np.r_[0,np.cumsum(np.linalg.norm(np.diff(_P,axis=0),axis=1))]
GROUND=('_Land','_Street','_Lines','_Edge','_Boardwalk')
def settle(x,y,z):
    q=np.stack([np.ravel(x),np.ravel(y)],-1).astype(float);z=np.asarray(z,float);v=z.ravel().copy();d,i=_K.query(q,distance_upper_bound=95.);ok=np.isfinite(d);j=np.where(ok,i,0)
    o=((q-_P[j])*_N[j]).sum(1);m=ok&(o>2.5)&(_D[j]>15)&(_D[j]<1010)&(v>_Z[j]+.05)&(v<_Z[j]+7.);t=np.clip((o-2.5)/3.,0,1);lim=_Z[j]+.05;v[m]=(v*(1-t)+lim*t)[m]
    # In front of the Renaissance the survey also draws the hotel terrace as a bank running down to the walk; the forecourt there is level.
    a=np.clip(np.minimum(_P[j][:,1]+1212,-1160-_P[j][:,1])/6.,0,1);h=ok&(o<-2.4)&(o>-19)&(a>0)&(v>_Z[j]+.05)&(v<_Z[j]+6.);k=a*np.clip((-o-2.4)/1.2,0,1)*np.clip((o+19)/4.,0,1);v[h]=(v*(1-k)+lim*k)[h]
    return v.reshape(z.shape)
