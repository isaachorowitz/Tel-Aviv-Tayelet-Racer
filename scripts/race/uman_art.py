"""Blender: the people and things of Uman, cut down to game size, the ring of dancers, the cut-out trees and the far crowd.
blender -b -P scripts/race/uman_art.py -- <originals folder>. Out: world/race/uman/art/*.tlv, T_*.png, art.json."""
import bpy,sys,json,math,random,pathlib,struct,numpy as np
HERE=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
import artkit as K
SRC=pathlib.Path(sys.argv[sys.argv.index('--')+1]);OUT=HERE.parents[1]/'world/race/uman';ART=OUT/'art';ART.mkdir(parents=True,exist_ok=True)
# file, triangles, height in metres, yaw to turn the front to +X, picture size, own light
LIST=dict(P_UYoung=('dancer-young',3600,1.80,90,1024,.12,'M_UMan'),P_UElder=('dancer-elder',3600,2.16,90,1024,.12,'M_UMan'),P_UTraveller=('traveller-suitcase',4200,1.80,180,1024,.12,'M_UMan'),P_UBabushka=('babushka-scarves',8000,1.72,90,1024,.16,'M_ULit'),P_UCholent=('cholent-stand',8000,1.78,90,1024,.16,'M_ULit'),P_UKugel=('kugel-table',5200,1.28,90,1024,.16,'M_ULit'),P_UBags=('suitcase-heap',5600,2.05,90,1024,.12,'M_ULit'),P_UBus=('old-bus',11000,2.95,90,1024,.10,'M_ULit'))
def write(name,P,N,U,paint=None):
    n=len(P);F=np.zeros(n,K.FACE);g=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]);good=(g*N.mean(1)).sum(1)>0
    if good.mean()<.5: P,N,U=P[:,[0,2,1]],N[:,[0,2,1]],U[:,[0,2,1]]
    F['p']=P*100;F['uv']=np.stack([U[...,0],1-U[...,1]],-1);F['c']=np.array([0,0,0,255]) if paint is None else paint;fn=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]);N=np.where(np.linalg.norm(N,axis=-1,keepdims=True)<.5,np.repeat(fn[:,None],3,1)*1.,N);l=np.linalg.norm(N,axis=-1,keepdims=True);N=np.where(l>1e-12,N/np.maximum(l,1e-12),[0,0,1.])
    (ART/(name+'.tlv')).write_bytes(b'TLV2'+struct.pack('<i',n)+F.tobytes()+N.astype('<f4').tobytes());b=P.reshape(-1,3);print('ART',name,n,b.min(0).round(2),b.max(0).round(2))
def shrink(path,faces):
    """Weld, then collapse to a budget, keeping the picture's seams."""
    bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(path));o=[o for o in bpy.data.objects if o.type=='MESH' and len(o.data.polygons)>60]
    for x in o:
        bpy.context.view_layer.objects.active=x;n=len(x.data.polygons);tot=sum(len(y.data.polygons) for y in o);w=x.modifiers.new('w','WELD');w.merge_threshold=1e-5;d=x.modifiers.new('d','DECIMATE');d.ratio=min(1,faces/tot);print('SOURCE',path.name,n)
        bpy.ops.object.select_all(action='DESELECT');x.select_set(True);bpy.ops.object.convert(target='MESH')
def arrays():
    P=[];N=[];U=[]
    for o in [o for o in bpy.data.objects if o.type=='MESH' and len(o.data.polygons)>30]:
        m=o.data;m.calc_loop_triangles();t=np.empty(len(m.loop_triangles)*3,int);m.loop_triangles.foreach_get('loops',t);v=np.empty(len(m.vertices)*3);m.vertices.foreach_get('co',v);M=np.array(o.matrix_world);v=v.reshape(-1,3)@M[:3,:3].T+M[:3,3];lv=np.empty(len(m.loops),int);m.loops.foreach_get('vertex_index',lv);cn=np.empty(len(m.loops)*3);m.corner_normals.foreach_get('vector',cn);cn=cn.reshape(-1,3)@M[:3,:3].T;uv=np.zeros(len(m.loops)*2);m.uv_layers[0].data.foreach_get('uv',uv);P.append(v[lv[t]].reshape(-1,3,3));N.append(cn[t].reshape(-1,3,3));U.append(uv.reshape(-1,2)[t].reshape(-1,3,2))
    return np.concatenate(P),np.concatenate(N),np.concatenate(U)
