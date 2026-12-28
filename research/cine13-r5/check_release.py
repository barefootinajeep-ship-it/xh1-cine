"""Audit the offline R5 proof package, without camera files or the ARM simulator."""
from html.parser import HTMLParser
from pathlib import Path
import json
from evidence import analyze, digest, lcd_checks, logs, one, require
from application import ORIGINAL

ROOT = Path(__file__).resolve().parents[1]
R5 = '4500d8a21b7a9f96634769f6c83a43d22d2f2d636b30096786039090a0c931c2'
R4 = 'f4657265137e0c1ae8e0a1123870655411ec2251b25d4a9187d1fd3f8759920b'
DELTA = '1a8dd92ae576ed5e457429906f4f0284bf3f9307f689c1a6cbbd7d3cf095cd76'


class Links(HTMLParser):
    def handle_starttag(self, tag, attrs):
        require(tag not in ('script', 'iframe', 'object'), 'unexpected active resource')
        for key, v in attrs:
            if key in ('href','src'):
                f=(ROOT/v).resolve()
                require(ROOT in f.parents and f.is_file(), 'missing local media '+v)


def inventory():
    hashes = {}
    for row in (ROOT/'SHA256SUMS').read_text().splitlines():
        sha, name = row.split('  ',1)
        path = ROOT/name
        require(name not in hashes and ROOT in path.resolve().parents and not path.is_symlink(), name)
        require(path.is_file() and digest(path.read_bytes()) == sha, 'digest '+name)
        hashes[name] = sha
    files = [p for p in ROOT.rglob('*') if p.is_file() and '__pycache__' not in p.parts and
             p.name not in ('SHA256SUMS', '.DS_Store')]
    require(set(hashes)=={p.relative_to(ROOT).as_posix() for p in files}, 'inventory')
    require(not any(p.suffix.lower() in ('.dat','.bin','.img','.zip') for p in files),
            'unexpected startup or installation file')
    require(hashes['emulator/movie-mode.json']==DELTA, 'virtual overlay changed')
    Links().feed((ROOT/'index.html').read_text())
    return len(files)


def check_photo():
    def screens(group, labels):
        paths={n: ROOT/'screens'/(s+'.png') for n,s in labels.items()}
        return lcd_checks(ROOT/'evidence'/group, paths)
    rows, lcd = screens('photo',{3:'original-choice',6:'cancel',17:'reopen',18:'restore-200',23:'stock-live'})
    active, setup = screens('scope',{2:'movie-mode',3:'frame-rate',4:'bitrate',6:'movie-setting',
                                     7:'live-view',9:'recording'})
    require(len(rows)==24 and len(active)==11, 'session length')
    require(lcd[3]==lcd[6]==lcd[18]==lcd[21], '200 Mbps preference lost')
    require(lcd[4]==lcd[7]==lcd[17]==lcd[20]==setup[2], 'scope row changed')
    require(lcd[8]==lcd[9]==lcd[10]==setup[3], 'frame-rate scroll changed selection')
    require(lcd[11]==lcd[12]==lcd[13]==setup[4]==setup[5], 'bitrate scroll changed selection')
    require(lcd[14]==lcd[16]==lcd[19]==setup[6], 'confirmed caption or BACK')
    require(lcd[15]==setup[7] and lcd[15]!=lcd[23], 'live rate')
    require(lcd[2]==lcd[5]==lcd[22] and lcd[2]!=lcd[14], 'parent page isolation')
    preview={4,7,8,9,10,11,12,13,14,15,16,17,19,20}
    for n,row in enumerate(rows):
        ui=bytes(row['ui'])
        expected_status=0xf7d if 14<=n<=21 else 0
        require(int.from_bytes(ui[:4],'little')==int(n in preview) and
                int.from_bytes(ui[4:8],'little')==expected_status, 'wrong confirmation state '+str(n))
        if n in (2,3,5,6,18,21,22,23):
            require(row['banks']==[[1,1,0,6,1]]*2, f'24P 200Mbps restoration {n}')
        if n in (14,15,16,17,19,20):
            require(row['banks']==[[1,1,2,6,1]]*2, 'wrong carrier')
    require(all(row['ui'][4:8]==[125,15,0,0] for row in active[6:]), 'changed during recording')
    pressure, panels = screens('pressure',{
        1:'full-hd', 5:'dci-100', 6:'uhd', 7:'hd', 8:'full-hd-17', 9:'full-hd-24',
        21:'pressure-error', 23:'pressure-recovery', 27:'high-speed'})
    require(len(pressure)==31 and panels[1]==panels[3], 'browsing changed Full HD preference')
    require(panels[2]==panels[4]==panels[10]==setup[2] and len(set(panels[4:10]))==6,
            'six format navigation')
    require([x['banks'][0][0] for x in pressure[5:10]]==[1,0,4,3,2], 'stock format order')
    require(panels[22]==panels[13] and panels[23]==panels[11] and panels[21]!=panels[22],
            'recorder error recovery')
    require(all(r['ui'][:8]==[0]*8 and r['banks'][0][3]!=6 for r in pressure[27:]) and
            panels[28]==panels[29], 'high-speed lockout')


