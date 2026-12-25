"""Blender mesh workshop. Run blender -b -t 4 -noaudio --python-exit-code 1 -P .../kit.py.
Meshes use metres with +X along the road, +Y right. Front of a shop faces -Y.
Blender triangulates the authored surfaces before export. No binary assets needed.
"""
from math import sin, cos, pi, tau
from pathlib import Path
import bpy
from mathutils import Vector

out = Path(__file__).resolve().parents[3] / 'unreal/Source/TayeletRacer/Race/CityKit.h'
verts, faces, colors, library = [], [], [], []
cream, stone, shade, ivory = 0xE6C393, 0xC79A70, 0x92664B, 0xFFF0C9
ink, teal, blue, gold = 0x233347, 0x137881, 0x1559A3, 0xF8AC29
rose, mint, orange, pine = 0xE64858, 0x64E7CB, 0xF47D39, 0x296548


def face(color, *points, back=False):
    i = len(verts)
    verts.extend(points)
    faces.append(tuple(range(i,len(verts))))
    colors.append(color)
    if back:
        faces.append(faces[-1][::-1])
        colors.append(color)


def loft(c, rings, caps=True):
    if caps:
        face(c, *rings[0][::-1])
        face(c, *rings[-1])
    for a,b in zip(rings,rings[1:]):
        for i in range(len(a)):
            face(c, a[i-1], a[i], b[i], b[i-1])


def box(c,x,y,z,w,d,h):
    loft(c,[[(x+a*w/2,y+b*d/2,k) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
            for k in (z,z+h)])


def lathe(c,x,y,profile,n=12):
    loft(c,[[(x+r*cos(i*tau/n), y+r*sin(i*tau/n), z) for i in range(n)] for z,r in profile])


def beam(c,p,q,width):
    a,b = Vector(p),Vector(q)
    u = (b-a).normalized()
    v = u.orthogonal().normalized()*width*.5
    w = u.cross(v)
    loft(c,[[tuple(o+i*v+j*w) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))] for o in (a,b)])


def save(name):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    mesh.calc_loop_triangles()
    points, triangles = {}, []
    for tri in mesh.loop_triangles:
        ids = []
        for idx in tri.vertices:
            p = tuple(round(x*100) for x in mesh.vertices[idx].co)
            assert all(-32768 <= x <= 32767 for x in p)
            ids.append(points.setdefault(p,len(points)))
        if len(set(ids)) == 3:
            triangles.append((*ids, colors[tri.polygon_index]))
    library.append((name,points,triangles))
    print(name,len(points),len(triangles))
    verts.clear()
    faces.clear()
    colors.clear()


def cap(x,y,z,r,c):
    lathe(c,x,y,[(z+r*sin(i*pi/16), max(.04,r*cos(i*pi/16))) for i in range(9)],24)


# Wall panels lie in a vertical plane. U increases to the right when seen
# from outside. Keep the relief separate from the wall at centimetre precision.
def panel(c,a,d,points):
    face(c,*[(d*cos(a)-u*sin(a),d*sin(a)+u*cos(a),z) for u,z in points])


def rect(c,a,d,u,z,w,h):
    panel(c,a,d,[(u-w/2,z),(u+w/2,z),(u+w/2,z+h),(u-w/2,z+h)])


def light(c,a,d,u,z,r,h,rise):
    panel(c,a,d,[(u-r,z),(u+r,z)]+[(u+r*cos(j*pi/8),z+h+rise*sin(j*pi/8))
                                      for j in range(9)])


def disc(c,a,d,u,z,r,n=10):
    panel(c,a,d,[(u+r*cos(j*tau/n),z+r*sin(j*tau/n)) for j in range(n)])


def band(c,z,r,h,n):
    # Open-backed cornice with sloped drip edge.
    rings=[[(w*cos(j*tau/n),w*sin(j*tau/n),k) for j in range(n)]
           for k,w in ((z,r-.36),(z+h*.35,r),(z+h,r),(z+h,r-.36))]
    loft(c,rings,False)


# Glazed octagon. The seven bays on each wall sit below a lapis frieze.
lapis,glaze,tile=0x164588,0x15869C,0x99DFDB
lathe(0xE2D6BA,0,0,[(-8,20),(5.8,20)],8)
lathe(lapis,0,0,[(5.8,20),(12,20)],8)
for z,c,h in ((.1,ivory,.45),(5.42,ivory,.45),(9.95,glaze,.36),(11.35,tile,.25),(11.65,0x486775,.48)):
    band(c,z,20.28,h,8)
