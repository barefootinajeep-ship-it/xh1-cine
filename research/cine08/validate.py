"""Fail unless a stock run both exercised the encoder and exported an AVC scope movie."""
import json,struct,sys
from pathlib import Path
def walk(items):
 for item in items:
  if item['kind']=='file' and item['path'].lower().endswith('.mov'):
   yield item
  yield from walk(item.get('children',[]))
def boxes(data):
 while data:
  if len(data)<8:raise ValueError('short atom header')
  size,tag=struct.unpack_from('>I4s',data);head=8
  if size==1:size,=struct.unpack_from('>Q',data,8);head=16
  if size==0:size=len(data)
  if not head<=size<=len(data):raise ValueError('invalid atom size')
  yield tag,data[head:size];data=data[size:]
def find(data,path):
 if not path:yield data;return
 for k,v in boxes(data):
  if k==path[0]:yield from find(v,path[1:])
def check(data):
 if not any(len(a)>0 for a in find(data,[b'mdat'])):return False
 for stbl in find(data,[b'moov',b'trak',b'mdia',b'minf',b'stbl']):
  if not any(struct.unpack_from('>I',sz,8)[0]>1 for sz in find(stbl,[b'stsz'])):continue
  for desc in find(stbl,[b'stsd']):
   for codec,entry in boxes(desc[8:]):
    if codec==b'avc1' and struct.unpack_from('>HH',entry,24)==(3824,1600) and any(find(entry[78:],[b'avcC'])):return True
 return False
if __name__=='__main__':
 rows=[json.loads(line) for line in open('native.jsonl')]
 io=next(r for r in rows if 'codec_page' in r)
 tree=rows[-1]['tree']; clips=list(walk(tree['entries']))
 frames=max(r['frames'] for r in rows if 'frames' in r)
 print('Virtual card files ending in MOV',len(clips),'encoder frames',frames,'transactions',io)
 if not tree['present'] or tree['fault_history'] or io['omitted']:sys.exit('Incomplete run')
 if not clips:sys.exit('FAIL — no recorded MOV')
 if not (io['codec_page'] or io['encoder_page']):sys.exit('FAIL — no codec activity')
 for i,m in enumerate(clips):
  data=Path(f'native/stock-{i}.MOV').read_bytes()
  if m['bytes']==len(data) and check(data):print('Candidate found. Decode and verify pixels before claiming success.');break
 else:sys.exit('FAIL — no matching AVC video track')
