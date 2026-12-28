from pathlib import Path
from struct import *
import sys
for path in sys.argv[1:]:
 print(path)
 for k in ['80000000','98000000','10000000']:
  f=next(Path(path).glob('sample-*-'+k+'.bin'),None)
  if not f:continue
  p=f.read_bytes()
  print(k, p[:12].hex(), [(hex(y),p[y:y+8].hex()) for y in (7648,7680,7840,7872,8192,10496)])
 f=next(Path(path).glob('sample-*-3ec88000.bin'),None)
 if f:
  p=f.read_bytes()
  for off in (0x2a0,0x2c0,0x320,0x340):
   print(hex(off),*unpack_from('<8I',p,off))
