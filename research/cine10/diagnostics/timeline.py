from bus import *
def trace(dr):
 rows=load(dr)
 for r in rows:
  k=r['address']
  if r['operation'][0]!='w':continue
  keys=[0xfff390cc,0xfff98008,0xfff98028,0xfffcc400,0xfffccc00]
  if k not in keys:continue
  val=r['value']
  if val:
   print('%.3f '%(r['tick']/54000)+' '*10*keys.index(k)+'%08x'%val)
if __name__=='__main__':trace(sys.argv[1])
