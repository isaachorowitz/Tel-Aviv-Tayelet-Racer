"""blender -b -P crowd_art.py : spectators. Each generated person is posed with their own skeleton and saved as a still mesh;
the material adds the bounce and sway, so hundreds of them cost almost nothing."""
import sys,pathlib,json;sys.path.insert(0,str(pathlib.Path(__file__).parent))
from artkit import *
from mathutils import Vector,Matrix,Quaternion
V=Vector
CAST=json.loads((OUT/'cast.json').read_text());WHO=['Linen','Swimmer','Jogger','Tourist','Retiree']
# Directions per pose: (upper arm, forearm, hand) for left then right, in the character's own space: x to their left, y back, z up. Plus torso lean and head turn.
S=lambda a:tuple((-x,y,z) for x,y,z in a)
UP=((.35,-.10,.93),(.10,-.15,.98),(.05,-.2,.97));WIDE=((.72,-.05,.68),(.30,-.10,.95),(.2,-.2,.95));DOWN=((.24,.05,-.97),(.16,-.20,-.96),(.10,-.25,-.96));CLAP=((.28,-.50,-.82),(-.38,-.90,.20),(-.30,-.90,.32));PHONE=((.30,-.72,-.40),(-.22,-.68,.70),(-.2,-.5,.84));HIP=((.62,.22,-.75),(-.62,-.32,-.70),(-.8,-.3,-.5));FIST=((.45,-.35,.80),(-.05,-.10,.99),(0,-.2,.98))
POSES={'Cheer':(UP,S(WIDE),-6,0),'Clap':(CLAP,S(CLAP),4,8),'Film':(PHONE,S(PHONE),3,-6),'Fist':(HIP,S(FIST),-4,10)}
def posed(arm,mesh,left,right,lean,turn):
    pb=arm.pose.bones
    for b in pb: b.matrix_basis=Matrix()
    bpy.context.view_layer.update();A=arm.matrix_world.to_3x3().normalized();Ai=A.inverted()
    def rot(name,q):
        b=pb[name];m=b.matrix.copy();h=m.to_translation();M3=(q@m.to_quaternion()).to_matrix().to_4x4();M3.translation=h;s=m.to_scale();b.matrix=M3@Matrix.Diagonal((*s,1));bpy.context.view_layer.update()
    axis=lambda v:(Ai@V(v)).normalized()
    rot('spine_01',Quaternion(axis((1,0,0)),np.radians(lean)));rot('neck_01',Quaternion(axis((0,0,1)),np.radians(turn)))
    for sd,dirs in(('_l',left),('_r',right)):
        for a,b,d in(('upperarm','lowerarm',dirs[0]),('lowerarm','hand',dirs[1]),('hand','middle_01',dirs[2])):
            p=pb[b+sd].head-pb[a+sd].head;rot(a+sd,p.normalized().rotation_difference(axis(d)))
    e=mesh.evaluated_get(bpy.context.evaluated_depsgraph_get());m=e.to_mesh();m.calc_loop_triangles();n=len(m.loop_triangles);t=np.empty(n*3,int);m.loop_triangles.foreach_get('loops',t);v=np.empty(len(m.vertices)*3);m.vertices.foreach_get('co',v);M=np.array(mesh.matrix_world);v=v.reshape(-1,3)@M[:3,:3].T+M[:3,3]
    lv=np.empty(len(m.loops),int);m.loops.foreach_get('vertex_index',lv);cn=np.empty(len(m.loops)*3);m.corner_normals.foreach_get('vector',cn);cn=cn.reshape(-1,3)@M[:3,:3].T;cn/=np.linalg.norm(cn,axis=1,keepdims=True);uv=np.zeros(len(m.loops)*2);m.uv_layers[0].data.foreach_get('uv',uv)
    r=v[lv[t]].reshape(-1,3,3),cn[t].reshape(-1,3,3),uv.reshape(-1,2)[t].reshape(-1,3,2);e.to_mesh_clear();return r
man=json.loads((OUT/'manifest.json').read_text());H=dict(Linen=1.70,Swimmer=1.80,Jogger=1.68,Tourist=1.78,Retiree=1.72)
only=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else WHO
for w in only:
    bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=CAST[w]);arm=next(o for o in bpy.data.objects if o.type=='ARMATURE');mesh=max((o for o in bpy.data.objects if o.type=='MESH'),key=lambda o:len(o.data.polygons))
    if arm.animation_data: arm.animation_data_clear()
    if not (OUT/('T_%s_C.png'%w)).exists() : textures(w,2048)
    for k,(l,r,lean,turn) in POSES.items():
        P,N,U=posed(arm,mesh,l,r,lean,turn)
        if k=='Cheer': z=P.reshape(-1,3)
        P,N=place(P,N,0,1.);b=P.reshape(-1,3);foot=b[:,2].min();low=b[b[:,2]<foot+.12];c=np.array([low[:,0].mean(),low[:,1].mean(),foot]);n='Fan_%s_%s'%(w,k);write(n,(P-c)*H[w]/1.7,N,U)
for w in WHO:
    for k in POSES: man['parts']['Fan_%s_%s'%(w,k)]=dict(folder='/Game/Race/Dress',tex=w,mi='Fan_'+w,master='M_Crowd',scalars=dict(Hop=.16 if k in('Cheer','Fist') else .02,Sway=.05))
(OUT/'manifest.json').write_text(json.dumps(man,indent=1))
