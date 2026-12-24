"""The loading page shows the food of the race while the game downloads. Its words and pictures are the game's own, taken from Balagan.cpp and Survey/UI on every build.
page.py <source folder> <pictures folder> <shell folder of the page>"""
import json,re,shutil,sys
from pathlib import Path
source,art,shell=map(Path,sys.argv[1:4])
rows=re.findall(r'\{TEXT\("([^"]+)"\), TEXT\("([^"]+)"\), TEXT\("([^"]+)"\), TEXT\("(Item_\w+)"\)\}',(source/'TayeletRacer/Race/Balagan.cpp').read_text())
rows=[r for r in rows if (art/(r[3]+'.png')).exists()]
(shell/'items.js').unlink(missing_ok=True)
if not rows: print('WARNING: page.py found no items in Balagan.cpp, so the loading page goes without them');sys.exit()
for r in rows: shutil.copyfile(art/(r[3]+'.png'),shell/(r[3]+'.png'))
(shell/'items.js').write_text('window.food = '+json.dumps(rows,ensure_ascii=False)+';\n')
