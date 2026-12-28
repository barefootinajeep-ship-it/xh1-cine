"""Read-only decoder for OpenFugaku XPP device records. No hardware interface."""
from collections import Counter
# These are DMA endpoints from OpenFugaku's X-H1 device model. Match BOTH
# halves of the transfer. The stabilizer and the lens emit the same event name.
PORTS={0xfff28000:'lens',0xfff2c000:'stabilizer'}
MOVES={0x40,0x56,0xa9,0xa0}
NAME='X-Processor Pro lens frame end'

def decode(records):
    ports=Counter()
    messages=[]
    misses=[]
    for i,r in enumerate(records):
        if r['name']!=NAME:continue
        if r['bulk']!=-1:
            ports['bulk']+=1
            continue
        # A delayed or interleaved transfer cannot be assigned by proximity.
        # The reported payload is trustworthy only on a complete frame.
        rx,tx=records[i-2:i] if i>=2 else ({},{})
        port=PORTS.get(tx.get('destination',0)-0x60)
        if (not port or rx.get('name')!='PL330 transfer complete' or
            tx.get('name')!='PL330 transfer complete' or
            rx.get('source')!=tx['destination']+4 or
            not rx['tick']<=tx['tick']<=r['tick'] or
            (rx.get('size'),tx.get('size'),r.get('received'),r.get('transmitted'))!=(4,4,4,4)):
            misses.append(r['tick'])
            continue
        word=int(r['head'],16)
        if not word or word&0x8000: # empty transfer or acknowledgement
            ports[port+'_other']+=1
            continue
        if word&1:
            misses.append(r['tick'])
            continue
        ports[port]+=1
        command=(word>>6)&511
        messages.append(dict(tick=r['tick'],ms=round(r['tick']/54000,4),port=port,
                             command=hex(command),value=word>>16,drive=command in MOVES))
    return messages,dict(ports),misses

def counts(messages,port,begin=0,end=10**10):
    return dict(sorted(Counter(e['command'] for e in messages if e['port']==port
          and begin*54000<=e['tick']<end*54000).items()))
