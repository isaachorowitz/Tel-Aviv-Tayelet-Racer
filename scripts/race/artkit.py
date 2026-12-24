"""Shared Blender helpers: generated model in, engine-ready triangles and textures out.
Model space here is Unreal's in metres (X forward, Y right, Z up) once `place` has run."""
import struct,json,pathlib,numpy as np
try: import bpy
except ImportError: bpy=None   # plain Python can still write meshes
ROOT=pathlib.Path(__file__).resolve().parents[2];OUT=ROOT/'world/race/art'
FACE=np.dtype([('p','<f4',(3,3)),('uv','<f4',(3,2)),('c','u1',(3,4)),('slot','<i4')])
def load(path):
    """Corner arrays: positions, normals, uv, all in Blender metres."""
    bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(path))
    obs=[o for o in bpy.data.objects if o.type=='MESH' and len(o.data.polygons)>60];P=[];N=[];U=[]
    for o in obs:
        m=o.data;m.calc_loop_triangles();n=len(m.loop_triangles);t=np.empty(n*3,int);m.loop_triangles.foreach_get('loops',t)
        v=np.empty(len(m.vertices)*3);m.vertices.foreach_get('co',v);v=v.reshape(-1,3);M=np.array(o.matrix_world);v=v@M[:3,:3].T+M[:3,3]
        lv=np.empty(len(m.loops),int);m.loops.foreach_get('vertex_index',lv);cn=np.empty(len(m.loops)*3);m.corner_normals.foreach_get('vector',cn);cn=cn.reshape(-1,3)@M[:3,:3].T
        uv=np.zeros(len(m.loops)*2)
        if m.uv_layers: m.uv_layers[0].data.foreach_get('uv',uv)
        P.append(v[lv[t]].reshape(-1,3,3));N.append(cn[t].reshape(-1,3,3));U.append(uv.reshape(-1,2)[t].reshape(-1,3,2))
    n=np.concatenate(N);n/=np.maximum(np.linalg.norm(n,axis=-1,keepdims=True),1e-9)
    return np.concatenate(P),n,np.concatenate(U)
def place(P,N,yaw=0,scale=1.,origin=None,facing='-Y'):
    """Blender to Unreal. The side that faces -Y in Blender (a generated model's front) becomes +X."""
    P=P.copy()*scale;a=np.radians(yaw);f=lambda v:np.stack([-v[...,1],-v[...,0],v[...,2]],-1)
    P,N=f(P),f(N);R=np.array([[np.cos(a),-np.sin(a),0],[np.sin(a),np.cos(a),0],[0,0,1]]);P,N=P@R.T,N@R.T
    if origin=='foot': b=P.reshape(-1,3);P-=np.array([(b[:,0].min()+b[:,0].max())/2,(b[:,1].min()+b[:,1].max())/2,b[:,2].min()])
    elif origin=='centre': b=P.reshape(-1,3);P-=(b.min(0)+b.max(0))/2
    return P,N
def write(name,P,N,U,slot=0,paint=None):
    """TLV2. The axis swap above mirrors nothing (two flips), and Unreal's V runs down."""
    n=len(P);F=np.zeros(n,FACE);g=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]);flip=(g*N.mean(1)).sum(1)<0
    P,N,U=P.copy(),N.copy(),U.copy()
    if flip.mean()>.5:
        P,N,U=P[:,[0,2,1]],N[:,[0,2,1]],U[:,[0,2,1]]
    F['p']=P*100;F['uv']=np.stack([U[...,0],1-U[...,1]],-1);F['c']=255 if paint is None else paint;F['slot']=slot
    OUT.mkdir(exist_ok=True,parents=True);(OUT/(name+'.tlv')).write_bytes(b'TLV2'+struct.pack('<i',n)+F.tobytes()+N.astype('<f4').tobytes())
    b=P.reshape(-1,3);print('WROTE',name,n,'tris',b.min(0).round(3),b.max(0).round(3));return n
def image(kind):
    for i in bpy.data.images:
        k=i.name.lower()
        if kind=='base' and ('diffuse' in k or 'basecolor' in k or 'base_color' in k) or kind=='normal' and 'normal' in k or kind=='orm' and 'normal' not in k and ('orm' in k or 'rough' in k or 'metallic' in k): return i
    # Fall back to the material graph when the images carry no useful names.
    for m in bpy.data.materials:
        if not m.use_nodes: continue
        b=next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
        if not b: continue
        s={'base':'Base Color','normal':'Normal','orm':'Roughness'}[kind]
        stack=[l.from_node for l in b.inputs[s].links]
        while stack:
            n=stack.pop()
            if n.type=='TEX_IMAGE': return n.image
            stack+=[l.from_node for i in n.inputs for l in i.links]
def pixels(i):
    w,h=i.size;a=np.empty(w*h*4,'f4');i.pixels.foreach_get(a);return a.reshape(h,w,4)
def save(name,a,size=None):
    """8 bit PNG, row 0 at the bottom as Blender keeps it."""
    h,w=a.shape[:2];i=bpy.data.images.new(name,w,h,alpha=a.shape[2]==4 and False);i.colorspace_settings.name='Non-Color'
    b=np.ones((h,w,4),'f4');b[...,:a.shape[2]]=a;i.pixels.foreach_set(b.ravel())
    if size and size<w: i.scale(size,size)
    i.filepath_raw=str(OUT/(name+'.png'));i.file_format='PNG';i.save();bpy.data.images.remove(i)
def textures(name,size=2048,base=None):
    a=pixels(image('base')) if base is None else base;save('T_'+name+'_C',a[...,:3],size)
    n=image('normal')
    if n: p=pixels(n)[...,:3].copy();p[...,1]=1-p[...,1];save('T_'+name+'_N',p,size)     # OpenGL to DirectX green
    o=image('orm')
    if o:
        p=pixels(o)[...,:3].copy()
        if 'orm' not in o.name.lower(): p[...,0]=1.
        save('T_'+name+'_O',p,size)
