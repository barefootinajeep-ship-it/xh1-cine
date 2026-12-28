import json,sys,pathlib
from collections import Counter
def rows(p):
 return json.loads(next(pathlib.Path(p).glob('writes-*.json')).read_text())['records']
for p in sys.argv[1:]:
 print(p)
 for r in rows(p):
  a=r['address'];v=r.get('value')
  if a==0x1d59256 and r["source"]=="cpu-write" or (v in (0x18344f8,0x12aa,0x12ab)):
   print('%.3f %x %x %4x %s'%(r['tick']/54000,r['pc'] or 0,a,v,r['source']))
