from common import *
def reg(i):return json.dumps(dict(Arm32={'R':i} if isinstance(i,int) else i))
def read(b,k):return b.reg_read(0,reg(k))
def write(b,k,v):b.reg_write(0,reg(k),v)
def urr(b):return [read(b,i) for i in ['Cpsr',*range(16)]]
def restore(b,v):
 write(b,'Cpsr',v[0])
 for i,x in enumerate(v[1:]):write(b,i,x)
