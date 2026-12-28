"""Simulate eight damaging changes in memory. Never edit a file on disk."""
import gzip
import json
from pathlib import Path
import sys
from unittest.mock import patch
from verify import verify

folder = Path(sys.argv[1])
plain = folder / 'bus.json'
source = plain.read_bytes() if plain.exists() else gzip.decompress((folder/'bus.json.gz').read_bytes())
read_bytes = Path.read_bytes
read_text = Path.read_text
exists = Path.exists

def rejection(reason):
    try:
        verify(folder)
    except ValueError as exc:
        if reason not in str(exc):
            raise
        print('PASS', str(exc))
        return
    raise ValueError('change was not detected for ' + reason)

def event_case(address, operation, reason):
    trace = json.loads(source)
    item = next(x for x in trace if x['operation']==operation and x['address']==address)
    item['value'] ^= 8
    revised = json.dumps(trace).encode()
    with patch.object(Path, 'exists', lambda p: p == plain or exists(p)), \
         patch.object(Path, 'read_bytes', lambda p: revised if p==plain else read_bytes(p)):
        rejection(reason)

event_case(0xfff98008, 'write', 'raw input mismatch')
event_case(0xfffc30c0, 'write', 'developer output mismatch')
event_case(0xfffcc400, 'write', 'encoder input mismatch')
event_case(0xfffcce0c, 'write', 'wrong setting')
event_case(0xfff390d0, 'write', 'wrong setting')
event_case(0xfffccd88, 'read', 'byte sum mismatch')
d = json.loads((folder/'decoded.json').read_text())
d['slow_indices'][70] = d['slow_indices'][10]
with patch.object(Path, 'read_text', lambda p: json.dumps(d) if p.name=='decoded.json' else read_text(p)):
    rejection('visible marker and sensor time differ')
with patch.object(Path, 'read_bytes', lambda p: b'bad'+read_bytes(p)[3:] if p.suffix=='.MOV' else read_bytes(p)):
    rejection('MOV differs from firmware data on the virtual card')
