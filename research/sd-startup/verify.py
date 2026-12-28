"""Recheck archived observations without OpenFugaku or firmware files."""
from pathlib import Path
import json,hashlib
root=Path(__file__).resolve().parent
def read(name):
    return json.loads((root/(name+'.json')).read_text())
def require(ok):
    if not ok:raise ValueError('Inconsistent lab evidence')
s,b,r=map(read,['startup','blank','build'])
require(s['selector']==b['selector']=='C')
require(s['readback']=={'ffsys.bin':2048,'ffboot.bin':51232768})
require(b['readback']=={'ffsys.bin':2048,'blank.bin':51232768})
require(s['frames']==b['frames'] and s['frames'][-1][0]==12000)
require((root/'blank.png').read_bytes()==(root/'startup.png').read_bytes())
require(read('paired')['frames'][-1][-1]!=read('control')['frames'][-1][-1])
for name in ['gpio','long','boardbus']:
    t=read(name)
    require(t['image']==r['hashes']['ffboot.bin'] and t['boot_proven']==False)
t=read('boardbus')
require(t['instructions_started']==2000000 and t['distinct_addresses']==1202)
require(len(set(map(tuple,t['bus_end'])))==1)
print('Consistent SD lab observations. Camera boot remains unverified.')
