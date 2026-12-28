from build import *
from fujimod._native.emulator import Board
def test(dat,folder,control):
    check(digest(dat.read_bytes())==HASH[DAT],'bad input')
    names=['ffsys.bin','ffboot.bin']
    if control:
        names[1]='blank.bin'
        with (folder/'blank.bin').open('wb') as f:f.truncate(51232768)
    files={n:{'source':str((folder/n).resolve())} for n in names}
    spec=dict(body='xh1',firmware='2.15',firmware_files={'update':str(dat.resolve())},settings={'language':'en','setup':'done'},picture='bars',boot='sd-card',boot_cache=False,run_to_rec=False,sd_card=dict(present=True,files=files))
    b=Board.open_camera(json.dumps(spec))
    try:
        result=dict(card=list(files),readback={},frames=[])
        for k in files:
            val=b.card_read('sd',k)
            check((len(val)==51232768 and not any(val)) if k=='blank.bin' else digest(val)==HASH[k],'card readback error')
            result['readback'][k]=len(val)
        print('verified',result['readback'],file=sys.stderr)
        def advance(ms):
            if ms:b.run_until(ms*54000,b.boot_quantum)
            check(not json.loads(b.failure()),b.failure())
            frames=b.display_frames()
            result['frames'].append([ms,b.now,digest(b.mem_read(0,0,2048)),digest(frames[0][-1]) if frames else None])
        advance(0)
        print('initial',result['frames'],file=sys.stderr)
        for e in json.loads(Path(__file__).with_name('actions.json').read_text()):
            advance(e['at_ms'])
            if 'adc' in e:b.xpp_adc_input('adc',e['adc']['channel'],e['adc']['sample'])
            else:
                b.release_holds()
                b.set_position(e['set']['control'],e['set']['position'])
        advance(12000)
        from PIL import Image
        _,_,w,h,data=b.display_frames()[0]
        Image.frombytes('RGBA',(w,h),data).save(Path(__file__).with_name('blank.png' if control else 'startup.png'))
        result['selector']=json.loads(b.control_state())['positions']['focus_mode_selector']
        result['boot_prefix']=digest((folder/'ffboot.bin').read_bytes()[:2048])
        return result
    finally:b.close()
if __name__=='__main__':
    dat,folder=map(Path,sys.argv[1:3])
    for control in (False,True):
        result=test(dat,folder,control)
        Path(__file__).with_name('blank.json' if control else 'startup.json').write_text(json.dumps(result,indent=2))
        print(result['frames'][-1],result['selector'])
    check(digest(dat.read_bytes())==HASH[DAT],'changed')
