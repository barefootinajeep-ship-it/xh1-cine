from common import *
from fujimod._native.emulator import Checkpoint
from collections import Counter
b=open_board({'LAB/NOTE.TXT':'common.py'},'stock')
snap=Checkpoint.from_bytes(Path('menu.snap').read_bytes())
def probe(label,seq):
 b.restore_checkpoint(snap);b.release_holds()
 print('start',label,b.now,flush=True)
 t=23400
 def step(dt):
  nonlocal t
  b.transaction_watch_begin([(0xfff00000,0xfff18000),(0xfff1b000,0x100000000)],300000)
  t+=dt
  advance(b,t)
  raw=b.transaction_watch_end()
  Path('%s%d.json'%(label,t)).write_text(raw)
  print(t,len(raw),b.display_frames()[0][1] if b.display_frames() else '-',flush=True)
 for key in seq:
  k={'l':'selector_left','u':'selector_up','m':'menu_ok','d':'selector_down','r':'selector_right','b':'disp_back'}[key]+'_button'
  b.set_position(k,'pressed');step(145);b.set_position(k,'released');step(850)
  if b.display_frames():display(b).save(label+str(t)+'.png')
 step(500)
 Path(label+'-tree.json').write_text(b.card_tree('sd'))
 Path(label+'-gic.json').write_text(str(b.gic_state()))
try:
 for a in sys.argv[1:]:probe(a,a)
finally:b.close()
