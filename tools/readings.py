from bus import *
import struct,sys
def snapshots(folder,start):
    addr=f'{start:x}'if isinstance(start,int)else start
    return [(int(p.name.split('-')[1]),raw(p))for p in sorted(Path(folder).glob('mem-*-'+addr+'.bin.zst'))]
def differences(folder,starts=(0x1d59240,0x208bf2c,0x1efe9e0),limit=0x20000,minchanges=3,fmt='I'):
    for base in starts:
        frames=snapshots(folder,base)
        if not frames:continue
        print(hex(base),' '.join(str(t) for t,_ in frames))
        step=struct.calcsize(fmt)
        for i in range(0,len(frames[0][1]),step):
            v=[struct.unpack_from('<'+fmt,x,i)[0]for t,x in frames]
            if len(set(v))<minchanges or min(v)>limit or max(v)>limit:continue
            print('%x'%(i+base),' '.join(str(x)for x in v))
if __name__=='__main__':differences(sys.argv[1])
