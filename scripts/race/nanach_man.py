"""The phrase round the rim of the kippah: a thin printed ribbon added to the character's own model, on his head bone and in his own texture.
Usage: nanach_man.py <folder with simcha.glb>. Out: simcha-band.glb beside it, T_Simcha_{C,N,O}.png and an entry in cast.json."""
import sys,json,struct,io,pathlib,numpy as np
from PIL import Image
R=pathlib.Path(__file__).resolve().parents[2];OUT=R/'world/race/art';IN=pathlib.Path(sys.argv[1]).resolve()
b=(IN/'simcha.glb').read_bytes();n=struct.unpack('<I',b[12:16])[0];G=json.loads(b[20:20+n]);B=bytearray(b[28+n:])
TY={5121:('u1',1),5123:('<u2',2),5125:('<u4',4),5126:('<f4',4)};WI=dict(SCALAR=1,VEC2=2,VEC3=3,VEC4=4,MAT4=16)
def read(i):
    a=G['accessors'][i];v=G['bufferViews'][a['bufferView']];t,s=TY[a['componentType']];w=WI[a['type']];o=v.get('byteOffset',0)+a.get('byteOffset',0);st=v.get('byteStride',0) or s*w
    return np.lib.stride_tricks.as_strided(np.frombuffer(bytes(B[o:o+st*(a['count']-1)+s*w]),'u1'),(a['count'],s*w),(st,1)).copy().view(t)
def put(raw,**kw):
    while len(B)%4: B.append(0)
    G['bufferViews'].append(dict(buffer=0,byteOffset=len(B),byteLength=len(raw),**kw));B.extend(raw);return len(G['bufferViews'])-1
def store(i,x):
    a=G['accessors'][i];t=TY[a['componentType']][0];x=x.astype(t);a['bufferView']=put(x.tobytes());a.pop('byteOffset',None);a['count']=len(x)
    if 'min' in a: a['min']=x.min(0).tolist();a['max']=x.max(0).tolist()
pr=next(p for m in G['meshes'] for p in m['primitives']);A=pr['attributes'];P,N,U,J,W=(read(A[k]) for k in('POSITION','NORMAL','TEXCOORD_0','JOINTS_0','WEIGHTS_0'));I=read(pr['indices']).ravel()
sk=G['skins'][0];head=[G['nodes'][j].get('name') for j in sk['joints']].index('head')
mat=G['materials'][pr['material']];img=lambda t:G['textures'][t['index']]['source'];src=dict(C=img(mat['pbrMetallicRoughness']['baseColorTexture']),O=img(mat['pbrMetallicRoughness']['metallicRoughnessTexture']),N=img(mat['normalTexture']))
def picture(i): v=G['bufferViews'][G['images'][i]['bufferView']];o=v.get('byteOffset',0);return Image.open(io.BytesIO(bytes(B[o:o+v['byteLength']]))).convert('RGB')
# The rim leans back and a little to one side, so the ribbon follows the white cloth itself: its lower edge and its reach, smoothed all the way round.
T=I.reshape(-1,3);T=T[P[T][...,1].min(1)>1.44];rng=np.random.default_rng(1);k=rng.dirichlet((1,1,1),(len(T),12));X=np.einsum('tsk,tkc->tsc',k,P[T]).reshape(-1,3);V=np.einsum('tsk,tkc->tsc',k,U[T]).reshape(-1,2)
px=np.asarray(picture(src['C'])).astype(int);t_=px[(V[:,1].clip(0,.9999)*px.shape[0]).astype(int),(V[:,0].clip(0,.9999)*px.shape[1]).astype(int)];white=(t_.min(1)>150)&(np.ptp(t_,axis=1)<45);X=X[white]
top=X[X[:,1]>1.62];cx,cz=(top[:,0].min()+top[:,0].max())/2,(top[:,2].min()+top[:,2].max())/2;a=np.arctan2(X[:,0]-cx,X[:,2]-cz);r=np.hypot(X[:,0]-cx,X[:,2]-cz);S=97;t=np.linspace(-np.pi,np.pi,S)
near=lambda v:np.cos(a-v)>np.cos(.09)
def smooth(y,n):
    D=np.stack([np.ones(S)]+[f(m*t) for m in range(1,n+1) for f in(np.cos,np.sin)],1);w=np.ones(S)
    for _ in range(12): q=np.linalg.lstsq(D*w[:,None],y*w,rcond=None)[0];w=1/(1+(np.abs(y-D@q)/.004)**2)
    return D@q
