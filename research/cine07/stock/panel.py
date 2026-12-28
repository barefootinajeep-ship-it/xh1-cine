def panel(seq):
 for key in seq.split():
  if key.isnumeric():go(int(key));continue
  name={'m':'menu_ok','b':'disp_back','u':'selector_up','d':'selector_down','l':'selector_left','r':'selector_right','a':'af_on'}.get(key,key)+'_button'
  b.set_position(name,'pressed');go(145);b.set_position(name,'released');go(255)
  if b.display_frames(): display(b).save('ui%d.png'%t)
 go(240);see()
