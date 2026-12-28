from bus import *
from collections import Counter
from statistics import median
for path in sys.argv[1:]:
 r=load(path)
 def arr(a,op='w',val=None):
  return [(x['tick']/54000,x['value']) for x in r if x['address']==a and x['operation'][0]==op and (val==None or x['value']==val)]
 def stats(a,op='w',val=None):
  x=arr(a,op,val);ts=[t for t,v in x];dt=[b-a for a,b in zip(ts,ts[1:])]
  if not x:return
  print('%08x %d %s'%(a,len(x),' '.join('%x'%k for k,n in Counter(v for t,v in x).most_common(3))), '%.2f %.2f %.2f ms'%(min(dt),median(dt),max(dt)) if dt else '')
 for a in (0xfff390c4,0xfff390c8,0xfff390d0,0xfff9800c,0xfff98014,0xfffc3008,0xfffc3014,0xfffc3018,0xfffc301c,0xfffc30c4,0xfffc30cc,0xfffcce00,0xfffcce04,0xfffcce0c,0xfffcce10,0xfffcce14,0xfffcce34,0xfffcce80,0xfffcce84,0xfffcca80):stats(a)
 stats(0xfff390e0,'r',1)
 stats(0xfff98008)
 stats(0xfffc30c8)
 stats(0xfffcc400)
 stats(0xfffccc00,'w',0x8000)
