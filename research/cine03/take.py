from monitor import *
from chart import sensor
from mov import header
import io
sys.path.insert(0,str(Path(os.environ['REF'])/'v9/release'))
from port import PortAxis,Family
def put(addr,*v):b.physical_write(addr,struct.pack('<'+'I'*len(v),*v))
class Rig:
 def __init__(self):
    self.axis=PortAxis()
    self.card=b.card_medium('sd')
    self.next=12454
    check(self.card.read('DCIM/TAKE.TMP')==bytes(8388608),'reservation')
    for start in (8224,10271):
        fat=b''.join(self.card.sector(start+j) for j in range(3))
        chain=struct.unpack_from('<256I',fat,16)
        check(chain[:-1]==tuple(range(5,260)) and chain[-1]>=0xffffff8,'allocation')
    self.axis.request(12000,Family.SPEED,6000)
 def service(self,op,arg):
    if op==1:
        check(arg==12382,'dir')
        b.physical_write(A+0x4000,self.card.sector(arg))
    elif op==4:return self.axis.request(ms,Family.FEEDBACK)
    elif op==5:
        check(arg<=4000,'travel')
        self.axis.request(ms,Family.TARGET,arg)
    elif op==6:
        check(arg==i,'frame')
        raw=b.physical_read(A+0x600000,956*400*4)
        check(raw==im.crop((2,70,958,470)).tobytes(),'bad crop')
        buf=io.BytesIO()
        Image.frombytes('RGBA',(956,400),raw).convert('RGB').save(buf,'JPEG',quality=78,subsampling=2)
        self.jpeg=buf.getvalue()
        return len(self.jpeg)
    elif op==7:
        n=words(b)[54]
        check(arg==self.next and arg+n<=28830 and n==(len(self.jpeg)+511)//512,'data')
        self.card.write_sectors(arg,self.jpeg.ljust(n*512,b'\0'))
        self.next+=n
    elif op==8:
        check(i==120 and arg==8,'header')
        self.card.write_sectors(12446,b.physical_read(A+0x20000,4096))
    elif op==9:
        check(i==120 and arg==12382,'commit')
        raw=b.physical_read(A+0x4000,512)
        old=self.card.sector(arg)
        check(raw==old[:72]+b'MOV'+old[75:],'rename')
        self.card.write_sectors(arg,raw)
    else:raise ValueError(op)
    return 1
Path('reserve').write_bytes(bytes(8388608))
b=open_board({'XH1LAB/CINE.ARM':'CINE.ARM','DCIM/TAKE.TMP':'reserve'})
log=dict(boot=run(b,True),frames=[])
check(words(b)[1]==0x43494e45,'boot')
movie(b)
rig=Rig()
head,offsets=header()
b.physical_write(A+0x20000,head)
put(M+200,*offsets)
for i in range(121):
 ms=12100+i*1000//24
 pos=rig.axis.position(ms)
 if i<120:
    im=sensor(i,pos).convert('RGBA')
    buf=io.BytesIO()
    im.convert('RGB').resize((720,406)).crop((0,0,720,406)).save(buf,'BMP')
    b.set_scene_picture(bmp=buf.getvalue())
    b.physical_write(A+0x300000,im.tobytes())
 advance(b,ms)
 if not i:display(b).save('lcd.png')
 b.physical_write(A+0x100000,display(b).tobytes())
 put(M,i+1,0,ms)
 r=run(b,rig=rig)
 w=words(b)
 check(w[1]==(1 if i<120 else 2),str(w[:20]))
 if i==120:break
 row=dict(i=i,ms=ms,position=pos,plane=2900 if i<60 else 1100,goal=w[13],meter=w[16:24],af=w[24:31],hits=r['hits'],jpg=sha(rig.jpeg),seq=b.display_frames()[0][1])
 log['frames'].append(row)
 if i%3==0:print(i,pos,w[13],w[16:20],w[24:26],b.now//54000,flush=True)
log['events']=rig.axis.events
log['before']=json.loads(b.card_tree('sd'))
b.card_insert('sd',rig.card,True,False)
advance(b,17600)
log['after']=json.loads(b.card_tree('sd'))
clip=b.card_read('sd','DCIM/TAKE.MOV')
check(clip==rig.card.read('DCIM/TAKE.MOV'),'media')
check(b.card_read('sd','XH1LAB/CINE.ARM')==Path('CINE.ARM').read_bytes(),'code')
log['sha256']=sha(clip)
Path('TAKE.MOV').write_bytes(clip)
Path('take.json').write_text(json.dumps(log,indent=1))
Path('card.sparse').write_bytes(b.card_medium('sd').to_bytes())
b.close()
