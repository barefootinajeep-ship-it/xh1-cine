from base import *
import random
regs=[json.dumps({'Arm32':r}) for r in ({'R':15},{'R':14},{'R':13})]
for name in ['u','r','b']:
 begin();press(name);wait(350)
 rng=random.Random(239)
 rows=[]
 for n in range(1200):
  wait(rng.uniform(.05,.55))
  rows.append([[b.reg_read(cpu,r) for r in regs] for cpu in (0,1)])
 for i in range(2): print(name,i,Counter(hex(v[i][0]) for v in rows).most_common(7),flush=True)
 Path(name+'sample.json').write_text(json.dumps(rows))
b.close()
