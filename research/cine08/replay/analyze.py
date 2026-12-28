import json,collections,hashlib
from pathlib import Path
rows={}
for key,actions in [('um','Up → Menu/OK'),('rd','Right → Down'),('bb','Back → Back'),('rl','Right → Left')]:
 counts=collections.Counter()
 last={}
 for t in (23545,24395,24540,25390,25890):
  batch=json.loads(Path(f'{key}{t}.json').read_text())
  assert batch['omitted']==0
  for event in batch['transactions']:
   if event['operation']!='write':continue
   addr=event['address']
   for name,lo,hi in [('sync_ack',0xfff39144,0xfff39148),('display',0xfff64000,0xfff65000),('image_table',0xfff47000,0xfff48000),('encoder',0xfff5c000,0xfff5d000),('codec',0xfffcc000,0xfffcd000)]:
    if lo<=addr<hi:
     counts[name]+=1;last[name]=round(event['tick']/54000-23400,3)
 rows[key]=dict(keys=actions,writes={k:counts[k] for k in ('sync_ack','display','image_table','encoder','codec')},last_write_ms=last,screen=hashlib.sha256(Path(key+'25390.png').read_bytes()).hexdigest())
print(json.dumps(rows,indent=2))
