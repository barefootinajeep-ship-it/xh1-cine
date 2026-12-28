from base import *
for key in ('u','r'):
 begin()
 press(key)
 wait(360)
 shot(key)
 print('faults',str(b.clock_faults())[:200],str(b.take_console())[:150],str(b.loop_statistics())[:180],flush=True)
 b.start_guest_profile()
 wait(160)
 p=b.guest_profile()
 print(len(p),p[:290],flush=True)
 Path(key+'profile.json').write_text(p)
b.close()
