"""Offline host tests. Python, C compiler, NumPy and Pillow. No firmware."""
import ctypes as C, json, tempfile, subprocess, sys, statistics
from pathlib import Path
from functools import lru_cache
import numpy as np
from PIL import Image, ImageOps
from moving import PATCH,blur
from trees import root,models
tmp=tempfile.TemporaryDirectory()
lib=Path(tmp.name)/'cine.so'
subprocess.run(['clang','-std=c11','-Wall','-Wextra','-Werror','-O2','-DAF7',
                '-dynamiclib' if sys.platform=='darwin' else '-shared','-fPIC',
                'cine.c','seek.c','locate.c','detector.c','-o',str(lib)],cwd=root,check=True)
f=C.CDLL(str(lib))
def arr(n,*a): return (C.c_int*n)(*a)
@lru_cache(None)
def meter(err,light):
    target=blur(PATCH[0],.06*720*err/4000)
    rgba=np.full((480,720,4),68,dtype=np.uint8)
    rgba[180:308,288:432,:3]=target*light+(1.-light)*np.array([80,149,146])
    out=arr(8)
    f.locate(out,arr(2),arr(3,1,360,244),rgba.ctypes.data_as(C.c_void_p))
    assert out[3]>=650,(err,light,list(out))
    return out[2],out[5],out[6],out[7]

def trial(fn,plane,speed,case='fixed'):
    search=arr(10)
    p=goal=2000
    locks=[]; moves=[]; false=0
    for t in range(0,8000,100):
        p+=max(-speed*100,min(speed*100,goal-p))
        if p!=goal:continue
        target=1060 if case=='change' and t>=3200 else plane
        gain=.30 if case=='dip' and 3200<=t<3400 or case=='sustained' and 3200<=t<4400 else 1.
        score,sharp,wide,detail=meter(abs(target-p),gain)
        out=arr(4)
        fn(out,search,arr(8,2,score,p//4,t==0,sharp,wide,speed*100//4,detail))
        goal=4*out[0]
        assert 0<=goal<=4000
        if p!=goal:moves.append(t)
        if out[1]==5:
            if abs(p-target)<=184 and score>=3000:locks.append(t)
            elif abs(p-target)>184:false+=1
    return dict(first_ms=next(iter(locks),None),after_ms=next((t-3200 for t in locks if t>=3200),None),
                moves_after_3200=sum(t>=3200 for t in moves),bad_lock_samples=false)

def af(fn,speed):
    planes=list(range(0,4001,20))
    rows=[trial(fn,d,speed) for d in planes]
    times=[r['first_ms'] for r in rows if r['first_ms'] is not None]
    return dict(acquisitions=len(times),attempts=len(rows),median_ms=statistics.median(times) if times else None,
                invalid_lock_runs=sum(r['bad_lock_samples']>0 for r in rows),
                simple=trial(fn,3280,speed),sustained=trial(fn,3280,speed,'sustained'),dip=trial(fn,3280,speed,'dip'),change=trial(fn,3280,speed,'change'),
                by_plane_ms=dict(zip(planes,[r['first_ms'] for r in rows])))

def eyes():
    img=ImageOps.fit(Image.open(root/'portrait.png').convert('L'),(360,240))
    face,pupil=models()
    raw=arr(22000)
    count=f.detect(img.tobytes(),face,pupil,raw)
    assert count and raw[4]>=0, list(raw[:10])
    row=list(raw[:10])
    state=arr(8); history=[]; search=arr(10)
    def item(dx=0,blink=False):
        r=row[:]
        for i in (0,4,6):r[i]+=dx
        if blink:r[4:8]=[-1]*4
        return r
    def observe(t,items,expect,tap=-1):
        xy=arr(2)
        x,y=row[4+2*tap:6+2*tap] if tap>=0 else (-1,-1)
        mode=f.sticky(state,arr(60,*sum(items,[])),len(items),t,x,y,xy)
        assert (mode,list(xy))==expect,(t,mode,list(xy),expect)
        # Fixed virtual plane with a contrast drop during missing detections.
        # The eye position is tested separately from the chart sharpness.
        out=arr(4)
        f.cine_seek(out,search,arr(8,2 if mode==2 else 1,3278 if mode==2 else 0,
                    500,int(tap>=0),int(mode==2),38738 if mode==2 else 0,50,int(mode==2)))
        assert out[0]==500
        history.append([t,['lost','hold','eye'][mode],*xy])
    hold=(1,[-1,-1]); lost=(0,[-1,-1])
    def follow(dx):return (2,item(dx)[4:6])
    observe(0,[row],follow(0),0)
    observe(100,[item(70),item(4)],follow(4))
    observe(200,[item(8,True),item(60)],hold)
    observe(300,[item(50)],hold)
    observe(400,[item(40),item(16)],follow(16))
    observe(500,[item(19),item(21)],hold)
    observe(600,[item(-35),item(24)],follow(24))
    observe(700,[],hold)
    observe(1200,[item(24)],lost)
    observe(1300,[row],(2,row[6:8]),1)
    return dict(detector_row=row,sequence_ms_state_x_y=history)

def crops():
    result={}
    for w in (3840,4096):
        h=2160
        src=np.random.default_rng(w).integers(0,256,(3240,w),dtype='uint8')
        dst=np.zeros((2400,3824),dtype='uint8')
        r=arr(4)
        assert f.scope(w,h,r)
        x,y,a,b=r
        assert a*100==b*239 and x*2+a==w and y*2+b==h and x%2==y%2==0
        args=[src.ctypes.data_as(C.c_void_p),src.size,w,h,dst.ctypes.data_as(C.c_void_p)]
        assert not f.crop_nv12(*args,dst.size-1)
        assert f.crop_nv12(*args,dst.size)
        assert np.array_equal(dst[:b],src[y:y+b,x:x+a])
        assert np.array_equal(dst[b:],src[h+y//2:h+y//2+b//2,x:x+a])
        result[w]=list(r)
    assert not f.scope(1920,1080,arr(4))
    return result
if __name__=='__main__':
    if not __debug__: raise RuntimeError('Tests need assertions')
    report=dict(crop_xywh=crops(),eyes=eyes())
    for speed in (2,3,4,5,6):
        report[speed]={name:af(fn,speed) for name,fn in [('v7',f.seek),('candidate',f.cine_seek)]}
        candidate=report[speed]['candidate']
        assert candidate['acquisitions']==201 and not candidate['invalid_lock_runs']
        assert candidate['dip']['moves_after_3200']==candidate['sustained']['moves_after_3200']==0
        assert candidate['change']['after_ms'] is not None
    print(json.dumps(report,indent=2))
