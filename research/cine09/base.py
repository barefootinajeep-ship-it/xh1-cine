from common import *
from fujimod._native.emulator import Checkpoint
from collections import Counter
b=open_board({'LAB/NOTE.TXT':'common.py'},'stock')
snap=Checkpoint.from_bytes(Path('../v8/menu.snap').read_bytes())
def begin():
 b.restore_checkpoint(snap);b.release_holds()
def wait(ms):
 b.run_until(b.now+int(ms*54000),b.boot_quantum)
 check(not json.loads(b.failure()),b.failure())
def press(key,duration=145,delay=850):
 k={'u':'selector_up','l':'selector_left','r':'selector_right','m':'menu_ok','b':'disp_back','d':'selector_down'}[key]+'_button'
 b.set_position(k,'pressed');wait(duration);b.set_position(k,'released');wait(delay)
def shot(label):
 if b.display_frames():
  print(label,b.now/54000,b.display_frames()[0][1],flush=True)
  im=display(b);im.thumbnail((480,320));im.save(label+'.png')
