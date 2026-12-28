from look import *
from capstone import *
cs=Cs(CS_ARCH_ARM,CS_MODE_ARM+CS_MODE_LITTLE_ENDIAN)
cs.skipdata=True
def dis(a,n=180,s=m):
 for ins in cs.disasm(s[a:a+n],a):
  note=''
  if ins.mnemonic.startswith('ldr') and '[pc, #' in ins.op_str and '!' not in ins.op_str:
   try:
    ref=ins.address+8+int(ins.op_str.split('[pc, #')[1].split(']')[0],0)
    note=' =%08x'%word(s,ref)
   except:pass
  print('%07x %-7s %s%s'%(ins.address,ins.mnemonic,ins.op_str,note))
if __name__=='__main__':
 import sys
 for arg in sys.argv[1:]:
  a,*n=arg.split(':');dis(int(a,16),int(n[0],16) if n else 180)
