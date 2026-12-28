"""Camera-format arithmetic checks in an isolated ARM interpreter. No SD or capture."""
from build import locators, need, tables, constants, movie, p32, here, Path, sys
import menu
from check_card import verify_folder
if len(sys.argv)!=3:raise SystemExit('Pass the unpacked R4 directory and original X-H1 2.15 pair')
base=Path(sys.argv[2]).resolve()
verify_folder(Path(sys.argv[1]).resolve())
menu.pair(base)
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM,UC_PROT_READ,UC_PROT_EXEC
from unicorn.arm_const import *
import random
def run_variant(slots,mask,tag):
    b=(base/'ffboot.bin').read_bytes()
    app=(Path(tag).resolve()/'ffboot.bin').read_bytes()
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
            for name,(a,old) in locators()[0].items():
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
    print('PASS',total,'comparisons',len(slots),'preset tuples',len(mask),'flag sets')
if __name__=='__main__':run_variant([[1,1,2,1],[1,1,1,1],[0,3,1,0],[1,1,2,0],[1,0,2,1],[0,1,2,1],[2,5,1,0],[0,0,1,1]],range(32),sys.argv[1])
