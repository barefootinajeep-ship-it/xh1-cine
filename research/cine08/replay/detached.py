from common import *
from lens_trace import decode,counts
b=open_board({'LAB/NOTE.TXT':'common.py'},'stock')
b.xpp_gpio_input('gpio',14,0,False)
movie(b,'M')
t=12000
def go(ms):
 global t
 t+=ms;advance(b,t)
def see():
 if b.display_frames():
  im=display(b);im.save('manual%d.png'%t);im.thumbnail((540,360));im.save('screen.png');print(t,b.display_frames()[0][1],flush=True)
exec(open('panel.py').read())
go(2800)
for seq in ['m 900','l 400','d 250 d 250 d 250 d 450','r 600','m 1100']:
 panel(seq)
snap=b.checkpoint()
Path("detached.snap").write_bytes(snap.to_bytes())
print('checkpoint',t,flush=True)
print('lens',b.device_states('xpp-lens-port')[:240])
for seq in ['u 1150','m 2300','b 1100']:
 panel(seq)
print('end',b.card_tree('sd'))
b.close()
