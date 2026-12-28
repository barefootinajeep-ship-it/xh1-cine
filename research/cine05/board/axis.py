"""Bind the native Rust XPP experiment to the lab ARM CPU, independent of stock."""
import sys,ctypes as c
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'v7'))
from focus_axis import Family,Reading
PORT=0xfff28000
RATE=54000
class Focus(c.Structure):
    _fields_=[(k,c.c_uint64) for k in 'tick start origin position target speed moving_speed targets reads stops'.split()]
ptr=c.POINTER(Focus)
lib=c.CDLL(str(ROOT/('libxh1focus.dylib' if sys.platform=='darwin' else 'libxh1focus.so')))
def bind(name,returns,*args):
    fn=getattr(lib,'axis_'+name)
    fn.argtypes=args
    fn.restype=returns
    return fn
reset=bind('reset',None,ptr)
sample=bind('sample',c.c_int32,ptr,c.c_uint64)
send=bind('request',c.c_int32,ptr,c.c_uint64,c.c_uint64,c.c_uint32,c.c_uint16)
end=bind('end',c.c_uint64,ptr)
if bind('size',c.c_size_t)()!=c.sizeof(Focus):raise RuntimeError('incompatible axis')
class RustAxis:
    def __init__(self):
        self.state=Focus()
        reset(self.state)
        self.events=[]
        self.last=0
        self.reported=None
    def position(self,ms):
        if type(ms)!=int or not self.last<=ms<=0xffffffff:raise ValueError('clock')
        self.last=ms
        value=sample(self.state,ms*RATE)
        if value<0:raise RuntimeError('invalid axis state')
        return value
    def request(self,ms,family,value=0):
        if type(value)!=int or not 0<=value<=65535:raise ValueError('payload')
        pos=self.position(ms)
        reply=send(self.state,PORT,ms*RATE,int(family),value)
        if reply<0:raise RuntimeError('invalid request')
        if family in (Family.FEEDBACK,Family.FOCUS_STATE):self.reported=Reading(ms,reply)
        self.events.append(dict(ms=ms,family=family.name,request=value,reply=reply,
                position=pos,target=self.state.target))
        return reply
