from pathlib import Path
from collections import Counter,defaultdict
import json,subprocess
def raw(z):return subprocess.check_output(['zstd','-qdc',str(z)])
def bus(name,index=-1):
 paths=sorted(Path(name).glob('bus*.zst'),key=lambda p:int(p.stem.split('-')[-1].split('.')[0]))
 return json.loads(raw(paths[index]))
def regmap(name,lo=0,hi=0x100000000,reads=False,after=0,index=-1):
 m=defaultdict(list)
 for r in bus(name,index):
  if r['tick']/54000<after:continue
  if r['operation']!='write' and not reads:continue
  if lo<=r['address']<hi:
   m[r['address']].append(r)
 return m
def cmp(names,lo=0,hi=0x100000000,reads=False,after=0,index=-1,diff=True,skips=()):
 groups=[regmap(name,lo,hi,reads,after,index) for name in names]
 for a in sorted(set.union(*(set(x) for x in groups))):
  if a in skips:continue
  sets=[list(dict.fromkeys(v['value'] for v in g[a])) for g in groups]
  if not diff or not all(x==sets[0] for x in sets):
   print('%08x'%a,'|'.join(' '.join('%x'%v for v in s[-8:])+('..%d'%len(s) if len(s)>8 else '')for s in sets))
if __name__=='__main__':
 import sys
 cmp(sys.argv[1:])
