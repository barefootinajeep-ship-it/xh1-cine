#!/usr/bin/env python3
"""Describe channel 0 commands on XPP's relocated SDHCI register bank."""
from collections import Counter
from pathlib import Path
import json
import sys

from bus import bus
from movcheck import require


def traffic(folder):
    rows=[json.loads(t) for t in (Path(folder)/'guest.log').read_text().splitlines() if t.startswith('{')]
    start=next(r['ms'] for r in rows if r.get('at')=='panel' and r['ms']==33720)
    plan=next(r['plan'] for r in rows if 'plan' in r)
    require(' half 200 full ' in plan,'this check expects the original test timing')
    zero=(start+200)*54000
    commands=[]
    words={}
    trace=bus(folder)
    meta=next(r for r in rows if 'omitted' in r)
    require(not meta['omitted'] and len(trace)==meta['transactions'],'truncated command window')
    for r in trace:
        if r['operation']!='write':continue
        off=r['address']-0xfff92200
        if not 0<=off<16:continue
        require(r['accepted'],'refused SD command')
        for i in range(r['size']):
            words[off+i]=(r['value']>>(8*i))&255
        if off+r['size']!=16:continue
        code=words[15]&63
        if code not in (17,18,24,25):continue
        size=(words[4]+256*words[5])&4095
        lba=sum(words[j]<<(8*(j-8)) for j in range(8,12))
        count=words[6]+256*words[7] if code in (18,25) else 1
        require(size==512 and count>0,'unexpected block geometry')
        commands.append(dict(ms=round((r['tick']-zero)/54000,4),cmd=code,blocks=count,lba=lba))
    require(commands,'trace is missing the channel 0 command port')
    reads=sum(q['blocks'] for q in commands if q['cmd'] in (17,18))
    writes=sum(q['blocks'] for q in commands if q['cmd'] in (24,25))
    return dict(zero='virtual full shutter press',block_bytes=512,reads=reads,writes=writes,
                commands=commands)


if __name__=='__main__':
    print(json.dumps(traffic(sys.argv[1]),indent=2))
