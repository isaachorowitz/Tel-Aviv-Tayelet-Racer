"""Unreal commandlet: the racing surface and the city meshes it was cut out of."""
from pathlib import Path
import json,runpy,unreal as u
ROOT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).parent;W=ROOT/'world/race/world'
L=u.EditorAssetLibrary;D=json.loads((ROOT/'world/race/track.json').read_text())
STAMP=W/'imported.json';done=json.loads(STAMP.read_text()) if STAMP.exists() else {}
A='/Game/City/FrishmanArt/M_'
SLOT={'TrackWalk':['/Game/Race/Materials/M_PromTrack','Line','Slab'],'TrackWave':['/Game/Race/Materials/M_CloreTrack','Line','Slab'],'TrackRoad':['/Game/Race/Materials/M_Road','Line','Slab'],'TrackLink':['/Game/Race/Materials/M_Road','Line','Slab']}
def original(n):
    for f in('FrishmanMeshes','Meshes'):
        p='/Game/City/%s/%s'%(f,n)
        if L.does_asset_exist(p): return L.load_asset(p)
def order(f):
    """Slots in the order they first appear: the importer lists a mesh's materials that way."""
    b=f.read_bytes();k=int.from_bytes(b[4:8],'little');return list(dict.fromkeys(memoryview(b)[8:8+k*76].cast('i')[18::19].tolist()))
def source(n): return next(p for p in(ROOT/'world/frishman'/(n+'.tlv'),ROOT/'world/unreal'/(n+'.tlv')) if p.exists())
def slots(n,o):
    """The original's materials, put back by slot number."""
    q=order(source(n));m=[x.material_interface for x in o.static_materials];r=[None]*(max(q)+1)
    for a,b in zip(q,m): r[a]=b
    return r
ok=0;bad=[];painted=0
rows=[(r['name'],[L.load_asset(k if k[0]=='/' else A+k) for k in SLOT[r['style']]],True,False,1.) for r in D['track']]
for was,r in D['carved'].items():
    if not r['name']: continue
    o=original(was)
    if not o: bad.append(was);continue
    rows.append((r['name'],slots(was,o),r['physics'],r['nanite'],r.get('field',.05)))
for r in D.get('variants',[]):
    o=original(r['like'])
    if o: rows.append((r['name'],slots(r['like'],o),False,False,.075))
wait=[]
def flush():
    if not wait: return
    bad.extend(u.CityBuilder.close_survey_batch())
    for n in wait: done[n]=(W/(n+'.tlv')).stat().st_mtime
    STAMP.write_text(json.dumps(done));wait.clear();u.log('TRACK_IN %d/%d'%(ok,len(rows)))
for n,mats,phys,nan,field in rows:
    f=W/(n+'.tlv');p='/Game/Race/World/'+n
    if done.get(n)==f.stat().st_mtime and L.does_asset_exist(p):
        ok+=1;a=L.load_asset(p);want=[mats[k] for k in order(f)]
        if [x.material_interface for x in a.static_materials]!=want and len(want)==len(a.static_materials):
            for i,m in enumerate(want): a.set_material(i,m)
            L.save_loaded_asset(a,False);painted+=1
        continue
    if not wait: u.CityBuilder.open_survey_batch()
    if u.CityBuilder.import_survey_mesh(p,str(f),mats,phys,nan,float(field)): wait.append(n);ok+=1
    else: bad.append(n)
    if len(wait)>=32: flush()
flush();u.log('TRACK_READY ok=%d repainted=%d bad=%s'%(ok,painted,bad))
