from bus import *
for p in sys.argv[1:]:
 print(p)
 a=load(p); prev=None
 out=[]
 for x in a:
  addr=x['address'];ms=x['tick']/54000
  if ms < 37089 or ms>37132 or x['operation']!='write':continue
  if prev and prev[1]==addr>>12 and ms-prev[0]<0.11:continue
  out.append('%.3f %x=%x @%x'%(ms,addr,x['value'],x['pc']))
  prev=ms,addr>>12
 print('\n'.join(out[:20]))
