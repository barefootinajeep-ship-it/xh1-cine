from mb import *
from base import *
dest={w[1]:name for i,name,j,ix,w in mboxes(d) if w[3]==j and w[1]<0x3000000}
for n in 'urb':
 begin()
 b.memory_write_watch_begin([(a,a+7) for a in dest],100000)
 press(n,145,600)
 result=b.memory_watch_state()
 print(n,len(result['records']),result.get('violation'),result['records'][:1],flush=True)
 Path('mb-'+n+'.json').write_text(json.dumps([dest,result['records']]))
 b.memory_watch_end()
b.close()
