from pathlib import Path
import sys,struct,re
for name in sys.argv[1:]:
 for file in Path(name).glob('sample-*.bin'):
  base=int(file.stem.split('-')[-1],16)
  s=file.read_bytes()
  for a,b in [(3840,2160),(4096,2160),(3824,1600),(3920,1648),(5216,3016),(5248,3016),(239,100),(17,9)]:
   for t in ['H','I']:
    for j,k in [(a,b),(b,a)]:
     ix=[hex(base+m.start())for m in re.finditer(re.escape(struct.pack('<2'+t,j,k)),s) if m.start()%2==0]
     if ix:print(t,j,k,*ix[:6])
