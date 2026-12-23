"""Painted walls: joke billboards as big as the buildings that carry them. Pictures in world/race/source, lettering set here."""
import pathlib
from PIL import Image,ImageDraw
from signs import text,panel,F,M
R=pathlib.Path(__file__).resolve().parents[2];SRC=R/'world/race/source/2026-12-23-murals'
# name, picture, side the words go on, Hebrew, English, small line, colour of words, accent
ROWS=[('Mural_Savta','slipper','l','הכפכף של סבתא',"SAVTA'S SLIPPER",'Has never missed. Not once.','#fff6df','#ffd23f'),
('Mural_Hummus','hummus','r','חומוס טורבו','HUMMUS TURBO','Zero to a nap in nine seconds.','#7a2d12','#c4471d'),
('Mural_Cats','cat','l','היינו פה קודם','WE WERE HERE FIRST','The cats of Tel Aviv','#fff6df','#ffe14d')]
def mural(name,pic,side,heb,eng,small,fg,ac,i):
    im=Image.open(SRC/(pic+'.png')).convert('RGB');w,h=im.size;m=26;im=im.crop((m,m,w-m,h-m)).resize((2048,1152),Image.LANCZOS);d=ImageDraw.Draw(im)
    x,W=(90,900) if side=='l' else (1130,830)
    text(d,heb,(x,190,W,250),fg);text(d,eng,(x,480,W,150),fg);d.rectangle((x+W/2-110,672,x+W/2+110,682),fill=ac);text(d,small,(x+40,712,W-80,64),ac if name!='Mural_Hummus' else fg,'c',M)
    panel(name,im,i)
if __name__=='__main__':
    for i,r in enumerate(ROWS): mural(*r,120+i)
