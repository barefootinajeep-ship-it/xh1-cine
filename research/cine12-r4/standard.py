"""Check ordinary-mode control recordings independently of the cinema workflow."""
import gzip
import json
import sys
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from movcheck import audit, require

PROFILES={
 "dci50": ([1,1,2,1],4096,2160,24000,1000),
 "dci24": ([1,1,1,1],4096,2160,24000,1000),
 "uhd30": ([0,3,1,0],3840,2160,30000,1001),
 "uhd24": ([0,0,1,1],3840,2160,24000,1001),
 "wide24": ([3,1,2,1],2048,1080,24000,1000),
 "uhd25": ([0,2,1,1],3840,2160,25000,1000),
 "fhd50": ([2,4,1,1],1920,1080,50000,1000),
 "fhd60": ([2,5,1,0],1920,1080,60000,1001),
}

def one(rows,key):
    hits=[r for r in rows if key in r]
    require(len(hits)==1, 'one required log row for '+key)
    return hits[0]

def read_bus(p):
    if (p/'bus.json').exists():return json.loads((p/'bus.json').read_bytes())
    return json.loads(gzip.decompress((p/'bus.json.gz').read_bytes()))

def verify_standard(p,mode,decode=True):
    bank,w,h,clock,step=PROFILES[mode]
    fps=Fraction(clock,step)
    mbps=50 if mode in ('dci50','wide24') else 100
    # Register pair observed on the corresponding Fuji presets.
    rate={100:0x18400,50:0xc200}[mbps]
    # The earlier X-H1 Full HD control writes all 68 macroblock rows.
    # Its QuickTime display size and decoded frames remain 1920 x 1080.
    coded_h=(h+15)//16*16
    rows=[json.loads(x) for x in (p/'stock.log').read_text().splitlines() if x.startswith('{')]
    require(one(rows,'active_banks')['active_banks']==[bank,bank],'wrong movie mode after selection')
    run=one(rows,'commanded_seconds')
    n=run['commanded_seconds']*round(fps)
    tree=one(rows,'tree')['tree']
    require(tree['present'] and not tree['busy'] and not tree['data_faults'] and not tree['fault_history'],'card fault')
    def leaves(nodes):
        for x in nodes:
            if x['kind']=='file': yield x
            yield from leaves(x['children'])
    movies=[x for x in leaves(tree['entries']) if x['path'].lower().endswith('.mov')]
    f=p/'DSCF0001.MOV'
    rec=one(rows,'card_sha256')
    require(len(movies)==1 and rec['card_path']==movies[0]['path'] and rec['bytes']==movies[0]['bytes']==f.stat().st_size
            and sha256(f.read_bytes()).hexdigest()==rec['card_sha256'],'movie mismatch')
    bus=read_bus(p)
    require(one(rows,'omitted')['omitted']==0 and one(rows,'transactions')['transactions']==len(bus) and all(x['accepted'] for x in bus),'incomplete bus')
    def values(addr,op='write'):
        return [r['value'] for r in bus if r['address']==addr and r['operation']==op]
    for address,value in [(0xfffcce00,w),(0xfffcce04,coded_h),(0xfffcce0c,int(fps)),(0xfffcce78,step),(0xfffcca80,rate&65535),(0xfffcca84,rate>>16)]:
        require(set(values(address))=={value},'encoder setting '+hex(address)+' '+str(set(values(address))))
    lengths=[(l+(h<<16))//8 for l,h in zip(values(0xfffccd88,'read'),values(0xfffccd8c,'read'))]
    require(len(lengths)==len(values(0xfffcc400))==n,'frame count')
    require(values(0xfffccc00)==[0x800,0x400]+[0x8000]*n+[0x2000],'incomplete recording')
    require(max(x['output_bytes'] for x in rows if 'output_bytes' in x)==sum(lengths),'encoder and movie byte counts')
    data=audit(f,lengths)
    v=data['tracks']['vide']
    require(v['samples']==n and v['entry']==(w,h) and v['track']==[w,h] and v['sps']['visible']==[w,coded_h] and
            v['fps']==str(fps) and v['sync_matches'],'movie size, sync samples or clock')
    require(data['tracks']['tmcd']['samples']==n,'timecode frame count')
    for kind in ('soun','tmcd'):
        t=data['tracks'][kind]
        require(t['duration']*clock==n*t['timescale']*step,'duration mismatch for '+kind)
    if decode:
        decoded=json.loads((p/'decoded.json').read_text())
        require(decoded['complete'] and decoded['decoded']==n and decoded['decoded_sizes']==[str(w)+'x'+str(h)]
                and decoded['monotonic'] and abs(decoded['track_fps']-float(fps))<.001
                and abs(decoded['last']-decoded['first']-(n-1)/float(fps))<.000002,'decode or timing mismatch')
    raster={(a & 65535, b & 65535, c) for a in values(0xfff390c4) for b in values(0xfff390c8) for c in values(0xfff390d0)}
    expected=set() if h==1080 else {(5248,3016,10496)}
    require(raster==expected,'sensor window did not match control')
    data.update(mode=mode,card=rec['card_path'],raw_sensor_and_pitch=list(next(iter(raster))) if raster else None,nominal_mbps=mbps,
                frames_decoded=n if decode else None,frames_verified=n)
    return data

if __name__=='__main__':
    print(json.dumps(verify_standard(Path(sys.argv[1]),sys.argv[2]),indent=2,sort_keys=True))
