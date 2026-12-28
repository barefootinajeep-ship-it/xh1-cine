from model import *
from elf import build
def test(w,h):
 b=create()
 try:
    a=0x18000000
    b.physical_write(a,build('codec','start'))
    b.physical_write(a+1024,struct.pack('<I',0xeafffffe))
    b.physical_write(0x1000000,bytes([40,88,96,160])*(w*h//2))
    for i,v in [(0,w),(1,h),(14,a+1024),(15,a)]:write(b,i,v)
    b.instruction_points(0,[a+1024])
    b.run_core(0,256,1000)
    print(w,b.instruction_event(),b.failure())
    b.instruction_points(0,[])
    b.run_core(0,4000000,1000)
    print('now',b.now,b.failure(),b.physical_read(0x8000000,32).hex())
    print([d['kind'] for d in json.loads(b.run_report())['devices']])
    for k in ['h264','xpp-h264','xpp-h264-encoder','xpp-video-encoder']:
        s=b.device_states(k)
        if len(s)>2:
            state=json.loads(s)[0];print(k,s[:85])
            Path('block-%d-%d.264'%(w,h)).write_bytes(b.physical_read(0x8000000,state['output_bytes']))
 finally:b.close()
for w,h in [(16,16),(640,480),(1280,720),(720,1280),(1088,1920),(1920,1088),(1920,800),(3824,1600),(1600,3824),(3840,2160)]:
 try:test(w,h)
 except Exception as e:print(w,h,str(e)[:320])
