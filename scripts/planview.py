import numpy as np,cv2,json,sys
from raster import *
def draw(x0,x1,z0,z1,out,scale=1.,lines=()):
    d=np.load(R/'world/raster.npz'); top=d['top'];mat=d['mat'];mats=list(d['mats'])
    c={'Sand':(150,205,235),'Paving':(205,210,215),'Asphalt':(80,80,80),'Grass':(80,160,90),'Plaster':(120,120,200),'Stone':(110,130,150),'Timber':(70,110,160),'Terrazzo':(190,225,240),'Lime':(215,235,235),'Cycle':(150,170,90),'Metal':(200,120,60),'Slab':(190,190,200)}
    i0,i1=int((x0-X0)/S),int((x1-X0)/S);j0,j1=int((z0-Z0)/S),int((z1-Z0)/S)
    m=mat[j0:j1,i0:i1];t=top[j0:j1,i0:i1]
    im=np.full((*m.shape,3),(200,150,60),'u1')
    for k,n in enumerate(mats): im[m==k+1]=c.get(n,(160,90,160))
    gx=np.clip(np.nan_to_num(np.diff(t,axis=1,prepend=t[:,:1])),-1,1);im=np.clip(im*(1+gx[...,None]*1.6),0,255).astype('u1')
    # height tint ticks
    im=cv2.resize(im,None,fx=scale,fy=scale,interpolation=cv2.INTER_AREA)
    def px(p): return (int((p[0]-x0)/S*scale),int((p[1]-z0)/S*scale))
    for L,col in lines: cv2.polylines(im,[np.array([px(p) for p in L],np.int32)],False,col,2)
    for z in range(int(z0)//100*100,int(z1),100): cv2.putText(im,str(z),(4,int((z-z0)/S*scale)),0,.7,(0,0,255),2)
    for x in range(int(x0)//100*100,int(x1),100): cv2.putText(im,str(x),(int((x-x0)/S*scale),16),0,.6,(255,0,0),2)
    cv2.imwrite(out,im)
if __name__=='__main__':
    import os;O=os.path.expanduser('~')+'/Cleanup/Tel-Aviv-Tayelet-Racer/2026-12-23-build/'
    r=json.load(open(R/'world/roads.json'));L=[]
    for a,b,w,_ in r['edges']:
        y=r['ways'][w]; col={'secondary':(0,0,255),'tertiary':(0,80,255),'secondary_link':(0,0,255),'pedestrian':(255,0,255),'cycleway':(0,200,0),'footway':(255,120,0),'path':(255,120,0)}.get(y['kind'])
        if col: L.append(([r['points'][a][:2],r['points'][b][:2]],col))
    A=[(-250,150,-1560,-1100),(-420,60,-1120,-640),(-620,-120,-680,-60),(-760,-300,-100,480),(-900,-420,440,980),(-1060,-640,940,1420),(-1240,-780,1380,1860)]
    for k,(a,b,c,d) in enumerate(A): draw(a,b,c,d,O+f'plan{k}.png',.6,L)
