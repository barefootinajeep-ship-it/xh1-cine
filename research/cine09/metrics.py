import csv,json,statistics as st
from pathlib import Path
reports=[]
for f,num,den in [('r60',60,1),('r5994',60000,1001)]:
 log=Path('suite'+f[1:]+'.log').read_text()
 frames=[list(map(int,line[line.index('DCI,'):].split(',')[1:])) for line in log.splitlines() if 'DCI,' in line]
 assert [x[0] for x in frames]==list(range(60)) and 'test result: ok' in log
 with open(f+'.csv','w') as out:
  w=csv.writer(out)
  w.writerow(['frame','device_encode_us','annex_b_bytes'])
  w.writerows(frames)
 times=[t/1000 for _,t,_ in frames]
 bits=sum(r[2] for r in frames)*8
 fps=num/den
 n=4096*2160*fps
 reports.append(dict(rate=[num,den],fps=fps,frames=len(times),pixel_rate=n,packed422_bytes_per_s=2*n,i420_bytes_per_s=1.5*n,mbps_target=50,bits_per_picture_budget=50e6/fps,mbps_at_target_cadence=bits*fps/60e6,mean_ms=st.mean(times),median_ms=st.median(times),p95_ms=sorted(times)[56],encode_fps_host=1000/st.mean(times),deadline_ms=1000/fps,missed=sum(t>1000/fps for t in times)))
print(json.dumps(reports,indent=2))
