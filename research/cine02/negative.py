from monitor import *
import tempfile
runs={}
with tempfile.TemporaryDirectory() as d:
 p=Path(d)/'test'
 x=bytearray(Path('CINE.ARM').read_bytes())
 x[200]^=1
 for name,data,why in [('missing',b'123',9),('short',x[:1024],9),('changed',x,11)]:
    p.write_bytes(data)
    b=open_board({'XH1LAB/'+('OTHER.ARM' if name=='missing' else 'CINE.ARM'):p})
    r=run(b,True)
    check(r['failure']==why and not r['hits'] and not words(b)[1],name)
    runs[name]=r
    b.close()
Path('negative.json').write_text(json.dumps(runs,indent=2))
