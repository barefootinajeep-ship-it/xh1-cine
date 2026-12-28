"""Read emulator traces, virtual LCDs and native MOVs without a camera."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import statistics
import subprocess

from lcd import unpack_panel
from movcheck import require, audit


def digest(blob):
    return sha256(blob).hexdigest()


def expand(path):
    return subprocess.check_output(['zstd', '-qdc', str(path)]) if path.suffix == '.zst' else path.read_bytes()


def logs(folder):
    records = [json.loads(s) for s in (folder/'guest.log').read_text().splitlines() if s.startswith('{')]
    app = one([r for r in records if r.get('virtual_file') == 'ffboot.bin'])
    require(app['readback'] and records[-1].get('originals_intact'), str(folder))
    launch = one([r for r in records if r.get('application_startup')])
    require(launch['emulator_only'] and not launch['rom_boot'] and launch['menu_preload_tick'] == 0,
            'unexpected startup')
    require(all(r['tick'] == 0 for r in records if 'from_virtual_file' in r), 'late image load')
    return records


def one(values):
    require(len(values) == 1, f'expected one record, found {len(values)}')
    return values[0]


def lcd_checks(folder, screens):
    events = logs(folder)
    displayed = [r for r in events if 'panel' in r]
    settings = [r for r in events if r.get('at') == 'panel']
    require(len(displayed) == len(settings) and displayed, 'missing LCD')
    for i, (row, state) in enumerate(zip(displayed, settings)):
        require(row['ms'] == state['ms'] and int(row['panel'].split('-')[0]) == i, 'panel alignment')
        if i not in screens:
            continue
        require(digest(unpack_panel(screens[i].read_bytes())) == row['rgba_sha256'],
                'panel differs from original RGBA frame')
    require(set(screens).issubset(range(len(displayed))), 'missing numbered screen')
    return settings, [r['rgba_sha256'] for r in displayed]


def analyze(folder, *, expect_dci=False, diagnostic=False, chart=False, expected_sensor_hz=None):
    events = logs(folder)
    plan = one([x for x in events if 'plan' in x])
    clock = plan['tick_hz']
    require(clock == 54000000 and ('chart' in plan['plan'].split()) == chart, 'simulation inputs')
    case = json.loads((folder/'analysis.json').read_bytes())
    tree = one([x['tree'] for x in events if 'tree' in x])
    require(not any(tree[k] for k in ('fault_history', 'data_faults', 'busy')), 'virtual card error')
    require(case['image'] == one([x['sha256'] for x in events if x.get('virtual_file') == 'ffboot.bin']),
            'analysis application hash')
    meta = one([x for x in events if 'transactions' in x])
    bus = json.loads(expand(one(list(folder.glob('bus-*.json.zst')))))
    require(meta['omitted']==0 and len(bus)==meta['transactions'] and all(x['accepted'] for x in bus),
            'incomplete device trace')
    def io(addr, direction='write', val=None):
        return [x for x in bus if x['address']==addr and x['operation']==direction and
                (val is None or x['value']==val)]
    def vals(addr, direction='write'):
        return [x['value'] for x in io(addr,direction)]
    def equal(addr, val, mask=0xffffffff):
        require({v & mask for v in vals(addr)} == {val}, f'unexpected register {addr:#x}')
    geometry = (5248,3016,10496) if expect_dci else (3824,1600,7648)
    w,h,rate = (4096,2160,24) if expect_dci else (3824,1600,60)
    for addr, want in zip((0xfff390c4,0xfff390c8,0xfff390d0),geometry):
        equal(addr, want, 0xffff)
    equal(0xfffcce00,w,8191)
    equal(0xfffcce04,h,8191)
    equal(0xfffcce0c,rate)
    equal(0xfffcce78,1000)
    equal(0xfffcce14,rate)
    equal(0xfffcca80,0xc200)
    equal(0xfffcca84,0)
    starts = io(0xfffccc00,val=0x8000)
    acks = io(0xfffccc30,val=0x1000)
    ready = io(0xfff390e0,'read',1)
    frames = len(starts)
    require(len(acks)==frames>0 and len(ready)>1, 'incomplete codec')
    require(vals(0xfffccc00)==[0x800,0x400]+[0x8000]*frames+[0x2000], 'codec lifecycle')
    require(all(a['tick'] < b['tick'] for a,b in zip(starts,acks)), 'completion before encode')
    require(all(a['tick'] < b['tick'] for a,b in zip(acks,starts[1:])), 'overlapping submissions')
    observed = clock*(len(ready)-1)/(ready[-1]['tick']-ready[0]['tick'])
    target = expected_sensor_hz if expected_sensor_hz is not None else rate
    require(abs(observed-target)<0.001, f'virtual sensor cadence {observed}')
    require(case['codec']['acks']['count']==frames and case['dma']['sensor_ready_reads']['count']==len(ready),
            'trace or analysis mismatch')
    dumps = sorted(folder.glob('info-*-xpp-imaging-control.json.zst'))
    require(len(dumps)==2, 'missing controller state')
    a,b = (json.loads(expand(x))[0]['write_log'] for x in dumps)
    updates=[(x['select'],x['register'],x['write'],x['value']) for x in b if x['sequence']>a[-1]['sequence']]
    require(len(updates)==b[-1]['sequence']-a[-1]['sequence'], 'controller ring overrun')
    t0=int(dumps[0].name.split('-')[1])
    require(case['t0_ms']==t0, 'shutter reference')
    before = [x for x in events if x.get('at')=='panel' and x['ms']<=t0][-1]
    require(before['banks']==[[1,1,2,6,1]]*2 and int.from_bytes(bytes(before['ui'][4:8]),'little')==
            (0 if expect_dci else 0xf7d), 'unexpected recording selector')
    summary=dict(app=case['image'], virtual_only=True, clock_hz=clock, sensor_hz=round(observed,5),
                 geometry=list(geometry), completions=frames, sensor_ready_reads=len(ready),
                 last_ack_minus_first_start_ms=round((acks[-1]['tick']-starts[0]['tick'])*1000/clock,3),
                 median_encode_ms=round(statistics.median((b['tick']-a['tick'])*1000/clock for a,b in zip(starts,acks)),4),
                 off_ms=round(one(io(0xfff390c0,val=0))['tick']*1000/clock-t0,3),
                 transactions=len(bus), controller_events=len(updates),
                 controller_hash=digest(json.dumps(updates,separators=(',',':')).encode()),
                 controller_selects=dict(Counter(x[0] for x in updates)),
                 video_size=[w,h],requested_rate=rate,rate_control='0xc200',movie=None)
    movies=[x for x in events if 'card_path' in x]
    if diagnostic:
        require(not movies and case['guest_movie'] is None and
                '.mov' not in json.dumps(tree).lower(), 'unexpected movie after error')
        return summary
    mov = one(movies)
    require(mov['card_path']=='/DCIM/100_FUJI/DSCF0001.MOV', 'unexpected virtual path')
    low,high = vals(0xfffccd88,'read'),vals(0xfffccd8c,'read')
    require(len(low)==len(high)==frames, 'codec sample sizes')
    sizes = [(lo+(hi<<16))//8 for lo,hi in zip(low,high)]
    candidates = [f for f in folder.glob('*') if f.name.endswith(('.MOV','.MOV.zst'))]
    source = one(candidates)
    data = expand(source)
    require(mov['sha256']==digest(data)==case['guest_movie']['sha256'] and mov['bytes']==len(data),
            'guest clip readback')
    report = audit(data,sizes)
    decoded = case['guest_movie']['audit']['decoder']
    require(report['sha256'] == mov['sha256'], 'wrong audit input')
    saved = dict(case['guest_movie']['audit'])
    del saved['decoder']
    require(saved==json.loads(json.dumps(report)), 'stored MOV sample audit differs')
    tracks=report['tracks']
    video=tracks['vide']
    require(video['entry']==(w,h) and video['track']==[w,h] and video['sps']['visible']==[w,h] and
            video['sps']['coded']==[w,h] and video['fps']==str(rate), 'track/SPS')
    require(video['samples']==video['size_matches']==frames and video['sync_matches'] and
            video['stts']==[(frames,1000)] and tracks['tmcd']['continuous'], 'samples')
    require(decoded['track_fps']==rate and decoded['decoded']==frames and decoded['monotonic'] and
            decoded['decoded_sizes']==[f'{w}x{h}'] and decoded['complete'] and not decoded['reader_error']
            and decoded['max_pts_step_error_s']<1e-6, 'decoder readback')
    if chart:
        negative = expected_sensor_hz is not None and expected_sensor_hz != rate
        require(decoded['edge_errors']==0 and decoded['unique_luma']==frames and
                decoded['max_marker_width_error']<=4, 'motion chart')
        bad = frames-1 if negative else 0
        require(decoded['bad_steps']==bad and decoded['bad_slow_steps']==bad, 'cadence result')
        for name,period in [('marker_indices',60),('slow_indices',600)]:
            seq=decoded[name]
            delta={(b-a)%period for a,b in zip(seq,seq[1:])}
            require(len(seq)==frames and delta==({2,3} if negative else {1}),name)
            hardware_steps=[(x['tick']*60//clock)%period for x in ready[:frames]]
            require(seq==hardware_steps, 'motion differs from virtual sensor timing')
        require(tracks['soun']['samples']==frames*800 and tracks['soun']['silent'] and
                tracks['tmcd']['samples']==frames and tracks['tmcd']['fps']==rate, 'stream lengths')
        summary['markers_matched_to_virtual_sensor']=frames
        summary['cadence_60p_accepted']=not negative
    summary['movie']=dict(sha256=mov['sha256'],bytes=len(data),seconds=video['seconds'],
                          decoded=frames,unique_luma=decoded['unique_luma'],mbps=video['mbps'])
    return summary
