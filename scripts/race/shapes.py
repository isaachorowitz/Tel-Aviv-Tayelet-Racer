"""Small bevelled solids for modelling street furniture in Blender. Local axes are Unreal's, in metres."""
from artkit import *
import bmesh
def corners(o,uv=.5):
    m=o.data;m.calc_loop_triangles();n=len(m.loop_triangles);t=np.empty(n*3,int);m.loop_triangles.foreach_get('loops',t);v=np.empty(len(m.vertices)*3);m.vertices.foreach_get('co',v);v=v.reshape(-1,3)
    lv=np.empty(len(m.loops),int);m.loops.foreach_get('vertex_index',lv);cn=np.empty(len(m.loops)*3);m.corner_normals.foreach_get('vector',cn);P=v[lv[t]].reshape(-1,3,3);N=cn.reshape(-1,3)[t].reshape(-1,3,3)
    a=np.abs(N.mean(1)).argmax(1);U=np.empty((n,3,2))
    for k,(i,j) in enumerate(((1,2),(0,2),(0,1))): U[a==k]=P[a==k][:,:,(i,j)]*uv
    return P,N,U
def solid(bm,name,bevel=0,seg=3,angle=35):
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
    if bevel: bmesh.ops.bevel(bm,geom=[e for e in bm.edges if e.is_manifold and e.calc_face_angle(0)>np.radians(18)],offset=bevel,segments=seg,profile=.5,affect='EDGES',clamp_overlap=True)
    m=bpy.data.meshes.new(name);bm.to_mesh(m);o=bpy.data.objects.new(name,m);bpy.context.scene.collection.objects.link(o)
    for p in m.polygons: p.use_smooth=True
    bpy.context.view_layer.objects.active=o;o.select_set(True);w=o.modifiers.new('w','WEIGHTED_NORMAL');w.keep_sharp=False
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());o.data=bpy.data.meshes.new_from_object(e);o.modifiers.clear();return o
def prism(prof,x0,x1):
    bm=bmesh.new();a=[bm.verts.new((x0,y,z)) for y,z in prof];b=[bm.verts.new((x1,y,z)) for y,z in prof];n=len(prof)
    for i in range(n): bm.faces.new((a[i],a[(i+1)%n],b[(i+1)%n],b[i]))
    bm.faces.new(a[::-1]);bm.faces.new(b);return bm
def box(c,s): 
    bm=bmesh.new();bmesh.ops.create_cube(bm,size=1.);bmesh.ops.scale(bm,vec=s,verts=bm.verts);bmesh.ops.translate(bm,vec=c,verts=bm.verts);return bm
def tube(a,b,r,k=12):
    import mathutils
    a,b=mathutils.Vector(a),mathutils.Vector(b);bm=bmesh.new();bmesh.ops.create_cone(bm,cap_ends=True,segments=k,radius1=r,radius2=r,depth=(b-a).length)
    M=mathutils.Matrix.Translation((a+b)/2)@(b-a).to_track_quat('Z','Y').to_matrix().to_4x4();bmesh.ops.transform(bm,matrix=M,verts=bm.verts);return bm
def join(q): return tuple(np.concatenate(x) for x in zip(*q))
