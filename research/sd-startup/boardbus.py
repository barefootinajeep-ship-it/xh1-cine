"""Offline only. Check startup bytes from the virtual card in an isolated CPU."""
from build import HASH,DAT,digest,check,Path,json,sys
from fujimod._native.emulator import Board
from unicorn import Uc,UcError,UC_ARCH_ARM,UC_MODE_ARM,UC_HOOK_CODE,UC_HOOK_MEM_INVALID
from unicorn.arm_const import UC_ARM_REG_PC,UC_CPU_ARM_CORTEX_A7
def run(dat,folder):
    check(digest(dat.read_bytes())==HASH[DAT],'wrong source')
    files={n:{'source':str((folder/n).resolve())} for n in ('ffsys.bin','ffboot.bin')}
    spec=dict(body='xh1',firmware='2.15',firmware_files={'update':str(dat.resolve())},
              boot='sd-card',boot_cache=False,run_to_rec=False,sd_card=dict(present=True,files=files))
    b=Board.open_camera(json.dumps(spec))
    try:
        header=b.card_read('sd','ffsys.bin')
        code=b.card_read('sd','ffboot.bin')
        check(digest(header)==HASH['ffsys.bin'] and digest(code)==HASH['ffboot.bin'],'card mismatch')
        return execute(b,code)
    finally:b.close()
def execute(b,code):
    cpu=Uc(UC_ARCH_ARM,UC_MODE_ARM)
    cpu.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_A7)
    cpu.mem_map(0,len(code))
    cpu.mem_write(0,code)
    io=[]
    base=0xff000000
    def read(u,off,n,user):
        io.append(['read',base+off,n])
        return int.from_bytes(b.mem_read(0,base+off,n),'little')
    def write(u,off,n,value,user):
        io.append(['write',base+off,n])
        b.mem_write(0,base+off,value.to_bytes(n,'little'))
    cpu.mmio_map(base,0x1000000,read,None,write,None)
    trace=[]; visited=set(); total=[0]
    events=[]
    def record(u,address,size,user):
        total[0]+=1
        visited.add(address)
        if len(trace)<2:trace.append(address)
    def stop(u,kind,address,size,value,user):
        events.append(dict(kind=kind,address=address,bytes=size))
        return False
    cpu.hook_add(UC_HOOK_CODE,record)
    cpu.hook_add(UC_HOOK_MEM_INVALID,stop)
    reason='instruction budget'
    try:cpu.emu_start(0,len(code),count=2000000)
    except Exception as e:reason=type(e).__name__+str(e)[:240]
    check(len(trace)>1 and trace[0]==0 and trace[1]==int.from_bytes(code[32:36],'little'),'no reset vector transfer')
    return dict(model='Cortex-A7 isolated simulated handoff',image=digest(code),instructions_started=total[0],
        distinct_addresses=len(visited),stop=reason,unmapped=events,pc=cpu.reg_read(UC_ARM_REG_PC),boot_proven=False,bus_count=len(io),bus_start=io[:5],bus_end=io[-5:])
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
