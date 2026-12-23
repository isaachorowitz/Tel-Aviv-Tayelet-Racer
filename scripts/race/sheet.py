"""sheet.py <glob> <out.jpg> [columns] [width]: contact sheet of captures, name on each."""
import sys,glob
from PIL import Image,ImageDraw
F=sorted(glob.glob(sys.argv[1]));C=int(sys.argv[3]) if len(sys.argv)>3 else 4;W=int(sys.argv[4]) if len(sys.argv)>4 else 640
T=[Image.open(f).convert('RGB') for f in F];H=round(W*T[0].height/T[0].width);S=Image.new('RGB',(C*W,H*-(-len(T)//C)))
for i,(f,t) in enumerate(zip(F,T)):
    S.paste(t.resize((W,H),Image.LANCZOS),(i%C*W,i//C*H));ImageDraw.Draw(S).text((i%C*W+6,i//C*H+4),f.split('/')[-1][:-4],fill=(255,255,0))
S.save(sys.argv[2],quality=88);print(S.size,len(T))
