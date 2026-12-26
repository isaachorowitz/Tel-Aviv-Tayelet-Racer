"""Unreal commandlet: every wave in world/race/audio, loops flagged as loops."""
from pathlib import Path
import sys
import unreal as u
sys.path.insert(0, str(Path(__file__).parent))
from radio import STATIONS
ROOT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).parent;D=ROOT/'world/race/audio';F='/Game/Race/Audio';L=u.EditorAssetLibrary
LOOP=('Crowd','Sea','Skid','Wind','Rumble','Engine_Idle','Engine_Low','Engine_Mid','Engine_High','Music_Balagan','Music_Menu','Music_Pure');tasks=[]
LOOP += ('Alley','Surf','Boulevard','DryWind','Tarmac','Scrub','Motor_Idle','Motor_Low','Motor_Mid','Motor_High')
LOOP += STATIONS
for p in sorted(D.glob('*.wav')):
    a=ROOT/'unreal/Content/Race/Audio'/(p.stem+'.uasset')
    if a.exists() and a.stat().st_mtime>p.stat().st_mtime: continue
    t=u.AssetImportTask()
    for k,v in dict(filename=str(p),destination_path=F,destination_name=p.stem,automated=True,replace_existing=True,save=False).items(): t.set_editor_property(k,v)
    tasks.append(t)
if tasks: u.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
bad=[]
for t in tasks:
    n=t.get_editor_property('destination_name');w=L.load_asset(F+'/'+n)
    if not w: bad.append(n);continue
    w.set_editor_property('looping',n in LOOP);w.set_editor_property('sound_asset_compression_type',u.SoundAssetCompressionType.BINK_AUDIO)
    prime = n.startswith('Music') or n in STATIONS
    w.set_editor_property('loading_behavior',u.SoundWaveLoadingBehavior.PRIME_ON_LOAD if prime else u.SoundWaveLoadingBehavior.RETAIN_ON_LOAD);L.save_loaded_asset(w,False)
u.log('AUDIO_READY ok=%d bad=%s'%(len(tasks)-len(bad),bad))
if bad: raise RuntimeError(bad)
