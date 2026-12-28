from look import *
def refs(x,a):
 n=0
 for q in re.finditer(re.escape(struct.pack('<I',a)),x):
  p=q.start()
  if p%4==0 and p<0x1d20000 and 0xc00000<=word(x,p+4)<0x1bfffff:
   print(hex(p),hex(word(x,p+4)),end=' ')
   n+=1
 print(n)
if __name__=='__main__':
 for a in [0x1551,0x128b,0x14a4,0x120c]:refs(d,a)
