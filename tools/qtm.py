from bus import raw
from pathlib import Path
from movcheck import *
def clock(p):
 data=raw(p)
 def items0(span):
  return dict(boxes(data,*span))
 movie=items0((0,len(data)))[b'moov']
 hd=items0(movie)[b'mvhd']
 print('mvhd',struct.unpack_from('>II',data,hd[0]+12))
 for n,s in boxes(data,*movie):
  if n!=b'trak':continue
  t=items0(s);k=t[b'tkhd'];m=items0(t[b'mdia']);name=data[m[b'hdlr'][0]+8:m[b'hdlr'][0]+12]
  table=items0(items0(m[b'minf'])[b'stbl'])
  a=table[b'stsd']
  x,y=next(boxes(data,a[0]+8,a[1]))
  edits=counted(data,items0(t[b'edts'])[b'elst'],'IiI') if b'edts'in t else []
  print(name,x,'tkhd',u32(data,k[0]+20),'mdhd',struct.unpack_from('>II',data,m[b'mdhd'][0]+12),'stts',counted(data,table[b'stts'],'II')[:2],'elst',edits[:3])
  if x==b'tmcd': print(data[y[0]:y[0]+28].hex())
  if x==b'avc1':
   config=items0((y[0]+78,y[1]))[b'avcC']
   print(data[config[0]:config[0]+44].hex())
if __name__=='__main__':
 for n in sys.argv[1:]:
  for p in Path(n).glob('movie-*.MOV.zst'):
   print(p);clock(p)
def chunks(p):
 d=raw(p)
 def sub(s):return dict(boxes(d,*s))
 m=sub((0,len(d)))[b'moov']
 for k,s in boxes(d,*m):
  if k!=b'trak':continue
  t=sub(sub(s)[b'mdia'])
  name=d[t[b'hdlr'][0]+8:t[b'hdlr'][0]+12]
  table=sub(sub(t[b'minf'])[b'stbl'])
  a,b=struct.unpack_from('>II',d,table[b'stsz'][0]+4)
  sc=counted(d,table[b'stsc'],'III'); offsets=counted(d,table[b'co64'],'Q')
  counts=[next(n for start,n,seq in reversed(sc) if i>=start and seq==1)for i in range(1,len(offsets)+1)]
  print(name,'sample',a,b,'numchunks',len(offsets),'stsc',sc[:7],sc[-1],'sum',sum(counts),'at',offsets[:3],offsets[-1])
