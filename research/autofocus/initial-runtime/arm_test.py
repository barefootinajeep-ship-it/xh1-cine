"""Unicorn calls only the verified portable module. No USB or boot ROM."""
import json,struct,sys,hashlib,random
from pathlib import Path
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM
from unicorn.arm_const import *
from PIL import Image,ImageOps
from statistics import median
if not __debug__:raise ValueError('Enable assertions')
folder=Path(sys.argv[1] if len(sys.argv)>1 else 'image')
hashof=lambda b:hashlib.sha256(b).hexdigest()
ref=json.loads(Path('virtual.json').read_text())['module']['readback']
def file(n):
 b=(folder/n).read_bytes()
 assert hashof(b)==ref['XH1LAB/'+n]
 return b
m=json.loads(file('BUILD.JSN'))
u=Uc(UC_ARCH_ARM,UC_MODE_ARM)
u.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_A7)
code=0x10000;end=0x18000
state=0x22000;inp=0x23000;out=0x24000;rows=0x25000;pair=0x40000
pic=0x50000;face=0x100000;pupil=0x200000;src=0x400000;dst=0x1200000
u.mem_map(code,0x10000,5)
u.mem_map(0x20000,0x60000,3)
u.mem_map(face,0x300000,1)
u.mem_map(src,0xe00000,1)
u.mem_map(dst,0x900000,3)
for addr,n in [(code,'CINE.ARM'),(face,'FACE.Q16'),(pupil,'EYE.Q16')]:u.mem_write(addr,file(n))
def pack(v):return struct.pack('<%di'%len(v),*v)
def read(a,n):return list(struct.unpack('<%di'%n,u.mem_read(a,n*4)))
counts={}
def call(fn,*args):
 counts[fn]=counts.get(fn,0)+1
 for reg,v in zip([UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3],args):u.reg_write(reg,v)
 sp=0x7fff0;u.reg_write(UC_ARM_REG_SP,sp);u.reg_write(UC_ARM_REG_LR,end)
 if len(args)>4:u.mem_write(sp,pack(args[4:]))
 u.emu_start(code+m['entries'][fn],end,count=250000000 if fn in ('crop_nv12','detect') else 300000)
 assert u.reg_read(UC_ARM_REG_PC)==end and u.reg_read(UC_ARM_REG_SP)==sp,fn
 return u.reg_read(UC_ARM_REG_R0)
im=ImageOps.fit(Image.open('portrait.png').convert('L'),(360,240))
u.mem_write(pic,im.tobytes())
assert call('detect',pic,face,pupil,rows)>0
row=read(rows,10)
assert row==json.loads(Path('contrast.json').read_text())['eyes']['detector_row']
print('ARM detector',row,flush=True)
rng=random.Random(215)
world=rng.randbytes(384)
def step(t,p,d,tap=None,mode=1,eye=None,measure=(180,120),valid=1,settled=1,crop=3840,age=0,sharp=0):
 x,y=tap or (-1,-1)
 v=[t,mode,x,y,p,3300 if sharp else 400,sharp,4400,sharp,50,age,*measure,settled,int(eye is not None),crop,valid]
 u.mem_write(inp,pack(v));u.mem_write(pair,world[80:272]+world[80-d:272-d])
 if eye:u.mem_write(rows,pack(eye))
 call('movie_step',out,state,inp,rows,pair)
 return read(out,7)
def reset():u.mem_write(state,bytes(96))
def eye(t,d,found=True,tap=None,measure=None):
 return step(t,500,d,tap,2,row if found else None,measure or row[4:6])
