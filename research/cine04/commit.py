from monitor import *
from fujimod._native.emulator import CardMedium
import tempfile
data=Path('master.mov').read_bytes()
check(0<len(data)<=8388608 and b'avc1' in data and b'avcC' in data,'expected AVC movie')
with tempfile.TemporaryDirectory() as t:
 p=Path(t)/'blank'
 p.write_bytes(bytes(len(data)))
 b=open_board({'XH1LAB/CINE.ARM':'CINE.ARM','DCIM/TAKE.TMP':p})
log=dict(boot=run(b,True),writes=[])
movie(b)
card=b.card_medium('sd')
check(card.read('DCIM/TAKE.TMP')==bytes(len(data)),'allocation')
count=(len(data)+32767)//32768
for base in (8224,10271):
 fat=b''.join(card.sector(base+i) for i in range(3))
 chain=struct.unpack_from('<%dI'%count,fat,16)
 check(chain[:-1]==tuple(range(5,4+count)) and chain[-1]>=0xffffff8,'chain')
log['before']=json.loads(b.card_tree('sd'))
b.physical_write(A+0x400000,data.ljust((len(data)+511)//512*512,b'\0'))
b.physical_write(M,struct.pack('<3I',2,0,len(data)))
class Rig:
 cursor=0
 def service(self,op,arg):
    if op==1 and arg==12382:b.physical_write(A+0x4000,card.sector(arg))
    elif op==7:
        n=words(b)[3]
        check(arg==12446+self.cursor and n==min(512,(len(data)+511)//512-self.cursor),'range')
        card.write_sectors(arg,b.physical_read(A+0x400000+self.cursor*512,n*512))
        self.cursor+=n
        log['writes'].append([arg,n])
    elif op==9 and arg==12382:
        raw=b.physical_read(A+0x4000,512)
        old=card.sector(arg)
        check(raw==old[:72]+b'MOV'+old[75:] and card.read('DCIM/TAKE.TMP')==data,'rename')
        card.write_sectors(arg,raw)
    else:raise ValueError([op,arg])
    return 1
run(b,rig=Rig())
check(words(b)[1]==1,'commit')
b.card_insert('sd',card,True,False)
advance(b,13000)
log['after']=json.loads(b.card_tree('sd'))
s=b.card_medium('sd').to_bytes()
readback=b.card_read('sd','DCIM/TAKE.MOV')
check(readback==data==CardMedium.restored(s).read('DCIM/TAKE.MOV'),'readback')
check(b.card_read('sd','XH1LAB/CINE.ARM')==Path('CINE.ARM').read_bytes(),'code')
log['digest']=sha(readback)
print(len(readback),len(log['writes']),log['digest'])
Path('TAKE.MOV').write_bytes(readback)
Path('card.sparse').write_bytes(s)
Path('commit.json').write_text(json.dumps(log,indent=2))
b.close()
