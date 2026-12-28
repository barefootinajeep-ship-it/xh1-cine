from pathlib import Path
from struct import *
import sys
for name in sys.argv[1:]:
 s=next(Path(name).glob('sample-*-3ec88000.bin')).read_bytes()
 for a in [0x2a0,0x2c0,0x320,0x340]:print(name,hex(a),unpack_from('<8I',s,a))
