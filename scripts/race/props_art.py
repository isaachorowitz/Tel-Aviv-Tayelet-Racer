"""blender -b -P props_art.py [-- Name ...] : generated props to engine meshes. Rows: name, file, metres, axis measured, yaw, origin."""
import sys,pathlib,json;sys.path.insert(0,str(pathlib.Path(__file__).parent))
from artkit import *
SRC=ROOT/'world/race/source/2026-12-23-prop-models';NEW=ROOT/'world/race/source/2026-12-23-street-and-beach';CITY=ROOT/'world/race/source/2026-12-23-city-buildings';FOLK=ROOT/'world/race/source/2026-12-23-people';S='/Game/Race/Street';K='/Game/Race/Kart';I='/Game/Race/Items';D='/Game/Race/Dress';B='/Game/Race/Beach'
ROWS=[('Topper_Savta','topper-savta',.46,2,180,'foot',K),('Topper_Shuki','topper-shuki',.56,2,0,'foot',K),('Topper_Avi','topper-avi',.62,0,180,'foot',K),('Topper_Motti','topper-motti',.50,1,180,'foot',K),
('Topper_Gila','topper-gila',.50,2,180,'foot',K),('Topper_Dudu','topper-dudu',.60,2,0,'foot',K),('Topper_Noga','topper-noga',1.02,2,180,'foot',K),('Topper_Kobi','topper-kobi',.54,2,180,'foot',K),
('Item_Limonana','limonana',.62,2,0,'centre',I),('Item_Krembo','krembo',.60,1,0,'centre',I),('Item_Kafkaf','kafkaf',.62,0,0,'centre',I),('Item_Falafel','falafel',.30,2,0,'centre',I),
('Item_Cooler','cooler',.85,1,0,'centre',I),('Item_Hummus','hummus-bowl',2.3,1,0,'foot',I),('Trophy','trophy',1.,2,0,'foot',I),
('D_CatGinger','cat-ginger',.42,2,0,'foot',D),('D_CatLounge','cat-lounging',.74,0,0,'foot',D),('D_CornCart','corn-cart',2.25,2,0,'foot',D),('D_Backgammon','backgammon',.86,2,0,'foot',D),('D_JuiceKiosk','juice-kiosk',2.6,2,0,'foot',D),
('D_Scooter','scooter',1.18,2,0,'foot',D),('D_TireStack','tire-stack',.72,2,0,'foot',D),('D_Watermelon','watermelon',.62,1,0,'foot',D),('D_IceCreamTrike','ice-cream-trike',2.3,2,0,'foot',D),
('B_Lounger','lounger',1.98,0,0,'foot',B),('B_Umbrella','umbrella',2.35,2,0,'foot',B),('B_Shelter','hex-shelter',2.95,2,0,'foot',B),('B_Hut','lifeguard-hut',6.6,2,0,'foot',B),('B_BarSet','bar-set',1.95,1,0,'foot',B),
('B_Fitness','fitness',2.7,2,0,'foot',B),('B_PedalBoat','pedal-boat',3.3,0,0,'foot',B),('B_Ebike','ebike',1.16,2,0,'foot',B),('B_Pigeon','pigeon',.27,2,0,'foot',B),
('C_Hatch','car-hatchback',4.02,0,0,'foot',S),('C_Sedan','car-sedan',4.72,0,0,'foot',S),('C_Suv','car-suv',4.48,0,0,'foot',S),('C_Taxi','car-taxi',4.65,0,0,'foot',S),('C_Van','car-van',5.4,0,0,'foot',S),('C_Bus','bus',9.2,0,0,'foot',S),('D_DeliveryScooter','delivery-scooter',1.88,0,0,'foot',D),
('R_Thatch','thatch-bar',5.1,2,0,'foot',S),('R_Restaurant','beach-restaurant',22.,1,0,'foot',S),('R_Kiosk','beach-kiosk',3.7,2,0,'foot',S),('R_SurfHut','surf-hut',4.3,2,0,'foot',S),('R_Apartment','apartment',20.,2,0,'foot',S),
('R_Bauhaus','bauhaus-corner',18.,2,0,'foot',S),('R_Eclectic','eclectic-ochre',14.5,2,0,'foot',S),('R_Pilotis','pilotis-block',17.,2,0,'foot',S),('R_Boutique','boutique-hotel',25.,2,0,'foot',S),('R_StoneArcade','stone-arcade',35.,2,0,'foot',S),('R_Ribbed','ribbed-hotel',36.,2,0,'foot',S),
('R_Wrap','wrap-balconies',28.,2,0,'foot',S),('R_StoneTower','stone-tower',84.,2,0,'foot',S),('R_GlassTower','glass-tower',86.,2,0,'foot',S),('R_SlabHotel','slab-hotel',88.,2,0,'foot',S),('R_Office','office',39.,2,0,'foot',S),('R_ShopRow','shop-row',10.5,2,0,'foot',S),
('P_Reader','person-reader',1.72,0,0,'foot',B),('P_Chair','person-chair',1.24,2,0,'foot',B),('P_MatkotA','person-matkot-a',1.74,2,0,'foot',B),('P_MatkotB','person-matkot-b',1.62,2,0,'foot',B),('P_Surfer','person-surfer',1.80,2,0,'foot',B),('P_Watermelon','person-watermelon',1.36,2,0,'foot',B),('P_Guitar','person-guitar',1.34,2,0,'foot',B),('P_Dog','person-dog',1.68,2,0,'foot',B)]
# People of the promenade: walking, talking, sitting, riding, and a few who came to watch.
FOLKS=dict(PhoneWalk=('phone-walk',1.68),DogMan=('dogman',1.80),Stroller=('stroller',1.68),Friends=('friends',1.82),Couple=('couple',1.74),Jogger=('jogger',1.78),Argue=('argue',1.74),BenchWoman=('bench-woman',1.32),BenchMan=('bench-man',1.34),Escooter=('escooter',1.92),Bicycle=('bicycle',1.80),Filming=('filming',2.05),CheerYellow=('cheer-yellow',2.08),ClapBlack=('clap-black',1.80),ShoutGreen=('shout-green',1.62),FistOrange=('fist-orange',1.80),ArmsFolded=('arms-folded',1.72),Falafel=('falafel-eater',1.80),IceCream=('icecream',1.66),Dancers=('dancers',1.90),HandsBack=('hands-back',1.74),Marshal=('marshal',1.74),WallPair=('wall-pair',1.32),DogWalker=('dogwalker',1.70))
STILL=('BenchWoman','BenchMan','WallPair','Escooter','Bicycle','Jogger','DogMan','DogWalker','Stroller','PhoneWalk')
ROWS+=[('P_'+n,f,h,2,0,'foot',B) for n,(f,h) in FOLKS.items()]
want=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [];man={}
for n,f,size,ax,yaw,org,folder in ROWS:
    p=SRC/(f+'.glb')
    if not p.exists(): p=NEW/(f+'.glb')
    if not p.exists(): p=FOLK/(f+'.glb')
    town=not p.exists() or f=='apartment'
    if not p.exists(): p=CITY/(f+'.glb')
    if p.exists(): man[n]=dict(folder=folder,field=.3 if folder==B else .5)
    if n in man and n.startswith('P_'): man[n]['master']='M_Person';man[n]['scalars']=dict(Sway=1.1 if n[2:] in FOLKS and n[2:] not in STILL else 0.)
    if not p.exists() or (want and n not in want) or (not want and (OUT/(n+'.tlv')).exists() and (OUT/('T_%s_C.png'%n)).exists()): continue
    P,N,U=load(p);P,N=place(P,N,yaw)
    if town:
        # The picture stood the building on a display base. Find where the outline narrows to the walls and drop everything under that.
        z=P[...,2].mean(1);lo,hi=P[...,2].min(),P[...,2].max();H=hi-lo;A=np.linalg.norm(np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]),axis=1);up=N[...,2].mean(1)>.9;q=(z-lo)<H*.09;c,e=np.histogram(z[up&q],bins=60,range=(lo,lo+H*.09),weights=A[up&q])
        t=e[int(c.argmax())+1];keep=P[...,2].max(1)>t+H*.004
        if c.max()>.12*np.ptp(P[...,0])*np.ptp(P[...,1]): P,N,U=P[keep],N[keep],U[keep];print('BASE',n,'cut at %.3f of height'%((t-lo)/H))
        else: print('BASE',n,'none')
    b=P.reshape(-1,3);P,N=P*(size/np.ptp(b[:,ax])),N
    b=P.reshape(-1,3);c=(b.min(0)+b.max(0))/2
    if org=='foot': c[2]=b[:,2].min()
    P=P-c
    if town:
        # Footprint of the walls themselves: awnings, tables and balconies may stand proud of it.
        b=P.reshape(-1,3);k=b[(b[:,2]>.35*np.ptp(b[:,2]))&(b[:,2]<.75*np.ptp(b[:,2]))];lo,hi=np.percentile(k[:,:2],1.5,axis=0),np.percentile(k[:,:2],98.5,axis=0);P[...,:2]-=(lo+hi)/2;bf=OUT/'buildings.json';bd=json.loads(bf.read_text()) if bf.exists() else {};bd[n]=[round(float(v),2) for v in(*(hi-lo),size)];bf.write_text(json.dumps(bd));print('SIZE',n,bd[n])
    if n=='Item_Hummus': P=P*[1,1,.72];N=N*[1,1,1/.72];N/=np.linalg.norm(N,axis=-1,keepdims=True)
    write(n,P,N,U);textures(n,4096 if n.startswith('R_') else 2048 if n.startswith(('C_','P_')) else 2048 if folder==B and n!='B_Pigeon' or 'Cart' in n or 'Kiosk' in n or 'Trike' in n else 1024)
