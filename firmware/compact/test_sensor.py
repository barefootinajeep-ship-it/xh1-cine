"""Offline instruction-level checks of all sensor table views and the transmit staging window."""
import collections,json,random,struct,sys
from pathlib import Path
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM,UC_PROT_READ,UC_PROT_EXEC,UC_PROT_WRITE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_SP,UC_ARM_REG_CPSR,UC_ARM_REG_PC
from application import get_image,apply,SETTINGS
from check_arm import REGISTERS,SP,STATE
import sensor as s
from mode_data import need,p32

def test(b,app):
    cpu=Uc(UC_ARCH_ARM,UC_MODE_ARM)
    cpu.mem_map(0,0x3100000)
    cpu.mem_write(0,app)
    cpu.mem_protect(0,0x3100000,UC_PROT_READ|UC_PROT_EXEC)
    cpu.mem_map(0x3400000,0x4000)
    rng=random.Random(21514)
    sites=s.users(b)
    total=collections.Counter()
    def invoke(pc,length,mask,initial,expected):
        regs=[rng.getrandbits(32) for i in range(13)]+[SP,0x11000000+rng.randrange(16384)*4,0x13|(mask<<27),pc]
        for i,v in initial.items():regs[i]=v
        cpu.reg_write(UC_ARM_REG_CPSR,regs[15])
        for r,v in zip(REGISTERS,regs):cpu.reg_write(r,v)
        cpu.emu_start(pc,pc+length,count=160)
        after=[cpu.reg_read(r) for r in REGISTERS]
        regs[-1]=pc+length
        for i,v in expected.items():regs[i]=v
        diff=[(i,hex(x),hex(y))for i,(x,y) in enumerate(zip(regs,after)) if x!=y]
        need(not diff,f'{pc:#x} differences {diff}')
    need(b[s.TABLE:s.TABLE+s.COUNT*s.ROW]==app[s.TABLE:s.TABLE+s.COUNT*s.ROW],'stock timing')
    data=app[s.SHADOW:s.SHADOW+s.COUNT*s.ROW]
    need(data==s.descriptor(b),'descriptor drift')
    for n in range(s.COUNT):
        a=s.TABLE+s.ROW*n
        z=data[s.ROW*n:s.ROW*(n+1)]
        if n!=36:need(z==b[a:a+28],f'changed sensor slot {n}')
        else:need(struct.unpack('<5I2B3H',z)==(1728,1820,1820,660,59940,2,1,104,40,84),'60p slot')
    active=(1,1,2,6,1)
    for status,fields in [(0,active),(0xf7d,active),(0xf7d,(1,1,2,5,1)),(0xf7d,(1,1,0,6,1)),
                          (0xf7d,(0,1,2,6,1)),(0xf7d,(1,5,2,6,1)),(0xf7d,(1,1,2,6,0)),(0x10f7d,active)]:
        cpu.mem_write(SETTINGS+4,p32(status))
        for i,x in zip((0,2,0x49,0x52,0x58),fields):cpu.mem_write(STATE+i,bytes([x]))
        selected=(status==0xf7d and fields==active)
        for mask in range(32):
            for pc,old,reg,cond in sites:
                idx=12 if reg=='ip' else int(reg[1:])
                run=not cond or not (mask&4) or bool(mask&8)
                change={idx:(s.SHADOW if selected else s.TABLE)} if run else {}
                invoke(pc,8,mask,{},change)
                total['sensor_table_loads']+=1
            invoke(s.DMA_TOP,4,mask,{}, {3:40+(s.ACTIVE-1312)//2 if selected else 0})
            total['dma_start_rows']+=1
            invoke(s.VIDEO_STEP,4,mask,{3:0x1d59204}, {2:1001 if selected else 1000})
            total['avc_steps']+=1
            for mode in (0,1,2,3,4,5,6,7,8,9,10,255):
                index=5 if selected and mode==2 else (mode-1)&0xffffffff
                invoke(s.AUDIO_GROUP,4,mask,{0:mode},{0:index})
                total['audio_keys']+=1
            for profile in (34,35,36,37,40,42):
                for slot in (0,0x1d6,0x1d7,0x1ec,0x1ed,0x1ee,0x1ef,0x1f0,0x20e,0xffff):
                    change=selected and profile==36 and slot in (0x1ee,0x1ef)
                    invoke(s.SCAN_RATE,4,mask,{4:profile,5:slot},{0:slot-24 if change else slot})
                    total['scheduler_keys']+=1
            for site in (s.MONITOR,s.LIMIT):
                for slot in (0,0x1d6,0x1d7,0x1ec,0x1ed,0x1ee,0x1ef,0x1f0,0x20e,0xffff):
                    change=selected and slot in (0x1ee,0x1ef)
                    invoke(site,s.NATIVE_RATE-site,mask,{0:slot},{0:slot-24 if change else slot,14:site+4})
                    total['monitor_and_limits']+=1
            for n in range(71):
                src=0x1cf5bd8+10*n
                result=12 if selected and n==48 else b[src+6]
                invoke(s.NOMINAL,4,mask,{0:src},{0:result})
                invoke(s.RAW_ID,4,mask,{3:src},{0:result})
                total['nominal_codes']+=2
            base=SP+256
            for i in [0,4,5,6,7,9,11,12,13,21,22,6]:
                invalid= i==6 and total['sensor_command_windows']%12==11
                offset=s.SENSOR+i*1152
                packet=bytearray(b[offset:offset+1152])
                if invalid:packet[40]=66
                cpu.mem_write(base+0x588,bytes(packet))
                if selected and i==6 and not invalid:
                    for j,val in enumerate([200,4,96,6]):struct.pack_into('<I',packet,36+j*8,val)
                cpu.mem_write(base+0x5c4,b'XXXX')
                invoke(s.STAGE,4,mask,{0:i*288,1:b[offset+60],3:base},{})
                need(cpu.mem_read(base+0x588,1152)==packet,'incorrect sensor command buffer')
                total['sensor_command_windows']+=1
    total['original_sensor_modes_preserved']=s.COUNT-1
    return total
if __name__=='__main__':
    b=get_image(sys.argv[1])
    app=apply(b,json.loads(Path(sys.argv[2]).read_text()))
    print(json.dumps(test(b,bytes(app)),sort_keys=True))
