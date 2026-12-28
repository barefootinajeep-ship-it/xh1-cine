from base import *
for name in ['u','r','b']:
 begin()
 b.take_console()
 for i,k in enumerate([name,'m']):
  press(k);wait(350)
  messages=b.take_console()
  Path(f'{name}{i}.log').write_text('\n'.join(messages))
  print(name,i,len(messages),Counter(x.split()[0] for x in messages if x).most_common(8),flush=True)
  shot(name+str(i))
b.close()
