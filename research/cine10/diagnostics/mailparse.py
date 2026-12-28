import json,sys
from collections import Counter,defaultdict
def load(s):
 names,rows=json.load(open('mb-'+s+'.json'))
 events=[]
 for row in rows:
  if row['size']==2 and str(row['address']) in names and row['pc'] in [0xd3820c,0xd38154]:
   events.append(((row['tick']-1263600000)/54000,names[str(row['address'])],row['value']))
 return events
def summary(s):
 ev=load(s)
 cnt=defaultdict(Counter)
 for t,n,code in ev:cnt[n][code]+=1
 for n,c in cnt.items():
  ts=[t for t,nm,j in ev if nm==n]
  print('%-10s %5.1f-%5.1f '%(n,min(ts),max(ts)),' '.join('%04x(%s)'%(v,c[v]) for v in c))
if __name__=='__main__':
 for mode in sys.argv[1:]:summary(mode)
