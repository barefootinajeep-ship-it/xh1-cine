"""Report how the simulator's initial sensor period affects native 17:9 Full HD."""
from pathlib import Path
from statistics import median
import json
from check_card import require, BUILD, FILES, INPUT
from compare_recordings import R2, log, HERE, files
from panels import check as lcd_check
from standard import one, read_bus, verify_standard

def analyze():
    variants={}
    buttons=None
    for scene in ('catalog','24hz'):
        pair={}
        for revision,app in [('r2',R2),('r4',BUILD)]:
            folder=HERE/'clock'/(scene+'-'+revision)
            rows=log(folder)
            require(one(rows,'update_sha256')['update_sha256']==INPUT,'wrong original firmware')
            boot=one(rows,'application_startup')
            require(boot['menu_preload_tick']==0 and not boot['rom_boot'] and boot['emulator_only'],'wrong startup path')
            require({r['virtual_file']:r['sha256'] for r in rows if r.get('readback')}=={'ffboot.bin':app,'ffsys.bin':FILES['ffsys.bin'][1]},'wrong SD image')
            require(not one(rows,'active_banks')['cinema'] and
                    one(rows,'active_banks')['active_banks']==[[3,1,2,1]]*2,'wrong Full HD selection')
            require([r['caption']for r in rows if r.get('panel','').endswith('confirmed')]==[0xf7d if revision=='r4' else 0,0],
                    'selection did not clear')
            require(len(lcd_check(folder))==one(rows,'panel_count')['panel_count'],'missing screen')
            events=[(r['button'],r['ms'])for r in rows if 'button'in r]
            if buttons is None:buttons=events
            require(events==buttons,'button differences')
            bus=read_bus(folder)
            require(len(bus)==one(rows,'transactions')['transactions'] and one(rows,'omitted')['omitted']==0
                    and all(x['accepted'] for x in bus),'incomplete trace')
            def values(addr):
                return [r['value']for r in bus if r['address']==addr and r['operation']=='write']
            times=[r['tick']for r in bus if r['address']==0xfffcc400 and r['operation']=='write']
            for a,v in [(0xfffcce00,2048),(0xfffcce04,1088),(0xfffcce0c,24),(0xfffcca80,0xc200)]:
                require(set(values(a))=={v},'native encoder setting mismatch')
            end=values(0xfffccc00)[-1]==0x2000
            tree=one(rows,'tree')['tree']
            require(tree['present'] and not tree['data_faults'] and not tree['fault_history'] and not tree['busy'],'card fault')
            count=len(list(files(tree['entries'])))
            info=dict(input_period_ticks=880000 if scene=='catalog' else 2250000,
                      submitted=len(times),encoder_drain=end,movie_files=count,
                      median_buffer_interval_ms=round(median(b-a for a,b in zip(times,times[1:]))/54000,4))
            if scene=='catalog':
                require(not any('sensor_clock_comparison' in r for r in rows),'unexpected sensor clock')
                require(len(times)==48 and not end and not count and not list(folder.glob('*.MOV')),'control changed')
                info['outcome']='No MOV closed in this session'
            else:
                clock=one(rows,'sensor_clock_comparison')
                require(clock['tick']==0 and clock['input_period']==2250000 and clock['catalog_period']==880000 and
                        clock['sensor_hz']==24 and not clock['hardware_measurement'],'wrong additional test input')
                require(len(times)==24 and end and count==1,'24 Hz control failed')
                movie=verify_standard(folder,'wide24')
                require(movie['frames_decoded']==24,'unexpected decode')
                info.update(outcome='Closed, decoded 24 pictures',movie_sha256=movie['sha256'])
            pair[revision]=info
        variants[scene]=pair
    variants['matching_24hz_movie_bytes']=(variants['24hz']['r2']['movie_sha256']==variants['24hz']['r4']['movie_sha256'])
    return variants

if __name__=='__main__':
    print(json.dumps(analyze(),indent=2,sort_keys=True))
