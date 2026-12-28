from fujimod._native import emulator as e
import json,re
for name in ['xh1-215','xt20-211']:
 a={}
 for i in range(12):
    try:
        d=e.xpp_definition(name,'[[["Pc",512]],[["Pc",512]]]',assets=a);open(name+'.json','w').write(d);print(len(d));break
    except Exception as ex:
        print(str(ex)[:180])
        m=re.search(r'asset (\S+) was not supplied',str(ex))
        if not m:break
        a[m[1]]=bytes(4096)
