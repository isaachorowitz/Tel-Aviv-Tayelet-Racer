"""Crop the lower hemisphere mirror out of the CC0 skies, find the sun, and write what the importer needs.
8k .hdr to half-float .exr for the dome; the 2k .hdr feeds the sky light, with the sun disc removed so it is not lit twice."""
import bpy,numpy as np,json,pathlib
R=pathlib.Path(__file__).resolve().parents[2];H=pathlib.Path.home()/'Library/Caches/tayelet-racer/skies';A=R/'world/race/art';A.mkdir(exist_ok=True,parents=True)
def px(p):
    i=bpy.data.images.load(str(p));w,h=i.size;a=np.empty(w*h*4,'f4');i.pixels.foreach_get(a);bpy.data.images.remove(i);return a.reshape(h,w,4)[::-1,:,:3].copy()
def put(p,a,fmt):
    h,w=a.shape[:2];i=bpy.data.images.new('x',w,h,float_buffer=True);b=np.ones((h,w,4),'f4');b[...,:3]=a[::-1];i.pixels.foreach_set(b.ravel());i.filepath_raw=str(p);i.file_format=fmt;i.save();bpy.data.images.remove(i)
def golden(a,az):
    """Grade the evening sky the way the coast looks after a clear day: amber along the horizon, strongest by the sun, rose in the mid clouds, blue above."""
    H,W=a.shape[:2];el=(90-180*(np.arange(H)+.5)/H)[:,None];ph=360*(np.arange(W)+.5)/W;d=np.abs((ph-az+180)%360-180)[None]
    low=np.exp(-np.clip(el,0,90)/19.);near=np.exp(-(d/75.)**2);l=(a@np.array([.3,.59,.11],'f4'))[...,None];c=np.maximum(0,l+(a-l)*1.32);k=(low*(.5+.5*near))[...,None];v=((1-low)*np.exp(-((el-28)/22.)**2)*.55)[...,None]
    return (c*(1+np.array([.62,-.16,-.44])*k)*(1+np.array([.32,-.10,.04])*v)).astype('f4')
info={}
for k,n in(('Day','kloofendal_48d_partly_cloudy_puresky'),('Sunset','kloppenheim_06_puresky')):
    a=px(H/(n+'_2k.hdr'));h,w=a.shape[:2];lum=a@np.array([.2126,.7152,.0722]);v,u=np.unravel_index(np.argmax(lum[:h//2]),(h//2,w))
    el=90-180*(v+.5)/h;az=360*(u+.5)/w
    if k=='Sunset': a=golden(a,az)
    th=(np.arange(h)+.5)/h*np.pi;W=np.sin(th)[:,None]*np.cos(th).clip(0)[:,None];top=slice(0,h//2)
    cap=np.percentile(lum[top],99.6);m=lum>cap;s=np.where(m,cap/np.maximum(lum,1e-6),1)[...,None];soft=a*s
    E=lambda q:(q@np.array([.2126,.7152,.0722])*W)[top].sum()*(np.pi/h)*(2*np.pi/w)
    print('SKY',n,'sun elevation %.1f azimuth %.1f'%(el,az),'illuminance all %.2f without sun %.2f'%(E(a),E(soft)),'mean top',a[top].mean((0,1)).round(3),'horizon',a[h//2-30:h//2-4].mean((0,1)).round(3))
    # Below the horizon: warm ground bounce for the light.
    soft[h//2:]=soft[h//2-6:h//2-2].mean((0,1))*np.array([.62,.56,.48]);put(A/('Sky_%s_light.hdr'%k),soft,'HDR')
    b=px(H/(n+'_8k.hdr'));b=golden(b,az) if k=='Sunset' else b;b[b.shape[0]//2:]=b[b.shape[0]//2-3];b=np.minimum(b,600.);put(A/('Sky_%s_8k.exr'%k),b,'OPEN_EXR')
    info[k]=dict(elevation=float(el),azimuth=float(az),illuminance=float(E(soft)))
json.dump(info,open(A/'skies.json','w'))
