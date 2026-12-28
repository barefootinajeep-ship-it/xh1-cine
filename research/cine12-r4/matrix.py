"""Additional selector, movie UI and full timing-table checks for this X-H1 image.
Runs only the local arithmetic and pointer choices in an independent interpreter.
It is separate from the camera application session and never records video.
"""
import sys
import json
import itertools
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_PROT_READ, UC_PROT_EXEC
from unicorn.arm_const import (UC_ARM_REG_R0,UC_ARM_REG_R3,UC_ARM_REG_R5,UC_ARM_REG_CPSR,
    UC_ARM_REG_LR,UC_ARM_REG_PC,UC_ARM_REG_SP)
from build import CODE, p32, locators
from check_card import require,verify_folder,BUILD
import menu

def check(card, original):
    verify_folder(card)
    _,stock=menu.pair(original)
    app=(card/'ffboot.bin').read_bytes()
    # All original movie settings keep their order and native handler.
    for source,target,stride in [(menu.KEYS,menu.PAGE,8),(menu.TEXT,menu.LABELS,48)]:
        n=(menu.ROWS+1)*stride
        a=stock[source:source+n]
        b=app[target:target+n+stride]
        kept=bytearray(b[:stride]+b[2*stride:])
        if stride==48: # The Movie Mode label is now BASE MOVIE MODE.
            require(kept[4:8]==p32(0xf7e) and a[4:8]==p32(0x7dc),'base title')
            kept[4:8]=a[4:8]
        require(kept==a and app[source:source+n]==a,'original movie page mismatch')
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
    require(app[alt:alt+6]==stock[start:start+6] and app[alt+36:alt+52]==
            p32(60000)*2+p32(1000)+p32(60),'alternate timebase')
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
    return dict(sha256=BUILD,stock_movie_rows_preserved=menu.ROWS,
                original_timing_descriptors=len(rows),selector_checks=totals,
                native_timing_choices_checked=n,arm_isolated=True)

if __name__=='__main__':
    print(json.dumps(check(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
