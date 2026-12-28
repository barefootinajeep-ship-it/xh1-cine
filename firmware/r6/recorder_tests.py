"""Preserve the recorder arithmetic, timecode and mode isolation tests in the offline workflow."""
import itertools, random, struct
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_PROT_READ, UC_PROT_EXEC
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R3, UC_ARM_REG_R5, UC_ARM_REG_CPSR,
                                UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP)
from mode_data import CODE, p32, locators, need, tables, constants, movie, calls

require = need


def arithmetic(b, app):
    slots = [[1,1,2,1],[1,1,1,1],[0,3,1,0],[1,1,2,0],[1,0,2,1],[0,1,2,1],[2,5,1,0],[0,0,1,1]]
    mask = range(32)
    points = locators()[0]
    stock=Uc(UC_ARCH_ARM,UC_MODE_ARM)
    cinema=Uc(UC_ARCH_ARM,UC_MODE_ARM)
    for arm,blob in ((stock,b),(cinema,app)):
        arm.mem_map(0,0x3100000)
        arm.mem_write(0,blob)
        arm.mem_protect(0,0x3100000,UC_PROT_READ|UC_PROT_EXEC)
        arm.mem_map(0x3400000,0x4000)
    regs=[UC_ARM_REG_R0+i for i in range(13)]+[UC_ARM_REG_SP,UC_ARM_REG_LR,UC_ARM_REG_CPSR,UC_ARM_REG_PC]
    rr=random.Random(215)
    bank_map={0x1bd7850:0x30db280,0x1bd7990:0x30db3c0,0x1bd7db8:0x30db7e8,0x1bd7ef8:0x30db928,0x1bc2880:0x30dba00}
    expected={a:new for a,old,new in movie() if a in constants.values()}
    total=0
    for slot,status in [(s,v) for s in slots for v in (0,0xf7d)]+[([1,1,2,1],0xf7c),([1,1,2,1],0x1000f7d)]:
        cinema.mem_write(0x10ecf44,p32(status))
        cinema.mem_write(0x20bb394+0x52,bytes([6]))
        active=status==0xf7d and slot==[1,1,2,1]
        for at,v in zip([0,2,0x49,0x58],slot):
            cinema.mem_write(0x20bb394+at,bytes([v]))
        for level in mask:
            for name,(a,old) in points.items():
                if name.startswith('menu_') or name in ('tc_save','tc_resume','tc_resume_df'):continue
                before=[rr.getrandbits(32) for x in range(13)]+[0x3402000,0x6090,0x13 | (level<<27),a]
                end=a+len(old)
                if name in ('width','height'):
                    before[0]=34 if level%2 else 32
                    before[3]=0x10afb24 if name=='width' else 0x10af60c
                if name in ('timing_row','timing_ptr'):
                    before[5 if name=='timing_row' else 3]=0x1cf385c if level%2 else 0x1cf3894
                state=[]
                for arm in (stock,cinema):
                    arm.reg_write(UC_ARM_REG_CPSR,before[15])
                    for reg,val in zip(regs,before):arm.reg_write(reg,val)
                    arm.mem_write(0x3402000,p32(0x5252)+p32(end))
                    if arm is stock and a in expected:
                        arm.mem_write(a,expected[a] if active else old)
                        arm.ctl_remove_cache(a,a+4)
                    arm.emu_start(a,end,count=80)
                    state.append([arm.reg_read(q) for q in regs])
                s,t=state
                if active:
                    if name=='alignment':s[0]=1
                    if name=='width' and before[0]==34:s[0]=3824
                    if name=='height' and before[0]==34:s[0]=1600
                    if name=='timing_row' and before[5]==0x1cf385c:s[5]=0x30dbe00
                    if name=='timing_ptr' and before[3]==0x1cf385c:s[0]=0x30dbe00
                    if '_item' in name:
                        reg=tables[name.split('_item')[0]][1]
                        s[reg]=bank_map[s[reg]]
                need(s[16]==end and t==s,(name,slot,level,[(i,hex(l),hex(r))for i,(l,r) in enumerate(zip(s,t))if l!=r]))
                total+=1
    return dict(comparisons=total, presets=len(slots), flag_sets=len(mask))


