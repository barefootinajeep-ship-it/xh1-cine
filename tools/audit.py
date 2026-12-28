"""Trace an offline virtual X-H1 recording from scan counters through the guest FAT file."""
import argparse
from bisect import bisect_right
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import statistics
import subprocess
import tempfile

from movcheck import audit as movie_audit, require


def unpack(path):
    if path.suffix == '.zst':
        return subprocess.check_output(['zstd', '-qdc', str(path)])
    return path.read_bytes()


def items(folder, mask):
    return sorted(folder.glob(mask), key=lambda p: int(p.name.split('-')[1].split('.')[0]))


def parse(folder):
    return [json.loads(line) for line in (folder / 'guest.log').read_text().splitlines()
            if line.startswith('{')]


def span(ticks):
    output = {'count': len(ticks)}
    if ticks:
        output.update(first=ticks[0], last=ticks[-1])
    if len(ticks) > 1:
        steps = [b-a for a,b in zip(ticks, ticks[1:])]
        output.update(min=min(steps), median=statistics.median(steps), max=max(steps),
                      mean_hz=54_000_000*len(steps)/(ticks[-1]-ticks[0]))
    return output


def analyze(folder, decoder=None, repeat=False, save=False):
    log = parse(folder)
    plan = next(r for r in log if 'plan' in r)
    card = any(r.get('virtual_file')=='ffboot.bin' for r in log)
    key='virtual_file' if card else 'application_input'
    guest,=[r['sha256'] for r in log if r.get(key)=='ffboot.bin']
    if not card:
        require(any(r.get('no_startup_pair') is True for r in log)
                and next(r['initial_media']['entries'] for r in log if 'initial_media'in r)==[]
                and log[-1]['inputs_read_only'],'expected a completed blank-card control')
    boards = items(folder, 'info-*-xpp-imaging-control.json.zst')
    sensor_states = [(int(f.name.split('-')[1]), json.loads(unpack(f))[0]) for f in boards]
    base = min(t for t,g in sensor_states)
    hz = plan['tick_hz']
    require(hz == 54_000_000, 'unexpected board')
    traces = items(folder, 'bus-*.json.zst')
    require(len(traces) == 1, 'need one recording trace')
    io = json.loads(unpack(traces[0]))
    trace = next(r for r in log if 'transactions' in r)
    require(not trace['omitted'] and len(io) == trace['transactions'], 'truncated bus')
    require(all(q['accepted'] for q in io), 'refused transaction')

    def rows(a, mode='write', value=None):
        return [z for z in io if z['address'] == a and z['operation'] == mode and
                (value is None or z['value'] == value)]
    def ticks(a, value=None, mode='write'):
        return [z['tick'] for z in rows(a, mode, value)]
    def initial(a, before, default=0):
        last = [z['value'] for z in rows(a) if z['tick'] <= before]
        return last[-1] if last else default

    ons = ticks(0xfff390c0,1)
    offs = ticks(0xfff390c0,0)
    ready = ticks(0xfff390e0,1,'read')
    starts = ticks(0xfffccc00,0x8000)
    done = ticks(0xfffccc30,0x1000)
    drains = ticks(0xfffccc00,0x2000)
    issue = starts[0] if starts else io[-1]['tick']
    active = ons[0] if ons else issue
    pre = lambda off: initial(0xfff39000 + off, active)
    chip = {}
    for t,g in sensor_states:
        for z in g['write_log']:
            if z['tick'] <= active and z['write'] and z['select'] == 4:
                chip[z['register']] = z['value']
    v,h = pre(0x1d0)&0x3fff, pre(0x1d4)&0x3fff
    vertical = pre(0x1dc)&0x3fff
    horizontal = pre(0x1e0)&0x3fff
    period = (v*h*3+3)//4
    source = {'counters':[v,h], 'copy':[vertical,horizontal], 'enabled':pre(0x1c4),
              'scan_mask':pre(0x1d8), 'period':period, 'rate':str(Fraction(72_000_000,v*h)) if v*h else None,
              'sampling':chip.get(0),'origin':chip.get(10,0)+256*chip.get(11,0),
              'active':chip.get(12,0)+256*chip.get(13,0),
              'exposure':chip.get(7,0)+256*chip.get(8,0)}
    dma = {'width':pre(0xc4)&0xffff, 'height':pre(0xc8)&0xffff,
           'left':pre(0xc4)>>16, 'top':pre(0xc8)>>16, 'stride':pre(0xd0),
           'armed':ons,'disarmed':offs,'ready':span(ready)}
    expected = []
    if ready and period:
        scan = ((dma['top']+dma['height'])*h*3+3)//4
        edge = (ready[0]-scan+period//2)//period*period
        errors = [q-(edge+n*period+scan) for n,q in enumerate(ready)]
        dma.update(first_edge=edge, scan_ticks=scan, irq_offset_ticks=[min(errors),max(errors)])
        expected = [((edge+n*period+scan)//900000)%600 for n in range(len(starts))]
    avc = lambda off: initial(0xfffcc000 + off, issue)
    enc = {'width':avc(0xe00)&0x1fff, 'height':avc(0xe04)&0x1fff, 'rate':avc(0xe0c),
           'step':avc(0xe78), 'scale_2x':avc(0xe80)+(avc(0xe84)<<16),
           'gop':avc(0xe14), 'level':avc(0xe34)&255,'rate_word':hex(avc(0xa80)+(avc(0xa84)<<16)),
           'starts':span(starts),'acks':span(done),'drained':drains,
           'peak_outstanding':max((i-bisect_right(done,t) for i,t in enumerate(ready,1)),default=0)}
    if done:
        costs = [b-a for a,b in zip(starts,done)]
        enc['service_ticks']=[min(costs),statistics.median(costs),max(costs)]
    points = [dict(ms=q['ms']-base,frames=q['frames'],stage=q['stage'],sd=q['sd'],
                   outstanding=bisect_right(ready,q['ms']*54000)-bisect_right(done,q['ms']*54000))
              for q in log if q.get('stage') and q['ms']>=base]
    out = dict(virtual_only=True, app=guest, board_hz=hz, inputs=plan, raw=source,
               dma=dma, avc=enc, probes=points, originals_intact=log[-1].get('originals_intact',False))
    out['application_source']='virtual FAT' if card else 'local RAM, empty recording medium'
    if not card:
        del out['originals_intact']
        out['blank_card_verified']=True
    if tree := next((q['tree'] for q in log if 'tree' in q),None):
        out['sd']={k:tree[k] for k in ('busy','data_faults','fault_history')}
    for f in items(folder, 'info-*-xpp-sd.json.zst')[-1:]:
        out['sd_timing']=json.loads(unpack(f))[0]['host'].get('latency')
    movies = list(folder.glob('movie-*.MOV.zst')) + list(folder.glob('DSCF*.MOV'))
    require(len(movies)<=1, 'single-movie audit')
    if movies:
        clip = unpack(movies[0])
        media = next(q for q in log if 'card_path' in q)
        require(len(clip)==media['bytes'] and sha256(clip).hexdigest()==media['sha256'], 'card digest')
        lo,hi = rows(0xfffccd88,'read'), rows(0xfffccd8c,'read')
        require(len(lo)==len(hi)==len(starts)==len(done)>0, 'partial encoder accounting')
        bits = [x['value']+(y['value']<<16) for x,y in zip(lo,hi)]
        require(all(n%8==0 for n in bits), 'non-byte payload')
        out['movie']=movie_audit(clip,[n//8 for n in bits],continued_timecode=repeat)
        out['card_path']=media['card_path']
        if decoder:
            with tempfile.TemporaryDirectory(dir=folder) as d:
                p=Path(d)/'guest.MOV'
                p.write_bytes(clip)
                args=[str(Path(decoder).resolve()),str(p)]
                if 'chart' in plan['plan'].split():
                    f=Path(d)/'predicted.json'
                    f.write_text(json.dumps(expected))
                    args+=['--chart',str(f)]
                result=subprocess.run(args,capture_output=True)
                if result.stdout:
                    out['decoder']=json.loads(result.stdout)
                    out['decoder']['status']=result.returncode
                else:
                    raise RuntimeError(result.stderr[:240])
    if save:
        (folder/'analysis.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
    return out


if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('folder',nargs='+',type=Path)
    arg.add_argument('--decode',type=Path)
    arg.add_argument('--continued',action='store_true')
    for folder in arg.parse_args().folder:
        a=arg.parse_args()
        result=analyze(folder, a.decode,a.continued,True)
        m=result.get('movie',{}).get('tracks',{}).get('vide',{})
        print(folder,result['raw'],result['dma']['ready'],result['avc']['acks'],m.get('fps'),
              m.get('mbps'),result.get('decoder',{}).get('status'))
