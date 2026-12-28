from look import *
def mboxes(x):
 for i,name in T.items():
  u=tc(x,i); a=u[2]
  ix=x.find(b'\xc4\x81\xd3\x00',a,u[4])
  if ix>0:yield (i,name,u[51],ix,words(x,ix-20,5))
if __name__=='__main__':
 for i,name,j,ix,w in mboxes(d):
  print('%05x %-10s %02x | '%(i,name,j)+' '.join('%08x'%z for z in w))