def selector(stock, app):
    sections=[(0x1bc2880,0x1bc2b00),(0x1bc5048,0x1bc5198),(0x1bd7850,0x1bd7f98),
              (0x10af60c,0x10af698),(0x10afb24,0x10afbb0)]
    for a,z in sections:
        require(stock[a:z]==app[a:z],'original table changed at '+hex(a))
    start=0x1cf385c
    stop=start
    while stock[stop]!=255 and stop<start+256*56:
        stop+=56
    rows=list(range(start,stop,56))
    require(len(rows)==117 and stock[start:stop+56]==app[start:stop+56],'timing descriptors')
    alt=0x30dbe00
    require(app[alt:alt+6]==stock[start:start+6] and app[alt+6:alt+8]==struct.pack("<H",5994) and app[alt+36:alt+56]==
            p32(60000)*2+p32(1001)+p32(60)+p32(48048),'alternate timebase')
    cpu=Uc(UC_ARCH_ARM,UC_MODE_ARM)
    cpu.mem_map(0,0x3100000)
    cpu.mem_write(0,app)
    cpu.mem_protect(0,0x3100000,UC_PROT_READ|UC_PROT_EXEC)
    cpu.mem_map(0x3400000,0x4000)
    sp=0x3402000
    cpu.reg_write(UC_ARM_REG_CPSR,0x13)
    cpu.reg_write(UC_ARM_REG_SP,sp)
    cpu.reg_write(UC_ARM_REG_LR,0x6090)
    def bank(slot,key,speed=6):
        cpu.mem_write(0x20bb394+0x52,bytes([speed]))
        cpu.mem_write(0x10ecf44,p32(key))
        for off,x in zip((0,2,0x49,0x58),slot):cpu.mem_write(0x20bb394+off,bytes([x]))
    target=(1,1,2,1)
    # Sweep one byte at a time over every value, then exercise combinations.
    vectors=set(itertools.product(range(4),range(7),range(3),range(2)))
    for i in range(4):
        for v in range(256):vectors.add(target[:i]+(v,)+target[i+1:])
    totals=0
    for key in [0,0xf7d,0xf7c,0x1000f7d]:
        for v in sorted(vectors):
            bank(v,key)
            cpu.emu_start(CODE,0x6090,count=70)
            expected=key==0xf7d and v==target
            require(bool(cpu.reg_read(UC_ARM_REG_CPSR)&(1<<30))==expected and
                    cpu.reg_read(UC_ARM_REG_PC)==0x6090 and cpu.reg_read(UC_ARM_REG_SP)==sp,'selector mismatch')
            totals+=1
    for key,speed in itertools.product((0,0xf7d),range(256)):
        bank(target,key,speed)
        cpu.emu_start(CODE,0x6090,count=70)
        require(bool(cpu.reg_read(UC_ARM_REG_CPSR)&(1<<30))==(key==0xf7d and speed==6) and
                cpu.reg_read(UC_ARM_REG_PC)==0x6090 and cpu.reg_read(UC_ARM_REG_SP)==sp,'high speed guard')
        totals+=1
    n=0
    points=locators()[0]
    for tag in ('timing_row','timing_ptr'):
        addr,old=points[tag]
        for key,slot in itertools.product((0,0xf7d),(target,(1,1,1,1),(0,3,1,0),(2,5,1,0))):
            bank(slot,key)
            for row in rows:
                cpu.reg_write(UC_ARM_REG_R5,row)
                cpu.reg_write(UC_ARM_REG_R3,row)
                cpu.reg_write(UC_ARM_REG_CPSR,0x60000013)
                cpu.emu_start(addr,addr+len(old),count=70)
                ptr=cpu.reg_read(UC_ARM_REG_R0 if tag=='timing_ptr' else UC_ARM_REG_R5)
                expected=alt if key==0xf7d and slot==target and row==start else row
                require(ptr==expected and cpu.reg_read(UC_ARM_REG_SP)==sp and
                        cpu.reg_read(UC_ARM_REG_CPSR)==0x60000013 and cpu.reg_read(UC_ARM_REG_PC)==addr+4,'lookup mismatch')
                if tag=='timing_row':require(cpu.reg_read(UC_ARM_REG_R0)==stock[row+1],'resolution ID changed')
                n+=1
    return dict(original_timing_descriptors=len(rows), selector_checks=totals,
                native_timing_choices_checked=n)


def counter(stock, candidate):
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
    return dict(full_millisecond_checks=n,round_trip_frames=60,
                clock_round_trips=restored,native_comparisons=native)
