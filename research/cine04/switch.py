from common import *
sys.path.insert(0,str(Path(os.environ['REF'])/'v9/release/v7'))
from lens_trace import decode
sys.path.insert(0,'../v3')
from chart import sensor
import io
b=open_board({'XH1LAB/CINE.ARM':'../v3/CINE.ARM'},'stock')
movie(b,'M')
b.set_position('focus_mode_selector','S')
source=json.load(open('../v3/take.json'))['frames']
rows=[]
for i,v in enumerate(source):
 ms=v['ms']
 im=sensor(i,v['position']).resize((720,406))
 buf=io.BytesIO();im.save(buf,'BMP')
 b.set_scene_picture(bmp=buf.getvalue())
 if i==60:b.set_position('focus_mode_selector','C')
 if i in (0,60):b.set_scene_focus('72%' if not i else '28%')
 if i in (3,71):b.contact_input('af_on_button',None,False)
 if i in (46,98):b.contact_input('af_on_button',None,True)
 if i in (48,101):b.contact_input('shutter_button','half',False)
 if i in (52,106):b.contact_input('shutter_button','full',False)
 if i in (56,110):b.contact_input('shutter_button',None,True)
 advance(b,ms)
 pos=json.loads(b.control_state())['positions']
 rows.append([ms,pos['focus_mode_selector'],pos['af_on_button'],pos['shutter_button'],*[d['line']['drives'] for d in json.loads(b.device_states('xpp-lens-port'))]])
 if i in (1,43,57,117):display(b).save('switch%d.png'%i)
d=decode(json.loads(b.device_records()))
print(str(d)[:260],rows[0],rows[-1])
Path('switch.json').write_text(json.dumps(dict(controls=rows,trace=d,card=json.loads(b.card_tree('sd')),relevant=[x for x in json.loads(b.run_report())['devices'] if x['base']==0xfff5c000 or 'lens' in x['kind']]),indent=1))
b.close()
