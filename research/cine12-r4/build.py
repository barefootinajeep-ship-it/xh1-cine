"""Reproduce one release from an unmodified local X-H1 2.15 application pair.

The two input files are matched by their complete SHA-256 digests. No device
or network access. Pass a new output directory name to save a copy.
"""
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import menu
from check_card import require as need, digest as sha, check, verify_folder, FILES

here=Path(__file__).resolve().parent

def movie():
    data=[]
    for line in (here/'movie.fields').read_text().splitlines():
        addr,s,old,new=line.split()
        if s=='matched':
            data.append((int(addr,16),bytes.fromhex(old),bytes.fromhex(new)))
        elif s!='dynamic':raise ValueError(s)
    need(len(data)==38,"incorrect number of parameters")
    return data


def ui_text(b,pos=0x613b00,strings=('CINE FORMAT','2.39:1  60P  50M'),render=True):
    records=bytearray(b[0x5b5aa8:0x5b5aa8+66*6])
    last=0xf7a+len(strings)
    for s in strings:
        need(0<len(s)<28,s)
        records+=s.encode("utf-16le").ljust(56,b'\x00') + struct.pack('<5H',1,1,30,36,48)
    changes=[(pos,bytes(len(records)),records)]
    def ptr(a):
        def op(x,t):return struct.pack('<I',t | ((x&0xf000)<<4) | (x&0xfff))
        return op(a&0xffff,0xe3003000) + op(a>>16,0xe3403000)
    for at in (0x29ff8ec,0x29ff97c,0x29ffa58,0x29ffae4,0x29ffb70,0x29ffecc):
        changes.append((at,ptr(0x5b5aa8),ptr(pos)))
    def count(addr,was,new):
        need(b[addr]==was&255 and was>>8==new>>8,hex(addr))
        changes.append((addr,bytes([was&255]),bytes([new&255])))
    # Text, spacing, line count, size and rendering helpers. Language-pack
    # resource bounds remain intact. Only extend the fixed table readers.
    for at in (0x29ff8d0,0x29ff960,0x29ffa3c,0x29ffac8,0x29ffb54,0x29ffbc0,0x29ffe28,0x29ffea8):
        count(at,0xf79,last-1)
    count(0x29ff9dc,0xf78,last-1)
    for at in (0x29ffc6c,0x29ffd94,0x29fff90,0x2a001ac,0x2a002e0):
        count(at,0xf79,last)
    if render:
        count(0x29f9550,0xf78,last-1)
        for at in (0x29fa39c,0x29fa658,0x29fb0b8,0x29fb13c,0x29fb780,0x29fc008,
                   0x26581d0,0x2658528,0x2658de0,0x2659f30,0x265a3a4,0x265ab7c,
                   0x26793d0,0x26795f8):
            count(at,0xf79,last)
    def label(a,old,new):changes.append((a,struct.pack('<I',old),struct.pack('<I',new)))
    label(0x10ec924,0x544,0xf7b)
    label(0x10ecf48,0xdc3,0xf7c)
    return changes
def controls(b,strings=("CINE FORMAT","4K 2.39:1 60P 50M","2.39 60P","BASE MOVIE MODE")):
    values=ui_text(b,strings=strings)
    def label(addr,old,new):values.append((addr,struct.pack('<I',old),struct.pack('<I',new)))
    # The compact cinema status starts clear even on bodies already set to
    # DCI 24p / 50. Only confirming the cinema choice can activate it.
    label(0x10ec8f4,0x7dc,0xf7e)
    return values
