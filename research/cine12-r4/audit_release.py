"""Verify the local two-file image, virtual boot, LCDs and camera-written movies.

No device, decoder or network access. This re-reads MOV samples and logged
transactions directly and cross-checks the results of the separate pixel decoder.
"""
from pathlib import Path
import json
import sys
from check_card import BUILD, FILES, INPUT, check_package, digest, require
from standard import PROFILES, one, verify_standard
from verify import verify
from trials import TESTS
from panels import check as lcd_check

ROOT=Path(__file__).resolve().parents[1]
CINE=0xf7d

def read_json(path):
    return json.loads(path.read_bytes())

def package():
    manifest=read_json(ROOT/'manifest.json')
    info=check_package(ROOT)
    require(all(manifest.get(k)==v for k,v in info.items()), 'manifest does not match files')
    require(not any(manifest[k] for k in ('rom_boot_verified','physical_boot_verified',
                'physical_recording_verified','physical_card_written')), 'unsupported hardware claim')
    require(manifest['input_update']==INPUT and manifest['files']['ffboot.bin']['sha256']==BUILD,'wrong build')
    image=(ROOT/'SD-card'/'ffboot.bin').read_bytes()
    require(image[0x10ecf44:0x10ecf48]==bytes(4),'preset active on startup')
    segments=[(a,b,digest(image[a:b])) for a,b in [(0x40000,0x900000),(0x9005c0,len(image))]]
    require((ROOT/manifest['zip']).stat().st_size==manifest['archive_bytes'] and manifest['header_unchanged'],
            'wrong archive length or header status')
    require(manifest['target']==dict(codec='AVC / H.264',container='MOV',width=3824,height=1600,fps=60,
            nominal_mbps=50,default_enabled=False),'incorrect movie description')
    return segments,manifest['modified_bytes']

