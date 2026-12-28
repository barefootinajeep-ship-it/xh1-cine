"""Offline consistency checks, no third-party dependencies."""
import hashlib,json
from pathlib import Path
def validate(ok):
    if not ok:raise ValueError('Inconsistent build or test evidence')
def load(n):return json.loads(Path(n).read_text())
for line in Path('SHA256SUMS').read_text().splitlines():
    h,n=line.split('  ',1)
    validate(hashlib.sha256(Path(n).read_bytes()).hexdigest()==h)
m=load('image/BUILD.JSN');b=load('baseline.json');v=load('virtual.json');a=load('arm-results.json')
validate(m['stock_sha256']==b['hashes']['FWUP0015.DAT'] and not m['installable'])
for n,rec in m['files'].items():
    raw=(Path('image')/n).read_bytes()
    validate(len(raw)==rec['size'] and hashlib.sha256(raw).hexdigest()==rec['sha256']==v['module']['readback']['XH1LAB/'+n])
validate(a['code']==m['files']['CINE.ARM']['sha256'] and not v['guest_execution_proven'])
validate(v['module']['display']==v['control']['display'] and v['module']['selector']=='C')
validate(sum(c['n'] for c in a['phase'].values())==1005 and set(a['crops'])=={'3840','4096'})
validate(a['stationary_ticks']==100 and [a['walk'][k]['within_184'] for k in ['2','6']]==[55,56])
print('Verified offline build files and saved test results. No hardware qualification.')