def check_result():
    overlay=json.loads((ROOT/'emulator/movie-mode.json').read_bytes())
    changed=sum(a!=b for _,left,right in overlay for a,b in zip(left,right))
    require(len(overlay)==372 and changed==8538, 'sparse application')
    end=0x40000
    for offset,old,new in overlay:
        require(offset>=end and len(old)==len(new) and 0<len(new)<=64, 'overlap or oversized data')
        end=offset+len(old)
    arm=json.loads((ROOT/'evidence/arm.json').read_bytes())
    require(arm['application_sha256']==R5 and sum(arm['ui'].values())==66536 and
            arm['isolation']['original_timing_descriptors']==117 and
            arm['recorder']['comparisons']==32256, 'isolated ARM suite')
    check_photo()
    cases={'scope':dict(chart=True),'stock':dict(expect_dci=True),'control':dict(expect_dci=True),
           'r4-pressure':dict(diagnostic=True),'pressure':dict(diagnostic=True),
           'clock':dict(chart=True, expected_sensor_hz=24)}
    scenarios = json.loads((ROOT/'emulator/scenarios.json').read_text())
    require(set(scenarios)=={'photo', 'stock', 'control', 'scope', 'clock', 'pressure'}, 'replay set')
    results={}
    for label in ['photo',*cases]:
        folder=ROOT/'evidence'/label
        rows=logs(folder)
        expected={'stock':ORIGINAL,'r4-pressure':R4}.get(label,R5)
        require(one([x['sha256']for x in rows if x.get('virtual_file')=='ffboot.bin'])==expected, label)
        if label!='r4-pressure':
            plan=one([dict(x) for x in rows if 'plan' in x])
            plan['application']=expected
            require(scenarios[label]==plan, 'replay mismatch '+label)
        if expected==R5:
            check=one([x for x in rows if 'full_image_comparison' in x])
            require(check['full_image_comparison'] and check['modified_bytes']==changed and check['tick']==0,
                    'application preload')
        if label in cases:
            results[label]=analyze(folder,**cases[label])
    require(results['stock']['movie']==results['control']['movie'], 'ordinary DCI MOV differs')
    require(results['scope']['movie']['decoded']==180 and results['scope']['movie']['seconds']==3 and
            round(results['scope']['movie']['mbps'],2)==50.52, 'chart movie')
    require(results['scope']['cadence_60p_accepted'] and not results['clock']['cadence_60p_accepted'],
            'clock control')
    for field in ('application','language','movie_ticks_override','tick_hz'):
        require(scenarios['scope'][field]==scenarios['clock'][field], 'clock setup mismatch')
    require(scenarios['clock']['plan'].split('2350 q')[0]==scenarios['scope']['plan'].split('2350 q')[0],
            'different shutter inputs')
    for label in ('r4-pressure', 'pressure'):
        pressure=results[label]
        require(pressure['sensor_ready_reads']==87 and pressure['completions']==54 and
                2000<pressure['off_ms']<2100 and pressure['movie'] is None, 'throughput diagnostic')
    require(len({x['controller_hash'] for x in results.values()})==1 and
            results['scope']['controller_events']==193,'controller comparison')
    _, stock=lcd_checks(ROOT/'evidence/stock',{})
    _, control=lcd_checks(ROOT/'evidence/control',{})
    require(control[2:]==stock[1:], 'ordinary 24p screens changed')
    return results


def verify():
    files=inventory()
    tests=check_result()
    saved=json.loads((ROOT/'evidence/summary.json').read_bytes())
    require(json.loads(json.dumps(tests))==saved,'inconsistent test summary')
    print(f'PASS   {files} files and offline links')
    print('PASS   six menu states, selection, BACK, previous bitrate and native frame captures')
    print('PASS   180 MOV samples, timing, codec completions and two sensor markers per frame')
    print('PASS   DCI 24P control matches the stock MOV byte for byte')
    print('CHECK  slower virtual encoder stops early. No physical 60p validation.')


if __name__=='__main__':
    verify()
