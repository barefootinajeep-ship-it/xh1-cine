from pathlib import Path
import json
base=Path(__file__).resolve().parent
for name in ('live1','live2'):
    d=json.loads((base/(name+'.json')).read_text())
    assert d['device_info']['model']=='X-H1'
    assert d['initialPriority']==d['finalPriority']==d['closed']==d['terminated']==1
    assert d['size']==[640,480]
    assert all(o['response']==8193 for o in d['observations'])
    assert [o['op'] for o in d['observations'] if o['op']!=0x1015]==[0x1016,0x101c,0x1008,0x1009,0x1018,0x1016]
    assert [(o['parameter'],o['set']) for o in d['observations'] if o['op']==0x1016]==[(0xd207,2),(0xd207,1)]
    print(name,d['size'],next(o['length'] for o in d['observations'] if o['op']==0x1009),'bytes')
import csv,struct,collections
for name,run in json.loads((base/'af-data.json').read_text()).items():
    assert run['closed'] and len(run['observations'])==440
    counts=collections.Counter()
    with (base/(name+'.csv')).open('w') as file:
        writer=csv.writer(file)
        writer.writerow(['D171_ms','focus_signed','D209_ms','AF_status','500A_ms','mode','D347_ms','focus_point'])
        for i in range(0,440,4):
            group=run['observations'][i:i+4]
            assert all(a['response']=='0x2001' and a['op']=='0x1015' for a in group)
            assert [a['param'] for a in group]==['0xd171','0xd209','0x500a','0xd347']
            f,s,m,p=group
            v=struct.unpack('<h',struct.pack('<H',f['scalar']))[0]
            point=bytes.fromhex(p['data'].split('0x')[1].split('}')[0])[1:-2].decode('utf-16le')
            counts[s['scalar']]+=1
            writer.writerow([f['ms'],v,s['ms'],s['scalar'],m['ms'],hex(m['scalar']),p['ms'],point])
    print(name,counts)
