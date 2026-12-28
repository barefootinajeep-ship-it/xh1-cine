from cpu import *
A=0x18000000
S=A+8192
M=A+0x5000
C=A+65536
W=C+12548
PIN='2b83cc0aab19603012b2db86ef90589ecf213fbbe253d3359e75d85824b9c3e0'
def words(b):return struct.unpack('<96i',b.physical_read(M,384))
def run(b,boot=False,rig=None):
 saved=urr(b)
 report=dict(sectors=[],hits=[],failure=None)
 if boot:
    b.physical_write(A,Path('monitor.arm').read_bytes())
    b.physical_write(S,struct.pack('<II',0xeafffffe,0xeafffffe))
    b.physical_write(A+0x300c,struct.pack('<I',json.loads(b.card_state('sd'))['capacity_bytes']//512))
    b.physical_write(M,bytes(384))
    medium=b.card_medium('sd')
 else:check(sha(b.physical_read(C,16384))==PIN,'resident image lost')
 watch=[W,C+2156] if boot else ([C+9940,C+11636] if words(b)[0]<=120 and words(b)[0]%3==1 else [])
 try:
    write(b,'Cpsr',saved[0]&~32|192)
    write(b,13,A+0xfff0);write(b,14,S+4);write(b,15,A if boot else W)
    b.instruction_points(0,[S,S+4,*watch])
    for i in range(70):
        b.run_core(0,12000000,b.boot_quantum)
        hit=b.instruction_event()
        check(hit,f'no event {urr(b)} {b.failure()}')
        pc=hit[1]
        if pc==S+4:break
        if pc in watch:
            check(not boot or report.get('verified'),'unverified execution')
            report['hits'].append(hex(pc))
            watch.remove(pc)
            b.instruction_points(0,[S,S+4,*watch])
            continue
        check(pc==S,'service')
        op,arg=read(b,0),read(b,1)
        result=1
        if not boot:result=rig.service(op,arg)
        elif op==1:
            block=medium.sector(arg)
            check(len(block)==512,'sector size')
            report['sectors'].append(arg)
            b.physical_write(A+0x4000,block)
        elif op==2:
            report['sha256']=sha(b.physical_read(C,16384))
            report['verified']=report['sha256']==PIN
            result=int(report['verified'])
        elif op==3:report['failure']=arg
        else:raise ValueError(op)
        write(b,0,result);write(b,15,read(b,14))
    else:raise ValueError('timeout')
 finally:
    b.instruction_points(0,[])
    restore(b,saved)
 check(urr(b)==saved,'registers')
 if not report['failure']:check(not watch,'missed entry')
 return report
if __name__=='__main__':
 b=open_board({'XH1LAB/CINE.ARM':'CINE.ARM'})
 print(run(b,True),words(b)[:12])
 b.close()
