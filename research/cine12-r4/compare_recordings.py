"""Check the same-input control and consecutive, native shutter recordings."""
import json
from pathlib import Path
from fractions import Fraction
import gzip
import sys
from check_card import require,digest,BUILD,FILES,INPUT
from panels import check as lcd_check
from movcheck import audit
from standard import PROFILES,verify_standard,one

HERE=Path(__file__).resolve().parents[1]/'verification'
R2='4fec99f4e660eb388eb8f1d2d729a652e086b795636a51fd294f92a739114724'
def log(folder):
    return [json.loads(x) for x in (folder/'stock.log').read_text().splitlines() if x.startswith('{')]

def identity(rows,app):
    require(one(rows,'application_startup')['rom_boot'] is False,'wrong startup')
    require(one(rows,'application_startup')['menu_preload_tick']==0,'wrong transfer time')
    pins={'ffboot.bin':app,'ffsys.bin':FILES['ffsys.bin'][1]}
    require({x['virtual_file']:x['sha256']for x in rows if x.get('readback')}==pins,'wrong SD pair')
    require({x['unchanged_after_recording']:x['sha256']for x in rows if 'unchanged_after_recording'in x}==pins,'card changed')
    require(all(x['update_sha256']==INPUT for x in rows if 'update_sha256'in x),'wrong update')

def compare():
    d1,d2=HERE/'reference',HERE/'exit-50'
    a,b=log(d1),log(d2)
    for folder,rows,app in ((d1,a,R2),(d2,b,BUILD)):
        identity(rows,app)
        lcd_check(folder)
        control=verify_standard(folder,'dci50')
        require(json.loads(json.dumps(control))==json.loads((folder/'report.json').read_bytes()),'reference report mismatch')
        require(one(rows,'active_banks')['cinema'] is False,'cinema active in control')
    require([x['caption']for x in a if x.get('panel','').endswith('confirmed')]==[0,0],'unexpected reference mode')
    require([x['caption']for x in b if x.get('panel','').endswith('confirmed')]==[0xf7d,0],'missing transition')
    def buttons(rows):return [(r['button'],r['ms']) for r in rows if 'button'in r]
    require(buttons(a)==buttons(b) and len(buttons(a))==13,'different menu input')
    require(one(a,'active_banks')['ms']==one(b,'active_banks')['ms']==49115,'different start time')
    require(one(a,'commanded_seconds')['ticks']==one(b,'commanded_seconds')['ticks'],'different stop time')
    first=(d1/'DSCF0001.MOV').read_bytes()
    second=(d2/'DSCF0001.MOV').read_bytes()
    require(first==second,'paired movies differ')
    return {'comparison':'R2 menu control and R4 after return to base DCI 24p at 50 Mbps',
            'identical_movie_bytes':len(first),'sha256':digest(first),'button_events':len(buttons(a)),
            'shutter_sequence_ms':one(a,'active_banks')['ms']}

def files(nodes):
    for x in nodes:
        if x['kind']=='file' and x['path'].lower().endswith('.mov'):yield x
        yield from files(x['children'])

