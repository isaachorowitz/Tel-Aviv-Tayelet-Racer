"""Every sign on the Uman course, lettered with the game's own Rubik. Four signs share a 512 square, because the browser game never shows a bigger one.
Out: world/race/uman/T_Signs<n>.png and signs.json (name: sheet, u0, v0, u1, v1, width over height)."""
import json,pathlib,random
from bidi.algorithm import get_display
from PIL import Image,ImageDraw,ImageFont,ImageFilter
R=pathlib.Path(__file__).resolve().parents[2];OUT=R/'world/race/uman';F=R/'unreal/Content/Survey/Fonts';K=2
def font(w,s): return ImageFont.truetype(str(F/('Rubik%d.ttf'%w)),s,layout_engine=ImageFont.Layout.BASIC)
CARD=((188,146,98),(38,28,22));PAPER=((240,236,222),(22,24,34));RED=((176,30,34),(255,246,226));BLUE=((22,66,140),(255,255,255));GREEN=((24,96,62),(255,244,214));WOOD=((92,58,34),(255,226,160));YELLOW=((246,190,38),(40,24,16));NIGHT=((24,28,62),(255,222,140));PINK=((206,56,104),(255,246,232));STONE=((206,196,176),(66,50,38))
# name, style, lines, sheet group. The groups keep one stretch of the course on as few sheets as possible.
S=[('bus1',CARD,['אומן ישיר','נשאר מקום אחד לחמישה']),('bus2',CARD,['שדה תעופה – אומן','יוצאים כשמתמלא']),('welcome',BLUE,['ברוכים הבאים לאומן']),('street',BLUE,['רחוב פושקינה','вул. Пушкіна']),
('cholent',RED,['צ׳ולנט חם','כל הלילה']),('kugel',WOOD,['קוגל ירושלמי','חתיכה אחרונה, תמיד']),('coffee',GREEN,['קפה ועוגה חינם','תיכנסו, תיכנסו']),('rooms',PAPER,['חדרים להשכרה','14 מיטות, נוף לחדר מדרגות']),
('balcony',PAPER,['מרפסת להשכרה','מגיע עם כביסה']),('hot',PAPER,['יש מים חמים','לפעמים']),('sim',YELLOW,['סים מקומי','מטענים ומתאמים']),('bags',NIGHT,['שמירת מזוודות','גם של מי שאיבד']),
('gate',BLUE,['בידוק ביטחוני']),('gate2',PAPER,['נא להכין דרכון','וחיוך']),('uman',NIGHT,['אומן אומן ראש השנה']),('soup',RED,['מרק עוף','כמו של אמא']),
('scarves',PINK,['צעיפים וכובעים','מחיר מיוחד לישראלים']),('today',CARD,['רק היום!','גם מחר']),('fur',PINK,['כובע חם','לגשם של אוגוסט']),('fruit',GREEN,['תפוחים ודבש','מתוק מתוק']),
('steps',YELLOW,['זהירות, מדרגות']),('lake',WOOD,['האגם','בשקט, ישנים כאן']),('park',GREEN,['פארק סופיה','Софіївка']),('rocks',WOOD,['סלעים חלקים','אוחזים חזק']),
('bridge',STONE,['כל העולם כולו','גשר צר מאוד']),('fear',STONE,['והעיקר','לא לפחד כלל']),('year',NIGHT,['שנה טובה ומתוקה']),('home',CARD,['מונית לשדה התעופה','מחר. אולי.'])]
def paint(style,lines,seed):
    W,H=512*K,128*K;bg,ink=style;r=random.Random(seed);im=Image.new('RGB',(W,H),bg);d=ImageDraw.Draw(im)
    if style in(CARD,PAPER,WOOD,STONE):   # fibres, creases or grain
        for _ in range(420 if style is not PAPER else 90):
            y=r.randrange(H);x=r.randrange(W);n=r.randrange(40,W//2);k=r.choice((-14,-8,8,12));d.line([(x,y),(x+n,y+r.randrange(-2,3))],fill=tuple(max(0,min(255,c+k)) for c in bg),width=r.randrange(1,3))
    if style is CARD: d.rectangle([W*.02,0,W*.10,H],fill=tuple(c+16 for c in bg));d.rectangle([W*.93,0,W*.985,H],fill=tuple(c-12 for c in bg))
    if style not in(CARD,PAPER): d.rounded_rectangle([7*K,7*K,W-7*K,H-7*K],10*K,outline=ink,width=3*K)
    big=len(lines)==1;room=W*(.80 if style is CARD else .90)
    for i,t in enumerate(lines):
        t=get_display(t,base_dir='R' if any('\u0590'<=c<='\u05ff' for c in t) else 'L');pair=lines in(['כל העולם כולו','גשר צר מאוד'],['והעיקר','לא לפחד כלל'])
        s=(88 if big else 56 if pair else (62 if i==0 else 36))*K
        while font(760,s).getlength(t)>room: s-=1
        f=font(760 if i==0 or big or pair else 620,s);y=H*(.5 if big else (.29 if pair else .34) if i==0 else (.73 if pair else .77));m=Image.new('L',(W,H),0);ImageDraw.Draw(m).text((W/2,y),t,font=f,fill=255,anchor='mm')
        if style in(CARD,PAPER): m=m.rotate(r.uniform(-1.1,1.1),resample=Image.BICUBIC)
        im.paste(Image.new('RGB',(W,H),ink if not(style is PAPER and i==1) else (170,28,34)),(0,0),m)
    if style in(CARD,PAPER):
        for x,y in((W*.03,H*.12),(W*.97,H*.12)): d=ImageDraw.Draw(im);d.rectangle([x-16*K,y-7*K,x+16*K,y+7*K],fill=(214,206,170))
    return im.resize((512,128),Image.LANCZOS)
if __name__=='__main__':
    OUT.mkdir(parents=True,exist_ok=True);J={}
    for a in range(0,len(S),4):
        sh=Image.new('RGB',(512,512))
        for i,(n,st,l) in enumerate(S[a:a+4]): sh.paste(paint(st,l,a+i),(0,128*i));e=2/512;J[n]=['Signs%d'%(a//4),0,i*.25+e,1,i*.25+.25-e]
        sh.save(OUT/('T_Signs%d.png'%(a//4)))
    (OUT/'signs.json').write_text(json.dumps(J));print(len(S),'signs')
