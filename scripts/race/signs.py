"""Painted panels: the arches over the course and the joke sponsor boards. Original brands only."""
import json,pathlib,numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter,features
R=pathlib.Path(__file__).resolve().parents[2];OUT=R/'world/race/art';F=str(R/'unreal/Content/Survey/Fonts/Rubik760.ttf');M=str(R/'unreal/Content/Survey/Fonts/Rubik620.ttf')
RAQM=features.check('raqm')
def he(s): return any('\u0590'<=c<='\u05ff' for c in s)
def vis(s):
    """Visual order for one line of Hebrew with embedded numbers or Latin words."""
    if RAQM or not he(s): return s
    out=[]
    for w in reversed(s.split(' ')): out.append(w[::-1] if he(w) else w)
    return ' '.join(out)
def fit(d,s,w,h,font=F):
    z=h
    while z>8:
        f=ImageFont.truetype(font,int(z));b=d.textbbox((0,0),vis(s),font=f)
        if b[2]-b[0]<=w and b[3]-b[1]<=h: return f,b
        z*=.96
def text(d,s,box,col,al='c',font=F):
    x,y,w,h=box;f,b=fit(d,s,w,h,font);tw,th=b[2]-b[0],b[3]-b[1];X=x+(w-tw)/2 if al=='c' else x if al=='l' else x+w-tw
    d.text((X-b[0],y+(h-th)/2-b[1]),vis(s),font=f,fill=col)
