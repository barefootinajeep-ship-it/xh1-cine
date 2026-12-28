from pathlib import Path
for p in sorted(Path('.').glob('block-*.264')):
 d=p.read_bytes()
 assert d[:5]==b'\0\0\0\1g' and b'\0\0\0\1h' in d and b'\0\0\0\1e' in d
 b=iter(''.join(format(v,'08b') for v in d[8:].replace(b'\x00\x00\x03',b'\x00\x00')))
 def ue():
    n=0
    while next(b)=='0':n+=1
    return int('1'+''.join(next(b) for _ in range(n)),2)-1
 ue();ue()
 order=ue()
 if order==0:ue()
 assert order in (0,2)
 ue();next(b)
 w,h=16*(1+ue()),16*(1+ue())
 print(p,w,h,len(d))
