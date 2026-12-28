from bus import *
from movcheck import *
dr=sys.argv[1]
r=load(dr)
a=next(Path(dr).glob('*.MOV')).read_bytes()
def z(addr):
 return [x['value'] for x in r if x['address']==addr and x['operation']=='read']
sizes=[(x+y*65536)//8 for x,y in zip(z(0xfffccd88),z(0xfffccd8c))]
i=a.index(b'stsz')
v=struct.unpack_from('>'+str(len(sizes))+'I',a,i+16)
bad=[(j+1,x,y,y-x)for j,(x,y)in enumerate(zip(sizes,v)) if y%64 or y-x<0 or y-x>=64]
print(len(sizes), sum(sizes),sum(v),len(bad),bad[:12])
print('align',min(y-x for x,y in zip(sizes,v)),max(y-x for x,y in zip(sizes,v)))
