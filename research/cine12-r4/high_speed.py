"""Compare two independent settings readouts in the same Full HD speed sequence."""
from pathlib import Path
import json
from check_card import require, BUILD, FILES, INPUT
from compare_recordings import R2, log, HERE
from panels import check as lcd_check
from standard import one

def check():
    pairs=[]
    for name,app in [('speed-reference',R2),('speed-on',BUILD)]:
        folder=HERE/name
        rows=log(folder)
        require(not list(folder.glob('*.MOV')) and one(rows,'menu_only')['menu_only'],'expected a menu observation')
        require(one(rows,'update_sha256')['update_sha256']==INPUT,'different camera input')
        boot=one(rows,'application_startup')
        require(boot['application_startup'] and boot['emulator_only'] and boot['menu_preload_tick']==0 and not boot['rom_boot'],'startup variant')
        require({r['virtual_file']:r['sha256']for r in rows if r.get('readback')}=={'ffboot.bin':app,'ffsys.bin':FILES['ffsys.bin'][1]},'wrong application')
        require([x['page_verified']for x in rows if 'page_verified'in x]==['startup','before menu','movie tab','exit menu','movie drive'],'incomplete UI check')
        panels=lcd_check(folder)
        require(len(panels)==one(rows,'panel_count')['panel_count']==8,'LCD count')
        btn=[(r['button'],r['ms'])for r in rows if 'button'in r]
        trace=[(r['during'],r['ms'],r['bank_observation'])for r in rows if 'bank_observation'in r]
        require(len(trace)==10 and trace[-2][0]=='drive' and trace[-1][0]=='settled'
                and trace[-1][1]-trace[-2][1]==5200,'missing settled observation')
        require(trace[4][2]==[[1,1,2,1,6]]*2 and trace[7][2]==trace[-2][2]==trace[-1][2],
                'unexpected signal before or after changing the recording speed')
        require(trace[-1][2]==[[3,8,0,0,0],[2,8,0,0,0]],'different reference settings for high speed after DCI')
        active=one(rows,'active_banks')
        require(not active['cinema'] and not active['caption'] and active['high_speed_banks']==[0,0]
                and active['active_banks']==[s[:4] for s in trace[-1][2]],'bad camera settings after leaving menu')
        pairs.append((btn,trace))
    require(pairs[0]==pairs[1],'R4 changed the native button timing or setting readouts')
    return dict(matched_button_events=len(btn),matched_setting_observations=len(trace),
                settings_including_high_speed=trace[-1][2],settling_ms=5200,recorded=False)

if __name__=='__main__':
    print(json.dumps(check(),indent=2))