def pictures(name,size):
    K.OUT=OUT;b=K.pixels(K.image('base'));K.save('T_%s_C'%name,b[...,:3],size)
    n=K.image('normal')
    if n: p=K.pixels(n)[...,:3].copy();p[...,1]=1-p[...,1];K.save('T_%s_N'%name,p,size)
    return bool(n)
def bulbwarm(P,N,h):
    """The stall's own bulb, a little over the goods and in front."""
    b=np.array([.45,0,2.1]);v=b-P;r=np.linalg.norm(v,axis=-1);f=np.clip((v*N).sum(-1)/np.maximum(r,.05)*.7+.3,0,1)*np.clip(1-(r/3.4)**2,0,1);L=np.stack([f*1.5,f*1.05,f*.56],-1);c=np.zeros((*P.shape[:2],4),'u1');c[...,:3]=np.sqrt(np.clip(L/2,0,1))*255;c[...,3]=255;return c
def bring():
    J={};KEEP={}
    for n,(f,t,h,y,s,fill,par) in LIST.items():
        p=SRC/(f+'-model.glb')
        if not p.exists(): print('no',p.name);continue
        shrink(p,t);P,N,U=arrays();z=np.ptp(P[...,2]);P,N=K.place(P,N,yaw=y,scale=h/z,origin='foot');nor=pictures(n[2:],s);write(n,P,N,U,bulbwarm(P,N,h) if n in('P_UBabushka','P_UCholent','P_UKugel') else None);J[n]=dict(mats=[n],tex=n[2:],nor=nor,fill=fill,parent=par)
        if n in('P_UYoung','P_UElder'): shrink(p,1100);P,N,U=arrays();P,N=K.place(P,N,yaw=y,scale=h/np.ptp(P[...,2]),origin='foot');KEEP[n]=(P,N,U)
    if 'P_UYoung' in KEEP:
        # Sixteen men, arms out, facing the middle. One mesh; the shader walks it round.
        P0,N0,U0=KEEP['P_UYoung'];A=[];B=[];C=[];n=16;r=3.15
        for i in range(n):
            a=(i+.5)/n*2*math.pi;t=a+math.pi;R=np.array([[math.cos(t),-math.sin(t),0],[math.sin(t),math.cos(t),0],[0,0,1]]);A.append(P0@R.T+np.array([math.cos(a)*r,math.sin(a)*r,0]));B.append(N0@R.T);C.append(U0)
        c=np.zeros((len(P0)*n,3,4),'u1');c[...,:3]=np.sqrt(np.array([.95,.66,.36])/2)*255*.8;c[...,3]=255;write('TrackU_Ring',np.concatenate(A),np.concatenate(B),np.concatenate(C),c);J['TrackU_Ring']=dict(mats=['Ring'],tex=None);J['Ring']=dict(tex='UYoung',nor=J['P_UYoung']['nor'],fill=.10,parent='M_URing')
    return J
