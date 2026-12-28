"""Immutable sensor timing table and sensor command selection for an offline 2.15 trial."""
from pathlib import Path
import os, struct, shutil, subprocess, tempfile, collections
from mode_data import need, p32, sections
HERE = Path(__file__).resolve().parent
TABLE = 0x1c2e608
SHADOW = 0x1d027c0
TEXT = 0xe78cc0
STAGE = 0x1a77cc8
DMA_TOP = 0x1a50c00
PRESSURE = 0x18d8d94
STOP = 0x18d9148
VIDEO_STEP = 0x18de854
AUDIO_GROUP = 0x18d6740
SCAN_RATE = 0x1a82160
MONITOR = 0x1a817f0
LIMIT = 0x1a845d0
NOMINAL = 0x1925960
RAW_ID = 0x1925a40
NATIVE_RATE = 0x19dc8dc
COUNT = 71
SLOT = 36
SENSOR = 0x1cf9690
ROW = 28
KIND = 6
FRAME = 1820
LINE = 660
ACTIVE = 1632
START = 1224
CROP = 200
TARGET = 59940

def users(b):
    # Match complete original MOVW/MOVT pairs, including the LS predicate.
    found = []
    for r,reg in ((2,'r2'), (3,'r3'), (4,'r4'), (12,'ip')):
        for flag,cond in ((14,''),(9,'ls')):
            expected=b''.join(p32((flag<<28)|w|(r<<12)) for w in (0x30e0608,0x34001c2))
            pos=0
            while True:
                at=b.find(expected,pos)
                if at<0:break
                need(0x1a71000<=at<0x1a85000 and at%4==0,'unexpected timing consumer')
                found.append((at,expected,reg,cond))
                pos=at+8
    need(collections.Counter((t,c) for a,o,t,c in found)==
         {('r3',''):65,('r3','ls'):1,('r4',''):2,('r2',''):5,('ip',''):1},
         'timing consumers')
    return sorted(found)

def descriptor(b):
    table=bytearray(b[TABLE:TABLE+ROW*COUNT])
    need(len(table)==1988 and SHADOW+len(table)<=0x1d03000,'descriptor bounds')
    need(b[SHADOW:SHADOW+len(table)]==bytes(len(table)),'sensor data padding')
    need(struct.unpack_from('<5I2B3H',table,SLOT*ROW)==
         (KIND*288,3750,3750,800,24000,2,1,104,40,670),'unexpected DCI sensor profile')
    need(struct.unpack_from('<5I',table,34*ROW)==(1152,3638,3638,LINE,29987),
         'expected original 4K line duration')
    need(struct.unpack_from('<4I',table,40*ROW+4)==(FRAME,FRAME,LINE,TARGET),'native 59.94 pattern')
    need(START*2+ACTIVE==4080 and ACTIVE%96==0 and CROP==40+(ACTIVE-1312)//2,'center')
    need(FRAME*LINE*60000==72_000_000*1001 and (72_000_000_000//(FRAME*LINE))==TARGET and FRAME-ACTIVE-104>=40,'timing budget')
    program=struct.unpack_from('<16I',b,SENSOR+KIND*1152)
    need(program==(0,8,1,33,2,8,7,2,10,40,11,2,12,160,13,11),'unexpected sensor program')
    struct.pack_into('<4I',table,SLOT*ROW+4,FRAME,FRAME,LINE,TARGET)
    struct.pack_into('<H',table,SLOT*ROW+26,FRAME-ACTIVE-104)
    return bytes(table)

def changes(b):
    table=descriptor(b)
    sites={'window':(STAGE,bytes.fromhex('c41583e5')), 'top':(DMA_TOP,bytes.fromhex('0030a0e3'))}
    sites.update(step=(VIDEO_STEP,bytes.fromhex('fa2fa0e3')),
                 audio=(AUDIO_GROUP,bytes.fromhex('010040e2')),
                 rate=(SCAN_RATE,bytes.fromhex('0500a0e1')),
                 monitor=(MONITOR,bytes.fromhex('396cfdeb')), limit=(LIMIT,bytes.fromhex('c160fdeb')),
                 nominal=(NOMINAL,bytes.fromhex('0600d0e5')), raw_id=(RAW_ID,bytes.fromhex('0600d3e5')),
                 safe=(PRESSURE,bytes.fromhex("c00183e5")))
    need(b[0x1cf5db8+6]==5 and b[0x1cf5db8+76]==12 and
         struct.unpack_from('<H',b,0x1bd7820+24)[0]==60,'nominal table')
    need(b[0x18d6764:0x18d6768]==p32(0x18d679c) and b[0x18d67b8:0x18d67bc]==bytes.fromhex('b03b0be3'),
         'native 48,048-sample group')
    for k,key in [(0x1ee,0x6bf7),(0x1d6,0x6bf5)]:
        for n in range(2):
            start=0x1be95a0+36*(k+n)
            need(struct.unpack_from('<I',b,start+4)[0]==key and b[start+17]==3+n,
                 'stock frame calibration key')
    inc=[]
    for i,(addr,old,reg,cond) in enumerate(users(b)):
        tag=f't{i}'
        sites[tag]=(addr,old)
        inc.extend([f'.section .sensor_{tag},"ax",%progbits',
                    f'push{cond} {{{reg},lr}}',f'bl{cond} timing_{reg}'])
    linker=os.environ.get('RUST_LLD') or shutil.which('rust-lld')
    need(linker,'Set RUST_LLD to rust-lld')
    ld=['ENTRY(timing_r3)',f'group_stop = {STOP:#x};','cine_selected = 0x1b21904;',f'native_rate = {NATIVE_RATE:#x};',
        'SECTIONS {',f'.text {TEXT:#x} : {{ *(.text) }}']
    for tag,(addr,data) in sorted(sites.items(),key=lambda t:t[1][0]):
        ld += [f'.sensor_{tag} {addr:#x} : {{ *(.sensor_{tag}) }}',f'resume_{tag} = {addr+len(data):#x};']
    with tempfile.TemporaryDirectory() as path:
        td=Path(path)
        (td/'timing_users.inc').write_text('\n'.join(inc)+'\n')
        (td/'sensor.ld').write_text('\n'.join(ld+['}'])+'\n')
        subprocess.run(['clang','-target','armv7-none-eabi','-c','-I',str(td),
                        str(HERE/'sensor.S'),'-o','sensor.o'],cwd=td,check=True)
        subprocess.run([str(Path(linker).resolve()),'-flavor','gnu','-m','armelf',
                        '-T','sensor.ld','--nmagic','-o','sensor.elf','sensor.o'],cwd=td,check=True)
        blobs=list(sections((td/'sensor.elf').read_bytes()))
    result=[(SHADOW,bytes(len(table)),table)]
    for name,a,data in blobs:
        if name=='.text':
            need(a==TEXT and a+len(data)<=0xe79000,'sensor code size')
            result.append((a,bytes(len(data)),data))
        else:
            need(name.startswith('.sensor_'),'unknown sensor section')
            addr,old=sites.pop(name[8:])
            need(a==addr and b[a:a+len(old)]==old and len(old)==len(data),'site')
            result.append((a,old,data))
    need(not sites,'unlinked sensor site')
    return result
