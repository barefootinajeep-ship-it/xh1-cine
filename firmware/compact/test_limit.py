"""Run the real application loss handler and its native limiter in an ARM interpreter."""
import json,sys,struct,itertools
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_PROT_READ, UC_PROT_WRITE, UC_PROT_EXEC
from unicorn.arm_const import UC_ARM_REG_CPSR,UC_ARM_REG_PC
from application import get_image, apply, SETTINGS
from mode_data import need, p32
from check_arm import REGISTERS, STATE
from sensor import PRESSURE, STOP

LOSS_ROUTINE=0x18d8d78
ACTIVE=0x1efe9e8
STAGE=0x1d59254
STREAM=0x3450000
FRAME=0x3480000
BANK=0x34a0000
SP=0x34d0000
EXIT=0x6090

def run(app):
    arm=Uc(UC_ARCH_ARM,UC_MODE_ARM)
    arm.mem_map(0,0x3100000)
    arm.mem_write(0,bytes(app))
    arm.mem_protect(0,0x3100000,UC_PROT_READ|UC_PROT_EXEC)
    arm.mem_map(0x3400000,0xe0000)
    arm.mem_protect(0x1efe000,0x1000,UC_PROT_READ|UC_PROT_WRITE)
    def store(a,v):arm.mem_write(a,p32(v))
    def read(a):return int.from_bytes(arm.mem_read(a,4),'little')
    store(0x1efe9e4,ACTIVE)
    store(0x1f0edfc,BANK)
    store(BANK+0x100d8,FRAME)
    store(FRAME+0x3b00,ACTIVE+8)
    store(FRAME+0x3b04,STREAM)
    arm.mem_write(FRAME+0x36a,b'\2')
    arm.mem_write(STREAM+0xf1d8,b'A')
    arm.mem_write(ACTIVE+0x1a0,b'\0')
    store(STREAM+0xf1b8,0)
    store(ACTIVE+0x118,54000)
    hits=checks=aborts=0
    valid=(1,1,2,6,1)
    for key,menu in [(0,valid),(0xf7d,valid),(0xf7d,(1,1,2,5,1)),(0xf7d,(1,1,0,6,1)),(0xf7d,(1,0,2,6,1))]:
        store(SETTINGS+4,key)
        for i,k in zip((0,2,0x49,0x52,0x58),menu):arm.mem_write(STATE+i,bytes([k]))
        for state in [bytes([2,1,5,0,2]),bytes([1,1,5,2,0]),bytes([2,1,3,0,2]),bytes([2,1,5,0,3]),bytes([4,1,6,0,3])]:
            arm.mem_write(STAGE,state)
            for losses,n,maximum in itertools.product((0,1,2,3,29,30,31),(0,9,57,58,59,60,61,119,120,53999),(60,120,54000,0xffffffff)):
                store(ACTIVE+0x1c0,losses)
                store(ACTIVE+0x10c,maximum)
                store(STREAM+0xf1bc,n)
                before=[0x12000000+i for i in range(13)]+[SP,EXIT,0x20000013,LOSS_ROUTINE]
                arm.reg_write(UC_ARM_REG_CPSR,0x20000013)
                for k,v in zip(REGISTERS,before):arm.reg_write(k,v)
                arm.emu_start(LOSS_ROUTINE,EXIT,count=450)
                regs=[arm.reg_read(k)for k in REGISTERS]
                need(regs[-1]==EXIT and regs[1:3]+regs[4:15]==before[1:3]+before[4:15],'register use')
                need(read(ACTIVE+0x1c0)==losses+1,'miss counter')
                need(regs[0]==int(losses>=30),'native 31st miss reaction')
                hit=key==0xf7d and menu==valid and state==bytes([2,1,5,0,2]) and losses==1
                result=read(ACTIVE+0x10c)
                ceiling=min(maximum,((n+1)//60+1)*60) if hit else maximum
                need(result==ceiling,(losses,n,maximum,ceiling,result))
                checks+=1
                hits+=result<maximum
                aborts+=regs[0]
    return dict(cases=checks,strictly_lowered=hits,unchanged_native_aborts=aborts)
if __name__=='__main__':
    b=get_image(sys.argv[1])
    app=apply(b,json.loads(Path(sys.argv[2]).read_text()))
    print(json.dumps(run(app),sort_keys=True))
