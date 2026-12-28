"""Compile a single, self-contained Cortex-A7 function. No firmware or loader."""
import struct, subprocess, tempfile
from pathlib import Path
from hashlib import sha256
HERE=Path(__file__).resolve().parent
FLAGS='-target armv7a-none-eabi -mcpu=cortex-a7 -O2 -marm -mfloat-abi=soft -ffreestanding -fno-builtin -fno-stack-protector -Wall -Wextra -Werror -std=c11'.split()

def build(unit='detector',symbol='detect',v7=False):
    with tempfile.TemporaryDirectory() as tmp:
        obj=Path(tmp)/'policy.o'
        subprocess.run(['clang',*FLAGS,*(['-DAF7'] if v7 else []),'-c',str(HERE/(unit+'.c')),'-o',str(obj)],check=True)
        raw=obj.read_bytes()
    if raw[:6]!=b'\x7fELF\x01\x01' or struct.unpack_from('<HH',raw,16)!=(1,40):
        raise ValueError('Expected little-endian ARM32 relocatable object')
    offset,=struct.unpack_from('<I',raw,32)
    size,n,ix=struct.unpack_from('<HHH',raw,46)
    secs=[struct.unpack_from('<10I',raw,offset+i*size) for i in range(n)]
    def data(s): return raw[s[4]:s[4]+s[5]]
    def name(b,i): return b[i:b.index(0,i)]
    strings=data(secs[ix])
    sections={name(strings,s[0]):i for i,s in enumerate(secs)}
    index=sections[b'.text']
    if any(s[1] in (4,9) and s[7]==index and s[5] for s in secs):
        raise ValueError('Unexpected text relocation')
    sym=secs[sections[b'.symtab']]
    names=data(secs[sym[6]])
    entries=[(off,n,section) for i,off,n,info,other,section in
             struct.iter_unpack('<IIIBBH',data(sym)) if name(names,i)==symbol.encode()]
    body=data(secs[index])
    if entries!=[(0,len(body),index)] or not 0<len(body)<=16384:
        raise ValueError('Expected one ARM function and no auxiliary code')
    return body
