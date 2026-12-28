from pathlib import Path
import os,sys,json,collections
sys.path.insert(0,str(Path(os.environ['REF'])/'v9/release'))
from port import Port,RATE
def check(ok):
 if not ok:raise RuntimeError('port mismatch')
def replay(events):
 p=Port()
 positions=[];counts=collections.Counter()
 for m in events:
    if m['port']!='lens':continue
    code=int(m['command'],16)
    p.transaction(m['tick'],code,m['value'])
    positions.append(p.position)
    counts[m['command']]+=1
 check(all(v==2000 for v in positions))
 return dict(commands=counts,readings=sorted(set(positions)))
out={}
for name in ('stock','switch'):
 data=json.load(open('../v4/'+name+'.json'))
 out[name]=replay([m for m in data['trace'][0] if m['ms']>=12100])
data=json.load(open('transition.json'))
out['transition']=replay(data['lens'])
p=Port()
p.transaction(0,0x54,3000)
p.transaction(0,0x56,2600)
pos=[]
for t in [0,50,100,150,200]:
 pos.append([t,p.transaction(t*RATE,0x21),p.ready])
check([v[1] for v in pos]==[2000,2150,2300,2450,2600])
check([v[2] for v in pos]==[False]*4+[True])
out['test_command']=pos
print(out)
Path('lens.json').write_text(json.dumps(out,indent=1))