# One car body in several colours: same mesh and maps, its own tint.
import shutil
TINT=dict(C_Hatch=dict(Silver=(.52,.54,.57),Blue=(.09,.20,.46),Red=(.50,.035,.03),Black=(.06,.062,.07)),C_Sedan=dict(White=(1.75,1.75,1.72),Sand=(1.05,.90,.70),Navy=(.16,.24,.46)),C_Suv=dict(Wine=(1.7,.42,.38),Green=(.62,.95,.72)))
for a,T in TINT.items():
    if not (OUT/(a+'.tlv')).exists(): continue
    for c,v in T.items():
        n=a+'_'+c
        if not (OUT/(n+'.tlv')).exists(): shutil.copyfile(OUT/(a+'.tlv'),OUT/(n+'.tlv'))
        man[n]=dict(folder=S,field=.5,mats=[dict(tex=a,mi=n,vectors=dict(Tint=v))])
# A striped beach towel.
if not (OUT/'B_Towel.tlv').exists():
    X,Y=.98,.47;q=np.array([[[-X,-Y,.012],[X,-Y,.012],[X,Y,.012]],[[-X,-Y,.012],[X,Y,.012],[-X,Y,.012]]]);write('B_Towel',q,np.tile([0,0,1.],(2,3,1)),np.array([[[0,0],[1,0],[1,1]],[[0,0],[1,1],[0,1]]],float))
    y=np.linspace(0,1,512)[:,None]*np.ones((1,512));k=np.floor(y*9).astype(int)%3;C=np.array([[.80,.82,.80],[.05,.10,.28],[.06,.36,.55]])[k]*(.93+.07*np.random.default_rng(1).random((512,512))[...,None]);save('T_B_Towel_C',C);save('T_B_Towel_O',np.stack([np.ones((512,512)),np.full((512,512),.95),np.zeros((512,512))],-1))
