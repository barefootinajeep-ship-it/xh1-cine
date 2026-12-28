from pathlib import Path
from status import *
import json,sys,collections
def run(folder):
 path=Path(folder)
 ids={x:n for n,x in queues(d).items()}
 for file in path.glob('writes*.json'):
  rows=json.loads(file.read_text())['records']
  begin=rows[0]['tick']
  seen=collections.defaultdict(int)
  for i,row in enumerate(rows):
   if row.get("tick") is None:continue
   a=row['address']; v=row.get('value',0); p=row['pc'];name=ids.get(a)
   t=(row["tick"]-begin)/54000
   if p==0xd3820c:
    seen[(name,v)]+=1
    if seen[(name,v)]>1 and name in ('saclac','imgdc','movdc','movrsz'):continue
    print('%6.1f %-10s %04x'%(t,name or hex(a),v))
   elif a in (0x1f9b808,0x1f9b80c,0x1f9b858):
    print('%6.1f flag +%x %08x at %x'%(t,a-0x1f9b7ec,v,p))
if __name__=='__main__':run(sys.argv[1])
