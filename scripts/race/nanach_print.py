"""Everything that is lettered: one sheet of stickers, graffiti, banners and signs, and the strip that goes round the kippah.
Usage: nanach_print.py <folder with the Rubik graffiti fonts>. Out: T_NaNachPrint_C.png, T_NaNachBand.png and nanach_prints.json in world/race/art.
All Hebrew is set in real fonts and turned to reading order here, because the browser build cannot shape it."""
import sys,json,pathlib,numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageChops
from scipy.ndimage import uniform_filter
from concurrent.futures import ThreadPoolExecutor
R=pathlib.Path(__file__).resolve().parents[2];OUT=R/'world/race/art';IN=pathlib.Path(sys.argv[1]);UI=R/'unreal/Content/Survey/Fonts'
BOLD,MED=str(UI/'Rubik760.ttf'),str(UI/'Rubik620.ttf');WET,SPRAY,BUBBLE=(str(IN/('Rubik%s.ttf'%n)) for n in('WetPaint','SprayPaint','Bubbles'));ARAB='/System/Library/Fonts/Supplemental/Arial Bold.ttf'
WORDS=['נ','נח','נחמ','נחמן','מאומן'];PHRASE=' '.join(WORDS)
HUE=['#ff3b30','#ff9500','#22b14c','#1677ff','#b026ff']      # one colour for each part of the phrase, on the van, the notes and the screen alike
Z=2                                                          # drawn at twice the size, then brought down
heb=lambda s:any('\u0590'<=c<='\u05ff' for c in s)
def vis(s): return ' '.join(w[::-1] if heb(w) else w for w in reversed(s.split(' '))) if heb(s) else s
def fit(s,w,h,font,sw=0):
    z=int(h*1.6)
    while z>8:
        f=ImageFont.truetype(font,z);b=f.getbbox(s,stroke_width=int(sw*z))
        if b[2]-b[0]<=w and b[3]-b[1]<=h: return f,b,int(sw*z)
        z=int(z*.97)
def ink(size,s,box,font=BOLD,sw=0,al='c'):
    """A mask with one line of text fitted into the box."""
    m=Image.new('L',size,0);x,y,w,h=box;s=vis(s);f,b,k=fit(s,w,h,font,sw);tw=b[2]-b[0];X=x+(w-tw)/2 if al=='c' else x if al=='l' else x+w-tw
    ImageDraw.Draw(m).text((X-b[0],y+(h-b[3]+b[1])/2-b[1]),s,font=f,fill=255,stroke_width=k);return m
def words(size,box,font=BOLD,sw=0):
    """The phrase, one mask for each word, right to left."""
    x,y,w,h=box;f,b,k=fit(vis(PHRASE),w,h,font,sw);gap=f.getlength(' ')*.8;ws=[f.getlength(v[::-1]) for v in WORDS];X=x+(w+sum(ws)+gap*4)/2;top=y+(h-b[3]+b[1])/2-b[1];out=[]
    for v,l in zip(WORDS,ws):
        m=Image.new('L',size,0);X-=l;ImageDraw.Draw(m).text((X,top),v[::-1],font=f,fill=255,stroke_width=k);X-=gap;out.append(m)
    return out