man['B_Towel']=dict(folder=B,field=.5)
m=json.loads((OUT/'manifest.json').read_text())
if (OUT/'C_Hatch.tlv').exists() and any(k.startswith('C_') and k[2].islower() for k in m['parts']): m['parts']={k:v for k,v in m['parts'].items() if not(k.startswith('C_') and k[2].islower())}
m['parts'].update(man);(OUT/'manifest.json').write_text(json.dumps(m,indent=1))
# The matkot ball: blue rubber with a moulded seam.
if not (OUT/'Item_Matkot.tlv').exists():
    a,b=48,96;t,f=np.meshgrid(np.linspace(0,np.pi,a+1),np.linspace(0,2*np.pi,b+1),indexing='ij');V=np.stack([np.sin(t)*np.cos(f),np.sin(t)*np.sin(f),np.cos(t)],-1);W=np.stack([f/(2*np.pi),1-t/np.pi],-1);seam=1-.03*np.exp(-((t-np.pi/2)/.05)**2)
    q=[];u=[];n=[]
    for i,j,k in((0,0,0),):
        c=[(slice(None,-1),slice(None,-1)),(slice(1,None),slice(None,-1)),(slice(1,None),slice(1,None)),(slice(None,-1),slice(1,None))]
        for tri in((0,1,2),(0,2,3)):
            q.append(np.stack([(V*seam[...,None]*.17)[c[x]].reshape(-1,3) for x in tri],1));u.append(np.stack([W[c[x]].reshape(-1,2) for x in tri],1));n.append(np.stack([V[c[x]].reshape(-1,3) for x in tri],1))
    write('Item_Matkot',np.concatenate(q),np.concatenate(n),np.concatenate(u));y=np.linspace(0,1,256)[:,None];s=np.exp(-((y-.5)/.012)**2)*np.ones((1,256));r=np.random.default_rng(2).random((256,256))
    save('T_Item_Matkot_C',np.stack([.05+.02*r+.1*s,.16+.03*r+.15*s,.62+.05*r+.1*s],-1));save('T_Item_Matkot_O',np.stack([np.ones((256,256)),.45+.15*r,np.zeros((256,256))],-1))
m=json.loads((OUT/'manifest.json').read_text());m['parts']['Item_Matkot']=dict(folder=I);(OUT/'manifest.json').write_text(json.dumps(m,indent=1))
