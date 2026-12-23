"""Parked cars. Joins each original city car (body, doors, glass, four wheels) into one still mesh with its paint baked in.
In: world/race/source/fleet/ (copied from the city project). Out: world/race/art/C_*.tlv and manifest parts."""
import json,pathlib,struct,numpy as np
R=pathlib.Path(__file__).resolve().parents[2];A=R/'world/race/art';F=R/'world/race/source/fleet';FACE=np.dtype([('p','<f4',(3,3)),('uv','<f4',(3,2)),('c','u1',(3,4)),('s','<i4')])
CARS={c['id']:c for c in json.load(open(F/'fleet.json'))}
SLOT=dict(Trim=0,Coach=1,Lamp=2,Plate=3,Crystal=4)
def paint(n,c,r,m): return dict(mi=n,master='M_Building',vectors=dict(Tint=c),scalars=dict(RoughScale=r,Metal=m))
MATS=[paint('CarTrim',(1,1,1),.55,.05),paint('CarPaint',(1,1,1),.24,.28),paint('CarLamp',(.75,.75,.75),.12,.1),paint('CarPlate',(.80,.52,.03),.4,0),paint('CarGlass',(.018,.022,.026),.05,.0)]
def read(n):
    b=(F/(n+'.tlv')).read_bytes();k=int.from_bytes(b[4:8],'little');f=np.frombuffer(b,FACE,k,8).copy();return f,(np.frombuffer(b,'<f4',k*9,8+k*76).reshape(k,3,3).copy() if b[:4]==b'TLV2' else None)
def smooth(p,limit=38.):
    """Shared corners average their faces unless the crease is sharp, so paint reflects as one surface."""
    g=np.cross(p[:,2]-p[:,0],p[:,1]-p[:,0]).astype(float);a=np.linalg.norm(g,axis=1);u=g/np.maximum(a,1e-9)[:,None];key=np.round(p.reshape(-1,3)/.05).astype(np.int64);_,i=np.unique(key,axis=0,return_inverse=True);i=i.ravel();o=np.argsort(i,kind='stable');s=np.r_[0,np.flatnonzero(np.diff(i[o]))+1,len(o)];n=np.zeros((len(o),3));f=o//3;c=np.cos(np.radians(limit))
    for x,y in zip(s,s[1:]):
        q=f[x:y];n[o[x:y]]=((u[q]@u[q].T)>c).astype(float)@g[q]
    l=np.linalg.norm(n,axis=1);b=l<1e-9;n[b]=np.repeat(u,3,0)[b];return (n/np.maximum(np.linalg.norm(n,axis=1),1e-9)[:,None]).reshape(-1,3,3)
# White, silver and grey rule Israeli streets, with the odd colour.
PLAN=[('yafa',(.78,.78,.76)),('kis',(.76,.76,.75)),('hadar',(.74,.75,.76)),('tamar',(.36,.37,.38)),('sharon',(.78,.78,.77)),('barak',(.10,.105,.11)),('nevo',(.42,.43,.44)),('nimi',(.45,.035,.03)),('kineret',(.035,.09,.20)),('galil',(.70,.71,.71)),('lilo',(.60,.42,.10)),('taxi',(.80,.80,.79)),('rimon',(.16,.17,.18))]
M=json.loads((A/'manifest.json').read_text())
for k,(i,tone) in enumerate(PLAN):
    c=CARS[i];G=[];N=[]
    def add(part,off=(0,0,0),turn=False):
        f,n=read(part['name']);o=np.array(part['origin'])+np.array(off)
        if turn: f['p'][:,:,:2]*=-1;n=n*np.array([-1,-1,1]) if n is not None else None
        f['p']+=o*100;f['s']=[SLOT[part['materials'][s]] for s in f['s']];p=f['s']==1;f['c'][p,:,:3]=np.clip(f['c'][p,:,:3]*np.array(tone),0,255)
        if n is None: n=smooth(f['p'])
        G.append(f);N.append(n)
    for q,part in c['parts'].items():
        if q!='Wheel': add(part)
    for x in c['axles']:
        for sd in(-1,1): add(c['parts']['Wheel'],(x,sd*c['track'],c['radius']),sd<0)
    f=np.concatenate(G);n=np.concatenate(N);n/=np.maximum(np.linalg.norm(n,axis=2),1e-9)[:,:,None];o=np.argsort(f['s'],kind='stable');f=f[o];n=n[o];used=sorted(set(f['s'].tolist()));f['s']=[used.index(s) for s in f['s']]
    (A/('C_%s.tlv'%i)).write_bytes(b'TLV2'+struct.pack('<i',len(f))+f.tobytes()+n.astype('<f4').tobytes());M['parts']['C_'+i]=dict(folder='/Game/Race/Street',mats=[MATS[s] for s in used])
    z=f['p'][:,:,2];print(i,len(f),'z',z.min().round(1),z.max().round(1),'x',f['p'][:,:,0].min().round(0),f['p'][:,:,0].max().round(0))
(A/'manifest.json').write_text(json.dumps(M,indent=1));json.dump({i:CARS[i]['length'] for i,_ in PLAN},open(R/'world/race/cars.json','w'))
