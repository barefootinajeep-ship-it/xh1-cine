exec(open('probe.py').read().split('def probe')[0])
def trial(label,keys):
 b.restore_checkpoint(snap);b.release_holds()
 t=23400
 def step(dt):
  nonlocal t
  t+=dt;advance(b,t)
  frames=b.display_frames()
  if frames:
   q=frames[0][1]
   if q not in seqs:
    seqs.add(q);display(b).save(label+str(q)+'.png')
   print(label,t,q,flush=True)
 seqs=set()
 for key in keys:
  if type(key)==int:step(key);continue
  k={'u':'selector_up','m':'menu_ok','d':'selector_down','r':'selector_right','b':'disp_back'}[key]+'_button'
  b.set_position(k,'pressed');step(100);b.set_position(k,'released');step(170)
 for i in range(6):step(500)
 Path(label+'.json').write_text(b.card_tree('sd'))
try:
 trial('fast','uum')
 trial('same','rrm')
 trial('slow',['u',2800,'m',2800,'b'])
finally:b.close()
