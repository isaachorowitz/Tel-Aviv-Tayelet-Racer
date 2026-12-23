"""Unreal commandlet: rebuilds the painted facade material of the distant blocks and the beach sand, from the city's own recipe."""
import sys,unreal as u;from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import materials as M
M.graph('Elevation',{'Plaster_diff':u.EditorAssetLibrary.load_asset(M.DEST+'/T_Plaster_diff')},M.climate())
M.graph('Sand',{'Sand_'+k:u.EditorAssetLibrary.load_asset(M.DEST+'/T_Sand_'+k) for k in('diff','nor_dx','rough')},M.climate())
