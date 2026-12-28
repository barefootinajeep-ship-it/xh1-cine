"""Short, read-only summary of guest recorder queues without running a simulator."""
import json
from readings import *
def view(folder):
 log=[json.loads(t)for t in Path(folder,'guest.log').read_text().splitlines()if t.startswith('{')and 'stage'in t]
 f={q['ms']:q for q in log}
 memo={t:struct.unpack_from('<7I',x,32)for t,x in snapshots(folder,'10ecf40')}
 print(folder,'ms      avc stage SD    source pcm   slice  next  submit   sample/limit/application')
 for t,x in snapshots(folder,'1efe9e0'):
  q=f.get(t,{});st=q.get('stage',())
  d=memo.get(t,())
  pcm,index,other,first,last=struct.unpack_from('<5I',x,0x1d0)
  print(t,'%5s'%q.get('frames','-'),''.join(map(str,st)),'%5s'%q.get('sd','-'),'%5d %6d %5d %5d %6d'%(index,pcm,x[0x1c4],first,last),' '.join(map(str,d)) if any(d)else '')
if __name__=='__main__':
 for n in sys.argv[1:]:view(n)
