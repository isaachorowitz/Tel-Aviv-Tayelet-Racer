import bpy,sys,numpy as np
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[-1])
o=[o for o in bpy.data.objects if o.type=='MESH' and len(o.data.polygons)>1000][0]
n=len(o.data.vertices);v=np.empty(n*3);o.data.vertices.foreach_get('co',v);v=v.reshape(-1,3);m=np.array(o.matrix_world);v=v@m[:3,:3].T+m[:3,3]
print('bounds',v.min(0),v.max(0))
for s in(-1,1):
    for lo,hi in((.45,.5),(.5,.55),(.55,.6),(.6,.65),(.65,.7),(.7,.75)):
        q=v[(v[:,0]*s>lo)&(v[:,0]*s<hi)]
        if len(q)==0: continue
        for name,k in(('front',q[(q[:,1]<-.1)]),('rear',q[q[:,1]>.1])):
            if len(k): print('x',s*lo,name,len(k),'y',k[:,1].min().round(3),k[:,1].max().round(3),'z',k[:,2].min().round(3),k[:,2].max().round(3))
c=v[(abs(v[:,0])<.2)]
for y in np.arange(-.95,.95,.05):
    q=c[(c[:,1]>y)&(c[:,1]<y+.05)]
    if len(q): print('mid y %.2f z %.3f %.3f'%(y,q[:,2].min(),q[:,2].max()))
import bmesh
bm=bmesh.new();bm.from_mesh(o.data)
bm.verts.ensure_lookup_table();seen=set();isl=[]
for s in bm.verts:
    if s.index in seen: continue
    st=[s];seen.add(s.index);cc=[]
    while st:
        a=st.pop();cc.append(a.index)
        for e in a.link_edges:
            b=e.other_vert(a)
            if b.index not in seen: seen.add(b.index);st.append(b)
    isl.append(cc)
isl.sort(key=len,reverse=True);print('islands',len(isl))
for c in isl[:30]:
    q=v[c];print(len(c),q.min(0).round(2),q.max(0).round(2))
