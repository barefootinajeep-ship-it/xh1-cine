"""Offline smaller-raster experiment on 2.15. No startup change or SD packaging."""
from pathlib import Path
import struct
d=Path(__file__).resolve().parent
src=d.parent/'r6'
def source(p):return (src/p).read_text()
def put(p,s): (d/p).write_text(s)
def movw(reg,n):
    return struct.pack('<I',0xe3000000|(reg<<12)|((n&0xf000)<<4)|(n&4095))
def generate():
    w,h=3136,1312
    left=(6144-w)//2
    top=40+(1632-h)//2
    assert left==1504 and top==200 and w*2%128==0 and (w//16)*(h//16)*60000<=983040*1001
    a=source('application.py').replace('3824 x 1600','3136 x 1312').replace('4K 2.39:1','3K 2.39:1')
    put('application.py',a)
    x=source('badges.py')
    x=x.replace('    return encode(frame, row)','    return encode(frame, fit(row[12:], 3.5, 62.0, -28.0, -4.0))')
    put('badges.py',x)
    for f in ['movie_ui.S','check_arm.py','test_sensor.py','test_limit.py']:put(f,source(f))
    put('test_sensor.py',source('test_sensor.py').replace('{3:56 if selected else 0}','{3:40+(s.ACTIVE-1312)//2 if selected else 0}'))
    s=source('sensor.S').replace('moveq r3,#56','moveq r3,#200')
    put('sensor.S',s)
    put('sensor.py',source('sensor.py').replace('CROP = 56','CROP = 200').replace('(ACTIVE-1600)','(ACTIVE-1312)'))
    for name in ('mode_data.py','scope.S','recorder_tests.py'):
        s=source(name)
        for a,b in [(3824,w),(1600,h),(1152,left),(3823,w-1),(1599,h-1),(7648,w*2)]:
            s=s.replace(str(a),str(b))
        put(name,s)
    fields={0x10af694:struct.pack('<I',h),0x10afbac:struct.pack('<I',w),
            0x186198c:movw(2,w*2),0x1861994:movw(2,h),0x18dca18:movw(3,w),
            0x18dca20:movw(3,h),0x1a50bf8:movw(3,left),0x1a50c08:movw(3,w),
            0x1a50c10:movw(3,h),0x1cf3864:struct.pack('<I',51),
            0x1bd79f0:struct.pack('<16H',6144,h,*([left,0,w,h]*3),w//32,h//32)}
    for i in range(12):fields[0x1bc5054+28*i]=struct.pack('<3I',2*w,2*w,h)
    lines=[]
    for line in source('movie.fields').splitlines():
        addr,status,old,new=line.split()
        if status!='matched':continue
        addr=int(addr,16)
        if addr in fields:new=fields.pop(addr).hex()
        assert len(old)==len(new)
        lines.append(f'{addr:08x} {status} {old} {new}')
    assert not fields and len(lines)==38
    put('movie.fields','\n'.join(lines)+'\n')
if __name__=='__main__':generate()
