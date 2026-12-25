"""Optional offline survey check: anchors.py oldcity.osm N31E035.hgt.gz.

Sources and adjustments in README.md. Neither input is required to build or play.
"""
import gzip
import sys
import xml.etree.ElementTree as ET

import numpy as np
from scipy.ndimage import map_coordinates

osm = ET.parse(sys.argv[1]).getroot()
tile = np.frombuffer(gzip.open(sys.argv[2], 'rb').read(), dtype='>i2')
tile = tile.reshape((int(np.sqrt(tile.size)), -1))
nodes = {n.get('id'): (float(n.get('lat')), float(n.get('lon'))) for n in osm.findall('node')}
names = {'Jaffa Gate','Zion Gate','Dung Gate','Western Wall','Western Wall Plaza','Cardo',
         'Hurva Plaza','Hurva Synagogue','Dome of the Rock','David Street','Tower of David',
         'Armenian Patriarchate Road','Zion Gate Street'}
for obj in osm:
    tags = {n.get('k'):n.get('v') for n in obj.findall('tag')}
    if tags.get('name:en') not in names or obj.tag == 'relation':
        continue
    points = [nodes[n.get('ref')] for n in obj.findall('nd')] or [nodes[obj.get('id')]]
    lat, lon = np.mean(points,axis=0)
    h = map_coordinates(tile.astype(float,copy=False),np.array([[32-lat],[lon-35]])*(len(tile)-1),order=1)[0]
    print(f"{tags['name:en']:26} {obj.tag} {obj.get('id'):12} {lat:.6f} {lon:.6f}  {(lon-35.2278)*94700:4.0f}E {(31.7767-lat)*110900:4.0f}S  {h:.1f}m")
