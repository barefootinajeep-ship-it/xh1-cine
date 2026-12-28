"""Drive the isolated OpenFugaku XPP Rust word handler with lab CPU requests."""
from axis import ROOT,PORT,RATE,Family,Reading,c,sys
lib=c.CDLL(str(ROOT/('libxh1port.dylib' if sys.platform=='darwin' else 'libxh1port.so')))
lib.rig_size.restype=c.c_size_t
lib.rig_init.argtypes=[c.c_void_p,c.c_uint64,c.c_bool]
lib.rig_init.restype=None
lib.rig_exchange.argtypes=[c.c_void_p,c.c_uint64,c.c_uint32,c.c_bool]
lib.rig_exchange.restype=c.c_uint64

def seal(w):
    check=sum((w>>n)&31 for n in (7,12,17,22,27))+((w>>6)&1)
    return (w&~63)|((check&31)<<1)
class Port:
    def __init__(self,base=PORT,active=True):
        self.buffer=(c.c_uint64*((lib.rig_size()+7)//8))()
        lib.rig_init(self.buffer,base,active)
    def wire(self,tick,word=None):
        if not 0<=tick<2**64:raise ValueError('tick')
        r=lib.rig_exchange(self.buffer,tick,word or 0,word is not None)
        if r==2**64-1:raise ValueError('port clock or state')
        self.position=(r>>32)&65535
        self.ready=bool(r>>48)
        return r&0xffffffff
    def transaction(self,tick,cmd,payload=0):
        if not 0<cmd<512 or not 0<=payload<65536:raise ValueError('word')
        self.wire(tick,seal(payload<<16|cmd<<6))
        if self.wire(tick,seal(0x08008000|cmd<<6))!=seal(0x08008000|cmd<<6):
            raise RuntimeError('missing acknowledgement')
        reply=self.wire(tick,0)
        if (reply>>6)&511!=cmd or seal(reply)!=reply:raise RuntimeError('wrong reply')
        self.wire(tick,seal(0x08008000))
        return reply>>16
class PortAxis:
    def __init__(self):
        self.port=Port()
        self.last=0
        self.events=[]
        self.reported=None
        self.target=2000
        self.reads=0
    def position(self,ms):
        if type(ms)!=int or not self.last<=ms<=0xffffffff:raise ValueError('clock')
        self.last=ms
        self.port.wire(ms*RATE)
        return self.port.position
    def request(self,ms,family,value=0):
        pos=self.position(ms)
        answer=self.port.transaction(ms*RATE,int(family),value)
        if family in (Family.FEEDBACK,Family.FOCUS_STATE):
            self.reads+=1
            if answer!=pos:raise RuntimeError('readback mismatch')
            self.reported=Reading(ms,answer)
        if family==Family.TARGET:self.target=max(0,min(4000,c.c_int16(value).value))
        if family==Family.STOP:self.target=pos
        self.events.append(dict(ms=ms,family=family.name,request=value,reply=answer,position=pos,target=self.target))
        return answer
