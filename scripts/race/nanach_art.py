"""blender -b -P nanach_art.py -- <folder with the models> [dance|van|topper|note ...] : the dancers, the lettered van, the speakers on the kart and the note to collect.
A dancer is a still mesh that carries two poses: the second one is kept as an offset in the vertex paint and the material swings between them on the beat."""
import sys,pathlib,json;sys.path.insert(0,str(pathlib.Path(__file__).parent))
from artkit import *
from mathutils import Vector as V,Matrix,Quaternion
from mathutils.bvhtree import BVHTree
arg=sys.argv[sys.argv.index('--')+1:];IN=pathlib.Path(arg[0]).resolve();DO=arg[1:] or ['dance','van','topper','note','street']
REACH=120.                                         # centimetres, the furthest any point moves between the two poses; the material knows this number too
def bring(f,tris,sharp=None):
    bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(IN/f));m=max((o for o in bpy.data.objects if o.type=='MESH'),key=lambda o:len(o.data.polygons));arm=next((o for o in bpy.data.objects if o.type=='ARMATURE'),None)
    if arm and arm.animation_data: arm.animation_data_clear()
    # The van comes in pieces, split along every seam of its texture: joined first, or thinning it out tears it open.
    import bmesh;b=bmesh.new();b.from_mesh(m.data);bmesh.ops.remove_doubles(b,verts=b.verts,dist=2e-5);b.to_mesh(m.data);b.free();m.data.polygons.foreach_set('use_smooth',np.ones(len(m.data.polygons),bool))
    if m.data.attributes.get('custom_normal'): m.data.attributes.remove(m.data.attributes['custom_normal'])
    bpy.context.view_layer.objects.active=m;d=m.modifiers.new('less','DECIMATE');d.ratio=tris/len(m.data.polygons);d.use_collapse_triangulate=True
    with bpy.context.temp_override(object=m,active_object=m): bpy.ops.object.modifier_move_to_index(modifier='less',index=0);bpy.ops.object.modifier_apply(modifier='less')
    if sharp: m.data.set_sharp_from_angle(angle=np.radians(sharp))
    return m,arm
def corners(mesh):
    e=mesh.evaluated_get(bpy.context.evaluated_depsgraph_get());m=e.to_mesh();m.calc_loop_triangles();n=len(m.loop_triangles);t=np.empty(n*3,int);m.loop_triangles.foreach_get('loops',t);v=np.empty(len(m.vertices)*3);m.vertices.foreach_get('co',v);M=np.array(mesh.matrix_world);v=v.reshape(-1,3)@M[:3,:3].T+M[:3,3]
    lv=np.empty(len(m.loops),int);m.loops.foreach_get('vertex_index',lv);cn=np.empty(len(m.loops)*3);m.corner_normals.foreach_get('vector',cn);cn=cn.reshape(-1,3)@M[:3,:3].T;cn/=np.maximum(np.linalg.norm(cn,axis=1,keepdims=True),1e-9);uv=np.zeros(len(m.loops)*2);m.uv_layers[0].data.foreach_get('uv',uv)
    r=v[lv[t]].reshape(-1,3,3),cn[t].reshape(-1,3,3),uv.reshape(-1,2)[t].reshape(-1,3,2),lv[t].reshape(-1,3);e.to_mesh_clear();return r
