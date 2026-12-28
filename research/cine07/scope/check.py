from pathlib import Path
import json,struct,sys,hashlib
def check(ok,why):
 if not ok:raise ValueError(why)
def sha(x):return hashlib.sha256(x).hexdigest()
p=Path('.')
r=json.loads((p/'result.json').read_text())
clip=(p/'TAKE.MOV').read_bytes()
check(sha(clip)==r['digest'] and len(clip)==16777216,'clip')
check(r['before']['revision']<r['after']['revision'] and not r['after']['fault_history'],'card')
check(sha((p/'CINE.ARM').read_bytes())==r['module'],'guest')
if '--card' in sys.argv:
 from fujimod._native.emulator import CardMedium
 m=CardMedium.restored((p/'card.sparse').read_bytes())
 check(m.read('DCIM/TAKE.MOV')==clip and sha(m.read('XH1LAB/CINE.ARM'))==r['module'],'restored media')
 print('Restored movie and resident module verified')
sizes=struct.unpack_from('>120I',clip,clip.index(b'stsz')+16)
offsets=struct.unpack_from('>120I',clip,clip.index(b'stco')+12)
end=4096
for i,(off,n) in enumerate(zip(offsets,sizes)):
 check(off==end and int.from_bytes(clip[off:off+4],'big')==n-4 and clip[off+4]==(65 if i else 101),'sample')
 end=off+((n+511)//512)*512
check(end==r['diag'][2]*512,'write count')
print('120 AVC samples verified')
