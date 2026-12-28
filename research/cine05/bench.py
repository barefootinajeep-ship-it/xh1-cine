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
