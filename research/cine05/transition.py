from common import *
from lens_trace import decode
from collections import Counter
b=open_board({'XH1LAB/CINE.ARM':'CINE.ARM'},'stock')
for e in json.loads((F/'actions.json').read_text()):
 advance(b,e['at_ms'])
 if 'set' in e:
    b.release_holds();b.set_position('focus_mode_selector','C')
 elif e['adc']['channel']!=1:b.xpp_adc_input('adc',3,e['adc']['sample'])
rows=[]
for t in range(12000,25100,100):
 advance(b,t)
 if t in (12000,14600,17900,20100,22400): b.set_scene_focus('80%' if t in (14600,20100) else '20%')
 if t in (12200,18000,22700): b.contact_input('af_on_button',None,False)
 if t in (15200,20600,24200): b.contact_input('af_on_button',None,True)
 if t==15400:b.xpp_adc_input('adc',1,135)
 if t==21000:b.xpp_adc_input('adc',1,1016)
 if t in (13300,19000,24000) and b.display_frames():display(b).save('phase%d.png'%t)
 rows.append([t,(b.display_frames()[0][1] if b.display_frames() else 0),json.loads(b.control_state())['positions']['focus_mode_selector'],*[s['line']['drives'] for s in json.loads(b.device_states('xpp-lens-port'))]])
events,ports,miss=decode(json.loads(b.device_records()))
lens=[v for v in events if v['ms']>=12000 and v['port']=='lens']
print(len(miss),len(events),rows[0],rows[-1])
for a,z in [(12000,15400),(15400,18000),(18000,21000),(21000,22700),(22700,25000)]:
 print(a,z,Counter(v['command'] for v in lens if a<=v['ms']<z))
Path('transition.json').write_text(json.dumps(dict(rows=rows,lens=lens,ports=ports,miss=miss),indent=1))
b.close()