tables={
 'readout':(0x1bd7850,3,[0x1926804,0x192682c,0x1926854,0x1926878]),
 'sensor':(0x1bd7990,3,[0x1925848,0x1925894,0x1925a94,0x1925d0c,0x1925d94,0x1925fb4,0x19260bc,0x192615c,0x1926198,0x1926238,0x19263a8,0x19264ec,0x192654c,0x1926900,0x1926aa8]),
 'sensor4':(0x1bd7990,4,[0x1926328]),
 'active':(0x1bd7db8,3,[0x1925b48,0x1925b70,0x1925b98,0x1925bbc,0x1925c04,0x1926b24,0x1926b4c,0x1926b74,0x1926b98]),
 'border':(0x1bd7ef8,3,[0x1925c28]),
 'buffers':(0x1bc2880,3,[0x185c134,0x185c1d0]),
 'buffers5':(0x1bc2880,5,[0x185bf7c]),
}
constants={
 'crop_line':0x1861980,'crop_byte':0x1861984,'crop_stride':0x186198c,
 'crop_height':0x1861994,'crop_rows':0x18619a8,'crop_columns':0x18619ac,
 'scale_border':0x18dca10,'scale_width':0x18dca18,'scale_height':0x18dca20,
 'frame_period':0x18de29c,'tc_counter':0x18d52d8,'timecode':0x18e03a4,'reference_rows':0x1925ce4,
 'sensor_left':0x1a50bf8,'sensor_width':0x1a50c08,'sensor_height':0x1a50c10,
 'buffer_align':0x1a50c20,'stream_align':0x1a50d68,
}
special={'width':(0xd507c4,'000193e7'),'height':(0xd508dc,'000193e7'),'alignment':(0x190b944,'0088bde8')}
special.update({'timing_row':(0x18de33c,'0100d5e5'),'timing_ptr':(0x18de4dc,'0300a0e1')})
special.update({'menu_confirm':(0x1712f28,'0f00ace8')})
calls={'tc_resume_df':(0x18d5570,'ad54d0eb'),'tc_resume':(0x18d5588,'a754d0eb'),'tc_save':(0x18d7b48,'334bd0eb')}
special.update(calls)
# Movie application text ends at 0x1b218e0. The following 4 KiB boundary
# starts constant data. Keep the new movie logic entirely in the text section.
CODE=0x1b21900
DATA=0x30db280
def p32(x):return struct.pack('<I',x)
def locators():
    # Expected loads of the stock read-only movie tables, one per camera consumer.
    def half(k,reg,hi):
        return p32((0xe3400000 if hi else 0xe3000000) | (reg<<12) | ((k&0xf000)<<4) | (k&4095))
    orig={p:old for p,old,new in movie()}
    points={label:(at,orig[at]) for label,at in constants.items()}
    points.update({k:(a,bytes.fromhex(v))for k,(a,v) in special.items()})
    inc=[]
    for name,(target,reg,sites) in tables.items():
        old=half(target&65535,reg,False)+half(target>>16,reg,True)
        for i,addr in enumerate(sites):
            label=name+'_item'+str(i)
            points[label]=(addr,old)
            inc.append('use_table '+label+', '+name)
    return points,'\n'.join(inc)+'\n'

def sections(blob):
    need(blob[:7]==b'\x7fELF\x01\x01\x01' and int.from_bytes(blob[18:20],'little')==40,'expected ARM ELF32')
    offset=struct.unpack_from('<I',blob,32)[0]
    size,count,names=struct.unpack_from('<HHH',blob,46)
    need(size==40 and names<count,'section indices')
    sections=[struct.unpack_from('<10I',blob,offset+size*i) for i in range(count)]
    tab=sections[names]
    def data(s):
        a,n=s[4:6]
        need(a+n<=len(blob),'short ELF')
        return blob[a:a+n]
    strings=data(tab)
    for s in sections[1:]:
        name=strings[s[0]:].split(b'\0')[0].decode('ascii')
        need(s[1] not in (4,9),'unresolved application field')
        if s[2]&2 and s[5]>0:
            need(s[1]==1 and s[2]==6,'unexpected application code section '+name)
            yield name,s[3],data(s)
def compile_profile():
    points,inc=locators()
    with tempfile.TemporaryDirectory() as d:
        tmp=Path(d)
        (tmp/'table_users.inc').write_text(inc)
        ld=['ENTRY(cine_selected)','orig_save = 0xcea81c;','orig_resume = 0xcea82c;','SECTIONS {']
        for name,(a,orig) in sorted(points.items(),key=lambda z:z[1][0]):
            ld.extend(['.movie_%s %s : { *(.movie_%s) }'%(name,hex(a),name),'resume_%s = %s;'%(name,hex(a+len(orig)))])
        ld.extend(['.text %s : { *(.text) }'%hex(CODE),'}'])
        (tmp/'movie.ld').write_text('\n'.join(ld)+'\n')
        link=os.environ.get('RUST_LLD') or shutil.which('rust-lld')
        need(link,'Set RUST_LLD to the path of rust-lld')
        link=str(Path(link).resolve())
        subprocess.run(['clang','-target','armv7-none-eabi','-c','-I',str(tmp),str(here/'scope.S'),'-o','scope.o'],cwd=tmp,check=True)
        subprocess.run([link,'-flavor','gnu','-m','armelf','-T','movie.ld','--nmagic','-o','profile.elf','scope.o'],cwd=tmp,check=True)
        sections_out=list(sections((tmp/'profile.elf').read_bytes()))
    changes=[]
    for name,addr,data in sections_out:
        if name=='.text':
            need(addr==CODE and CODE+len(data)<=0x1b22000,'movie code length '+str(len(data)))
            changes.append((addr,bytes(len(data)),data))
        else:
            need(name.startswith('.movie_') and len(data)==4 and data[3]==(0xeb if name[7:] in calls else 0xea),'unexpected linked field '+name)
            a,old=points.pop(name[7:])
            need(addr==a,'wrong field')
            changes.append((a,old,data+old[4:]))
    need(not points and any(a==CODE for a,o,n in changes),'incomplete application')
    return changes

