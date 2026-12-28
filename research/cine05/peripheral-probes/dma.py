from cpu import *
from elf import build
A=0x18000000
def call(b,addr,*args,limit=5000000):
 v=urr(b)
 try:
    write(b,'Cpsr',v[0]&~32|192)
    for i,x in enumerate(args):write(b,i,x)
    write(b,13,A+0xfff0);write(b,14,A+0x4000);write(b,15,addr)
    b.instruction_points(0,[A+0x4000])
    b.run_core(0,limit,b.boot_quantum)
    check(b.instruction_event()==(0,A+0x4000),str(urr(b)))
    return read(b,0)
 finally:
    b.instruction_points(0,[])
    restore(b,v)
if __name__=='__main__':
 b=open_board({'XH1LAB/CINE.ARM':'../v4/CINE.ARM'})
 movie(b)
 for i in range(0,4096,16):
    try:t=b.translate(0,i<<20,'read')
    except:continue
    if 0x80000000<=t<0xc0000000:print(hex(i<<20),hex(t),flush=True)
 b.physical_write(A,build('sd_dma','job'))
 b.physical_write(A+0x4000,struct.pack('<I',0xeafffffe))
 for op in (0,1):
    try:
        print(call(b,A,op,8192,1),b.physical_read(0x19000000,16),b.card_medium('sd').sector(8192)[:16],flush=True)
    finally:
        print(struct.unpack('<32I',b.physical_read(A+0x5000,128)),b.failure(),flush=True)
        print(str(json.loads(b.device_states('xpp-sd'))[0]['host']['registers'][:32]))
        print(json.loads(b.device_states("xpp-sd"))[0]["host"]["request"],b.now,flush=True)
 b.close()
