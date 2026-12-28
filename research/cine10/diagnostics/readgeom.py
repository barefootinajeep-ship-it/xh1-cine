import json,sys,collections,pathlib
for dirname in sys.argv[1:]:
 rows=json.loads(next(pathlib.Path(dirname).glob('writes-*.json')).read_text())['records']
 g=collections.Counter((r['address'],r.get('pc') or 0,r['size'],r.get('value') or 0) for r in rows if r['address']>=0x3ec88000)
 print(len(rows),len(g))
 for (a,pc,size,v),n in g.items():
  print('%x %x %d %x %d'%(a,pc,size,v,n))