# Directions in the character's own space: x to his left, y to his back, z up. Arms: upper, fore, hand. Legs: thigh, calf.
mir=lambda a:tuple((-x,y,z) for x,y,z in a)
UP=((.50,-.10,.86),(.22,-.20,.95),(.10,-.2,.97));OUT_=((.90,-.05,.42),(.55,-.10,.83),(.4,-.1,.9));LOW=((.80,-.10,-.58),(.70,-.45,.55),(.4,-.3,.86));BENT=((.62,-.30,.72),(-.34,-.42,.84),(-.45,-.3,.84));PLEAD=((.38,-.72,-.10),(.22,-.72,.66),(.2,-.55,.81));SKY=((.66,-.32,.66),(.42,-.30,.85),(.35,-.05,.93))
LEG=((.10,-.02,-.99),(.05,.06,-.99));KNEE=((.22,-.93,-.28),(.04,.50,-.86));KICK=((.55,-.55,-.62),(.42,.20,-.88));SOFT=((.24,-.34,-.91),(.08,.36,-.93))
#        left arm, right arm, left leg, right leg, lean forward, tilt to his left, turn of the head
DANCE={'Leap':((UP,mir(OUT_),LEG,mir(KNEE),-6,8,10),(OUT_,mir(UP),KNEE,mir(LEG),-6,-8,-10)),
'Swing':((OUT_,mir(BENT),LEG,mir(KICK),2,14,16),(BENT,mir(OUT_),KICK,mir(LEG),2,-14,-16)),
'Clap':((OUT_,mir(OUT_),LEG,mir(LEG),-8,0,8),(BENT,mir(BENT),SOFT,mir(SOFT),8,0,-8)),
'Talk':((SKY,mir(SKY),LEG,mir(LEG),-9,3,6),(PLEAD,mir(PLEAD),LEG,mir(LEG),5,-3,-6))}
def pose(arm,L,R_,l,r,lean,tilt,turn):
    pb=arm.pose.bones
    for b in pb: b.matrix_basis=Matrix()
    bpy.context.view_layer.update();Ai=arm.matrix_world.to_3x3().normalized().inverted();ax=lambda v:(Ai@V(v)).normalized()
    def rot(n,q):
        b=pb[n];m=b.matrix.copy();M=(q@m.to_quaternion()).to_matrix().to_4x4();M.translation=m.to_translation();b.matrix=M@Matrix.Diagonal((*m.to_scale(),1));bpy.context.view_layer.update()
    for n,k in(('spine_01',.5),('spine_02',.5)): rot(n,Quaternion(ax((1,0,0)),np.radians(lean*k))@Quaternion(ax((0,1,0)),np.radians(tilt*k)))
    rot('neck_01',Quaternion(ax((0,0,1)),np.radians(turn))@Quaternion(ax((1,0,0)),np.radians(-14 if lean<-8 else 0)))
    for sd,a,g in(('_l',L,l),('_r',R_,r)):
        for n,c,d in(('upperarm','lowerarm',a[0]),('lowerarm','hand',a[1]),('hand','middle_01',a[2]),('thigh','calf',g[0]),('calf','foot',g[1])): p=pb[c+sd].head-pb[n+sd].head;rot(n+sd,p.normalized().rotation_difference(ax(d)))
def pack(d):
    """An offset in metres as three bytes, finest near zero, where the face and the shirt are."""
    c=np.sign(d)*np.sqrt(np.minimum(np.abs(d)*100/REACH,1));return np.rint(128+127*c).astype('u1')
if 'dance' in DO:
    mesh,arm=bring('simcha-band.glb',6600);rest,_,_,vi=corners(mesh);q=np.zeros((vi.max()+1,3));q[vi.ravel()]=rest.reshape(-1,3)
    curl=np.where((np.abs(q[:,0])>.088)&(np.abs(q[:,0])<.21)&(q[:,2]<1.42)&(q[:,2]>1.08)&(q[:,1]<.02),np.clip((1.42-q[:,2])/.26,0,1),0)
    hd=mesh.vertex_groups['head'].index;own=np.array([sum(g.weight for g in v.groups if g.group==hd) for v in mesh.data.vertices]);curl=curl*(own>.5);print('CURL',int((curl>0).sum()),'of',len(q))
    for n,(a,b) in DANCE.items():
        two=[]
        for k in(a,b):
            pose(arm,*k);P,N,U,vi=corners(mesh);P,N=place(P,N);z=P.reshape(-1,3);P=P-np.array([0,0,z[:,2].min()]);two.append((P,N))
        (P,N),(Q,_)=two;g=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]);f=[0,2,1] if ((g*N.mean(1)).sum(1)<0).mean()>.5 else [0,1,2];P,N,U,Q,vi=P[:,f],N[:,f],U[:,f],Q[:,f],vi[:,f];d=pack(Q-P);paint=np.concatenate([d,np.rint(curl[vi]*255).astype('u1')[...,None]],-1);print('FAR',n,np.abs(Q-P).max().round(2));write('Fan_NaNach_'+n,P,N,U,0,paint)
if 'van' in DO or 'topper' in DO:
    RECT=json.loads((OUT/'nanach_prints.json').read_text())
