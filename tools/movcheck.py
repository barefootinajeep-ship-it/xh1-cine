"""Read-only MOV audit for short X-H1 application recordings, no container writes."""
from pathlib import Path
import collections, hashlib, json, struct, sys
from fractions import Fraction

def require(ok,why):
    if not ok:
        raise ValueError(why)

def u32(a,at):
    return struct.unpack_from('>I',a,at)[0]

def boxes(a, start, end):
    while start < end:
        require(end-start>=8, "truncated box header")
        n, name=struct.unpack_from('>I4s',a,start)
        head=8
        if n==1:
            n=struct.unpack_from('>Q',a,start+8)[0]
            head=16
        elif n==0:
            n=end-start
        require(head<=n<=end-start, "invalid size of "+str(name))
        yield name,(start+head,start+n)
        start+=n

def sps_info(nal):
    require(nal[0]&31==7,"expected SPS")
    rbsp=nal[1:].replace(b'\x00\x00\x03',b'\x00\x00')
    bits=''.join(f'{n:08b}' for n in rbsp)
    pos=0
    def get(n=1):
        nonlocal pos
        pos+=n
        require(pos<=len(bits),"truncated SPS")
        return int(bits[pos-n:pos],2)
    def ue():
        z=0
        while not get():
            z+=1
            require(z<=31,"oversize Golomb code")
        return (1<<z)-1+(get(z) if z else 0)
    profile=get(8)
    get(8)
    level=get(8)
    require(profile in (66,77,88),"only baseline/main/extended supported")
    ue()
    ue()
    poc=ue()
    if poc==0:
        ue()
    elif poc==1:
        get(); ue(); ue()
        for _ in range(ue()):
            ue()
    else:
        require(poc==2,"bad picture order count type")
    ue(); get()
    w=(ue()+1)*16
    h=(ue()+1)*16
    progressive=get()
    require(progressive==1,"interlaced AVC where progressive was expected")
    get()
    crop=[ue() for _ in range(4)] if get() else [0]*4
    vui_present=bool(get())
    timing=None
    if vui_present:
        if get() and get(8)==255:
            get(32)
        if get():
            get()
        if get():
            get(4)
            if get():
                get(24)
        if get():
            ue()
            ue()
        if get():
            ticks=get(32)
            scale=get(32)
            fixed=get()
            require(ticks and scale,"invalid SPS timing")
            timing=dict(ticks=ticks,scale=scale,fixed=fixed,rate=str(Fraction(scale,2*ticks)))
    return dict(profile=profile,level=level,coded=[w,h],progressive=bool(progressive),
                vui=vui_present,timing=timing,
                visible=[w-2*sum(crop[:2]),h-2*(2-progressive)*sum(crop[2:])])

def counted(a,span,fmt):
    start,end=span
    n=u32(a,start+4)
    require(n*struct.calcsize('>'+fmt)==end-start-8,"inconsistent sample table size")
    return list(struct.iter_unpack('>'+fmt,a[start+8:end]))

