# Immutable configuration for 4:2:0 baseline AVC.
from struct import pack
def ue(x):
 s=bin(x+1)[2:]
 return '0'*(len(s)-1)+s
def end(s):
 s+='1';s+='0'*(-len(s)%8)
 return int(s,2).to_bytes(len(s)//8,'big')
sps=bytes([103,66,192,51])+end(ue(0)+ue(4)+ue(2)+ue(1)+'0'+ue(238)+ue(99)+'1100')
pps=bytes([104])+end('1100'+'111'+'000'+'111'+'100')
avcc=bytes([1,66,192,51,255,225])+pack('>H',len(sps))+sps+b'\1'+pack('>H',len(pps))+pps

from struct import pack
def u(*v):return pack('>'+'I'*len(v),*v)
def h(*v):return pack('>'+'H'*len(v),*v)
def atom(tag,data):return u(len(data)+8)+tag.encode()+data
def header():
 a=atom
 wh=u(3824<<16,1600<<16)
 matrix=u(65536,0,0,0,65536,0,0,0,1<<30)
 mv=a('mvhd',u(0,0,0,24,120,65536,0x1000000,0,0)+matrix+bytes(24)+u(2))
 tk=a('tkhd',u(7,0,0,1,0,120,0,0,0,0)+matrix+wh)
 md=a('mdhd',u(0,0,0,24,120,0))
 hd=a('hdlr',u(0)+b'mhlrvide'+bytes(12)+b'\x00')
 vm=a('vmhd',u(1,0,0))
 di=a('dinf',a('dref',u(0,1)+a('url ',u(1))))
 desc=a('avc1',bytes(6)+h(1)+bytes(16)+h(3824,1600)+u(72<<16,72<<16,0)+h(1)+bytes(32)+h(24,65535)+a('avcC',avcc))
 tables=a('stsd',u(0,1)+desc)+a('stts',u(0,1,120,1))+a('stsc',u(0,1,1,1,1))
 tables+=a('stss',u(0,1,1))
 tables+=a('stsz',u(0,0,120)+bytes(480))+a('stco',u(0,120)+bytes(480))
 moov=a('moov',mv+a('trak',tk+a('mdia',md+hd+a('minf',vm+di+a('stbl',tables)))))
 head=a('ftyp',b'qt  '+u(0)+b'qt  ')+moov
 # Align both 32-bit tables, and put first AVC sample on a sector boundary.
 pad=(-head.index(b'stsz'))%4
 head=a('free',bytes(pad))+head
 indices=(head.index(b'stsz')+16,head.index(b'stco')+12)
 assert all(i%4==0 for i in indices)
 head+=a('free',bytes(4096-16-len(head)))+u(16777216-4088)+b'mdat'
 return head,[i//4 for i in indices]