def run(name,folder,expected):
    keys,seconds,scenario,profile,on=TESTS[name]
    raw=(folder/'stock.log').read_text().splitlines()
    require(not any(s.startswith('Error:') for s in raw),'guest error in '+name)
    log=[json.loads(s) for s in raw if s.startswith('{')]
    boot=one(log,'application_startup')
    require(boot['application_startup'] and not boot['rom_boot'] and boot['emulator_only']
            and boot['menu_preload_tick']==0, 'unsupported startup path')
    pins={f:s for f,(_,s) in FILES.items()}
    require({r['virtual_file']:r['sha256'] for r in log if r.get('readback')}==pins,
            'virtual card file mismatch')
    parts=[(r['start'],r['end'],r['sha256']) for r in log if r.get('from_virtual_file')=='ffboot.bin'
           and r['tick']==0 and r['end']-r['start']==r['bytes']]
    require(parts==expected[0],'incorrect image transfer')
    comparison=one(log,'full_image_comparison')
    require(comparison['tick']==0 and comparison['modified_bytes']==expected[1] and comparison['full_image_comparison'],
            'wrong file changes')
    require(one(log,'update_sha256')['update_sha256']==INPUT,'wrong input firmware')
    stages=['startup','before menu','movie tab','exit menu','movie drive']
    if seconds:stages+=['after recording']
    require([r['page_verified'] for r in log if 'page_verified' in r]==stages,'incomplete stage checks')
    early={r['at']:r['caption']for r in log if 'at' in r}
    require(all(early[t]==0 for t in ('pre-start','before menu','movie tab')),'cinema enabled too early')
    ui=one(log,'active_banks')
    labels={'scope':[1,1,2,1],'fast':[2,8,0,0],'hd24':[4,1,2,1],'dci200':[1,1,0,1]}
    slot=labels[profile] if profile in labels else PROFILES[profile][0]
    banks=[slot,slot]
    if profile=='fast':
        from high_speed import check as speed_compare
        # The DCI high-speed override uses different sensor modes in the two
        # native settings structures. Require each to match its own control.
        banks=[r[:4] for r in speed_compare()['settings_including_high_speed']]
    require(ui['scenario']==scenario and ui['keys']==keys and ui['native_presets']
            and ui['active_banks']==banks and ui['cinema'] is on
            and ui['caption']==early['movie drive']==(CINE if on else 0), 'selection mismatch')
    require(ui['high_speed_banks']==([0,0] if profile=='fast' else [6,6]),'high speed mode conflict')
    screens=lcd_check(folder)
    require(len(screens)==one(log,'panel_count')['panel_count'],'panel count')
    current=0
    transitions=[]
    for entry in log:
        if 'panel' not in entry:continue
        v=entry['caption']
        require(v in (0,CINE),'unknown screen indicator')
        if current!=v:
            require(entry['panel'].endswith('-confirmed'),'activation outside confirmation')
            transitions.append(bool(v))
        current=v
    expected_changes=[True] if on else []
    if name in ('exit-50','exit-uhd','same-return','cycle','speedcheck','speed-on','pal25','pal50','dci200','wide','hd'):expected_changes=[True,False]
    require(transitions==expected_changes and current==ui['caption'],'incorrect transitions in '+name)
    if name in ('speedcheck','speed-on','speed-cancel'):
        seq=[(x['high_speed_setting'],x['caption']) for x in log if 'panel' in x]
        expected_speed=[(6,0)]*4+[(6,CINE)]*2+[(0,CINE)]
        if name=='speed-cancel':expected_speed.append((6,CINE))
        else:expected_speed.append((0,0))
        if name=='speedcheck':expected_speed.extend([(6,0)]*3)
        require(seq==expected_speed,'incorrect high speed interaction')
    rec={'high_speed_banks':ui['high_speed_banks'],'profile':profile,'cinema':on,'panels':len(screens),'transitions':transitions,
         'setting_banks':ui['active_banks'],'scenario':scenario,'keys':keys,'seconds_requested':seconds}
    if not seconds:
        require(one(log,'menu_only')['menu_only'] and not list(folder.glob('*.MOV')),'unexpected movie')
    else:
        require({r['unchanged_after_recording']:r['sha256'] for r in log if 'unchanged_after_recording' in r}==pins,'startup files changed')
        require(early['after recording']==ui['caption'],'preset changed during clip')
        summary=one(log,'commanded_seconds')
        require(summary['commanded_seconds']==seconds and summary['cold_boot']
                and summary['stock']==(not on) and not summary['stock_image']
                and summary['variant']==('tight60' if on else 'standard'),'incorrect run description')
        check=verify(folder) if on else verify_standard(folder,profile)
        require(json.loads(json.dumps(check))==read_json(folder/'report.json'),'stale report')
        decode=read_json(folder/'decoded.json')
        video=check['tracks']['vide']
        require(decode['decoded']==video['samples'] and decode['complete'] and decode['monotonic']
                and not decode['reader_error'] and decode['max_pts_step_error_s']<0.000001,'decode failure')
        rec.update(frames=video['samples'],fps=video['fps'],size=list(video['entry']),
                   nominal_mbps=check['nominal_mbps'],sha256=check['sha256'])
        if on:
            require(decode['unique_luma']==decode['decoded']==check['decoded_frames_matching_sensor_time'],
                    'test pattern mismatch')
            rec.update(avc_mbps=check['avc_payload_bytes']*8/1e6/seconds)
    return rec,screens

def audit(names=None):
    expected=package()
    out={}
    screens={}
    for name in names or TESTS:
        r,s=run(name,ROOT/'verification'/name,expected)
        out[name]=r
        screens[name]=s
        print('PASS',name,r.get('frames','menu'),r['profile'],flush=True)
    if not names:
        a=screens['cycle']
        for i,other,n in [(4,'uhd-30',4),(10,'uhd-24',5),(16,'scope',4),(22,'full-hd',3)]:
            require(a[f'{i:02d}-confirmed']==screens[other][f'{n:02d}-confirmed']==a[f'{i+3:02d}-page'],
                    'cycle differs from individual choice')
        require(screens['cancel']['01-page']==screens['cancel']['04-back'],'cancel changed selection')
        require(screens['scope']['04-confirmed']!=screens['dci-50']['03-page'],'cinema and native status indistinguishable')
        require(screens['speedcheck']['07-confirmed']==screens['speed-on']['07-confirmed'],
                'different high-speed status screens')
        require(screens['speed-cancel']['05-page']==screens['speed-cancel']['07-back'],
                'high-speed cancel changed the screen')
        print('PASS top-level controls, high speed, cancel and cycle')
    return out

if __name__=='__main__':
    result=audit(sys.argv[1:])
    if not sys.argv[1:] and (ROOT/'verification/results.json').exists():
        require(result==read_json(ROOT/'verification/results.json'),'results file mismatch')
