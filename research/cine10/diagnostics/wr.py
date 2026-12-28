from bus import *
def last(r,*regions):
 for page in regions:
  regs={};n=0
  for t in r:
   if t['operation']=='write' and t['address']&~4095==page:
    regs[t['address']&4095]=t['value'];n+=1
  print(hex(page),n,' '.join('%x:%x'%(k,regs[k])for k in sorted(regs) if k<0x40 or k>=0xc0 and k<0x200))
if __name__=='__main__':last(load(sys.argv[1]),*[int(a,16) for a in sys.argv[2:]])
