"""Replay the X-H1 movie application's menu notifications in isolation."""
from build import locators, need, tables, constants, movie, p32, here, Path, sys
import menu
from check_card import verify_folder
if len(sys.argv)!=3:raise SystemExit('Pass the unpacked R4 directory and original X-H1 2.15 pair')
base=Path(sys.argv[2]).resolve()
verify_folder(Path(sys.argv[1]).resolve())
menu.pair(base)
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM,UC_PROT_READ,UC_PROT_EXEC
from unicorn.arm_const import *
import itertools,random
def run(tag):
    app=(Path(tag).resolve()/'ffboot.bin').read_bytes()
    cpu=Uc(UC_ARCH_ARM,UC_MODE_ARM)
    cpu.mem_map(0,0x3100000)
    cpu.mem_write(0,app)
    cpu.mem_protect(0,0x3100000,UC_PROT_READ|UC_PROT_EXEC)
    for q in (0x10ec000,0x1d0b000):
        cpu.mem_protect(q,0x1000,3)
    cpu.mem_map(0x3400000,0x4000)
    regs=[UC_ARM_REG_R0+i for i in range(13)]+[UC_ARM_REG_SP,UC_ARM_REG_LR,UC_ARM_REG_CPSR,UC_ARM_REG_PC]
    rr=random.Random(0x215)
    pc=locators()[0]['menu_confirm'][0]
    ix=0
    for event,prop,value,status,extra,row,speed in itertools.product(
        [1,2,5,9,0x801,0x8045,0x10001,0xa035],[*range(0x218,0x222),0x4c0,0x121a],
        [1,10,13,14,18,270],[0,0xf7d],[0,1,2],[0x10ece90,0xf6de48,0xf489c8],[0,6,255]):
        msg=[0x2c if extra!=1 else 3,prop,value,0xf000 if extra!=2 else 0xf002]
        regs0=msg+[rr.getrandbits(32) for i in range(8)]+[0x1d0b9a0,0x3402000,0x6090,0x13|(ix%32<<27),pc]
        cpu.reg_write(UC_ARM_REG_CPSR,regs0[15])
        for reg,val in zip(regs,regs0):cpu.reg_write(reg,val)
        cpu.mem_write(0x20bb394+0x52,bytes([speed]))
        cpu.mem_write(0x10ecf44,p32(status))
        cpu.mem_write(0x1377208,p32(event))
        cpu.mem_write(0x12e92d4,p32(row))
        cpu.mem_write(0x1d0b9a0,b'_'*16)
        cpu.emu_start(pc,pc+4,count=100)
        target=regs0[:];target[12]+=16;target[16]+=4
        after=[cpu.reg_read(reg)for reg in regs]
        need(target==after,'register or flags changed '+str(list(zip(target,after))))
        need(cpu.mem_read(0x1d0b9a0,16)==b''.join(p32(x) for x in msg),'native menu message changed')
        val=status
        if event==1 and not extra and prop in (0x219,0x21a,0x21b,0x21d,0x220,0x221):
            val=0xf7d if prop==0x21a and value==14 and row==0x10ece90 and speed==6 else 0
        need(cpu.mem_read(0x10ecf44,4)==p32(val),str((msg,event,status,val)))
        ix+=1
    print('PASS',ix,'notification cases')
if __name__=='__main__':run(sys.argv[1])
