from common import *
from lens_trace import decode,counts
b=open_board({'LAB/NOTE.TXT':'common.py'},'stock')
b.xpp_adc_input('adc',1,135); movie(b,'M')
t=12000
def go(ms):
 global t
 t+=ms;advance(b,t)
def see():
 if b.display_frames():
  im=display(b);im.save('manual%d.png'%t);im.thumbnail((540,360));im.save('screen.png');print(t,b.display_frames()[0][1],flush=True)
exec(open('panel.py').read())
go(2800);see()
for seq in ['m 900','l 400','d 250 d 250 d 250 d 450','r 600','m 1100']:
 panel(seq)
for seq in ['u 1200','m 1750','b 1200']:panel(seq)
for i in range(2):
 for state,dt in [('half',200),('full',240),('released',3000)]:
  b.set_position('shutter_button',state);go(dt);see()
print('tree',b.card_tree('sd'))
b.close()
