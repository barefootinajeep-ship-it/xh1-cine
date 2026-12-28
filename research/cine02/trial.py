from monitor import *
sys.path.insert(0,str(F))
from moving import scene
mode=sys.argv[1]
b=open_board({'XH1LAB/CINE.ARM':'CINE.ARM'})
log=dict(mode=mode,boot=run(b,True),crop=words(b)[8:12],samples=[])
check(words(b)[1]==0x43494e45,'init')
movie(b,'M' if mode=='manual' else 'C')
print('ready',b.now,sha(b.physical_read(C,16384)),flush=True)
print(str(b.device_states('xpp-lens-port'))[:480])
af=0
for t in range(0,8601,200):
 if t in (0,1400,2200,3200,4400):
    x={0:360,1400:392,2200:0,3200:360,4400:344}[t]
    b.set_scene_picture(bmp=scene(500,[(x,244,0,500)] if x else []))
 ms=12200+t
 advance(b,ms)
 im=display(b)
 b.physical_write(A+0x100000,im.tobytes())
 b.physical_write(M,struct.pack('<I',ms))
 b.physical_write(M+16,struct.pack('<4I',int(t==0),360,244,int(1000<=t<6000)))
 r=run(b)
 w=words(b)
 if mode=='interlock':
    target=w[2] and not (600<=t<=1800 or 5600<=t<=6800)
    if target!=af:
       af=int(target);b.contact_input('af_on_button',None,not af)
 if mode in ('active','focus') and af!=w[2]:
    af=w[2];b.contact_input('af_on_button',None,not af)
 if mode in ('active','manual','record','interlock') and w[3]:b.contact_input('shutter_button',[None,'half','full',None][w[3]],w[3]==3)
 pos=json.loads(b.control_state())['positions']
 row=dict(controls={k:pos.get(k) for k in ('focus_mode_selector','shutter_button','af_on_button')},lcd=sha(im.tobytes()),ms=ms,seq=b.display_frames()[0][1],hits=r['hits'],meter=w[16:24],af=w[2],shutter=w[3],decision=w[24:31],revision=json.loads(b.card_state('sd'))['revision'],lens=json.loads(b.device_states('xpp-lens-port'))[0]['line'])
 log['samples'].append(row)
 print(t,row['seq'],w[2:4],w[16:20],w[24:31],row['revision'],flush=True)
 if t in (0,1800,2800,8000):im.save(mode+str(t)+'.png')
log['encoder']=[d for d in json.loads(b.run_report())['devices'] if '264' in d['kind'] or 'encod' in d['kind']]
log['card']=json.loads(b.card_tree('sd'))
Path(mode+'.json').write_text(json.dumps(log,indent=2))
b.close()
