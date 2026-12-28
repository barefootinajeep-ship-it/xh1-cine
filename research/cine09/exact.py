from base import *
begin()
b.set_loop_mode('disabled')
print('before',b.loop_statistics())
for i,k in enumerate(['u','m','b']):
 press(k);wait(450)
 shot('exact'+str(i))
b.xpp_adc_input('adc',1,135);wait(2000)
for i in range(2):
 for state,dt in [('half',215),('full',265),('released',2200)]:
  b.set_position('shutter_button',state);wait(dt)
 shot('rec'+str(i))
print('after',b.loop_statistics())
print(b.card_tree('sd'))
b.close()