def cards(J):
    """Trees are three crossed cut-outs; a crowd is one long one, eight metres of people."""
    def card(name,mat,planes,w,h,v0=0.,v1=1.,round_=False):
        P=[];U=[];N=[]
        for a in planes:
            d=np.array([math.sin(a),math.cos(a),0]);c=[-d*w/2,d*w/2,d*w/2+[0,0,h],-d*w/2+[0,0,h]];q=[(0,v0),(1,v0),(1,v1),(0,v1)];nn=np.array([math.cos(a),-math.sin(a),0])
            for t in((0,1,2),(0,2,3)): P.append([c[i] for i in t]);U.append([q[i] for i in t]);N.append([(np.array([c[i][0],c[i][1],(c[i][2]-h*.4)*.6+.8]) if round_ else nn+[0,0,.5]) for i in t])
        write(name,np.array(P,float),np.array(N,float),np.array(U,float));J[name]=dict(mats=[mat],tex=None)
    card('TrackU_Poplar','Poplar',[0,math.pi/3,2*math.pi/3],4.2,15.5,round_=True);card('TrackU_Chestnut','Chestnut',[0,math.pi/3,2*math.pi/3],9.4,10.2,round_=True)
    for i in range(4): card('TrackU_Crowd%d'%i,'Crowd',[0],8.,2.4,1-(i+1)/4,1-i/4)
def crowd():
    """Render the far crowd from the same three men."""
    bpy.ops.wm.read_factory_settings(use_empty=True);R=random.Random(7);src=[]
    for f,h,turn in(('dancer-young',1.8,-90),('dancer-young',1.8,-90),('dancer-young',1.8,-90),('dancer-elder',2.16,-90),('traveller-suitcase',1.8,180)):
        p=SRC/(f+'-model.glb')
        if not p.exists(): continue
        b=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=str(p));o=[x for x in set(bpy.data.objects)-b if x.type=='MESH']
        for x in o:
            x.hide_render=True;v=np.empty(len(x.data.vertices)*3);x.data.vertices.foreach_get('co',v);M=np.array(x.matrix_world);v=v.reshape(-1,3)@M[:3,:3].T+M[:3,3];src.append((x,h/np.ptp(v[:,2]),v[:,2].min(),turn))
    if not src: return False
    import mathutils
    s=bpy.context.scene
    for row in range(4):
        for k,(dep,num) in enumerate(((2.4,13),(1.2,13),(0,12))):
            for i in range(num):
                x,sc,z0,turn=R.choice(src);o=x.copy();o.hide_render=False;s.collection.objects.link(o);base=x.matrix_world.copy();px=-3.65+7.3*(i+.5)/num+R.uniform(-.16,.16);o.matrix_world=mathutils.Matrix.Translation((px,dep,row*10+R.uniform(0,.05)-z0*sc))@mathutils.Matrix.Rotation(math.radians(turn)+R.uniform(-.8,.8),4,'Z')@mathutils.Matrix.Scale(sc*R.uniform(.92,1.04),4)@base
    c=bpy.data.cameras.new('c');c.type='ORTHO';c.ortho_scale=8.;o=bpy.data.objects.new('c',c);s.collection.objects.link(o);o.rotation_euler=(math.pi/2,0,0);s.camera=o;w=bpy.data.worlds.new('w');s.world=w;w.use_nodes=True;w.node_tree.nodes['Background'].inputs[0].default_value=(1,.86,.72,1);w.node_tree.nodes['Background'].inputs[1].default_value=1.
    s.render.engine='BLENDER_EEVEE' if 'BLENDER_EEVEE' in [e.identifier for e in s.render.bl_rna.properties['engine'].enum_items] else 'BLENDER_EEVEE_NEXT';s.render.film_transparent=True;s.view_settings.view_transform='Standard';s.render.resolution_x=2048;s.render.resolution_y=614;A=np.zeros((1024,1024,4),'u1')
    for row in range(4):
        o.location=(0,-12,row*10+1.2);f=ART/('crowd%d.png'%row);s.render.filepath=str(f);s.render.image_settings.color_mode='RGBA';bpy.ops.render.render(write_still=True)
    return True
if __name__=='__main__':
    J=bring();cards(J);print('CROWD',crowd());(OUT/'art.json').write_text(json.dumps(J));print('ART_READY',list(J))
