from refs import *
from collections import defaultdict
def regs(page):
 out=defaultdict(list)
 for q in re.finditer(b'\x4f',m[0xc00000:0x1bb0000]):
  p=q.start()+0xc00000-2
  if p&3:continue
  v=word(m,p)
  if v&0xfff0fff!=0x34f0000|((page>>16)&0xfff):continue
  for off in (4,8,12):
   prev=word(m,p-off)
   if prev&0xff0f000!=0x3000000|(v&0xf000):continue
   addr=(page&0xffff0000)|((prev>>4)&0xf000)|(prev&4095)
   if addr&0xfffff000==page:out[addr-page].append(p)
   break
 return out
if __name__=='__main__':
 for page in [0xfffcc000,0xfff5c000,0xfffd4000,0xfff1b000]:
  out=regs(page); locs=sorted(loc for k in out for loc in out[k])
  print(hex(page),len(out),len(locs),[hex(i) for i in locs[:6]],[hex(i) for i in locs[-5:]])