for i in range(8):
    a=(i+.5)*tau/8
    for j in range(-3,4):
        u=j*2.13
        rect(0xB7A88F,a,18.52,u,.74,1.92,4.46)
        rect(0xF5E8D1,a,18.56,u,.9,1.71,4.12)
        light(tile,a,18.53,u,6.03,.94,2.42,1.29)
        light(glaze,a,18.57,u,6.14,.83,2.28,1.16)
        light(0x0C3152 if abs(j)<3 else lapis,a,18.61,u,6.36,.53,1.94,.9)
        rect(tile,a,18.65,u,6.36,.09,2.56)
        rect(tile,a,18.65,u,7.72,1.06,.09)
        panel(0xE5D591,a,18.53,[(u-.69,10.82),(u,10.47),(u+.69,10.82),(u,11.17)])
        disc(lapis,a,18.57,u,10.82,.22,6)
    if i%2==0:
        light(cream,a,18.64,0,0,2.19,3.68,1.8)
        light(ink,a,18.68,0,0,1.65,3.48,1.56)
        rect(0xB6864D,a,18.71,0,0,.13,4.8)
# Sloping lead roof and inset clerestory.
lathe(0x4B6877,0,0,[(11.95,20),(13.3,12.65)],8)
lathe(glaze,0,0,[(12,12.6),(19,12.6)],24)
for i in range(24):
    a=(i+.5)*tau/24
    light(tile,a,12.56,0,13.5,1.16,2.42,1.42)
    light(lapis,a,12.61,0,13.62,1.02,2.25,1.31)
    light(ink,a,12.66,0,13.76,.72,2,.99)
    rect(tile,a,12.71,0,13.76,.11,2.72)
for z,c in ((13,lapis),(17.4,tile),(17.85,lapis),(18.48,gold)):
    band(c,z,12.91,.46,24)
