"""Describe a rejected MOV without bypassing its timecode failure or changing its bytes."""
from pathlib import Path
import json,sys,struct,hashlib,subprocess,tempfile
from movcheck import audit,require,u32,boxes,counted
from readings import raw,snapshots
def tc(a):
    def sub(span):return dict(boxes(a,*span))
    m=sub((0,len(a)))[b'moov']
    for k,s in boxes(a,*m):
        if k!=b'trak':continue
        t=sub(sub(s)[b'mdia'])
        if a[t[b'hdlr'][0]+8:t[b'hdlr'][0]+12]!=b'tmcd':continue
        table=sub(sub(t[b'minf'])[b'stbl'])
        stride,items=struct.unpack_from('>II',a,table[b'stsz'][0]+4)
        require(stride==4,'stride')
        sc=counted(a,table[b'stsc'],'III')
        result=[]
        for idx,(pos,) in enumerate(counted(a,table[b'co64'],'Q'),1):
            count=next(n for start,n,seq in reversed(sc) if idx>=start and seq==1)
            result.extend(u32(a,pos+4*j) for j in range(count))
        require(len(result)==items,'count')
        return result
    raise ValueError('no timecode')
def describe(n):
    root=Path(n)
    clip,=root.glob('movie-*.MOV.zst')
    data=raw(clip)
    record=next(json.loads(t) for t in (root/'guest.log').read_text().splitlines() if t.startswith('{') and 'card_path'in t)
    require(hashlib.sha256(data).hexdigest()==record['sha256'],'incorrect clip')
    try:audit(data)
    except ValueError as e:
        issue=str(e)
    else:raise ValueError('not rejected')
    time=tc(data)
    io=json.loads(raw(next(root.glob('bus-*.json.zst'))))
    def ticks(addr,val,op='write'):return [x['tick'] for x in io if x['address']==addr and x['value']==val and x['operation']==op]
    ready=ticks(0xfff390e0,1,'read')
    starts=ticks(0xfffccc00,0x8000)
    acks=ticks(0xfffccc30,0x1000)
    check=[dict(ms=t,limit=u32le(x,0x114),lost=u32le(x,0x1c8))for t,x in snapshots(n,'1efe9e0')]
    out=dict(virtual_only=True,accepted=False,issue=issue,ready=len(ready),starts=len(starts),acks=len(acks),tc=time,
             gaps=[(x,y)for x,y in zip(time,time[1:])if y!=x+1],checkpoints=check,sha256=record['sha256'])
    if len(sys.argv)>2:
        with tempfile.TemporaryDirectory(dir=root)as folder:
            movie=Path(folder)/'rejected.MOV'
            predicted=Path(folder)/'expected.json'
            movie.write_bytes(data)
            predicted.write_text(json.dumps([(t//900000)%600 for t in ready[:len(time)]]))
            p=subprocess.run([str(Path(sys.argv[2]).resolve()),str(movie),'--chart',str(predicted)],capture_output=True)
            decoded=json.loads(p.stdout)
            a=decoded['slow_indices']
            out.update(decoder=decoded,status=p.returncode,marker_skips=[(i,b,c)for i,(b,c) in enumerate(zip(a,a[1:])) if (c-b)%600!=1],tc_matches_motion=all((z-a[0])%600==t for z,t in zip(a,time)) and len(a)==len(time))
    (root/'rejected.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
    print({k:v for k,v in out.items() if k not in ('tc','decoder','checkpoints')})
def u32le(x,p):return struct.unpack_from('<I',x,p)[0]
if __name__=='__main__':describe(sys.argv[1])
