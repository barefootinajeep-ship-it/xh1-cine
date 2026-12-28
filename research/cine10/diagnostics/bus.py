import json,sys
from collections import Counter
from pathlib import Path
def load(n):
 import gzip
 p=Path(n)/'bus.json'
 return json.loads(p.read_bytes() if p.exists() else gzip.decompress(p.with_suffix('.json.gz').read_bytes()))
def summary(r,addr):
 for v,n in Counter((t['address']-addr,t['operation'][0],t['pc']) for t in r if t['address']&~4095==addr).most_common(16):
  a,op,pc=v
  values=Counter(t['value'] for t in r if t['address']==a+addr and t['operation'][0]==op and t['pc']==pc)
  print('%03x %s %x %d '%(a,op,pc,n),' '.join('%x:%d'%t for t in values.most_common(5)))
if __name__=='__main__':
 r=load(sys.argv[1])
 for addr in sys.argv[2:]:summary(r,int(addr,16))