if 'van' in DO:
    K=5.0/1.897;mesh,_=bring('van.glb',19500,38);P,N,U,_=corners(mesh);v=P.reshape(-1,3);tree=BVHTree.FromPolygons([V(x) for x in v],np.arange(len(v)).reshape(-1,3).tolist());DP=[];DN=[];DU=[]
    # Where each print goes, in pixels of a straight-on picture of that side, a thousand pixels to two model units.
    c=(v.min(0)+v.max(0))/2;SIDE=dict(left=((1,0,0),(0,1,0)),right=((-1,0,0),(0,-1,0)),front=((0,-1,0),(1,0,0)),back=((0,1,0),(-1,0,0)))
    def stick(side,name,x,y,w,turn=0.):
        cells=(20,4) if w>200 else (8,3)
        out,right=(np.array(s,float) for s in SIDE[side]);r=RECT[name];h=w*r[3]/r[2];a=np.radians(turn);G=np.empty((cells[1]+1,cells[0]+1,3));D=np.empty(G.shape[:2]);up=np.array([0,0,1.])
        for j in range(cells[1]+1):
            for i in range(cells[0]+1):
                s,t=(i/cells[0]-.5)*w,(.5-j/cells[1])*h;s,t=s*np.cos(a)-t*np.sin(a),s*np.sin(a)+t*np.cos(a);p=c+right*((x-500+s)*.002)+up*((350-y+t)*.002)+out*3;hit=tree.ray_cast(V(p),V(-out))[0];G[j,i]=p-out*3;D[j,i]=np.array(hit)@out if hit else np.nan
        # A ray that slips through a crack or lands on a bulb or a strut takes the depth of the rest.
        miss=np.isnan(D).mean();k=np.nanmedian(D)
        if miss>.12: raise SystemExit('print %s hangs over the edge on the %s: %.2f'%(name,side,miss))
        D=np.where(np.isnan(D)|(np.abs(D-k)>.05),k,D);E_=np.pad(D,1,mode='edge');D=np.max([E_[1+a:1+a+D.shape[0],1+b:1+b+D.shape[1]] for a in(-1,0,1) for b in(-1,0,1)],0);G+=(D-G@out+.0026)[...,None]*out
        for j in range(cells[1]):
            for i in range(cells[0]):
                at=lambda i,j:((r[0]+r[2]*i/cells[0])/2048,1-(r[1]+r[3]*j/cells[1])/2048);q=[(i,j),(i,j+1),(i+1,j+1),(i+1,j)]
                for t in((0,1,2),(0,2,3)): DP.append([G[q[k][1],q[k][0]] for k in t]);DU.append([at(*q[k]) for k in t]);DN.append([out]*3)
    # The closed side faces the road most of the time, so it carries the most.
    for a in(('Van',347,333,486),('Bubble',338,455,290),('Mitzvah',535,440,104),('Uman',400,508,104),('Phrase',150,430,86),('Despair',662,520,84),('Smile',765,488,72),('Joy',738,418,84),('Van',390,228,330)): stick('right',*a)
    for a in(('Phrase',748,322,300),('Joy',692,415,112),('Mitzvah',812,398,160),('Uman',800,449,150),('Smile',692,482,74),('Despair',318,446,122),('Phrase',318,489,122),('Smile',382,420,40),('Van',610,228,330),('Good',243,500,74)): stick('left',*a)
    stick('front','Van',500,412,255)
    for a in(('Smile',428,332,92),('Mitzvah',574,322,104),('Phrase',574,362,104),('Alley',500,468,150),('Uman',436,412,100),('Despair',566,408,84)): stick('back',*a)
    n=len(P);P=np.concatenate([P,np.array(DP)]);N=np.concatenate([N,np.array(DN)]);U=np.concatenate([U,np.array(DU)]);slot=np.r_[np.zeros(n,int),np.ones(len(DP),int)];P,N=place(P,N,0,K,'foot');write('L_NaNachVan',P,N,U,slot);textures('NaNachVan',2048)
if 'topper' in DO:
    mesh,_=bring('speakers.glb',6000,40);P,N,U,_=corners(mesh);P,N=place(P,N,180,.56/1.742,'foot');write('Topper_Simcha',P,N,U);textures('Topper_Simcha',1024)
    # The loudspeakers face whoever is behind, and the white horn is painted blue so that it does not look like a beard there.
    f=OUT/'T_Topper_Simcha_C.png';I=bpy.data.images.load(str(f));A=np.array(I.pixels[:],'f4').reshape(-1,4);c=A[:,:3];w=np.clip((c.min(1)-.52)/.14,0,1)*(np.ptp(c,axis=1)<.12);A[:,:3]=c*(1-w[:,None])+c*np.array([.10,.42,1.])*w[:,None];I.pixels[:]=A.reshape(-1).tolist();I.filepath_raw=str(f);I.save()