def audit(path, encoder_lengths=None, *, continued_timecode=False):
    a=path if isinstance(path, bytes) else Path(path).read_bytes()
    top=dict(boxes(a,0,len(a)))
    mdat=top[b'mdat']
    report={'sha256':hashlib.sha256(a).hexdigest(),'bytes':len(a),'tracks':{}}
    mvhd=dict(boxes(a,*top[b'moov']))[b'mvhd'][0]
    require(a[mvhd]==0,'movie header version')
    movie_scale,movie_duration=struct.unpack_from('>II',a,mvhd+12)
    require(movie_scale>0 and movie_duration>0,'empty movie header')
    report['clock']=dict(scale=movie_scale,duration=movie_duration,
                         seconds=str(Fraction(movie_duration,movie_scale)))
    extents=[]
    for name,track in boxes(a,*top[b'moov']):
        if name!=b'trak':
            continue
        children=dict(boxes(a,*track))
        mdia=dict(boxes(a,*children[b'mdia']))
        t=mdia[b'mdhd'][0]
        require(a[t]==0,"requires version 0 media header")
        scale,duration=struct.unpack_from('>II',a,t+12)
        minf=dict(boxes(a,*mdia[b'minf']))
        stbl=dict(boxes(a,*minf[b'stbl']))
        kind=a[mdia[b'hdlr'][0]+8:mdia[b'hdlr'][0]+12].decode()
        nbytes,ns=struct.unpack_from('>II',a,stbl[b'stsz'][0]+4)
        stts=counted(a,stbl[b'stts'],'II')
        require(sum(n for n,d in stts)==ns and sum(n*d for n,d in stts)==duration,"inconsistent timing")
        require(ns>0 and scale>0 and duration>0,"empty track")
        tr=dict(timescale=scale,duration=duration,seconds=duration/scale,samples=ns,stts=stts)
        require(kind not in report['tracks'],'ambiguous tracks')
        tk=children[b'tkhd'][0]
        require(a[tk]==0,'track header version')
        tr['header_duration']=u32(a,tk+20)
        tr['edits']=[]
        if b'edts' in children:
            elst=dict(boxes(a,*children[b'edts']))[b'elst']
            require(a[elst[0]]==0,'edit list version')
            tr['edits']=counted(a,elst,'IiI')
        tr['skew']=str(Fraction(duration,scale)-Fraction(movie_duration,movie_scale))
        report['tracks'][kind]=tr
        if kind in ('tmcd','soun'):
            require(nbytes>0 and stbl[b'stsz'][1]-stbl[b'stsz'][0]==12,
                    'expected fixed-size timecode or PCM samples')
            start,end=stbl[b'stsd']
            entry_type,(s,e)=next(boxes(a,start+8,end))
            chunks=counted(a,stbl[b'co64'],'Q')
            stsc=counted(a,stbl[b'stsc'],'III')
            cursor=0
            previous=mdat[0]
            silent=True
            if kind=='tmcd':
                timebase,step,rate=struct.unpack_from('>IIB',a,s+16)
                tr['flags']=u32(a,s+12)
                origin=0
                # Stock 50p and 59.94p use 25- and 30-count fields.
                # Each number covers two successive picture samples.
                per_count=2 if (scale,step,rate) in ((60000,1001,30),(50000,1000,25)) else 1
            for i,(where,) in enumerate(chunks,1):
                count=next(n for start,n,seq in reversed(stsc) if i>=start and seq==1)
                after=where+count*nbytes
                require(previous<=where<after<=mdat[1], 'bad '+kind+' chunk')
                extents.append((where,after,kind))
                previous=after
                if kind=='tmcd':
                    require(nbytes==4 and entry_type==b'tmcd', 'invalid timecode format')
                    # A subsequent clip can have a nonzero source timecode.
                    # Keep the zero-origin check for every cold start. For a
                    # continuation, report the origin and test every increment.
                    if not cursor and continued_timecode:
                        origin=u32(a,where)
                        require(0<=origin<rate*86400, 'invalid timecode origin')
                        tr.update(first_count=origin,last_count=origin+(ns-1)//per_count)
                    require(all(u32(a,where+4*j)==origin+(cursor+j)//per_count for j in range(count)),
                            'timecode discontinuity')
                else:
                    silent=silent and not any(a[where:after])
                cursor+=count
            require(cursor==ns,'invalid '+kind+' sample count')
            if kind=='tmcd':
                # X-H1 nominal 24, 25, 30, 50 or 60 also covers NTSC rates whose
                # tick duration is 1001 at a scale of 24000, 30000 or 60000.
                integral = rate*step*per_count==scale
                fractional = (step==1001 and rate in (24,30,60) and scale==rate*1000*per_count)
                require(timebase==scale and (integral or fractional) and ns*step==duration
                        and stts==[(ns,step)],
                        'timecode description differs from timestamps')
                tr.update(fps=rate,continuous=True,first=origin,last=origin+(ns-1)//per_count,
                          ticks_per_picture=step,pictures_per_count=per_count)
            else:
                require(entry_type==b'lpcm','unexpected audio codec')
                samplerate,channels,_,bits=struct.unpack_from('>dIII',a,s+32)
                require(scale==samplerate==48000 and channels*bits==8*nbytes,'PCM sample format')
                tr.update(codec='lpcm',channels=channels,bits=bits,silent=silent)
        if kind!='vide':
            continue
        header=children[b'tkhd'][1]
        tr['track']=[v/65536 for v in struct.unpack_from('>II',a,header-8)]
        start,end=stbl[b'stsd']
        avc1=dict(boxes(a,start+8,end))[b'avc1']
        tr['entry']=struct.unpack_from('>HH',a,avc1[0]+24)
        cfg=dict(boxes(a,avc1[0]+78,avc1[1]))[b'avcC']
        f=a[cfg[0]:cfg[1]]
        require(f[0]==1 and f[4]&3==3 and f[5]&31==1,"unsupported AVC sample description")
        end_sps=8+int.from_bytes(f[6:8],'big')
        require(end_sps+3<=len(f) and f[end_sps]==1,"expected one PPS")
        end_pps=end_sps+3+int.from_bytes(f[end_sps+1:end_sps+3],'big')
        require(end_pps<=len(f),"PPS exceeds AVC description")
        # The firmware copies SPS/PPS into padded avcC fields. They appear
        # only in the initial hardware output, with a 4-byte start code each.
        sps=f[8:end_sps].rstrip(b'\0')
        pps=f[end_sps+3:end_pps].rstrip(b'\0')
        require(sps and pps and sps[0]&31==7 and pps[0]&31==8, "bad parameter sets")
        tr['sps']=sps_info(sps)
        tr['parameter_sets_sha256']=hashlib.sha256(sps+pps).hexdigest()
        initial_params=len(sps)+len(pps)+8
        tr['fps']=str(Fraction(ns*scale,duration))
        require(len(stts)==1,"unexpected video cadence change")
        z0,z1=stbl[b'stsz']
        require(nbytes==0 and (z1-z0-12)==4*ns,"unrecognized sample sizes")
        sizes=struct.unpack_from('>'+str(ns)+'I',a,z0+12)
        if encoder_lengths is not None:
            require(len(encoder_lengths)==ns, "encoder and MOV picture counts differ")
            picture_lengths=list(encoder_lengths)
            picture_lengths[0]-=initial_params
            require(all(0 < enc <= mov and mov-enc < 64 and mov%64==0
                        for mov,enc in zip(sizes,picture_lengths)),
                    "MOV sample extent differs from encoder byte count rounded to 64")
            tr["size_matches"]=ns
            tr["initial_parameter_bytes"]=initial_params
            tr["alignment_bytes"]=sum(sizes)-sum(picture_lengths)
        stsc=counted(a,stbl[b'stsc'],'III')
        chunks=counted(a,stbl[b'co64'],'Q')
        idx=0
        keys=[]
        prev=0
        for i,(where,) in enumerate(chunks,1):
            require(where>=prev and where>=mdat[0],"overlapping or out-of-bounds chunks")
            chunk_start=where
            nsamples=next(n for start,n,seq in reversed(stsc) if i>=start and seq==1)
            for _ in range(nsamples):
                length=sizes[idx]
                require(where+length<=mdat[1] and length>4 and u32(a,where)==length-4,"bad AVC sample extent or prefix")
                picture=a[where+4]&31
                require(picture in (1,5),"unexpected NAL unit")
                if encoder_lengths is not None:
                    end_picture=where+picture_lengths[idx]
                    require(a[end_picture-1]!=0 and not any(a[end_picture:where+length]),
                            f"bad AVC trailing padding in sample {idx+1}")
                idx+=1
                if picture==5:
                    keys.append(idx)
                where+=length
            extents.append((chunk_start,where,kind))
            prev=where
        require(idx==ns,"unreferenced samples")
        tr['sync_samples']=[v for v, in counted(a,stbl[b'stss'],'I')]
        tr['idr_samples']=keys
        tr['sync_matches']=keys==tr['sync_samples']
        tr['mbps']=sum(sizes)*8*scale/duration/1e6
        nominal=(scale+stts[0][1]//2)//stts[0][1]
        tr['window_frames']=nominal
        tr['window_mbps']=[sum(sizes[i:i+nominal])*8*scale/(stts[0][1]*nominal)/1e6
                           for i in range(0,ns-nominal+1,nominal)]
        if tr['fps'].isdigit():
            fps=int(tr['fps'])
            if ns%fps==0:
                tr['one_second_mbps']=[sum(sizes[i:i+fps])*8/1e6 for i in range(0,ns,fps)]
        tr['chunks']=len(chunks)
    require('vide' in report['tracks'],"movie without video")
    extents.sort()
    require(all(end<=start for (_,end,_),(start,_,_) in zip(extents,extents[1:])),
            'overlapping movie tracks')
    report['non_overlapping_chunks']=len(extents)
    return report

if __name__=="__main__":
    print(json.dumps(audit(sys.argv[1]),sort_keys=True))