def weather(im,seed):
    """Vinyl never prints perfectly flat: faint banding, dust at the bottom, a few scuffs."""
    a=np.asarray(im).astype(float);h,w=a.shape[:2];r=np.random.default_rng(seed);n=Image.fromarray((r.random((h//16+1,w//16+1))*255).astype('u1')).resize((w,h),3);n=np.asarray(n)/255.
    a*=(.93+.07*n)[...,None];y=np.linspace(0,1,h)[:,None];dust=np.clip((y-.72)*1.6,0,1)*(.25+.5*n);a=a*(1-dust[...,None]*.35)+np.array([176,160,132])*dust[...,None]*.35
    return Image.fromarray(a.clip(0,255).astype('u1'))
def panel(name,im,seed): weather(im,seed).save(OUT/('T_%s_C.png'%name))
def arch(name,heb,eng,bg,fg,ac,i,check=False):
    W,H=2560,320;im=Image.new('RGB',(W,H),bg);d=ImageDraw.Draw(im)
    if check:
        q=40
        for y in range(0,H//q+1):
            for x in list(range(0,10))+list(range(W//q-10,W//q+1)):
                if (x+y)%2==0: d.rectangle((x*q,y*q,x*q+q-1,y*q+q-1),fill=fg)
        x0,x1=440,W-440
    else:
        for k in range(7): x=-60+k*66;d.polygon([(x,H),(x+34,H),(x+34+H*.5,0),(x+H*.5,0)],fill=ac);x=W-x;d.polygon([(x,H),(x-34,H),(x-34-H*.5,0),(x-H*.5,0)],fill=ac)
        x0,x1=470,W-470
    w=(x1-x0)//2-30;text(d,eng,(x0,60,w,200),fg);text(d,heb,(x0+w+60,60,w,200),fg);d.rectangle((x0+w+26,70,x0+w+34,250),fill=ac)
    panel(name,im,i)
def board(name,heb,eng,small,bg,fg,ac,i):
    W,H=1536,512;im=Image.new('RGB',(W,H),bg);d=ImageDraw.Draw(im);d.ellipse((W-280,-210,W+190,235),fill=ac);d.rectangle((0,H-104,W,H),fill=ac)
    text(d,heb,(60,34,W-420,180),fg,'l');text(d,eng,(60,232,W-330,150),fg,'l');L=sum(int(ac[k:k+2],16)*w for k,w in((1,.3),(3,.59),(5,.11)));text(d,small,(60,H-84,W-120,62),'#15181f' if L>120 else '#ffffff','l',M)
    im.save('/tmp/board.png');panel(name,im,i)
ARCH=[('Arch_Start','טיילת תל אביב','TAYELET RACER','#0b57c4','#ffffff','#5bc8ff',1),('Arch_Gordon','חוף גורדון','GORDON BEACH','#ffffff','#0b3c8c','#26a9e0',2),('Arch_Frishman','חוף פרישמן','FRISHMAN BEACH','#ff7a2f','#ffffff','#ffc24b',3),
('Arch_Bograshov','חוף בוגרשוב','BOGRASHOV BEACH','#12a594','#ffffff','#8ff0dc',4),('Arch_Jerusalem','חוף ירושלים','JERUSALEM BEACH','#f4c430','#1f2430','#ffffff',5),('Arch_Banana','חוף בננה','BANANA BEACH','#e84a72','#ffffff','#ffd23f',6),
('Arch_Clore',"פארק צ'רלס קלור",'CHARLES CLORE PARK','#2f7d3b','#ffffff','#b7e26a',7)]
BOARD=[('Board_Hummus','חומוס טורבו','HUMMUS TURBO','Wipe responsibly.','#f3e2bd','#5b3512','#b5461f'),('Board_Limonana','לימונענע 98 אוקטן','LIMONANA 98','Premium unleaded mint.','#1f9d55','#fffbe6','#ffe14d'),
('Board_Savta','הכפכף של סבתא',"SAVTA'S SLIPPER",'Has never missed. Not once.','#ffd9e6','#8d1547','#2ab7b0'),('Board_Matkot','ליגת המטקות','MATKOT LEAGUE','Plok. Plok. Plok. Plok.','#ffffff','#d2202f','#1565c0'),
('Board_Motti','הפלאפל של מוטי',"MOTTI'S FALAFEL",'Zero to a hundred in one pita.','#fff1d6','#7a3b0e','#3b8f3a'),('Board_Avi','הג׳ל של אבי','GEL BY AVI','Aerodynamically tested hair.','#4b1d8f','#ffffff','#ff9f1c'),
('Board_Dudu','דודו דוט איי אוי','DUDU.IO','No product. Huge valuation.','#101828','#e6f0ff','#7c5cff'),('Board_Shuki','צא מהמים!','GET OUT OF THE WATER','Shuki, lifeguard, tower 3','#ff5a1f','#ffffff','#ffd400'),
('Board_Cats','היינו פה קודם','WE WERE HERE FIRST','The cats of Tel Aviv.','#ffb347','#2b1a0d','#2b1a0d'),('Board_Kobi','עוד דקה אני שם','ONE MINUTE AWAY','Kobi Express','#a4d233','#1c2b05','#ff6b1a'),
('Board_Parking','חניה? בהצלחה','PARKING? GOOD LUCK','Residents only. Residents also no.','#1565c0','#ffffff','#e53935'),('Board_Yalla','יאללה כבר!','YALLA, ALREADY!','Everyone behind you, always.','#e53935','#ffffff','#ffe14d')]
TOTEM=[('Totem_Gordon','חוף גורדון','Gordon Beach','شاطئ جوردون'),('Totem_Frishman','חוף פרישמן','Frishman Beach','شاطئ فريشمان'),('Totem_Bograshov','חוף בוגרשוב','Bograshov Beach','شاطئ بوغراشوف'),('Totem_Jerusalem','חוף ירושלים','Jerusalem Beach','شاطئ القدس'),
('Totem_Geula','חוף גאולה','Geula Beach','شاطئ غئولا'),('Totem_Banana','חוף בננה','Banana Beach','شاطئ بنانا'),('Totem_Clore',"פארק צ'רלס קלור",'Charles Clore Park','حديقة تشارلز كلور')]
def totem(name,heb,eng,ar,i):
    W,H=512,1636;im=Image.new('RGB',(W,H),'#1f2a3d');d=ImageDraw.Draw(im);AR='/System/Library/Fonts/Supplemental/Arial Bold.ttf'
    text(d,heb,(44,120,W-88,92),'#f4f4ef','r');text(d,eng,(44,250,W-88,64),'#f4f4ef','l');f=ImageFont.truetype(AR,60)
    import arabic_reshaper;from bidi.algorithm import get_display
    ar=get_display(arabic_reshaper.reshape(ar));b=d.textbbox((0,0),ar,font=f);d.text((W-44-b[2],350),ar,font=f,fill='#f4f4ef')
    d.line((44,470,W-44,470),fill='#53617a',width=3);d.polygon([(250,560),(110,700),(180,700),(180,860),(320,860),(320,700),(390,700)],fill='#ffc72e')
    for k,(a,b_) in enumerate((('מלתחות','Showers'),('מציל','Lifeguard'),('מים','Water'))):
        y=950+k*120;text(d,a,(260,y,W-304,44),'#c9d2e0','r',M);text(d,b_,(44,y+4,190,38),'#c9d2e0','l',M);d.line((44,y+78,W-44,y+78),fill='#36435a',width=2)
    panel(name,im,i)
BANNER=[('Banner_Yalla','יאללה יאללה יאללה','','#ff5a36','#fff6df','#ffc24b'),('Banner_Tayelet','טיילת תל אביב','TAYELET RACER','#0d6f86','#fff6df','#35c4bd'),('Banner_Sababa','סבבה','SABABA','#f6c33b','#173a4a','#ff7a2f'),('Banner_Balagan','איזה בלגן','WHAT A BALAGAN','#15323f','#fff6df','#ff5a36')]
def banner(name,heb,eng,bg,fg,ac,i):
    """Six metres of printed vinyl, cut into three two metre lengths."""
    W,H=3072,440;im=Image.new('RGB',(W,H),bg);d=ImageDraw.Draw(im)
    x=np.arange(0,W+1,8)
    for k in range(3): y=H-46-k*26+13*np.sin(x*2*np.pi/512+k*.9);d.line([(float(a),float(b)) for a,b in zip(x,y)],fill=(ac,fg,ac)[k] if k!=1 else fg,width=11)
    if eng: text(d,heb,(110,50,W//2-190,220),fg);text(d,eng,(W//2+80,70,W//2-190,180),fg)
    else: text(d,heb,(200,46,W-400,240),fg)
    for u in range(6): d.ellipse((u*W//6+W//12-9,14,u*W//6+W//12+9,32),fill='#b9bec2')
    im=im.resize((2048,296));panel(name,im,i)
FLOOR=[('Floor_Gordon','גורדון','GORDON'),('Floor_Frishman','פרישמן','FRISHMAN'),('Floor_Bograshov','בוגרשוב','BOGRASHOV'),('Floor_Jerusalem','ירושלים','JERUSALEM'),('Floor_Banana','בננה','BANANA'),('Floor_Clore',"צ'רלס קלור",'CLORE PARK')]
def floor(name,heb,eng):
    """White road paint, used as a mask."""
    W,H=2048,1024;im=Image.new('RGB',(W,H),'#000');d=ImageDraw.Draw(im);text(d,heb,(60,50,W-120,520),'#fff');text(d,eng,(200,640,W-400,300),'#fff');im.save(OUT/('T_%s_C.png'%name))
if __name__=='__main__':
    for a in FLOOR: floor(*a)
    for i,b in enumerate(BANNER): banner(*b,80+i)
    if '--banners' in __import__('sys').argv: raise SystemExit()
    for i,t in enumerate(TOTEM): totem(*t,60+i)
    if '--totems' in __import__('sys').argv: raise SystemExit(print('raqm',RAQM))
    for a in ARCH: arch(*a)
    arch('Arch_Finish','סיום','FINISH','#ffffff','#15181f','#15181f',8,True)
    for i,b in enumerate(BOARD): board(*b,20+i)
    ims=[Image.open(OUT/('T_%s_C.png'%a[0])).resize((960,120)) for a in ARCH]+[Image.open(OUT/'T_Arch_Finish_C.png').resize((960,120))]
    S=Image.new('RGB',(1920,480+3*160),'#888')
    for i,m in enumerate(ims): S.paste(m,(i%2*960,i//2*120))
    for i,b in enumerate(BOARD): S.paste(Image.open(OUT/('T_%s_C.png'%b[0])).resize((480,160)),(i%4*480,480+i//4*160))
    S.save(pathlib.Path.home()/'Cleanup/Tel-Aviv-Tayelet-Racer/2026-12-23-looks/signs.png');print('raqm',RAQM)
