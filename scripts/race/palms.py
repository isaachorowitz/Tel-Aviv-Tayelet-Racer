"""The broad palms of the Tel Aviv seafront: a shorter, thicker trunk under a wide, shaggy crown, reshaped from the five tall ones.
Photographs of Gordon, Frishman and the Opera square show more of these than of the slender kind."""
import numpy as np,json,struct,pathlib
R=pathlib.Path(__file__).resolve().parents[2];S=R/'world/frishman';O=R/'world/race/world'
F=np.dtype([('p','<f4',(3,3)),('uv','<f4',(3,2)),('c','u1',(3,4)),('s','<i4')])
SHORT,THICK,WIDE,TALL=.60,1.30,1.62,1.32
def load(n):
    b=(S/(n+'.tlv')).read_bytes();k=struct.unpack('<i',b[4:8])[0];return np.frombuffer(b[8:8+k*76],F).copy(),np.frombuffer(b[8+k*76:],'<f4').reshape(k,3,3).copy()
def save(n,a,m):
    m/=np.maximum(np.linalg.norm(m,axis=2),1e-6)[...,None];(O/(n+'.tlv')).write_bytes(b'TLV2'+struct.pack('<i',len(a))+a.tobytes()+m.astype('<f4').tobytes())
rows=[]
for k in range(5):
    t,tn=load('F_Trunk%d'%k);p=t['p'].reshape(-1,3);top=p[:,2].max();h=np.linspace(-22,top,14)
    ax=np.array([p[np.abs(p[:,2]-z)<(top+22)/16].mean(0)[:2] if (np.abs(p[:,2]-z)<(top+22)/16).any() else [np.nan]*2 for z in h])
    for i in(0,1):
        g=np.isfinite(ax[:,i]);ax[:,i]=np.interp(h,h[g],ax[g,i])
    q=t['p'];c=np.stack([np.interp(q[...,2],h,ax[:,i]) for i in(0,1)],-1);q[...,:2]=c+(q[...,:2]-c)*THICK;q[...,2]=np.where(q[...,2]>0,q[...,2]*SHORT,q[...,2]);t['p']=q;tn[...,2]*=SHORT/THICK;save('F_TrunkB%d'%k,t,tn)
    a,n=load('F_Palm%d'%k);q=a['p'];e=ax[-1];q[...,:2]=e+(q[...,:2]-e)*WIDE;d=q[...,2]-top;hang=min(.75,.40*top*SHORT/-d.min());q[...,2]=top*SHORT+np.where(d>0,d*TALL,d*hang);a['p']=q;n[...,2]*=WIDE/TALL;save('F_PalmB%d'%k,a,n)
    rows+=[dict(name='F_TrunkB%d'%k,like='F_Trunk%d'%k),dict(name='F_PalmB%d'%k,like='F_Palm%d'%k)];z=a['p'].reshape(-1,3);print(k,z.min(0).round(),z.max(0).round())
T=json.load(open(R/'world/race/track.json'));T['variants']=rows;json.dump(T,open(R/'world/race/track.json','w'))
