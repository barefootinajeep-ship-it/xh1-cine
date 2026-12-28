from test import *
from params import header
body=build('record','record')
loader=build('load','start')
h,offsets=header()
check(offsets==[154,278] and len(body)<=12288 and len(h)==4096,'layout')
image=body.ljust(12288,b'\0')+h
Path('CINE.ARM').write_bytes(image)
print(len(body),len(loader),flush=True)
b=board('CINE.ARM')
db=b.card_read('sd','FFDB/FFXFER.DAT')
before=json.loads(b.card_tree('sd'))
b.physical_write(A,loader)
try:
 result=call(b,A,limit=1500000000)
 diag=struct.unpack('<3I',b.physical_read(A+0x5000,12))
 print(result,diag,flush=True)
 check(result==120,'record')
 check(b.physical_read(0x18100000,len(body))==body,'resident')
 after=json.loads(b.card_tree('sd'))
 check(b.card_read('sd','FFDB/FFXFER.DAT')==db and b.card_read('sd','XH1LAB/CINE.ARM')==image,'other files')
 mov=b.card_read('sd','DCIM/TAKE.MOV')
 Path('TAKE.MOV').write_bytes(mov)
 Path('card.sparse').write_bytes(b.card_medium('sd').to_bytes())
 Path('result.json').write_text(json.dumps(dict(before=before,after=after,digest=sha(mov),module=sha(image),diag=diag,ticks=b.now),indent=1))
 print(sha(mov))
finally:
 print(b.failure(),b.physical_read(A+0x5000,12),json.loads(b.device_states('xpp-sd'))[0]['host']['registers'][:32])
 b.close()
