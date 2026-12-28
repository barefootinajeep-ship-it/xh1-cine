import struct,subprocess,json,hashlib
from pathlib import Path
flags='-target armv7a-none-eabi -mcpu=cortex-a7 -marm -mfloat-abi=soft -std=c11 -O2 -DAF7 -ffreestanding -fno-builtin -fno-stack-protector -Wall -Wextra -Werror'.split()
subprocess.run(['clang',*flags,'-c','module.c','-o','cine.o'],check=True)
b=Path('cine.o').read_bytes()
def u(fmt,pos):return struct.unpack_from('<'+fmt,b,pos)
off,=u('I',32)
size,count,si=u('HHH',46)
sec=[u('10I',off+i*size) for i in range(count)]
def section(i):
 s=sec[i];return b[s[4]:s[4]+s[5]]
def name(a,k):return a[k:a.index(0,k)].decode()
names={name(section(si),s[0]):i for i,s in enumerate(sec)}
ix=names['.text']
sy=names['.symtab']
strings=section(sec[sy][6])
symbols=[(name(strings,n),v,l,t,idx) for n,v,l,t,o,idx in struct.iter_unpack('<IIIBBH',section(sy))]
def require(ok):
 if not ok:raise ValueError("unsupported ARM object layout")
require(b[:6]==b"\x7fELF\x01\x01" and u("HH",16)==(1,40))
code=bytearray(section(ix))
calls=0
for i,s in enumerate(sec):
 if s[7]!=ix:continue
 require(s[1]!=4)
 if s[1]!=9:continue
 for a,q in struct.iter_unpack('<II',section(i)):
    name,target,length,typ,idx=symbols[q>>8]
    require(idx==ix and q&255==28 and target<len(code))
    word,=struct.unpack_from('<I',code,a)
    require(word==0xebfffffe)
    disp=target-a-8
    require(disp%4==0 and -(1<<25)<=disp<(1<<25))
    struct.pack_into('<I',code,a,0xeb000000|((disp//4)&0xffffff))
    calls+=1
entries={n:v for n,v,l,t,i in symbols if i==ix and t==18 and not n.startswith('_')}
require(set(entries)==set("movie_step hybrid disparity sticky crop_nv12 scope detect locate cine_seek".split()))
Path("image/CINE.ARM").write_bytes(code)
