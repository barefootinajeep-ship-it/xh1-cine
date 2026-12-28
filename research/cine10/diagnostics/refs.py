from brief import *
def movrefs(base,a=0xc00000,b=0x1b90000):
 def enc(n,op):return ((n&0xf000)<<4)|(n&4095)|(op<<20)
 patt=struct.pack('<I',enc(base&65535,48))
 key=enc(base>>16,52)
 for q in re.finditer(re.escape(patt[:1]),m[a:b]):
  p=a+q.start()
  if p&3 or (word(m,p)&0x0fff0fff)!=enc(base&65535,48):continue
  reg=word(m,p)&0xf000
  if any((word(m,j)&0xfffffff)==key|reg for j in range(p+4,p+20,4)):yield p
def refs(base,offset,start=0xc00000,end=0x1b90000):
 for p in movrefs(base,start,end):
  reg=word(m,p)>>12&15
  for j in range(p+8,p+64,4):
   val=word(m,j)
   if (val&0x0c000000)==0x4000000 and ((val>>16)&15)==reg and (val&0xfff)==offset:
    print(hex(p),*next(code(j,4))[1:],hex(j))
    break
   if (val&0x0e000000)==0xa000000:break
if __name__=='__main__':
 for p,op,v in code(0x1a84000,0x10):pass
 cs.skipdata=True
 for p,op,v in code(0x1a84000,0x20000):
  if v.endswith('#0x1000') and op.startswith(('bic','tst','mov','orr','and')):print('%x %s %s'%(p,op,v))
def blrefs(dest,a=0xc00000,b=0x1b90000):
 for pos in re.finditer(b'\xeb',m[a:b]):
  p=a+pos.start()-3
  if not p&3 and word(m,p)&0xffffff==((dest-p-8)//4)&0xffffff:yield p
def calls(a,l):
 cs.skipdata=True
 for p,op,v in code(a,l):
  if op in ('bl','blx') or 'pc, [pc' in v or (op=='movw' and ', #0x12' in v):print('%x %s %s'%(p,op,v))