out_=[near(v)&(r>.105) for v in t];low=smooth(np.array([np.percentile(X[k,1],4) for k in out_]),2);VP=[];VN=[];VU=[]
for k,f in enumerate((.010,.026,.042,.058)):
    rr=np.array([np.percentile(r[near(v)&(abs(X[:,1]-low[i]-f)<.008)&(r>.105)],97) for i,v in enumerate(t)]);q=smooth(rr,5);q+=np.clip(np.percentile(rr-q,92),0,.006)+.002
    o=np.c_[np.sin(t),0*t,np.cos(t)];VP.append(np.c_[cx+np.sin(t)*q,low+f,cz+np.cos(t)*q]);VN.append(o);VU.append(np.c_[.5+t/(2*np.pi),np.full(S,1-.125*(k+.02)/3.04)]);print('row',k,'reach mm',(q.min()*1e3).round(1),(q.max()*1e3).round(1),'worst poke mm',((rr-q).max()*1e3).round(1))
print('low edge',low.min(),low.max(),'centre',cx,cz)
b0=len(P);F=[]
for k in range(3):
    for s in range(S-1): p,q_,r_,w=b0+k*S+s,b0+k*S+s+1,b0+(k+1)*S+s+1,b0+(k+1)*S+s;F+=[p,q_,r_,p,r_,w]
VP,VN,VU=map(np.concatenate,(VP,VN,VU));F=np.array(F).reshape(-1,3);g=np.cross(VP[F[:,1]-b0]-VP[F[:,0]-b0],VP[F[:,2]-b0]-VP[F[:,0]-b0]);bad=(g*VN[F[:,0]-b0]).sum(1)<0;F[bad]=F[bad][:,[0,2,1]]
U=U.copy();U[:,1]=np.clip(U[:,1],0,1)*.875;m=len(VP);j=np.zeros((m,4));j[:,0]=head;w=np.zeros((m,4));w[:,0]=1
for k,v in(('POSITION',np.r_[P,VP]),('NORMAL',np.r_[N,VN]),('TEXCOORD_0',np.r_[U,VU]),('JOINTS_0',np.r_[J,j]),('WEIGHTS_0',np.r_[W,w])): store(A[k],v)
store(pr['indices'],np.r_[I,F.ravel()][:,None])
band=Image.open(OUT/'T_NaNachBand.png').convert('RGB')
for k,i in src.items():
    im=picture(i).resize((2048,1792),Image.LANCZOS)
    s=Image.new('RGB',(2048,2048),dict(C=(255,255,255),N=(128,128,255),O=(255,200,0))[k]);s.paste(im,(0,0))
    if k=='C': s.paste(band,(0,1792))
    f=io.BytesIO();s.save(f,'JPEG',quality=93);G['images'][i].update(bufferView=put(f.getvalue()),mimeType='image/jpeg')
    if k=='N': y=np.asarray(s).copy();y[...,1]=255-y[...,1];s=Image.fromarray(y)
    if k=='O': y=np.asarray(s).copy();y[...,0]=255;s=Image.fromarray(y)
    s.save(OUT/('T_Simcha_%s.png'%k))
while len(B)%4: B.append(0)
G['buffers'][0]['byteLength']=len(B);js=json.dumps(G,separators=(',',':')).encode();js+=b' '*(-len(js)%4);o=IN/'simcha-band.glb'
o.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(js)+len(B))+struct.pack('<I4s',len(js),b'JSON')+js+struct.pack('<I4s',len(B),b'BIN\0')+bytes(B))
p=OUT/'cast.json';C=json.loads(p.read_text());C['Simcha']=str(o);p.write_text(json.dumps(C,indent=1));print('MAN',len(P)+m,'verts')
