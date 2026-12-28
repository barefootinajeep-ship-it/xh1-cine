"""Verify the local R4 files and evidence without contacting a camera or network."""
from pathlib import Path
import hashlib, json, re
from check_card import require, BUILD, check_package
from audit_release import ROOT, audit
from compare_recordings import comparisons
from high_speed import check as check_speed
from full_hd_clock import analyze as check_clock

def file_list():
    entries=(ROOT/'SHA256SUMS').read_text().splitlines()
    seen=set()
    for row in entries:
        m=re.fullmatch(r'([a-f0-9]{64})  (.+)',row)
        require(m,'invalid SHA256SUMS line')
        expected,name=m.groups()
        path=ROOT/name
        require(name not in seen and path.is_file() and ROOT in path.resolve().parents
                and not path.is_symlink() and path.resolve()==path,'invalid or repeated file '+name)
        h=hashlib.sha256()
        with path.open('rb') as f:
            for block in iter(lambda:f.read(256*1024),b''):h.update(block)
        require(h.hexdigest()==expected,'changed file '+name)
        seen.add(name)
    require({'README.md','Verification.md','manifest.json','SD-card/ffboot.bin','SD-card/ffsys.bin',
             'verification/results.json','verification/comparison.json','tools/structure.py'}.issubset(seen),
            'essential files missing from list')
    return len(seen)

def main():
    size=file_list()
    print('PASS',size,'checksums')
    base=ROOT/'verification'
    def stored(name):
        return json.loads((base/name).read_bytes())
    result=audit()
    require(result==stored('results.json'),'saved menu or recording results differ')
    require(check_speed()==stored('high-speed.json'),'high-speed reference mismatch')
    clock=check_clock()
    require(clock['matching_24hz_movie_bytes'] and clock==stored('full-hd-clock.json'),'different Full HD clock comparison')
    print('PASS matched 17:9 control response at both clock settings, including the documented no-file case')
    pairs=comparisons()
    require(pairs==stored('comparison.json'),'saved transition results differ')
    for name in ('matrix','counter','structure'):
        require(stored(name+'.json')['sha256']==BUILD,'wrong application for '+name)
    live=[r for r in result.values() if r.get('frames')]
    continuous=[v for v in pairs.values()if 'outputs' in v]
    extra=[clip for data in continuous for clip in data['outputs']]
    clips=len(live)+len(extra)
    frames=sum(q['frames'] for q in live+extra)
    print('PASS',len(result)+len(continuous),'R4 application sessions')
    print('PASS',clips,'R4 movies,',frames,'frames,',len(continuous),'consecutive pairs')
    print('PASS matching R2 high-speed settings and byte-identical return to DCI 24p at 50 Mbps')
    print('PASS virtual camera checks only. Physical startup and recording are unverified.')
    print('SD ZIP SHA-256',check_package(ROOT)['archive_sha256'])

if __name__=='__main__':main()
