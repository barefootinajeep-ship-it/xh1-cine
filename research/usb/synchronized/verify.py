import json,statistics as st
from pathlib import Path
for fn in ['pilot','refresh','trial']:
 d=json.loads(Path(fn+'.json').read_text())
 a=d['frames']
 assert d['closed']==d['terminated']==d['initialPriority']==d['finalPriority']==1
 assert all(r['frame_ms']<=r['focus_ms']<=r['af_ms'] for r in a)
 assert all(x['af_ms']<y['frame_ms'] for x,y in zip(a,a[1:]))
 unique=len({r['pixel_id'] for r in a})
 assert unique==(1 if fn=='pilot' else len(a))
 if fn!='pilot': assert all(r['release']==8193 for r in a)
 print(fn,len(a),unique,round(st.median(r['af_ms']-r['frame_ms'] for r in a),2))
assert len(a)==562 and {r['mode'] for r in a}=={32770}
assert all(r['status']==2 and r['focus']==0 for r in a)
for start,end in [(0,15),(42,50)]:
 x=[r['edge'] for r in a if start<=(r['frame_ms']-a[0]['frame_ms'])/1000<end]
 print(start,end,len(x),round(100*st.pstdev(x)/st.mean(x),2))
