from pathlib import Path
import struct,sys,json
v=bytearray(0x10000)
for a in Path('params').glob('sample-*.bin'):
 off=int(a.stem.split('-')[-1],16)-0x3268000
 v[off:off+a.stat().st_size]=a.read_bytes()
def show(start,n=48):
 for i in range(start,start+n,16):
  print('%04x:'%i,*struct.unpack_from('<8H',v,i))
if __name__=='__main__':
 show(0x2480,64)
 show(0x8e50,64)
 for x in [5216,5248,3016,5120,2880,2976,3840,4096,2160,1600]:
  print(x, ' '.join('%x'%n for n in range(0x1000,0x9000) if v[n:n+2]==struct.pack('<H',x))[:130])
