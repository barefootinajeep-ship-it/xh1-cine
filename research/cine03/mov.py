from struct import pack
def u(*v):return pack('>'+'I'*len(v),*v)
def h(*v):return pack('>'+'H'*len(v),*v)
def atom(tag,data):return u(len(data)+8)+tag.encode()+data
def header():
 a=atom
 wh=u(956<<16,400<<16)
 matrix=u(65536,0,0,0,65536,0,0,0,1<<30)
 mv=a('mvhd',u(0,0,0,24,120,65536,0x1000000,0,0)+matrix+bytes(24)+u(2))
 tk=a('tkhd',u(7,0,0,1,0,120,0,0,0,0)+matrix+wh)
 md=a('mdhd',u(0,0,0,24,120,0))
 hd=a('hdlr',u(0)+b'mhlrvide'+bytes(12)+b'\x00')
 vm=a('vmhd',u(1,0,0))
 di=a('dinf',a('dref',u(0,1)+a('url ',u(1))))
 desc=a('jpeg',bytes(6)+h(1)+bytes(16)+h(956,400)+u(72<<16,72<<16,0)+h(1)+bytes(32)+h(24,65535))
 tables=a('stsd',u(0,1)+desc)+a('stts',u(0,1,120,1))+a('stsc',u(0,1,1,1,1))
 tables+=a('stsz',u(0,0,120)+bytes(480))+a('stco',u(0,120)+bytes(480))
 moov=a('moov',mv+a('trak',tk+a('mdia',md+hd+a('minf',vm+di+a('stbl',tables)))))
 head=a('ftyp',b'qt  '+u(0)+b'qt  ')+moov
 # Align both 32-bit tables, and put first JPEG on a sector boundary.
 pad=(-head.index(b'stsz'))%4
 head=a('free',bytes(pad))+head
 indices=(head.index(b'stsz')+16,head.index(b'stco')+12)
 assert all(i%4==0 for i in indices)
 head+=a('free',bytes(4096-16-len(head)))+u(8388608-4088)+b'mdat'
 return head,[i//4 for i in indices]
