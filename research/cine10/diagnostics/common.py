import json,struct,hashlib,sys,os
from pathlib import Path
from fujimod._native.emulator import Board
from PIL import Image
ROOT=Path(__file__).resolve().parent
F=ROOT.parent/'fw'
BASE=ROOT.parent/'fw-base'
DAT=Path.home()/'Downloads/FWUP0015.DAT'
sha=lambda data:hashlib.sha256(data).hexdigest()
def check(v,why):
 if not v:raise ValueError(why)
def open_board(files,mode='sd-card'):
 check(bool(files),'explicit local card files required')
 check(sha(DAT.read_bytes())=='98187635e5b3e8356fbd9ad91d2d9b45863f2b451d8ce04f3a418d06e99646d0','bad DAT')
 spec=dict(body='xh1',firmware='2.15',firmware_files={'update':str(DAT)},settings={'language':'en','setup':'done'},picture='bars',boot=mode,boot_cache=False,run_to_rec=False,sd_card=dict(present=True,files={k:{'source':str(Path(v).resolve())} for k,v in files.items()}))
 return Board.open_camera(json.dumps(spec))
def advance(b,ms):
 b.run_until(int(ms*54000),b.boot_quantum)
 check(not json.loads(b.failure()),b.failure())
def movie(b,selector='C'):
 for e in json.loads((F/'actions.json').read_text()):
    advance(b,e['at_ms'])
    if e['at_ms']==7100:continue
    if 'adc' in e:b.xpp_adc_input('adc',e['adc']['channel'],e['adc']['sample'])
    else:
        b.release_holds()
        b.set_position(e['set']['control'],selector)
 advance(b,12000)
def display(b):
 _,seq,w,h,pix=b.display_frames()[0]
 return Image.frombytes('RGBA',(w,h),pix)
