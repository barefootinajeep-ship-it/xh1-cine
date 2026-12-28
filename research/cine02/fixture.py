"""Controlled synthetic calls to the resident image on a separate virtual X-H1."""
from monitor import *
import random
b=open_board({'XH1LAB/CINE.ARM':'CINE.ARM'})
evidence={'boot':run(b,True)}
movie(b)
def call(off,*args):
 check(sha(b.physical_read(C,16384))==PIN,'image changed')
 saved=urr(b)
 try:
    write(b,'Cpsr',saved[0]&~32|192)
    write(b,13,A+0xfff0)
    for i,x in enumerate(args[:4]):write(b,i,x)
    b.physical_write(A+0xfff0,struct.pack('<2I',*args[4:],*([0]*(6-len(args)))))
    write(b,14,S+4);write(b,15,C+off)
    b.instruction_points(0,[S+4])
    b.run_core(0,100000000,b.boot_quantum)
    check(b.instruction_event()==(0,S+4),str(urr(b)))
    return read(b,0)
 finally:
    b.instruction_points(0,[])
    restore(b,saved)
rng=random.Random(215)
world=rng.randbytes(384)
row=json.loads((F/'contrast.json').read_text())['eyes']['detector_row']
x,y=row[4:6]
b.physical_write(M+512,struct.pack('<10i',*row))
states=[]
for i,d in enumerate([0,0,10,10,10,10]):
 v=[i*100,2,x if not i else -1,y if not i else -1,500,400,0,4400,0,50,0,
    x if i!=3 else 80,y if i!=3 else 80,1,int(i!=2),3840,1]
 b.physical_write(M+128,struct.pack('<17i',*v))
 b.physical_write(M+1024,world[80:272]+world[80-d:272-d])
 call(11636,M+96,M+256,M+128,M+512,M+1024)
 states.append(words(b)[24:31])
print(states,flush=True)
check([s[0] for s in states]==[500]*5+[660],'eye hold')
evidence['synthetic_eye_phase']=states
src=A+0x400000
dst=A+0x1200000
for w in (3840,4096):
 raw=rng.randbytes(w*3240)
 b.physical_write(src,raw)
 b.physical_write(dst-4,b'HEAD')
 b.physical_write(dst+9177600,b'TAIL')
 check(call(2248,src,len(raw),w,2160,dst,9177600)==1,'crop')
 actual=b.physical_read(dst,9177600)
 h=(w-3824)//2
 expected=b''.join(raw[i*w+h:i*w+h+3824] for i in [*range(280,1880),*range(2300,3100)])
 check(actual==expected and b.physical_read(dst-4,4)==b'HEAD' and b.physical_read(dst+9177600,4)==b'TAIL','pixels')
 evidence[str(w)]=dict(bytes=len(actual),sha256=sha(actual))
 print(w,sha(actual),flush=True)
b.close()
Path('fixture.json').write_text(json.dumps(evidence,indent=2))