if 'note' in DO:
    bpy.ops.wm.read_factory_settings(use_empty=True);PP=[];NN=[]
    def add(op,loc=(0,0,0),rot=(0,0,0),scale=(1,1,1),**k):
        op(**k);o=bpy.context.object;o.scale=scale;o.rotation_euler=rot;o.location=loc;bpy.context.view_layer.update()
        for f in o.data.polygons: f.use_smooth=True
        if not o.data.uv_layers: o.data.uv_layers.new()
        P,N,_,_=corners(o);PP.append(P);NN.append(N)
    M=bpy.ops.mesh;add(M.primitive_uv_sphere_add,(0,0,.62),scale=(.74,.17,.60),segments=28,ring_count=14);add(M.primitive_cylinder_add,(.63,0,1.28),radius=.07,depth=1.45,vertices=12);add(M.primitive_uv_sphere_add,(.63,0,2.0),scale=(.09,.09,.09),segments=12,ring_count=6)
    # The flag: a fat tapering curl off the top of the stem.
    c=bpy.data.curves.new('f','CURVE');c.dimensions='3D';c.bevel_depth=.085;c.bevel_resolution=3;s=c.splines.new('BEZIER');s.bezier_points.add(2)
    for b,(p,l,r,w) in zip(s.bezier_points,(((.63,0,1.98),(.6,0,2.05),(.72,0,1.72),1.),((1.05,0,1.52),(.88,0,1.66),(1.2,0,1.38),1.1),((1.02,0,1.02),(1.16,0,1.2),(.98,0,.95),.25))): b.co,b.handle_left,b.handle_right,b.radius=p,l,r,w
    o=bpy.data.objects.new('f',c);bpy.context.scene.collection.objects.link(o);m=bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()));f=bpy.data.objects.new('g',m);bpy.context.scene.collection.objects.link(f);bpy.context.view_layer.update()
    for q in m.polygons: q.use_smooth=True
    if not m.uv_layers: m.uv_layers.new()
    P,N,_,_=corners(f);PP.append(P);NN.append(N);P,N=map(np.concatenate,(PP,NN));P,N=place(P,N);write('I_NaNachNote',P,N,np.zeros((len(P),3,2)))
if 'street' in DO:
    # Plain painted pieces: a bus shelter, and the two posts that carry a banner over the course.
    def boxes(name,rows):
        P=[];N=[];C=[]
        for (x,y,z),(a,b,c),col in rows:
            for ax in range(3):
                for s in(-1,1):
                    n=np.zeros(3);n[ax]=s;u,v=np.eye(3)[(ax+1)%3],np.eye(3)[(ax+2)%3];h=np.array([a,b,c])/2;o=np.array([x,y,z]);q=[o+n*h+(u*i+v*j)*h for i,j in((-1,-1),(1,-1),(1,1),(-1,1))];q=q if s>0 else q[::-1]
                    for t in((0,1,2),(0,2,3)): P.append([q[k] for k in t]);N.append([n]*3);C.append([(*col,255)]*3)
        write(name,np.array(P),np.array(N),np.zeros((len(P),3,2)),0,np.array(C,'u1'))
    G=(74,82,92);W=(214,220,224);B=(150,186,196);Y=(222,178,64)
    boxes('E_NaNachStop',[((0,0,2.52),(1.7,4.0,.12),G),((0,0,2.44),(1.5,3.8,.05),W),((-.68,0,1.32),(.05,3.6,1.9),B),((-.68,-1.85,1.25),(.09,.09,2.5),G),((-.68,1.85,1.25),(.09,.09,2.5),G),((.05,1.9,1.30),(1.25,.16,2.0),G),((.05,1.9,1.32),(1.10,.18,1.8),W),((-.38,-.35,.46),(.42,2.5,.07),Y),((-.38,-1.4,.22),(.36,.07,.44),G),((-.38,.7,.22),(.36,.07,.44),G),((.72,-1.95,1.45),(.07,.07,2.9),G),((.72,-1.95,2.72),(.05,.52,.42),Y)])
    boxes('E_NaNachPost',[((0,0,3.1),(.13,.13,6.2),(225,228,230)),((0,0,.12),(.7,.7,.24),(150,150,148)),((0,0,6.24),(.2,.2,.08),(30,96,200))])
    # The quad every print is shown on: one metre, facing +X, with the left of the picture on the reader's left.
    q=[(0,.5,.5),(0,.5,-.5),(0,-.5,-.5),(0,-.5,.5)];uv=[(0,1),(0,0),(1,0),(1,1)];t=((0,1,2),(0,2,3));write('E_NaNachQuad',np.array([[q[k] for k in a] for a in t],float),np.tile(np.array([1.,0,0]),(2,3,1)),np.array([[uv[k] for k in a] for a in t],float))
