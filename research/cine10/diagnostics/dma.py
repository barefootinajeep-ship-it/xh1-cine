from pathlib import Path
import json,sys
for arg in sys.argv[1:]:
 for file in sorted(Path(arg).glob('dma-*.json')):
  l=json.loads(file.read_text())[0]
  print(file,hex(l['interrupt_enable']),hex(l['events']))
  for j in [2,3]:
   t=l['threads'][j]
   print(j,' '.join((str(k)+'='+str(t[k] if k in ('running','waiting','due') else hex(t[k]))) for k in ('running','waiting','due','bytes','sar','dar','pc')))
