import json,sys
from pathlib import Path
from collections import Counter
w=next(Path(sys.argv[1]).glob('writes*.json'))
data=json.loads(w.read_text())
print('records',len(data['records']),data.get('violation'))
vs=(3840,2160,4096,3824,1600,5248,3920,1648,0x1011,0x1440,0x8700f00,0x8701000,0x086f0eff,0x63f0eef,0x9805ed48,0x110009,0x5ed48)
seen=set()
for r in data['records']:
 a=r['address'];pc=r['pc'];v=r['value']
 if v in vs and (pc,v) not in seen:
  seen.add((pc,v))
  print('%.2f %x %x %x'%(r['tick']/54000,a,pc,v))
