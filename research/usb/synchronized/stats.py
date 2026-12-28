import sys,json,statistics as st,collections,csv
from pathlib import Path
def calc(path):
 d=json.loads(path.read_text())
 a=d.get('frames',[])
 print(path,len(a),d.get("initialPriority"),d.get("finalPriority"),d.get('terminated'),d.get('closed'))
 if not a:return
 t=a[0]['frame_ms']
 for x in a:x['time_s']=round((x['frame_ms']-t)/1000,4)
 with path.with_suffix('.csv').open('w') as f:
  wr=csv.DictWriter(f,fieldnames=['time_s','frame_ms','focus_ms','af_ms','focus','status','mode','edge','ratio','contrast','mean','difference','bytes','pixel_id'],extrasaction='ignore')
  wr.writeheader();wr.writerows(a)
 q=lambda b:[round(st.median(b),2),round(sorted(b)[int(.95*len(b))],2),round(max(b),2)]
 print('seconds, unique, rate',a[-1]['time_s'],len(set(r['pixel_id'] for r in a)),round((len(a)-1)/max(.01,a[-1]['time_s']),2))
 for key in ['focus_ms','af_ms']:print(key,q([x[key]-x['frame_ms'] for x in a]))
 for k in ['status','mode','focus','release']:print(k,collections.Counter(r.get(k) for r in a).most_common(15))
 print('s edge ratio contrast mean delta-max status focus')
 for i in range(int(a[-1]['time_s'])+1):
  b=[x for x in a if i<=x['time_s']<i+1]
  if b:print(i,*[round(st.median(r[k] for r in b),2) for k in ['edge','ratio','contrast','mean']],round(max(r['difference'] for r in b),1),list(set(x['status'] for x in b)),list(set(x['focus'] for x in b))[:5])
if __name__=='__main__':
 for arg in sys.argv[1:]:calc(Path(arg))
