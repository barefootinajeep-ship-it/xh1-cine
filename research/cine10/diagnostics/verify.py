"""Read-only verification of a continuous X-H1 scope movie and bus capture.

The final MOV is read directly. Nothing is remuxed or repaired. Each
application-selected buffer is compared to the corresponding DMA transfer.
"""
import json
import gzip
import sys
from pathlib import Path
from statistics import median
from movcheck import audit, require
from itertools import groupby
from hashlib import sha256

HZ = 54_000_000
W, H, FPS = 3824, 1600, 60
SIZE = (H - 1) << 16 | (W - 1)

def verify(folder):
    log = [json.loads(line) for line in (folder/'stock.log').read_text().splitlines()
           if line.startswith('{')]
    summary = next(x for x in log if 'firmware' in x)
    require(summary['tick_hz'] == HZ, 'wrong board clock')
    require(next(x['omitted'] for x in log if 'omitted' in x) == 0, 'trace was truncated')
    tree = next(x['tree'] for x in log if 'tree' in x)
    require(tree['present'] and not tree['busy'] and not tree['data_faults'] and
            not tree['fault_history'], 'card fault or busy')
    def leaves(nodes):
        for e in nodes:
            if e['kind']=='file':
                yield e
            yield from leaves(e['children'])
    files = [e for e in leaves(tree['entries']) if e['path'].lower().endswith('.mov')]
    require(len(files)==1, 'expected one application movie')
    mov = next(folder.glob('*.MOV'))
    require(mov.stat().st_size==files[0]['bytes'], 'file size changed since card read')
    if 'cold_boot' in summary:
        require(summary['cold_boot'] is True, 'unexpected launcher')
        card = next(x for x in log if 'card_sha256' in x)
        require(card['card_path']==files[0]['path'] and card['bytes']==mov.stat().st_size,
                'wrong virtual SD path or byte count')
        require(sha256(mov.read_bytes()).hexdigest()==card['card_sha256'],
                'MOV differs from firmware data on the virtual card')
    trace=folder/'bus.json'
    if trace.exists():
        bus=json.loads(trace.read_bytes())
    else:
        with gzip.open(folder/'bus.json.gz','rt') as f:
            bus=json.load(f)
    require(all(t['accepted'] for t in bus), 'rejected access in movie trace')
    def transactions(addr, op='write'):
        return [t for t in bus if t['address']==addr and t['operation']==op]
    def out(addr):
        return [x['value'] for x in transactions(addr)]
    def inp(addr):
        return [x['value'] for x in transactions(addr, 'read')]
    def fixed(addr, value):
        require(set(out(addr))=={value}, f'wrong setting at {addr:#010x}')
    def times(addr, op='write', value=None):
        return [x["tick"] for x in transactions(addr,op) if value is None or x["value"]==value]
    # Acknowledging each of these events is necessary to prevent the
    # original reconfiguration stall. Check completion and read/clear order.
    scaler_start=times(0xfffd4004, value=1)
    scaler_status=times(0xfffd4090, 'read', 1)
    scaler_ack=times(0xfffd4094, value=1)
    if 'cold_boot' in summary:
        require(scaler_start and len(scaler_start)==len(scaler_status)==len(scaler_ack),
                'incomplete reconfiguration jobs')
    for start, status, ack in zip(scaler_start,scaler_status,scaler_ack):
        require(start+162000<=status<=ack, 'early preview completion')
    if summary['stock']:
        report=audit(mov)
        video=report['tracks']['vide']
        require(video['fps']=='24' and video['entry']==(4096,2160) and
                video['sps']['visible']==[4096,2160], 'stock control geometry')
        require(video['samples']==24*summary['commanded_seconds'], 'stock frame count')
        require(not any('mode_data' in x for x in log), 'stock run contains profile')
        require(video['sync_matches'], 'stock keyframe mismatch')
        if (folder/'decoded.json').exists():
            decoded=json.loads((folder/'decoded.json').read_text())
            require(decoded["complete"] and decoded['monotonic'] and
                    decoded["decoded"]==video["samples"] and
                    decoded["decoded_sizes"]==["4096x2160"] and decoded["track_fps"]==24,
                    'stock decode failed')
        report.update(firmware=summary, card=files[0]['path'], preview_jobs=len(scaler_start))
        return report
    for addr,value in {
        0xfffcce00:W, 0xfffcce04:H, 0xfffcce0c:FPS, 0xfffcce10:30, 0xfffcce14:FPS,
        0xfffcce34:52, 0xfffcce78:1000, 0xfffcce80:120000 & 65535,
        0xfffcce84:120000 >> 16, 0xfffcca80:0xc200, 0xfffcca84:0,
        0xfffc3014:SIZE, 0xfffc3018:4096, 0xfffc301c:4096, 0xfffc30cc:W,
    }.items():
        fixed(addr,value)
    raw = out(0xfff390c4)[0] & 65535
    lines = out(0xfff390c8)[0] & 65535
    pitch = out(0xfff390d0)[0]
    fixed(0xfff390d0, 2*raw)
    fixed(0xfff9800c, raw)
    if summary["variant"]=='tight60':
        require((raw, lines, pitch)==(W,H,2*W), 'unexpected raw sensor window')
        fixed(0xfffc3008, SIZE)
        require(set(out(0xfff98014))=={2,SIZE}, 'unexpected mosaic extent')
        off1=off2=0
    elif summary["variant"]=='scope60':
        require((raw, lines)==(3968,1666), 'unknown guard window')
        off1,off2=16*pitch,37*10496+72
    else:
        raise ValueError("unverified mode")
    sensor = [a for a, group in groupby(out(0xfff390cc))]
    sensor_done = [x['tick'] for x in transactions(0xfff390e0,'read') if x['value']==1]
    develop_source = out(0xfff98008)
    dev = out(0xfff98028)
    scale_source = out(0xfffc30c0)
    scale = out(0xfffc30c8)
    inputs = out(0xfffcc400)
    low,high = inp(0xfffccd88),inp(0xfffccd8c)
    n = len(inputs)
    require(len(low)==len(high)==n and n>0, 'missing AVC byte counts')
    lengths = [(lo+(hi<<16))//8 for lo,hi in zip(low,high)]
    require(out(0xfffccc00)==[0x800,0x400]+[0x8000]*n+[0x2000], 'start or drain missing')
    require(out(0xfffccc30).count(1<<12)==n, 'encoder acknowledgement count')
    require(len(sensor)>=len(sensor_done)>=len(develop_source)>=n, 'sensor underrun')
    require(len(dev)>=len(scale_source)>=n and len(scale)>=n, 'pipeline underrun')
    require(develop_source[:n]==[a+off1 for a in sensor[:n]], 'raw input mismatch')
    require(scale_source[:n]==[a+off2 for a in dev[:n]], 'developer output mismatch')
    require(inputs==scale[:n], 'encoder input mismatch')
    events=[sensor_done, times(0xfff98008), times(0xfffc30c0), times(0xfffcc400),
            times(0xfffccc00,value=0x8000), times(0xfffccc30,value=0x1000),
            times(0xfffccd88,'read')]
    require(all(len(stage)>=n for stage in events), 'missing DMA event')
    require(all(list(stamps)==sorted(stamps) for stamps in zip(*events)),
            'movie pipeline timestamps out of order')
    latency=[(ack-start)*1000/HZ for start,ack in zip(events[4],events[5])]
    if 'commanded_seconds' in summary:
        require(n==summary['commanded_seconds']*FPS, 'truncated or extra video frames')
    require(max(x['frames'] for x in log if 'frames' in x)==n, 'encoder state disagrees')
    require(max(x['output_bytes'] for x in log if 'frames' in x)==sum(lengths), 'byte sum mismatch')
    intervals=[b-a for a,b in zip(sensor_done,sensor_done[1:n])]
    require(max(abs(dt-HZ//FPS) for dt in intervals)<HZ/1000, 'unexpected sensor IRQ interval')
    report = audit(mov, lengths)
    video=report["tracks"]["vide"]
    require(video["fps"]=="60" and video["sync_matches"] and video['samples']==n, "time or keyframes")
    require(video['sync_samples']==list(range(1,n+1,FPS)), 'expected one-second keyframes')
    require(video["entry"]==(W,H) and video["track"]==[W,H], 'MOV dimensions')
    require(video["sps"]["visible"]==[W,H] and video["sps"]["coded"]==[W,H] and
            video["sps"]["level"]==52, 'SPS')
    for kind in ('tmcd', 'soun'):
        track=report['tracks'][kind]
        require(track["duration"]*FPS==n*track["timescale"], 'duration of '+kind)
    require(report['tracks']['tmcd']['samples']==n, 'timecode sample count')
    if (folder/'decoded.json').exists():
        decoded=json.loads((folder/'decoded.json').read_text())
        require(decoded["complete"] and decoded["decoded"]==n and decoded["monotonic"]
                and decoded["decoded_sizes"]==["3824x1600"] and decoded["track_fps"]==FPS
                and decoded["max_pts_step_error_s"]<1e-6, "decoded timing or frame count")
        # Use board timestamps independent of the MOV's sample timeline.
        # The sensor status read follows the model's exposure completion
        # inside the same 1/60 s period. Check the pixels against that time.
        require(decoded["unique_luma"]==n and not decoded["edge_errors"] and
                not decoded["bad_steps"] and not decoded["bad_slow_steps"],
                'decoded scene mismatch')
        for key,period in [('marker_indices',60),('slow_indices',600)]:
            expected=[(tick//(HZ//FPS))%period for tick in sensor_done[:n]]
            require(decoded[key]==expected, 'visible marker and sensor time differ')
        report["decoded_frames_matching_sensor_time"]=n
    report.update(firmware=summary, card=files[0]['path'], nominal_mbps=50,
                  sensor=[raw,lines], raw_pitch_bytes=pitch,
                  sensor_mpix_s=raw*lines*FPS/1e6, raw_dma_MB_s=pitch*lines*FPS/1e6,
                  sensor_completion_intervals_ticks=[min(intervals),median(intervals),max(intervals)],
                  encoder_start_to_ack_ms=[min(latency),median(latency),max(latency)],
                  preview_jobs=len(scaler_start),
                  pairs_verified=n, avc_payload_bytes=sum(lengths),
                  sensor_completions=len(sensor_done), developed=len(dev), scaled=len(scale),
                  encoded=n, accepted_bus_operations=len(bus))
    return report

if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True,indent=2))
