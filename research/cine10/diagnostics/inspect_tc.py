from movcheck import *
for file in sys.argv[1:]:
 a=Path(file).read_bytes()
 root=dict(boxes(a,0,len(a)))
 print(file)
 for name,tr in boxes(a,*root[b'moov']):
  if name!=b'trak':continue
  tk=dict(boxes(a,*tr)); md=dict(boxes(a,*tk[b'mdia'])); kind=a[md[b'hdlr'][0]+8:md[b'hdlr'][0]+12]; mi=dict(boxes(a,*md[b'minf']))
  tb=dict(boxes(a,*mi[b'stbl']));st=tb[b'stsd']
  print(kind,[(n,a[s:e].hex()[:110])for n,(s,e) in boxes(a,st[0]+8,st[1])])
  if kind not in (b'tmcd',b'soun'):continue
  head=next(counted(a,tb[b'co64'],'Q'))[0] if False else counted(a,tb[b'co64'],'Q')[0][0]
  nz=tb[b'stsz'][0]
  print("sample",u32(a,nz+4),hex(head),a[head:head+32].hex())
