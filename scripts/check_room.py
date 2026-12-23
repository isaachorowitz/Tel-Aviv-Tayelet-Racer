"""Does any course run through a building or off a drop? Prints stretches where the lane edge is not on ground."""
from course_data import *
import glob
from PIL import Image,ImageDraw
b=Image.new('L',(low.shape[1],low.shape[0]));dr=ImageDraw.Draw(b)
for f in glob.glob(str(R/'world/chunks/*.json')):
    for k in json.load(open(f))['buildings']:
        p=np.array(k['p']).reshape(-1,2)
        if len(p)>2: dr.polygon([((x-X0)/S,(y-Z0)/S) for x,y in p],fill=1)
B=np.array(b)
for c in json.load(open(R/'world/race/courses.json')):
    p=np.c_[c['x'],c['y'],c['z']];w=np.array(c['w']);t,n=frame(p);s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p[:,:2],axis=0),axis=1))];bad=[]
    for i in range(len(p)):
        o=np.linspace(-w[i]-.6,w[i]+.6,15);q=p[i,:2]+n[i]*o[:,None];h=look(low,q[:,0],q[:,1])-p[i,2];k=look(B,q[:,0],q[:,1])
        if k.sum()>=2: bad.append((int(s[i]),'building',int(k.sum())))
        elif (h<-1.).sum()>=3: bad.append((int(s[i]),'drop',round(float(h.min()),1)))
        elif (h>1.).sum()>=3: bad.append((int(s[i]),'rise',round(float(h.max()),1)))
    g=[]
    for x in bad:
        if g and x[0]-g[-1][1]<8 and g[-1][2]==x[1]: g[-1][1]=x[0]
        else: g.append([x[0],x[0],x[1],x[2]])
    print(c['id'],g)