# Deep amber spring line, bright moving facets, then a stack of gilt globes.
lathe(0xBD731E,0,0,[(18.84,13.03),(19.46,13.2)],32)
for i in range(32):
    def rib(t,step):
        a=(i+step)*tau/32
        return (13.2*cos(t)*cos(a),13.2*cos(t)*sin(a),19.46+12.55*sin(t))
    for j in range(8):
        t,b=j*pi/16,(j+1)*pi/16
        c=(0xE99C20,0xF5AD22,0xFFBC2B,0xFFC641,0xFFCF55)[min(4,j//2+i%2)]
        face(c,rib(t,0),rib(t,.92),rib(b,.92),rib(b,0))
        face(0xFFE383,rib(t,.92),rib(t,1),rib(b,1),rib(b,.92))
lathe(gold,0,0,[(31.88,.98),(32.36,.86),(32.6,.24),(33,.61),(33.53,.22),
                (34,.45),(34.42,.14),(35,.29),(36,.06)],12)
save('Sanctuary')

# Hurva. Paired high windows, roundels, stone pilasters and the continuous
# gallery running beneath the white dome. Model every elevation for the bend.
chalk,limestone,glass=0xF8F3E7,0xE2CCAA,0x425A67
box(limestone,0,0,-6,20,18,21.6)
for i in range(4):
    a=i*pi/2
    d,w=(10,9) if i%2==0 else (9,10)
    # The monumental arch spans all three windows, between square turrets.
    radius=w-2.88
    for c,depth,r in ((0xBEA486,.05,radius+.68),(chalk,.12,radius+.47),(0xEAD7BB,.21,radius)):
        light(c,a,d+depth,0,0,r,7.6,r)
    for j in (-1,0,1):
        u=j*radius*.66
        for z,h in ((.7,1.66),(5.48,2.65)):
            light(chalk,a,d+.25,u,z,1.1,h+.19,1.1)
            light(ink,a,d+.29,u,z+.18,.89,h,.96)
            rect(0x897661,a,d+.34,u,z+.18,.09,h+.89)
            rect(0x897661,a,d+.34,u,z+h+.14,1.78,.1)
    for side in (-1,1):
        u=side*(w-1.02)
        x,y=d*cos(a)-u*sin(a),d*sin(a)+u*cos(a)
        box(0xEEDBBE,x,y,-.2,2.45,2.45,15.84)
        box(chalk,x,y,15.58,2.66,2.66,.41)
        light(ink,a,d+1.27,u,11.91,.53,1.95,.59)
        x,y=d*cos(a)-side*radius*sin(a),d*sin(a)+side*radius*cos(a)
        lathe(ivory,x,y,[(-.3,.48),(7.18,.36),(7.62,.63)],8)
    rect(chalk,a,d+.39,0,4.08,w*2,.29)
box(chalk,0,0,15.42,21.45,19.45,.39)
lathe(limestone,0,0,[(15.78,9.8),(22.5,9.8)],20)
for i in range(20):
    a=(i+.5)*tau/20
    light(chalk,a,9.73,0,16.55,1.21,3.32,1.34)
    light(glass,a,9.78,0,16.84,.9,2.98,1)
    rect(ivory,a,9.83,0,16.84,.12,3.84)
    rect(ivory,a,9.83,0,19.62,1.8,.12)
    a=i*tau/20
    lathe(ivory,9.97*cos(a),9.97*sin(a),[(15.86,.31),(21.64,.26)],6)
for z,r,c,h in ((15.78,10.18,ivory,.44),(21.54,10.14,cream,.42),(21.96,10.48,chalk,.57)):
    band(c,z,r,h,20)
for z in (16.27,17.62):
    band(ink,z,10.47,.13,40)
for i in range(80):
    a=i*tau/80
    rect(ink,a,10.39,0,16.31,.12,1.34)
cap(0,0,22.5,10,chalk)
lathe(cream,0,0,[(32.32,1.44),(32.72,1.5),(32.74,1.1),(34,1.1)],12)
for i in range(12):
    light(glass,(i+.5)*tau/12,1.09,0,32.89,.18,.64,.27)
lathe(chalk,0,0,[(33.94,1.38),(34.29,1.35),(34.8,.84),(35,.13)],12)
save('Hurva')

# A segmental passage below a deep pointed recess. The lintel stays high
# enough for the camera even at the downhill exit. X negative is approach.
ashlar=(0xD6B892,0xDCC09D,0xD2B290,0xE4C9A6,0xD7BFA4,0xCEAD88)


def masonry(a,d,left,right,bottom,top,seed):
    for row in range(round((top-bottom)/.69)):
        z=bottom+row*.69
        u=left
        while u<right-.08:
            seed=(seed*1664525+1013904223)&0xffffffff
            v=min(right,u+1.08+(seed%125)*.01)
            if right-v<.4:
                v=right
            rect(ashlar[(seed>>10)%6],a,d+.015*((seed>>16)%3),(u+v)/2,z,v-u-.035,.651)
            u=v


def gate(name,top,depth,spring,rise):
    dung=name=='DungGate'
    zion=name=='ZionGate'
    mortar=0xAC8E71
    r=5.58
    for side in (-1,1):
        box(mortar,0,side*(12+r)/2,-4,2*depth,12-r,top+4)
        for a in (0,pi):
            masonry(a,depth+.04,side*8.79-3.21,side*8.79+3.21,-.76,top,17+side)
        # Dressed jambs turn into the passage itself.
        for j in range(9):
            box(ashlar[(j+2)%6],0,side*(r+.19),-.6+j*(spring+.6)/9,
                2*depth+.26,.58,(spring+.6)/9-.028)
        box(cream,0,side*(r+.15),spring-.27,2*depth+.48,.91,.31)
    for i in range(16):
        def arch(t,extra):
            if dung:
                # Wide, nearly square portal with radiused upper corners.
                u=cos(t)
                return ((r+extra)*u,spring+(rise+extra)*(max(0.,1.-u**10)**.25))
            return ((r+extra)*cos(t),spring+(rise+extra)*sin(t))
        a,b=i*pi/16,(i+1)*pi/16
        loft(ashlar[(i*5)%6], [[(x,*arch(t,e)) for t,e in ((a,0),(a,.75),(b,.75),(b,0))]
                               for x in (-depth-.14,depth+.14)])
        # Fill above the arch from behind. Keep the soffit continuous.
        loft(0xC9AC89, [[(x,*arch(b,.72)),(x,*arch(a,.72)),
                         (x,arch(a,.72)[0],top),(x,arch(b,.72)[0],top)]
                        for x in (-depth+.08,depth-.08)])
    for a in (0,pi):
        # The tympanum is inset behind the hood and stone arch. Keep its
        # courses on the wall, with the passage below left entirely open.
        masonry(a,depth-.045,-r,r,spring+rise+.74,top,67)
        for side in (-1,1):
            for k in range(5):
                u=side*(1.5+.94*k)
                rect(0xB39474,a,depth-.01,u,spring+rise+.35,.89,.37)
        if dung:
            # A shallow pointed niche above the post-1948 vehicle opening.
            for side in (-1,1):
                for j in range(12):
                    def profile(k,offset):
                        t=k/12
                        return (side*(2.8+offset)*(1-t*t),6.04+(2.03+offset)*(1.42*t-.42*t*t))
                    q=[profile(j,0),profile(j,.46),profile(j+1,.46),profile(j+1,0)]
                    loft(ashlar[j%6], [[(d*cos(a)-u*sin(a),d*sin(a)+u*cos(a),z)
                        for u,z in (q if side>0 else q[::-1])] for d in (depth-.1,depth+.31)])
                box(stone,cos(a)*(depth+.17),side*2.81,5.95,.68,1.08,.22)
        if not dung:
            # High pointed hood over the shallow inner arch.
            for side in (-1,1):
                for j in range(10):
                    def hood(k,offset):
                        t=k/10
                        return (side*(6.05+offset)*(1-t*t),spring+(5.22+offset)*(1.48*t-.48*t*t))
                    q=[hood(j,0),hood(j,.47),hood(j+1,.47),hood(j+1,0)]
                    rim=q if side>0 else q[::-1]
                    loft(ashlar[(j+2)%6], [[(d*cos(a)-u*sin(a),d*sin(a)+u*cos(a),z)
                                             for u,z in rim] for d in (depth-.1,depth+.22)])
                for rr,c,off in ((.57,shade,.11),(.49,ivory,.14),(.32,stone,.17)):
                    disc(c,a,depth+off,side*7.24,spring+.6,rr)
                for k in range(8):
                    disc(ivory,a,depth+.21,side*7.24+.23*cos(k*pi/4),spring+.6+.23*sin(k*pi/4),.08,5)
            rect(shade,a,depth+.01,0,spring+rise+1.06,3.8,1.31)
            rect(cream,a,depth+.04,0,spring+rise+1.17,3.54,1.09)
            for j in range(3):
                rect(0xAB8763,a,depth+.08,0,spring+rise+1.34+j*.3,2.98-j*.3,.12)
        for side in (-1,1):
            u=side*9.1
            if dung: continue
            if zion:
                for k,c in enumerate((shade,ivory,stone,shade,cream)):
                    light(c,a,depth+.11+k*.045,u,1.5,1.56-.18*k,2.8,1.8-.21*k)
                rect(ink,a,depth+.35,u,1.65,.32,2.79)
            else:
                rect(shade,a,depth+.11,u,2.6,.68,2.42)
                rect(ink,a,depth+.15,u,2.82,.32,2.06)
            rect(ink,a,depth+.13,u,top-3.87,.28,1.91)
            if zion:
                rect(ink,a,depth+.16,u,top-3.21,1.08,.22)
            else:
                rect(cream,a,depth+.16,u,top-1.96,.83,.17)
        if zion:
            # Irregular divots in the weathered face around the portal.
            for j in range(95):
                u=(-1 if j%2 else 1)*(6.51+5.26*abs(sin(j*37.16)))
                z=5.9+6.42*abs(sin(j*47.72))
                disc(0x8C705B,a,depth+.19,u,z,.035+.017*(j%6),5)
    # Projecting guard box on stone corbels above the road.
    if not dung:
        h=top-2.23
        for y in (-1.04,0,1.04):
            box(stone,-depth-.37,y,h-.57,1.12,.45,.79)
            box(cream,-depth-.61,y,h-.16,1.43,.55,.41)
        box(0xE7C9A2,-depth-.52,0,h,1.77,3.35,2.45)
        box(ivory,-depth-.52,0,h+2.4,2.05,3.68,.25)
        rect(ink,pi,depth+1.44,0,h+.56,.25,1.14)
    else:
        for rr,c,d in ((.78,shade,.06),(.63,cream,.11),(.48,ink,.16)):
            disc(c,pi,depth+d,0,top-1.38,rr,14)
        for i in range(6):
            disc(cream,pi,depth+.23,.31*cos(i*pi/3),top-1.38+.31*sin(i*pi/3),.115,6)
    box(cream,0,0,top-.22,2*depth+.26,24,.29)
    for j in range(-6,7):
        y=j*1.84
        if (not dung and abs(j)<1) or (name=='Gate' and abs(j)<5):
            continue
        w=1.3 if zion else 1.14
        box(ashlar[(j+6)%6],0,y,top,2*depth,w,.93)
        box(cream,0,y,top+.93,2*depth+.06,w+.07,.22)
    if name=='Gate':
        # Narrow the pedestrian opening, keeping the flanking masonry wide.
        for i,(x,y,z) in enumerate(verts):
            delta=min(abs(y),6.6)*.34
            verts[i]=(x,y-delta if y>0 else y+delta,z)
    save(name)


gate('Gate',14.1,2.96,5.23,.78)
gate('DungGate',10.66,1.84,4.45,1.17)
gate('ZionGate',13.42,2.52,5.05,.46)

# Carved Cardo capital with a square abacus, leaf tips and a ringed base.
box(0xCAAE8B,0,0,-1,1.7,1.7,1.17)
lathe(0xEAD6B6,0,0,[(.16,.81),(.34,.81),(.41,.65),(.54,.71),(.68,.54),
                     (1.16,.52),(5.38,.43),(5.49,.56),(5.61,.49),(6.16,.73)],12)
for i in range(8):
    a=tau*i/8
    face(0xFCEACB,(.47*cos(a-.33),.47*sin(a-.33),5.59),
         (.47*cos(a+.33),.47*sin(a+.33),5.59),(.82*cos(a),.82*sin(a),6.08))
box(stone,0,0,6.15,1.53,1.53,.21)
box(ivory,0,0,6.36,1.7,1.7,.36)
save('Column')

# Tower of David. The octagonal balcony rests on a square shaft. A smaller
# lantern with a little stone cupola projects well above the battlements.
box(0xCBB08B,0,0,-2,5,5,16)
for i in range(4):
    a=i*pi/2
    for j in range(3):
        rect(0x6D5442,a,2.54,0,2.18+j*3.7,.38,1.28)
        rect(ivory,a,2.57,0,3.46+j*3.7,.73,.15)
    for j in range(5):
        panel(0xAA8867,a,2.53,[(j-2.48,13.8),(j-2,12.7),(j-1.52,13.8)])
lathe(cream,0,0,[(13.68,3.37),(14.82,4.02),(15.09,4.08),(15.3,3.66),(16.55,3.66)],8)
for i in range(8):
    a=(i+.5)*tau/8
    for j in (-1,0,1):
        rect(0x816B56,a,3.43,j*.81,15.52,.51,.79)
band(ivory,16.38,3.89,.34,8)
lathe(0xDEC7A5,0,0,[(16.54,2.04),(21.35,2.04),(21.6,2.29),(21.86,2.29)],12)
for i in range(12):
    light(shade,(i+.5)*tau/12,2.02,0,17.41,.26,2.34,.38)
cap(0,0,21.86,2.14,ivory)
lathe(0x927145,0,0,[(23.86,.25),(24.42,.38),(25.6,.06)],8)
save('Minaret')

# Dormition's conical lead roof and four smaller corner turrets.
lathe(cream,0,0,[(-16,10),(16,10)],16)
for i in range(16):
    a=(i+.5)*tau/16
    light(shade,a,9.87,0,7.4,1.49,5.65,1.64)
    light(ink,a,9.92,0,7.77,1.16,5.12,1.28)
    rect(cream,a,9.97,0,7.77,.24,6.27)
band(ivory,15.5,10.47,.84,16)
lathe(0x566779,0,0,[(16.26,10.61),(17.68,9.35),(29.5,.42)],24)
for i in range(4):
    x,y=7.42*cos(pi/4+i*pi/2)*1.41,7.42*sin(pi/4+i*pi/2)*1.41
    lathe(0xE3CBA8,x,y,[(-16,2.51),(15,2.51),(15.42,2.84),(16,2.84),(16.26,2.41),(19,2.41)],8)
    lathe(0x526373,x,y,[(19,2.83),(20.17,2.08),(24,.12)],8)
    for j in range(8):
        a=(j+.5)*pi/4
        # Translate a local arched light into the turret's tangent plane.
        light(ink,a,2.29+x*cos(a)+y*sin(a),y*cos(a)-x*sin(a),16.39,.48,1.47,.51)
beam(0x594D41,(0,0,29),(0,0,32),.32)
beam(0x594D41,(-1,0,31),(1,0,31),.32)
save('Dormition')

# A stall with scalloped fabric, nested produce bins, fruit and a hanging lantern.
for x in (-2.2,2.2):
    box(shade,x,0,-.55,.14,.14,3.85)
box(shade,0,0,-.45,4.55,1.75,1.3)
for j in range(9):
    x = -2.25+j*.5
    c = ivory if j%2 else rose
    face(c,(x,-1.45,2.65),(x+.5,-1.45,2.65),(x+.5,1.6,3.6),(x,1.6,3.6),back=True)
    face(c,(x,-1.45,2.65),(x,-1.45,2.43),(x+.25,-1.45,2.32),(x+.5,-1.45,2.43),(x+.5,-1.45,2.65),back=True)
for j,c in enumerate((orange,0x87A534,gold,rose)):
    x = (j-1.5)*1.08
    box(stone,x,-.15,.85,1.01,1.32,.18)
    for k in (-1,0,1):
        lathe(c,x+k*.29,-.48,[(1,.11),(1.16,.18),(1.29,.05)],5)
    box(c,x,.05,1,.89,.53,.3)
lathe(gold,0,0,[(2,.12),(2.25,.24),(2.52,.12),(2.8,.035)],6)
save('Stall')

# Palm with a bent trunk and folded, swept-back pairs of leaflets.
loft(0x966441,[[(.45*sin(z*.65)+r*cos(i*tau/7),r*sin(i*tau/7),z)
                for i in range(7)] for z,r in ((-1,.27),(1,.24),(4,.18),(6,.19),(6.4,.35))])
for i in range(11):
    a = i*2.4
    def leaf(t,v):
        d = t*(3.5-(i%3)*.32)
        return (-.4+d*cos(a)-v*sin(a),d*sin(a)+v*cos(a),6.4+sin(t*pi)*.86+t*((i%4)-1.5)*.68-abs(v)*.6)
    for sign in (-1,1):
        for j in range(3):
            t,u = j/3,(j+1)/3
            face((pine,0x52873D,0x7EAA47)[i%3],leaf(t,0),leaf(u,0),leaf(u-.08,sign*.33),leaf(t,sign*.15),back=True)
save('Palm')

lathe(shade,0,0,[(-1,.21),(4,.15)],6)
for x,y,z,r in ((0,0,3,2.3),(1,.5,3.7,1.65),(-1,-.5,3.8,1.62),(0,0,4.5,1.65)):
    lathe((pine if z<4 else 0x579350),x,y,[(z-1,r*.6),(z,r),(z+1.33,.29)],7)
save('Fig')

# A Tel Aviv curved balcony block. Decks extend beyond the strip windows.
box(ivory,0,.3,-4,16,11,8)
for i in range(4):
    z=4+i*3.35
    box(0x4A717D,0,.5,z,15.55,10.8,3.35)
    for h,r,c in ((0,3.45,ivory),(.35,3.24,0xEAC69F)):
        ring = [(5,5),(-5,5),(-5,-3)]
        ring += [(-5+r*cos(a*pi/12),-3+r*sin(a*pi/12)) for a in range(12,19)]
        ring += [(5+r*cos(a*pi/12),-3+r*sin(a*pi/12)) for a in range(18,25)]
        loft(c,[[(x,y,k) for x,y in ring] for k in (z+h,z+h+(.35 if h==0 else .82))])
for x in (-5,-2,1,4):
    box(cream,x,-5.1,-1,.38,.48,18.5)
box(ivory,0,0,17.4,16.5,11.7,.7)
box(cream,-2,0,18,7,7,2.7)
save('Bauhaus')

for j in range(6):
    box(0xF1D7B2,0,j*2,6*j-5,31-j*2,19,11)
    for k in (0,3):
        box(0x297990,0,j*2-9.55,6*j+k+1,30-j*2,.35,1.85)
        box(ivory,0,j*2-9.85,6*j+k+.5,31-j*2,1.25,.44)
lathe(0x67C6CF,0,9,[(36,5),(38,5),(40,.2)],12)
save('Hotel')

# Marina sloops and container cranes share the same view of the gulf.
loft(0xFDF2DB,[[(x*r,y*r,z) for x,y in ((-4,-1.5),(2,-1.5),(5,0),(2,1.5),(-4,1.5))]
              for z,r in ((-.4,.65),(1.2,1))])
box(ink,0,0,1,.13,.13,10)
face(ivory,(0,0,10.8),(-3.95,0,2),(-2.2,.65,2),(0,0,2),back=True)
face(rose,(.25,0,8.4),(.6,0,2),(4.2,0,2),back=True)
save('Sloop')

for y in (-4,4):
    for x in (-6,6):
        beam(orange,(x,y,-2),(x*.5,y,24),1.2)
    beam(orange,(-22,y,24),(28,y,24),1.35)
    beam(orange,(0,y,24),(0,y,39),1.2)
    for x in (-19,25):
        beam(ink,(0,y,39),(x,y,24),.24)
box(ink,1,0,22,6,10,3)
save('Crane')

# Sedimentary escarpment. Each bench follows the same asymmetric rock fractures.
for name,phase in [('Mesa',.2),('Crag',2.3)]:
    for c,z,r,h,k in [(0xAD654C,-25,22,6,20),(0xCB8157,5,20.7,10,18),
                      (0xE8AF7A,9,18.8,12,17.5),(0xC97553,11,17.8,19,14),
                      (0xC1865D,18,14.9,22,14.6),(0xDB9660,21,14.6,32,12),
                      (0xEDB87D,31,12.9,35,12)]:
        def ledge(i,z,r):
            a=tau*i/11
            d=r*(.91+.11*cos(a*5+phase)+.07*sin(a*3))
            return (d*cos(a),d*sin(a)*.87,z+1.42*sin(a*3+phase)+.72*cos(a*4))
        loft(c,[[ledge(i,b,t) for i in range(11)] for b,t in ((z,r),(h,k))])
    save(name)

# White colonnade and drum of the shrine above the Carmel terraces.
box(ivory,0,0,-4,25,25,5)
box(cream,0,0,1,18,18,11)
for j in range(4):
    a=j*tau/4
    for u in range(-10,11,4):
        x,y=11*cos(a)-u*sin(a),11*sin(a)+u*cos(a)
        lathe(ivory,x,y,[(1,.62),(2,.51),(10,.46),(11,.75)],6)
box(ivory,0,0,10.8,25,25,1.5)
lathe(cream,0,0,[(12,10),(16,9),(17,9.6),(18,8),(23,8)],16)
for j in range(16):
    a=j*tau/16
    lathe(ink,7.8*cos(a),7.8*sin(a),[(18,.62),(21,.62),(22,.09)],5)
lathe(gold,0,0,[(23,8.5),(26,8.1),(30,6.2),(33,3.5),(35,.72),(38,.14)],20)
save('Shrine')

# Limestone roof domes and a small shuttered window with a projecting sill.
lathe(cream,0,0,[(-.4,2.5),(.15,2.5),(.6,2.32),(1.25,1.88),(1.8,1.12),(2,.12)],12)
save('Roof')
box(cream,0,-.19,-.17,2.32,.51,.17)
for side in (-1,1):
    box(teal,side*.97,-.125,0,.31,.16,1.83)
    for z in (.19,1.48):
        box(0x215258,side*.97,-.22,z,.36,.08,.12)
box(0xAA956E,0,-.08,0,.095,.14,1.96)
box(0xAA956E,0,-.08,1.32,1.5,.14,.1)
save('Shutters')

# Leaning pylon and harp of the western entrance to Jerusalem.
beam(ivory,(-15,15,-3),(0,15,52),3.6)
beam(ivory,(0,15,51),(24,15,88),2.25)
for j in range(17):
    beam(ivory,(j*1.4,15,52+j*2.1),(-90+4.8*j,15,.5),.23)
    beam(ivory,(j*1.4,15,52+j*2.1),(32+3.7*j,15,.5),.23)
beam(cream,(-94,15,0),(98,15,0),1.2)
for x in (-93,-61,-29,3,35,67,97):
    box(cream,x,15,-31,1.35,1.35,31)
save('Strings')

# Western Wall figures face local east. The upper part pivots at the waist.
def oval(c,profile,n=9):
    loft(c,[[(x+w*cos(j*tau/n),y+d*sin(j*tau/n),z) for j in range(n)]
            for x,y,z,w,d in profile])


coat,cloth,trim,skin=0x20212B,0xFFFAE9,0x242B46,0xC48B63
for side in (-1,1):
    y=side*.114
    oval(coat,[(0,y,.075,.075,.075),(0,y,.43,.081,.08),(0,y,.93,.113,.105)],6)
    oval(0x181723,[(.048,y,.004,.15,.082),(.048,y,.066,.15,.083),(.01,y,.126,.09,.076)],7)
save('PrayerLegs')

for style in range(3):
    wool=(coat,0x333039,0x202735)[style]
    hair=(0x4C372F,0xBBB7AB,0x71584C)[style]
    oval(wool,[(0,0,.61,.17,.246),(0,0,1.03,.13,.19),(.035,0,1.41,.154,.235),
               (.045,0,1.48,.13,.197),(.065,0,1.52,.085,.11)],10)
    # Slightly bowed head, beard, side locks and brim or knitted kippah.
    oval(skin,[(.128,0,1.49,.082,.079),(.13,0,1.58,.125,.103),
               (.103,0,1.71,.124,.113),(.09,0,1.78,.078,.077)])
    oval(hair,[(.193,0,1.365,.03,.038),(.183,0,1.5,.081,.094),
               (.175,0,1.574,.076,.103)])
    oval(hair,[(.012,0,1.54,.047,.076),(.048,0,1.66,.091,.119),
               (.088,0,1.755,.112,.101),(.099,0,1.79,.061,.066)])
    if style==2:
        lathe(0x192435,.085,0,[(1.746,.112),(1.792,.084),(1.815,.027)],10)
    else:
        lathe(0x141624,.083,0,[(1.71,.201),(1.734,.21),(1.738,.134),(1.848,.119),(1.86,.094)],12)
        lathe(0x44404C,.083,0,[(1.74,.136),(1.769,.135)],12)
    for sign in (-1,1):
        lathe(hair,.133,sign*.101,[(1.48,.016),(1.636,.023)],5)
        # Arms tuck in to cradle the two leaves of the open siddur.
        elbow=(.088,sign*.237,1.095)
        beam(wool,(.04,sign*.207,1.422),elbow,.128)
        beam(wool,elbow,(.357,sign*.117,1.24),.112)
        lathe(skin,.363,sign*.113,[(1.202,.032),(1.277,.049),(1.302,.028)],6)
        def page(u,v,t):
            return (.349+.07*u+.11*v+t,sign*.158*u,1.21-.035*u+.225*v-t*.47)
        for c,t,f in ((0x602B23,.019,1.09),(0xFFFAE0,0,1.)):
            face(c,page(0,0,t),page(f,0,t),page(f,f,t),page(0,f,t),back=True)
        if style!=0:
            box(cloth,.214,sign*.173,.82,.067,.112,.625)
            for z in (.87,.921,.95):
                box(trim,.214,sign*.173,z,.074,.117,.025)
    if style!=0:
        # Woven bands run across the back, so they read from the overlook.
        for a,b,c in ((.81,.88,cloth),(.88,.915,trim),(.915,.95,cloth),(.95,1.017,trim),
                      (1.017,1.057,cloth),(1.057,1.084,trim),(1.084,1.427,cloth)):
            oval(c,[(-.045,0,a,.149,.294),(-.045,0,b,.149,.294)],10)
        oval(cloth,[(-.045,0,1.422,.152,.296),(.028,0,1.484,.18,.281),(.049,0,1.526,.13,.136)],10)
        for j in range(-3,4):
            beam(cloth,(-.174,j*.059,.85),(-.18,j*.065,.735),.019)
    save(('PrayerCoat','PrayerShawl','PrayerCap')[style])

# A wheeled tray of long sesame rings like the stands inside Jaffa Gate.
def hoop(c,x,y,z,a,b,r,angle=0,n=16):
    def point(i,j):
        t=i*tau/n
        u=(a+r*cos(j*tau/6))*cos(t)
        v=(b+r*cos(j*tau/6))*sin(t)
        return x+u*cos(angle)-v*sin(angle),y+u*sin(angle)+v*cos(angle),z+r*sin(j*tau/6)
    for i in range(n):
        for j in range(6):
            face(c,point(i,j),point(i+1,j),point(i+1,j+1),point(i,j+1))


for sign in (-1,1):
    for leg in (-1,1):
        box(0x425359,sign*.81,leg*.32,.17,.05,.05,.78)
        for k in range(12):
            def rim(j,y):
                return (sign*.81+.185*cos(j*tau/12),leg*.34+y,.19+.185*sin(j*tau/12))
            face(0x252228,rim(k,-.048),rim(k,.048),rim(k+1,.048),rim(k+1,-.048))
            for y in (-.046,.046):
                face(0x7F817B,rim(k,y),rim(k+1,y),(sign*.81,leg*.34+y,.19),back=True)
    box(0x633A27,0,sign*.473,.94,2.12,.046,.12)
    box(0x75452E,sign*1.04,0,.94,.052,.96,.12)
box(0x9C4435,0,0,.41,1.83,.79,.49)
box(0xE3B956,0,0,.84,1.9,.83,.053)
box(0xBC8454,0,0,.89,2.11,.98,.084)
for j,count in enumerate((6,6,4,3,2)):
    for i in range(count):
        x=(i-(count-1)*.5)*.326+.04*sin(i+j)
        y=.09*sin((i+j)*3.6)
        z=1.019+.096*j
        hoop((0x964517,0xAC5922,0xCB7E36)[(i+j)%3],x,y,z,.115,.321,.054,.19*sin(i*73+j))
        for k in range(22):
            t=k*tau/22
            u=x+.12*cos(t)-.05*sin(t)*sin(i*73+j)
            v=y+.303*sin(t)
            face(0xFFE2A5,(u-.014,v,z+.049),(u+.013,v-.011,z+.049),(u+.004,v+.016,z+.053),back=True)
save('Kaak')

# Stationary uniformed figures. A black sling runs diagonally across the
# vest. The rifle hangs against the body with the muzzle toward the paving.
for pose in range(2):
    green,webbing,boot=0x59603E,0x39402E,0x222329
    for sign in (-1,1):
        y=sign*.137
        oval(green,[(.045*sign,y,.2,.105,.094),(0,y,.52,.117,.103),
                    (0,y,.93,.154,.123)],7)
        oval(boot,[(.063+.045*sign,y,0,.156,.091),(.063+.045*sign,y,.106,.14,.092),
                   (.045*sign,y,.265,.096,.097)],8)
        arm=(.116,sign*.259,1.104)
        beam(green,(0,sign*.21,1.456),arm,.151)
        hand=(.286,sign*.099,1.192+sign*.11) if not pose else (.09,sign*.26,.914)
        beam(green,arm,hand,.109)
        lathe(skin,*hand[:2],[(hand[2]-.07,.045),(hand[2]+.045,.062)],7)
        box(0xEEEEDE,0,sign*.292,1.30,.102,.012,.069)
        for h in (1.31,1.35): box(0x28559E,0,sign*.302,h,.102,.012,.012)
    oval(green,[(0,0,.806,.17,.24),(0,0,1.09,.146,.198),
                (0,0,1.422,.163,.25),(0,0,1.513,.102,.132)])
    box(webbing,0,0,1.046,.385,.435,.378)
    for j in (-1,0,1):
        box(0x666948,.197,j*.131,1.052,.084,.11,.22)
        box(0x333D2A,.206,j*.131,1.184,.097,.116,.044)
    oval(skin,[(.036,0,1.464,.077,.074),(.054,0,1.584,.122,.111),
               (.029,0,1.738,.134,.116),(0,0,1.793,.095,.09)])
    oval(0x3E3025,[(-.044,0,1.56,.066,.106),(-.026,0,1.701,.129,.13),(.017,0,1.794,.114,.114)])
    if pose:
        oval(green,[(.017,0,1.668,.172,.156),(.016,0,1.783,.159,.15),(.01,0,1.846,.089,.083)])
    else:
        oval(0x525739,[(.051,0,1.69,.158,.131),(.027,0,1.777,.113,.107)])
        box(0x454B32,.159,0,1.693,.177,.211,.029)
    for side in (-1,1):
        box(0x33251D,.163,side*.051,1.633,.012,.023,.015)
    beam(boot,(.03,-.18,1.517),(.26,-.067,1.252),.038)
    beam(boot,(.26,-.067,1.252),(.28,.18,.896),.033)
    beam(0x222228,(.259,-.217,1.42),(.283,.012,1.117),.082)
    beam(0x161819,(.284,-.048,1.206),(.283,.217,.764),.109)
    beam(0x202228,(.283,.197,.784),(.283,.314,.535),.046)
    beam(0x323436,(.287,.038,1.019),(.29,-.078,.847),.076)
    save('GuardHelmet' if pose else 'GuardCap')

with out.open('w') as f:
    f.write('// Generated by scripts/race/cities/kit.py in Blender. Coordinates in centimetres.\n#pragma once\nnamespace CityKit {\n')
    f.write('struct Point { short X,Y,Z; };\nstruct Face { unsigned short A,B,C; unsigned RGB; };\n')
    f.write('struct Model { const Point* P; const Face* F; int Count; };\n')
    for name,points,tris in library:
        def rows(items):
            for i in range(0,len(items),8):
                f.write(','.join(items[i:i+8])+',\n')
        f.write('inline constexpr Point '+name+'P[] = {\n')
        rows(['{%d,%d,%d}'%p for p in points])
        f.write('};\ninline constexpr Face '+name+'F[] = {\n')
        rows(['{%d,%d,%d,0x%06x}'%t for t in tris])
        f.write('};\ninline constexpr Model %s{%sP,%sF,%d};\n'%(name,name,name,len(tris)))
    f.write('}\n')
