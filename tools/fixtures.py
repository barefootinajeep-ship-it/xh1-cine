#!/usr/bin/env python3
"""Remove virtual camera metadata and atom filler from known synthetic test clips only."""
from pathlib import Path
from hashlib import sha256
import argparse
import json

from movcheck import audit, boxes, require
from reject import tc

ROOT=Path(__file__).resolve().parents[1]
PICTURES={'rc6moving':'chart-3824x1600-5994p.MOV',
          'native24':'chart-3824x1600-24p.MOV',
          'rc6moderate':'REJECTED-skipped-frames-5994p.MOV'}


def sha(data):
    return sha256(data).hexdigest()


def sanitize(original,name):
    report=json.loads((ROOT/'evidence/runs'/(name+'.json')).read_text())
    known=report['movie']['sha256'] if 'movie' in report else report['sha256']
    require(sha(original)==known, 'only the fixed virtual chart inputs are accepted')
    result=bytearray(original)
    replaced=[]
    def walk(lo,hi):
        for key,(i,j) in boxes(original,lo,hi):
            if key in (b'trak',b'moov',b'mdia',b'minf',b'stbl'):
                walk(i,j)
            elif key in (b'udta',b'free'):
                require(int.from_bytes(original[i-8:i-4],'big')==j-i+8, 'unexpected atom layout')
                result[i-4:i]=b'free'
                result[i:j]=bytes(j-i)
                replaced.append(key)
    walk(0,len(original))
    require(replaced.count(b'udta')==1 and replaced.count(b'free')>=5,'input structure changed')
    result=bytes(result)
    spans=dict(boxes(original,0,len(original)))
    i,j=spans[b'mdat']
    require(result[i:j]==original[i:j], 'media payload changed')
    require(tc(original)==tc(result), 'timecode changed')
    if name=='rc6moderate':
        try:audit(result)
        except ValueError as e:require(str(e)=='timecode discontinuity','unexpected rejection')
        else:raise ValueError('negative control was accepted')
    else:
        a=audit(original)
        b=audit(result)
        del a['sha256'],b['sha256']
        require(a==b,'changed playable sample structure')
    return result,dict(run=name,fixture=PICTURES[name],original_sha256=known,
                       fixture_sha256=sha(result),size=len(result),mdat_sha256=sha(result[i:j]),
                       original_media_unchanged=True,expected_rejection=name=='rc6moderate')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('name',choices=PICTURES)
    p.add_argument('original',type=Path)
    p.add_argument('output',type=Path,help='existing local directory outside the repository')
    a=p.parse_args()
    folder=a.output.resolve(strict=True)
    if ROOT==folder or ROOT in folder.parents or Path('/Volumes') in folder.parents:
        p.error('Use a separate local scratch folder')
    data,index=sanitize(a.original.read_bytes(),a.name)
    with (folder/PICTURES[a.name]).open('xb') as stream:stream.write(data)
    print(json.dumps(index,indent=2))
