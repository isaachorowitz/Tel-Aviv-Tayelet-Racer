"""Generate the six fictional point-to-point courses. Run with --publish to replace our suffix."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/race'))
from uman_course import racing, step

SURVEY = ROOT / 'unreal/Content/Survey/courses.json'
# Local east, south. Shape the road first, then author profiles against its chainage.
ROUTES = {
    'jerusalem': ('Jerusalem', [(-95,5),(-62,-13),(-47,-11),(-32,2),(-22,9),(-10,10),(5,4),(48,4),(132,-2),(200,-5),(256,-7),(302,18),(306,72),(290,137),(313,177),(367,170),(429,121),(467,70),(515,55),(544,101),(557,156),(604,208),(599,279),(527,322),(442,365),(379,415),(310,451),(225,472),(174,426),(128,380),(92,314),(82,251),(86,205),(93,125),(46,78),(-26,69),(-78,50)]),
    'haifa': ('Haifa', [(0,0),(100,4),(194,-41),(223,-123),(175,-171),(65,-159),(-5,-193),(-2,-247),(85,-287),(225,-274),(312,-315),(331,-395),(299,-463),(215,-501),(95,-493),(32,-536),(61,-602),(195,-635),(302,-612),(410,-663),(447,-753),(415,-846),(431,-936),(531,-990),(677,-993)]),
    'rothschild': ('Rothschild', [(0,0),(122,-29),(220,-66),(322,-89),(416,-132),(503,-193),(587,-224),(687,-232),(747,-271),(739,-343),(671,-391),(548,-370),(446,-285),(345,-250),(255,-240),(175,-194),(83,-170),(-42,-141),(-137,-154),(-181,-213),(-164,-292),(-65,-328),(63,-334)]),
    'eilat': ('Eilat', [(0,0),(109,0),(200,-24),(270,-78),(350,-97),(454,-50),(566,-49),(635,-87),(669,-172),(732,-213),(799,-190),(830,-108),(884,-52),(995,-37),(1105,-55),(1190,-122),(1273,-159),(1369,-132),(1450,-64),(1570,-34),(1697,-75)]),
    'deadsea': ('Dead Sea', [(0,0),(118,-33),(234,-9),(295,74),(314,180),(383,242),(488,232),(581,161),(676,163),(742,235),(827,276),(949,243),(1020,138),(1061,28),(1132,-7),(1200,23),(1257,108),(1371,161),(1492,123),(1594,19),(1710,-10),(1842,12)]),
    'intercity': ('Tel Aviv to Jerusalem', [(0,0),(230,16),(454,-63),(658,-45),(789,39),(935,61),(1187,-19),(1372,-22),(1549,86),(1650,226),(1785,257),(1931,207),(2016,82),(2135,26),(2261,66),(2353,190),(2513,266),(2644,226),(2756,86),(2869,61),(3012,144),(3190,164),(3370,128),(3566,145)])
}


def path(points):
    p = np.array(points)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    curve = CubicSpline(d, p, axis=0, bc_type='natural')
    return step(curve(np.arange(0, d[-1], .2)), 1.)


# Profile knots in horizontal metres. The only abrupt change in slope is the launch lip.
PROFILES = {
    'jerusalem': (
        [(0,35),(81,38),(220,35),(264,36),(295,40),(312,44),(314,44),(338,42),(420,42),(486,38),(560,34),(650,32.5),(718,29),(830,17),(918,15.5),(1043,9),(1190,14),(1380,25),(1620,35.5),(1710,38),(1880,41),(1950,40.5),(2150,37)],
        [(0,6),(58,4.55),(76,3.34),(93,3.07),(121,4.37),(142,4.03),(180,2.76),(213,3.12),(241,2.83),(266,4.25),(300,5),(395,5.5),(510,4.4),(600,4.7),(680,7),(732,6),(830,5),(940,5),(1000,4.6),(1090,6),(1330,5.5),(1420,4.5),(1530,5),(1750,4.8),(1920,6)],
        [(0,'Jaffa Gate'),(100,'Jaffa Gate Square'),(150,'The shuk'),(265,'Rooftop jump'),(342,'Old City rooftops'),(500,'The Cardo'),(610,'Hurva Square'),(780,'Western Wall overlook'),(990,'Dung Gate'),(1080,'Outside the walls'),(1550,'Zion Gate'),(1680,'Armenian Quarter'),(2000,'Jaffa Gate finish')]),
    'haifa': (
        [(0,212),(280,186),(510,159),(700,148),(955,117),(1160,106),(1390,76),(1640,63),(1920,34),(2110,17),(2419,5)],
        [(0,6),(240,5),(560,5.6),(775,6),(1180,5.1),(1400,5.5),(1700,6),(2100,6.5)],
        [(0,'Mount Carmel'),(245,'Panorama'),(520,'Stella Maris bend'),(870,'The terraces'),(1300,'Hadar'),(1800,'German Colony'),(2170,'Haifa Port')]),
    'rothschild': (
        [(0,19),(440,25),(760,28),(1150,22),(1510,18),(1950,16),(2240,20)],
        [(0,6),(220,5.5),(320,8),(450,8),(540,5.6),(810,5),(1120,6),(1390,5.5),(1800,5),(2200,6)],
        [(0,'Independence Hall'),(245,'Rothschild Boulevard'),(685,'Habima Square'),(932,'The White City'),(1370,'Shenkin'),(1730,'Allenby'),(2040,'The kiosks')]),
    'eilat': (
        [(0,6),(325,8),(590,4),(835,6),(1050,4),(1240,4),(1510,9),(1790,5),(1990,5)],
        [(0,6),(300,5),(530,5.6),(700,5),(990,5.5),(1280,6),(1600,5),(1989,6)],
        [(0,'North Beach'),(335,'Hotel Row'),(595,'The lagoon'),(965,'Marina'),(1220,'Palm beach'),(1510,'Red Mountains'),(1760,'Coral Beach')]),
    'deadsea': (
        [(0,47),(296,27),(570,9),(845,19),(1060,5),(1190,5),(1440,21),(1610,24),(1820,7),(2070,11),(2370,6)],
        [(0,6),(270,5.1),(520,5.8),(935,5.3),(1230,6),(1560,5.2),(1820,6),(2350,6.4)],
        [(0,'Judean Desert'),(415,'Ein Gedi'),(765,'Cliff road'),(990,'Salt flats'),(1320,'Masada ascent'),(1710,'The ravine'),(2035,'Ein Bokek')]),
    'intercity': (
        [(0,12),(470,16),(720,26),(1100,20),(1440,35),(1800,64),(2090,91),(2360,106),(2680,134),(2960,121),(3270,155),(3520,185),(3800,177),(4050,195)],
        [(0,7),(500,7.5),(720,9),(960,9),(1150,7),(1570,6.5),(2070,7),(2450,6),(2870,7),(3330,6),(3950,7.5)],
        [(0,'Tel Aviv'),(440,'Ayalon interchange'),(810,'Ben Gurion Airport'),(1270,'Latrun'),(1630,"Sha’ar HaGai"),(2200,'Jerusalem Hills'),(2670,'Abu Ghosh'),(3100,'Harel tunnels'),(3500,'Motza viaduct'),(3860,'Jerusalem')])
}


def entry(index, name):
    title, points = ROUTES[name]
    q = path(points)
    s = np.arange(len(q))
    heights, widths, places = PROFILES[name]
    z = PchipInterpolator(*zip(*heights))(s)
    w = PchipInterpolator(*zip(*widths))(np.minimum(s, widths[-1][0]))
    line, speed, _ = racing(np.c_[q, z], w)
    if name == 'jerusalem':
        speed = np.minimum(speed, np.interp(s,[0,265,290,320,355,405],[31,31,23,23,25,31]))
    line = np.clip(line, 1.15-w, w-1.15)
    # End at Y=9 km for Uman, then leave at least 6 km between towns.
    q[:, 1] += 16000 + index * 6500
    road = np.ones(len(q), dtype=int)
    if name == 'jerusalem':
        road = ((s >= 1040) & (s < 1610)).astype(int)
    if name == 'eilat':
        road = ((s >= 1300) & (s < 1700)).astype(int)
    def rounded(a, n=3):
        return np.round(a, n).tolist()
    data = dict(id=name,title=title,x=rounded(q[:,0]),y=rounded(q[:,1]),z=rounded(z,4),
                w=rounded(w),o=rounded(line),v=rounded(speed,2),r=road.tolist(),
                places=places,z0=rounded(z,4))
    length = np.r_[0,np.cumsum(np.linalg.norm(np.diff(np.c_[q,z],axis=0),axis=1))]
    radius = 1 / np.max(np.abs(np.gradient(np.unwrap(np.arctan2(*np.gradient(q,axis=0).T[::-1])))))
    pairs = cKDTree(q).query_pairs(22,output_type='ndarray')
    assert np.max(pairs[:,1]-pairs[:,0]) < 35 and radius > max(w)+8
    assert np.max(np.abs(np.diff(z))) < .32 and min(speed) > 12
    print(name, 'length %.2f, radius %.1f, grade %.1f%%, min speed %.1f' %
          (length[-1],radius,100*np.max(np.abs(np.diff(z))),min(speed)))
    if name == 'jerusalem':
        print('lip', length[312], 'landing', length[338])
    return data


if __name__ == '__main__':
    rows = [entry(i,name) for i,name in enumerate(ROUTES)]
    if '--publish' in sys.argv:
        text = SURVEY.read_text().rstrip()
        original = json.loads(text)
        assert original[3]['id'] == 'uman'
        assert [r['id'] for r in original[4:]] in ([],list(ROUTES))
        prefix = text[:-1] if len(original) == 4 else text.split(', {"id": "jerusalem"',1)[0]
        result = prefix + ', ' + json.dumps(rows,ensure_ascii=True)[1:]
        assert json.loads(result)[:4] == original[:4] and len(json.loads(result)) == 10
        SURVEY.write_text(result)
