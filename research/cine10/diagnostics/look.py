import re,struct
from pathlib import Path
def load(name):
 import gzip
 path=Path(name+'.ram')
 if path.exists():return path.read_bytes()
 return gzip.decompress(Path(str(path)+'.gz').read_bytes())
m=load('menu');d=load('dci');r=load('nav')
def word(s,a):return struct.unpack_from('<I',s,a)[0]
def words(s,a,n):return struct.unpack_from('<%dI'%n,s,a)
def dump(s,a,n):
 for i in range(a,a+n,16):print('%08x'%i,' '.join('%08x'%v for v in words(s,i,4)),''.join(chr(b) if 31<b<127 else '.' for b in s[i:i+16]))
if __name__=='__main__':
 for name,x in [('dci',d),('nav',r)]:
  diff=[]
  for i in re.finditer(b'[ -~]{9,}',x):
   if i.group()!=m[i.start():i.end()] and any(v in i.group() for v in (b' ',b':',b'/')):diff.append((hex(i.start()),i.group()[:95]))
  print(name,len(diff),diff[:20],diff[-6:])
T={i.start():m[i.start()+0xd0:i.start()+0xd9].decode('ascii','replace').strip() for i in re.finditer(b'DRHT',m[:0x90000]) if i.start()%4==0 and word(m,i.start()+0x28)==i.start()+0xd0}
def tc(x,i):return words(x,i,52)
def stats():
 for i,name in T.items():
  a,b,c=[tc(x,i) for x in (m,d,r)]
  if b[1]!=a[1] or c[1]!=a[1] or b[12]!=c[12]:print('%05x %-10s %5d %5d |%2d %2d %2d | %08x %08x %08x | %08x %08x %08x'%(i,name,b[1]-a[1],c[1]-a[1],a[12],b[12],c[12],a[2],b[2],c[2],a[27],b[27],c[27]))