xy=row[4:6]
log=[eye(0,0,tap=xy),eye(100,0),eye(200,10,False),eye(300,10,True,measure=(80,80)),eye(400,10),eye(500,10),eye(1100,0,False)]
assert [r[0] for r in log]==[500,500,500,500,500,660,500],log
assert [r[6] for r in log]==[2,2,1,2,2,2,4],log
reset()
assert step(0,500,8,mode=0)[6]==3
assert step(100,500,8,tap=(180,5),measure=(180,5))[6]==5
assert step(200,500,8,tap=(180,120),settled=0)[0]==500
assert step(300,500,0)[1]==3 and step(400,500,0)[1]==4
for t,kw in [(500,dict(age=200)),(600,dict(valid=0)),(700,dict(measure=(5,5)))]:
 assert step(t,500,12,**kw)[0]==500
assert step(700,500,12)[6]==4
assert step(800,500,8,tap=(180,120),age=200)[1]==1
assert step(900,1001,8)[0]==-1
print('ARM integration and hold checks passed',flush=True)
sweep={}
for speed in range(2,7):
 times=[]
 for plane in range(0,4001,20):
    reset();p=goal=2000
    for t in range(0,8000,100):
        p+=max(-100*speed,min(100*speed,goal-p))
        if p!=goal:continue
        r=step(t,p//4,round((plane-p)/64))
        goal=r[0]*4
        assert 0<=goal<=4000
        if r[1]==4:
            assert abs(plane-p)<=184
            times.append(t);break
    else:raise RuntimeError((plane,speed))
 sweep[speed]=dict(n=len(times),median_ms=median(times),worst_ms=max(times))
print('ARM acquisition',sweep,flush=True)
# Combined simulated walking eye, missing detections and fixed-subject hold.
movement={}
for speed in (2,6):
 reset();p=goal=2000;history=[];errors=[]
 for tick in range(70):
    p+=max(-100*speed,min(100*speed,goal-p))
    plane=3024-64*min(30,max(0,tick-10))+64*min(18,max(0,tick-46))
    lost=24<=tick<27
    eyeRow=row.copy()
    for ix in (0,4,6):eyeRow[ix]+=min(40,tick)
    pt=eyeRow[4:6]
    r=step(tick*100,p//4,round(((3500 if lost else plane)-p)/64),
           pt if not tick else None,2,None if lost else eyeRow,pt,settled=int(p==goal))
    if lost:
        assert r[6]==1 and r[0]*4==p
        goal=p
    elif p==goal:
        assert r[6]==2 and r[4:6]==pt
        goal=4*r[0]
    if tick>=10 and not lost:errors.append(abs(plane-p))
    history.append([tick*100,plane,p,goal,r[1],r[6]])
 assert abs(p-plane)<=184 and all(p==g for t,d,p,g,_,_ in history[43:47])
 movement[speed]=dict(visible=len(errors),within_184=sum(e<=184 for e in errors),worst=max(errors),samples=history)
reset()
for tick in range(100):
 # Vary phase by one sample of disparity and periodically remove detail.
 r=step(tick*100,500,(tick%3)-1,sharp=int(tick%7!=0),valid=int(tick%8!=6))
 assert r[0]==500
print('ARM moving target and hold',[(k,v['within_184']) for k,v in movement.items()],flush=True)

crops={}
for w in [3840,4096]:
 h=2160;n=w*3240;cap=3824*2400
 data=rng.randbytes(n);u.mem_write(src,data);u.mem_write(dst+cap,b'BOUNDARY')
 assert call('crop_nv12',src,n,w,h,dst,cap-1)==0
 assert call('crop_nv12',src,n,w,h,dst,cap)==1
 x=(w-3824)//2
 want=b''.join(data[y*w+x:y*w+x+3824] for y in [*range(280,1880),*range(2300,3100)])
 assert u.mem_read(dst,cap)==want and u.mem_read(dst+cap,8)==b'BOUNDARY'
 crops[w]=hashof(want)
print('ARM crop checks passed',flush=True)
result=dict(execution='isolated ARM via host',source=folder.name,code=ref['XH1LAB/CINE.ARM'],calls=counts,eye=log,walk=movement,stationary_ticks=100,phase=sweep,crops=crops)
Path('arm-results.json').write_text(json.dumps(result,indent=2)+'\n')
