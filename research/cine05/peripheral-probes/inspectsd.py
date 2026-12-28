from cpu import *
b=open_board({'XH1LAB/CINE.ARM':'../v4/CINE.ARM'})
movie(b)
s=json.loads(b.device_states('xpp-sd'))[0]; print(str(s)[:1800])
r=json.loads(b.device_records())
print([x for x in r if 'sd' in x['name'].lower()][-3:])
print(hex(4294516736))
print(b.translate(0,4294516736,'read'))
b.close()
