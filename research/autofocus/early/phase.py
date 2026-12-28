"""Synthetic split pupil measurements in a controlled, fixed texture scene."""
from bench import arr, f, meter, np, json, statistics
rng=np.random.default_rng(215)
world=rng.integers(15,241,320,dtype=np.int16)
def pair(delta):
    # Generator alone sees true defocus. Model scale is 64 encoder ticks/pixel.
    k=round(delta/64)
    assert -64<=k<=64
    def expose(start):
        return (world[start:start+192]+rng.integers(-4,5,192,dtype=np.int16)).astype('uint8').tobytes()
    return expose(64),expose(64-k)
flat=(bytes([120])*192,)*2
stripes=(bytes([30,220])*96,)*2
def step(h,p,ab,reset=False,action=2,age=0,matched=1,speed=2,metrics=(0,0,0,0)):
    score,sharp,wide,detail=metrics
    out=arr(4)
    f.hybrid(out,h,arr(10,action,score,p//4,int(reset),sharp,wide,speed*25,detail,age,matched),*ab)
    assert 0<=out[0]<=1000
    return list(out)
def stationary():
    h=arr(13)
    assert step(h,2000,pair(0),True)[1]==3
    assert step(h,2000,pair(0))[1]==4
    log=[]
    for label,ab,options in [
        ('flat',flat,{}),('repeated',stripes,{}),('stale',pair(640),dict(age=150)),
        ('wrong subject',pair(640),dict(matched=0)),('blink',pair(-640),dict(action=1)),
        ('one outlier',pair(640),{}),('near zero',pair(-64),{}),('reversal',pair(-512),{}),
        ('opposite',pair(512),{}),('real step',pair(512),{})]:
        res=step(h,2000,ab,**options)
        assert res[0]==(628 if label=='real step' else 500),(label,res)
        log.append([label,*res])
    assert step(h,2000,pair(640),action=3)==[500,0,0,0]
    assert step(h,2000,flat,reset=True,metrics=meter(1200,1))[1]==1
    return log
def first(plane,speed):
    h=arr(13); p=goal=2000
    for t in range(0,8000,100):
        p+=max(-100*speed,min(100*speed,goal-p))
        if p!=goal:continue
        err=plane-p
        goal,mode,d,valid=step(h,p,pair(err),t==0,speed=speed,metrics=meter(abs(err),1))
        goal*=4
        assert valid and d==round(err/64)
        if mode==4:
            assert abs(err)<=184 and meter(abs(err),1)[0]>=3000
            return t
    raise AssertionError((plane,speed))
def walk(speed):
    # Approaching subject, brief occlusion, stationary pause, then retreat.
    h=arr(13);p=goal=2000;rows=[]
    for tick in range(70):
        p+=max(-speed*100,min(speed*100,goal-p))
        plane=3024-64*min(30,max(0,tick-10))+64*min(18,max(0,tick-46))
        blocked=24<=tick<27
        ab=pair((3500 if blocked else plane)-p)
        rx=step(h,p,ab,tick==0,action=1 if blocked else 2,
              speed=speed,metrics=meter(abs(plane-p),1)) if p==goal or blocked else None
        if rx: goal=4*rx[0]
        if blocked: assert goal==p
        rows.append([tick*100,plane,p,goal,rx[1] if rx else -1])
    assert all(p==g for t,d,p,g,m in rows[43:47])
    assert abs(rows[-1][2]-rows[-1][1])<=184
    active=[abs(p-d) for t,d,p,g,m in rows if t>=1000 and not 2400<=t<2700]
    return dict(within_184=sum(e<=184 for e in active),visible=len(active),max_error=max(active),frames=rows)

if __name__=='__main__':
    if not __debug__: raise RuntimeError('Tests need assertions')
    data={'guards':stationary(),'sweep':{}}
    for speed in range(2,7):
        vals={depth:first(depth,speed) for depth in range(0,4001,20)}
        data['sweep'][speed]=dict(median_ms=statistics.median(vals.values()),max_ms=max(vals.values()),first_ms=vals)
    data['walk']={s:walk(s) for s in (2,6)}
    print(json.dumps(data,indent=2))