def grow(m,n):
    for _ in range(n//4): m=m.filter(ImageFilter.MaxFilter(9))
    return m
def lay(im,m,col,dx=0,dy=0):
    if dx or dy: m=ImageChops.offset(m,dx,dy)
    im.alpha_composite(Image.composite(Image.new('RGBA',im.size,col),Image.new('RGBA',im.size,(0,0,0,0)),m))
def either(ms):
    a=ms[0]
    for b in ms[1:]: a=ImageChops.lighter(a,b)
    return a
def fade(size,a,b):
    a,b=(np.array([int(c[i:i+2],16) for i in(1,3,5)],float) for c in(a,b));t=np.linspace(0,1,size[1])[:,None,None];p=np.broadcast_to(a*(1-t)+b*t,(size[1],size[0],3)).astype('u1');return Image.fromarray(p).convert('RGBA')
def new(w,h): return Image.new('RGBA',(w*Z,h*Z),(0,0,0,0))
def van(w,h):
    im=new(w,h);ws=words(im.size,(60,44,w*Z-120,h*Z-100));all_=either(ws)
    for i in range(18,0,-2): lay(im,grow(all_,16),'#0b1f4d',i//2,i)
    lay(im,grow(all_,16),'#ffffff')
    for m,c in zip(ws,HUE): lay(im,m,c);lay(im,ImageChops.multiply(m,ImageChops.invert(ImageChops.offset(m,0,7))),(255,255,255,150))
    return im
def spray(w,h,text,font,col,seed,halo=1.):
    """Paint from a can: a soft cloud of specks round letters that are not quite even."""
    im=new(w,h);m=ink(im.size,text,(50,30,w*Z-100,h*Z-70),font);r=np.random.default_rng(seed);soft=np.asarray(m.filter(ImageFilter.GaussianBlur(16)),float)/255
    speck=((r.random(soft.shape)<soft**1.3*.30*halo)*255).astype('u1');speck=Image.fromarray(speck).filter(ImageFilter.MaxFilter(3));lay(im,speck,col)
    n=Image.fromarray((r.random((h//12+2,w//12+2))*255).astype('u1')).resize(im.size,3);body=np.asarray(m,float)*(.86+.14*np.asarray(n)/255);lay(im,Image.fromarray(body.astype('u1')),col);return im
def bubble(w,h,a,b,edge):
    im=new(w,h);m=ink(im.size,PHRASE,(56,40,w*Z-112,h*Z-100),BUBBLE)
    for i in range(14,0,-2): lay(im,grow(m,12),edge,-i//2,i)
    lay(im,grow(m,20),'#ffffff');lay(im,grow(m,8),edge);f=fade(im.size,a,b);im.paste(f,(0,0),m);hi=ImageChops.multiply(m,ImageChops.invert(ImageChops.offset(m,6,10)));lay(im,hi,(255,255,255,120));return im
def card(w,h,bg,edge=None,r=26,pad=6):
    im=new(w,h);d=ImageDraw.Draw(im);b=(pad*Z,pad*Z,(w-pad)*Z,(h-pad)*Z);d.rounded_rectangle(b,r*Z,'#ffffff');k=9*Z;d.rounded_rectangle((b[0]+k,b[1]+k,b[2]-k,b[3]-k),(r-7)*Z,bg)
    if edge: d.rounded_rectangle((b[0]+k*2,b[1]+k*2,b[2]-k*2,b[3]-k*2),(r-13)*Z,outline=edge,width=4*Z)
    return im
def sticker(w,h,bg,rows,edge=None):
    im=card(w,h,bg,edge);y=34*Z;H=h*Z-68*Z;S=sum(k for _,_,k in rows)
    for t,c,k in rows: q=H*k/S;lay(im,ink(im.size,t,(44*Z,y+q*.05,(w-88)*Z,q*.88)),c);y+=q
    return im
def phrase(w,h):
    im=card(w,h,'#ffffff','#1677ff')
    for m,c in zip(words(im.size,(44*Z,40*Z,(w-88)*Z,(h-80)*Z)),HUE): lay(im,m,c)
    return im
def smile(n):
    """A round yellow face with a big white kippah and curls. It asks for one thing."""
    im=new(n,n);d=ImageDraw.Draw(im);u=n*Z/512.;e=lambda x,y,rx,ry,**k:d.ellipse(((x-rx)*u,(y-ry)*u,(x+rx)*u,(y+ry)*u),**k);w=int(9*u);K='#20242e'
    e(256,256,250,250,fill='#ffffff');e(256,256,236,236,fill='#1677ff')
    for s in(-1,1):
        for i in range(5): e(256+s*(150+(i%2)*9),236+i*27,20-i*1.4,19-i,fill='#c8641e',outline=K,width=int(6*u))
    e(256,262,150,146,fill='#ffd21f',outline=K,width=w)
    d.pieslice((106*u,66*u,406*u,366*u),187,353,fill='#ffffff',outline=K,width=w);d.rounded_rectangle((100*u,176*u,412*u,226*u),20*u,fill='#ffffff',outline=K,width=w)
    for m,c in zip(words(im.size,(116*u,183*u,280*u,36*u)),HUE): lay(im,m,c)
    for x in(200,312): d.arc(((x-30)*u,252*u,(x+30)*u,300*u),195,345,fill=K,width=int(13*u))
    d.chord((176*u,262*u,336*u,390*u),8,172,fill='#ffffff',outline=K,width=w)
    a=ink(im.size,'חייך!',(120*u,404*u,272*u,68*u));lay(im,grow(a,8),K);lay(im,a,'#ffffff');return im
def flyer(w,h):
    im=card(w,h,'#fff3b0','#ff3b30',14,3);s=smile(300).resize((230*Z,230*Z),1);im.alpha_composite(s,((w-230)//2*Z,34*Z))
    for t,y,k,c in(('צדיק, חייך!',276,74,'#d0021b'),('מצוה גדולה',352,48,'#0b1f4d'),('להיות בשמחה',402,48,'#0b1f4d')): lay(im,ink(im.size,t,(30*Z,y*Z,(w-60)*Z,k*Z)),c)
    return im
def banner(w,h):
    """Sheet cloth between two poles, painted by hand on somebody's floor."""
    im=new(w,h);d=ImageDraw.Draw(im);W,H=im.size;x=np.linspace(0,1,60);top=[(t*W,H*.05+H*.05*np.sin(t*np.pi)) for t in x];bot=[(t*W,H*.92+H*.05*np.sin(t*np.pi*3)) for t in x[::-1]];d.polygon(top+bot,fill='#f7f4ea')
    lay(im,ink(im.size,'כל העולם כולו גשר צר מאד',(120,H*.15,W-240,H*.46)),'#0b4fc4');lay(im,ink(im.size,'והעיקר לא לפחד כלל!',(W*.25,H*.64,W*.5,H*.24)),'#d0021b')
    a=np.asarray(im).astype(float);r=np.random.default_rng(4);n=np.asarray(Image.fromarray((r.random((4,50))*255).astype('u1')).resize((W,H),3))/255.;a[...,:3]*=(.88+.12*n)[...,None];return Image.fromarray(a.astype('u1'))
def sign(w,h):
    """A Tel Aviv street sign: blue enamel, three languages."""
    im=new(w,h);d=ImageDraw.Draw(im);d.rounded_rectangle((0,0,w*Z-1,h*Z-1),16*Z,'#ffffff');d.rounded_rectangle((7*Z,7*Z,(w-7)*Z,(h-7)*Z),11*Z,'#0a3f9c')
    lay(im,ink(im.size,'רחוב השמחה',(40*Z,22*Z,(w-80)*Z,92*Z)),'#ffffff')
    import arabic_reshaper;from bidi.algorithm import get_display
    a=get_display(arabic_reshaper.reshape('شارع هسمحا'));f=ImageFont.truetype(ARAB,50*Z);b=f.getbbox(a);d.text((w*Z/2-(b[2]+b[0])/2,104*Z),a,font=f,fill='#ffffff');lay(im,ink(im.size,'HaSimcha St.',(40*Z,172*Z,(w-80)*Z,36*Z),MED),'#ffffff');return im
def cardboard(w,h):
    im=new(w,h);d=ImageDraw.Draw(im);r=np.random.default_rng(9);p=[(6,10),(w*.5,4),(w-8,12),(w-4,h*.5),(w-12,h-8),(w*.4,h-4),(8,h-12)];d.polygon([(x*Z,y*Z) for x,y in p],fill='#b98a56')
    a=np.asarray(im).astype(float);a[...,:3]*=(.94+.06*np.sin(np.arange(w*Z)*.55))[None,:,None];im=Image.fromarray(a.astype('u1'))
    lay(im,ink(im.size,'אומן',(40*Z,18*Z,(w-80)*Z,112*Z),WET),'#1b1b1b');lay(im,ink(im.size,'רק 1,900 ק״מ',(40*Z,136*Z,(w-80)*Z,74*Z)),'#1b1b1b');return im
def word(w,h,s):
    """One part of the phrase in white, to be coloured by whoever shows it."""
    im=new(w,h);lay(im,ink(im.size,s,(10*Z,(h-84)//2*Z,(w-20)*Z,84*Z)),'#ffffff');return im
SHEET=[('Van',0,0,2048,300,van),('Wet',0,300,1400,260,lambda w,h:spray(w,h,PHRASE,WET,'#14151a',1,.25)),('Joy',1404,300,640,260,lambda w,h:spray(w,h,'רק בשמחה',SPRAY,'#d0021b',2)),
('Bubble',0,560,1400,280,lambda w,h:bubble(w,h,'#ff4fa3','#ffb300','#2a1046')),('Good',1404,560,640,280,lambda w,h:spray(w,h,'הכל לטובה',SPRAY,'#1250d6',3)),('Bridge',0,840,2048,240,banner),
('Phrase',0,1084,680,212,phrase),('Despair',684,1084,680,212,lambda w,h:sticker(w,h,'#ffd21f',[('אין שום יאוש',"#111522",1.2),('בעולם כלל!','#d0021b',1)])),('Mitzvah',1368,1084,680,212,lambda w,h:sticker(w,h,'#0b4fc4',[('מצוה גדולה להיות','#ffffff',1),('בשמחה תמיד','#ffd21f',1.2)])),
('Smile',0,1300,512,512,lambda w,h:smile(w)),('Flyer',516,1300,360,512,flyer)]+[('Word%d'%i,884+i*232,1300,230,186,(lambda s:lambda w,h:word(w,h,s))(s)) for i,s in enumerate(WORDS)]+[
('Uman',884,1490,680,212,lambda w,h:sticker(w,h,'#ffffff',[('אומן, אומן','#0b4fc4',1.1),('ראש השנה!','#d0021b',1)],'#0b4fc4')),('Sign',0,1816,900,228,sign),('Card',904,1816,470,228,cardboard),('Alley',1380,1720,664,324,lambda w,h:bubble2(w,h))]
def bubble2(w,h):
    im=new(w,h);a=ink(im.size,'נ נח נחמ',(40,30,w*Z-80,h*Z*.42),BUBBLE);b=ink(im.size,'נחמן מאומן',(40,h*Z*.48,w*Z-80,h*Z*.42),BUBBLE);m=ImageChops.lighter(a,b)
    for i in range(12,0,-2): lay(im,grow(m,12),'#06324a',-i//2,i)
    lay(im,grow(m,16),'#ffffff');lay(im,grow(m,8),'#06324a');im.paste(fade(im.size,'#7df9ff','#0a84ff'),(0,0),m);return im
def main():
    A=np.zeros((2048,2048,4),'u1');rects={}
    with ThreadPoolExecutor(4) as ex: drawn=list(ex.map(lambda q:q[5](q[3],q[4]).resize((q[3],q[4]),Image.LANCZOS),SHEET))
    for (n,x,y,w,h,f),im in zip(SHEET,drawn):
        a=np.asarray(im).copy()
        # Under the clear parts goes the nearest colour, so that small mips do not pick up a dark rim.
        im=Image.fromarray(a);p=np.asarray(im).astype(float);k=p[...,3:]/255;c=p[...,:3]*k
        for s in(3,9,27):
            q=uniform_filter(c,(2*s+1,2*s+1,1));o=uniform_filter(k,(2*s+1,2*s+1,1))
            hole=(p[...,3:]<8)&(o>1e-3);p[...,:3]=np.where(hole&(p[...,:3].sum(-1,keepdims=True)==0),q/np.maximum(o,1e-3),p[...,:3])
        A[y:y+h,x:x+w]=p.clip(0,255).astype('u1');rects[n]=[x,y,w,h]
    Image.fromarray(A).save(OUT/'T_NaNachPrint_C.png')
    W,H=5400,256;b=Image.new('RGBA',(W,H),'#f6f4ee');n=3      # drawn at the shape it has on the head, then squeezed into the strip
    for i in range(n):
        for m in words(b.size,(i*W//n+40,38,W//n-80,H-76)): lay(b,m,'#123c9c')
    d=ImageDraw.Draw(b)
    for y in(10,H-20): d.rectangle((0,y,W,y+10),fill='#2f6fe0')
    b=b.resize((2048,256),Image.LANCZOS)
    b.convert('RGB').save(OUT/'T_NaNachBand.png');(OUT/'nanach_prints.json').write_text(json.dumps(rects));print('PRINTS',len(rects))
main()
