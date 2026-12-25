"""Compile the offline geometry builder and verify the actual published data. Pass a scratch directory."""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from routes import ROUTES, SURVEY

folder = Path(sys.argv[1])
folder.mkdir(parents=True,exist_ok=True)
binary = folder/'inspect'
subprocess.run(['clang++','-std=c++17','-Wall','-Wextra','-Werror','-O2',str(Path(__file__).with_name('inspect.cpp')),'-o',str(binary)],check=True)
rows = json.loads(SURVEY.read_text())
assert [r['id'] for r in rows[4:]] == list(ROUTES)
for i,r in enumerate(rows[4:]):
    name = r['id']
    xyz = np.stack([r[k] for k in 'xyz'],axis=1)
    xyz[:,1] -= 16000+i*6500
    s = np.r_[0,np.cumsum(np.linalg.norm(np.diff(xyz,axis=0),axis=1))]
    assert np.all(np.abs(r['o']) < np.array(r['w'])-1.1)
    assert np.all(np.diff(s) > .97) and np.max(np.diff(s)) < 1.06
    assert r['z0']==r['z'] and len(r['v'])==len(s)
    center = np.column_stack((s,xyz,r['w'],r['r']))
    np.savetxt(folder/(name+'.csv'),center,fmt='%.7f %.4f %.4f %.4f %.4f %d')
    output = folder/(name+'.bin')
    with (folder/(name+'.csv')).open('rb') as f:
        subprocess.run([str(binary),str(i),str(output)],stdin=f,check=True)
    a = np.fromfile(output,dtype=[('p','f4',(3,3)),('c','u4')])
    # In a two-sided preview a ridge wound away from the course still looks
    # correct. Unreal culls those back faces. Check both the far and near rings.
    if name == 'jerusalem':
        for palette,origin in [([0xa9a076,0xb69580],np.array([264,198])),
                               ([0xb29577],xyz[np.searchsorted(s,s[-1]/2),:2])]:
            hills = a['p'][np.isin(a['c'],palette)]
            normals = np.cross(hills[:,1]-hills[:,0],hills[:,2]-hills[:,0])
            assert len(hills)>0 and np.all((normals[:,:2]*(origin-hills[:,0,:2])).sum(axis=1)>0)
    # Catch scenery that overlaps the driving envelope, including the inside of
    # a hairpin or an adjacent stretch high above the road. Sample each face.
    # The new sidewalk and forecourt finish must have the same clearance as
    # painted geometry. Only the road surface, course paving and sea are exempt.
    tri = a['p'][~np.isin(a['c']>>24, [2,3,4])]
    points = np.concatenate([tri.reshape((-1,3)),tri.mean(axis=1),((tri+np.roll(tri,1,axis=1))*.5).reshape((-1,3))])
    dist,j = cKDTree(xyz[:,:2]).query(points[:,:2],distance_upper_bound=10)
    j = np.minimum(j,len(s)-1)
    step = np.gradient(xyz,axis=0)[j]
    along = ((points[:,:2]-xyz[j,:2])*step[:,:2]).sum(axis=1)/(step[:,:2]**2).sum(axis=1)
    h = points[:,2]-xyz[j,2]-along*step[:,2]
    bad = (dist < center[j,4]-.2) & (h>.18) & (h<3.5)
    if np.any(bad):
        print(name,'intrusions',bad.sum(),np.unique(s[j[bad]].astype(int))[:50],flush=True)
        print(points[bad][:3],flush=True)
    assert not np.any(bad)
