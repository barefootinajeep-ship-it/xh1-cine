"""Exercise the actual R4 timecode math independently. No device or movie I/O."""
from pathlib import Path
import json, struct, sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_PROT_EXEC, UC_PROT_READ
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_CPSR, UC_ARM_REG_PC,
                              UC_ARM_REG_LR, UC_ARM_REG_SP)
from build import calls, p32, menu
from check_card import BUILD, require, verify_folder

def test(pair, base):
    verify_folder(pair)
    _,stock=menu.pair(base)
    candidate=(pair/'ffboot.bin').read_bytes()
    sp=0x3402000
    time=0x3403000
    dest=time+16
    sentinel=0x6090
    def machine(blob):
        vm=Uc(UC_ARCH_ARM,UC_MODE_ARM)
        vm.mem_map(0,0x3100000)
        vm.mem_write(0,blob)
        vm.mem_protect(0,0x3100000,UC_PROT_READ|UC_PROT_EXEC)
        vm.mem_map(0x3400000,0x4000)
        return vm
    old=machine(stock)
    now=machine(candidate)
    def select(key,base_tuple,speed):
        now.mem_write(0x10ecf44,p32(key))
        for off,n in zip((0,2,0x49,0x58,0x52),(*base_tuple,speed)):
            now.mem_write(0x20bb394+off,bytes([n]))
    def run(vm,pc,args,*,call=False,tc=(0,0,0,0)):
        end=pc+4 if call else sentinel
        vm.reg_write(UC_ARM_REG_CPSR,0x60000013)
        vm.reg_write(UC_ARM_REG_SP,sp)
        vm.reg_write(UC_ARM_REG_LR,sentinel)
        for k in range(13):vm.reg_write(UC_ARM_REG_R0+k,args[k] if k<len(args) else 0x11223344+k)
        vm.mem_write(time,struct.pack('<4H',*tc)+bytes(8)+b'_'*16)
        vm.emu_start(pc,end,count=512)
        require(vm.reg_read(UC_ARM_REG_PC)==end and vm.reg_read(UC_ARM_REG_SP)==sp,'unbalanced timecode call')
        require(all(vm.reg_read(UC_ARM_REG_R0+i)==0x11223344+i for i in range(4,12)),'callee-saved register')
        require(vm.mem_read(time,8)==struct.pack('<4H',*tc),'input changed')
        return vm.reg_read(UC_ARM_REG_R0),bytes(vm.mem_read(dest,8))
    # These are three movie-recorder calls into Fuji's clock conversion utilities.
    save,load,df=[calls[k][0] for k in ('tc_save','tc_resume','tc_resume_df')]
    target=(1,1,2,1)
    select(0xf7d,target,6)
    n=0
    for ms in range(1000):
        for active,step in ((load,0),(df,1)):
            value,_=run(now,active,[60,step,time],call=True,tc=(0,0,0,ms))
            require(value==ms*60//1000,'wrong frame for millisecond %s'%ms)
            n+=1
    for frame in range(60):
        ms,_=run(now,save,[60,frame],call=True)
        require(ms==(frame*1000+59)//60 and ms<1000,'wrong millisecond')
        v,_=run(now,load,[60,0,time],call=True,tc=(0,0,0,ms))
        require(v==frame,'fraction lost during round trip')
    restored=native=0
    for key,slot,speed in [(0xf7d,target,6),(0,target,6),(0xf7d,target,0),(0xf7d,(1,1,1,1),6)]:
        select(key,slot,speed)
        on=key==0xf7d and slot==target and speed==6
        if not on:
            for rate in (24,25,30,50,60):
                for frame in range(rate//2 if rate>30 else rate):
                    a=[rate,frame]
                    require(run(now,save,a,call=True)==run(old,save,a,call=True),'standard clock save')
                    native+=1
                for ms in range(0,1000,17):
                    for pc,drop in ((load,0),(df,1)):
                        args=[rate,drop,time]
                        opts=dict(call=True,tc=(0,0,0,ms))
                        require(run(now,pc,args,**opts)==run(old,pc,args,**opts),'standard clock restore')
                        native+=1
        # Check the two reciprocal native HH:MM:SS:FF routines and day rollover boundary.
        rate=60 if on else 24
        for h,m,s in [(0,0,0),(0,0,1),(0,1,0),(1,2,3),(23,59,59)]:
            for frame in range(rate):
                tc=(h,m,s,frame)
                count=((h*60+m)*60+s)*rate+frame
                _,out=run(now,0x18d5310,[time,2,1,dest],tc=tc)
                require(out[:4]==p32(count),'timecode forward conversion')
                _,out=run(now,0x18d53b0,[count,2,1,dest])
                require(out==struct.pack('<4H',*tc),'timecode reverse conversion')
                restored+=1
    return dict(sha256=BUILD,full_millisecond_checks=n,round_trip_frames=60,
                clock_round_trips=restored,native_comparisons=native)

if __name__=='__main__':
    print(json.dumps(test(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
