from bus import *
r=load(sys.argv[1])
s=Counter()
t0=0
for t in r:
 a=t['address'];ms=t['tick']/54000;v=t['value']
 if a==0xfff18d08 and v in [0x10001,0x10101,0xa20000,0x1a20000]:continue
 if a==0xfff18d0c:continue
 if a>>12!=0xfff18 or a==0xfff18d08:
  if s[(a,v)]<3: print('%9.3f %s %x %x'%(ms,t['operation'][0],a,v))
  s[(a,v)]+=1
print([(hex(a),hex(v),n)for (a,v),n in s.most_common(10)])