def profile_tables(b):
    # Keep a second set of complete descriptors for the active cinema mode.
    sensor=bytearray(b[0x1bd7850:0x1bd7f98])
    ring=bytearray(b[0x1bc2880:0x1bc2b00])
    buffers=bytearray(b[0x1bc5048:0x1bc5198])
    timing=bytearray(b[0x1cf385c:0x1cf3894])
    need(ring[-8:]==p32(12)+p32(0x1bc5048),'source buffer ring')
    ring[-4:]=p32(0x30dbc80)
    for addr,old,new in movie():
        if 0x1bd7850<=addr<0x1bd7f98:
            i=addr-0x1bd7850
            need(sensor[i:i+len(old)]==old,'sensor table')
            sensor[i:i+len(old)]=new
        elif 0x1bc5048<=addr<0x1bc5198:
            i=addr-0x1bc5048
            need(buffers[i:i+len(old)]==old,'buffer geometry')
            buffers[i:i+len(old)]=new
        elif 0x1cf385c<=addr<0x1cf3894:
            i=addr-0x1cf385c
            need(timing[i:i+len(old)]==old,'timing data')
            timing[i:i+len(old)]=new
    # The native geometry descriptors hold byte offsets from the in-memory
    # calibration base. Select the application constants only for this preset.
    crop=0x30dbdd0
    raster=DATA+0x1a4
    for i,items in [(0x20,[raster,raster+2,raster+6,raster+4]),(0x588,[raster,raster+2,crop+2,crop])]:
        sensor[i:i+16]=b''.join(p32((q-0x3268000)&0xffffffff) for q in items)
    need(struct.unpack_from('<4H',sensor,raster-DATA)==(1152,0,3824,1600),'sensor row')
    blobs=[(DATA,sensor),(0x30dba00,ring),(0x30dbc80,buffers),(crop,struct.pack('<HH',3823,1599))]
    blobs.append((0x30dbe00,timing))
    return [(a,bytes(len(v)),bytes(v)) for a,v in blobs]
def select_image(base):
    old_header,b=menu.pair(base)
    app=bytearray(menu.build(b))
    need(sha(app)=='4fec99f4e660eb388eb8f1d2d729a652e086b795636a51fd294f92a739114724','initial menu')
    changes=controls(b)+compile_profile()+profile_tables(b)
    end=0
    for a,x,y in sorted(changes):
        need(end<=a and len(x)==len(y) and app[a:a+len(x)]==x,hex(a))
        app[a:a+len(y)]=y
        end=a+len(y)
    return old_header,b,bytes(app)

def rebuild(folder):
    header,b,app=select_image(folder)
    for n,blob in zip(FILES,(header,app)):check(n,blob)
    need(len(app)==len(b),'size')
    need(b[0x1cf385c:0x1cf3894]==app[0x1cf385c:0x1cf3894],'DCI timing row')
    need(b[0x1bd7850:0x1bd7f98]==app[0x1bd7850:0x1bd7f98],'original sensor descriptors')
    need(b[0x1bc2880:0x1bc2b00]==app[0x1bc2880:0x1bc2b00],'original buffer ring')
    need(b[0x1bc5048:0x1bc5198]==app[0x1bc5048:0x1bc5198],'original buffers')
    need(app[0x10ecf44:0x10ecf48]==bytes(4),'Cinema must be off at startup')
    return header,app

if __name__=='__main__':
    need(2<=len(sys.argv)<=3,'Usage: build.py <original-pair> [new-output-folder]')
    pair=rebuild(Path(sys.argv[1]))
    if len(sys.argv)==3:
        target=Path(sys.argv[2])
        target.mkdir()
        for name,value in zip(FILES,pair):
            with (target/name).open('xb') as f:f.write(value)
        verify_folder(target)
    print('Verified SD build',sha(pair[1]))
