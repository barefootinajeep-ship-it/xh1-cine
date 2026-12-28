#!/usr/bin/env python3
"""Verify published measurements without loading an X-H1 image or accessing any hardware."""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

from budget import report
from lcd import unpack_panel
from movcheck import audit, require

ROOT=Path(__file__).resolve().parents[1]
EVIDENCE=ROOT/'evidence'
EXPECTED={
    'rc6moving':180, 'plain6moving':180, 'rc6long':480, 'chart24':120,
    'native24':96, 'r7stress':120, 'sdtrace6':300, 'sdhost6':300, 'dciback':48, 'dciref':48, 'alignedref':48
}

def load(p):
    return json.loads(p.read_bytes())


def validate_run(r, case, frames=None):
    name=r['run']
    require(r['virtual_only'] and not r['boot_rom'], 'scope of test')
    require(case['period']==r['requested_sensor_period']==0, 'sensor clock override')
    require(case['cost']==r['requested_encoder_ticks'], 'service time input')
    require((case['tool']=='cine14plain') == (r['application_input']=='direct'), 'card control')
    require(r['board_hz']==54_000_000, 'board clock')
    raw,dma,enc=r['raw'],r['dma'],r['avc']
    require(raw['copy']==raw['counters'], 'scan counters disagree')
    v,h=raw['counters']
    rate=Fraction(72000000,v*h)
    require(str(rate)==raw['rate'] and (v*h*3+3)//4==raw['period'], 'counter rate')
    require(max(q['lost'] for q in r['observations'])==r['lost_max'], 'loss counter')
    if 'movie' not in r:
        require(frames is None, 'missing expected recording')
        return
    mov=r['movie']
    video,audio,tc=[mov['tracks'][k] for k in ('vide','soun','tmcd')]
    n=video['samples']
    if frames is not None:
        require(n==frames,'picture count')
    size=[enc['width'],enc['height']]
    require(enc['starts']['count']==enc['acks']['count']==video['size_matches']==n, 'encoder count')
    require(video['entry']==video['track']==video['sps']['visible']==video['sps']['coded']==size,
            'raster mismatch')
    require(enc['level']==video['sps']['level'] and video['sync_matches'], 'AVC parameter mismatch')
    duration=Fraction(n, rate)
    require(Fraction(video['fps'])==rate and Fraction(mov['clock']['seconds'])==duration,'cadence')
    require(tc['continuous'] and tc['samples']==n and tc['last']==n-1, 'timecode')
    require(audio['timescale']==48000 and audio['samples']==duration*48000 and audio['silent'],
            'unexpected virtual audio duration or content')
    require(all(Fraction(d['duration'],d['timescale'])==duration for d in (video,audio,tc)), 'track skew')
    require(r['lost_max']==0 and not r['sd']['busy'] and not r['sd']['data_faults']
            and not r['sd']['fault_history'], 'unexpected loss or media fault')
    if 'chart' in case['plan'].split():
        d=r['decoder']
        require(d['status']==0 and d['complete'] and d['monotonic'], 'incomplete decoder result')
        require(d['unique_luma']==d['decoded']==n and d['edge_errors']==0, 'repeated or cropped chart')
        require([d['track_width'],d['track_height']]==size,'decoder dimensions')
        require(d['bad_steps']==d['bad_slow_steps']==0 and
                d['pts_mismatches_24' if rate==24 else 'pts_mismatches_60000_1001']==0, 'timestamps')
        # Chart moves at 60/1 Hz. A 24/1 frame samples it two or three marks later.
        indices=[((dma['first_edge']+i*raw['period']+dma['scan_ticks'])//900000)%600 for i in range(n)]
        require(indices==d['slow_indices'] and [x%60 for x in indices]==d['marker_indices'],
                'decoded motion did not follow the independent chart')
    require(name and mov['bytes']>0 and len(mov['sha256'])==64, 'movie identity')


def verify():
    b=load(EVIDENCE/'budget.json')
    require(report()==b['output'], 'output budget differs')
    levels=b['application']['profile_counts']
    require(sum(levels.values())==117 and max(map(int,levels))==51, 'profile inventory')
    idx=load(ROOT/'emulator/sources.json')
    for n,digest in idx['added'].items():
        require(sha256((ROOT/'emulator/new'/n).read_bytes()).hexdigest()==digest, 'new source '+n)
    frames=load(EVIDENCE/'screens/index.json')
    for name,entry in frames.items():
        png=(EVIDENCE/'screens'/name).read_bytes()
        require(sha256(png).hexdigest()==entry['sha256'] and
                sha256(unpack_panel(png)).hexdigest()==entry['rgba_sha256'], 'LCD '+name)
    menu=load(EVIDENCE/'menu.json')
    require(len(menu)==24 and menu[4]['preview']==1 and menu[5]['preview']==0 and
            menu[14]['selected']==0xf7d and menu[22]['selected']==0 and
            menu[1]['banks']==menu[5]['banks']==menu[23]['banks'],'menu rollback')
    runs={p.stem:load(p) for p in (EVIDENCE/'runs').glob('*.json')}
    require(EXPECTED.keys()<=runs.keys(),'missing run')
    for n,r in sorted(runs.items()):
        if r.get('accepted') is False:
            require(r['virtual_only'] and r.get('issue'), 'undocumented rejected sample')
            continue
        scenario=ROOT/'emulator/scenarios'/(n+'.json')
        require(sha256(scenario.read_bytes()).hexdigest()==r['scenario_sha256'], 'scenario '+n)
        require(n==r['run'],'renamed data')
        validate_run(r,load(scenario),EXPECTED.get(n))
    a,b=runs['rc6load'],runs['plain6load']
    require(all(a[k]==b[k] for k in ('app','raw','dma','avc','sd')), 'loaded pair mismatch')
    require(a['lost_max']==31 and a['dma']['ready']['count']==87 and
            a['avc']['acks']['count']==54 and 'movie' not in a and 'movie' not in b,'overload')
    require(runs['rc6moving']['movie']['sha256']==runs['plain6moving']['movie']['sha256'],
            'MOV differs with blank virtual card')
    require(runs['dciback']['movie']['sha256']==runs['alignedref']['movie']['sha256'] and
            runs['dciback']['dma']['first_edge']==runs['alignedref']['dma']['first_edge'],
            'misaligned or changed stock DCI clip')
    traced=runs['sdhostload']
    ready=traced['dma']['ready']['first']
    require(traced['avc']['acks']['last']-ready==77_320_330 and
            traced['dma']['disarmed'][0]-ready==77_905_957 and
            traced['lost_max']==31 and 'movie' not in traced,'overload timing')
    require(runs['sdhost6']['movie']['sha256']==runs['sdtrace6']['movie']['sha256'],
            'SD instrumentation changed the movie')
    stress=runs['r7stress']
    require(stress['app']==runs['native24']['app'] and
            stress['movie']['sha256']==runs['chart24']['movie']['sha256'] and
            stress['requested_encoder_ticks']==traced['requested_encoder_ticks']==1_327_500 and
            stress['raw']['rate']=='24' and stress['avc']['rate_word']==traced['avc']['rate_word'] and
            [stress['avc'][k] for k in ('width','height')]==[3824,1600],
            '24p stress comparison')
    r=runs['rc6moderate']
    require(r['accepted'] is False and r['status']!=0 and r['tc_matches_motion']
            and len(r['gaps'])==len(r['marker_skips'])==12,'missing discontinuities')
    require([s['gaps'] for s in runs['smallrate']['takes']]==[5,6],'two-take negative test')
    for fixture in load(EVIDENCE/'fixtures.json'):
        src=runs[fixture['run']]
        require(fixture['original_sha256']==src.get('movie',src)['sha256'], 'fixture source')
    print('Verified',len(runs),'virtual reports,',len(frames),'LCD captures, menu rollback and output budgets.')
    return runs


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--movie',type=Path,help='Optional unmodified simulator MOV')
    args=parser.parse_args()
    runs=verify()
    if args.movie:
        digest=sha256(args.movie.read_bytes()).hexdigest()
        fixtures=load(EVIDENCE/'fixtures.json')
        fixture=next((r for r in fixtures if r['fixture_sha256']==digest),None)
        if fixture and fixture['expected_rejection']:
            # The strict validator must reject the published overload sample.
            try:
                audit(args.movie)
            except ValueError as e:
                require(str(e)=='timecode discontinuity','unexpected negative control failure')
                print('Confirmed expected rejection of',fixture['fixture'],str(e))
                raise SystemExit(0)
            raise ValueError('invalid fixture passed the strict validator')
        clip=audit(args.movie)
        matches=[n for n,r in runs.items() if r.get('movie',{}).get('sha256')==clip['sha256']]
        if fixture:
            report=runs[fixture['run']]['movie']
            require(fixture['original_sha256']==report['sha256'] and
                    report['tracks']['vide']['samples']==clip['tracks']['vide']['samples'],
                    'fixture reference')
            matches.append(fixture['run']+' (metadata removed)')
        require(bool(matches),'movie is not a published test file')
        print('Matched',', '.join(matches),clip['sha256'])
