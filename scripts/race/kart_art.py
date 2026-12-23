"""blender -b -P kart_art.py : the generated kart rebuilt as separate parts at the simulation's dimensions."""
import sys,pathlib;sys.path.insert(0,str(pathlib.Path(__file__).parent))
import numpy as np,bpy
from artkit import *
SRC=ROOT/'world/race/source/2026-12-23-model-tests'
sm=lambda x,a,b:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
def recolor(kind):
    """Bodywork colour is lifted out into a mask so every racer can have their own paint."""
    a=pixels(image('base'))[...,:3].copy();mx=a.max(-1);mn=a.min(-1);s=(mx-mn)/np.maximum(mx,1e-4);r,g,b=a[...,0],a[...,1],a[...,2]
    d=np.maximum(mx-mn,1e-5);hue=np.where(mx==r,((g-b)/d)%6,np.where(mx==g,(b-r)/d+2,(r-g)/d+4))*60
    if kind=='kart': p=sm(s,.22,.42)*(np.abs(hue-187)<24)*sm(mx,.12,.25);t=sm(s,.42,.6)*((hue<24)|(hue>345))*sm(mx,.3,.5)
    elif kind=='wheel': p=np.zeros_like(s);t=sm(s,.22,.4)*(np.abs(hue-38)<22)*sm(mx,.2,.35)
    else: p=np.zeros_like(s);t=sm(s,.22,.42)*(np.abs(hue-190)<26)*sm(mx,.12,.25)
    for m in(p,t):
        k=m>.6
        if k.sum()<50: continue
        ref=np.median(mx[k]);grey=(np.clip(mx/ref,0,1.35)*.55)[...,None].repeat(3,-1);a[:]=a*(1-m[...,None])+grey*m[...,None]
    print(kind,'paint',float((p>.5).mean()),'trim',float((t>.5).mean()))
    return a,np.stack([p,t,np.zeros_like(p)],-1)
# Chassis. Model: front -Y, rear axle y .797 z -.097, front stubs y -.27 z about -.2, floor -.249.
P,N,U=load(SRC/'kart-body.glb');GROUND=-.288;REAR=.797
x,y,z=P[...,0].copy(),P[...,1].copy(),P[...,2].copy()
P[...,2]-=(-.097-(GROUND+.150))*sm(y,.60,.72)                                        # rear axle down onto the tyre centre
stub=sm(np.abs(x),.26,.36)*(1-sm(np.abs(y+.27),.10,.16))*(z<-.10);P[...,2]+=.045*stub  # front stubs up
P[...,2]-=GROUND
base,mask=recolor('kart')
P1,N1=place(P,N);P1[...,0]+=REAR-.45                                                 # rear axle at x = -.45
write('KartBody',P1,N1,U);textures('KartBody',4096,base);save('T_KartBody_M',mask,2048)
# Wheels: axle along Y, dish facing +Y (right). Real kart sizes: 10x4.5 front, 11x7.1 rear.
P,N,U=load(SRC/'kart-wheel.glb');base,mask=recolor('wheel')
for name,rad,wide in(('KartTireF',.135,.125),('KartTireR',.150,.205)):
    Q=P.copy();b=Q.reshape(-1,3);c=(b.min(0)+b.max(0))/2;Q-=c;h=(b.max(0)-b.min(0))/2;k=np.array([rad/h[0],wide/2/h[1],rad/h[2]]);Q*=k;M=N/k;M/=np.linalg.norm(M,axis=-1,keepdims=True)
    # Blender (x,y,z) to Unreal (x,-y,z): the dish already faces -Y.
    f=lambda v:np.stack([v[...,0],-v[...,1],v[...,2]],-1);write(name,f(Q),f(M),U)
textures('KartTire',2048,base);save('T_KartTire_M',mask,1024)
# Steering wheel, 31 cm, normal along X toward the front, with its column.
P,N,U=load(SRC/'kart-steering-wheel.glb');base,mask=recolor('helm');b=P.reshape(-1,3);c=(b.min(0)+b.max(0))/2;P-=c;s=.31/(b[:,0].max()-b[:,0].min())
# Its face looks at -Y; the driver sits behind it, so the face must look at -X.
f=lambda v:np.stack([v[...,1],v[...,0],v[...,2]],-1);Q,M=f(P)*s,f(N)
a=np.linspace(0,2*np.pi,17);cp=[];cn=[];cu=[]
for i in range(16):
    u,v=(np.array([0,np.cos(t),np.sin(t)]) for t in(a[i],a[i+1]));A,B=np.array([.01,0,0]),np.array([.36,0,0]);r=.0105
    for tri,nn in(((A+u*r,B+u*r,B+v*r),(u,u,v)),((A+u*r,B+v*r,A+v*r),(u,v,v))): cp.append(tri);cn.append(nn);cu.append([(.5,.5)]*3)
# Column takes the colour of the metal hub: sample the uv nearest the centre of the wheel.
hub=U.reshape(-1,2)[np.argmin(np.linalg.norm(Q.reshape(-1,3)-np.array([Q[...,0].min(),0,0]),axis=1))];cu=np.tile(hub,(len(cp),3,1))
write('KartHelm',np.concatenate([Q,np.array(cp)]),np.concatenate([M,np.array(cn)]),np.concatenate([U,cu]));textures('KartHelm',1024,base);save('T_KartHelm_M',mask,512)
