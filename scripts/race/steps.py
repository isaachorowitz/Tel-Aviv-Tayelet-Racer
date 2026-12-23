"""Unreal commandlet: run several steps in one editor start. RACE_STEPS=import_art,import_track,bake_race"""
import os,traceback,runpy,time,unreal as u
from pathlib import Path
H=Path(__file__).parent
for s in os.environ.get('RACE_STEPS','').split(','):
    t=time.time()
    try: runpy.run_path(str(H/(s+'.py')),run_name='__main__');u.log('STEP_OK %s %.0fs'%(s,time.time()-t))
    except Exception: u.log_error('STEP_FAIL %s\n%s'%(s,traceback.format_exc()))
u.log('STEPS_DONE')
