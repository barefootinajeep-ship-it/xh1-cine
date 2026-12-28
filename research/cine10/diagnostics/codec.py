from bus import *
def scan(folder,verbose=False):
 rows=load(folder); groups={}; prev=None
 for t in rows:
  a=t['address']
  if a>>12 not in (0xfff5c,0xfffcc):continue
  op=t['operation'][0];v=t['value'];time=t['tick']/54000
  key=(a,op,v)
  if key==prev:
   groups[key][2]+=1;groups[key][1]=time;continue
  if key not in groups:
   groups[key]=[time,time,1]
   if not verbose: continue
  else:
   groups[key][2]+=1;groups[key][1]=time
  prev=key
  if verbose:print('%.4f %s %08x %08x'%(time,op,a,v))
 if not verbose:
  for (a,op,v),(b,e,n) in groups.items(): print('%.4f %.4f %s %08x %08x %d'%(b,e,op,a,v,n))
if __name__=='__main__':scan(sys.argv[1],len(sys.argv)>2)
