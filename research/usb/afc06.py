import json,sys,csv,collections
for name in sys.argv[1:]:
 d=json.load(open(name+'.json')); a=d.get('observations',[])
 print(name,d.get('closed'),len(a),d.get('device_info',{}).get('model'))
 rows=[]
 for i in range(0,len(a)-3,4):
  g=a[i:i+4]
  if not all(x.get('response')=='0x2001' for x in g):print(g);break
  f,s,m,p=g
  v=(f['scalar']+32768)%65536-32768
  point=bytes.fromhex(p['data'].split('0x')[1].split('}')[0])[1:-2].decode('utf-16le')
  rows.append([f['ms'],v,s['ms'],s['scalar'],hex(m['scalar']),point])
 if rows:
  with open('../../outputs/'+name+'.csv','w') as o:
   w=csv.writer(o);w.writerow(['focus_ms','D171_signed','status_ms','D209','mode','point']);w.writerows(rows)
  print(rows[0],rows[-1],collections.Counter(x[3] for x in rows),set(x[4] for x in rows),min(x[1] for x in rows),max(x[1] for x in rows))
  print([(x[2],x[3]) for j,x in enumerate(rows) if not j or x[3]!=rows[j-1][3]])