def two(folder,modes=('scope','dci50'),app=BUILD):
    rows=log(folder)
    identity(rows,app)
    i=next(i for i,r in enumerate(rows) if 'next_clip' in r)
    require(rows[i]['same_session'] and one(rows,'two_closed_movies')['two_closed_movies'],'incomplete second recording')
    screens=lcd_check(folder)
    require(len(screens)==one(rows,'two_closed_movies')['panels'],'screen count')
    require(len([r for r in rows if 'application_startup' in r])==1,'reset during recording')
    require(all(r['tick']==0 for r in rows if 'from_virtual_file'in r),'late preload')
    result=[]
    for num,part in enumerate((rows[:i],rows[i:]),1):
        suffix='' if num==1 else '-2'
        mov=folder/('DSCF%04d.MOV'%num)
        info=one(part,'card_sha256')
        tree=one(part,'tree')['tree']
        require(tree['present'] and not tree['busy'] and not tree['data_faults'] and not tree['fault_history'],'SD card fault')
        paths=list(files(tree['entries']))
        require(len(paths)==num,'unexpected camera files')
        require(info['card_path'].endswith('/'+mov.name) and info['bytes']==mov.stat().st_size and
                any(f['path']==info['card_path'] and f['bytes']==info['bytes'] for f in paths)
                and digest(mov.read_bytes())==info['card_sha256'],'SD movie mismatch')
        require(len([x for x in part if 'unchanged_after_recording'in x])==2,'card file check')
        d=json.loads((folder/('decoded'+suffix+'.json')).read_bytes())
        bus=json.loads(gzip.decompress((folder/('bus'+suffix+'.json.gz')).read_bytes()))
        require(len(bus)==one(part,'transactions')['transactions'] and one(part,'omitted')['omitted']==0 and all(x['accepted'] for x in bus),'bad device trace')
        def vals(a,op='write'):
            return [x['value'] for x in bus if x['operation']==op and x['address']==a]
        mode=modes[num-1]
        cine=mode=='scope'
        bank,w,h,scale,step=([1,1,2,1],3824,1600,60000,1000) if cine else PROFILES[mode]
        rate=Fraction(scale,step)
        fps=round(rate)
        coded_h=(h+15)//16*16
        setting=0xc200 if mode in ('scope','dci50') else 0x18400
        slot=one(part,'active_banks')
        require(slot['cinema']==cine and slot['caption']==(0xf7d if cine else 0) and slot['active_banks']==[bank]*2,'wrong format selector')
        if app==BUILD:require(slot['high_speed_banks']==[6,6],'high speed is still enabled')
        run=one(part,'commanded_seconds')
        require(run['update_sha256']==INPUT and run['commanded_seconds']==1 and run['cold_boot']==(num==1)
                and run['stock']==(not cine) and run['variant']==('tight60' if cine else 'standard'),'clip configuration')
        for address,value in [(0xfffcce00,w),(0xfffcce04,coded_h),(0xfffcce0c,int(rate)),(0xfffcce78,step),(0xfffcca80,setting&65535),(0xfffcca84,setting>>16)]:
            require(set(vals(address))=={value},'wrong encoder mode at '+hex(address))
        window=(w,h,2*w) if cine else () if mode=='fhd60' else (5248,3016,10496)
        observed={(a&65535,b&65535,c) for a in vals(0xfff390c4) for b in vals(0xfff390c8) for c in vals(0xfff390d0)}
        require(observed==({window} if window else set()),'raw dimensions in clip '+str(num))
        sizes=[(lo+(hi<<16))//8 for lo,hi in zip(vals(0xfffccd88,'read'),vals(0xfffccd8c,'read'))]
        require(len(sizes)==len(vals(0xfffcc400))==fps,'encoder samples')
        require(vals(0xfffccc00)==[0x800,0x400]+[0x8000]*fps+[0x2000],'encoder start or drain')
        data=audit(mov,sizes,continued_timecode=(num==2))
        v=data['tracks']['vide']
        require(v['samples']==fps and v['fps']==str(rate) and v['sync_matches'] and v['entry']==(w,h)
                and v['sps']['visible']==[w,coded_h] and v['track']==[w,h],'H.264 dimensions or clock')
        require(d['complete'] and d['decoded']==fps and d['decoded_sizes']==[f'{w}x{h}'] and abs(d['track_fps']-float(rate))<.001
                and d['monotonic'] and d['max_pts_step_error_s']<1e-6 and not d['reader_error'],'decoder failure')
        for track in data['tracks'].values():
            require(track['duration']*scale==fps*track['timescale']*step,'duration mismatch')
        tc=data['tracks']['tmcd']
        require(tc['samples']==fps and tc['continuous'] and tc['fps']==(30 if mode=='fhd60' else fps),'timecode timing')
        result.append(dict(number=num,movie=mov.name,dimensions=[w,h],fps=str(rate),frames=d['decoded'],
                           timecode_rate=tc['fps'],timecode_start=tc.get('first_count',0),
                           timecode_end=tc.get('last_count',tc['fps']-1),
                           sensor_and_pitch=list(window),sha256=info['card_sha256']))
    require(one(rows,'first_unchanged')['first_unchanged']==result[0]['sha256'],'first clip overwritten')
    return {'one_application_session':True,'original_movie_preserved':True,'outputs':result}


def validate(folder,modes):
    data=two(folder,modes)
    source,dest=data['outputs']
    require(source['timecode_start']==0 and source['timecode_end']==source['timecode_rate']-1,'first TC')
    require(dest['timecode_start']==dest['timecode_rate'] and dest['timecode_end']==2*dest['timecode_rate']-1,
            'second clip must start at the one-second boundary')
    data['second_clip_timecode_seconds']=1
    return data

SEQUENCES={'consecutive':('scope','dci50'),'r4-from-fhd':('fhd60','scope'),'doublecine':('scope','scope')}

def comparisons(names=None):
    result={}
    if not names or 'reference' in names:result['matched_inputs']=compare()
    for name,profiles in SEQUENCES.items():
        if names and name not in names:continue
        result[name]=validate(HERE/name,profiles)
    if not names:
        require(result['doublecine']['outputs'][0]['sha256']==result['consecutive']['outputs'][0]['sha256'],
                'identical first cinema inputs gave different results')
        require(result['r4-from-fhd']['outputs'][0]['sha256']==digest((HERE/'full-hd/DSCF0001.MOV').read_bytes()),
                'full HD first movie differs from direct control')
    return result

if __name__=='__main__':
    names=sys.argv[1:]
    require(set(names).issubset({'reference',*SEQUENCES}),'unknown comparison')
    result=comparisons(names)
    if not names and (HERE/'comparison.json').exists():
        require(result==json.loads((HERE/'comparison.json').read_bytes()),'stored comparison has changed')
    print(json.dumps(result,indent=2))
